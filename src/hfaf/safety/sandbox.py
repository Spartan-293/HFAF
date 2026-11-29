from __future__ import annotations

import os
import signal
import subprocess
import tempfile
from dataclasses import dataclass
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


@dataclass
class CommandResult:
    ok: bool
    command: list[str]
    returncode: int
    stdout: str
    stderr: str


def _apply_limits(cpu_seconds: int, memory_mb: int, file_mb: int):
    def inner() -> None:
        import resource

        # No se aplica RLIMIT_CPU: un proceso con 2 hilos consume ~2 CPU-s por
        # segundo de reloj y se mataba antes del timeout de pared. El control
        # real es `timeout` + killpg del grupo de procesos.
        if memory_mb:
            limit = memory_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        if file_mb:
            limit = file_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_FSIZE, (limit, limit))

    return inner


def run(
    command: list[str],
    *,
    cwd: str | Path | None = None,
    timeout: int = 60,
    cpu_seconds: int = 30,
    memory_mb: int = 2048,
    extra_env: dict[str, str] | None = None,
) -> CommandResult:
    """Ejecuta un comando con entorno mínimo y límites de CPU/memoría/archivo."""
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(Path.home()),
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
    }
    if extra_env:
        env.update(extra_env)
    try:
        process = subprocess.Popen(
            command,
            cwd=str(cwd) if cwd else None,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            errors="replace",
            start_new_session=True,
            preexec_fn=_apply_limits(cpu_seconds, memory_mb, 64),
        )
    except FileNotFoundError:
        return CommandResult(False, command, 127, "", f"Comando no encontrado: {command[0]}")
    except OSError as exc:
        return CommandResult(False, command, -1, "", str(exc))

    try:
        stdout, stderr = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        # Matar todo el grupo de procesos: gcc/kicad lanzan hijos (cc1, as...).
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            stdout, stderr = process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            stdout, stderr = "", ""
        return CommandResult(
            False, command, -1, stdout, f"Timeout tras {timeout}s\n{stderr}"
        )

    return CommandResult(
        ok=process.returncode == 0,
        command=command,
        returncode=process.returncode,
        stdout=stdout,
        stderr=stderr,
    )


@contextmanager
def scratch_dir() -> Iterator[Path]:
    """Directorio temporal para artifacts de compilación/síntesis."""
    with tempfile.TemporaryDirectory(prefix="hfaf-") as name:
        yield Path(name)
