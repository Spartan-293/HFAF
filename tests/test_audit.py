import stat
from pathlib import Path


from hfaf.safety.audit import AuditLog


def test_audit_redacts_secrets_and_uses_0600(tmp_path: Path) -> None:
    log = AuditLog(tmp_path / "audit.jsonl")
    log.record("ask", question="clave sk-abcdefgh12345678", extra="Bearer token-secreto")

    raw = (tmp_path / "audit.jsonl").read_text(encoding="utf-8")
    assert "sk-abcdefgh12345678" not in raw
    assert "token-secreto" not in raw
    assert "[REDACTED]" in raw
    mode = stat.S_IMODE((tmp_path / "audit.jsonl").stat().st_mode)
    assert mode == 0o600
