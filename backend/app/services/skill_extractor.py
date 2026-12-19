"""Skill and experience extraction from CV and job description text.

1. Aho-Corasick finds every dictionary term in one pass over the text.
2. Matches inside longer words are discarded (word boundary check) and
   overlapping matches keep the longest term ("spring boot" over "spring").
3. Remaining unknown words are compared with dictionary terms using a
   bounded edit distance, which catches typos such as "Javscript".
4. Every matched term is resolved to a canonical skill through the union
   find alias groups of the taxonomy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..algorithms import NULL_TRACER, AhoCorasick, Tracer, bounded_edit_distance
from ..algorithms.hash_table import ChainedHashTable
from .taxonomy import SkillTaxonomy

_TOKEN = re.compile(r"[a-z][a-z0-9+#.]*[a-z0-9+#]|[a-z]")
_YEARS = re.compile(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\b", re.IGNORECASE)

# Common words that sit within one edit of a skill name and must never be
# "corrected" into one.
_FUZZY_STOPWORDS = {
    "spare",
    "sparks",
    "docket",
    "flatter",
    "reacts",
    "reaction",
    "swifty",
    "carrot",
    "rusty",
    "trust",
    "crust",
    "darts",
    "scale",
    "scaled",
    "scaling",
    "linus",
    "excels",
    "excelled",
    "fluent",
}


@dataclass
class ExtractionResult:
    skills: list[str] = field(default_factory=list)
    evidence: dict[str, list[str]] = field(default_factory=dict)
    corrections: list[dict] = field(default_factory=list)
    years_experience: float = 0.0


def _is_word_char(ch: str) -> bool:
    return ch.isalnum()


class SkillExtractor:
    def __init__(self, taxonomy: SkillTaxonomy) -> None:
        self.taxonomy = taxonomy
        pairs = taxonomy.patterns()
        self._pattern_skill = [sid for _, sid in pairs]
        self.automaton = AhoCorasick([p for p, _ in pairs])
        # one word terms for fuzzy correction, bucketed by length in a hash table
        self._fuzzy_terms: ChainedHashTable = ChainedHashTable()
        for term, sid in pairs:
            if " " not in term and len(term) >= 6:
                bucket = self._fuzzy_terms.get(len(term))
                if bucket is None:
                    bucket = []
                    self._fuzzy_terms.put(len(term), bucket)
                bucket.append((term, sid))

    def extract(self, text: str, fuzzy: bool = True, spans: list | None = None, tracer: Tracer = NULL_TRACER) -> ExtractionResult:
        """Extract skills from ``text``.

        ``spans`` (optional) receives ``(start, end, skill_id, term)`` for every
        dictionary match kept, in text order; the match walkthrough uses it.
        ``tracer`` counts the automaton's work.
        """
        lower = text.lower()
        result = ExtractionResult()
        matches = []
        for m in self.automaton.search(lower, tracer=tracer):
            before = lower[m.start - 1] if m.start > 0 else " "
            after = lower[m.end] if m.end < len(lower) else " "
            if _is_word_char(before) or _is_word_char(after):
                continue
            # "c++" followed by "+" or "c#" followed by "#" style overlaps
            if m.pattern[-1].isalnum() and after in "+#":
                continue
            matches.append(m)
        # longest non-overlapping matches, scanning left to right
        matches.sort(key=lambda m: (m.start, -(m.end - m.start)))
        covered_until = -1
        covered: list[tuple[int, int]] = []
        for m in matches:
            if m.start < covered_until:
                continue
            covered_until = m.end
            covered.append((m.start, m.end))
            sid = self._pattern_skill[m.pattern_index]
            if spans is not None:
                spans.append((m.start, m.end, sid, m.pattern))
            if sid not in result.evidence:
                result.skills.append(sid)
                result.evidence[sid] = []
            original = text[m.start : m.end]
            if original not in result.evidence[sid]:
                result.evidence[sid].append(original)

        if fuzzy:
            self._fuzzy_pass(lower, text, covered, result)
        result.years_experience = self.extract_years(text)
        return result

    def _fuzzy_pass(self, lower: str, text: str, covered: list[tuple[int, int]], result: ExtractionResult) -> None:
        seen: set[str] = set()
        covered_iter = iter(covered)
        span = next(covered_iter, None)
        for tm in _TOKEN.finditer(lower):
            while span is not None and span[1] <= tm.start():
                span = next(covered_iter, None)
            if span is not None and span[0] < tm.end() and tm.start() < span[1]:
                continue
            token = tm.group()
            if len(token) < 6 or token in seen or token in _FUZZY_STOPWORDS:
                continue
            seen.add(token)
            limit = 1 if len(token) <= 8 else 2
            best = None
            for length in range(len(token) - limit, len(token) + limit + 1):
                for term, sid in self._fuzzy_terms.get(length, []) or []:
                    if term[0] != token[0]:
                        continue
                    d = bounded_edit_distance(token, term, limit)
                    if d <= limit and (best is None or d < best[0]):
                        best = (d, term, sid)
            if best and best[0] > 0:
                d, term, sid = best
                result.corrections.append({"found": text[tm.start() : tm.end()], "matched": term, "skill": sid, "distance": d})
                if sid not in result.evidence:
                    result.skills.append(sid)
                    result.evidence[sid] = []
                result.evidence[sid].append(text[tm.start() : tm.end()])

    @staticmethod
    def extract_years(text: str) -> float:
        values = [float(v) for v in _YEARS.findall(text)]
        values = [v for v in values if 0 < v <= 45]
        return max(values) if values else 0.0
