from pathlib import Path

import pytest

from hfaf.agent.patch import apply_patches, parse_file_blocks, render_patches, safe_path
from hfaf.targets.base import FilePatch


def test_parse_file_blocks_ignores_unsafe_paths() -> None:
    text = (
        "<<<FILE: src/main.c>>>\nint main(void) { return 0; }\n<<<END>>>\n\n"
        "<<<FILE: ../secreto.txt>>>\nmalicioso\n<<<END>>>\n\n"
        "<<<FILE: /etc/passwd>>>\nx\n<<<END>>>"
    )
    patches = parse_file_blocks(text, Path("/tmp"))
    assert [patch.path for patch in patches] == ["src/main.c"]


def test_parse_file_blocks_uses_current_content(tmp_path: Path) -> None:
    (tmp_path / "a.c").write_text("viejo\n", encoding="utf-8")
    text = "<<<FILE: a.c>>>\nnuevo\n<<<END>>>"
    patch = parse_file_blocks(text, tmp_path)[0]
    assert patch.original == "viejo\n"
    assert patch.modified == "nuevo\n"
    assert "+" in render_patches([patch])


def test_apply_patches_creates_backup(tmp_path: Path) -> None:
    target = tmp_path / "a.c"
    target.write_text("original\n", encoding="utf-8")
    patch = FilePatch("a.c", "original\n", "modificado\n")
    assert apply_patches([patch], tmp_path) == ["a.c"]
    assert target.read_text(encoding="utf-8") == "modificado\n"
    assert (tmp_path / ".hfaf" / "backups" / "a.c").read_text(encoding="utf-8") == "original\n"


def test_safe_path_rejects_traversal(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        safe_path(tmp_path, "../fuera.txt")


@pytest.mark.parametrize(
    "path", [".hfaf/audit.jsonl", "hfaf.yaml", ".github/workflows/publish.yml", ".git/config"]
)
def test_safe_path_protects_state_and_config(tmp_path: Path, path: str) -> None:
    with pytest.raises(ValueError):
        safe_path(tmp_path, path)


def test_parse_file_blocks_drops_protected_paths() -> None:
    text = (
        "<<<FILE: .hfaf/audit.jsonl>>>\nfalso\n<<<END>>>\n"
        "<<<FILE: src/main.c>>>\nint main(void){return 0;}\n<<<END>>>"
    )
    assert [p.path for p in parse_file_blocks(text, Path("/tmp"))] == ["src/main.c"]
