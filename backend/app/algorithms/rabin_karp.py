"""Rabin-Karp rolling hash matching and fingerprinting.

Time:  O(n + m) expected, O(nm) worst case (many spurious hits).
Space: O(1) extra for search; O(n) for a fingerprint set.
"""

from __future__ import annotations

from .tracing import NULL_TRACER, Tracer

BASE = 257
MOD = (1 << 61) - 1

PSEUDOCODE = [
    "h = BASE^(m-1) mod MOD",
    "p = hash(P); t = hash(T[0:m])",
    "for s in 0 .. n-m:",
    "  if p == t:",
    "    if T[s:s+m] == P: report match at s   (else spurious hit)",
    "  if s < n-m: t = (t - T[s]*h) * BASE + T[s+m]  (mod MOD)",
]


def _hash(s: str) -> int:
    value = 0
    for ch in s:
        value = (value * BASE + ord(ch)) % MOD
    return value


def rabin_karp_search(text: str, pattern: str, tracer: Tracer = NULL_TRACER, modulus: int = MOD) -> list[int]:
    """Return start indices of every occurrence. ``modulus`` is exposed so the
    lab can use a small value and show spurious hits."""
    n, m = len(text), len(pattern)
    if m == 0 or m > n:
        return []
    high = pow(BASE, m - 1, modulus)
    p = 0
    t = 0
    for i in range(m):
        p = (p * BASE + ord(pattern[i])) % modulus
        t = (t * BASE + ord(text[i])) % modulus
    result: list[int] = []
    for s in range(n - m + 1):
        tracer.count("hash_comparisons")
        tracer.emit(
            "window",
            f"Window {s}: text hash {t}, pattern hash {p}.",
            line=3,
            state=lambda s=s, t=t: _state(text, pattern, s, t, p, result, None),
        )
        if p == t:
            tracer.count("character_checks", m)
            if text[s : s + m] == pattern:
                result.append(s)
                tracer.count("matches")
                tracer.emit(
                    "match",
                    f"Hashes equal and characters equal: match at {s}.",
                    line=4,
                    state=lambda s=s, t=t: _state(text, pattern, s, t, p, result, "match"),
                )
            else:
                tracer.count("spurious_hits")
                tracer.emit(
                    "spurious",
                    f"Hashes equal but characters differ at {s}: spurious hit.",
                    line=4,
                    state=lambda s=s, t=t: _state(text, pattern, s, t, p, result, "spurious"),
                )
        if s < n - m:
            t = ((t - ord(text[s]) * high) * BASE + ord(text[s + m])) % modulus
    return result


def _state(text: str, pattern: str, s: int, t: int, p: int, result: list[int], verdict: str | None) -> dict:
    return {
        "text": text,
        "pattern": pattern,
        "window_start": s,
        "window_hash": t,
        "pattern_hash": p,
        "verdict": verdict,
        "matches": list(result),
    }


def fingerprints(tokens: list[str], window: int = 5) -> set[int]:
    """Rolling hashes of every run of ``window`` consecutive tokens.

    Each token is first mapped to an integer, then a rolling polynomial hash
    slides over the token sequence in O(len(tokens)) time.
    """
    if len(tokens) < window:
        return {_hash(" ".join(tokens))} if tokens else set()
    codes = [_hash(tok) for tok in tokens]
    high = pow(BASE, window - 1, MOD)
    h = 0
    for code in codes[:window]:
        h = (h * BASE + code) % MOD
    result = {h}
    for i in range(window, len(codes)):
        h = ((h - codes[i - window] * high) * BASE + codes[i]) % MOD
        result.add(h)
    return result


def jaccard(a: set[int], b: set[int]) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)
