from __future__ import annotations

import tempfile
from pathlib import Path

from hfaf.llm.base import LLM
from hfaf.safety.sandbox import run

SENTINEL = "<<<HFAF_RESPONSE>>>"


class LlamaCliLLM(LLM):
    """Generación mediante el binario llama-cli ya compilado en la máquina.

    Útil en CPUs sin AVX, donde los wheels precompilados de llama-cpp-python
    fallan con SIGILL. Evita además compilar el binding en cada instalación.
    """

    def __init__(
        self,
        model_path: str | Path,
        *,
        binary: str | Path = "llama-cli",
        n_ctx: int = 512,
        n_threads: int = 2,
        temperature: float = 0.1,
        max_tokens: int = 64,
        timeout: int = 420,
    ) -> None:
        self.model = Path(model_path).expanduser()
        if not self.model.is_file():
            raise FileNotFoundError(f"Modelo GGUF no encontrado: {self.model}")
        self.binary = str(binary)
        self.n_ctx = n_ctx
        self.n_threads = n_threads
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.timeout = timeout

    def generate(
        self,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        stop: list[str] | None = None,
    ) -> str:
        with tempfile.NamedTemporaryFile(
            "w", suffix=".txt", encoding="utf-8", delete=False
        ) as handle:
            # El centinela permite separar la salida generada del eco del prompt
            # y del banner de llama-cli, que no se puede desactivar del todo.
            handle.write(f"{prompt}\n\n{SENTINEL}\n")
            prompt_file = Path(handle.name)
        try:
            command = [
                self.binary,
                "-m", str(self.model),
                "-f", str(prompt_file),
                "-n", str(max_tokens or self.max_tokens),
                "-c", str(self.n_ctx),
                "-t", str(self.n_threads),
                "--temp", str(self.temperature if temperature is None else temperature),
                "--no-display-prompt",
                "--log-disable",
                "--simple-io",
                "--single-turn",
            ]
            result = run(
                command,
                timeout=self.timeout,
                cpu_seconds=self.timeout,
                memory_mb=1536,
            )
        finally:
            prompt_file.unlink(missing_ok=True)

        if not result.ok:
            raise RuntimeError(
                f"llama-cli falló (código {result.returncode}): "
                f"{result.stderr.strip() or result.stdout.strip()[:200]}"
            )
        text = result.stdout
        if SENTINEL not in text:
            raise RuntimeError("llama-cli no terminó la respuesta (salida incompleta)")
        text = text.rsplit(SENTINEL, 1)[1]
        lines = [
            line
            for line in text.splitlines()
            if line.strip()
            and not line.lstrip().startswith("[")
            and line.strip() != "Exiting..."
        ]
        return "\n".join(lines).strip()
