"""Aho-Corasick multiple pattern string matching.

Builds a trie over all patterns, adds failure links with a breadth first
pass, then scans the text once.

Time:  O(m) to build (m = total pattern length, fixed alphabet assumption),
       O(n + z) to search (n = text length, z = number of matches).
Space: O(m) trie nodes.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .tracing import NULL_TRACER, Tracer

PSEUDOCODE = [
    "build trie: insert every pattern character by character",
    "root.fail = root; queue = children of root (fail = root)",
    "while queue not empty: u = queue.pop()",
    "  for each child v of u with edge c:",
    "    f = u.fail; while f != root and c not in f.children: f = f.fail",
    "    v.fail = f.children[c] if exists else root; v.out += v.fail.out",
    "state = root; for i, c in enumerate(text):",
    "  while state != root and c not in state.children: state = state.fail",
    "  state = state.children.get(c, root)",
    "  for p in state.out: report match of p ending at i",
]


@dataclass
class _Node:
    id: int
    depth: int
    char: str = ""
    parent: int = -1
    children: dict[str, int] = field(default_factory=dict)
    fail: int = 0
    out: list[int] = field(default_factory=list)


@dataclass(frozen=True)
class Match:
    pattern_index: int
    pattern: str
    start: int
    end: int  # exclusive


class AhoCorasick:
    """Automaton over a fixed list of patterns."""

    def __init__(self, patterns: list[str], tracer: Tracer = NULL_TRACER) -> None:
        self.patterns = [p for p in patterns]
        self.nodes: list[_Node] = [_Node(id=0, depth=0)]
        self._build_trie(tracer)
        self._build_failure_links(tracer)

    # ------------------------------------------------------------------ build
    def _build_trie(self, tracer: Tracer) -> None:
        for index, pattern in enumerate(self.patterns):
            if not pattern:
                continue
            node = 0
            for ch in pattern:
                nxt = self.nodes[node].children.get(ch)
                if nxt is None:
                    nxt = len(self.nodes)
                    self.nodes.append(_Node(id=nxt, depth=self.nodes[node].depth + 1, char=ch, parent=node))
                    self.nodes[node].children[ch] = nxt
                    tracer.count("trie_nodes")
                node = nxt
            self.nodes[node].out.append(index)
            tracer.emit(
                "insert",
                f"Inserted pattern '{pattern}'; it ends at node {node}.",
                line=0,
                state=lambda node=node: self.snapshot(active=node),
            )

    def _build_failure_links(self, tracer: Tracer) -> None:
        queue: deque[int] = deque()
        for child in self.nodes[0].children.values():
            self.nodes[child].fail = 0
            queue.append(child)
        tracer.emit("fail_init", "Children of the root fail to the root.", line=1, state=self.snapshot)
        while queue:
            u = queue.popleft()
            for ch, v in self.nodes[u].children.items():
                queue.append(v)
                f = self.nodes[u].fail
                while f != 0 and ch not in self.nodes[f].children:
                    f = self.nodes[f].fail
                    tracer.count("fail_steps")
                target = self.nodes[f].children.get(ch, 0)
                self.nodes[v].fail = target if target != v else 0
                self.nodes[v].out = self.nodes[v].out + self.nodes[self.nodes[v].fail].out
                tracer.emit(
                    "fail_link",
                    f"Node {v} ('{ch}') fails to node {self.nodes[v].fail}.",
                    line=5,
                    state=lambda v=v: self.snapshot(active=v),
                )

    # ----------------------------------------------------------------- search
    def search(self, text: str, tracer: Tracer = NULL_TRACER) -> list[Match]:
        matches: list[Match] = []
        state = 0
        for i, ch in enumerate(text):
            while state != 0 and ch not in self.nodes[state].children:
                tracer.count("failure_transitions")
                state = self.nodes[state].fail
                tracer.emit(
                    "fail",
                    f"No edge '{ch}' here, follow the failure link to node {state}.",
                    line=7,
                    state=lambda i=i, state=state: self.snapshot(active=state, text=text, position=i, matches=matches),
                )
            state = self.nodes[state].children.get(ch, 0)
            tracer.count("transitions")
            tracer.count("characters")
            tracer.emit(
                "step",
                f"Read '{ch}' at position {i}; move to node {state}.",
                line=8,
                state=lambda i=i, state=state: self.snapshot(active=state, text=text, position=i, matches=matches),
            )
            for pattern_index in self.nodes[state].out:
                pattern = self.patterns[pattern_index]
                match = Match(pattern_index, pattern, i - len(pattern) + 1, i + 1)
                matches.append(match)
                tracer.count("matches")
                tracer.emit(
                    "match",
                    f"Found '{pattern}' at positions {match.start} to {match.end - 1}.",
                    line=9,
                    state=lambda i=i, state=state: self.snapshot(active=state, text=text, position=i, matches=matches),
                )
        return matches

    # --------------------------------------------------------------- snapshot
    def snapshot(
        self,
        active: int | None = None,
        text: str | None = None,
        position: int | None = None,
        matches: list[Match] | None = None,
    ) -> dict:
        return {
            "nodes": [
                {
                    "id": n.id,
                    "char": n.char,
                    "parent": n.parent,
                    "depth": n.depth,
                    "fail": n.fail,
                    "out": [self.patterns[o] for o in n.out],
                }
                for n in self.nodes
            ],
            "active": active,
            "text": text,
            "position": position,
            "matches": [[m.start, m.end, m.pattern] for m in (matches or [])],
        }
