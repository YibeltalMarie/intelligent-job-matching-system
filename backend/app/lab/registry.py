"""Simulation Lab registry.

Each entry runs one of the course algorithms on user input with a recording
tracer, and turns every recorded state into display panels:

graph  nodes with coordinates and edges            (trie, trees, graphs, flows)
grid   a table of cells                            (DP tables, buckets, arrays)
text   a string with highlighted ranges            (string matching)
list   a short list of labels                      (queues, stacks, heaps)
kv     key and value pairs                         (hashes, counters, notes)

Tones used by the frontend: active, done, frontier, highlight, danger, muted.
"""

from __future__ import annotations

import importlib
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ..algorithms import (
    AhoCorasick,
    ChainedHashTable,
    CycleError,
    Graph,
    LinearProbingHashTable,
    Tracer,
    UncoverableError,
    UnionFind,
    argsort,
    bfs,
    blocking_pairs,
    dfs,
    dijkstra,
    edit_distance_with_trace,
    exact_set_cover,
    gale_shapley,
    greedy_set_cover,
    kahn_topological_sort,
    kmp_search,
    longest_common_substring,
    max_bipartite_matching,
    rabin_karp_search,
    top_k,
)
from .layout import circle_layout, dag_layers, layered_layout, tree_layout


# Modules are loaded by name because the package re-exports functions with
# the same names (edit_distance, dijkstra, ...), which would shadow them.
def _module(name: str):
    return importlib.import_module(f"..algorithms.{name}", __package__)


m_ac = _module("aho_corasick")
m_heap = _module("binary_heap")
m_dij = _module("dijkstra")
m_ed = _module("edit_distance")
m_ek = _module("edmonds_karp")
m_gs = _module("gale_shapley")
m_hash = _module("hash_table")
m_kmp = _module("kmp")
m_ms = _module("merge_sort")
m_rk = _module("rabin_karp")
m_sc = _module("set_cover")
m_sa = _module("suffix_array")
m_topo = _module("topological_sort")
m_trav = _module("traversal")
m_uf = _module("union_find")


class LabInputError(ValueError):
    pass


def require(condition: bool, message: str) -> None:
    if not condition:
        raise LabInputError(message)


# ---------------------------------------------------------------- panels
def node(id_: Any, label: Any, pos: tuple[float, float], tone: str = "default", sub: str | None = None) -> dict:
    return {"id": str(id_), "label": str(label), "x": pos[0], "y": pos[1], "tone": tone, "sub": sub}


def edge(source: Any, target: Any, label: str | None = None, tone: str = "default", dashed: bool = False) -> dict:
    return {"source": str(source), "target": str(target), "label": label, "tone": tone, "dashed": dashed}


def graph_panel(title: str, nodes: list[dict], edges: list[dict], directed: bool = False) -> dict:
    return {"type": "graph", "title": title, "nodes": nodes, "edges": edges, "directed": directed}


def cell(value: Any, tone: str | None = None) -> dict:
    return {"v": "" if value is None else str(value), "tone": tone}


def grid_panel(title: str, columns: list[str], rows: list[list[dict]], row_labels: list[str] | None = None) -> dict:
    return {"type": "grid", "title": title, "columns": columns, "rows": rows, "row_labels": row_labels}


def text_panel(title: str, text: str, marks: list[dict], pointer: int | None = None) -> dict:
    return {"type": "text", "title": title, "text": text, "marks": marks, "pointer": pointer}


def list_panel(title: str, items: list[str], tone: str = "frontier") -> dict:
    return {"type": "list", "title": title, "items": [{"label": str(i), "tone": tone} for i in items]}


def kv_panel(title: str, items: list[tuple[str, Any]]) -> dict:
    return {"type": "kv", "title": title, "items": [[k, "" if v is None else str(v)] for k, v in items]}


# --------------------------------------------------------------- registry
@dataclass
class LabAlgorithm:
    id: str
    name: str
    chapter: str
    category: str
    summary: str
    complexity: dict[str, str]
    pseudocode: list[str]
    example: dict[str, Any]
    input_help: str
    run: Callable[[dict, Tracer], Any]
    present: Callable[[dict, dict], list[dict]]
    dataset_example: bool = False
    extra: dict = field(default_factory=dict)

    def meta(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "chapter": self.chapter,
            "category": self.category,
            "summary": self.summary,
            "complexity": self.complexity,
            "pseudocode": self.pseudocode,
            "example": self.example,
            "input_help": self.input_help,
            "dataset_example": self.dataset_example,
        }


REGISTRY: dict[str, LabAlgorithm] = {}


def register(algo: LabAlgorithm) -> None:
    REGISTRY[algo.id] = algo


def _strings(value: Any, name: str, max_items: int, max_len: int) -> list[str]:
    require(isinstance(value, list) and value, f"'{name}' must be a non-empty list")
    require(len(value) <= max_items, f"'{name}' may hold at most {max_items} items")
    out = [str(v) for v in value]
    require(all(0 < len(v) <= max_len for v in out), f"items in '{name}' must be 1 to {max_len} characters")
    return out


def _text(value: Any, name: str, max_len: int, allow_empty: bool = False) -> str:
    require(isinstance(value, str), f"'{name}' must be a string")
    require(allow_empty or len(value) > 0, f"'{name}' must not be empty")
    require(len(value) <= max_len, f"'{name}' may be at most {max_len} characters")
    return value


