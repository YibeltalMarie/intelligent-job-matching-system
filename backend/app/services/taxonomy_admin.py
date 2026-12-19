"""Admin edits to the skill taxonomy.

The base taxonomy is ``data/skills.json``. Every admin edit is stored as a
row in ``taxonomy_changes`` and replayed over the base file at startup, so the
original file never changes. Each edit is validated by building a complete
taxonomy from the result: alias groups must not overlap (union find) and the
prerequisite graph must stay acyclic (DFS cycle detection).
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from .taxonomy import SkillTaxonomy

OPS = ("add_skill", "add_alias", "add_related", "remove_related", "add_prerequisite", "remove_prerequisite")
_ID = re.compile(r"^[a-z][a-z0-9_]{1,40}$")


class TaxonomyEditError(ValueError):
    pass


def load_base(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def apply_change(data: dict, op: str, payload: dict) -> dict:
    """Return a new taxonomy dict with one change applied."""
    data = copy.deepcopy(data)
    skills = {s["id"]: s for s in data["skills"]}

    def need(sid: str) -> None:
        if sid not in skills:
            raise TaxonomyEditError(f"unknown skill '{sid}'")

    if op == "add_skill":
        sid = str(payload.get("id") or payload.get("name", "")).strip().lower().replace(" ", "_").replace("-", "_")
        if not _ID.match(sid):
            raise TaxonomyEditError("skill id must be 2 to 41 lowercase letters, digits or underscores")
        if sid in skills:
            raise TaxonomyEditError(f"skill '{sid}' already exists")
        name = str(payload.get("name") or sid).strip()
        aliases = [a.strip() for a in payload.get("aliases", []) if a and a.strip()]
        data["skills"].append({"id": sid, "name": name, "category": payload.get("category") or "other", "aliases": aliases})
    elif op == "add_alias":
        sid, alias = payload.get("skill_id", ""), str(payload.get("alias", "")).strip()
        need(sid)
        if not alias:
            raise TaxonomyEditError("alias is empty")
        skills[sid].setdefault("aliases", []).append(alias)
    elif op in ("add_related", "remove_related"):
        a, b = payload.get("a", ""), payload.get("b", "")
        need(a)
        need(b)
        if a == b:
            raise TaxonomyEditError("a skill cannot be related to itself")
        edges = [e for e in data.get("related", []) if {e[0], e[1]} != {a, b}]
        if op == "add_related":
            weight = float(payload.get("weight", 1.0))
            if not 0 < weight <= 10:
                raise TaxonomyEditError("weight must be greater than 0 and at most 10")
            edges.append([a, b, weight])
        data["related"] = edges
    elif op in ("add_prerequisite", "remove_prerequisite"):
        before, after = payload.get("before", ""), payload.get("after", "")
        need(before)
        need(after)
        edges = [e for e in data.get("prerequisites", []) if not (e[0] == before and e[1] == after)]
        if op == "add_prerequisite":
            edges.append([before, after])
        data["prerequisites"] = edges
    else:
        raise TaxonomyEditError(f"unknown operation '{op}'")
    return data


def validate(data: dict) -> SkillTaxonomy:
    try:
        return SkillTaxonomy(data)
    except ValueError as err:
        raise TaxonomyEditError(str(err)) from err


def replay(base: dict, changes: list[tuple[str, dict]]) -> dict:
    """Apply stored changes in order, skipping any that no longer apply."""
    data = base
    for op, payload in changes:
        try:
            candidate = apply_change(data, op, payload)
            validate(candidate)
            data = candidate
        except TaxonomyEditError:
            continue
    return data
