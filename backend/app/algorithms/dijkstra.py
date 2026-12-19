"""Dijkstra's shortest paths with a binary heap, single or multiple sources.

Time:  O((V + E) log V).
Space: O(V).
Requires nonnegative edge weights.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable

from .binary_heap import BinaryHeap
from .graph import Graph
from .tracing import NULL_TRACER, CountingView, Tracer

INF = float("inf")

PSEUDOCODE = [
    "for s in sources: dist[s] = 0; heap.push((0, s))",
    "while heap not empty:",
    "  (d, u) = heap.pop(); if u settled: continue",
    "  settle u",
    "  for (v, w) in neighbors(u):",
    "    if d + w < dist[v]: dist[v] = d + w; parent[v] = u; heap.push((dist[v], v))",
]


def dijkstra(
    graph: Graph,
    sources: Hashable | Iterable[Hashable],
    tracer: Tracer = NULL_TRACER,
    max_distance: float = INF,
) -> tuple[dict[Hashable, float], dict[Hashable, Hashable | None]]:
    """Return (distances, parent map) from the nearest source.

    Passing several sources is equivalent to adding a virtual source joined
    to each of them by a zero weight edge. ``max_distance`` stops the search
    once every remaining vertex is farther than the cap.
    """
    if isinstance(sources, (str, int)) or not isinstance(sources, Iterable):
        sources = [sources]
    dist: dict[Hashable, float] = {}
    parent: dict[Hashable, Hashable | None] = {}
    settled: set[Hashable] = set()
    counter = 0  # tie breaker so the heap never compares vertices directly
    heap: BinaryHeap[tuple[float, int, Hashable]] = BinaryHeap(key=lambda t: (t[0], t[1]), tracer=CountingView(tracer))
    for s in sources:
        if s in graph and s not in dist:
            dist[s] = 0.0
            parent[s] = None
            heap.push((0.0, counter, s))
            counter += 1
    tracer.emit("init", "Sources start at distance 0.", line=0, state=lambda: _state(dist, parent, settled, heap, None, None))
    while heap:
        d, _, u = heap.pop()
        if u in settled:
            continue
        if d > max_distance:
            break
        settled.add(u)
        tracer.count("settled")
        tracer.emit(
            "settle", f"Settle {u} at distance {d:g}.", line=3, state=lambda u=u: _state(dist, parent, settled, heap, u, None)
        )
        for v, w in graph.neighbors(u).items():
            tracer.count("relaxations")
            nd = d + w
            if nd < dist.get(v, INF):
                dist[v] = nd
                parent[v] = u
                heap.push((nd, counter, v))
                counter += 1
                tracer.emit(
                    "relax",
                    f"Relax edge {u} to {v}: distance of {v} drops to {nd:g}.",
                    line=5,
                    state=lambda u=u, v=v: _state(dist, parent, settled, heap, u, (u, v)),
                )
    return {v: dv for v, dv in dist.items() if dv <= max_distance}, parent


def path_to(parent: dict[Hashable, Hashable | None], target: Hashable) -> list[Hashable]:
    if target not in parent:
        return []
    path = [target]
    while parent[path[-1]] is not None:
        path.append(parent[path[-1]])  # type: ignore[arg-type]
    path.reverse()
    return path


def _state(dist, parent, settled, heap, current, edge) -> dict:
    return {
        "dist": {str(k): v for k, v in dist.items()},
        "parent": {str(k): (None if v is None else str(v)) for k, v in parent.items()},
        "settled": [str(x) for x in settled],
        "heap": [f"{t[2]}:{t[0]:g}" for t in heap.items()],
        "current": None if current is None else str(current),
        "edge": None if edge is None else [str(edge[0]), str(edge[1])],
    }
