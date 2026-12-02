from pathlib import Path

from hfaf.rag.store import Chunk, VectorStore


class FakeEmbedder:
    dim = 16

    def embed(self, texts):
        import numpy as np

        batch = [texts] if isinstance(texts, str) else texts
        vectors = []
        for text in batch:
            vector = np.zeros(self.dim, dtype=np.float32)
            for char in text.lower():
                vector[ord(char) % self.dim] += 1.0
            norm = np.linalg.norm(vector)
            vectors.append((vector / norm if norm else vector).tolist())
        return vectors


def test_cache_invalidates_when_another_store_writes(tmp_path: Path) -> None:
    embedder = FakeEmbedder()
    path = tmp_path / "index.sqlite3"
    with VectorStore(path) as first, VectorStore(path) as second:
        first.add([Chunk("a.txt", "txt", 0, "contenido alfa")], embedder)
        assert first.search("alfa", embedder)[0].source == "a.txt"
        second.clear()
        second.add([Chunk("b.txt", "txt", 0, "contenido beta")], embedder)
        assert first.search("beta", embedder)[0].source == "b.txt"


def test_add_and_search(tmp_path: Path) -> None:
    embedder = FakeEmbedder()
    with VectorStore(tmp_path / "index.sqlite3") as store:
        store.add(
            [
                Chunk("datasheet.pdf#p1", "pdf", 0, "SPI configuration registers"),
                Chunk("main.c", "c", 0, "int main(void) { return 0; }"),
            ],
            embedder,
        )
        hits = store.search("SPI configuration", embedder, top_k=1)
        assert len(hits) == 1
        assert hits[0].source == "datasheet.pdf#p1"
        assert store.stats()["documents"] == 2
