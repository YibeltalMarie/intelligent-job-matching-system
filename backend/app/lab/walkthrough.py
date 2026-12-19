"""Match walkthroughs: the real ranking pipeline for one seeker or one job,
recorded stage by stage for the Simulation Lab.

Every stage calls the same functions the application uses, with a recording
tracer, on real data. The Lab's algorithm pages run each algorithm on its own;
these walkthroughs show the part each one plays in a real result.

A stage is a dict with an id, a title, the algorithms involved, a short
explanation, optional pseudocode, a list of events (each with display
panels) and a few facts. The frontend replays the events with the same step
player as the algorithm pages.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Hashable
from dataclasses import dataclass, field
from typing import Any

from ..algorithms import (
    Graph,
    Tracer,
    UnionFind,
    argsort,
    dijkstra,
    edit_distance_with_trace,
    kahn_topological_sort,
    lcp_array,
    path_to,
    suffix_array,
    top_k,
)
from ..algorithms.rabin_karp import BASE, MOD, _hash
from ..algorithms.tracing import CountingView
from ..services.matching import CandidateRecord, MatchingEngine, ScoredMatch
from ..services.taxonomy import SkillTaxonomy
from .layout import circle_layout, dag_layers, layered_layout, tree_layout
from .registry import cell, edge, graph_panel, grid_panel, kv_panel, list_panel, m_dij, m_heap, m_topo, m_uf, node, text_panel

MAX_EVENTS = 220  # per stage; keeps responses small
TEXT_LIMIT = 2400  # characters of a CV shown in text panels


# ---------------------------------------------------------------- helpers
def ev(kind: str, message: str, panels: list[dict], counters: dict | None = None, line: int | None = None) -> dict:
    return {"kind": kind, "message": message, "line": line, "counters": counters or {}, "panels": panels}


def number(events: list[dict]) -> list[dict]:
    if len(events) > MAX_EVENTS:  # keep the start and the end, which carry the story
        events = events[: MAX_EVENTS - 20] + events[-20:]
    for i, e in enumerate(events):
        e["step"] = i
    return events


def recorded(tracer: Tracer, present: Callable[[dict], list[dict]], keep: Callable[[dict], bool] | None = None) -> list[dict]:
    out = []
    for e in tracer.events:
        if keep is None or keep(e):
            out.append(ev(e["kind"], e["message"], present(e["state"]), e["counters"], e["line"]))
    return out


@dataclass
class Stage:
    id: str
    title: str
    algorithms: list[str]
    summary: str
    events: list[dict] = field(default_factory=list)
    facts: list[tuple[str, Any]] = field(default_factory=list)
    pseudocode: list[str] | None = None
    lab: str | None = None

    def out(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "algorithms": self.algorithms,
            "summary": self.summary,
            "pseudocode": self.pseudocode,
            "lab": self.lab,
            "facts": [[k, "" if v is None else str(v)] for k, v in self.facts],
            "events": number(self.events),
        }


def short(text: str | None, n: int = 22) -> str:
    text = text or ""
    return text if len(text) <= n else text[: n - 1] + "…"


# ------------------------------------------------------- 1. read the text
def extraction_stage(engine_state, text: str, title: str, what: str) -> tuple[Stage, list[str]]:
    """Aho-Corasick finds dictionary terms, edit distance fixes typos and
    union find maps every spelling to one canonical skill."""
    tax: SkillTaxonomy = engine_state.taxonomy
    extractor = engine_state.extractor
    shown = text[:TEXT_LIMIT]
    spans: list[tuple[int, int, str, str]] = []
    counter = Tracer(record_events=False)
    result = extractor.extract(text, spans=spans, tracer=counter)
    stage = Stage(
        "extract",
        title,
        ["aho_corasick", "edit_distance", "union_find"],
        f"Aho-Corasick scans the {what} once against every skill name and alias. Words it does not know are compared with the "
        "dictionary by edit distance to catch typos. Union find maps every spelling to one canonical skill.",
        lab="aho_corasick",
    )
    patterns = len(tax.patterns())
    stage.events.append(
        ev(
            "start",
            f"The automaton holds {patterns} terms (skill names and aliases) in one trie with failure links.",
            [
                text_panel(f"{what.capitalize()} text", shown, []),
                kv_panel("Automaton", [("terms", patterns), ("text length", len(text))]),
            ],
        )
    )
    found: list[str] = []
    marks: list[dict] = []
    for start, end, sid, term in spans:
        if start >= len(shown):
            break
        name = tax.name(sid)
        if name not in found:
            found.append(name)
        marks.append({"start": start, "end": end, "tone": "done"})
        current = [*marks[:-1], {"start": start, "end": end, "tone": "active"}]
        alias = "" if term == name.lower() else f" (alias '{term}')"
        stage.events.append(
            ev(
                "match",
                f"Found '{text[start:end]}' at position {start}{alias}: skill {name}.",
                [text_panel(f"{what.capitalize()} text", shown, current, start), list_panel("Skills found", found, "done")],
            )
        )
    for c in result.corrections[:3]:
        ed_tracer = Tracer(record_events=True, limit=600)
        edit_distance_with_trace(c["found"].lower()[:16], c["matched"][:16], ed_tracer)
        last = ed_tracer.events[-1]["state"] if ed_tracer.events else None
        pos = text.find(c["found"])
        panels = [
            text_panel(
                f"{what.capitalize()} text", shown, [*marks, {"start": pos, "end": pos + len(c["found"]), "tone": "danger"}], pos
            )
        ]
        if last:
            panels.append(_edit_grid(last))
        found.append(tax.name(c["skill"]))
        stage.events.append(
            ev(
                "typo",
                f"'{c['found']}' is not in the dictionary. Edit distance {c['distance']} to '{c['matched']}', "
                f"so it counts as {tax.name(c['skill'])}.",
                panels,
            )
        )
    # union find: show how the spellings that appeared group into canonical skills
    aliased = [(term, sid) for _, _, sid, term in spans if term not in (tax.name(sid).lower(), sid.replace("_", " "))]
    sample = list(dict.fromkeys(aliased))[:4]
    if not sample:
        sample = [(a.lower(), s) for s in result.skills[:3] for a in tax.skills[s].aliases[:1]]
    if sample:
        uf_tracer = Tracer(record_events=True, limit=80)
        uf = UnionFind(tracer=uf_tracer)
        for _term, sid in sample:
            for spelling in [sid, *tax.terms_for(tax.skills[sid])][:4]:
                uf.make_set(spelling)
            for spelling in tax.terms_for(tax.skills[sid])[:3]:
                uf.union(sid, spelling)
        uf_events = recorded(uf_tracer, _uf_panels)
        stage.events.extend(uf_events[-12:])
    stage.events.append(
        ev(
            "done",
            f"Done: {len(result.skills)} skills"
            + (f", {len(result.corrections)} typo fixed" if result.corrections else "")
            + ".",
            [
                text_panel(f"{what.capitalize()} text", shown, marks),
                kv_panel("Spelling in the text → canonical skill", [(t, tax.name(s)) for _, _, s, t in spans][:20]),
            ],
            dict(counter.counters),
        )
    )
    stage.facts = [
        ("skills found", len(result.skills)),
        ("typos fixed", len(result.corrections)),
        ("years of experience read", f"{result.years_experience:g}"),
        ("characters scanned", counter.counters.get("characters", 0)),
    ]
    return stage, result.skills


def _edit_grid(state: dict) -> dict:
    a, b, table = state["a"], state["b"], state["table"]
    path = {tuple(p) for p in state.get("path", [])}
    rows = [[cell(v, "done" if (i, j) in path else None) for j, v in enumerate(row)] for i, row in enumerate(table)]
    return grid_panel("Edit distance table (green = cheapest path)", ["ε", *b], rows, ["ε", *a])


def _uf_panels(state: dict) -> list[dict]:
    parent = {k: (None if v == k else v) for k, v in state["parent"].items()}
    pos = tree_layout(parent)
    hl = set(state.get("highlight", []))
    nodes = [node(k, k, pos[k], "active" if k in hl else ("highlight" if parent[k] is None else "default")) for k in parent]
    return [
        graph_panel(
            "Alias groups (union find forest; roots are canonical ids)",
            nodes,
            [edge(k, v) for k, v in parent.items() if v is not None],
            True,
        )
    ]


# --------------------------------------------------- 2. build the job pool
def pool_stage(
    title: str,
    summary: str,
    keys: list[str],
    index,
    tax: SkillTaxonomy,
    label: Callable[[int], str],
    allowed: set[int] | None,
    allowed_note: str,
    neighbors: bool = False,
) -> tuple[Stage, list[int]]:
    """Inverted index lookups on the project's own hash table."""
    stage = Stage("pool", title, ["hash_table"], summary, lab="hash_table")
    table = index._table
    rows: list[list[dict]] = []
    pool: set[int] = set()
    lookups = []
    for sid in keys:
        lookups.append((sid, sid))
        if neighbors:
            lookups.extend((nbr, sid) for nbr in tax.related.neighbors(sid))
    for key, via in lookups[:40]:
        ids = index.lookup(key)
        bucket = table._index(key)
        chain = len(table._buckets[bucket])
        new = ids - pool
        pool |= ids
        note = "" if key == via else f" (next to {tax.name(via)})"
        rows.append(
            [
                cell(tax.name(key) + note, "active"),
                cell(bucket),
                cell(chain),
                cell(len(ids)),
                cell(len(new), "done" if new else None),
            ]
        )
        for r in rows[:-1]:
            r[0]["tone"] = None
        stage.events.append(
            ev(
                "lookup",
                f"Look up {tax.name(key)}{note}: bucket {bucket} of {table.capacity}, chain length {chain}, "
                f"{len(ids)} records, {len(new)} new.",
                [
                    grid_panel("Hash index lookups", ["skill", "bucket", "chain", "records", "new"], copy.deepcopy(rows[-14:])),
                    list_panel(f"Pool so far ({len(pool)})", [label(i) for i in sorted(pool)][:30]),
                ],
                {"lookups": len(rows)},
            )
        )
    final = sorted(pool & allowed) if allowed is not None else sorted(pool)
    removed = len(pool) - len(final)
    stage.events.append(
        ev(
            "filter",
            f"{allowed_note}: {len(final)} kept, {removed} removed.",
            [list_panel(f"Final pool ({len(final)})", [label(i) for i in final][:40], "done")],
            {"lookups": len(rows)},
        )
    )
    stage.facts = [("lookups", len(rows)), ("records reached", len(pool)), ("pool after filter", len(final))]
    return stage, final


