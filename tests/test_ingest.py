from hfaf.rag.ingest import chunk_text


def test_chunk_text_splits_and_overlaps() -> None:
    text = "\n".join(f"linea {i}" for i in range(100))
    chunks = chunk_text(text, size=60, overlap=20)
    assert len(chunks) > 1
    assert all(len(chunk) <= 80 for chunk in chunks)
    assert "linea 0" in chunks[0]
    assert chunks[-1].strip().endswith("linea 99")


def test_chunk_text_ignores_empty() -> None:
    assert chunk_text("   \n\n") == []
