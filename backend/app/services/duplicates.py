"""Duplicate and copied CV detection.

Stage 1: Rabin-Karp fingerprints over word windows; an inverted index from
fingerprint to CVs finds candidate pairs without comparing every pair.
Stage 2: for pairs above the similarity threshold, a suffix array with an
LCP array finds the longest shared passage exactly.
Duplicate pairs are grouped with union find.
"""

from __future__ import annotations

import re
from collections import Counter
from itertools import combinations

from ..algorithms import UnionFind, fingerprints, longest_common_substring
from .matching import CandidateRecord

_WORDS = re.compile(r"[a-z0-9+#]+")
MAX_LCS_CHARS = 1500  # keeps the suffix array step fast for long CVs
MAX_BUCKET = 50  # fingerprints shared by more CVs than this are boilerplate


def find_duplicates(candidates: list[CandidateRecord], threshold: float = 0.45, window: int = 5) -> dict:
    prints = {c.id: fingerprints(_WORDS.findall(c.text.lower()), window) for c in candidates}
    index: dict[int, list[int]] = {}
    for cid, fps in prints.items():
        for fp in fps:
            index.setdefault(fp, []).append(cid)
    shared: Counter[tuple[int, int]] = Counter()
    for ids in index.values():
        if 1 < len(ids) <= MAX_BUCKET:
            for a, b in combinations(sorted(ids), 2):
                shared[(a, b)] += 1

    by_id = {c.id: c for c in candidates}
    pairs = []
    groups = UnionFind()
    for (a, b), common in shared.most_common():
        union_size = len(prints[a]) + len(prints[b]) - common
        similarity = common / union_size if union_size else 0.0
        if similarity < threshold:
            continue
        passage = longest_common_substring(by_id[a].text[:MAX_LCS_CHARS].lower(), by_id[b].text[:MAX_LCS_CHARS].lower())
        groups.union(a, b)
        pairs.append(
            {
                "a": a,
                "b": b,
                "similarity": round(similarity, 3),
                "shared_passage": passage.strip()[:300],
                "shared_length": len(passage),
            }
        )
    clusters = [sorted(g) for g in groups.groups().values() if len(g) > 1]
    return {"pairs": pairs, "groups": sorted(clusters), "threshold": threshold, "window": window}
