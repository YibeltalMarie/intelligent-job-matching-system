"""Suffix array (prefix doubling), LCP array (Kasai) and longest common substring.

Suffix array: O(n log^2 n) with comparison sorting of rank pairs (the merge
              sort from this package); O(n log n) is possible with radix sort.
LCP array:    O(n).
Space:        O(n).
"""

from __future__ import annotations

from .merge_sort import argsort
from .tracing import NULL_TRACER, CountingView, Tracer

PSEUDOCODE = [
    "rank[i] = code of s[i]; k = 1",
    "while k < n: sort suffixes by (rank[i], rank[i+k])",
    "  give equal pairs equal new ranks; k *= 2",
    "Kasai: h = 0; for i in text order:",
    "  if rank[i] > 0: j = sa[rank[i]-1]; extend h while s[i+h] == s[j+h]",
    "  lcp[rank[i]] = h; if h > 0: h -= 1",
    "LCS(A, B): build on A + sep + B; best adjacent pair from different sides",
]


def suffix_array(s: str, tracer: Tracer = NULL_TRACER) -> list[int]:
    n = len(s)
    if n == 0:
        return []
    rank = [ord(c) for c in s]
    sa = list(range(n))
    k = 1
    while True:
        key = [(rank[i], rank[i + k] if i + k < n else -1) for i in range(n)]
        sa = argsort(list(range(n)), key=lambda i: key[i], tracer=CountingView(tracer))
        new_rank = [0] * n
        for idx in range(1, n):
            new_rank[sa[idx]] = new_rank[sa[idx - 1]] + (key[sa[idx]] != key[sa[idx - 1]])
        rank = new_rank
        tracer.emit(
            "double", f"Sorted suffixes by their first {2 * k} characters.", line=2, state=lambda: _state(s, sa, None, None)
        )
        if rank[sa[-1]] == n - 1:
            break
        k *= 2
    return sa


def lcp_array(s: str, sa: list[int], tracer: Tracer = NULL_TRACER) -> list[int]:
    """lcp[i] = length of the longest common prefix of suffixes sa[i-1] and sa[i]; lcp[0] = 0."""
    n = len(s)
    rank = [0] * n
    for i, p in enumerate(sa):
        rank[p] = i
    lcp = [0] * n
    h = 0
    for i in range(n):
        if rank[i] > 0:
            j = sa[rank[i] - 1]
            while i + h < n and j + h < n and s[i + h] == s[j + h]:
                tracer.count("char_comparisons")
                h += 1
            lcp[rank[i]] = h
            if h > 0:
                h -= 1
        else:
            h = 0
    tracer.emit("lcp", "Kasai's algorithm filled the LCP array in linear time.", line=5, state=lambda: _state(s, sa, lcp, None))
    return lcp


def longest_common_substring(a: str, b: str, tracer: Tracer = NULL_TRACER) -> str:
    """Longest string that appears in both ``a`` and ``b``."""
    if not a or not b:
        return ""
    sep = "\x00"
    s = a + sep + b
    sa = suffix_array(s, tracer)
    lcp = lcp_array(s, sa, tracer)
    boundary = len(a)
    best_len, best_pos = 0, 0
    for i in range(1, len(s)):
        left, right = sa[i - 1], sa[i]
        from_both_sides = (left < boundary) != (right < boundary) and boundary not in (left, right)
        if from_both_sides and lcp[i] > best_len:
            best_len, best_pos = lcp[i], sa[i]
    result = s[best_pos : best_pos + best_len].replace(sep, "")
    tracer.emit(
        "lcs",
        f"Longest common substring has length {best_len}: '{result}'.",
        line=6,
        state=lambda: _state(s, sa, lcp, (best_pos, best_len), boundary),
    )
    return result


def _state(s: str, sa: list[int], lcp: list[int] | None, best, boundary: int | None = None) -> dict:
    shown = s.replace("\x00", "#")
    return {
        "text": shown,
        "sa": list(sa),
        "suffixes": [shown[i:][:40] for i in sa],
        "lcp": list(lcp) if lcp is not None else None,
        "best": list(best) if best else None,
        "boundary": boundary,
    }
