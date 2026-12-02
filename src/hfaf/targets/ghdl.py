from __future__ import annotations

import re
from pathlib import Path
from shutil import which

from hfaf.config import ProjectConfig
from hfaf.safety.sandbox import CommandResult, run, scratch_dir
from hfaf.targets.base import Target, gather_files

VHDL_SUFFIXES = {".vhd", ".vhdl"}
_ENTITY_RE = re.compile(r"\bentity\s+(\w+)\s+is", re.IGNORECASE)

INSTALL_HINT = (
    "Falta GHDL. Instálalo en userspace (sin sudo), p. ej.: "
    "apt-get download ghdl ghdl-common ghdl-mcode && "
    "dpkg-deb -x 'ghdl*.deb' ~/.hfaf-tools/root y añade un wrapper "
    "~/.local/bin/ghdl; o instala el paquete 'ghdl' del sistema."
)


class GhdlTarget(Target):
    name = "ghdl"

    def __init__(self, config: ProjectConfig) -> None:
        super().__init__(config)
        self._version: int | None = None

    def probe(self) -> dict[str, bool]:
        return {"ghdl": which("ghdl") is not None}

    def _major_version(self) -> int:
        """GHDL 4+ espera `ghdl COMANDO [OPCIONES]`; las versiones anteriores, al revés."""
        if self._version is None:
            result = run(["ghdl", "--version"], timeout=15, cpu_seconds=10)
            text = result.stdout + result.stderr
            match = re.search(r"\bGHDL\s+(\d+)", text)
            self._version = int(match.group(1)) if match else 4
        return self._version

    def _ghdl(self, command: str, *args: str) -> list[str]:
        std = f"--std={self._std()}"
        if self._major_version() >= 4:
            return ["ghdl", command, std, *args]
        return ["ghdl", std, command, *args]

    def collect_files(self) -> dict[str, str]:
        directory = str(self.settings.get("source_dir") or "vhdl")
        return gather_files(self.config.root, (directory,), VHDL_SUFFIXES)

    def _std(self) -> str:
        return str(self.settings.get("std") or "08")

    def _vhdl_files(self, *, skip_testbenches: bool = False) -> list[str]:
        """Fuentes VHDL; opcionalmente excluye los testbenches para síntesis."""
        base = str(self.settings.get("source_dir") or "vhdl")
        result: list[str] = []
        for path, text in self.collect_files().items():
            if not path.lower().endswith(tuple(VHDL_SUFFIXES)):
                continue
            is_testbench = bool(
                re.search(r"\bentity\s+tb\b", text, re.IGNORECASE)
                or Path(path).stem.lower().startswith(("tb_", "testbench"))
                or Path(path).stem.lower().endswith("_tb")
            )
            if skip_testbenches and is_testbench:
                continue
            result.append(str(self.config.root / path))
        return result or [str(self.config.root / base)]

    def _top(self, files: list[str], testbench: str | None) -> str:
        """Elige la entidad top del testbench, con heurística por nombre."""
        candidates: list[str] = []
        paths = [*files]
        if testbench:
            # Priorizar el archivo indicado: suele contener varias entidades.
            tb_path = str((self.config.root / testbench).resolve())
            paths = [tb_path, *(p for p in paths if str(Path(p).resolve()) != tb_path)]
        for path in paths:
            try:
                source = Path(path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            entities = _ENTITY_RE.findall(source)
            if testbench and entities:
                # Dentro del testbench, el entity que empieza por tb es el top.
                for entity in entities:
                    name = entity.lower()
                    if name.startswith(("tb", "testbench")) or name.endswith("_tb"):
                        return entity
                return entities[0]
            candidates.extend(entities)
        for entity in candidates:
            name = entity.lower()
            if name.startswith(("tb", "testbench")) or name.endswith("_tb"):
                return entity
        return candidates[0] if candidates else "tb"

    def _files_with_testbench(self, testbench: str | None) -> list[str]:
        files = self._vhdl_files()
        if testbench:
            tb_path = str((self.config.root / testbench).resolve())
            if tb_path not in {str(Path(p).resolve()) for p in files}:
                files.append(tb_path)
        return files

    def check(self) -> CommandResult:
        if which("ghdl") is None:
            return CommandResult(False, [], 127, "", INSTALL_HINT)
        # ghdl -s comprueba la sintaxis sin elaborar: los testbenches con
        # wait/after no son sintetizables y se excluyen de esta comprobación.
        files = self._vhdl_files(skip_testbenches=True)
        with scratch_dir() as tmp:
            return run(
                self._ghdl("-s", *files), cwd=tmp, timeout=120, cpu_seconds=60
            )

    def sim(self, testbench: str | None = None) -> CommandResult:
        if which("ghdl") is None:
            return CommandResult(False, [], 127, "", INSTALL_HINT)
        files = self._files_with_testbench(testbench)
        top = self._top(files, testbench)
        # Todos los artifacts (work-obj*.cf, workspace, etc.) van al scratch.
        with scratch_dir() as tmp:
            analyze = run(
                self._ghdl("-a", *files), cwd=tmp, timeout=120, cpu_seconds=60
            )
            if not analyze.ok:
                return analyze
            elaborate = run(
                self._ghdl("-e", top), cwd=tmp, timeout=120, cpu_seconds=60
            )
            if not elaborate.ok:
                return elaborate
            return run(
                self._ghdl("-r", top), cwd=tmp, timeout=120, cpu_seconds=60
            )

    def system_prompt(self) -> str:
        return super().system_prompt() + (
            "\n\nEl target es VHDL sintetizable. Declara explícitamente "
            "'library ieee; use ieee.std_logic_1164.all; use ieee.numeric_std.all;' "
            "y usa numeric_std (unsigned/signed), no std_logic_arith ni "
            "std_logic_unsigned. No uses wait, after ni retardos en la lógica "
            "sintetizable: los procesos relojados deben usar rising_edge(clk) con "
            "reset síncrono o asíncrono. Asigna todas las señales en procesos "
            "combinacionales para evitar latches inadvertidos, evita múltiples "
            "conductores y usa entity/architecture pareadas. Restringe wait/after, "
            "report y std.env.stop a los testbenches (VHDL-2008)."
        )
