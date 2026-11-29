from __future__ import annotations

import re
from pathlib import Path
from shutil import which

from hfaf.safety.sandbox import CommandResult, run, scratch_dir
from hfaf.targets.base import Target, gather_files

HDL_SUFFIXES = {".v", ".sv", ".vh", ".svh", ".vhd", ".vhdl"}


class HDLTarget(Target):
    name = "hdl"

    def probe(self) -> dict[str, bool]:
        return {
            tool: which(tool) is not None
            for tool in ("verilator", "iverilog", "vvp", "yosys", "nextpnr-ice40")
        }

    def collect_files(self) -> dict[str, str]:
        directory = str(self.settings.get("source_dir") or "hdl")
        return gather_files(self.config.root, (directory,), HDL_SUFFIXES)

    def _hdl_files(self, *, skip_testbenches: bool = False) -> list[str]:
        """Devuelve los fuentes HDL; opcionalmente excluye los testbenches."""
        base = str(self.settings.get("source_dir") or "hdl")
        files = self.collect_files()
        result: list[str] = []
        for path, text in files.items():
            if not path.endswith(tuple(HDL_SUFFIXES)):
                continue
            is_testbench = re.search(r"\bmodule\s+tb\b", text) or Path(
                path
            ).stem.lower().startswith(("tb_", "testbench"))
            if skip_testbenches and is_testbench:
                continue
            result.append(str(self.config.root / path))
        return result or [str(self.config.root / base)]

    def check(self) -> CommandResult:
        # El lint de síntesis no debe incluir testbenches (retardos,
        # $display, etc.); el módulo 'tb' se reserva para la simulación.
        files = self._hdl_files(skip_testbenches=True)
        simulator = str(self.settings.get("simulator") or "verilator")
        if which("verilator") and simulator == "verilator":
            return run(
                ["verilator", "--lint-only", "-Wall", *files],
                cwd=self.config.root,
                timeout=120,
                cpu_seconds=60,
            )
        if which("iverilog"):
            return run(
                ["iverilog", "-tnull", "-g2012", *files],
                cwd=self.config.root,
                timeout=120,
                cpu_seconds=60,
            )
        return CommandResult(
            False,
            [],
            127,
            "",
            "Falta toolchain HDL. Instala oss-cad-suite (Verilator/Yosys) o iverilog.",
        )

    def sim(self, testbench: str | None = None) -> CommandResult:
        if not which("iverilog") or not which("vvp"):
            return CommandResult(
                False, [], 127, "", "Para simular necesitas iverilog y vvp."
            )
        files = self._hdl_files()
        top = "tb"
        if testbench:
            tb_path = str((self.config.root / testbench).resolve())
            known = {str(Path(path).resolve()) for path in files}
            if tb_path not in known:
                files.append(tb_path)
            try:
                source = (self.config.root / testbench).read_text(
                    encoding="utf-8", errors="replace"
                )
            except OSError:
                source = ""
            module = re.search(r"\bmodule\s+(\w+)", source)
            if module:
                top = module.group(1)
        with scratch_dir() as tmp:
            binary = tmp / "sim.vvp"
            compile_result = run(
                ["iverilog", "-g2012", "-s", top, "-o", str(binary), *files],
                cwd=self.config.root,
                timeout=120,
            )
            if not compile_result.ok:
                return compile_result
            return run(["vvp", str(binary)], cwd=self.config.root, timeout=120)

    def system_prompt(self) -> str:
        return super().system_prompt() + (
            "\n\nEl target es HDL sintetizable. Evita delays no sintetizables, "
            "latches inadvertidos y señales multidriver. Incluye always_ff/always_comb "
            "cuando corresponda."
        )