def _edges(value: Any, weighted: bool, max_edges: int = 40) -> list[tuple]:
    require(isinstance(value, list) and value, "'edges' must be a non-empty list")
    require(len(value) <= max_edges, f"at most {max_edges} edges")
    out = []
    for e in value:
        require(
            isinstance(e, list) and len(e) in ((3,) if weighted else (2, 3)),
            "each edge must be [from, to" + (", weight]" if weighted else "]"),
        )
        if weighted:
            require(isinstance(e[2], (int, float)) and e[2] >= 0, "weights must be nonnegative numbers")
            out.append((str(e[0]), str(e[1]), float(e[2])))
        else:
            out.append((str(e[0]), str(e[1])))
    return out


def _vertex_order(edges: list[tuple]) -> list[str]:
    seen: dict[str, None] = {}
    for e in edges:
        seen.setdefault(e[0])
        seen.setdefault(e[1])
    return list(seen)


# ============================================================ string matching
def _run_ac(inp: dict, tracer: Tracer):
    patterns = [p.lower() for p in _strings(inp.get("patterns"), "patterns", 12, 20)]
    text = _text(inp.get("text"), "text", 200).lower()
    matches = AhoCorasick(patterns, tracer=tracer).search(text, tracer=tracer)
    return {"matches": [{"pattern": m.pattern, "start": m.start, "end": m.end} for m in matches]}


def _present_ac(state: dict, inp: dict) -> list[dict]:
    nodes = state["nodes"]
    parent = {n["id"]: (None if n["parent"] < 0 else n["parent"]) for n in nodes}
    pos = tree_layout(parent)
    gnodes, gedges = [], []
    for n in nodes:
        tone = "active" if n["id"] == state.get("active") else ("highlight" if n["out"] else "default")
        gnodes.append(node(n["id"], n["char"] or "root", pos[n["id"]], tone, ", ".join(n["out"]) or None))
        if n["parent"] >= 0:
            gedges.append(edge(n["parent"], n["id"], n["char"]))
        if n["id"] != 0 and n["fail"] != 0:
            gedges.append(edge(n["id"], n["fail"], None, "muted", dashed=True))
    panels = [graph_panel("Trie with failure links (dashed; links to the root are hidden)", gnodes, gedges, True)]
    if state.get("text") is not None:
        marks = [{"start": s, "end": e, "tone": "done"} for s, e, _ in state["matches"]]
        panels.append(text_panel("Text scan", state["text"], marks, state.get("position")))
        panels.append(list_panel("Matches", [f"{p} @ {s}" for s, _, p in state["matches"]], "done"))
    return panels


register(
    LabAlgorithm(
        id="aho_corasick",
        name="Aho-Corasick",
        chapter="6",
        category="String processing",
        summary="Finds every skill term in a CV in one pass using a trie with failure links.",
        complexity={
            "build": "O(m)",
            "search": "O(n + z)",
            "space": "O(m)",
            "notes": "m = total pattern length, n = text length, z = matches",
        },
        pseudocode=m_ac.PSEUDOCODE,
        example={"patterns": ["he", "she", "his", "hers"], "text": "ushers"},
        input_help="patterns: list of up to 12 strings; text: up to 200 characters.",
        run=_run_ac,
        present=_present_ac,
        dataset_example=True,
    )
)


def _run_kmp(inp: dict, tracer: Tracer):
    text = _text(inp.get("text"), "text", 120)
    pattern = _text(inp.get("pattern"), "pattern", 20)
    return {"matches": kmp_search(text, pattern, tracer)}


def _present_kmp(state: dict, inp: dict) -> list[dict]:
    pattern = state["pattern"]
    pi = state["pi"]
    active = state.get("q") if state["phase"] == "prefix" else None
    rows = [
        [cell(i, "active" if i == active else None) for i in range(len(pattern))],
        [cell(ch, "active" if i == active else None) for i, ch in enumerate(pattern)],
        [cell(v, "active" if i == active else None) for i, v in enumerate(pi)],
    ]
    panels = [grid_panel("Prefix function π", [""] * len(pattern), rows, ["q", "P[q]", "π[q]"])]
    if state["phase"] == "search":
        marks = [{"start": s, "end": s + len(pattern), "tone": "done"} for s in state["matches"]]
        if state["matched"] > 0:
            marks.append({"start": state["window_start"], "end": state["position"] + 1, "tone": "active"})
        panels.append(text_panel("Text", state["text"], marks, state["position"]))
        panels.append(kv_panel("State", [("matched length q", state["matched"]), ("matches", state["matches"])]))
    return panels


register(
    LabAlgorithm(
        id="kmp",
        name="Knuth-Morris-Pratt",
        chapter="6",
        category="String processing",
        summary="Single pattern matching that never re-reads text characters, using the prefix function.",
        complexity={"preprocess": "O(m)", "search": "O(n)", "space": "O(m)", "notes": "baseline for Aho-Corasick"},
        pseudocode=m_kmp.PSEUDOCODE,
        example={"text": "abababcababcab", "pattern": "ababc"},
        input_help="text: up to 120 characters; pattern: up to 20 characters.",
        run=_run_kmp,
        present=_present_kmp,
    )
)


