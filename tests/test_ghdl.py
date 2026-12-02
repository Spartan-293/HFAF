from __future__ import annotations

from pathlib import Path

import pytest

from hfaf.config import ProjectConfig
from hfaf.safety.sandbox import CommandResult
from hfaf.targets import ghdl as ghdl_module
from hfaf.targets.base import Target
from hfaf.targets.ghdl import GhdlTarget


def _target(root: Path, source_dir: str = "vhdl") -> GhdlTarget:
    return GhdlTarget(
        ProjectConfig(root=root, targets={"ghdl": {"source_dir": source_dir}})
    )


def _write_sources(root: Path, directory: str = "vhdl") -> None:
    base = root / directory
    base.mkdir(exist_ok=True)
    (base / "counter.vhd").write_text(
        "library ieee;\nuse ieee.std_logic_1164.all;\n"
        "entity counter is end entity counter;\n",
        encoding="utf-8",
    )
    (base / "tb_counter.vhd").write_text(
        "entity tb_counter is end entity tb_counter;\n", encoding="utf-8"
    )
    (base / "notas.md").write_text("no es VHDL", encoding="utf-8")


def _fake_run(
    calls: list[tuple[list[str], dict]], *, version: int = 4, ok: bool = True
):
    def run(command: list[str], **kwargs):
        calls.append((list(command), dict(kwargs)))
        if command == ["ghdl", "--version"]:
            return CommandResult(True, command, 0, f"GHDL {version}.0.0", "")
        if ok:
            return CommandResult(True, command, 0, "PASS", "")
        return CommandResult(False, command, 1, "", "error de sintaxis")

    return run


@pytest.mark.parametrize(
    "found, expected", [("/usr/bin/ghdl", True), (None, False)]
)
def test_probe_detects_ghdl(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, found, expected: bool
) -> None:
    monkeypatch.setattr(ghdl_module, "which", lambda tool: found)
    assert _target(tmp_path).probe() == {"ghdl": expected}


@pytest.mark.parametrize("source_dir", ["vhdl", "rtl"])
def test_collect_files_only_reads_vhdl_from_configured_dir(
    tmp_path: Path, source_dir: str
) -> None:
    _write_sources(tmp_path, source_dir)
    other = tmp_path / "hdl"
    other.mkdir()
    (other / "ignored.vhd").write_text("entity ignored is end;", encoding="utf-8")

    files = _target(tmp_path, source_dir).collect_files()

    assert set(files) == {
        f"{source_dir}/counter.vhd",
        f"{source_dir}/tb_counter.vhd",
    }
    assert "entity counter" in files[f"{source_dir}/counter.vhd"]


def test_check_without_ghdl_is_actionable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(ghdl_module, "which", lambda tool: None)

    def forbidden(*args, **kwargs):
        raise AssertionError("run no debe ejecutarse sin ghdl")

    monkeypatch.setattr(ghdl_module, "run", forbidden)
    target = _target(tmp_path)

    for result in (target.check(), target.sim()):
        assert not result.ok
        assert result.returncode == 127
        assert "GHDL" in result.stderr
        assert "instal" in result.stderr.lower()


@pytest.mark.parametrize(
    "version, expected_prefix",
    [
        (4, ["ghdl", "-s", "--std=08"]),
        (3, ["ghdl", "--std=08", "-s"]),
    ],
)
def test_check_analyses_syntax_without_testbenches(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, version: int, expected_prefix: list[str]
) -> None:
    _write_sources(tmp_path)
    monkeypatch.setattr(ghdl_module, "which", lambda tool: "/usr/bin/ghdl")
    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(ghdl_module, "run", _fake_run(calls, version=version))

    result = _target(tmp_path).check()

    assert result.ok
    assert result.stdout == "PASS"
    analysis = [command for command, _ in calls if "-s" in command]
    assert len(analysis) == 1
    assert analysis[0][:3] == expected_prefix
    assert any(arg.endswith("counter.vhd") for arg in analysis[0])
    assert not any(arg.endswith("tb_counter.vhd") for arg in analysis[0])
    assert calls[-1][1]["timeout"] == 120
    assert calls[-1][1]["cpu_seconds"] == 60


def test_check_propagates_ghdl_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _write_sources(tmp_path)
    monkeypatch.setattr(ghdl_module, "which", lambda tool: "/usr/bin/ghdl")
    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(ghdl_module, "run", _fake_run(calls, ok=False))

    result = _target(tmp_path).check()

    assert not result.ok
    assert result.returncode == 1
    assert "error de sintaxis" in result.stderr


@pytest.mark.parametrize("testbench", [None, "vhdl/tb_counter.vhd"])
def test_sim_analyze_elaborate_and_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, testbench: str | None
) -> None:
    _write_sources(tmp_path)
    monkeypatch.setattr(ghdl_module, "which", lambda tool: "/usr/bin/ghdl")
    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(ghdl_module, "run", _fake_run(calls))

    result = _target(tmp_path).sim(testbench)

    assert result.ok
    assert result.stdout == "PASS"
    analyze = [c for c, _ in calls if "-a" in c]
    elaborate = [c for c, _ in calls if "-e" in c]
    run = [c for c, _ in calls if "-r" in c]
    assert len(analyze) == len(elaborate) == len(run) == 1
    assert "--std=08" in analyze[0]
    assert any(arg.endswith("counter.vhd") for arg in analyze[0])
    assert any(arg.endswith("tb_counter.vhd") for arg in analyze[0])
    assert elaborate[0][-1] == "tb_counter"
    assert run[0][-1] == "tb_counter"
    for command, kwargs in calls:
        if command == ["ghdl", "--version"]:
            continue
        assert kwargs["timeout"] == 120
        assert Path(kwargs["cwd"]).name.startswith("hfaf-")


def test_sim_stops_when_analyze_fails(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    _write_sources(tmp_path)
    monkeypatch.setattr(ghdl_module, "which", lambda tool: "/usr/bin/ghdl")
    calls: list[tuple[list[str], dict]] = []
    monkeypatch.setattr(ghdl_module, "run", _fake_run(calls, ok=False))

    result = _target(tmp_path).sim("vhdl/tb_counter.vhd")

    assert not result.ok
    assert [c for c, _ in calls if "-a" in c]
    assert not [c for c, _ in calls if "-e" in c or "-r" in c]


def test_system_prompt_extends_base(tmp_path: Path) -> None:
    target = _target(tmp_path)
    assert target.system_prompt().startswith(Target.system_prompt(target))
    assert "VHDL" in target.system_prompt()
    assert "numeric_std" in target.system_prompt()
