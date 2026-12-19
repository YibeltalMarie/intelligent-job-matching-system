"""Admin area: verification, suspension, read only views of all data,
duplicate CVs, the skill taxonomy, demo data and the audit log."""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..lab.walkthrough import cycle_check
from ..models import Application, AuditLog, Candidate, Company, DuplicateDismissal, TaxonomyChange, User, Vacancy
from ..schemas import CycleCheckRequest, SeedRequest, TaxonomyEdit
from ..security import require_admin
from ..services.catalog import candidate_record
from ..services.duplicates import find_duplicates
from ..services.seeding import seed
from ..services.taxonomy_admin import TaxonomyEditError, apply_change, validate
from ..services.workflow import audit, notify
from ..state import AppState, get_state
from .serializers import company_out, job_out, seeker_out, user_out

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


def _names(db: Session, users: list[User]) -> dict[int, str]:
    ids = [u.id for u in users]
    names = {c.user_id: c.name for c in db.scalars(select(Candidate).where(Candidate.user_id.in_(ids)))}
    names.update({c.user_id: c.name for c in db.scalars(select(Company).where(Company.user_id.in_(ids)))})
    return names


@router.get("/overview")
def overview(db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    roles = Counter(r for (r,) in db.execute(select(User.role)))
    recent = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(8)).all()
    return {
        "users": roles,
        "suspended": db.scalar(select(func.count(User.id)).where(User.suspended.is_(True))) or 0,
        "companies": Counter(s for (s,) in db.execute(select(Company.status))),
        "jobs": Counter(s for (s,) in db.execute(select(Vacancy.status))),
        "applications": Counter(s for (s,) in db.execute(select(Application.status))),
        "seekers_with_cv": db.scalar(select(func.count(Candidate.id)).where(Candidate.cv_text != "")) or 0,
        "open_to_offers": db.scalar(select(func.count(Candidate.id)).where(Candidate.open_to_offers.is_(True))) or 0,
        "skills": len(state.taxonomy.skills),
        "related_edges": state.taxonomy.related.edge_count(),
        "prerequisite_edges": state.taxonomy.prerequisites.edge_count(),
        "semantic_backend": state.engine.semantic_backend,
        "recent_activity": [_audit_out(a) for a in recent],
    }


# ---------------------------------------------------------------- companies
@router.get("/companies")
def companies(status_filter: str | None = Query(default=None, alias="status"), db: Session = Depends(get_db)):
    stmt = select(Company, User).join(User, User.id == Company.user_id)
    if status_filter:
        stmt = stmt.where(Company.status == status_filter)
    jobs = Counter(cid for (cid,) in db.execute(select(Vacancy.company_id)))
    return [
        {**company_out(c), "email": u.email, "suspended": u.suspended, "user_id": u.id, "jobs": jobs.get(c.id, 0)}
        for c, u in db.execute(stmt.order_by(Company.status.desc(), Company.id)).all()
    ]


def _set_company_status(company_id: int, new: str, admin: User, db: Session) -> dict:
    c = db.get(Company, company_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "company not found")
    c.status = new
    word = "verified. You can now publish jobs" if new == "verified" else "not verified. Contact the administrator for details"
    notify(db, c.user_id, f"Your company was {word}.", "/company")
    audit(db, admin, f"company_{new}", f"company:{c.id}", name=c.name)
    db.commit()
    return company_out(c)


