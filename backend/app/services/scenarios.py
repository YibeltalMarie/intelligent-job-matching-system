"""Scenario analyses that run only in the Simulation Lab.

These never assign candidates or make hiring decisions in the application.
They show what an assignment or a team would look like under stated
preferences, for teaching and comparison.
"""

from __future__ import annotations

from ..algorithms import (
    UncoverableError,
    blocking_pairs,
    exact_set_cover,
    gale_shapley,
    greedy_set_cover,
    max_bipartite_matching,
)
from .matching import MatchingEngine


def preference_market(engine: MatchingEngine, threshold: float = 0.35, max_candidates: int = 40, max_vacancies: int = 10):
    """Build preference lists from compatibility scores.

    A pair is acceptable when its score reaches ``threshold``. Candidates
    rank acceptable vacancies by score and vacancies rank acceptable
    candidates by score.
    """
    vacancies = sorted(vid for vid, _ in engine.vacancies.items())[:max_vacancies]
    pool: set[int] = set()
    for vid in vacancies:
        pool.update(m.candidate_id for m in engine.rank_candidates(vid, k=max_candidates))
    candidates = sorted(pool)[: max_candidates * 2]
    scores: dict[tuple[int, int], float] = {}
    for vid in vacancies:
        v = engine.get_vacancy(vid)
        for cid in candidates:
            s = engine.score(engine.get_candidate(cid), v).score
            if s >= threshold:
                scores[(cid, vid)] = s
    cprefs = {
        f"C{cid}": [f"V{vid}" for vid in sorted(vacancies, key=lambda v, c=cid: -scores.get((c, v), 0)) if (cid, vid) in scores]
        for cid in candidates
    }
    vprefs = {
        f"V{vid}": [f"C{cid}" for cid in sorted(candidates, key=lambda c, v=vid: -scores.get((c, v), 0)) if (cid, vid) in scores]
        for vid in vacancies
    }
    cprefs = {c: p for c, p in cprefs.items() if p}
    capacity = {f"V{vid}": engine.get_vacancy(vid).openings for vid in vacancies}
    return cprefs, vprefs, capacity, {f"{a}|{b}": round(s, 3) for (a, b), s in scores.items()}


def compare_matchings(cprefs: dict, vprefs: dict, capacity: dict) -> dict:
    stable = gale_shapley(cprefs, vprefs, receiver_capacity=capacity)
    edges = [(c, v) for c, prefs in cprefs.items() for v in prefs if c in vprefs.get(v, [])]
    size, pairs = max_bipartite_matching(edges, right_capacity=capacity)
    maximum: dict[str, list[str]] = {v: [] for v in vprefs}
    for c, v in pairs:
        maximum[v].append(c)
    return {
        "stable": {
            "matching": stable,
            "size": sum(len(x) for x in stable.values()),
            "blocking_pairs": blocking_pairs(cprefs, vprefs, stable, receiver_capacity=capacity),
        },
        "maximum": {
            "matching": maximum,
            "size": size,
            "blocking_pairs": blocking_pairs(cprefs, vprefs, maximum, receiver_capacity=capacity),
        },
    }


def team_formation(engine: MatchingEngine, required: list[str], max_exact: int = 18) -> dict:
    """Fewest candidates that together cover ``required`` skills."""
    universe = set(required)
    sets: dict[str, set[str]] = {}
    for cid, c in engine.candidates.items():
        covered = universe & set(c.skills)
        if covered:
            sets[f"C{cid}"] = covered
    # drop candidates whose skills are a subset of another candidate's (cannot improve a cover)
    names = sorted(sets, key=lambda n: (-len(sets[n]), n))
    reduced: dict[str, set[str]] = {}
    for n in names:
        if not any(sets[n] <= sets[m] for m in reduced):
            reduced[n] = sets[n]
    result: dict = {"required": sorted(universe), "candidates_considered": len(reduced)}
    try:
        result["greedy"] = greedy_set_cover(universe, reduced)
    except UncoverableError as err:
        result["error"] = f"No candidate has: {', '.join(sorted(err.missing))}"
        return result
    if len(reduced) <= max_exact:
        result["exact"] = exact_set_cover(universe, reduced)
    else:
        result["exact"] = None
        result["note"] = f"Exact search skipped: {len(reduced)} candidates exceed the limit of {max_exact}."
    result["sets"] = {k: sorted(v) for k, v in reduced.items()}
    return result
