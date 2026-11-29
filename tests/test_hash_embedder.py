import numpy as np

from hfaf.llm.hash import HashEmbedder


def test_hash_embedder_normalizes_and_keeps_dimension() -> None:
    embedder = HashEmbedder(dim=64)
    vectors = embedder.embed(["registro SPI", "registro SPI", "cosa distinta"])
    assert len(vectors) == 3
    assert all(len(vector) == 64 for vector in vectors)
    assert np.allclose(np.linalg.norm(vectors[0]), 1.0)
    assert vectors[0] == vectors[1]
    assert vectors[0] != vectors[2]
