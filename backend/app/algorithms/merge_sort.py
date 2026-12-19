"""Merge sort, including an indirect (index) version.

Time:  O(n log n) in every case.
Space: O(n) auxiliary.
Stable: equal keys keep their input order.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any, TypeVar

from .tracing import NULL_TRACER, Tracer

T = TypeVar("T")

PSEUDOCODE = [
    "merge_sort(A, lo, hi): if hi - lo <= 1: return",
    "  mid = (lo + hi) // 2",
    "  merge_sort(A, lo, mid); merge_sort(A, mid, hi)",
    "  merge: i = lo, j = mid; repeatedly copy the smaller head into buffer",
    "  (ties take the left item, which keeps the sort stable)",
    "  copy buffer back into A[lo:hi]",
]


def merge_sort(
    items: Sequence[T],
    key: Callable[[T], Any] = lambda x: x,
    reverse: bool = False,
    tracer: Tracer = NULL_TRACER,
) -> list[T]:
    """Return a new sorted list."""
    order = argsort(items, key=key, reverse=reverse, tracer=tracer)
    return [items[i] for i in order]


def argsort(
    items: Sequence[T],
    key: Callable[[T], Any] = lambda x: x,
    reverse: bool = False,
    tracer: Tracer = NULL_TRACER,
) -> list[int]:
    """Indirect sort: return the indices that would sort ``items``.

    Only the integer index array moves; the records themselves never do.
    With ``reverse=True`` the order is descending and still stable.
    """
    keys = [key(x) for x in items]
    index = list(range(len(items)))
    buffer = [0] * len(items)

    def before(a: int, b: int) -> bool:
        # True when index a should be placed before index b (left wins ties)
        tracer.count("comparisons")
        return keys[a] >= keys[b] if reverse else keys[a] <= keys[b]

    def sort(lo: int, hi: int, depth: int) -> None:
        if hi - lo <= 1:
            return
        mid = (lo + hi) // 2
        tracer.emit(
            "split",
            f"Split [{lo}, {hi}) into [{lo}, {mid}) and [{mid}, {hi}).",
            line=1,
            state=lambda: _state(keys, index, lo, hi, mid, depth),
        )
        sort(lo, mid, depth + 1)
        sort(mid, hi, depth + 1)
        i, j, k = lo, mid, lo
        while i < mid and j < hi:
            if before(index[i], index[j]):
                buffer[k] = index[i]
                i += 1
            else:
                buffer[k] = index[j]
                j += 1
            k += 1
        while i < mid:
            buffer[k] = index[i]
            i += 1
            k += 1
        while j < hi:
            buffer[k] = index[j]
            j += 1
            k += 1
        index[lo:hi] = buffer[lo:hi]
        tracer.count("moves", hi - lo)
        tracer.emit(
            "merge", f"Merged [{lo}, {mid}) and [{mid}, {hi}).", line=5, state=lambda: _state(keys, index, lo, hi, mid, depth)
        )

    sort(0, len(items), 0)
    return index


def _state(keys: list[Any], index: list[int], lo: int, hi: int, mid: int, depth: int) -> dict:
    return {
        "keys": [str(k) for k in keys],
        "index": list(index),
        "values": [str(keys[i]) for i in index],
        "range": [lo, hi],
        "mid": mid,
        "depth": depth,
    }
