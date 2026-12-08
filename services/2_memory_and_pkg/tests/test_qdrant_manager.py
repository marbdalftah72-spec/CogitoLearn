"""QdrantManager: collection lifecycle and round-trip search."""
import importlib
import sys
from pathlib import Path

import pytest
from qdrant_client.http import models

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

qdrant_mod = importlib.import_module("services.2_memory_and_pkg.vector_stores.qdrant_manager")
QdrantManager = qdrant_mod.QdrantManager


@pytest.fixture()
def manager():
    return QdrantManager()  # no url -> in-memory instance


def _point(point_id, vector, chunk_id):
    return models.PointStruct(
        id=point_id,
        vector=vector,
        payload={"chunk_id": chunk_id, "text": f"chunk {chunk_id}", "lecture_id": "lec"},
    )


def test_ensure_collection_is_idempotent(manager):
    manager.ensure_collection("c1", vector_size=4)
    manager.ensure_collection("c1", vector_size=4)
    names = [c.name for c in manager.client.get_collections().collections]
    assert names.count("c1") == 1


def test_collection_is_recreated_when_the_dimension_changes(manager):
    manager.ensure_collection("c1", vector_size=8)
    manager.upsert_points("c1", [_point("00000000-0000-0000-0000-000000000001", [1.0] * 8, 1)])

    manager.ensure_collection("c1", vector_size=4)

    assert manager._existing_vector_size("c1") == 4
    assert manager.scroll_all("c1") == []  # stale vectors are dropped, not kept mismatched


def test_upsert_and_search_roundtrip(manager):
    manager.ensure_collection("c1", vector_size=2)
    manager.upsert_points(
        "c1",
        [
            _point("00000000-0000-0000-0000-00000000000a", [1.0, 0.0], 1),
            _point("00000000-0000-0000-0000-00000000000b", [0.0, 1.0], 2),
        ],
    )

    hits = manager.search("c1", [1.0, 0.0], limit=1)

    assert len(hits) == 1
    assert hits[0].payload["chunk_id"] == 1


def test_search_honours_the_score_threshold(manager):
    manager.ensure_collection("c1", vector_size=2)
    manager.upsert_points("c1", [_point("00000000-0000-0000-0000-00000000000a", [0.0, 1.0], 1)])

    assert manager.search("c1", [1.0, 0.0], limit=1, score_threshold=0.5) == []


def test_scroll_all_is_ordered_by_chunk_id(manager):
    manager.ensure_collection("c1", vector_size=2)
    manager.upsert_points(
        "c1",
        [
            _point("00000000-0000-0000-0000-000000000003", [1.0, 0.0], 3),
            _point("00000000-0000-0000-0000-000000000001", [1.0, 0.0], 1),
            _point("00000000-0000-0000-0000-000000000002", [1.0, 0.0], 2),
        ],
    )

    assert [p.payload["chunk_id"] for p in manager.scroll_all("c1")] == [1, 2, 3]
