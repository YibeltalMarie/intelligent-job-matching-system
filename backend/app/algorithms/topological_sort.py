"""Topological sort (Kahn's algorithm) and DFS cycle detection.

Time:  O(V + E).
Space: O(V).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Hashable, Iterable

from .graph import Graph
from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "indegree[v] = number of edges into v",
    "queue = all v with indegree 0",
    "while queue not empty:",
    "  u = queue.pop_front(); output u",
    "  for v in successors(u): indegree[v] -= 1; if indegree[v] == 0: queue.push(v)",
    "if output has fewer than V vertices: the graph has a cycle",
]


class CycleError(ValueError):
    def __init__(self, cycle: list[Hashable]) -> None:
        super().__init__("graph contains a cycle: " + " -> ".join(map(str, cycle)))
        self.cycle = cycle


def kahn_topological_sort(graph: Graph, tracer: Tracer = NULL_TRACER) -> list[Hashable]:
    """Return a topological order. Raises CycleError when none exists.

    Ready vertices are processed in insertion order so results are
    deterministic.
    """
    if not graph.directed:
        raise ValueError("topological sort needs a directed graph")
    indegree = {v: 0 for v in graph.vertices()}
    for _, v, _ in graph.edges():
        indegree[v] += 1
    queue: deque[Hashable] = deque(v for v in graph.vertices() if indegree[v] == 0)
    order: list[Hashable] = []
    tracer.emit("init", "Vertices with no prerequisites are ready.", line=1, state=lambda: _state(indegree, queue, order, None))
    while queue:
        u = queue.popleft()
        order.append(u)
        tracer.count("vertices_output")
        tracer.emit("output", f"Output {u}.", line=3, state=lambda u=u: _state(indegree, queue, order, u))
        for v in graph.neighbors(u):
            tracer.count("edges_examined")
            indegree[v] -= 1
            if indegree[v] == 0:
                queue.append(v)
                tracer.emit(
                    "ready",
                    f"All prerequisites of {v} are done; it is ready.",
                    line=4,
                    state=lambda u=u: _state(indegree, queue, order, u),
                )
    if len(order) < len(graph):
        cycle = find_cycle(graph) or [v for v in graph.vertices() if v not in set(order)]
        tracer.emit(
            "cycle",
            "Some vertices never became ready, so the graph has a cycle.",
            line=5,
            state=lambda: _state(indegree, queue, order, None, cycle),
        )
        raise CycleError(cycle)
    return order


def find_cycle(graph: Graph) -> list[Hashable] | None:
    """Return one directed cycle (first vertex repeated at the end) or None.

    Iterative DFS with three colors: white (unseen), gray (on the current
    path) and black (finished). An edge to a gray vertex closes a cycle.
    """
    white, gray, black = 0, 1, 2
    color = {v: white for v in graph.vertices()}
    parent: dict[Hashable, Hashable | None] = {}
    for start in graph.vertices():
        if color[start] != white:
            continue
        parent[start] = None
        stack = [(start, iter(graph.neighbors(start)))]
        color[start] = gray
        while stack:
            u, it = stack[-1]
            advanced = False
            for v in it:
                if color[v] == white:
                    color[v] = gray
                    parent[v] = u
                    stack.append((v, iter(graph.neighbors(v))))
                    advanced = True
                    break
                if color[v] == gray:
                    cycle = [v, u]
                    x = u
                    while x != v:
                        x = parent[x]  # type: ignore[assignment]
                        cycle.append(x)
                    cycle.reverse()
                    return cycle
            if not advanced:
                color[u] = black
                stack.pop()
    return None


def learning_path(prerequisites: Graph, targets: Iterable[Hashable], known: Iterable[Hashable]) -> list[Hashable]:
    """Order the missing skills needed to reach ``targets``.

    Collects every unknown prerequisite of each target (walking prerequisite
    edges backwards), then topologically sorts that subgraph.
    """
    known_set = set(known)
    reverse: dict[Hashable, list[Hashable]] = {}
    for u, v, _ in prerequisites.edges():
        reverse.setdefault(v, []).append(u)
    needed: set[Hashable] = set()
    stack = [t for t in targets if t not in known_set]
    while stack:
        s = stack.pop()
        if s in needed or s in known_set:
            continue
        needed.add(s)
        stack.extend(reverse.get(s, []))
    sub = Graph(directed=True)
    for s in prerequisites.vertices():
        if s in needed:
            sub.add_vertex(s)
    for s in needed:
        if s not in sub:
            sub.add_vertex(s)
    for u, v, w in prerequisites.edges():
        if u in needed and v in needed:
            sub.add_edge(u, v, w)
    return kahn_topological_sort(sub)


def _state(indegree, queue, order, current, cycle=None) -> dict:
    return {
        "indegree": {str(k): v for k, v in indegree.items()},
        "queue": [str(x) for x in queue],
        "order": [str(x) for x in order],
        "current": None if current is None else str(current),
        "cycle": [str(x) for x in cycle] if cycle else None,
    }
