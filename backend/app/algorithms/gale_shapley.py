"""Gale-Shapley deferred acceptance with capacities (many to one).

One side proposes and the other side holds its best offers so far. Either
side may have a capacity, as long as the other side has capacity 1 (the
hospitals and residents setting). Pairs missing from a preference list are
treated as unacceptable.

Time:  O(L) where L is the total length of all preference lists, which is
       O(nm) for n candidates and m vacancies with complete lists.
Space: O(L).
"""

from __future__ import annotations

from collections import deque
from collections.abc import Hashable

from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "every proposer is free; next[p] = 0",
    "while some proposer p has a free seat and has not exhausted its list:",
    "  r = prefs[p][next[p]]; next[p] += 1",
    "  if r does not list p: p is rejected",
    "  else r tentatively holds p",
    "  if r now holds more than capacity[r]: r rejects its least preferred holder",
    "return the held pairs: no blocking pair exists",
]


def gale_shapley(
    proposer_prefs: dict[Hashable, list[Hashable]],
    receiver_prefs: dict[Hashable, list[Hashable]],
    proposer_capacity: dict[Hashable, int] | None = None,
    receiver_capacity: dict[Hashable, int] | None = None,
    tracer: Tracer = NULL_TRACER,
) -> dict[Hashable, list[Hashable]]:
    """Return ``{receiver: [proposers held]}`` for every receiver."""
    pcap = {p: (proposer_capacity or {}).get(p, 1) for p in proposer_prefs}
    rcap = {r: (receiver_capacity or {}).get(r, 1) for r in receiver_prefs}
    if any(c > 1 for c in pcap.values()) and any(c > 1 for c in rcap.values()):
        raise ValueError("capacities above 1 are allowed on one side only")
    rank = {r: {p: i for i, p in enumerate(prefs)} for r, prefs in receiver_prefs.items()}
    next_choice = {p: 0 for p in proposer_prefs}
    held: dict[Hashable, list[Hashable]] = {r: [] for r in receiver_prefs}
    assigned: dict[Hashable, int] = {p: 0 for p in proposer_prefs}
    queue: deque[Hashable] = deque(proposer_prefs)
    round_no = 0

    def snapshot(current=None, target=None, rejected=None) -> dict:
        return {
            "proposers": [str(p) for p in proposer_prefs],
            "receivers": [str(r) for r in receiver_prefs],
            "held": {str(r): [str(p) for p in ps] for r, ps in held.items()},
            "capacity": {str(r): rcap[r] for r in receiver_prefs},
            "current": None if current is None else str(current),
            "target": None if target is None else str(target),
            "rejected": None if rejected is None else str(rejected),
            "round": round_no,
        }

    tracer.emit("init", "Everyone starts free.", line=0, state=snapshot)
    while queue:
        p = queue.popleft()
        while assigned[p] < pcap[p] and next_choice[p] < len(proposer_prefs[p]):
            r = proposer_prefs[p][next_choice[p]]
            next_choice[p] += 1
            round_no += 1
            tracer.count("proposals")
            if r not in rank or p not in rank[r]:
                tracer.emit(
                    "reject", f"{p} proposes to {r}, who does not accept {p}.", line=3, state=lambda p=p, r=r: snapshot(p, r, p)
                )
                continue
            held[r].append(p)
            held[r].sort(key=lambda x, r=r: rank[r][x])
            assigned[p] += 1
            tracer.emit(
                "propose", f"{p} proposes to {r}; {r} holds the offer for now.", line=4, state=lambda p=p, r=r: snapshot(p, r)
            )
            if len(held[r]) > rcap[r]:
                loser = held[r].pop()
                assigned[loser] -= 1
                tracer.count("rejections")
                tracer.emit(
                    "bump",
                    f"{r} is over capacity and rejects {loser}, its least preferred holder.",
                    line=5,
                    state=lambda p=p, r=r, loser=loser: snapshot(p, r, loser),
                )
                if loser != p:
                    queue.append(loser)  # loser has a free seat again
        # p is done: either full or out of choices
    tracer.emit("done", "No proposer can make another useful proposal; the matching is stable.", line=6, state=snapshot)
    return held


def blocking_pairs(
    proposer_prefs: dict[Hashable, list[Hashable]],
    receiver_prefs: dict[Hashable, list[Hashable]],
    matching: dict[Hashable, list[Hashable]],
    proposer_capacity: dict[Hashable, int] | None = None,
    receiver_capacity: dict[Hashable, int] | None = None,
) -> list[tuple[Hashable, Hashable]]:
    """List every (proposer, receiver) pair that would both rather be together."""
    pcap = {p: (proposer_capacity or {}).get(p, 1) for p in proposer_prefs}
    rcap = {r: (receiver_capacity or {}).get(r, 1) for r in receiver_prefs}
    prank = {p: {r: i for i, r in enumerate(prefs)} for p, prefs in proposer_prefs.items()}
    rrank = {r: {p: i for i, p in enumerate(prefs)} for r, prefs in receiver_prefs.items()}
    partners: dict[Hashable, list[Hashable]] = {p: [] for p in proposer_prefs}
    for r, ps in matching.items():
        for p in ps:
            partners[p].append(r)
    result = []
    for p, prefs in proposer_prefs.items():
        for r in prefs:
            if r in partners[p] or r not in rrank or p not in rrank[r]:
                continue
            p_wants = len(partners[p]) < pcap[p] or any(prank[p][r] < prank[p][x] for x in partners[p])
            held = matching.get(r, [])
            r_wants = len(held) < rcap[r] or any(rrank[r][p] < rrank[r][x] for x in held)
            if p_wants and r_wants:
                result.append((p, r))
    return result
