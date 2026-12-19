"""TF-IDF vectors and cosine similarity (keyword baseline).

Vectors are sparse dictionaries ``{term: weight}`` normalized to unit
length, so cosine similarity is a plain dot product.
"""

from __future__ import annotations

import math
import re
from collections import Counter

_WORD = re.compile(r"[a-z][a-z0-9+#.]*[a-z0-9+#]")

STOPWORDS = frozenset(
    """
    a about above after again all also am an and any are as at be because been before being below
    between both but by can could did do does doing down during each few for from further had has
    have having he her here hers him his how i if in into is it its itself just me more most my no
    nor not now of off on once only or other our ours out over own same she should so some such than
    that the their theirs them then there these they this those through to too under until up very
    was we were what when where which while who whom why will with would you your yours years year
    experience work worked working team teams using used use strong good excellent knowledge skills
    ability including etc
    """.split()
)

SparseVector = dict[str, float]


def tokenize(text: str) -> list[str]:
    return [t for t in _WORD.findall(text.lower()) if t not in STOPWORDS and len(t) > 1]


class TfidfModel:
    """Smoothed TF-IDF: idf = ln((1 + N) / (1 + df)) + 1, tf = 1 + ln(count)."""

    def __init__(self) -> None:
        self.idf: dict[str, float] = {}
        self.default_idf = 1.0
        self.documents = 0

    def fit(self, documents: list[str]) -> TfidfModel:
        df: Counter[str] = Counter()
        for doc in documents:
            df.update(set(tokenize(doc)))
        n = len(documents)
        self.documents = n
        self.idf = {term: math.log((1 + n) / (1 + count)) + 1 for term, count in df.items()}
        self.default_idf = math.log(1 + n) + 1
        return self

    def transform(self, text: str) -> SparseVector:
        counts = Counter(tokenize(text))
        vec = {t: (1 + math.log(c)) * self.idf.get(t, self.default_idf) for t, c in counts.items()}
        norm = math.sqrt(sum(w * w for w in vec.values()))
        return {t: w / norm for t, w in vec.items()} if norm else {}


def cosine(a: SparseVector, b: SparseVector) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(w * b.get(t, 0.0) for t, w in a.items())


def dense_cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
