"""Ranking quality metrics: Precision@K, Recall@K, MRR and NDCG@K.

``ranking`` is a list of item ids, best first. ``grades`` maps item ids to
graded relevance (0 not relevant, 1 partly relevant, 2 relevant). An item is
counted as relevant for precision, recall and MRR when its grade is at
least ``relevant_at``.
"""

from __future__ import annotations

import math
from collections.abc import Hashable, Sequence


def precision_at_k(ranking: Sequence[Hashable], grades: dict, k: int, relevant_at: int = 1) -> float:
    if k <= 0:
        return 0.0
    hits = sum(1 for item in ranking[:k] if grades.get(item, 0) >= relevant_at)
    return hits / k


def recall_at_k(ranking: Sequence[Hashable], grades: dict, k: int, relevant_at: int = 1) -> float:
    relevant = sum(1 for g in grades.values() if g >= relevant_at)
    if relevant == 0:
        return 0.0
    hits = sum(1 for item in ranking[:k] if grades.get(item, 0) >= relevant_at)
    return hits / relevant


def reciprocal_rank(ranking: Sequence[Hashable], grades: dict, relevant_at: int = 1) -> float:
    for i, item in enumerate(ranking, start=1):
        if grades.get(item, 0) >= relevant_at:
            return 1.0 / i
    return 0.0


def dcg(gains: Sequence[float]) -> float:
    return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(gains))


def ndcg_at_k(ranking: Sequence[Hashable], grades: dict, k: int) -> float:
    actual = dcg([grades.get(item, 0) for item in ranking[:k]])
    ideal = dcg(sorted(grades.values(), reverse=True)[:k])
    return actual / ideal if ideal > 0 else 0.0


def evaluate(rankings: dict[Hashable, list], labels: dict[Hashable, dict], ks: Sequence[int] = (5, 10)) -> dict:
    """Average every metric over the queries (vacancies) that have labels."""
    queries = [q for q in labels if q in rankings]
    if not queries:
        return {"queries": 0}
    result: dict = {"queries": len(queries)}
    for k in ks:
        result[f"precision@{k}"] = sum(precision_at_k(rankings[q], labels[q], k) for q in queries) / len(queries)
        result[f"recall@{k}"] = sum(recall_at_k(rankings[q], labels[q], k) for q in queries) / len(queries)
    result["mrr"] = sum(reciprocal_rank(rankings[q], labels[q]) for q in queries) / len(queries)
    result["ndcg@10"] = sum(ndcg_at_k(rankings[q], labels[q], 10) for q in queries) / len(queries)
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in result.items()}


def cohens_kappa(a: Sequence[int], b: Sequence[int]) -> float:
    """Agreement between two annotators beyond chance."""
    if len(a) != len(b) or not a:
        raise ValueError("label lists must be non-empty and the same length")
    categories = sorted(set(a) | set(b))
    n = len(a)
    observed = sum(1 for x, y in zip(a, b, strict=True) if x == y) / n
    expected = sum((list(a).count(c) / n) * (list(b).count(c) / n) for c in categories)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)