def _run_rk(inp: dict, tracer: Tracer):
    text = _text(inp.get("text"), "text", 120)
    pattern = _text(inp.get("pattern"), "pattern", 20)
    modulus = int(inp.get("modulus", 13))
    require(2 <= modulus <= 10**9, "modulus must be between 2 and 1e9")
    return {"matches": rabin_karp_search(text, pattern, tracer, modulus=modulus)}


def _present_rk(state: dict, inp: dict) -> list[dict]:
    m = len(state["pattern"])
    s = state["window_start"]
    tone = {"match": "done", "spurious": "danger"}.get(state["verdict"], "active")
    marks = [{"start": x, "end": x + m, "tone": "done"} for x in state["matches"]]
    marks.append({"start": s, "end": s + m, "tone": tone})
    return [
        text_panel("Sliding window", state["text"], marks, s),
        kv_panel(
            "Hashes",
            [
                ("window hash", state["window_hash"]),
                ("pattern hash", state["pattern_hash"]),
                ("modulus", inp.get("modulus", 13)),
                (
                    "verdict",
                    state["verdict"] or ("hashes equal" if state["window_hash"] == state["pattern_hash"] else "hashes differ"),
                ),
            ],
        ),
    ]


register(
    LabAlgorithm(
        id="rabin_karp",
        name="Rabin-Karp",
        chapter="6",
        category="String processing",
        summary="Rolling hash matching. A small modulus shows spurious hits; the same hashes fingerprint CVs.",
        complexity={"expected": "O(n + m)", "worst": "O(nm)", "space": "O(1)"},
        pseudocode=m_rk.PSEUDOCODE,
        example={"text": "python django python flask", "pattern": "python", "modulus": 13},
        input_help="text, pattern, modulus (small values cause spurious hits).",
        run=_run_rk,
        present=_present_rk,
    )
)


def _run_ed(inp: dict, tracer: Tracer):
    a = _text(inp.get("a"), "a", 16, allow_empty=True)
    b = _text(inp.get("b"), "b", 16, allow_empty=True)
    distance, ops = edit_distance_with_trace(a, b, tracer)
    return {"distance": distance, "operations": ops}


def _present_ed(state: dict, inp: dict) -> list[dict]:
    a, b, table = state["a"], state["b"], state["table"]
    path = {tuple(p) for p in state.get("path", [])}
    active = tuple(state["active"]) if state.get("active") else None
    rows = []
    for i, row in enumerate(table):
        rows.append([cell(v, "active" if (i, j) == active else ("done" if (i, j) in path else None)) for j, v in enumerate(row)])
    return [grid_panel("Dynamic programming table D", ["ε"] + list(b), rows, ["ε"] + list(a))]


register(
    LabAlgorithm(
        id="edit_distance",
        name="Edit distance",
        chapter="DP",
        category="String processing",
        summary="Minimum insertions, deletions and substitutions; used to correct misspelled skills.",
        complexity={"time": "O(ab)", "space": "O(min(a, b)) with two rows", "notes": "full table kept here for traceback"},
        pseudocode=m_ed.PSEUDOCODE,
        example={"a": "javscript", "b": "javascript"},
        input_help="a, b: strings of up to 16 characters.",
        run=_run_ed,
        present=_present_ed,
    )
)


def _run_sa(inp: dict, tracer: Tracer):
    a = _text(inp.get("a"), "a", 40)
    b = _text(inp.get("b"), "b", 40)
    return {"longest_common_substring": longest_common_substring(a, b, tracer)}


def _present_sa(state: dict, inp: dict) -> list[dict]:
    sa, lcp, best = state["sa"], state.get("lcp"), state.get("best")
    rows = []
    for i, start in enumerate(sa):
        tone = None
        if best and lcp and lcp[i] == best[1] and best[1] > 0 and (start == best[0] or sa[i - 1] == best[0]):
            tone = "done"
        rows.append([cell(i), cell(start), cell(state["suffixes"][i], tone), cell(lcp[i] if lcp else "", tone)])
    panels = [grid_panel("Suffix array (# separates A and B)", ["rank", "start", "suffix", "LCP"], rows)]
    if best:
        text = state["text"]
        sub = text[best[0] : best[0] + best[1]]
        marks = []
        if sub:
            idx = text.find(sub)
            while idx != -1:
                marks.append({"start": idx, "end": idx + len(sub), "tone": "done"})
                idx = text.find(sub, idx + 1)
        panels.append(text_panel("A # B", text, marks))
    return panels


register(
    LabAlgorithm(
        id="suffix_array",
        name="Suffix array and LCP",
        chapter="6",
        category="String processing",
        summary="Longest common substring of two CVs, used to confirm suspected duplicates.",
        complexity={"suffix array": "O(n log² n) with merge sort", "LCP (Kasai)": "O(n)", "space": "O(n)"},
        pseudocode=m_sa.PSEUDOCODE,
        example={"a": "python django developer", "b": "senior django developer"},
        input_help="a, b: strings of up to 40 characters.",
        run=_run_sa,
        present=_present_sa,
    )
)


# ============================================================ data structures
def _run_uf(inp: dict, tracer: Tracer):
    ops = inp.get("operations")
    require(isinstance(ops, list) and 0 < len(ops) <= 25, "'operations' must be a list of up to 25 operations")
    uf = UnionFind(tracer=tracer)
    results = []
    for op in ops:
        require(isinstance(op, list) and op and op[0] in ("union", "find"), "each operation is ['union', x, y] or ['find', x]")
        if op[0] == "union":
            require(len(op) == 3, "union needs two items")
            uf.make_set(str(op[1]))
            uf.make_set(str(op[2]))
            results.append(uf.union(str(op[1]), str(op[2])))
        else:
            require(len(op) == 2, "find needs one item")
            root = uf.find(str(op[1]))
            tracer.emit("find", f"find({op[1]}) = {root}", line=1, state=lambda root=root: uf.snapshot(highlight=[root]))
            results.append(root)
    return {"results": results, "groups": [sorted(g) for g in uf.groups().values()]}


