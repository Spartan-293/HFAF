from __future__ import annotations

import difflib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from hfaf.config import ProjectConfig
from hfaf.safety.sandbox import CommandResult


@dataclass
class FilePatch:
    path: str
    original: str
    modified: str

    def diff(self) -> str:
        return "".join(
            difflib.unified_diff(
                self.original.splitlines(keepends=True),
                self.modified.splitlines(keepends=True),
                fromfile=f"a/{self.path}",
                tofile=f"b/{self.path}",
            )
        )

    @property
    def is_empty(self) -> bool:
        return self.original == self.modified


def gather_files(
    root: Path,
    directories: list[str] | tuple[str, ...],
    suffixes: set[str],
    *,
    limit: int = 40,
    max_chars: int = 12000,
) -> dict[str, str]:
    """Lee archivos de los directorios indicados (o de la raíz si no hay)."""
    candidates: list[Path] = []
    for directory in directories or ["."]:
        base = root / directory
        if base.is_file():
            candidates.append(base)
        elif base.is_dir():
            for path in base.rglob("*"):
                if path.is_file() and path.suffix.lower() in suffixes:
                    candidates.append(path)
    result: dict[str, str] = {}
    for path in sorted(set(candidates))[:limit]:
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        result[str(path.relative_to(root))] = text[:max_chars]
    return result


class Target(ABC):
    name = "target"

    def __init__(self, config: ProjectConfig) -> None:
        self.config = config
        self.settings = dict(config.targets.get(self.name) or {})

    @abstractmethod
    def probe(self) -> dict[str, bool]:
        """Estado de las herramientas necesarias."""

    @abstractmethod
    def collect_files(self) -> dict[str, str]:
        """Archivos de contexto para el modelo."""

    @abstractmethod
    def check(self) -> CommandResult:
        """Compilación / lint / síntesis / DRC."""

    def sim(self, testbench: str | None = None) -> CommandResult:
        return CommandResult(
            False, [], 1, "", f"'{self.name}' no tiene simulación configurada."
        )

    def system_prompt(self) -> str:
        return (
            "Eres un ingeniero senior de hardware y firmware. Responde SOLO con el "
            "código modificado usando este formato, sin texto adicional:\n\n"
            "<<<FILE: ruta/archivo.c>>>\ncontenido completo del archivo\n<<<END>>>\n\n"
            "Puedes incluir varios bloques. No inventes APIs de las que no tengas "
            "evidencia en el contexto. Mantén el estilo existente."
        )
