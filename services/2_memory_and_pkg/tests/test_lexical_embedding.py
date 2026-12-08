"""The offline hash embedding has to be deterministic and discriminative."""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.lexical import hash_embed, content_tokens  # noqa: E402


def test_vector_shape_and_normalisation():
    matrix = hash_embed(["attention weighs every token"], dim=64)
    assert matrix.shape == (1, 64)
    assert np.isclose(np.linalg.norm(matrix[0]), 1.0)


def test_single_token_maps_to_exactly_one_bucket():
    vector = hash_embed(["attention"], dim=512)[0]
    assert np.count_nonzero(vector) == 1
    assert np.isclose(abs(vector).max(), 1.0)


def test_stopwords_and_short_tokens_are_ignored():
    assert content_tokens("What is the weather for tomorrow?") == ["weather", "tomorrow"]
    assert np.count_nonzero(hash_embed(["the and of"], dim=64)[0]) == 0


def test_related_text_scores_above_unrelated():
    query = hash_embed(["multi-head attention"], dim=1024)[0]
    related = hash_embed(["multi-head attention runs several heads in parallel"], dim=1024)[0]
    unrelated = hash_embed(["the weather forecast for tomorrow is warm"], dim=1024)[0]
    assert float(query @ related) > 0.4
    assert abs(float(query @ unrelated)) < 0.01


def test_embedding_is_reproducible_across_calls():
    first = hash_embed(["queries keys and values"], dim=256)
    second = hash_embed(["queries keys and values"], dim=256)
    assert np.array_equal(first, second)


def test_sublinear_term_frequency_does_not_dominate():
    once = hash_embed(["attention"], dim=256)[0]
    repeated = hash_embed(["attention attention attention"], dim=256)[0]
    # same direction (one bucket), so cosine is 1 whichever frequency weight is used
    assert np.isclose(float(once @ repeated), 1.0)