# ------------------------------------------------------- 3. skill gap
def dijkstra_stage(engine: MatchingEngine, sources: list[str], targets: list[str], who: str) -> Stage:
    tax = engine.taxonomy
    stage = Stage(
        "gap",
        "Measure the skill gap",
        ["dijkstra"],
        f"Dijkstra starts from every skill {who} already has at once (multiple sources) and spreads over the "
        "related skill graph. "
        "The distance to a missing skill is the gap feature of the score. The search stops at the gap cap.",
        pseudocode=m_dij.PSEUDOCODE,
        lab="dijkstra",
    )
    tracer = Tracer(record_events=True, limit=4000)
    dist, parent = dijkstra(tax.related, sources, tracer, max_distance=engine.max_gap)
    relevant: list[str] = []
    for t in targets:
        for v in path_to(parent, t) if t in dist else [t]:
            if v not in relevant:
                relevant.append(v)
    for s in sources:
        if len(relevant) >= 14:
            break
        if s not in relevant:
            relevant.append(s)
    rel = set(relevant)
    pos = circle_layout(relevant)
    gedges_all = [(u, v, w) for u, v, w in tax.related.edges() if u in rel and v in rel]
    target_set = set(targets)

    def present(state: dict) -> list[dict]:
        settled = set(state["settled"])
        d = state["dist"]
        par = state["parent"]
        cur = tuple(state["edge"]) if state.get("edge") else None
        tree = {(p, c) for c, p in par.items() if p is not None}

        def tone(v: str) -> str:
            if v == state.get("current"):
                return "active"
            if v in settled:
                return "done"
            if v in d:
                return "frontier"
            return "highlight" if v in target_set else "default"

        nodes = [node(v, tax.name(v), pos[v], tone(v), f"d={d[v]:g}" if v in d else "d=∞") for v in relevant]
        es = []
        for u, v, w in gedges_all:
            t = "active" if cur in ((u, v), (v, u)) else ("done" if (u, v) in tree or (v, u) in tree else "default")
            es.append(edge(u, v, f"{w:g}", t))
        heap = [h for h in state["heap"] if h.split(":")[0] in rel]
        return [
            graph_panel("Related skill graph near the missing skills (purple = missing, green = settled)", nodes, es),
            list_panel("Heap (skill:distance)", heap[:16]),
        ]

    def keep(e: dict) -> bool:  # only steps that change something in the drawn part of the graph
        st = e["state"]
        if e["kind"] == "init":
            return True
        if e["kind"] == "relax":
            return bool(st.get("edge")) and st["edge"][1] in rel
        return st.get("current") in rel

    stage.events = recorded(tracer, present, keep)
    rows = []
    for t in targets:
        if t in dist:
            p = path_to(parent, t)
            rows.append(
                [cell(tax.name(t)), cell(f"{dist[t]:g}", "done"), cell(tax.name(p[0])), cell(" → ".join(tax.name(x) for x in p))]
            )
        else:
            rows.append(
                [cell(tax.name(t)), cell(f"> {engine.max_gap:g}", "danger"), cell("none"), cell("not connected within the cap")]
            )
    stage.events.append(
        ev(
            "done",
            "Distances to every missing skill. A larger distance lowers the score more.",
            [grid_panel("Missing skill distances", ["missing skill", "distance", "nearest known", "path"], rows)],
            dict(tracer.counters),
        )
    )
    stage.facts = [
        ("sources", len(sources)),
        ("missing skills measured", len(targets)),
        ("vertices settled", tracer.counters.get("settled", 0)),
        ("edges relaxed", tracer.counters.get("relaxations", 0)),
    ]
    return stage


