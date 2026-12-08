"""Shared lexical utilities: tokenising and the offline hash embedding.

`hash_embed` is the network-free embedding used when no Gemini/BGE-M3 model is
available. It maps content tokens into a fixed-width signed vector, so cosine
similarity between two vectors is shared-token overlap (a lexical match, not a
semantic one). It is deterministic across processes because it hashes with
blake2b rather than Python's salted hash().
"""

import hashlib
import math
import re
from collections import Counter
from typing import Iterable, List

import numpy as np

WORD_RE = re.compile(r"\w+", re.UNICODE)

STOPWORDS = {
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "from", "by", "with",
    "is", "are", "was", "were", "be", "been", "being", "am", "do", "does", "did",
    "and", "or", "but", "if", "then", "than", "that", "this", "these", "those",
    "it", "its", "as", "not", "no", "so", "such", "very", "can", "could",
    "should", "would", "will", "shall", "may", "might", "must", "have", "has",
    "had", "you", "your", "we", "our", "they", "them", "he", "she", "his", "her",
    "what", "which", "who", "whom", "whose", "when", "where", "why", "how",
    "all", "any", "both", "each", "more", "most", "other", "some", "there",
    "here", "about", "into", "over", "under", "between", "during", "also",
    "main", "covered", "discussed", "please", "give", "tell",
    "في", "من", "على", "عن", "ما", "هو", "هي", "هل", "التي", "الذي", "و", "أو",
    "إن", "أن", "دي", "ده", "إيه", "ايه", "ليه", "كل", "بين", "هذا", "هذه",
    "كان", "كانت", "مع", "لا", "نعم", "ثم", "قد", "لكن", "حتى", "بعد", "قبل",
}


def tokenize(text: str) -> List[str]:
    return WORD_RE.findall((text or "").lower())


def content_tokens(text: str) -> List[str]:
    """Tokens that carry meaning: stopwords and one/two-letter noise removed."""
    return [t for t in tokenize(text) if t not in STOPWORDS and len(t) > 2]


def _bucket(token: str, dim: int):
    digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
    index = int.from_bytes(digest[:4], "little") % dim
    sign = 1.0 if digest[4] & 1 else -1.0
    return index, sign


def hash_embed(texts: Iterable[str], dim: int = 1024, normalize: bool = True) -> np.ndarray:
    """Deterministic signed bag-of-content-words embedding, L2-normalised."""
    texts = list(texts)
    out = np.zeros((len(texts), dim), dtype=np.float32)
    for row, text in enumerate(texts):
        counts = Counter(content_tokens(text))
        for token, count in counts.items():
            index, sign = _bucket(token, dim)
            # sublinear term frequency keeps a repeated word from dominating
            out[row, index] += sign * (1.0 + math.log(count))
    if normalize and out.size:
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        out = out / norms
    return out


def overlap_ratio(source: str, reference: str) -> float:
    """Share of the source's tokens that also occur in the reference."""
    source_tokens = tokenize(source)
    if not source_tokens:
        return 0.0
    reference_tokens = set(tokenize(reference))
    return sum(1 for t in source_tokens if t in reference_tokens) / len(source_tokens)
