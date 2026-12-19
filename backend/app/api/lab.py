from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..algorithms import Graph, fingerprints
from ..benchmarks.experiments import EXPERIMENTS, run_experiment
from ..database import get_db
from ..lab.registry import REGISTRY, LabInputError, run_algorithm
from ..lab.walkthrough import company_walkthrough, duplicate_walkthrough, seeker_walkthrough
from ..models import Application, Candidate, Vacancy
from ..schemas import (
    BenchmarkRequest,
    CompanyWalkthroughRequest,
    DuplicateWalkthroughRequest,
    LabRunRequest,
    MatchingScenarioRequest,
    SeekerWalkthroughRequest,
    TeamRequest,
)
from ..security import require_admin
from ..services.catalog import UnknownSkillError, candidate_record
from ..services.duplicates import _WORDS, MAX_BUCKET, find_duplicates
from ..services.scenarios import compare_matchings, preference_market, team_formation
from ..services.workflow import suggestion_pool, visible_job_ids
from ..state import AppState, get_state

# The Simulation Lab, scenarios and benchmarks are for admins (the project team and the instructor).
router = APIRouter(prefix="/api/lab", tags=["simulation lab"], dependencies=[Depends(require_admin)])
bench = APIRouter(prefix="/api/benchmarks", tags=["benchmarks"], dependencies=[Depends(require_admin)])


@router.get("/algorithms")
def list_algorithms():
    return [a.meta() for a in REGISTRY.values()]


@router.post("/run/{algorithm_id}")
def run(algorithm_id: str, payload: LabRunRequest, state: AppState = Depends(get_state)):
    if algorithm_id not in REGISTRY:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown algorithm '{algorithm_id}'")
    try:
        return run_algorithm(algorithm_id, payload.input, state.settings.trace_limit)
    except (LabInputError, ValueError, TypeError, KeyError) as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"invalid input: {err}") from err


@router.get("/examples/{algorithm_id}")
def dataset_example(algorithm_id: str, state: AppState = Depends(get_state)):
    """Build a lab input from the current dataset (candidates, vacancies and taxonomy)."""
    engine, tax = state.engine, state.taxonomy
    vacancies = sorted(vid for vid, _ in engine.vacancies.items())
    if algorithm_id in ("gale_shapley", "edmonds_karp", "set_cover") and (not vacancies or not len(engine.candidates)):
        raise HTTPException(status.HTTP_409_CONFLICT, "add candidates and vacancies first (or run the seed script)")
    if algorithm_id == "gale_shapley":
        cprefs, vprefs, capacity, _ = preference_market(engine, threshold=0.4, max_candidates=4, max_vacancies=4)
        cprefs = dict(list(cprefs.items())[:10])
        vprefs = {v: [c for c in p if c in cprefs] for v, p in vprefs.items()}
        return {"candidates": cprefs, "vacancies": vprefs, "capacity": capacity, "proposing": "candidates"}
    if algorithm_id == "edmonds_karp":
        cprefs, vprefs, capacity, _ = preference_market(engine, threshold=0.4, max_candidates=4, max_vacancies=4)
        edges = [[c, v] for c, vs in list(cprefs.items())[:10] for v in vs if c in vprefs.get(v, [])]
        return {"edges": edges[:40], "capacity": capacity}
    if algorithm_id == "set_cover":
        v = engine.get_vacancy(vacancies[0])
        skills = v.required_skills[:8] or ["python", "sql"]
        cands = {}
        for m in engine.rank_candidates(v.id, k=10):
            c = engine.get_candidate(m.candidate_id)
            have = [s for s in c.skills if s in skills]
            if have:
                cands[f"C{c.id}"] = have
        return {"skills": skills, "candidates": cands, "method": "greedy"}
    if algorithm_id == "dijkstra":
        seeds = ["python", "flask", "django", "fastapi", "rest_api", "docker", "postgresql", "sql", "react", "javascript"]
        sub = [[u, v, w] for u, v, w in tax.related.edges() if u in seeds and v in seeds]
        return {"edges": sub, "sources": ["flask"]}
    if algorithm_id == "topological_sort":
        g: Graph = tax.prerequisites
        keep = {
            "python",
            "numpy",
            "pandas",
            "statistics",
            "machine_learning",
            "scikit_learn",
            "deep_learning",
            "pytorch",
            "nlp",
            "transformers",
            "llm",
            "langchain",
        }
        return {"edges": [[u, v] for u, v, _ in g.edges() if u in keep and v in keep]}
    if algorithm_id == "aho_corasick":
        patterns = ["python", "django", "postgres", "docker", "react", "sql", "aws", "java"]
        text = "senior python and django developer; postgres, docker and aws"
        return {"patterns": patterns, "text": text}
    raise HTTPException(status.HTTP_404_NOT_FOUND, f"no dataset example for '{algorithm_id}'")


@router.post("/scenarios/matching")
def matching_scenario(payload: MatchingScenarioRequest, state: AppState = Depends(get_state)):
    """Compare a stable matching with a maximum matching on the current data (lab only)."""
    if not len(state.engine.vacancies) or not len(state.engine.candidates):
        raise HTTPException(status.HTTP_409_CONFLICT, "add candidates and vacancies first")
    cprefs, vprefs, capacity, scores = preference_market(
        state.engine, payload.threshold, payload.max_candidates, payload.max_vacancies
    )
    result = compare_matchings(cprefs, vprefs, capacity)
    result.update(
        {
            "candidates": len(cprefs),
            "vacancies": len(vprefs),
            "capacity": capacity,
            "threshold": payload.threshold,
            "note": "Scenario analysis only. No candidate is assigned.",
        }
    )
    return result