def _present_uf(state: dict, inp: dict) -> list[dict]:
    parent = {k: (None if v == k else v) for k, v in state["parent"].items()}
    pos = tree_layout(parent)
    hl = set(state.get("highlight", []))
    nodes = [
        node(
            k,
            k,
            pos[k],
            "active" if k in hl else ("highlight" if parent[k] is None else "default"),
            f"rank {state['rank'][k]}" if parent[k] is None else None,
        )
        for k in parent
    ]
    edges = [edge(k, v) for k, v in parent.items() if v is not None]
    return [graph_panel("Disjoint set forest (arrows point to parents)", nodes, edges, directed=True)]


register(
    LabAlgorithm(
        id="union_find",
        name="Union find",
        chapter="2",
        category="Data structures",
        summary="Groups skill aliases so every spelling resolves to one canonical skill.",
        complexity={"per operation": "O(α(n)) amortized", "space": "O(n)"},
        pseudocode=m_uf.PSEUDOCODE,
        example={
            "operations": [
                ["union", "js", "javascript"],
                ["union", "ecmascript", "es6"],
                ["union", "es6", "js"],
                ["union", "postgres", "postgresql"],
                ["union", "psql", "postgres"],
                ["find", "ecmascript"],
                ["find", "psql"],
            ]
        },
        input_help="operations: ['union', x, y] or ['find', x], up to 25.",
        run=_run_uf,
        present=_present_uf,
    )
)


def _run_hash(inp: dict, tracer: Tracer):
    mode = inp.get("mode", "chaining")
    require(mode in ("chaining", "probing"), "mode must be 'chaining' or 'probing'")
    capacity = int(inp.get("capacity", 8))
    require(2 <= capacity <= 32, "capacity must be between 2 and 32")
    ops = inp.get("operations")
    require(isinstance(ops, list) and 0 < len(ops) <= 30, "'operations' must be a list of up to 30 operations")
    table = (
        ChainedHashTable(capacity, float(inp.get("max_load", 0.75)), tracer)
        if mode == "chaining"
        else LinearProbingHashTable(capacity, float(inp.get("max_load", 0.5)), tracer)
    )
    out = []
    for op in ops:
        require(
            isinstance(op, list) and len(op) == 2 and op[0] in ("put", "get", "delete"),
            "each operation is ['put' | 'get' | 'delete', key]",
        )
        key = str(op[1])
        if op[0] == "put":
            table.put(key, len(key))
            out.append(None)
        elif op[0] == "get":
            out.append(table.get(key))
        else:
            out.append(table.delete(key))
    return {"results": out, "size": len(table), "capacity": table.capacity}


def _present_hash(state: dict, inp: dict) -> list[dict]:
    active = state.get("active")
    if state["mode"] == "chaining":
        rows = [
            [cell(i, "active" if i == active else None), cell(" → ".join(b) if b else "·", "active" if i == active else None)]
            for i, b in enumerate(state["buckets"])
        ]
        grid = grid_panel("Buckets (separate chaining)", ["bucket", "chain"], rows)
    else:
        path = set(state.get("path", []))
        rows = [
            [
                cell(i, "active" if i == active else ("frontier" if i in path else None)),
                cell(s if s is not None else "·", "active" if i == active else ("frontier" if i in path else None)),
            ]
            for i, s in enumerate(state["slots"])
        ]
        grid = grid_panel("Slots (linear probing, † = tombstone)", ["slot", "key"], rows)
    load = state["size"] / state["capacity"]
    return [
        grid,
        kv_panel(
            "Table",
            [("key", state.get("key")), ("size", state["size"]), ("capacity", state["capacity"]), ("load factor", f"{load:.2f}")],
        ),
    ]


register(
    LabAlgorithm(
        id="hash_table",
        name="Hash table",
        chapter="2",
        category="Data structures",
        summary="The candidate and skill index. Compare separate chaining with linear probing.",
        complexity={"average": "O(1)", "worst": "O(n)", "space": "O(n + capacity)"},
        pseudocode=m_hash.PSEUDOCODE,
        example={
            "mode": "probing",
            "capacity": 8,
            "operations": [
                ["put", "python"],
                ["put", "django"],
                ["put", "react"],
                ["put", "docker"],
                ["get", "react"],
                ["delete", "django"],
                ["get", "react"],
                ["put", "kafka"],
            ],
        },
        input_help="mode: chaining | probing; capacity; operations: ['put' | 'get' | 'delete', key].",
        run=_run_hash,
        present=_present_hash,
    )
)


def _numbers(value: Any, name: str, max_items: int) -> list[float]:
    require(isinstance(value, list) and value, f"'{name}' must be a non-empty list of numbers")
    require(len(value) <= max_items, f"'{name}' may hold at most {max_items} numbers")
    require(all(isinstance(v, (int, float)) for v in value), f"'{name}' must contain numbers only")
    return list(value)


