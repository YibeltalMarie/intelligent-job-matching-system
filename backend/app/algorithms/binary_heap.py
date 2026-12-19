"""Binary heap priority queue and top k selection.

Time:  push and pop O(log n); heapify O(n); top k O(n log k).
Space: O(n) for the heap, O(k) for top k.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, Generic, TypeVar

from .tracing import NULL_TRACER, Tracer

T = TypeVar("T")

PSEUDOCODE = [
    "push(x): A.append(x); sift_up(len(A) - 1)",
    "sift_up(i): while i > 0 and A[i] before A[parent(i)]: swap; i = parent(i)",
    "pop(): swap A[0] and A[-1]; top = A.pop(); sift_down(0); return top",
    "sift_down(i): c = child of i that comes first; if c before A[i]: swap; repeat",
    "top_k: keep a min heap of size k; push each item; if size > k: pop the smallest",
    "finally pop all k items and reverse them to get descending order",
]


class BinaryHeap(Generic[T]):
    """Array backed binary heap.

    ``key`` maps an item to its priority. With ``max_heap=False`` (default) the
    smallest key is at the top.
    """

    def __init__(
        self,
        items: Iterable[T] = (),
        key: Callable[[T], Any] = lambda x: x,
        max_heap: bool = False,
        tracer: Tracer = NULL_TRACER,
    ) -> None:
        self.key = key
        self.max_heap = max_heap
        self.tracer = tracer
        self._data: list[T] = list(items)
        for i in range(len(self._data) // 2 - 1, -1, -1):
            self._sift_down(i)

    def __len__(self) -> int:
        return len(self._data)

    def __bool__(self) -> bool:
        return bool(self._data)

    def _before(self, a: T, b: T) -> bool:
        self.tracer.count("comparisons")
        ka, kb = self.key(a), self.key(b)
        return ka > kb if self.max_heap else ka < kb

    def _swap(self, i: int, j: int) -> None:
        self.tracer.count("swaps")
        self._data[i], self._data[j] = self._data[j], self._data[i]

    def peek(self) -> T:
        if not self._data:
            raise IndexError("peek from empty heap")
        return self._data[0]

    def push(self, item: T) -> None:
        self._data.append(item)
        self.tracer.emit(
            "push",
            f"Appended {self._label(item)} at index {len(self._data) - 1}.",
            line=0,
            state=lambda: self.snapshot(active=[len(self._data) - 1]),
        )
        self._sift_up(len(self._data) - 1)

    def pop(self) -> T:
        if not self._data:
            raise IndexError("pop from empty heap")
        last = len(self._data) - 1
        self._swap(0, last)
        top = self._data.pop()
        self.tracer.emit(
            "pop",
            f"Removed top {self._label(top)}; moved the last item to the root.",
            line=2,
            state=lambda: self.snapshot(active=[0]),
        )
        if self._data:
            self._sift_down(0)
        return top

    def pushpop(self, item: T) -> T:
        """Push then pop in one sift. Returns the item that leaves the heap."""
        if self._data and self._before(self._data[0], item):
            item, self._data[0] = self._data[0], item
            self._sift_down(0)
        return item

    def _sift_up(self, i: int) -> None:
        while i > 0:
            parent = (i - 1) // 2
            if not self._before(self._data[i], self._data[parent]):
                break
            self._swap(i, parent)
            self.tracer.emit(
                "sift_up",
                f"Swapped index {i} with its parent {parent}.",
                line=1,
                state=lambda i=i, parent=parent: self.snapshot(active=[parent, i]),
            )
            i = parent

    def _sift_down(self, i: int) -> None:
        n = len(self._data)
        while True:
            left, right = 2 * i + 1, 2 * i + 2
            best = i
            if left < n and self._before(self._data[left], self._data[best]):
                best = left
            if right < n and self._before(self._data[right], self._data[best]):
                best = right
            if best == i:
                break
            self._swap(i, best)
            self.tracer.emit(
                "sift_down",
                f"Swapped index {i} with child {best}.",
                line=3,
                state=lambda i=i, best=best: self.snapshot(active=[i, best]),
            )
            i = best

    def items(self) -> list[T]:
        return list(self._data)

    def _label(self, item: T) -> str:
        return str(self.key(item))

    def snapshot(self, active: list[int] | None = None) -> dict:
        return {"array": [self._label(x) for x in self._data], "active": active or [], "max_heap": self.max_heap}


def top_k(
    items: Iterable[T],
    k: int,
    key: Callable[[T], Any] = lambda x: x,
    tracer: Tracer = NULL_TRACER,
) -> list[T]:
    """Return the ``k`` items with the largest key, largest first.

    A min heap of size ``k`` holds the best items seen so far; each new item
    either replaces the current minimum or is discarded.
    """
    if k <= 0:
        return []
    heap: BinaryHeap[T] = BinaryHeap(key=key, max_heap=False, tracer=tracer)
    for item in items:
        if len(heap) < k:
            heap.push(item)
        else:
            dropped = heap.pushpop(item)
            tracer.emit("replace", f"Kept the best {k}; dropped {key(dropped)}.", line=4, state=lambda: heap.snapshot())
    result = []
    while heap:
        result.append(heap.pop())
    result.reverse()
    return result