# ----------------------------------------------------------- 4. scoring
FEATURE_COLUMNS = ["semantic", "keyword", "coverage", "gap", "experience"]


def scoring_stage(rows: list[tuple[str, ScoredMatch]], what: str, weights: dict[str, float]) -> Stage:
    stage = Stage(
        "score",
        f"Score every {what}",
        ["tfidf", "dijkstra"],
        "Each record gets five features in [0, 1]: semantic similarity, TF-IDF keyword similarity, coverage of required skills, "
        "skill gap from Dijkstra (smaller is better) and experience. The score is their weighted sum.",
    )
    done: list[list[dict]] = []
    for label, m in rows[:40]:
        row = (
            [cell(label, "active")] + [cell(f"{m.features[f]:.2f}") for f in FEATURE_COLUMNS] + [cell(f"{m.score:.3f}", "active")]
        )
        for r in done:
            r[0]["tone"] = None
            r[-1]["tone"] = None
        done.append(row)
        cov = f"{len(m.matched_skills)}/{len(m.matched_skills) + len(m.missing_skills)}"
        stage.events.append(
            ev(
                "score",
                f"{label}: coverage {cov}, gap {m.features['gap']:.2f}, "
                f"experience {m.features['experience']:.2f} → score {m.score:.3f}.",
                [
                    grid_panel(
                        "Feature table",
                        [what, "semantic", "keywords", "coverage", "gap", "experience", "score"],
                        copy.deepcopy(done[-16:]),
                    ),
                    kv_panel("Contribution of each feature", [(f, f"{m.contributions[f]:.3f}") for f in FEATURE_COLUMNS]),
                ],
                {"scored": len(done)},
            )
        )
    stage.facts = [("records scored", len(rows))] + [(f"weight {k}", f"{v:.2f}") for k, v in weights.items() if v > 0]
    return stage


