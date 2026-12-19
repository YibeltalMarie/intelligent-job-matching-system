"""Small layout helpers that give graph nodes coordinates for the frontend.

Coordinates are abstract units; the frontend fits them into its viewport.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Hashable, Iterable


def tree_layout(parent: dict[Hashable, Hashable | None]) -> dict[Hashable, tuple[float, float]]:
    """Tidy enough layout: leaves on consecutive columns, parents centred
    above their children, depth on the y axis. Handles forests."""
    children: dict[Hashable, list[Hashable]] = defaultdict(list)
    roots = []
    for node, p in parent.items():
        if p is None or p == node or p not in parent:
            roots.append(node)
        else:
            children[p].append(node)
    pos: dict[Hashable, tuple[float, float]] = {}
    next_x = [0.0]

    def place(node: Hashable, depth: int) -> float:
        kids = children.get(node, [])
        if not kids:
            x = next_x[0]
            next_x[0] += 1
        else:
            xs = [place(k, depth + 1) for k in kids]
            x = (xs[0] + xs[-1]) / 2
        pos[node] = (x, float(depth))
        return x

    for r in roots:
        place(r, 0)
        next_x[0] += 0.5
    return pos


def circle_layout(ids: Iterable[Hashable]) -> dict[Hashable, tuple[float, float]]:
    ids = list(ids)
    n = max(1, len(ids))
    radius = max(1.6, n / 3.4)
    return {
        v: (radius * math.cos(2 * math.pi * i / n - math.pi / 2), radius * math.sin(2 * math.pi * i / n - math.pi / 2))
        for i, v in enumerate(ids)
    }


def layered_layout(layers: list[list[Hashable]], gap_x: float = 3.0) -> dict[Hashable, tuple[float, float]]:
    pos = {}
    tallest = max((len(layer) for layer in layers), default=1)
    for li, layer in enumerate(layers):
        offset = (tallest - len(layer)) / 2
        for i, v in enumerate(layer):
            pos[v] = (li * gap_x, offset + i)
    return pos


def dag_layers(vertices: list[Hashable], edges: list[tuple[Hashable, Hashable]]) -> list[list[Hashable]] | None:
    """Longest path layering of a DAG; returns None when there is a cycle."""
    indeg = {v: 0 for v in vertices}
    succ: dict[Hashable, list[Hashable]] = defaultdict(list)
    for u, v in edges:
        succ[u].append(v)
        indeg[v] += 1
    level = {v: 0 for v in vertices}
    ready = [v for v in vertices if indeg[v] == 0]
    seen = 0
    while ready:
        u = ready.pop(0)
        seen += 1
        for v in succ[u]:
            level[v] = max(level[v], level[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
    if seen < len(vertices):
        return None
    layers: dict[int, list[Hashable]] = defaultdict(list)
    for v in vertices:
        layers[level[v]].append(v)
    return [layers[i] for i in sorted(layers)]
