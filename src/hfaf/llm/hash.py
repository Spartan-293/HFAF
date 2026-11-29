from __future__ import annotations

import re
import zlib

import numpy as np

from hfaf.llm.base import Embedder


class HashEmbedder(Embedder):
    """Embeddings léxicos por hashing de n-gramas: rápidos y sin modelo.

    No captura sinonimia, pero en CPUs muy lentas evita cargar un segundo
    modelo y mantiene el RAG operativo con coste prácticamente nulo.
    """

    def __init__(self, dim: int = 256, ngram: int = 3) -> None:
        self._dim = dim
        self.ngram = ngram

    @property
    def dim(self) -> int:
        return self._dim

    def embed(self, texts: list[str] | str) -> list[list[float]]:
        batch = [texts] if isinstance(texts, str) else texts
        result: list[list[float]] = []
        for text in batch:
            vector = np.zeros(self._dim, dtype=np.float32)
            clean = re.sub(r"\s+", " ", text.lower()).strip()
            grams = [
                clean[i : i + self.ngram]
                for i in range(max(0, len(clean) - self.ngram + 1))
            ] or [clean]
            for gram in grams:
                vector[zlib.crc32(gram.encode("utf-8")) % self._dim] += 1.0
            norm = float(np.linalg.norm(vector))
            result.append((vector / norm if norm else vector).tolist())
        return result