@router.post("/scenarios/team")
def team_scenario(payload: TeamRequest, state: AppState = Depends(get_state)):
    try:
        required = state.catalog.resolve_skills(payload.required_skills)
    except UnknownSkillError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(err)) from err
    return team_formation(state.engine, required)


@bench.get("/experiments")
def experiments():
    return [e.meta() for e in EXPERIMENTS.values()]


@bench.post("/run")
def run_benchmark(payload: BenchmarkRequest, repeats: int | None = Query(default=None, ge=1, le=10)):
    exp = EXPERIMENTS.get(payload.experiment)
    if exp is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown experiment '{payload.experiment}'")
    return run_experiment(exp, payload.sizes, repeats or payload.repeats)


# --------------------------------------------------------------- walkthroughs
@router.get("/walkthrough/options")
def walkthrough_options(
    kind: str = Query(pattern="^(seeker|company)$"),
    q: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
):
    """Seekers with a CV, or jobs with applicants, to pick for a walkthrough."""
    like = f"%{q.lower()}%" if q else None
    if kind == "seeker":
        stmt = select(Candidate).where(Candidate.cv_text != "")
        if like:
            stmt = stmt.where(func.lower(Candidate.name).like(like) | func.lower(Candidate.headline).like(like))
        rows = db.scalars(stmt.order_by(Candidate.id).limit(40)).all()
        return [
            {"id": c.id, "label": c.name, "detail": f"{c.headline or 'No headline'} · {len(c.skills or [])} skills"} for c in rows
        ]
    counts = dict(db.execute(select(Application.vacancy_id, func.count(Application.id)).group_by(Application.vacancy_id)).all())
    stmt = select(Vacancy).where(Vacancy.status != "draft")
    if like:
        stmt = stmt.where(func.lower(Vacancy.title).like(like) | func.lower(Vacancy.company).like(like))
    rows = db.scalars(stmt.order_by(Vacancy.id).limit(60)).all()
    rows = sorted(rows, key=lambda v: -counts.get(v.id, 0))
    return [
        {"id": v.id, "label": f"{v.title} · {v.company}", "detail": f"{counts.get(v.id, 0)} applicants · {v.status}"}
        for v in rows
    ]


@router.post("/walkthrough/seeker")
def walkthrough_seeker(payload: SeekerWalkthroughRequest, db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    """The top k matched jobs of one seeker, stage by stage."""
    c = db.get(Candidate, payload.candidate_id)
    if c is None or not c.has_cv:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "seeker not found or has no CV")
    jobs = {v.id: v for v in db.scalars(select(Vacancy))}
    return seeker_walkthrough(state, c, jobs, visible_job_ids(db), payload.k, payload.job_id)


@router.post("/walkthrough/company")
def walkthrough_company(payload: CompanyWalkthroughRequest, db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    """The ranked applicants and suggested pool of one job, stage by stage."""
    job = db.get(Vacancy, payload.job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "job not found")
    apps = db.scalars(select(Application).where(Application.vacancy_id == job.id)).all()
    people = {
        c.id: c for c in db.scalars(select(Candidate).where(Candidate.id.in_([a.candidate_id for a in apps if a.candidate_id])))
    }
    return company_walkthrough(
        state, job, list(apps), people, suggestion_pool(db, job.id), payload.k or job.top_k, payload.application_id
    )


@router.get("/walkthrough/duplicates")
def walkthrough_duplicate_groups(threshold: float = Query(default=0.45, ge=0.05, le=1.0), db: Session = Depends(get_db)):
    people = {c.id: c for c in db.scalars(select(Candidate).where(Candidate.cv_text != ""))}
    result = find_duplicates([candidate_record(c) for c in people.values()], threshold=threshold)
    return [
        {
            "signature": ",".join(str(i) for i in sorted(g)),
            "label": " and ".join(people[i].name for i in g),
            "detail": f"{len(g)} CVs · best similarity {_best(result['pairs'], g):.2f}",
        }
        for g in result["groups"]
    ]


def _best(pairs: list[dict], group: list[int]) -> float:
    return max((p["similarity"] for p in pairs if p["a"] in group and p["b"] in group), default=0.0)


@router.post("/walkthrough/duplicates")
def walkthrough_duplicates(payload: DuplicateWalkthroughRequest, db: Session = Depends(get_db)):
    """How one group of similar CVs was found: fingerprints, shared passage, union find."""
    try:
        group = [int(x) for x in payload.signature.split(",")]
    except ValueError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "signature must be candidate ids separated by commas") from err
    people = {c.id: c for c in db.scalars(select(Candidate).where(Candidate.cv_text != ""))}
    if any(i not in people for i in group) or len(group) < 2:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "duplicate group not found")
    result = find_duplicates([candidate_record(c) for c in people.values()], threshold=payload.threshold)
    inside = [p for p in result["pairs"] if p["a"] in group and p["b"] in group]
    best = max(inside, key=lambda p: p["similarity"]) if inside else {"a": group[0], "b": group[1]}
    names = {c.id: c.name for c in people.values()}
    seen: dict[int, int] = {}
    for c in people.values():  # the duplicate check ignores fingerprints shared by too many CVs
        for fp in fingerprints(_WORDS.findall(c.cv_text.lower()), result["window"]):
            seen[fp] = seen.get(fp, 0) + 1
    boilerplate = {fp for fp, n in seen.items() if n > MAX_BUCKET}
    return duplicate_walkthrough(
        people[best["a"]], people[best["b"]], result["pairs"], group, names, result["window"], boilerplate
    )
