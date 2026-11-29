from hfaf.safety.sandbox import run


def test_run_captures_stdout() -> None:
    result = run(["echo", "hfaf-ok"])
    assert result.ok
    assert "hfaf-ok" in result.stdout


def test_run_missing_command() -> None:
    result = run(["hfaf-comando-inexistente"])
    assert not result.ok
    assert result.returncode == 127
