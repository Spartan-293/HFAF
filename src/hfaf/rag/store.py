from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from hfaf.llm.base import Embedder


@dataclass
class Chunk:
    source: str
    kind: str
    index: int
    text: str


@dataclass
class Hit:
    source: str
    kind: str
    index: int
    text: str
    score: float


class VectorStore:
    """Store vectorial embebido: SQLite + similitud coseno con numpy."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL,
                kind TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                text TEXT NOT NULL,
                embedding BLOB NOT NULL
            )
            """
        )
        self._conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_documents_source ON documents(source)"
        )
        self._conn.commit()
        self._version = 0
        self._cache_key: tuple[int, int, int] | None = None
        self._cached_rows: list[tuple] | None = None
        self._cached_matrix: np.ndarray | None = None

    def clear(self) -> None:
        self._conn.execute("DELETE FROM documents")
        self._conn.commit()
        self._version += 1

    def add(self, chunks: list[Chunk], embedder: Embedder, batch_size: int = 32) -> int:
        if not chunks:
            return 0
        inserted = 0
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            vectors = embedder.embed([chunk.text for chunk in batch])
            for chunk, vector in zip(batch, vectors):
                blob = np.asarray(vector, dtype=np.float32).tobytes()
                self._conn.execute(
                    "INSERT INTO documents (source, kind, chunk_index, text, embedding) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (chunk.source, chunk.kind, chunk.index, chunk.text, blob),
                )
                inserted += 1
        self._conn.commit()
        self._version += 1
        return inserted

    def search(self, query: str, embedder: Embedder, top_k: int = 5) -> list[Hit]:
        rows = self._conn.execute(
            "SELECT source, kind, chunk_index, text, embedding FROM documents"
        ).fetchall()
        if not rows:
            return []
        vector = np.asarray(embedder.embed(query)[0], dtype=np.float32)

        count, max_id = self._conn.execute(
            "SELECT COUNT(*), COALESCE(MAX(id), 0) FROM documents"
        ).fetchone()
        key = (self._version, count, max_id)
        if self._cache_key != key or self._cached_matrix is None:
            self._cached_rows = rows
            self._cached_matrix = np.stack(
                [np.frombuffer(row[4], dtype=np.float32) for row in rows]
            )
            self._cache_key = key
        rows = self._cached_rows or rows
        matrix = self._cached_matrix
        if matrix.shape[1] != vector.shape[0]:
            raise ValueError(
                "Dimensión de embeddings inconsistente; ejecuta 'hfaf ingest' de nuevo."
            )
        scores = matrix @ vector
        best = np.argsort(-scores)[:top_k]
        return [
            Hit(
                source=rows[i][0],
                kind=rows[i][1],
                index=rows[i][2],
                text=rows[i][3],
                score=float(scores[i]),
            )
            for i in best
        ]

    def stats(self) -> dict[str, object]:
        total, sources = self._conn.execute(
            "SELECT COUNT(*), COUNT(DISTINCT source) FROM documents"
        ).fetchone()
        return {"documents": total, "sources": sources}

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> VectorStore:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
