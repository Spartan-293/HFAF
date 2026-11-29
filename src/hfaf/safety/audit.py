from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SECRET_PATTERNS = re.compile(
    r"(sk-[A-Za-z0-9_\-]{8,}|ghp_[A-Za-z0-9]{10,}|"
    r"github_pat_[A-Za-z0-9_\-]{10,}|gsk_[A-Za-z0-9]{10,}|"
    r"Bearer\s+\S+|(?:api[_-]?key|token|password)\s*=\s*\S+)",
    re.IGNORECASE,
)
KEY_ENV_NAMES = ("OPENAI_API_KEY", "HFAF_CLOUD_API_KEY", "GITHUB_TOKEN")


def _secret_values() -> list[str]:
    return [
        value
        for name in KEY_ENV_NAMES
        if (value := os.environ.get(name)) and len(value) >= 8
    ]


def _redact(value: Any) -> Any:
    """Redacta secretos antes de persistir cualquier dato de auditoría."""
    if isinstance(value, str):
        result = SECRET_PATTERNS.sub("[REDACTED]", value)
        for secret in _secret_values():
            result = result.replace(secret, "[REDACTED]")
        return result
    if isinstance(value, dict):
        return {key: _redact(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_redact(item) for item in value]
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return _redact(str(value))


class AuditLog:
    """Registro append-only de prompts, parches, decisiones y resultados."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            self.path.chmod(0o600)

    def record(self, event: str, **data: Any) -> None:
        entry = _redact(
            {"ts": datetime.now(timezone.utc).isoformat(), "event": event, **data}
        )
        flags = os.O_APPEND | os.O_CREAT | os.O_WRONLY
        descriptor = os.open(self.path, flags, 0o600)
        with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def tail(self, n: int = 20) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines[-n:]]
