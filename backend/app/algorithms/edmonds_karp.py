"""Edmonds-Karp maximum flow and bipartite matching built on it.

Ford-Fulkerson with BFS, so each augmenting path is a shortest path in the
residual graph.

Time:  O(V E^2) in general. For unit capacity bipartite matching the flow
       value is at most V, giving O(V E).
Space: O(V + E).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Hashable

from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "flow = 0 on every edge",
    "loop:",
    "  BFS from s in the residual graph (edges with capacity - flow > 0)",
    "  if t is unreachable: stop, the flow is maximum",
    "  bottleneck = min residual capacity along the path",
    "  push bottleneck along the path (add flow forward, subtract backward)",
]

SOURCE = "source"
SINK = "sink"


def edmonds_karp(
    capacity: dict[Hashable, dict[Hashable, float]],
    source: Hashable,
    sink: Hashable,
    tracer: Tracer = NULL_TRACER,
) -> tuple[float, dict[Hashable, dict[Hashable, float]]]:
    """Return (max flow value, flow on each original edge)."""
    # cap holds every edge and its reverse (reverse capacity 0 unless given);
    # net is antisymmetric net flow, so residual(u, v) = cap[u][v] - net[u][v].
    # Keeping net flow handles antiparallel edges correctly.
    cap: dict[Hashable, dict[Hashable, float]] = {}
    for u, nbrs in capacity.items():
        for v, c in nbrs.items():
            cap.setdefault(u, {})
            cap.setdefault(v, {})
            cap[u][v] = cap[u].get(v, 0) + c
            cap[v].setdefault(u, 0)
    cap.setdefault(source, {})
    cap.setdefault(sink, {})
    net: dict[Hashable, dict[Hashable, float]] = {u: {v: 0.0 for v in nbrs} for u, nbrs in cap.items()}

    def residual(u: Hashable, v: Hashable) -> float:
        return cap[u][v] - net[u][v]

    def flows() -> dict[Hashable, dict[Hashable, float]]:
        return {u: {v: max(0.0, net[u][v]) for v in nbrs} for u, nbrs in capacity.items()}

    def snapshot(path=None, bottleneck=None) -> dict:
        f = flows()
        return {
            "edges": [[str(u), str(v), c, f[u][v]] for u, nbrs in capacity.items() for v, c in nbrs.items()],
            "path": [str(x) for x in path] if path else [],
            "bottleneck": bottleneck,
            "value": total,
        }

    total = 0.0
    tracer.emit("init", "All flows start at zero.", line=0, state=snapshot)
    while True:
        parent: dict[Hashable, Hashable | None] = {source: None}
        queue: deque[Hashable] = deque([source])
        while queue and sink not in parent:
            u = queue.popleft()
            for v in cap[u]:
                tracer.count("edges_examined")
                if residual(u, v) > 0 and v not in parent:
                    parent[v] = u
                    queue.append(v)
        if sink not in parent:
            tracer.emit("done", f"No augmenting path is left. Maximum flow = {total:g}.", line=3, state=snapshot)
            break
        path = [sink]
        while parent[path[-1]] is not None:
            path.append(parent[path[-1]])  # type: ignore[arg-type]
        path.reverse()
        bottleneck = min(residual(path[i], path[i + 1]) for i in range(len(path) - 1))
        tracer.emit(
            "path",
            f"BFS found a path of {len(path) - 1} edges with bottleneck {bottleneck:g}.",
            line=4,
            state=lambda: snapshot(path, bottleneck),
        )
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            net[u][v] += bottleneck
            net[v][u] -= bottleneck
        total += bottleneck
        tracer.count("augmentations")
        tracer.emit(
            "augment", f"Pushed {bottleneck:g} units; total flow is {total:g}.", line=5, state=lambda: snapshot(path, bottleneck)
        )
    return total, flows()


def max_bipartite_matching(
    edges: list[tuple[Hashable, Hashable]],
    right_capacity: dict[Hashable, int] | None = None,
    tracer: Tracer = NULL_TRACER,
) -> tuple[int, list[tuple[Hashable, Hashable]]]:
    """Maximum matching between left vertices (capacity 1) and right
    vertices (capacity ``right_capacity``, default 1).

    Vertices are named "L:x" and "R:y" inside the network so names never
    collide; results are mapped back to the original objects.
    """
    capacity: dict[Hashable, dict[Hashable, float]] = {SOURCE: {}}
    left_of: dict[str, Hashable] = {}
    right_of: dict[str, Hashable] = {}
    for a, b in edges:
        la, rb = f"L:{a}", f"R:{b}"
        left_of[la], right_of[rb] = a, b
        capacity[SOURCE][la] = 1
        capacity.setdefault(la, {})[rb] = 1
    for rb, b in right_of.items():
        capacity.setdefault(rb, {})[SINK] = (right_capacity or {}).get(b, 1)
    value, flow = edmonds_karp(capacity, SOURCE, SINK, tracer)
    pairs = [(left_of[u], right_of[v]) for u in left_of for v, f in flow.get(u, {}).items() if f > 0.5]
    return int(round(value)), pairs
