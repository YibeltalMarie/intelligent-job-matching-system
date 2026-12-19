"""Knuth-Morris-Pratt single pattern matching.

Time:  O(m) prefix function + O(n) search.
Space: O(m).
"""

from __future__ import annotations

from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "pi[0] = 0; k = 0",
    "for q in 1 .. m-1:",
    "  while k > 0 and P[k] != P[q]: k = pi[k-1]",
    "  if P[k] == P[q]: k += 1",
    "  pi[q] = k",
    "q = 0; for i in 0 .. n-1:",
    "  while q > 0 and P[q] != T[i]: q = pi[q-1]",
    "  if P[q] == T[i]: q += 1",
    "  if q == m: report match at i-m+1; q = pi[q-1]",
]


def prefix_function(pattern: str, tracer: Tracer = NULL_TRACER) -> list[int]:
    m = len(pattern)
    pi = [0] * m
    k = 0
    for q in range(1, m):
        while k > 0 and pattern[k] != pattern[q]:
            tracer.count("comparisons")
            k = pi[k - 1]
        tracer.count("comparisons")
        if pattern[k] == pattern[q]:
            k += 1
        pi[q] = k
        tracer.emit(
            "prefix",
            f"pi[{q}] = {k}: the longest proper border of '{pattern[: q + 1]}' has length {k}.",
            line=4,
            state=lambda q=q: {"pattern": pattern, "pi": pi[: q + 1] + [None] * (m - q - 1), "phase": "prefix", "q": q},
        )
    return pi


def kmp_search(text: str, pattern: str, tracer: Tracer = NULL_TRACER) -> list[int]:
    """Return the start index of every occurrence of ``pattern`` in ``text``."""
    if not pattern:
        return []
    pi = prefix_function(pattern, tracer)
    m = len(pattern)
    result: list[int] = []
    q = 0
    for i, ch in enumerate(text):
        while q > 0 and pattern[q] != ch:
            tracer.count("comparisons")
            q = pi[q - 1]
            tracer.emit(
                "shift",
                f"Mismatch at text[{i}]; reuse the border and continue with q = {q}.",
                line=6,
                state=lambda i=i, q=q: _state(text, pattern, pi, i, q, result),
            )
        tracer.count("comparisons")
        if pattern[q] == ch:
            q += 1
        tracer.emit(
            "compare",
            f"Compared text[{i}] = '{ch}'; matched length is now {q}.",
            line=7,
            state=lambda i=i, q=q: _state(text, pattern, pi, i, q, result),
        )
        if q == m:
            result.append(i - m + 1)
            tracer.count("matches")
            tracer.emit(
                "match",
                f"Full match starting at {i - m + 1}.",
                line=8,
                state=lambda i=i, q=q: _state(text, pattern, pi, i, q, result),
            )
            q = pi[q - 1]
    return result


def _state(text: str, pattern: str, pi: list[int], i: int, q: int, result: list[int]) -> dict:
    return {
        "text": text,
        "pattern": pattern,
        "pi": pi,
        "phase": "search",
        "position": i,
        "window_start": i - q + 1 if q > 0 else i + 1,
        "matched": q,
        "matches": list(result),
    }
