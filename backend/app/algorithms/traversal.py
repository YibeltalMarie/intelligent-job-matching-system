"""Breadth first and depth first search.

Time:  O(V + E).
Space: O(V).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Hashable

from .graph import Graph
from .tracing import NULL_TRACER, Tracer

BFS_PSEUDOCODE = [
    "visited = {s}; queue = [s]",
    "while queue not empty:",
    "  u = queue.pop_front(); output u",
    "  for v in neighbors(u):",
    "    if v not visited: visited.add(v); parent[v] = u; queue.push_back(v)",
]

DFS_PSEUDOCODE = [
    "visited = {}; stack = [s]",
    "while stack not empty:",
    "  u = stack.pop(); if u visited: continue",
    "  visited.add(u); output u",
    "  for v in reversed(neighbors(u)): if v not visited: stack.push(v)",
]


def bfs(graph: Graph, source: Hashable, tracer: Tracer = NULL_TRACER) -> tuple[list[Hashable], dict[Hashable, Hashable | None]]:
    """Return (visit order, parent map)."""
    if source not in graph:
        return [], {}
    order: list[Hashable] = []
    parent: dict[Hashable, Hashable | None] = {source: None}
    queue: deque[Hashable] = deque([source])
    tracer.emit("start", f"Start at {source}.", line=0, state=lambda: _state(order, parent, list(queue), None, "queue"))
    while queue:
        u = queue.popleft()
        order.append(u)
        tracer.count("vertices_visited")
        tracer.emit(
            "visit", f"Dequeue {u} and visit it.", line=2, state=lambda u=u: _state(order, parent, list(queue), u, "queue")
        )
        for v in graph.neighbors(u):
            tracer.count("edges_examined")
            if v not in parent:
                parent[v] = u
                queue.append(v)
                tracer.emit(
                    "discover",
                    f"Discover {v} from {u}; enqueue it.",
                    line=4,
                    state=lambda u=u: _state(order, parent, list(queue), u, "queue"),
                )
    return order, parent


def dfs(graph: Graph, source: Hashable, tracer: Tracer = NULL_TRACER) -> tuple[list[Hashable], dict[Hashable, Hashable | None]]:
    """Iterative DFS with an explicit stack. Returns (visit order, parent map)."""
    if source not in graph:
        return [], {}
    order: list[Hashable] = []
    parent: dict[Hashable, Hashable | None] = {}
    stack: list[tuple[Hashable, Hashable | None]] = [(source, None)]

    def frontier() -> list[Hashable]:
        return [v for v, _ in stack]

    tracer.emit("start", f"Push {source}.", line=0, state=lambda: _state(order, parent, frontier(), None, "stack"))
    while stack:
        u, from_vertex = stack.pop()
        if u in parent:
            continue
        parent[u] = from_vertex
        order.append(u)
        tracer.count("vertices_visited")
        tracer.emit("visit", f"Pop {u} and visit it.", line=3, state=lambda u=u: _state(order, parent, frontier(), u, "stack"))
        for v in reversed(list(graph.neighbors(u))):
            tracer.count("edges_examined")
            if v not in parent:
                stack.append((v, u))
        tracer.emit(
            "push",
            f"Pushed the unvisited neighbors of {u}.",
            line=4,
            state=lambda u=u: _state(order, parent, frontier(), u, "stack"),
        )
    return order, parent


def connected_components(graph: Graph) -> list[list[Hashable]]:
    seen: set[Hashable] = set()
    components = []
    for v in graph.vertices():
        if v not in seen:
            order, _ = bfs(graph, v)
            seen.update(order)
            components.append(order)
    return components


def _state(order: list, parent: dict, frontier: list, current: Hashable | None, frontier_kind: str) -> dict:
    return {
        "order": [str(x) for x in order],
        "parent": {str(k): (None if v is None else str(v)) for k, v in parent.items()},
        "frontier": [str(x) for x in frontier],
        "frontier_kind": frontier_kind,
        "current": None if current is None else str(current),
    }
