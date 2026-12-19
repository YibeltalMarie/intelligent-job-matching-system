"""Levenshtein edit distance (Wagner and Fischer dynamic programming).

Time:  O(ab).
Space: O(min(a, b)) for the two row version, O(ab) when the full table is
       needed for traceback (the lab only).
"""

from __future__ import annotations

from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "D[i][0] = i; D[0][j] = j",
    "for i in 1 .. a:",
    "  for j in 1 .. b:",
    "    cost = 0 if A[i-1] == B[j-1] else 1",
    "    D[i][j] = min(D[i-1][j] + 1, D[i][j-1] + 1, D[i-1][j-1] + cost)",
    "return D[a][b]; trace back from (a, b) to recover the edits",
]


def edit_distance(a: str, b: str, tracer: Tracer = NULL_TRACER) -> int:
    """Two row implementation used by the application."""
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            tracer.count("cells")
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
        prev = cur
    return prev[-1]


def bounded_edit_distance(a: str, b: str, limit: int) -> int:
    """Edit distance, returning ``limit + 1`` as soon as it must exceed ``limit``.

    Only cells within ``limit`` of the diagonal can hold values within the
    limit, so the band keeps the cost at O(limit * max(a, b)).
    """
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    if len(a) < len(b):
        a, b = b, a
    big = limit + 1
    prev = [j if j <= limit else big for j in range(len(b) + 1)]
    for i in range(1, len(a) + 1):
        lo = max(1, i - limit)
        hi = min(len(b), i + limit)
        cur = [big] * (len(b) + 1)
        cur[0] = i if i <= limit else big
        row_min = cur[0]
        for j in range(lo, hi + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost, big)
            row_min = min(row_min, cur[j])
        if row_min > limit:
            return big
        prev = cur
    return min(prev[-1], big)


def edit_distance_with_trace(a: str, b: str, tracer: Tracer = NULL_TRACER) -> tuple[int, list[str]]:
    """Full table version with traceback, used by the Simulation Lab."""
    rows, cols = len(a) + 1, len(b) + 1
    table: list[list[int | None]] = [[None] * cols for _ in range(rows)]
    for i in range(rows):
        table[i][0] = i
    for j in range(cols):
        table[0][j] = j
    tracer.emit(
        "init",
        "First row and column hold the cost of building each prefix from nothing.",
        line=0,
        state=lambda: _state(a, b, table, None, []),
    )
    for i in range(1, rows):
        for j in range(1, cols):
            tracer.count("cells")
            cost = 0 if a[i - 1] == b[j - 1] else 1
            options = (table[i - 1][j] + 1, table[i][j - 1] + 1, table[i - 1][j - 1] + cost)  # type: ignore[operator]
            table[i][j] = min(options)
            tracer.emit(
                "cell",
                f"D[{i}][{j}] = {table[i][j]} ('{a[i - 1]}' vs '{b[j - 1]}', substitution cost {cost}).",
                line=4,
                state=lambda i=i, j=j: _state(a, b, table, (i, j), []),
            )
    ops: list[str] = []
    path: list[tuple[int, int]] = [(len(a), len(b))]
    i, j = len(a), len(b)
    while i > 0 or j > 0:
        if i > 0 and j > 0 and table[i][j] == table[i - 1][j - 1] + (0 if a[i - 1] == b[j - 1] else 1):  # type: ignore[operator]
            ops.append(f"keep '{a[i - 1]}'" if a[i - 1] == b[j - 1] else f"replace '{a[i - 1]}' with '{b[j - 1]}'")
            i, j = i - 1, j - 1
        elif i > 0 and table[i][j] == table[i - 1][j] + 1:  # type: ignore[operator]
            ops.append(f"delete '{a[i - 1]}'")
            i -= 1
        else:
            ops.append(f"insert '{b[j - 1]}'")
            j -= 1
        path.append((i, j))
    ops.reverse()
    tracer.emit(
        "traceback", "Traceback marks one optimal sequence of edits.", line=5, state=lambda: _state(a, b, table, None, path)
    )
    return int(table[-1][-1]), ops  # type: ignore[arg-type]


def _state(a: str, b: str, table: list[list[int | None]], active: tuple[int, int] | None, path: list) -> dict:
    return {"a": a, "b": b, "table": [row[:] for row in table], "active": active, "path": [list(p) for p in path]}