def _run_heap(inp: dict, tracer: Tracer):
    values = _numbers(inp.get("values"), "values", 24)
    k = int(inp.get("k", 3))
    require(1 <= k <= len(values), "k must be between 1 and the number of values")
    return {"top_k": top_k(values, k, tracer=tracer)}


def _present_heap(state: dict, inp: dict) -> list[dict]:
    arr = state["array"]
    active = set(state.get("active", []))
    parent = {i: ((i - 1) // 2 if i > 0 else None) for i in range(len(arr))}
    pos = tree_layout(parent) if arr else {}
    nodes = [node(i, arr[i], pos[i], "active" if i in active else "default", f"[{i}]") for i in range(len(arr))]
    edges = [edge(parent[i], i) for i in range(1, len(arr))]
    row = [[cell(v, "active" if i in active else None) for i, v in enumerate(arr)]]
    return [
        graph_panel("Min heap of the best k so far (root = weakest kept)", nodes, edges),
        grid_panel("Array view", [str(i) for i in range(len(arr))], row),
    ]


register(
    LabAlgorithm(
        id="binary_heap",
        name="Binary heap (top k)",
        chapter="2",
        category="Data structures",
        summary="Keeps the best k candidate scores with a min heap of size k.",
        complexity={"push / pop": "O(log k)", "top k of n": "O(n log k)", "space": "O(k)"},
        pseudocode=m_heap.PSEUDOCODE,
        example={"values": [0.62, 0.91, 0.45, 0.78, 0.33, 0.88, 0.57, 0.95, 0.71], "k": 4},
        input_help="values: up to 24 numbers; k.",
        run=_run_heap,
        present=_present_heap,
    )
)


def _run_ms(inp: dict, tracer: Tracer):
    values = _numbers(inp.get("values"), "values", 16)
    descending = bool(inp.get("descending", True))
    order = argsort(values, reverse=descending, tracer=tracer)
    return {"order": order, "sorted": [values[i] for i in order]}


def _present_ms(state: dict, inp: dict) -> list[dict]:
    lo, hi = state["range"]
    n = len(state["index"])
    tones = ["highlight" if lo <= i < hi else "muted" for i in range(n)]
    rows = [[cell(state["index"][i], tones[i]) for i in range(n)], [cell(state["values"][i], tones[i]) for i in range(n)]]
    return [
        grid_panel(
            "Index array (only indices move: indirect sorting)", [str(i) for i in range(n)], rows, ["record index", "score"]
        ),
        kv_panel("Recursion", [("range", f"[{lo}, {hi})"), ("split at", state["mid"]), ("depth", state["depth"])]),
    ]


register(
    LabAlgorithm(
        id="merge_sort",
        name="Merge sort (indirect)",
        chapter="3",
        category="Sorting",
        summary="Stable full ranking by score; sorts an index array so records never move.",
        complexity={"every case": "O(n log n)", "space": "O(n)", "stable": "yes"},
        pseudocode=m_ms.PSEUDOCODE,
        example={"values": [0.62, 0.91, 0.45, 0.78, 0.33, 0.88, 0.57, 0.91], "descending": True},
        input_help="values: up to 16 numbers; descending: true | false.",
        run=_run_ms,
        present=_present_ms,
    )
)


# ===================================================================== graphs
def _graph_nodes(order: list[str], pos: dict, tone_of: Callable[[str], str], sub_of: Callable[[str], str | None]):
    return [node(v, v, pos[v], tone_of(v), sub_of(v)) for v in order]


def _run_traversal(kind: str):
    def run(inp: dict, tracer: Tracer):
        edges = _edges(inp.get("edges"), weighted=False)
        g = Graph.from_edges(edges)
        source = str(inp.get("source", edges[0][0]))
        require(source in g, f"source '{source}' is not in the graph")
        order, parent = (bfs if kind == "bfs" else dfs)(g, source, tracer)
        return {"order": order, "parent": parent}

    return run


def _present_traversal(state: dict, inp: dict) -> list[dict]:
    edges = _edges(inp["edges"], weighted=False)
    vertices = _vertex_order(edges)
    pos = circle_layout(vertices)
    visited = set(state["order"])
    frontier = set(state["frontier"])
    parent = state["parent"]

    def tone(v: str) -> str:
        if v == state.get("current"):
            return "active"
        if v in visited:
            return "done"
        return "frontier" if v in frontier else "default"

    tree = {(p, c) for c, p in parent.items() if p is not None}
    gedges = [edge(u, v, None, "done" if (u, v) in tree or (v, u) in tree else "default") for u, v in edges]
    nodes = _graph_nodes(vertices, pos, tone, lambda v: f"#{state['order'].index(v) + 1}" if v in visited else None)
    kind = state["frontier_kind"]
    return [
        graph_panel("Graph (green = visited, blue = in the " + kind + ")", nodes, gedges),
        list_panel(kind.capitalize() + (" (front first)" if kind == "queue" else " (top last)"), state["frontier"]),
        list_panel("Visit order", state["order"], "done"),
    ]


_skill_edges = [
    ["python", "django"],
    ["python", "flask"],
    ["flask", "fastapi"],
    ["django", "drf"],
    ["python", "pandas"],
    ["pandas", "numpy"],
    ["numpy", "sklearn"],
    ["sklearn", "pytorch"],
    ["django", "postgres"],
    ["postgres", "sql"],
]

_TRAVERSALS = (("bfs", "Breadth first search", m_trav.BFS_PSEUDOCODE), ("dfs", "Depth first search", m_trav.DFS_PSEUDOCODE))
for _kind, _name, _pc in _TRAVERSALS:
    register(
        LabAlgorithm(
            id=_kind,
            name=_name,
            chapter="4",
            category="Graph algorithms",
            summary=(
                "Explores the skill graph level by level; the same search finds augmenting paths in Edmonds-Karp."
                if _kind == "bfs"
                else "Explores as deep as possible first; used for cycle detection in prerequisites."
            ),
            complexity={"time": "O(V + E)", "space": "O(V)"},
            pseudocode=_pc,
            example={"edges": _skill_edges, "source": "python"},
            input_help="edges: [[u, v], ...] (undirected, up to 40); source.",
            run=_run_traversal(_kind),
            present=_present_traversal,
        )
    )


def _run_dijkstra(inp: dict, tracer: Tracer):
    edges = _edges(inp.get("edges"), weighted=True)
    g = Graph.from_edges(edges)
    sources = inp.get("sources") or [edges[0][0]]
    require(isinstance(sources, list), "'sources' must be a list")
    sources = [str(s) for s in sources]
    require(all(s in g for s in sources), "every source must be a vertex of the graph")
    dist, parent = dijkstra(g, sources, tracer)
    return {"distances": dist, "parent": parent}


def _present_dijkstra(state: dict, inp: dict) -> list[dict]:
    edges = _edges(inp["edges"], weighted=True)
    vertices = _vertex_order(edges)
    pos = circle_layout(vertices)
    settled = set(state["settled"])
    dist = state["dist"]
    parent = state["parent"]
    cur_edge = tuple(state["edge"]) if state.get("edge") else None

    def tone(v: str) -> str:
        if v == state.get("current"):
            return "active"
        if v in settled:
            return "done"
        return "frontier" if v in dist else "default"

    tree = {(p, c) for c, p in parent.items() if p is not None}
    gedges = []
    for u, v, w in edges:
        t = "active" if cur_edge in ((u, v), (v, u)) else ("done" if (u, v) in tree or (v, u) in tree else "default")
        gedges.append(edge(u, v, f"{w:g}", t))
    nodes = _graph_nodes(vertices, pos, tone, lambda v: f"d={dist[v]:g}" if v in dist else "d=∞")
    return [
        graph_panel("Weighted skill graph (green = settled, blue = reached)", nodes, gedges),
        list_panel("Heap (vertex:distance)", state["heap"]),
    ]


register(
    LabAlgorithm(
        id="dijkstra",
        name="Dijkstra (skill gap distance)",
        chapter="4",
        category="Graph algorithms",
        summary="Distance from a candidate's skills to each required skill over the related skill graph.",
        complexity={"time": "O((V + E) log V)", "space": "O(V)", "notes": "multiple sources = candidate's skill set"},
        pseudocode=m_dij.PSEUDOCODE,
        example={
            "edges": [
                ["flask", "django", 1],
                ["flask", "fastapi", 1],
                ["django", "fastapi", 1],
                ["django", "drf", 1],
                ["fastapi", "rest", 1],
                ["drf", "rest", 1],
                ["python", "flask", 2],
                ["python", "django", 2],
                ["java", "spring", 2],
                ["spring", "rest", 1],
                ["python", "java", 3],
            ],
            "sources": ["flask", "python"],
        },
        input_help="edges: [[u, v, weight], ...]; sources: the skills the candidate already has.",
        run=_run_dijkstra,
        present=_present_dijkstra,
        dataset_example=True,
    )
)


def _run_topo(inp: dict, tracer: Tracer):
    edges = _edges(inp.get("edges"), weighted=False)
    g = Graph.from_edges(edges, directed=True, vertices=_vertex_order(edges))
    try:
        return {"order": kahn_topological_sort(g, tracer)}
    except CycleError as err:
        return {"cycle": err.cycle}


def _present_topo(state: dict, inp: dict) -> list[dict]:
    edges = _edges(inp["edges"], weighted=False)
    vertices = _vertex_order(edges)
    layers = dag_layers(vertices, edges)
    pos = layered_layout(layers) if layers else circle_layout(vertices)
    out = set(state["order"])
    queue = set(state["queue"])
    cycle = set(state.get("cycle") or [])

    def tone(v: str) -> str:
        if v in cycle:
            return "danger"
        if v == state.get("current"):
            return "active"
        if v in out:
            return "done"
        return "frontier" if v in queue else "default"

    nodes = _graph_nodes(vertices, pos, tone, lambda v: f"in={state['indegree'].get(v, 0)}")
    gedges = [edge(u, v, None, "muted" if u in out else "default") for u, v in edges]
    return [
        graph_panel("Prerequisite graph (in = remaining prerequisites)", nodes, gedges, directed=True),
        list_panel("Ready queue", state["queue"]),
        list_panel("Learning order", state["order"], "done"),
    ]


register(
    LabAlgorithm(
        id="topological_sort",
        name="Topological sort (learning path)",
        chapter="4",
        category="Graph algorithms",
        summary="Orders missing skills so every prerequisite comes first; detects cycles.",
        complexity={"time": "O(V + E)", "space": "O(V)"},
        pseudocode=m_topo.PSEUDOCODE,
        example={
            "edges": [
                ["html", "css"],
                ["html", "javascript"],
                ["javascript", "typescript"],
                ["javascript", "react"],
                ["react", "redux"],
                ["react", "nextjs"],
                ["typescript", "angular"],
                ["css", "tailwind"],
            ]
        },
        input_help="edges: [[prerequisite, skill], ...] (directed). Add a back edge to see cycle detection.",
        run=_run_topo,
        present=_present_topo,
        dataset_example=True,
    )
)


# =================================================================== matching
def _prefs(value: Any, name: str) -> dict[str, list[str]]:
    require(isinstance(value, dict) and value, f"'{name}' must be an object of preference lists")
    require(len(value) <= 14, f"at most 14 entries in '{name}'")
    out = {}
    for k, prefs in value.items():
        require(isinstance(prefs, list), f"preferences of {k} must be a list")
        out[str(k)] = [str(p) for p in prefs]
    return out


def _run_gs(inp: dict, tracer: Tracer):
    cprefs = _prefs(inp.get("candidates"), "candidates")
    vprefs = _prefs(inp.get("vacancies"), "vacancies")
    capacity = {str(k): int(v) for k, v in (inp.get("capacity") or {}).items()}
    proposing = inp.get("proposing", "candidates")
    require(proposing in ("candidates", "vacancies"), "proposing must be 'candidates' or 'vacancies'")
    if proposing == "candidates":
        held = gale_shapley(cprefs, vprefs, receiver_capacity=capacity, tracer=tracer)
    else:
        by_candidate = gale_shapley(vprefs, cprefs, proposer_capacity=capacity, tracer=tracer)
        held = {v: [] for v in vprefs}
        for c, vs in by_candidate.items():
            for v in vs:
                held[v].append(c)
    return {"matching": held, "blocking_pairs": blocking_pairs(cprefs, vprefs, held, receiver_capacity=capacity)}


def _present_gs(state: dict, inp: dict) -> list[dict]:
    candidates_propose = inp.get("proposing", "candidates") == "candidates"
    cands = state["proposers"] if candidates_propose else state["receivers"]
    vacs = state["receivers"] if candidates_propose else state["proposers"]
    pos = layered_layout([cands, vacs], gap_x=5)
    capacity = {str(k): int(v) for k, v in (inp.get("capacity") or {}).items()}
    pairs = set()
    for r, ps in state["held"].items():
        for p in ps:
            pairs.add((p, r) if candidates_propose else (r, p))
    cur, tgt, rej = state.get("current"), state.get("target"), state.get("rejected")
    current_pair = None
    if cur and tgt:
        current_pair = (cur, tgt) if candidates_propose else (tgt, cur)

    def tone(v: str) -> str:
        if v == rej:
            return "danger"
        if v in (cur, tgt):
            return "active"
        return "done" if any(v in p for p in pairs) else "default"

    nodes = [node(c, c, pos[c], tone(c)) for c in cands] + [
        node(v, v, pos[v], tone(v), f"cap {capacity.get(v, 1)}") for v in vacs
    ]
    edges = [edge(c, v, None, "done") for c, v in pairs if (c, v) != current_pair]
    if current_pair:
        edges.append(edge(*current_pair, "proposal", "danger" if rej else "active", dashed=bool(rej)))
    cprefs = _prefs(inp["candidates"], "candidates")
    vprefs = _prefs(inp["vacancies"], "vacancies")
    rows = [[cell(c, "active" if c in (cur, tgt) else None), cell(" > ".join(cprefs.get(c, [])))] for c in cands]
    rows += [[cell(v, "active" if v in (cur, tgt) else None), cell(" > ".join(vprefs.get(v, [])))] for v in vacs]
    return [
        graph_panel(f"Tentative matches, step {state['round']} (green = held)", nodes, edges),
        grid_panel("Preference lists", ["who", "preferences (best first)"], rows),
    ]


register(
    LabAlgorithm(
        id="gale_shapley",
        name="Gale-Shapley stable matching",
        chapter="1",
        category="Matching scenarios",
        summary="Scenario analysis only: a stable assignment under stated preferences, with vacancy capacities.",
        complexity={"time": "O(nm)", "space": "O(nm)", "notes": "result has no blocking pair"},
        pseudocode=m_gs.PSEUDOCODE,
        example={
            "candidates": {"C1": ["V1", "V2"], "C2": ["V1", "V3"], "C3": ["V2", "V1"], "C4": ["V1", "V2", "V3"], "C5": ["V3"]},
            "vacancies": {"V1": ["C4", "C1", "C2", "C3"], "V2": ["C1", "C3", "C4"], "V3": ["C5", "C2", "C4"]},
            "capacity": {"V1": 2, "V2": 1, "V3": 1},
            "proposing": "candidates",
        },
        input_help="candidates / vacancies: preference lists (best first); capacity per vacancy; proposing side.",
        run=_run_gs,
        present=_present_gs,
        dataset_example=True,
    )
)


def _run_ek(inp: dict, tracer: Tracer):
    edges = _edges(inp.get("edges"), weighted=False, max_edges=40)
    capacity = {str(k): int(v) for k, v in (inp.get("capacity") or {}).items()}
    size, pairs = max_bipartite_matching(edges, right_capacity=capacity, tracer=tracer)
    return {"matched": size, "pairs": pairs}


def _present_ek(state: dict, inp: dict) -> list[dict]:
    edges = state["edges"]
    lefts, rights = [], []
    for u, v, _, _ in edges:
        if u.startswith("L:") and u not in lefts:
            lefts.append(u)
        if v.startswith("R:") and v not in rights:
            rights.append(v)
    pos = layered_layout([[m_ek.SOURCE], lefts, rights, [m_ek.SINK]], gap_x=2.6)
    path = state.get("path") or []
    on_path = {(path[i], path[i + 1]) for i in range(len(path) - 1)} | {(path[i + 1], path[i]) for i in range(len(path) - 1)}
    order = [m_ek.SOURCE, *lefts, *rights, m_ek.SINK]
    nodes = [node(v, v.split(":", 1)[-1], pos[v], "active" if v in path else "default") for v in order]
    gedges = []
    for u, v, c, f in edges:
        tone = "active" if (u, v) in on_path else ("done" if f > 0 else "default")
        gedges.append(edge(u, v, f"{f:g}/{c:g}", tone))
    return [
        graph_panel("Flow network (label = flow / capacity)", nodes, gedges, directed=True),
        kv_panel("Flow", [("value", f"{state['value']:g}"), ("bottleneck", state.get("bottleneck"))]),
    ]


register(
    LabAlgorithm(
        id="edmonds_karp",
        name="Edmonds-Karp maximum matching",
        chapter="4",
        category="Matching scenarios",
        summary="Scenario analysis only: the largest possible number of qualified placements.",
        complexity={"general": "O(VE²)", "unit capacity matching": "O(VE)", "space": "O(V + E)"},
        pseudocode=m_ek.PSEUDOCODE,
        example={
            "edges": [["C1", "V1"], ["C1", "V2"], ["C2", "V1"], ["C3", "V2"], ["C3", "V3"], ["C4", "V1"], ["C5", "V3"]],
            "capacity": {"V1": 2, "V2": 1, "V3": 1},
        },
        input_help="edges: acceptable [candidate, vacancy] pairs; capacity: openings per vacancy.",
        run=_run_ek,
        present=_present_ek,
        dataset_example=True,
    )
)


def _run_sc(inp: dict, tracer: Tracer):
    skills = _strings(inp.get("skills"), "skills", 12, 30)
    cands = inp.get("candidates")
    require(isinstance(cands, dict) and cands, "'candidates' must map names to skill lists")
    require(len(cands) <= 16, "at most 16 candidates")
    sets = {str(k): {str(s) for s in v} & set(skills) for k, v in cands.items()}
    method = inp.get("method", "greedy")
    require(method in ("greedy", "exact"), "method must be 'greedy' or 'exact'")
    try:
        chosen = (greedy_set_cover if method == "greedy" else exact_set_cover)(set(skills), sets, tracer)
    except UncoverableError as err:
        return {"error": str(err)}
    return {"team": chosen, "size": len(chosen)}


def _present_sc(state: dict, inp: dict) -> list[dict]:
    skills = state["universe"]
    chosen = set(state["chosen"])
    uncovered = set(state["uncovered"])
    rows, labels = [], []
    for name, members in state["sets"].items():
        row_tone = "active" if name == state.get("current") else ("done" if name in chosen else None)
        rows.append([cell("✓" if s in members else "", row_tone if s in members else None) for s in skills])
        labels.append(name)
    columns = [s + (" ✗" if s in uncovered else "") for s in skills]
    return [
        grid_panel("Candidates × required skills (green = chosen)", columns, rows, labels),
        kv_panel(
            "Team", [("chosen", ", ".join(state["chosen"]) or "none"), ("uncovered", ", ".join(sorted(uncovered)) or "none")]
        ),
    ]


register(
    LabAlgorithm(
        id="set_cover",
        name="Set cover (team formation)",
        chapter="5",
        category="Complexity",
        summary="NP-hard: fewest candidates covering every skill. Compare exact search with the greedy approximation.",
        complexity={"exact": "O(2^c · s)", "greedy": "polynomial, within ln s + 1 of optimal", "notes": "c candidates, s skills"},
        pseudocode=m_sc.PSEUDOCODE,
        example={
            "skills": ["python", "react", "docker", "sql", "aws", "figma"],
            "candidates": {
                "C1": ["python", "sql", "docker"],
                "C2": ["react", "figma"],
                "C3": ["python", "react", "aws"],
                "C4": ["docker", "aws"],
                "C5": ["sql", "figma", "react"],
                "C6": ["python", "docker", "aws", "sql"],
            },
            "method": "greedy",
        },
        input_help="skills; candidates: name to skill list; method: greedy | exact.",
        run=_run_sc,
        present=_present_sc,
        dataset_example=True,
    )
)


def run_algorithm(algorithm_id: str, inp: dict, trace_limit: int) -> dict:
    algo = REGISTRY.get(algorithm_id)
    if algo is None:
        raise KeyError(algorithm_id)
    tracer = Tracer(record_events=True, limit=trace_limit)
    result = algo.run(inp, tracer)
    events = []
    for e in tracer.events:
        events.append(
            {
                "step": e["step"],
                "kind": e["kind"],
                "message": e["message"],
                "line": e["line"],
                "counters": e["counters"],
                "panels": algo.present(e["state"], inp),
            }
        )
    return {
        "algorithm": algo.meta(),
        "input": inp,
        "result": result,
        "events": events,
        "truncated": tracer.truncated,
        "counters": dict(tracer.counters),
    }
