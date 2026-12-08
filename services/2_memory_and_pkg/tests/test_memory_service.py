"""MemoryService: cleaning, chunking and indexing behaviour."""
import importlib
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

memory_mod = importlib.import_module("services.2_memory_and_pkg.memory_service")
embedder_mod = importlib.import_module("services.2_memory_and_pkg.embeddings.bge_m3_embedder")
from common.lexical import hash_embed  # noqa: E402

DIM = 256


@pytest.fixture()
def service(monkeypatch):
    """MemoryService wired to the offline embedder instead of BGE-M3."""
    monkeypatch.setattr(
        embedder_mod.BGEM3Embedder, "get_embedding_dimension", lambda self: DIM
    )

    def fake_encode(self, texts, normalize_embeddings=True, batch_size=32):
        batch = [texts] if isinstance(texts, str) else list(texts)
        return hash_embed(batch, dim=DIM, normalize=normalize_embeddings)

    monkeypatch.setattr(embedder_mod.BGEM3Embedder, "encode", fake_encode)
    return memory_mod.MemoryService()


def test_clean_text_collapses_runs_of_whitespace(service):
    assert service.clean_text("  attention   is\n\n\nall   you need  ") == (
        "attention is\nall you need"
    )


def test_create_chunks_respects_size_and_overlap(service):
    words = [f"w{i}" for i in range(250)]
    chunks = service.create_chunks(" ".join(words), chunk_size=100, overlap=20)

    # starts at 0, 80, 160, 240 -> the last two chunks are shorter than chunk_size
    assert [len(c.split()) for c in chunks] == [100, 100, 90, 10]
    # consecutive chunks share exactly the overlap window
    assert chunks[0].split()[-20:] == chunks[1].split()[:20]
    assert chunks[1].split()[-20:] == chunks[2].split()[:20]
    # nothing is dropped: the first chunk opens the text, the last closes it
    assert chunks[0].split() == words[:100]
    assert chunks[-1].split() == words[-10:]


def test_create_chunks_on_short_text_returns_one_chunk(service):
    assert service.create_chunks("attention weighs tokens", chunk_size=100, overlap=20) == [
        "attention weighs tokens"
    ]


def test_empty_text_indexes_nothing(service):
    assert service.process_and_index_text("   ") == (0, [], [])
    assert service.qdrant.scroll_all(service.collection_name) == []


def test_process_and_index_text_stores_searchable_chunks(service):
    text = (
        "Attention replaces the recurrent bottleneck with direct connections. "
        "Queries and keys produce the scores, values carry the content. "
        "Positional encodings inject order information."
    )

    count, concepts, edges = service.process_and_index_text(text, lecture_id="lec_7")

    assert count == 1
    assert isinstance(concepts, list) and isinstance(edges, list)
    hits = service.qdrant.search(
        service.collection_name, hash_embed(["queries keys values"], dim=DIM)[0].tolist(), limit=3
    )
    assert hits, "the indexed chunk must be retrievable"
    assert hits[0].payload["lecture_id"] == "lec_7"
    assert hits[0].payload["chunk_id"] == 1
    assert "Attention" in hits[0].payload["text"]
