"""Adjacency list graph used by the traversal and shortest path algorithms."""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Iterator


class Graph:
    """Weighted graph stored as ``{u: {v: weight}}``.

    ``directed=False`` stores every edge in both directions.
    """

    def __init__(self, directed: bool = False) -> None:
        self.directed = directed
        self._adj: dict[Hashable, dict[Hashable, float]] = {}

    @classmethod
    def from_edges(
        cls,
        edges: Iterable[tuple],
        directed: bool = False,
        vertices: Iterable[Hashable] = (),
    ) -> Graph:
        g = cls(directed=directed)
        for v in vertices:
            g.add_vertex(v)
        for edge in edges:
            if len(edge) == 2:
                g.add_edge(edge[0], edge[1])
            else:
                g.add_edge(edge[0], edge[1], float(edge[2]))
        return g

    def add_vertex(self, v: Hashable) -> None:
        self._adj.setdefault(v, {})

    def add_edge(self, u: Hashable, v: Hashable, weight: float = 1.0) -> None:
        if weight < 0:
            raise ValueError("negative edge weights are not supported")
        self.add_vertex(u)
        self.add_vertex(v)
        self._adj[u][v] = weight
        if not self.directed:
            self._adj[v][u] = weight

    def neighbors(self, u: Hashable) -> dict[Hashable, float]:
        return self._adj.get(u, {})

    def vertices(self) -> list[Hashable]:
        return list(self._adj)

    def edges(self) -> Iterator[tuple[Hashable, Hashable, float]]:
        seen = set()
        for u, nbrs in self._adj.items():
            for v, w in nbrs.items():
                if not self.directed:
                    marker = frozenset((u, v)) if u != v else (u,)
                    if marker in seen:
                        continue
                    seen.add(marker)
                yield u, v, w

    def __contains__(self, v: Hashable) -> bool:
        return v in self._adj

    def __len__(self) -> int:
        return len(self._adj)

    def edge_count(self) -> int:
        return sum(1 for _ in self.edges())
