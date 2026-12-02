from __future__ import annotations

import json
from shutil import which

from hfaf.safety.sandbox import CommandResult, run, scratch_dir
from hfaf.targets.base import Target, gather_files

PCB_SUFFIXES = {".kicad_sch", ".kicad_pcb", ".kicad_pro", ".net", ".kicad_mod"}


class PCBTarget(Target):
    name = "pcb"

    def probe(self) -> dict[str, bool]:
        try:
            import pcbnew  # noqa: F401

            has_pcbnew = True
        except ImportError:
            has_pcbnew = False
        return {"kicad-cli": which("kicad-cli") is not None, "pcbnew": has_pcbnew}

    def collect_files(self) -> dict[str, str]:
        dirs = tuple(self.settings.get("project") or ["pcb", "hardware", "."])
        return gather_files(self.config.root, dirs, PCB_SUFFIXES)

    def _find(self, suffix: str):
        matches = sorted(self.config.root.rglob(f"*{suffix}"))
        return matches[0] if matches else None

    @staticmethod
    def _structure_issues(path) -> list[str]:
        """Validación S-expression mínima antes de ERC/DRC."""
        if not path.is_file():
            return [f"{path.name}: archivo no encontrado"]
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            return [f"{path.name}: no se puede leer ({exc})"]
        issues: list[str] = []
        expected = "(kicad_sch" if path.suffix == ".kicad_sch" else "(kicad_pcb"
        if expected not in text:
            issues.append(f"{path.name}: falta la cabecera {expected}")
        if "(version" not in text:
            issues.append(f"{path.name}: falta '(version ...)'")
        if text.count("(") != text.count(")"):
            issues.append(f"{path.name}: paréntesis desbalanceados")
        if path.suffix == ".kicad_pcb" and "(layers" not in text:
            issues.append(f"{path.name}: falta la sección '(layers ...)'")
        return issues

    @staticmethod
    def _summarise(report) -> tuple[bool, str]:
        raw = report.read_text(encoding="utf-8", errors="replace")
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return (False, raw[:4000])
        if not isinstance(data, dict):
            return (False, "informe inválido")
        if data.get("error"):
            return (False, str(data["error"]))
        counts = []
        for key in ("violations", "unconnected_items", "schematic_parity"):
            value = data.get(key)
            if isinstance(value, list) and value:
                counts.append(f"{key}: {len(value)}")
        return (not counts, "\n".join(counts) if counts else "sin violaciones")

    def check(self) -> CommandResult:
        if not which("kicad-cli"):
            return CommandResult(
                False, [], 127, "", "Falta kicad-cli (KiCad 8 o superior)."
            )
        outputs: list[str] = []
        all_ok = True
        base = str(self.config.root)
        with scratch_dir() as tmp:
            checks = (
                ("sch", "erc", ".kicad_sch"),
                ("pcb", "drc", ".kicad_pcb"),
            )
            for domain, command, suffix in checks:
                board = self._find(suffix)
                if board is None:
                    continue
                issues = self._structure_issues(board)
                if issues:
                    all_ok = False
                    outputs.append(f"{command} ({board.name}): " + "; ".join(issues))
                    continue
                report = tmp / f"{command}.json"
                result = run(
                    [
                        "kicad-cli", domain, command,
                        "--format", "json",
                        "--severity-all",
                        "-o", str(report),
                        str(board),
                    ],
                    cwd=base,
                    timeout=120,
                )
                if not result.ok and not report.exists():
                    all_ok = False
                    outputs.append(f"{command}: {result.stderr.strip()}")
                    continue
                if not report.exists():
                    all_ok = False
                    outputs.append(f"{command}: kicad-cli no generó el informe")
                    continue
                ok, summary = self._summarise(report)
                all_ok = all_ok and ok and result.ok
                status = "" if result.ok else " [kicad-cli devolvió error]"
                outputs.append(f"{command} ({board.name}): {summary}{status}")
        if not outputs:
            return CommandResult(
                False, [], 1, "", "No hay esquemáticos ni PCB en el proyecto."
            )
        return CommandResult(all_ok, ["kicad-cli", "..."], 0 if all_ok else 1, "\n".join(outputs), "")

    def system_prompt(self) -> str:
        return super().system_prompt() + (
            "\n\nEl target es un diseño PCB/KiCad. Los archivos .kicad_sch y "
            ".kicad_pcb son S-expresiones: conserva paréntesis balanceados, la "
            "cabecera '(kicad_sch' o '(kicad_pcb)' y la sección '(version ...)'. "
            "Respeta clearances, anchos de pista y asignación de pines del "
            "contexto. No cambies footprints sin justificación. Cualquier cambio "
            "debe ser verificable con ERC/DRC."
        )