@router.post("/companies/{company_id}/verify")
def verify_company(company_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _set_company_status(company_id, "verified", admin, db)


@router.post("/companies/{company_id}/reject")
def reject_company(company_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return _set_company_status(company_id, "rejected", admin, db)


# -------------------------------------------------------------------- users
@router.get("/users")
def users(
    role: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    suspended: bool | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    stmt = select(User)
    if role:
        stmt = stmt.where(User.role == role)
    if suspended is not None:
        stmt = stmt.where(User.suspended.is_(suspended))
    if q:
        like = f"%{q.lower()}%"
        named = select(Candidate.user_id).where(func.lower(Candidate.name).like(like))
        companies_named = select(Company.user_id).where(func.lower(Company.name).like(like))
        stmt = stmt.where(or_(func.lower(User.email).like(like), User.id.in_(named), User.id.in_(companies_named)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(User.id.desc()).offset(offset).limit(limit)).all()
    names = _names(db, list(rows))
    seekers = dict(db.execute(select(Candidate.user_id, Candidate.id).where(Candidate.user_id.in_([u.id for u in rows]))).all())
    return {
        "total": total,
        "items": [
            {
                **user_out(u),
                "name": names.get(u.id, "Administrator" if u.role == "admin" else u.email),
                "candidate_id": seekers.get(u.id),
            }
            for u in rows
        ],
    }


def _set_suspended(user_id: int, value: bool, admin: User, db: Session, state: AppState) -> dict:
    u = db.get(User, user_id)
    if u is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "user not found")
    if u.role == "admin":
        raise HTTPException(status.HTTP_409_CONFLICT, "admin accounts cannot be suspended")
    u.suspended = value
    audit(db, admin, "user_suspend" if value else "user_restore", f"user:{u.id}", email=u.email)
    db.commit()
    return user_out(u)


@router.post("/users/{user_id}/suspend")
def suspend(
    user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    return _set_suspended(user_id, True, admin, db, state)


@router.post("/users/{user_id}/restore")
def restore(
    user_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    return _set_suspended(user_id, False, admin, db, state)


@router.get("/seekers/{candidate_id}")
def seeker(candidate_id: int, db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    c = db.get(Candidate, candidate_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "seeker not found")
    apps = db.execute(
        select(Application, Vacancy).join(Vacancy, Vacancy.id == Application.vacancy_id).where(Application.candidate_id == c.id)
    ).all()
    return {
        **seeker_out(c, state.taxonomy, with_cv=True),
        "user_id": c.user_id,
        "applications": [{"id": a.id, "status": a.status, "job_id": v.id, "job": v.title, "company": v.company} for a, v in apps],
    }


# ------------------------------------------------------------- jobs and apps
@router.get("/jobs")
def jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, max_length=100),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    stmt = select(Vacancy)
    if status_filter:
        stmt = stmt.where(Vacancy.status == status_filter)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(func.lower(Vacancy.title).like(like) | func.lower(Vacancy.company).like(like))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Vacancy.id.desc()).offset(offset).limit(limit)).all()
    counts = Counter(
        vid
        for (vid,) in db.execute(select(Application.vacancy_id).where(Application.vacancy_id.in_([v.id for v in rows] or [-1])))
    )
    return {
        "total": total,
        "items": [{**job_out(v, state.taxonomy, owner=True), "applicants": counts.get(v.id, 0)} for v in rows],
    }


@router.get("/applications")
def applications(
    status_filter: str | None = Query(default=None, alias="status"),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Application, Vacancy, Candidate)
        .join(Vacancy, Vacancy.id == Application.vacancy_id)
        .outerjoin(Candidate, Candidate.id == Application.candidate_id)
    )
    if status_filter:
        stmt = stmt.where(Application.status == status_filter)
    total = (
        db.scalar(
            select(func.count(Application.id)).where(Application.status == status_filter)
            if status_filter
            else select(func.count(Application.id))
        )
        or 0
    )
    rows = db.execute(stmt.order_by(Application.id.desc()).offset(offset).limit(limit)).all()
    return {
        "total": total,
        "items": [
            {
                "id": a.id,
                "status": a.status,
                "created_at": a.created_at,
                "job_id": v.id,
                "job": v.title,
                "company": v.company,
                "candidate_id": c.id if c else None,
                "candidate": c.name if c else "Deleted account",
            }
            for a, v, c in rows
        ],
    }


# --------------------------------------------------------------- duplicates
@router.get("/duplicates")
def duplicates(threshold: float = Query(default=0.45, ge=0.05, le=1.0), db: Session = Depends(get_db)):
    """Near duplicate CVs: Rabin-Karp fingerprints, union find groups, suffix array shared passage."""
    people = {c.id: c for c in db.scalars(select(Candidate).where(Candidate.cv_text != ""))}
    result = find_duplicates([candidate_record(c) for c in people.values()], threshold=threshold)
    dismissed = set(db.scalars(select(DuplicateDismissal.signature)))
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_([c.user_id for c in people.values() if c.user_id])))}
    groups = []
    for g in result["groups"]:
        signature = ",".join(str(i) for i in sorted(g))
        if signature in dismissed:
            continue
        members = []
        for cid in g:
            c = people[cid]
            u = users.get(c.user_id)
            members.append(
                {
                    "candidate_id": cid,
                    "name": c.name,
                    "email": c.email,
                    "user_id": c.user_id,
                    "suspended": bool(u and u.suspended),
                    "created_at": c.created_at,
                }
            )
        groups.append(
            {"signature": signature, "members": members, "pairs": [p for p in result["pairs"] if p["a"] in g and p["b"] in g]}
        )
    return {"threshold": threshold, "window": result["window"], "groups": groups, "dismissed": len(dismissed)}


