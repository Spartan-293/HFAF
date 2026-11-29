from __future__ import annotations

from pathlib import Path

from hfaf.llm.base import Embedder, LLM

DEFAULT_STOP = ["<|im_end|>", "</s>", "<|endoftext|>"]


def _check_model(path: str | Path) -> Path:
    model = Path(path).expanduser()
    if not model.is_file():
        raise FileNotFoundError(f"Modelo GGUF no encontrado: {model}")
    return model


def _import_llama():
    try:
        from llama_cpp import Llama
    except ImportError as exc:  # pragma: no cover - depende del entorno
        raise RuntimeError(
            "llama-cpp-python no está instalado. Ejecuta: pip install llama-cpp-python"
        ) from exc
    return Llama


class LlamaLLM(LLM):
    """Generación local con llama-cpp-python."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        n_ctx: int = 8192,
        n_threads: int = 0,
        temperature: float = 0.2,
        max_tokens: int = 1024,
        verbose: bool = False,
    ) -> None:
        Llama = _import_llama()
        model = _check_model(model_path)
        self._model = Llama(
            model_path=str(model),
            n_ctx=n_ctx,
            n_threads=n_threads or None,
            verbose=verbose,
        )
        self.temperature = temperature
        self.max_tokens = max_tokens

    def generate(
        self,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        stop: list[str] | None = None,
    ) -> str:
        response = self._model.create_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens or self.max_tokens,
            temperature=self.temperature if temperature is None else temperature,
            stop=stop if stop is not None else DEFAULT_STOP,
        )
        return response["choices"][0]["message"]["content"].strip()


class LlamaEmbedder(Embedder):
    """Embeddings locales usando el mismo runtime GGUF."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        n_ctx: int = 512,
        n_threads: int = 0,
    ) -> None:
        Llama = _import_llama()
        model = _check_model(model_path)
        self._model = Llama(
            model_path=str(model),
            embedding=True,
            n_ctx=n_ctx,
            n_threads=n_threads or None,
            verbose=False,
        )
        self._dim: int | None = None

    def embed(self, texts: list[str] | str) -> list[list[float]]:
        import numpy as np

        batch = [texts] if isinstance(texts, str) else list(texts)
        vectors = self._model.embed(batch)
        result: list[list[float]] = []
        for vector in vectors:
            array = np.asarray(vector, dtype=np.float32)
            norm = float(np.linalg.norm(array))
            result.append((array / norm if norm else array).tolist())
        return result

    @property
    def dim(self) -> int:
        if self._dim is None:
            self._dim = len(self.embed("dim")[0])
        return self._dim
