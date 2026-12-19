"""Matching engine: indexing, compatibility scoring, ranking and learning paths.

Score of candidate c for vacancy j (all features in [0, 1]):

    S = w1*Sem + w2*Key + w3*Cov + w4*(1 - Gap) + w5*Exp

Sem  semantic similarity (sentence embeddings; TF-IDF when disabled)
Key  TF-IDF cosine similarity of the full texts
Cov  fraction of required skills the candidate has
Gap  mean Dijkstra distance from the candidate's skills to each required
     skill on the related skill graph, capped and scaled to [0, 1]
Exp  experience fit, min(1, years / required years)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from ..algorithms import NULL_TRACER, ChainedHashTable, Tracer, argsort, dijkstra, learning_path, path_to, top_k
from ..config import ScoreWeights
from .embeddings import EmbeddingBackend
from .taxonomy import SkillTaxonomy
from .text_vectors import SparseVector, TfidfModel, cosine, dense_cosine

Mode = Literal["combined", "keyword", "semantic", "no_gap"]
MODES: tuple[Mode, ...] = ("combined", "keyword", "semantic", "no_gap")
FEATURES = ("semantic", "keyword", "coverage", "gap", "experience")


@dataclass
class CandidateRecord:
    id: int
    name: str
    text: str
    skills: list[str]
    years_experience: float = 0.0
    headline: str | None = None
    location: str | None = None


@dataclass
class VacancyRecord:
    id: int
    title: str
    text: str
    required_skills: list[str]
    min_years: float = 0.0
    openings: int = 1
    company: str | None = None
    location: str | None = None


@dataclass
class ScoredMatch:
    candidate_id: int
    vacancy_id: int
    score: float
    features: dict[str, float]
    contributions: dict[str, float]
    matched_skills: list[str]
    missing_skills: list[str]
    gap_details: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "candidate_id": self.candidate_id,
            "vacancy_id": self.vacancy_id,
            "score": round(self.score, 4),
            "features": {k: round(v, 4) for k, v in self.features.items()},
            "contributions": {k: round(v, 4) for k, v in self.contributions.items()},
            "matched_skills": self.matched_skills,
            "missing_skills": self.missing_skills,
            "gap_details": self.gap_details,
        }


class SkillIndex:
    """Inverted index ``skill -> set of record ids`` on the custom hash table."""

    def __init__(self) -> None:
        self._table = ChainedHashTable()

    def add(self, record_id: int, skills: list[str]) -> None:
        for s in skills:
            ids = self._table.get(s)
            if ids is None:
                ids = set()
                self._table.put(s, ids)
            ids.add(record_id)

    def remove(self, record_id: int, skills: list[str]) -> None:
        for s in skills:
            ids = self._table.get(s)
            if ids is not None:
                ids.discard(record_id)

    def lookup(self, skill: str) -> set[int]:
        return self._table.get(skill) or set()


class MatchingEngine:
    def __init__(
        self,
        taxonomy: SkillTaxonomy,
        weights: ScoreWeights,
        embedder: EmbeddingBackend | None = None,
        max_gap: float = 4.0,
    ) -> None:
        self.taxonomy = taxonomy
        self.weights = weights
        self.embedder = embedder
        self.max_gap = max_gap
        self.candidates = ChainedHashTable()  # id -> CandidateRecord
        self.vacancies = ChainedHashTable()  # id -> VacancyRecord
        self.candidate_skills = SkillIndex()
        self.vacancy_skills = SkillIndex()
        self._tfidf = TfidfModel()
        self._vectors: dict[tuple[str, int], SparseVector] = {}
        self._dirty = True
        self._gap_cache: dict[frozenset[str], tuple[dict, dict]] = {}

    # ------------------------------------------------------------ data upkeep
    @property
    def semantic_backend(self) -> str:
        return self.embedder.name if self.embedder else "tfidf (embeddings disabled)"

    def load(self, candidates: list[CandidateRecord], vacancies: list[VacancyRecord]) -> None:
        self.__init__(self.taxonomy, self.weights, self.embedder, self.max_gap)  # type: ignore[misc]
        for c in candidates:
            self.add_candidate(c)
        for v in vacancies:
            self.add_vacancy(v)

    def add_candidate(self, c: CandidateRecord) -> None:
        old = self.candidates.get(c.id)
        if old is not None:
            self.candidate_skills.remove(old.id, old.skills)
        self.candidates.put(c.id, c)
        self.candidate_skills.add(c.id, c.skills)
        self._dirty = True

    def remove_candidate(self, candidate_id: int) -> None:
        old = self.candidates.get(candidate_id)
        if old is not None:
            self.candidate_skills.remove(old.id, old.skills)
            self.candidates.delete(candidate_id)
            self._dirty = True

    def add_vacancy(self, v: VacancyRecord) -> None:
        old = self.vacancies.get(v.id)
        if old is not None:
            self.vacancy_skills.remove(old.id, old.required_skills)
        self.vacancies.put(v.id, v)
        self.vacancy_skills.add(v.id, v.required_skills)
        self._dirty = True

    def remove_vacancy(self, vacancy_id: int) -> None:
        old = self.vacancies.get(vacancy_id)
        if old is not None:
            self.vacancy_skills.remove(old.id, old.required_skills)
            self.vacancies.delete(vacancy_id)
            self._dirty = True

    def _ensure_vectors(self) -> None:
        if not self._dirty:
            return
        docs = [c.text for _, c in self.candidates.items()] + [v.text for _, v in self.vacancies.items()]
        self._tfidf.fit(docs)
        self._vectors = {("c", cid): self._tfidf.transform(c.text) for cid, c in self.candidates.items()}
        self._vectors.update({("v", vid): self._tfidf.transform(v.text) for vid, v in self.vacancies.items()})
        self._dirty = False

    def get_candidate(self, candidate_id: int) -> CandidateRecord:
        c = self.candidates.get(candidate_id)
        if c is None:
            raise KeyError(f"candidate {candidate_id} not found")
        return c

    def get_vacancy(self, vacancy_id: int) -> VacancyRecord:
        v = self.vacancies.get(vacancy_id)
        if v is None:
            raise KeyError(f"vacancy {vacancy_id} not found")
        return v

    # ---------------------------------------------------------------- scoring
    def mode_weights(self, mode: Mode) -> dict[str, float]:
        w = {
            "semantic": self.weights.semantic,
            "keyword": self.weights.keyword,
            "coverage": self.weights.coverage,
            "gap": self.weights.gap,
            "experience": self.weights.experience,
        }
        if mode == "keyword":
            w = {"keyword": 0.5, "coverage": 0.5}
        elif mode == "semantic":
            w = {"semantic": 1.0}
        elif mode == "no_gap":
            w["gap"] = 0.0
        total = sum(w.values()) or 1.0
        return {k: w.get(k, 0.0) / total for k in FEATURES}

    def skill_distances(self, skills: list[str]) -> tuple[dict[str, float], dict]:
        """Multiple source Dijkstra from a skill set (cached per skill set)."""
        key = frozenset(skills)
        if key not in self._gap_cache:
            if len(self._gap_cache) > 5000:
                self._gap_cache.clear()
            self._gap_cache[key] = dijkstra(self.taxonomy.related, list(key), max_distance=self.max_gap)
        return self._gap_cache[key]

    def _cvec(self, c: CandidateRecord) -> SparseVector:
        """TF-IDF vector of a candidate. Records outside the index (such as an
        application's CV snapshot) are transformed on the fly."""
        if self.candidates.get(c.id) is c and ("c", c.id) in self._vectors:
            return self._vectors[("c", c.id)]
        return self._tfidf.transform(c.text)

    def _semantic(self, c: CandidateRecord, v: VacancyRecord) -> float:
        if self.embedder is None:
            return cosine(self._cvec(c), self._vectors[("v", v.id)])
        a, b = self.embedder.encode([c.text, v.text])
        return max(0.0, dense_cosine(a, b))

    def score(self, c: CandidateRecord, v: VacancyRecord, mode: Mode = "combined") -> ScoredMatch:
        self._ensure_vectors()
        weights = self.mode_weights(mode)
        have = set(c.skills)
        required = list(dict.fromkeys(v.required_skills))
        matched = [s for s in required if s in have]
        missing = [s for s in required if s not in have]

        coverage = len(matched) / len(required) if required else 1.0
        gap_details = []
        if required and missing:
            dist, parent = self.skill_distances(c.skills)
            total = 0.0
            for s in missing:
                d = min(dist.get(s, self.max_gap), self.max_gap)
                total += d
                path = path_to(parent, s) if s in dist else []
                gap_details.append(
                    {
                        "skill": s,
                        "distance": round(d, 2),
                        "nearest_known": path[0] if path else None,
                        "path": path,
                    }
                )
            gap = total / (len(required) * self.max_gap)
        else:
            gap = 0.0

        experience = 1.0 if v.min_years <= 0 else min(1.0, c.years_experience / v.min_years)
        features = {
            "semantic": self._semantic(c, v) if weights["semantic"] > 0 else 0.0,
            "keyword": cosine(self._cvec(c), self._vectors[("v", v.id)]) if weights["keyword"] > 0 else 0.0,
            "coverage": coverage,
            "gap": gap,
            "experience": experience,
        }
        contributions = {
            "semantic": weights["semantic"] * features["semantic"],
            "keyword": weights["keyword"] * features["keyword"],
            "coverage": weights["coverage"] * features["coverage"],
            "gap": weights["gap"] * (1.0 - features["gap"]),
            "experience": weights["experience"] * features["experience"],
        }
        return ScoredMatch(c.id, v.id, sum(contributions.values()), features, contributions, matched, missing, gap_details)

    # ---------------------------------------------------------------- ranking
    def candidate_pool(self, v: VacancyRecord) -> list[int]:
        """Candidates sharing a required skill or a skill one hop away from one."""
        pool: set[int] = set()
        for s in v.required_skills:
            pool |= self.candidate_skills.lookup(s)
            for nbr in self.taxonomy.related.neighbors(s):
                pool |= self.candidate_skills.lookup(nbr)
        if not pool:
            pool = {cid for cid, _ in self.candidates.items()}
        return sorted(pool)

    def rank_candidates(
        self,
        vacancy_id: int,
        k: int | None = None,
        mode: Mode = "combined",
        tracer: Tracer = NULL_TRACER,
        allowed: set[int] | None = None,
    ) -> list[ScoredMatch]:
        """Rank indexed candidates for a vacancy. ``allowed`` limits the pool
        (for example to seekers who opted in to suggestions)."""
        v = self.get_vacancy(vacancy_id)
        if allowed is not None:
            pool = [cid for cid in self.candidate_pool(v) if cid in allowed]
            if not pool:  # nobody shares a skill: fall back to every allowed candidate
                pool = sorted(cid for cid in allowed if self.candidates.get(cid) is not None)
        else:
            pool = self.candidate_pool(v)
        scored = [self.score(self.get_candidate(cid), v, mode) for cid in pool]
        return self._order(scored, k, key_id=lambda m: m.candidate_id, tracer=tracer)

    def rank_records(
        self, records: list[CandidateRecord], vacancy_id: int, k: int | None = None, mode: Mode = "combined"
    ) -> list[ScoredMatch]:
        """Rank given candidate records, such as the CV snapshots of a job's applicants."""
        v = self.get_vacancy(vacancy_id)
        self._ensure_vectors()
        scored = [self.score(r, v, mode) for r in sorted(records, key=lambda r: r.id)]
        return self._order(scored, k, key_id=lambda m: m.candidate_id)

    def rank_vacancies(
        self, candidate_id: int, k: int | None = None, mode: Mode = "combined", allowed: set[int] | None = None
    ) -> list[ScoredMatch]:
        """Rank vacancies for a candidate. ``allowed`` limits the result to, for
        example, open jobs of verified companies."""
        c = self.get_candidate(candidate_id)
        pool: set[int] = set()
        for s in c.skills:
            pool |= self.vacancy_skills.lookup(s)
        if allowed is not None:
            pool &= allowed
            if not pool:
                pool = {vid for vid in allowed if self.vacancies.get(vid) is not None}
        elif not pool:
            pool = {vid for vid, _ in self.vacancies.items()}
        scored = [self.score(c, self.get_vacancy(vid), mode) for vid in sorted(pool)]
        return self._order(scored, k, key_id=lambda m: m.vacancy_id)

    def learning_path_for(self, skills: list[str], vacancy_id: int) -> list[str]:
        v = self.get_vacancy(vacancy_id)
        missing = [s for s in v.required_skills if s not in set(skills)]
        if not missing:
            return []
        return [str(s) for s in learning_path(self.taxonomy.prerequisites, missing, known=skills)]

    @staticmethod
    def _order(scored: list[ScoredMatch], k: int | None, key_id, tracer: Tracer = NULL_TRACER) -> list[ScoredMatch]:
        if k is not None:
            # binary heap top k; ties go to the lower id
            return top_k(scored, k, key=lambda m: (m.score, -key_id(m)), tracer=tracer)
        # indirect, stable merge sort over the whole list (input is in id order)
        order = argsort(scored, key=lambda m: m.score, reverse=True, tracer=tracer)
        return [scored[i] for i in order]

    # -------------------------------------------------------- learning paths
    def learning_path(self, candidate_id: int, vacancy_id: int) -> list[str]:
        c = self.get_candidate(candidate_id)
        v = self.get_vacancy(vacancy_id)
        missing = [s for s in v.required_skills if s not in set(c.skills)]
        if not missing:
            return []
        return [str(s) for s in learning_path(self.taxonomy.prerequisites, missing, known=c.skills)]