@router.post("/duplicates/dismiss", status_code=status.HTTP_201_CREATED)
def dismiss_duplicates(payload: dict, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    signature = str(payload.get("signature", ""))
    if not signature or not all(p.isdigit() for p in signature.split(",")):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "signature must be a comma separated list of candidate ids")
    if not db.scalar(select(DuplicateDismissal.id).where(DuplicateDismissal.signature == signature)):
        db.add(DuplicateDismissal(signature=signature, actor_id=admin.id))
        audit(db, admin, "duplicates_dismiss", None, signature=signature)
        db.commit()
    return {"signature": signature}


# ----------------------------------------------------------------- taxonomy
@router.get("/taxonomy")
def taxonomy(db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    changes = db.scalars(select(TaxonomyChange).order_by(TaxonomyChange.id.desc()).limit(50)).all()
    return {
        **state.taxonomy.to_dict(),
        "changes": [{"id": c.id, "op": c.op, "payload": c.payload, "created_at": c.created_at} for c in changes],
    }


@router.post("/taxonomy", status_code=status.HTTP_201_CREATED)
def edit_taxonomy(
    payload: TaxonomyEdit,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    """Apply one edit. The whole taxonomy is rebuilt and validated first:
    alias groups must stay disjoint and prerequisites must stay acyclic."""
    try:
        data = apply_change(state.taxonomy_data, payload.op, payload.payload)
        validate(data)
    except TaxonomyEditError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(err)) from err
    db.add(TaxonomyChange(op=payload.op, payload=payload.payload, actor_id=admin.id))
    audit(db, admin, "taxonomy_edit", payload.op, **payload.payload)
    db.commit()
    state.rebuild(data, db)
    return {
        "skills": len(state.taxonomy.skills),
        "related_edges": state.taxonomy.related.edge_count(),
        "prerequisite_edges": state.taxonomy.prerequisites.edge_count(),
    }


@router.post("/taxonomy/cycle-check")
def taxonomy_cycle_check(payload: CycleCheckRequest, state: AppState = Depends(get_state)):
    """Trace the DFS that decides whether a new prerequisite would create a cycle."""
    tax = state.taxonomy
    for sid in (payload.before, payload.after):
        if sid not in tax.skills:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"unknown skill '{sid}'")
    if payload.before == payload.after:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "a skill cannot be its own prerequisite")
    return cycle_check(tax, payload.before, payload.after)


# ------------------------------------------------------------- seed and log
@router.post("/seed")
def seed_data(
    payload: SeedRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    summary = seed(db, state, candidates=payload.candidates, vacancies=payload.vacancies, reset=payload.reset, actor=admin)
    state.catalog.load_engine(db)
    return summary


def _audit_out(a: AuditLog) -> dict:
    return {
        "id": a.id,
        "actor": a.actor_email,
        "action": a.action,
        "target": a.target,
        "detail": a.detail,
        "created_at": a.created_at,
    }


@router.get("/audit")
def audit_log(
    action: str | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    stmt = select(AuditLog)
    if action:
        stmt = stmt.where(AuditLog.action == action)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(AuditLog.id.desc()).offset(offset).limit(limit)).all()
    return {"total": total, "items": [_audit_out(a) for a in rows]}
