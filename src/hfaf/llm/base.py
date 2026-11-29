from __future__ import annotations

from typing import Protocol


class LLM(Protocol):
    """Interfaz mínima de generación."""

    def generate(
        self,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        stop: list[str] | None = None,
    ) -> str: ...


class Embedder(Protocol):
    """Interfaz mínima de embeddings (vectores ya normalizados)."""

    def embed(self, texts: list[str] | str) -> list[list[float]]: ...

    @property
    def dim(self) -> int: ...
