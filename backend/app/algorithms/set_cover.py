"""Set cover: exact exhaustive search and the greedy approximation.

Choosing the fewest candidates whose skills cover every required skill is
the set cover problem, which is NP-hard.

Exact:  O(2^c * s) for c candidates and s skills (subsets tried in order of
        size, so the first cover found is a minimum one).
Greedy: O(c * s * min(c, s)); the result is at most H(s) <= ln s + 1 times
        the optimum.
"""

from __future__ import annotations

from collections.abc import Hashable
from itertools import combinations

from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "greedy: uncovered = U; chosen = []",
    "  while uncovered not empty:",
    "    pick the set S that covers the most uncovered elements",
    "    if S covers nothing new: the universe cannot be covered",
    "    chosen.append(S); uncovered -= S",
    "exact: for size k = 1, 2, ...: try every combination of k sets",
    "  return the first combination whose union equals U",
]


class UncoverableError(ValueError):
    def __init__(self, missing: set) -> None:
        super().__init__(f"no candidate covers: {sorted(map(str, missing))}")
        self.missing = missing


def greedy_set_cover(
    universe: set[Hashable],
    sets: dict[Hashable, set[Hashable]],
    tracer: Tracer = NULL_TRACER,
) -> list[Hashable]:
    uncovered = set(universe)
    chosen: list[Hashable] = []
    tracer.emit(
        "init", f"{len(uncovered)} skills need covering.", line=0, state=lambda: _state(universe, sets, chosen, uncovered, None)
    )
    while uncovered:
        best, best_gain = None, 0
        for name, members in sets.items():
            if name in chosen:
                continue
            tracer.count("evaluations")
            gain = len(members & uncovered)
            if gain > best_gain:
                best, best_gain = name, gain
        if best is None:
            tracer.emit(
                "stuck",
                "Some skills are not covered by anyone.",
                line=3,
                state=lambda: _state(universe, sets, chosen, uncovered, None),
            )
            raise UncoverableError(uncovered)
        chosen.append(best)
        uncovered -= sets[best]
        tracer.emit(
            "pick",
            f"Pick {best}: covers {best_gain} new skill(s); {len(uncovered)} left.",
            line=4,
            state=lambda best=best: _state(universe, sets, chosen, uncovered, best),
        )
    return chosen


def exact_set_cover(
    universe: set[Hashable],
    sets: dict[Hashable, set[Hashable]],
    tracer: Tracer = NULL_TRACER,
    max_sets: int = 22,
) -> list[Hashable]:
    """Minimum cover by exhaustive search. Refuses more than ``max_sets``
    candidates because the running time doubles with each one."""
    names = list(sets)
    if len(names) > max_sets:
        raise ValueError(f"exact search is limited to {max_sets} candidates (got {len(names)})")
    reachable = set().union(*sets.values()) if sets else set()
    if not universe <= reachable:
        raise UncoverableError(universe - reachable)
    if not universe:
        return []
    for k in range(1, len(names) + 1):
        tracer.emit(
            "size", f"Trying every team of size {k}.", line=5, state=lambda: _state(universe, sets, [], set(universe), None)
        )
        for combo in combinations(names, k):
            tracer.count("subsets_checked")
            covered: set[Hashable] = set()
            for name in combo:
                covered |= sets[name]
            if universe <= covered:
                tracer.emit(
                    "found",
                    f"Team {', '.join(map(str, combo))} covers every skill.",
                    line=6,
                    state=lambda combo=combo: _state(universe, sets, list(combo), set(), None),
                )
                return list(combo)
    raise UncoverableError(universe)  # unreachable, kept for type checkers


def _state(universe, sets, chosen, uncovered, current) -> dict:
    return {
        "universe": sorted(map(str, universe)),
        "sets": {str(k): sorted(map(str, v)) for k, v in sets.items()},
        "chosen": [str(c) for c in chosen],
        "uncovered": sorted(map(str, uncovered)),
        "current": None if current is None else str(current),
    }
