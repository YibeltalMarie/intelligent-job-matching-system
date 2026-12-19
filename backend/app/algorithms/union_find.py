"""Disjoint set union with union by rank and path compression.

Time:  O(alpha(n)) amortized per operation.
Space: O(n).
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable

from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "make_set(x): parent[x] = x; rank[x] = 0",
    "find(x): if parent[x] != x: parent[x] = find(parent[x])  (path compression)",
    "         return parent[x]",
    "union(x, y): rx, ry = find(x), find(y); if rx == ry: return",
    "  if rank[rx] < rank[ry]: swap rx, ry",
    "  parent[ry] = rx; if rank[rx] == rank[ry]: rank[rx] += 1",
]


class UnionFind:
    def __init__(self, items: Iterable[Hashable] = (), tracer: Tracer = NULL_TRACER) -> None:
        self.parent: dict[Hashable, Hashable] = {}
        self.rank: dict[Hashable, int] = {}
        self.tracer = tracer
        for item in items:
            self.make_set(item)

    def make_set(self, x: Hashable) -> None:
        if x not in self.parent:
            self.parent[x] = x
            self.rank[x] = 0

    def __contains__(self, x: Hashable) -> bool:
        return x in self.parent

    def find(self, x: Hashable) -> Hashable:
        self.make_set(x)
        root = x
        while self.parent[root] != root:
            self.tracer.count("parent_steps")
            root = self.parent[root]
        # path compression: point every node on the path straight at the root
        compressed = []
        while self.parent[x] != root:
            nxt = self.parent[x]
            self.parent[x] = root
            compressed.append(x)
            x = nxt
        if compressed:
            self.tracer.count("compressions", len(compressed))
            self.tracer.emit(
                "compress",
                f"Path compression points {', '.join(map(str, compressed))} directly at root {root}.",
                line=1,
                state=self.snapshot,
            )
        return root

    def union(self, x: Hashable, y: Hashable) -> bool:
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            self.tracer.emit("same", f"{x} and {y} are already in the same set (root {rx}).", line=3, state=self.snapshot)
            return False
        if self.rank[rx] < self.rank[ry]:
            rx, ry = ry, rx
        self.parent[ry] = rx
        if self.rank[rx] == self.rank[ry]:
            self.rank[rx] += 1
        self.tracer.count("unions")
        self.tracer.emit(
            "union",
            f"union({x}, {y}): root {ry} now points to root {rx} (rank {self.rank[rx]}).",
            line=5,
            state=lambda: self.snapshot(highlight=[rx, ry]),
        )
        return True

    def groups(self) -> dict[Hashable, list[Hashable]]:
        result: dict[Hashable, list[Hashable]] = {}
        for item in list(self.parent):
            result.setdefault(self.find(item), []).append(item)
        return result

    def snapshot(self, highlight: list | None = None) -> dict:
        return {
            "parent": {str(k): str(v) for k, v in self.parent.items()},
            "rank": {str(k): v for k, v in self.rank.items()},
            "highlight": [str(h) for h in (highlight or [])],
        }
