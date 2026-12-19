import math

import pytest

from app.config import ScoreWeights, get_settings
from app.services.evaluation import cohens_kappa, evaluate, ndcg_at_k, precision_at_k, recall_at_k, reciprocal_rank
from app.services.matching import CandidateRecord, MatchingEngine, VacancyRecord
from app.services.skill_extractor import SkillExtractor
from app.services.synthetic import Generator, silver_grade
from app.services.taxonomy import SkillTaxonomy, load_taxonomy


@pytest.fixture(scope="module")
def taxonomy():
    return load_taxonomy(str(get_settings().skills_path))


def test_taxonomy_is_consistent(taxonomy):
    assert taxonomy.resolve("K8s") == "kubernetes"
    assert taxonomy.resolve("postgres") == taxonomy.resolve("PostgreSQL") == "postgresql"
    assert taxonomy.resolve("unknown skill") is None
    patterns = taxonomy.patterns()
    assert all(len(p) >= 2 for p, _ in patterns)


def test_taxonomy_rejects_cycles_and_shared_aliases():
    base = {"skills": [{"id": "a", "name": "A1", "aliases": []}, {"id": "b", "name": "B1", "aliases": []}]}
    with pytest.raises(ValueError):
        SkillTaxonomy({**base, "prerequisites": [["a", "b"], ["b", "a"]]})
    with pytest.raises(ValueError):
        SkillTaxonomy({"skills": [{"id": "a", "name": "A1", "aliases": ["x"]}, {"id": "b", "name": "B1", "aliases": ["x"]}]})


def test_extractor_word_boundaries_and_longest_match(taxonomy):
    ex = SkillExtractor(taxonomy)
    result = ex.extract("Spring Boot and C++ developer. I enjoy going outdoors and the rest of the day.")
    assert "spring_boot" in result.skills and "spring" not in result.skills
    assert "cpp" in result.skills
    assert "go" not in result.skills  # "going" must not match "go" (and "go" alone is not a pattern)
    assert ex.extract("5 yrs with Java, 2 years with Kotlin").years_experience == 5


def _engine(taxonomy):
    engine = MatchingEngine(taxonomy, ScoreWeights())
    engine.load(
        [
            CandidateRecord(1, "Flask dev", "python flask postgres developer", ["python", "flask", "postgresql"], 4),
            CandidateRecord(2, "Java dev", "java spring developer", ["java", "spring"], 6),
            CandidateRecord(3, "Django dev", "python django postgres developer", ["python", "django", "postgresql"], 1),
        ],
        [VacancyRecord(10, "Django", "django python postgres", ["python", "django", "postgresql"], min_years=3)],
    )
    return engine


def test_scores_are_bounded_and_explained(taxonomy):
    engine = _engine(taxonomy)
    for cid in (1, 2, 3):
        m = engine.score(engine.get_candidate(cid), engine.get_vacancy(10))
        assert 0 <= m.score <= 1 + 1e-9
        assert math.isclose(m.score, sum(m.contributions.values()))
    ranked = engine.rank_candidates(10, k=None)
    # the Java candidate shares no required or related skill, so the hash
    # index prefilter leaves them out of the pool entirely
    assert [m.candidate_id for m in ranked] == [3, 1]
    assert engine.candidate_pool(engine.get_vacancy(10)) == [1, 3]


def test_modes_change_weights(taxonomy):
    engine = _engine(taxonomy)
    assert engine.mode_weights("semantic")["coverage"] == 0
    assert engine.mode_weights("no_gap")["gap"] == 0
    assert math.isclose(sum(engine.mode_weights("combined").values()), 1)


def test_engine_updates_index(taxonomy):
    engine = _engine(taxonomy)
    engine.remove_candidate(3)
    assert 3 not in engine.candidate_skills.lookup("django")
    assert [m.candidate_id for m in engine.rank_candidates(10, k=5)][0] == 1


def test_metrics():
    ranking = ["a", "b", "c", "d"]
    grades = {"a": 0, "b": 2, "c": 1, "e": 2}
    assert precision_at_k(ranking, grades, 2) == 0.5
    assert recall_at_k(ranking, grades, 4) == pytest.approx(2 / 3)
    assert reciprocal_rank(ranking, grades) == 0.5
    assert 0 < ndcg_at_k(ranking, grades, 4) < 1
    assert ndcg_at_k(["b", "e", "c"], grades, 3) == pytest.approx(1.0)
    assert evaluate({1: ranking}, {1: grades})["queries"] == 1
    assert cohens_kappa([0, 1, 2, 2], [0, 1, 2, 2]) == 1
    assert cohens_kappa([0, 1, 0, 1], [1, 0, 1, 0]) < 0


def test_synthetic_generator_is_deterministic(taxonomy):
    a = Generator(taxonomy, seed=3).candidate()
    b = Generator(taxonomy, seed=3).candidate()
    assert a == b
    assert silver_grade("frontend", "frontend") == 2
    assert silver_grade("frontend", "fullstack_js") == 1
    assert silver_grade("frontend", "devops") == 0
