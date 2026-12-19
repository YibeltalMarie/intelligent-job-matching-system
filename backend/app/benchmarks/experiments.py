"""Performance experiments (Section 7.2 of the proposal).

Each experiment varies one input size and records, for every algorithm in
the comparison, the median wall clock time over several repeats (with
tracing off) and the operation count from one counting run.

Timings depend on hardware and interpreter overhead; operation counts are
the fairer basis for comparing growth with theoretical complexity.
"""

from __future__ import annotations

import random
import statistics
import string
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..algorithms import (
    AhoCorasick,
    ChainedHashTable,
    Graph,
    LinearProbingHashTable,
    Tracer,
    argsort,
    dijkstra,
    exact_set_cover,
    gale_shapley,
    greedy_set_cover,
    kmp_search,
    longest_common_substring,
    max_bipartite_matching,
    rabin_karp_search,
    top_k,
)
from ..algorithms.edit_distance import edit_distance

Runner = Callable[[Any, Tracer], Any]


@dataclass
class Experiment:
    id: str
    title: str
    description: str
    x_label: str
    default_sizes: list[int]
    max_size: int
    prepare: Callable[[int, random.Random], Any]
    contenders: dict[str, Runner]
    op_counter: dict[str, str]  # contender -> counter name reported as "ops"
    expected: str

    def meta(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "x_label": self.x_label,
            "default_sizes": self.default_sizes,
            "max_size": self.max_size,
            "contenders": list(self.contenders),
            "expected": self.expected,
        }


def _time(fn: Callable[[], Any], repeats: int) -> float:
    samples = []
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        samples.append((time.perf_counter() - start) * 1000)
    return statistics.median(samples)


def run_experiment(exp: Experiment, sizes: list[int] | None = None, repeats: int = 3, seed: int = 7) -> dict:
    sizes = sorted({s for s in (sizes or exp.default_sizes) if 0 < s <= exp.max_size})
    series = {name: [] for name in exp.contenders}
    for n in sizes:
        data = exp.prepare(n, random.Random(seed + n))
        for name, fn in exp.contenders.items():
            counting = Tracer(record_events=False)
            fn(data, counting)
            ms = _time(lambda fn=fn: fn(data, _NULL), repeats)
            ops = counting.counters.get(exp.op_counter.get(name, ""), sum(counting.counters.values()))
            series[name].append({"x": n, "time_ms": round(ms, 4), "ops": ops, "counters": dict(counting.counters)})
    return {
        "experiment": exp.meta(),
        "sizes": sizes,
        "repeats": repeats,
        "series": [{"name": k, "points": v} for k, v in series.items()],
    }


class _Null(Tracer):
    def __init__(self) -> None:
        super().__init__(record_events=False, limit=0)

    def count(self, name: str, amount: int = 1) -> None:  # noqa: ARG002
        return None


_NULL = _Null()


# ----------------------------------------------------------- data builders
def _random_word(rng: random.Random, lo: int = 4, hi: int = 9) -> str:
    return "".join(rng.choice(string.ascii_lowercase) for _ in range(rng.randint(lo, hi)))


def _prep_patterns(k: int, rng: random.Random):
    patterns = list({_random_word(rng) for _ in range(k)})
    words = [_random_word(rng) for _ in range(1500)]
    for i in range(0, len(words), 20):
        words[i] = rng.choice(patterns)
    return patterns, " ".join(words)


def _ac(data, tracer):
    patterns, text = data
    return AhoCorasick(patterns, tracer).search(text, tracer)


def _kmp_each(data, tracer):
    patterns, text = data
    return [kmp_search(text, p, tracer) for p in patterns]


def _rk_each(data, tracer):
    patterns, text = data
    return [rabin_karp_search(text, p, tracer) for p in patterns]


def _prep_keys(n: int, rng: random.Random):
    keys = [f"cand-{i}-{_random_word(rng, 3, 5)}" for i in range(n)]
    lookups = [rng.choice(keys) for _ in range(2000)] + [f"missing-{i}" for i in range(500)]
    return keys, lookups


def _table_runner(cls):
    def run(data, tracer):
        keys, lookups = data
        t = cls(tracer=tracer)
        for k in keys:
            t.put(k, 1)
        return sum(1 for k in lookups if t.get(k) is not None)

    return run