# ------------------------------------------------------------ 5. top k
@dataclass(order=True)
class RankKey:
    score: float
    tie: int
    label: str = field(compare=False)

    def __str__(self) -> str:  # shown in heap messages, and parsed back into node labels
        return f"{self.score:.2f} ({self.label})"


def heap_stage(items: list[tuple[int, str, float]], k: int, what: str) -> tuple[Stage, list[int]]:
    """``items`` are (id, label, score). Ties go to the lower id, as in the application."""
    stage = Stage(
        "topk",
        f"Pick the top {k} with a binary heap",
        ["binary_heap"],
        f"A min heap holds the best {k} {what} seen so far. Its root is the weakest one kept, so each new score is compared "
        f"with the root only: O(n log k) for n {what}, with no full sort.",
        pseudocode=m_heap.PSEUDOCODE,
        lab="binary_heap",
    )
    tracer = Tracer(record_events=True, limit=3000)
    keys = {i: RankKey(s, -i, short(lbl, 11)) for i, lbl, s in items}
    ranked = top_k([i for i, _, _ in items], k, key=lambda i: keys[i], tracer=tracer)

    def present(state: dict) -> list[dict]:
        arr = state["array"]
        active = set(state.get("active", []))
        par = {i: ((i - 1) // 2 if i > 0 else None) for i in range(len(arr))}
        pos = tree_layout(par) if arr else {}
        nodes = []
        for i, v in enumerate(arr):
            score, _, lbl = v.partition(" (")
            nodes.append(
                node(i, score, pos[i], "active" if i in active else ("highlight" if i == 0 else "default"), lbl.rstrip(")"))
            )
        return [
            graph_panel(
                f"Min heap of the best {k} so far (root = weakest kept)", nodes, [edge(par[i], i) for i in range(1, len(arr))]
            ),
            grid_panel(
                "Array view",
                [str(i) for i in range(len(arr))],
                [[cell(v.split(" (")[0], "active" if i in active else None) for i, v in enumerate(arr)]],
            ),
        ]

    stage.events = recorded(tracer, present)
    names = {i: lbl for i, lbl, _ in items}
    scores = {i: s for i, _, s in items}
    stage.events.append(
        ev(
            "done",
            f"Popping the heap gives the top {len(ranked)} in order.",
            [
                grid_panel(
                    f"Top {k}",
                    ["rank", what, "score"],
                    [[cell(r + 1), cell(names[i]), cell(f"{scores[i]:.3f}", "done")] for r, i in enumerate(ranked)],
                )
            ],
            dict(tracer.counters),
        )
    )
    stage.facts = [
        (f"{what} ranked", len(items)),
        ("k", k),
        ("comparisons", tracer.counters.get("comparisons", 0)),
        ("swaps", tracer.counters.get("swaps", 0)),
    ]
    return stage, ranked


# ------------------------------------------------------- 6. learning path
def learning_stage(tax: SkillTaxonomy, known: list[str], missing: list[str], target_label: str) -> Stage:
    stage = Stage(
        "path",
        "Order the learning path",
        ["topological_sort"],
        f"For {target_label}, every missing skill and the unknown prerequisites behind it form a small directed graph. "
        "Kahn's topological sort orders it so each skill comes after what it builds on.",
        pseudocode=m_topo.PSEUDOCODE,
        lab="topological_sort",
    )
    known_set = set(known)
    reverse: dict[Hashable, list[Hashable]] = {}
    for u, v, _ in tax.prerequisites.edges():
        reverse.setdefault(v, []).append(u)
    needed: list[str] = []
    stack = [m for m in missing if m not in known_set]
    while stack:
        s = stack.pop()
        if s in needed or s in known_set:
            continue
        needed.append(s)
        stack.extend(reverse.get(s, []))
    if not needed:
        stage.events.append(
            ev(
                "done",
                "Nothing is missing, so there is nothing to learn for this match.",
                [list_panel("Learning order", [], "done")],
            )
        )
        stage.facts = [("skills to learn", 0)]
        return stage
    sub = Graph(directed=True)
    for s in needed:
        sub.add_vertex(s)
    edges = [(u, v) for u, v, _ in tax.prerequisites.edges() if u in needed and v in needed]
    for u, v in edges:
        sub.add_edge(u, v)
    layers = dag_layers(needed, edges)
    pos = layered_layout(layers) if layers else circle_layout(needed)

    def present(state: dict) -> list[dict]:
        out = set(state["order"])
        queue = set(state["queue"])

        def tone(v: str) -> str:
            if v == state.get("current"):
                return "active"
            if v in out:
                return "done"
            return "frontier" if v in queue else "default"

        nodes = [node(v, tax.name(v), pos[v], tone(v), f"in={state['indegree'].get(v, 0)}") for v in needed]
        es = [edge(u, v, None, "muted" if u in out else "default") for u, v in edges]
        return [
            graph_panel("Missing skills and their prerequisites (in = remaining prerequisites)", nodes, es, directed=True),
            list_panel("Ready queue", [tax.name(x) for x in state["queue"]]),
            list_panel("Learning order", [tax.name(x) for x in state["order"]], "done"),
        ]

    tracer = Tracer(record_events=True, limit=400)
    order = kahn_topological_sort(sub, tracer)
    stage.events = recorded(tracer, present)
    stage.facts = [("skills to learn", len(order)), ("prerequisite links", len(edges)), ("first step", tax.name(order[0]))]
    return stage


# ------------------------------------------------------------ comparisons
def comparisons(
    engine: MatchingEngine,
    scored_with: list[tuple[int, str, ScoredMatch]],
    scored_without: dict[int, ScoredMatch],
    k: int,
    what: str,
) -> dict:
    """Rank with and without the skill gap, and the cost of heap top k against a full merge sort."""

    def order(items: dict[int, float]) -> list[int]:
        return [i for i in top_k(list(items), len(items), key=lambda i: (items[i], -i))]

    with_gap = order({i: m.score for i, _, m in scored_with})
    without = order({i: m.score for i, m in scored_without.items()})
    rank_a = {i: r + 1 for r, i in enumerate(with_gap)}
    rank_b = {i: r + 1 for r, i in enumerate(without)}
    shown = list(dict.fromkeys(with_gap[:k] + without[:k]))
    labels = {i: lbl for i, lbl, _ in scored_with}
    rows = []
    for i in sorted(shown, key=lambda i: rank_a[i]):
        change = rank_b[i] - rank_a[i]
        rows.append(
            {
                "label": labels[i],
                "rank_with_gap": rank_a[i],
                "rank_without_gap": rank_b[i],
                "change": change,
                "score_with_gap": round(next(m.score for j, _, m in scored_with if j == i), 4),
                "score_without_gap": round(scored_without[i].score, 4),
                "in_top_k": [rank_a[i] <= k, rank_b[i] <= k],
            }
        )
    keys = [(m.score, -i) for i, _, m in scored_with]
    heap_counter = Tracer(record_events=False)
    top_k(keys, min(k, len(keys)), tracer=heap_counter)
    sort_counter = Tracer(record_events=False)
    argsort(keys, reverse=True, tracer=sort_counter)
    moved = sum(1 for r in rows if r["in_top_k"][0] != r["in_top_k"][1])
    return {
        "what": what,
        "k": k,
        "ablation": rows,
        "ablation_note": f"Without the skill gap feature, {moved} {what} enter or leave the top {k}.",
        "cost": {
            "n": len(keys),
            "heap": dict(heap_counter.counters),
            "merge_sort": dict(sort_counter.counters),
        },
    }


# ============================================================ entry points
def seeker_walkthrough(state, db_candidate, jobs: dict[int, Any], visible: set[int], k: int, job_id: int | None) -> dict:
    engine: MatchingEngine = state.engine
    tax = state.taxonomy
    stages: list[dict] = []

    s1, _ = extraction_stage(state, db_candidate.cv_text, "Read the CV", "CV")
    stages.append(s1.out())

    skills = list(db_candidate.skills or [])
    label = lambda i: short(f"{jobs[i].title} · {jobs[i].company}", 34) if i in jobs else f"job {i}"  # noqa: E731
    s2, pool = pool_stage(
        "Find jobs that share a skill",
        "Each of the seeker's skills is looked up in the inverted index skill → jobs, "
        "stored in the project's chained hash table. "
        "Only jobs that share at least one skill are scored. Then the pool keeps open jobs of verified companies only.",
        skills,
        engine.vacancy_skills,
        tax,
        label,
        visible,
        "Keep open jobs of verified, active companies",
    )
    if not pool:
        pool = sorted(visible)
    record = engine.get_candidate(db_candidate.id)
    scored = [(vid, label(vid), engine.score(record, engine.get_vacancy(vid))) for vid in pool]
    no_gap = {vid: engine.score(record, engine.get_vacancy(vid), mode="no_gap") for vid in pool}
    k = max(1, min(k, len(scored))) if scored else k
    s5, ranked = heap_stage([(vid, lbl, m.score) for vid, lbl, m in scored], k, "jobs")
    chosen = (
        job_id
        if job_id in jobs
        else (next((v for v in ranked if any(m.missing_skills for j, _, m in scored if j == v)), ranked[0] if ranked else None))
    )
    by_id = {vid: m for vid, _, m in scored}
    chosen_match = by_id.get(chosen) if chosen is not None else None
    if chosen_match is None and chosen is not None:
        chosen_match = engine.score(record, engine.get_vacancy(chosen))
    targets = list(dict.fromkeys(s for v in ranked for s in by_id[v].missing_skills))[:10]
    if chosen_match:
        targets = list(dict.fromkeys(chosen_match.missing_skills + targets))[:10]
    stages.append(s2.out())
    stages.append(dijkstra_stage(engine, skills, targets, "the seeker").out())
    stages.append(scoring_stage([(lbl, m) for _, lbl, m in scored], "job", engine.mode_weights("combined")).out())
    stages.append(s5.out())
    if chosen is not None and chosen_match is not None:
        stages.append(learning_stage(tax, skills, chosen_match.missing_skills, label(chosen)).out())
    return {
        "kind": "seeker",
        "subject": {"id": db_candidate.id, "name": db_candidate.name, "headline": db_candidate.headline, "skills": len(skills)},
        "k": k,
        "chosen": {"id": chosen, "label": label(chosen)} if chosen is not None else None,
        "result": [{"id": v, "label": label(v), "score": round(by_id[v].score, 4)} for v in ranked],
        "stages": stages,
        "comparison": comparisons(engine, scored, no_gap, k, "jobs") if scored else None,
    }


def company_walkthrough(
    state, job, applications: list, people: dict[int, Any], suggestion_ids: set[int], k: int, application_id: int | None
) -> dict:
    engine: MatchingEngine = state.engine
    tax = state.taxonomy
    stages: list[dict] = []

    s1, _ = extraction_stage(state, f"{job.title}\n{job.description}", "Read the job post", "job post")
    s1.facts.append(("required skills chosen by the company", ", ".join(tax.name(s) for s in job.required_skills) or "none"))
    stages.append(s1.out())

    def who(a) -> str:
        c = people.get(a.candidate_id)
        return short(c.name if c and not a.anonymized else f"Deleted account {a.id}", 26)

    active = [a for a in applications if a.status not in ("withdrawn", "rejected")]
    records = {
        a.id: CandidateRecord(id=a.id, name="", text=a.cv_text, skills=list(a.skills or []), years_experience=a.years_experience)
        for a in active
    }
    v = engine.get_vacancy(job.id)
    engine._ensure_vectors()
    scored = [(a.id, who(a), engine.score(records[a.id], v)) for a in active]
    no_gap = {a.id: engine.score(records[a.id], v, mode="no_gap") for a in active}
    k = max(1, min(k, len(scored))) if scored else k
    s5, ranked = heap_stage([(i, lbl, m.score) for i, lbl, m in scored], k, "applicants") if scored else (None, [])
    by_id = {i: m for i, _, m in scored}
    chosen = (
        application_id
        if application_id in by_id
        else next((i for i in ranked if by_id[i].missing_skills), ranked[0] if ranked else None)
    )

    if chosen is not None:
        app = next(a for a in active if a.id == chosen)
        stages.append(
            dijkstra_stage(
                engine, list(app.skills or []), by_id[chosen].missing_skills, f"{who(app)} (from the CV snapshot)"
            ).out()
        )
    stages.append(scoring_stage([(lbl, m) for _, lbl, m in scored], "applicant", engine.mode_weights("combined")).out())
    if s5 is not None:
        stages.append(s5.out())
    if chosen is not None:
        app = next(a for a in active if a.id == chosen)
        stages.append(learning_stage(tax, list(app.skills or []), by_id[chosen].missing_skills, who(app)).out())

    name_of = lambda cid: f"seeker {cid}"  # noqa: E731  (anonymous in the company view)
    s6, pool = pool_stage(
        "Find suggested candidates",
        "For suggested candidates the index runs the other way: skill → seekers. "
        "Each required skill and its direct neighbours on the "
        "skill graph are looked up, then the pool keeps seekers who turned on Open to offers and have not applied.",
        list(job.required_skills),
        engine.candidate_skills,
        tax,
        name_of,
        suggestion_ids,
        "Keep opted in seekers with an active account who have not applied",
        neighbors=True,
    )
    s6.id = "suggested"
    s6.facts.append(("suggested shown", min(job.top_k, len(pool))))
    stages.append(s6.out())
    return {
        "kind": "company",
        "subject": {"id": job.id, "title": job.title, "company": job.company, "applicants": len(active)},
        "k": k,
        "chosen": {"id": chosen, "label": next((lbl for i, lbl, _ in scored if i == chosen), None)}
        if chosen is not None
        else None,
        "result": [
            {"id": i, "label": next(lbl for j, lbl, _ in scored if j == i), "score": round(by_id[i].score, 4)} for i in ranked
        ],
        "stages": stages,
        "comparison": comparisons(engine, scored, no_gap, k, "applicants") if scored else None,
    }


# ===================================================== duplicate walkthrough
_WORDS = re.compile(r"[a-z0-9+#]+")


def duplicate_walkthrough(
    a, b, all_pairs: list[dict], group: list[int], names: dict[int, str], window: int = 5, boilerplate: set[int] | None = None
) -> dict:
    """``a`` and ``b`` are candidate rows; ``all_pairs`` are the pairs found in the whole dataset.

    ``boilerplate`` holds fingerprints shared by so many CVs that the duplicate
    check ignores them (common phrases); the similarity here applies the same rule.
    """
    boilerplate = boilerplate or set()
    stages = []
    # 1. fingerprints
    st = Stage(
        "fingerprints",
        "Fingerprint both CVs",
        ["rabin_karp"],
        f"Each CV becomes a list of words. A rolling hash (the Rabin-Karp idea) gives every run of {window} words a number "
        "in O(1) after the first. CVs that share many numbers share many phrases.",
        lab="rabin_karp",
    )
    prints = {}
    for c in (a, b):
        lower = c.cv_text.lower()
        tokens = list(_WORDS.finditer(lower))
        codes = [_hash(t.group()) for t in tokens]
        high = pow(BASE, window - 1, MOD)
        h = 0
        values = []
        for i, code in enumerate(codes):
            if i >= window:
                h = ((h - codes[i - window] * high) * BASE + code) % MOD
            else:
                h = (h * BASE + code) % MOD
            if i >= window - 1:
                values.append((i - window + 1, h))
        prints[c.id] = {h for _, h in values}
        shown = lower[:TEXT_LIMIT]
        for n, (start, hv) in enumerate(values[:8]):
            s, e = tokens[start].start(), tokens[start + window - 1].end()
            rolled = "first window: hash built word by word" if n == 0 else "roll: remove the first word, add the next one"
            st.events.append(
                ev(
                    "window",
                    f"{names[c.id]}, window {n + 1}: '{lower[s:e]}' → {hv} ({rolled}).",
                    [
                        text_panel(f"CV of {names[c.id]}", shown, [{"start": s, "end": e, "tone": "active"}], s),
                        kv_panel("Rolling hash", [("window", n + 1), ("value", hv), ("modulus", MOD)]),
                    ],
                )
            )
        st.events.append(
            ev(
                "count",
                f"{names[c.id]}: {len(values)} windows, {len(prints[c.id])} distinct fingerprints.",
                [kv_panel("Fingerprints", [("windows", len(values)), ("distinct", len(prints[c.id]))])],
            )
        )
    shared_all = prints[a.id] & prints[b.id]
    shared = shared_all - boilerplate
    union_size = len(prints[a.id]) + len(prints[b.id]) - len(shared)
    sim = len(shared) / union_size if union_size else 0.0
    st.events.append(
        ev(
            "compare",
            f"They share {len(shared_all)} fingerprints. {len(shared_all) - len(shared)} of them are common phrases "
            "found in many CVs and are "
            f"ignored, leaving {len(shared)}. Jaccard similarity: {len(shared)} / {union_size} = {sim:.2f}.",
            [
                kv_panel(
                    "Similarity",
                    [
                        ("shared", len(shared_all)),
                        ("common phrases ignored", len(shared_all) - len(shared)),
                        ("counted", len(shared)),
                        ("union", union_size),
                        ("Jaccard", f"{sim:.3f}"),
                    ],
                )
            ],
        )
    )
    st.facts = [("shared fingerprints", len(shared)), ("Jaccard similarity", f"{sim:.2f}")]
    stages.append(st.out())

    # 2. suffix array and LCP
    sa_stage = Stage(
        "passage",
        "Find the longest shared passage",
        ["suffix_array"],
        "The two CVs are joined as A # B and all suffixes are sorted (prefix doubling). "
        "Kasai's algorithm gives the longest common prefix "
        "of each pair of neighbours. The largest LCP between a suffix of A and a suffix of B is the longest shared passage.",
        lab="suffix_array",
    )
    ta, tb = a.cv_text[:1500].lower(), b.cv_text[:1500].lower()
    s = ta + "\x00" + tb
    counter = Tracer(record_events=False)
    sa = suffix_array(s, CountingView(counter))
    lcp = lcp_array(s, sa, CountingView(counter))
    boundary = len(ta)
    best_i, best_len = 0, 0
    for i in range(1, len(s)):
        left, right = sa[i - 1], sa[i]
        if (left < boundary) != (right < boundary) and boundary not in (left, right) and lcp[i] > best_len:
            best_i, best_len = i, lcp[i]
    sa_stage.events.append(
        ev(
            "sort",
            f"Sorted {len(s)} suffixes of A # B.",
            [kv_panel("Suffix array", [("suffixes", len(s)), ("operations", sum(counter.counters.values()))])],
            dict(counter.counters),
        )
    )
    lo, hi = max(1, best_i - 4), min(len(s), best_i + 5)
    rows = []
    for i in range(lo, hi):
        start = sa[i]
        side = "A" if start < boundary else ("B" if start > boundary else "#")
        tone = "done" if i in (best_i - 1, best_i) else None
        rows.append(
            [
                cell(i),
                cell(side, tone),
                cell(s[start : start + 46].replace("\x00", "#").replace("\n", " "), tone),
                cell(lcp[i], tone),
            ]
        )
    sa_stage.events.append(
        ev(
            "lcp",
            f"Neighbours {best_i - 1} and {best_i} come from different CVs and share {best_len} characters, "
            "the largest such LCP.",
            [grid_panel("Sorted suffixes around the best pair", ["rank", "CV", "suffix", "LCP"], rows)],
            dict(counter.counters),
        )
    )
    passage = s[sa[best_i] : sa[best_i] + best_len]
    marks_a = (
        [{"start": ta.find(passage), "end": ta.find(passage) + len(passage), "tone": "done"}] if passage and passage in ta else []
    )
    marks_b = (
        [{"start": tb.find(passage), "end": tb.find(passage) + len(passage), "tone": "done"}] if passage and passage in tb else []
    )
    sa_stage.events.append(
        ev(
            "passage",
            f"The shared passage is {best_len} characters long.",
            [text_panel(f"CV of {names[a.id]}", ta, marks_a), text_panel(f"CV of {names[b.id]}", tb, marks_b)],
        )
    )
    sa_stage.facts = [("characters compared", len(s)), ("longest shared passage", f"{best_len} characters")]
    stages.append(sa_stage.out())

    # 3. union find groups
    uf_stage = Stage(
        "groups",
        "Group the copies",
        ["union_find"],
        "Every pair above the threshold is joined with union find, so copies of copies land in one group, "
        "whatever order the pairs arrive in.",
        pseudocode=m_uf.PSEUDOCODE,
        lab="union_find",
    )
    tracer = Tracer(record_events=True, limit=400)
    uf = UnionFind(tracer=tracer)
    focus = set(group)
    involved = sorted({p["a"] for p in all_pairs} | {p["b"] for p in all_pairs})
    for cid in involved:
        uf.make_set(f"C{cid}")
    for p in all_pairs:
        uf.union(f"C{p['a']}", f"C{p['b']}")

    def present(state: dict) -> list[dict]:
        parent = {k: (None if v == k else v) for k, v in state["parent"].items()}
        pos = tree_layout(parent)
        hl = set(state.get("highlight", []))
        nodes = []
        for k_ in parent:
            cid = int(k_[1:])
            tone = "active" if k_ in hl else ("done" if cid in focus else ("highlight" if parent[k_] is None else "default"))
            nodes.append(node(k_, k_, pos[k_], tone, short(names.get(cid, ""), 12)))
        return [
            graph_panel(
                "Duplicate groups (green = the group you opened)",
                nodes,
                [edge(k_, v) for k_, v in parent.items() if v is not None],
                True,
            )
        ]

    uf_stage.events = recorded(tracer, present)
    groups = [sorted(g) for g in uf.groups().values() if len(g) > 1]
    uf_stage.facts = [("pairs above the threshold", len(all_pairs)), ("groups", len(groups))]
    stages.append(uf_stage.out())
    return {
        "kind": "duplicates",
        "subject": {
            "a": names[a.id],
            "b": names[b.id],
            "similarity": round(sim, 3),
            "group": [names.get(i, str(i)) for i in group],
        },
        "stages": stages,
    }


# ===================================================== prerequisite cycle check
def cycle_check(tax: SkillTaxonomy, before: str, after: str) -> dict:
    """Trace the DFS that checks a new prerequisite edge ``before → after``.

    Adding the edge creates a cycle exactly when ``before`` can already be
    reached from ``after``. The DFS runs on the vertices reachable from
    ``after`` plus ``before``, with three colours: white (unseen), gray (on
    the current path) and black (finished). An edge to a gray vertex closes a cycle.
    """
    g = tax.prerequisites
    reach = [after]
    seen = {after}
    i = 0
    while i < len(reach) and len(reach) < 30:
        for v in g.neighbors(reach[i]):
            if v not in seen:
                seen.add(v)
                reach.append(v)
        i += 1
    vertices = [before, *[v for v in reach if v != before]]
    vset = set(vertices)
    edges = [(u, v) for u, v, _ in g.edges() if u in vset and v in vset]
    edges.append((before, after))
    succ: dict[str, list[str]] = {v: [] for v in vertices}
    for u, v in edges:
        succ[u].append(v)
    layers = dag_layers(vertices, [e for e in edges if e != (before, after)])
    pos = layered_layout(layers) if layers else circle_layout(vertices)
    color = {v: "white" for v in vertices}
    parent: dict[str, str | None] = {before: None}
    events: list[dict] = []
    cycle: list[str] | None = None

    def snap(msg: str, kind: str, current: str | None, active_edge: tuple[str, str] | None = None) -> None:
        tones = {"white": "default", "gray": "frontier", "black": "done"}
        nodes = []
        for v in vertices:
            t = "danger" if cycle and v in cycle else ("active" if v == current else tones[color[v]])
            nodes.append(node(v, tax.name(v), pos[v], t, color[v]))
        es = []
        cyc_edges = set(zip(cycle, cycle[1:], strict=False)) if cycle else set()
        for u, v in edges:
            t = (
                "danger"
                if (u, v) in cyc_edges
                else ("active" if (u, v) == active_edge else ("highlight" if (u, v) == (before, after) else "default"))
            )
            es.append(edge(u, v, "new" if (u, v) == (before, after) else None, t, dashed=(u, v) == (before, after)))
        stack = [v for v in vertices if color[v] == "gray"]
        events.append(
            ev(
                kind,
                msg,
                [
                    graph_panel("Prerequisite graph with the new edge (dashed)", nodes, es, True),
                    list_panel("Gray path (on the stack)", [tax.name(x) for x in stack], "frontier"),
                ],
            )
        )

    snap(f"Proposed edge: learn {tax.name(before)} before {tax.name(after)}. Start the DFS at {tax.name(before)}.", "start", None)
    color[before] = "gray"
    stack = [(before, iter(succ[before]))]
    snap(f"Visit {tax.name(before)}: it turns gray.", "visit", before)
    while stack and cycle is None:
        u, it = stack[-1]
        advanced = False
        for v in it:
            if color[v] == "white":
                color[v] = "gray"
                parent[v] = u
                stack.append((v, iter(succ[v])))
                snap(f"Follow {tax.name(u)} → {tax.name(v)}: {tax.name(v)} turns gray.", "visit", v, (u, v))
                advanced = True
                break
            if color[v] == "gray":
                path = [v, u]
                x = u
                while x != v:
                    x = parent[x]  # type: ignore[assignment]
                    path.append(x)
                path.reverse()
                cycle = path
                snap(
                    f"Edge {tax.name(u)} → {tax.name(v)} reaches a gray vertex, which is still on the path: a cycle "
                    + " → ".join(tax.name(c) for c in cycle)
                    + ".",
                    "cycle",
                    v,
                    (u, v),
                )
                break
        if cycle is None and not advanced:
            color[u] = "black"
            stack.pop()
            snap(f"{tax.name(u)} has no unvisited successor: it turns black.", "finish", u)
    if cycle is None:
        snap("The DFS finished without meeting a gray vertex, so the new edge keeps the graph acyclic.", "done", None)
    return {
        "before": before,
        "after": after,
        "creates_cycle": cycle is not None,
        "cycle": [tax.name(c) for c in cycle] if cycle else None,
        "events": number(events),
    }
