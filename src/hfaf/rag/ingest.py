from __future__ import annotations

from pathlib import Path

from hfaf.llm.base import Embedder
from hfaf.rag.store import Chunk, VectorStore

TEXT_EXTENSIONS = {
    ".c", ".h", ".cc", ".cpp", ".hpp", ".py", ".rs", ".v", ".sv", ".vhd",
    ".md", ".rst", ".txt", ".json", ".yaml", ".yml", ".toml", ".kicad_sch",
    ".kicad_pcb", ".net", ".cmake", ".mk", ".ld",
}
SKIP_DIRS = {
    ".git", ".hfaf", ".venv", "venv", "__pycache__", "node_modules",
    "build", "dist", ".mypy_cache", ".pytest_cache", "models",
}
MAX_FILE_BYTES = 5 * 1024 * 1024
DENY_NAMES = {
    "hfaf.yaml", "credentials.json", "credentials.yaml", ".env", ".env.local",
    "secrets.json", "secret.key", "api_key.txt", "token.txt", "password.txt",
    "service_account.json",
}
DENY_PREFIXES = ("credentials", "id_rsa", "private_key")


def _is_denied(path: Path) -> bool:
    name = path.name.lower()
    return (
        name in DENY_NAMES
        or name.startswith(".env")
        or name.startswith(DENY_PREFIXES)
    )


def chunk_text(text: str, size: int = 900, overlap: int = 150) -> list[str]:
    """Divide por líneas conservando cierto solapamiento entre chunks."""
    if not text.strip():
        return []
    lines = [line.rstrip() for line in text.splitlines()]
    chunks: list[str] = []
    current: list[str] = []
    length = 0

    for line in lines:
        if len(line) > size:
            if current:
                chunks.append("\n".join(current))
                current, length = [], 0
            for start in range(0, len(line), size - overlap):
                piece = line[start : start + size]
                chunks.append(piece)
                if start + size >= len(line):
                    break
            continue
        if current and length + len(line) + 1 > size:
            chunks.append("\n".join(current))
            kept: list[str] = []
            kept_len = 0
            for previous in reversed(current):
                if kept_len + len(previous) + 1 > overlap:
                    break
                kept.insert(0, previous)
                kept_len += len(previous) + 1
            current, length = kept, kept_len
        current.append(line)
        length += len(line) + 1

    if current and "\n".join(current).strip():
        chunks.append("\n".join(current))
    return chunks


def _read_text(path: Path) -> list[tuple[str, str]]:
    """Devuelve (etiqueta_de_página, texto)."""
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("Para PDFs instala pypdf") from exc
        pages: list[tuple[str, str]] = []
        reader = PdfReader(str(path))
        for number, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            if text.strip():
                pages.append((f"p{number}", text))
        return pages
    return [("", path.read_text(encoding="utf-8", errors="replace"))]


def ingest(
    root: str | Path,
    store: VectorStore,
    embedder: Embedder,
    *,
    chunk_size: int = 900,
    overlap: int = 150,
    replace: bool = True,
) -> int:
    """Indexa archivos de texto y PDFs. Devuelve el número de chunks insertados."""
    base = Path(root).expanduser().resolve()
    if not base.exists():
        raise FileNotFoundError(f"Ruta no encontrada: {base}")
    if replace:
        store.clear()

    files: list[Path] = []
    if base.is_file():
        files = [] if _is_denied(base) else [base]
    else:
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            relative_parts = path.relative_to(base).parts
            if any(
                part in SKIP_DIRS or part.startswith(".")
                for part in relative_parts
            ):
                continue
            if path.stat().st_size > MAX_FILE_BYTES:
                continue
            if _is_denied(path):
                continue
            if path.suffix.lower() in TEXT_EXTENSIONS or path.suffix.lower() == ".pdf":
                files.append(path)

    chunks: list[Chunk] = []
    for path in sorted(files):
        try:
            pages = _read_text(path)
        except (OSError, RuntimeError, ValueError):
            continue
        relative = str(path.relative_to(base.parent)) if base.is_dir() else path.name
        kind = path.suffix.lower().lstrip(".") or "text"
        for page_label, text in pages:
            source = f"{relative}#{page_label}" if page_label else relative
            for index, piece in enumerate(chunk_text(text, chunk_size, overlap)):
                chunks.append(Chunk(source, kind, index, piece))

    return store.add(chunks, embedder)