def _dict_runner(data, tracer):
    keys, lookups = data
    d = {}
    for k in keys:
        d[k] = 1
    return sum(1 for k in lookups if d.get(k) is not None)


def _prep_scores(n: int, rng: random.Random):
    return [rng.random() for _ in range(n)]


def _heap_top10(scores, tracer):
    return top_k(scores, 10, tracer=tracer)


def _heap_top_tenth(scores, tracer):
    return top_k(scores, max(1, len(scores) // 10), tracer=tracer)


def _merge_full(scores, tracer):
    return argsort(scores, reverse=True, tracer=tracer)


def _prep_graph(v: int, rng: random.Random):
    g = Graph()
    for i in range(v):
        g.add_vertex(i)
    for i in range(1, v):
        g.add_edge(i, rng.randrange(i), rng.randint(1, 5))  # spanning tree keeps it connected
    for _ in range(3 * v):
        a, b = rng.randrange(v), rng.randrange(v)
        if a != b:
            g.add_edge(a, b, rng.randint(1, 5))
    return g


def _dijkstra(g, tracer):
    return dijkstra(g, [0], tracer)


def _prep_market(n: int, rng: random.Random):
    vacancies = [f"V{j}" for j in range(max(2, n // 5))]
    candidates = [f"C{i}" for i in range(n)]
    acceptable = {c: [v for v in vacancies if rng.random() < 0.3] or [rng.choice(vacancies)] for c in candidates}
    cprefs = {c: rng.sample(vs, len(vs)) for c, vs in acceptable.items()}
    vprefs = {
        v: rng.sample([c for c in candidates if v in acceptable[c]], sum(1 for c in candidates if v in acceptable[c]))
        for v in vacancies
    }
    capacity = {v: rng.randint(1, 4) for v in vacancies}
    return cprefs, vprefs, capacity


def _gs(data, tracer):
    cprefs, vprefs, capacity = data
    return gale_shapley(cprefs, vprefs, receiver_capacity=capacity, tracer=tracer)


def _ek(data, tracer):
    cprefs, _, capacity = data
    edges = [(c, v) for c, vs in cprefs.items() for v in vs]
    return max_bipartite_matching(edges, right_capacity=capacity, tracer=tracer)


def _prep_cover(c: int, rng: random.Random):
    # sparse sets make the minimum team large, which is where exhaustive search hurts
    skills = [f"s{i}" for i in range(16)]
    sets = {f"c{i}": set(rng.sample(skills, rng.randint(1, 3))) for i in range(c)}
    universe = set().union(*sets.values())
    return universe, sets


def _exact(data, tracer):
    return exact_set_cover(*data, tracer=tracer)


def _greedy(data, tracer):
    return greedy_set_cover(*data, tracer=tracer)


def _prep_strings(n: int, rng: random.Random):
    a = "".join(rng.choice("abcd") for _ in range(n))
    b = "".join(rng.choice("abcd") for _ in range(n))
    return a, b


def _lcs_suffix(data, tracer):
    return longest_common_substring(*data, tracer=tracer)


def _lcs_dp(data, tracer):
    a, b = data
    best = 0
    prev = [0] * (len(b) + 1)
    for i in range(1, len(a) + 1):
        cur = [0] * (len(b) + 1)
        for j in range(1, len(b) + 1):
            tracer.count("cells")
            if a[i - 1] == b[j - 1]:
                cur[j] = prev[j - 1] + 1
                best = max(best, cur[j])
        prev = cur
    return best


def _prep_words(n: int, rng: random.Random):
    return [_random_word(rng, 6, 10) for _ in range(n)], _random_word(rng, 6, 10)


def _edit_all(data, tracer):
    words, query = data
    return min(edit_distance(query, w, tracer) for w in words)


EXPERIMENTS: dict[str, Experiment] = {
    e.id: e
    for e in [
        Experiment(
            "string_matching",
            "Aho-Corasick against KMP and Rabin-Karp",
            "Search a 1,500 word text for k skill patterns. Aho-Corasick scans once; the baselines scan once per pattern.",
            "number of patterns k",
            [10, 50, 100, 200, 400],
            1000,
            _prep_patterns,
            {"Aho-Corasick": _ac, "KMP per pattern": _kmp_each, "Rabin-Karp per pattern": _rk_each},
            {"Aho-Corasick": "characters", "KMP per pattern": "comparisons", "Rabin-Karp per pattern": "hash_comparisons"},
            "Aho-Corasick stays nearly flat in k; both baselines grow linearly in k.",
        ),
        Experiment(
            "hash_tables",
            "Custom hash tables against Python's dict",
            "Insert n records, then run 2,500 lookups (20 percent misses).",
            "records n",
            [1000, 5000, 10000, 20000, 40000],
            200000,
            _prep_keys,
            {
                "Separate chaining": _table_runner(ChainedHashTable),
                "Linear probing": _table_runner(LinearProbingHashTable),
                "Python dict": _dict_runner,
            },
            {"Separate chaining": "probes", "Linear probing": "probes"},
            "Average probes per operation stay constant; dict is faster by a constant factor (C implementation).",
        ),
        Experiment(
            "topk_vs_sort",
            "Heap top k against full merge sort",
            "Rank n random scores. Top 10 uses a heap of size 10; top n/10 a heap of size n/10; merge sort orders everything.",
            "candidates n",
            [1000, 5000, 10000, 20000, 50000],
            200000,
            _prep_scores,
            {"Heap top 10": _heap_top10, "Heap top n/10": _heap_top_tenth, "Merge sort (all)": _merge_full},
            {"Heap top 10": "comparisons", "Heap top n/10": "comparisons", "Merge sort (all)": "comparisons"},
            "Heap top k grows as n log k, merge sort as n log n; the gap closes as k approaches n.",
        ),
        Experiment(
            "dijkstra",
            "Dijkstra on growing skill graphs",
            "Random connected graph with V vertices and about 4V edges.",
            "vertices V",
            [500, 1000, 2000, 5000, 10000],
            50000,
            _prep_graph,
            {"Dijkstra (binary heap)": _dijkstra},
            {"Dijkstra (binary heap)": "comparisons"},
            "Growth close to (V + E) log V.",
        ),
        Experiment(
            "matching",
            "Gale-Shapley against Edmonds-Karp",
            "n candidates, n/5 vacancies with 1 to 4 openings, about 30 percent of pairs acceptable.",
            "candidates n",
            [50, 100, 200, 400, 800],
            3000,
            _prep_market,
            {"Gale-Shapley": _gs, "Edmonds-Karp": _ek},
            {"Gale-Shapley": "proposals", "Edmonds-Karp": "edges_examined"},
            "Gale-Shapley is linear in the preference lists; Edmonds-Karp grows faster but places at least as many.",
        ),
        Experiment(
            "set_cover",
            "Set cover: exact search against greedy",
            "Cover up to 16 skills with c candidates holding 1 to 3 skills each.",
            "candidates c",
            [6, 8, 10, 12, 14, 16, 18],
            22,
            _prep_cover,
            {"Exact (exhaustive)": _exact, "Greedy": _greedy},
            {"Exact (exhaustive)": "subsets_checked", "Greedy": "evaluations"},
            "Exact time grows exponentially with c in the worst case; greedy stays polynomial.",
        ),
        Experiment(
            "longest_common_substring",
            "Suffix array against dynamic programming",
            "Longest common substring of two random strings of length n over a 4 letter alphabet.",
            "string length n",
            [100, 200, 400, 800, 1600],
            6000,
            _prep_strings,
            {"Suffix array + LCP": _lcs_suffix, "DP table": _lcs_dp},
            {"Suffix array + LCP": "comparisons", "DP table": "cells"},
            "O(n log² n) for the suffix array against O(n²) cells for the DP table.",
        ),
        Experiment(
            "edit_distance",
            "Edit distance over a skill dictionary",
            "Distance from one query word to n dictionary words (full DP, no band).",
            "dictionary size n",
            [100, 500, 1000, 2000],
            20000,
            _prep_words,
            {"Wagner-Fischer": _edit_all},
            {"Wagner-Fischer": "cells"},
            "Linear in n for fixed word lengths.",
        ),
    ]
}
