"""Skill taxonomy: canonical skills, aliases, related skills and prerequisites.

Aliases are grouped with union find so every spelling resolves to one
canonical skill id. Related skills form a weighted undirected graph (used by
Dijkstra for skill gap distance). Prerequisites form a directed acyclic
graph (used by topological sort for learning paths).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from ..algorithms import Graph, UnionFind, find_cycle


@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    category: str
    aliases: tuple[str, ...] = field(default_factory=tuple)


class SkillTaxonomy:
    def __init__(self, data: dict) -> None:
        self.skills: dict[str, Skill] = {}
        for raw in data["skills"]:
            skill = Skill(raw["id"], raw["name"], raw.get("category", "other"), tuple(raw.get("aliases", [])))
            if skill.id in self.skills:
                raise ValueError(f"duplicate skill id: {skill.id}")
            self.skills[skill.id] = skill

        # alias groups: union every spelling with its canonical id
        self.aliases = UnionFind()
        for skill in self.skills.values():
            self.aliases.make_set(skill.id)
            for term in self.terms_for(skill):
                self.aliases.union(skill.id, term)
        self._root_to_id = {self.aliases.find(s): s for s in self.skills}
        if len(self._root_to_id) != len(self.skills):
            raise ValueError("two skills share an alias; alias groups must not overlap")

        self.related = Graph(directed=False)
        for sid in self.skills:
            self.related.add_vertex(sid)
        for a, b, w in data.get("related", []):
            self._check(a, b)
            self.related.add_edge(a, b, float(w))

        self.prerequisites = Graph(directed=True)
        for sid in self.skills:
            self.prerequisites.add_vertex(sid)
        for a, b in data.get("prerequisites", []):
            self._check(a, b)
            self.prerequisites.add_edge(a, b)
        cycle = find_cycle(self.prerequisites)
        if cycle:
            raise ValueError("prerequisite graph has a cycle: " + " -> ".join(cycle))

    def _check(self, *ids: str) -> None:
        for sid in ids:
            if sid not in self.skills:
                raise ValueError(f"unknown skill id in taxonomy: {sid}")

    @staticmethod
    def terms_for(skill: Skill) -> list[str]:
        terms = {skill.name.lower(), skill.id.replace("_", " ")}
        terms.update(a.lower() for a in skill.aliases)
        return sorted(t for t in terms if t)

    @classmethod
    def from_file(cls, path: Path) -> SkillTaxonomy:
        return cls(json.loads(Path(path).read_text(encoding="utf-8")))

    # ------------------------------------------------------------------ lookup
    def resolve(self, term: str) -> str | None:
        """Map any known spelling (case insensitive) to a canonical skill id."""
        key = term.strip().lower()
        if key in self.skills:
            return key
        if key not in self.aliases:
            return None
        return self._root_to_id.get(self.aliases.find(key))

    def name(self, skill_id: str) -> str:
        skill = self.skills.get(skill_id)
        return skill.name if skill else skill_id

    def patterns(self) -> list[tuple[str, str]]:
        """(lowercase pattern, skill id) pairs for the Aho-Corasick automaton.

        One letter names (C, R) are skipped because they match too much text;
        their longer aliases ("c programming") still work.
        """
        result = []
        for skill in self.skills.values():
            for term in self.terms_for(skill):
                if len(term) >= 2:
                    result.append((term, skill.id))
        return result

    def to_dict(self) -> dict:
        return {
            "skills": [
                {"id": s.id, "name": s.name, "category": s.category, "aliases": list(s.aliases)} for s in self.skills.values()
            ],
            "related": [[u, v, w] for u, v, w in self.related.edges()],
            "prerequisites": [[u, v] for u, v, _ in self.prerequisites.edges()],
        }


@lru_cache
def load_taxonomy(path: str) -> SkillTaxonomy:
    return SkillTaxonomy.from_file(Path(path))
