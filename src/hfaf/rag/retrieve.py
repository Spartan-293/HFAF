from __future__ import annotations

from hfaf.llm.base import Embedder
from hfaf.rag.store import Hit, VectorStore


def retrieve(query: str, store: VectorStore, embedder: Embedder, top_k: int = 6) -> list[Hit]:
    return store.search(query, embedder, top_k=top_k)


def format_hits(hits: list[Hit], max_chars: int = 8000) -> str:
    if not hits:
        return "(sin resultados en la base de conocimiento)"
    parts: list[str] = []
    used = 0
    for hit in hits:
        block = (
            f"--- {hit.source} [chunk {hit.index}, similitud {hit.score:.3f}] ---\n"
            f"{hit.text}"
        )
        if used + len(block) > max_chars:
            break
        parts.append(block)
        used += len(block) + 2
    return "\n\n".join(parts)
