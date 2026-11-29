from __future__ import annotations

import re
import shutil
from pathlib import Path

from hfaf.targets.base import FilePatch

BLOCK_RE = re.compile(
    r"<<<FILE:\s*(?P<path>[^\n>]+?)\s*>>>\s*\n(?P<body>.*?)\n<<<END>>>",
    re.DOTALL,
)
DENIED_DIRS = {".hfaf", ".git", ".github"}
DENIED_FILES = {"hfaf.yaml"}


def _contained_path(root: Path, relative: str) -> Path:
    base = root.resolve()
    target = (base / relative).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"Ruta fuera del proyecto: {relative}")
    return target


def safe_path(root: Path, relative: str) -> Path:
    """Resuelve una ruta, garantiza que no salga de `root` y protege el estado."""
    path = Path(relative)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ValueError(f"Ruta no permitida: {relative}")
    target = _contained_path(root, relative)
    resolved = target.relative_to(root.resolve())
    if (
        any(part in DENIED_DIRS for part in resolved.parts)
        or resolved.name in DENIED_FILES
    ):
        raise ValueError(f"Ruta de estado/config protegida: {relative}")
    return target


def parse_file_blocks(text: str, root: Path | None = None) -> list[FilePatch]:
    """Extrae bloques <<<FILE: ...>>> ... <<<END>>> del texto del modelo."""
    patches: list[FilePatch] = []
    for match in BLOCK_RE.finditer(text):
        path = match.group("path").strip()
        try:
            safe_path(root or Path("."), path)
        except ValueError:
            continue
        body = match.group("body").rstrip("\n") + "\n"
        original = ""
        if root is not None:
            current = safe_path(root, path)
            if current.is_file():
                original = current.read_text(encoding="utf-8", errors="replace")
        if original != body:
            patches.append(FilePatch(path, original, body))
    return patches


def render_patches(patches: list[FilePatch]) -> str:
    return "\n".join(patch.diff() for patch in patches if not patch.is_empty)


def serialise(patches: list[FilePatch]) -> str:
    """Formato portable para 'hfaf apply'."""
    blocks = []
    for patch in patches:
        blocks.append(f"<<<FILE: {patch.path}>>>\n{patch.modified.rstrip()}\n<<<END>>>")
    return "\n\n".join(blocks) + "\n"


def apply_patches(patches: list[FilePatch], root: Path, *, backup: bool = True) -> list[str]:
    applied: list[str] = []
    for patch in patches:
        if patch.is_empty:
            continue
        destination = safe_path(root, patch.path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if backup and destination.is_file():
            # Ruta interna: se valida el confinamiento, no la denylist de estado.
            copy = _contained_path(root, f".hfaf/backups/{patch.path}")
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(destination, copy)
        destination.write_text(patch.modified, encoding="utf-8")
        applied.append(str(destination.relative_to(root)))
    return applied
