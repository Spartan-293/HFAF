from __future__ import annotations

from shutil import which

from hfaf.safety.sandbox import CommandResult, run
from hfaf.targets.base import Target, gather_files

SOURCE_SUFFIXES = {".c", ".h", ".cc", ".cpp", ".hpp", ".ld", ".s"}


class FirmwareTarget(Target):
    name = "firmware"

    def probe(self) -> dict[str, bool]:
        compiler = str(self.settings.get("compiler") or "gcc")
        return {
            compiler: which(compiler) is not None,
            "arm-none-eabi-gcc": which("arm-none-eabi-gcc") is not None,
            "qemu-system-arm": which("qemu-system-arm") is not None,
            "cmake": which("cmake") is not None,
        }

    def collect_files(self) -> dict[str, str]:
        dirs = tuple(self.settings.get("sources") or ["src", "include"])
        files = gather_files(self.config.root, dirs, SOURCE_SUFFIXES)
        for name in ("CMakeLists.txt", "Makefile"):
            path = self.config.root / name
            if path.is_file():
                files[name] = path.read_text(encoding="utf-8", errors="replace")[:8000]
        return files

    def check(self) -> CommandResult:
        files = self.collect_files()
        sources = [p for p in files if p.endswith((".c", ".cc", ".cpp"))]
        if not sources:
            return CommandResult(
                False, [], 1, "", "No hay archivos .c/.cpp. Configura 'sources' en hfaf.yaml."
            )
        compiler = str(self.settings.get("compiler") or "gcc")
        command = [compiler, "-fsyntax-only", "-Wall", "-Wextra"]
        for include in self.settings.get("includes") or []:
            command += ["-I", str(self.config.root / str(include))]
        command += [str(self.config.root / source) for source in sources]
        return run(command, cwd=self.config.root, timeout=120, cpu_seconds=60)

    def system_prompt(self) -> str:
        return super().system_prompt() + (
            "\n\nEl target es firmware embebido en C. Respeta los registros y tipos "
            "del fabricante que aparezcan en el contexto RAG. No uses libc dinámica "
            "si el código es bare-metal."
        )
