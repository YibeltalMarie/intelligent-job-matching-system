"""Company area: profile, job posts, ranked applicants, notes and suggested candidates.

Every job, application and request is checked against the signed in
company. Anything owned by another company answers 404, so ids cannot be probed.
"""

from __future__ import annotations

from collections import Counter

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    COMPANY_FORWARD,
    FINAL_STATUSES,
    REJECTABLE,
    Application,
    ApplicationNote,
    Candidate,
    Company,
    ContactRequest,
    User,
    Vacancy,
)
from ..schemas import CompanyProfileUpdate, ContactCreate, JobCreate, JobUpdate, NoteCreate, StatusChange
from ..security import anonymous_id, company_profile
from ..services.catalog import UnknownSkillError
from ..services.matching import CandidateRecord
from ..services.workflow import audit, company_can_see_candidate, notify, now, refresh_lifecycle, region, suggestion_pool
from ..state import AppState, get_state
from .serializers import applicant_identity, company_out, job_out, job_summary, match_out, seeker_out, skill_refs

router = APIRouter(prefix="/api/company", tags=["company"])


def _user(db: Session, company: Company) -> User:
    return db.get(User, company.user_id)


def _own_job(db: Session, company: Company, job_id: int) -> Vacancy:
    v = db.get(Vacancy, job_id)
    if v is None or v.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "job not found")
    return v


def _own_application(db: Session, company: Company, application_id: int) -> tuple[Application, Vacancy]:
    a = db.get(Application, application_id)
    v = db.get(Vacancy, a.vacancy_id) if a else None
    if a is None or v is None or v.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "application not found")
    return a, v


def next_statuses(current: str) -> list[str]:
    options = []
    if current in COMPANY_FORWARD:
        options.append(COMPANY_FORWARD[current])
    if current in REJECTABLE:
        options.append("rejected")
    return options


# ------------------------------------------------------------------ profile
@router.get("/profile")
def get_profile(company: Company = Depends(company_profile)):
    return company_out(company)


@router.patch("/profile")
def update_profile(payload: CompanyProfileUpdate, company: Company = Depends(company_profile), db: Session = Depends(get_db)):
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(company, key, value)
    if payload.name:
        for v in db.scalars(select(Vacancy).where(Vacancy.company_id == company.id)):
            v.company = payload.name
    db.commit()
    return company_out(company)


@router.get("/overview")
def overview(company: Company = Depends(company_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    refresh_lifecycle(db, state.settings.contact_expiry_days)
    jobs = db.scalars(select(Vacancy).where(Vacancy.company_id == company.id)).all()
    job_ids = [v.id for v in jobs]
    apps = db.scalars(select(Application).where(Application.vacancy_id.in_(job_ids or [-1]))).all()
    by_status = Counter(a.status for a in apps)
    titles = {v.id: v.title for v in jobs}
    recent = sorted(apps, key=lambda a: a.created_at, reverse=True)[:6]
    names = {
        c.id: c for c in db.scalars(select(Candidate).where(Candidate.id.in_([a.candidate_id for a in recent if a.candidate_id])))
    }
    pending_contacts = db.scalar(
        select(func.count(ContactRequest.id)).where(ContactRequest.company_id == company.id, ContactRequest.status == "sent")
    )
    return {
        "company": company_out(company),
        "jobs": Counter(v.status for v in jobs),
        "applications": len(apps),
        "by_status": by_status,
        "awaiting_review": by_status.get("applied", 0),
        "pending_contacts": pending_contacts or 0,
        "recent": [
            {
                "id": a.id,
                "job_id": a.vacancy_id,
                "job": titles.get(a.vacancy_id),
                "status": a.status,
                "created_at": a.created_at,
                **applicant_identity(a, names.get(a.candidate_id)),
            }
            for a in recent
        ],
    }


# --------------------------------------------------------------------- jobs
@router.get("/jobs")
def list_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    refresh_lifecycle(db, state.settings.contact_expiry_days)
    stmt = select(Vacancy).where(Vacancy.company_id == company.id)
    if status_filter:
        stmt = stmt.where(Vacancy.status == status_filter)
    jobs = db.scalars(stmt.order_by(Vacancy.id.desc())).all()
    counts: dict[int, Counter] = {}
    for a in db.scalars(select(Application).where(Application.vacancy_id.in_([v.id for v in jobs] or [-1]))):
        counts.setdefault(a.vacancy_id, Counter())[a.status] += 1
    return [
        {
            **job_out(v, state.taxonomy, company, owner=True),
            "applicants": sum(counts.get(v.id, Counter()).values()),
            "awaiting_review": counts.get(v.id, Counter()).get("applied", 0),
        }
        for v in jobs
    ]


@router.post("/jobs", status_code=status.HTTP_201_CREATED)
def create_job(
    payload: JobCreate,
    publish: bool = Query(default=False),
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    if publish and company.status != "verified":
        raise HTTPException(status.HTTP_409_CONFLICT, "your company must be verified by an admin before publishing jobs")
    try:
        v = state.catalog.create_vacancy(
            db, **payload.model_dump(), company=company.name, company_id=company.id, status="open" if publish else "draft"
        )
    except UnknownSkillError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(err)) from err
    audit(db, _user(db, company), "job_create", f"job:{v.id}", status=v.status)
    db.commit()
    return job_out(v, state.taxonomy, company, owner=True)


@router.get("/jobs/{job_id}")
def get_job(
    job_id: int, company: Company = Depends(company_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    return job_out(_own_job(db, company, job_id), state.taxonomy, company, owner=True)


@router.patch("/jobs/{job_id}")
def update_job(
    job_id: int,
    payload: JobUpdate,
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    v = _own_job(db, company, job_id)
    if v.status == "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "a closed job cannot be edited")
    try:
        state.catalog.update_vacancy(db, v, payload.model_dump(exclude_unset=True))
    except UnknownSkillError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(err)) from err
    return job_out(v, state.taxonomy, company, owner=True)


@router.post("/jobs/{job_id}/publish")
def publish_job(
    job_id: int, company: Company = Depends(company_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    v = _own_job(db, company, job_id)
    if company.status != "verified":
        raise HTTPException(status.HTTP_409_CONFLICT, "your company must be verified by an admin before publishing jobs")
    if v.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, f"only drafts can be published; this job is {v.status}")
    if not v.required_skills:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "add at least one required skill before publishing")
    v.status, v.published_at = "open", now()
    audit(db, _user(db, company), "job_publish", f"job:{v.id}")
    db.commit()
    return job_out(v, state.taxonomy, company, owner=True)


@router.post("/jobs/{job_id}/close")
def close_job(
    job_id: int, company: Company = Depends(company_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    v = _own_job(db, company, job_id)
    if v.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "only open jobs can be closed")
    v.status = "closed"
    audit(db, _user(db, company), "job_close", f"job:{v.id}")
    db.commit()
    return job_out(v, state.taxonomy, company, owner=True)


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(
    job_id: int, company: Company = Depends(company_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    v = _own_job(db, company, job_id)
    if v.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "only drafts can be deleted; close a published job instead")
    state.catalog.delete_vacancy(db, v)


# --------------------------------------------------------------- applicants
@router.get("/jobs/{job_id}/applicants")
def applicants(
    job_id: int,
    k: int | None = Query(default=None, ge=1, le=500, description="Defaults to the job's own k"),
    all: bool = Query(default=False, description="Full ranking with merge sort"),
    include_closed: bool = Query(default=False, description="Include withdrawn and rejected applications"),
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    """Applicants ranked by match score, scored on the CV snapshot each one sent."""
    v = _own_job(db, company, job_id)
    apps = db.scalars(select(Application).where(Application.vacancy_id == v.id)).all()
    counts = Counter(a.status for a in apps)
    if not include_closed:
        apps = [a for a in apps if a.status not in ("withdrawn", "rejected")]
    by_id = {a.id: a for a in apps}
    records = [
        CandidateRecord(id=a.id, name="", text=a.cv_text, skills=list(a.skills or []), years_experience=a.years_experience)
        for a in apps
    ]
    limit = None if all else (k or v.top_k)
    ranked = state.engine.rank_records(records, v.id, k=limit) if records else []
    people = {
        c.id: c for c in db.scalars(select(Candidate).where(Candidate.id.in_([a.candidate_id for a in apps if a.candidate_id])))
    }
    return {
        "job": job_summary(v),
        "k": limit,
        "algorithm": "indirect merge sort (full ranking)" if limit is None else f"binary heap top {limit}",
        "total_applicants": sum(counts.values()),
        "by_status": counts,
        "results": [
            {
                "application_id": m.candidate_id,
                "status": by_id[m.candidate_id].status,
                "applied_at": by_id[m.candidate_id].created_at,
                "years_experience": by_id[m.candidate_id].years_experience,
                **applicant_identity(by_id[m.candidate_id], people.get(by_id[m.candidate_id].candidate_id)),
                "match": match_out(m, state.taxonomy),
            }
            for m in ranked
        ],
    }


@router.get("/applications/{application_id}")
def application_detail(
    application_id: int,
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    a, v = _own_application(db, company, application_id)
    c = db.get(Candidate, a.candidate_id) if a.candidate_id else None
    if a.status == "applied":  # the system marks an application Viewed when the company first opens it
        a.status, a.updated_at = "viewed", now()
        notify(db, c.user_id if c else None, f"{company.name} viewed your application for {v.title}", "/seeker/applications")
        db.commit()
    record = CandidateRecord(id=-a.id, name="", text=a.cv_text, skills=list(a.skills or []), years_experience=a.years_experience)
    m = state.engine.score(record, state.engine.get_vacancy(v.id))
    notes = db.scalars(
        select(ApplicationNote)
        .where(ApplicationNote.application_id == a.id, ApplicationNote.company_id == company.id)
        .order_by(ApplicationNote.id)
    ).all()
    return {
        "id": a.id,
        "status": a.status,
        "next_statuses": next_statuses(a.status),
        "applied_at": a.created_at,
        "updated_at": a.updated_at,
        "cover_note": a.cover_note,
        "job": job_summary(v),
        "applicant": applicant_identity(a, c)
        | ({"phone": c.phone, "years_experience": c.years_experience} if c and not a.anonymized else {}),
        "cv_text": a.cv_text,
        "skills": skill_refs(state.taxonomy, a.skills),
        "years_experience": a.years_experience,
        "match": match_out(m, state.taxonomy),
        "learning_path": skill_refs(state.taxonomy, state.engine.learning_path_for(list(a.skills or []), v.id)),
        "notes": [{"id": n.id, "text": n.text, "created_at": n.created_at} for n in notes],
    }


@router.post("/applications/{application_id}/status")
def change_status(
    application_id: int,
    payload: StatusChange,
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
):
    a, v = _own_application(db, company, application_id)
    if a.status in FINAL_STATUSES or payload.status not in next_statuses(a.status):
        raise HTTPException(status.HTTP_409_CONFLICT, f"cannot move an application from '{a.status}' to '{payload.status}'")
    old, a.status, a.updated_at = a.status, payload.status, now()
    c = db.get(Candidate, a.candidate_id) if a.candidate_id else None
    notify(
        db,
        c.user_id if c else None,
        f"Your application for {v.title} at {company.name} is now {payload.status}",
        "/seeker/applications",
    )
    audit(db, _user(db, company), "application_status", f"application:{a.id}", old=old, new=payload.status)
    db.commit()
    return {"id": a.id, "status": a.status, "next_statuses": next_statuses(a.status)}


@router.post("/applications/{application_id}/notes", status_code=status.HTTP_201_CREATED)
def add_note(
    application_id: int, payload: NoteCreate, company: Company = Depends(company_profile), db: Session = Depends(get_db)
):
    a, _ = _own_application(db, company, application_id)
    n = ApplicationNote(application_id=a.id, company_id=company.id, text=payload.text)
    db.add(n)
    db.commit()
    return {"id": n.id, "text": n.text, "created_at": n.created_at}


# ------------------------------------------------------ suggested candidates
@router.get("/jobs/{job_id}/suggested")
def suggested(
    job_id: int,
    k: int | None = Query(default=None, ge=1, le=100),
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    """Opted in seekers who have not applied, ranked for this job.

    Before contact a card shows only an anonymous id, skills, experience,
    region and score. An accepted contact request reveals the full profile.
    """
    refresh_lifecycle(db, state.settings.contact_expiry_days)
    v = _own_job(db, company, job_id)
    pool = suggestion_pool(db, v.id)
    limit = k or v.top_k
    ranked = state.engine.rank_candidates(v.id, k=limit, allowed=pool) if pool else []
    people = {c.id: c for c in db.scalars(select(Candidate).where(Candidate.id.in_([m.candidate_id for m in ranked])))}
    requests = {
        r.candidate_id: r
        for r in db.scalars(
            select(ContactRequest).where(ContactRequest.company_id == company.id, ContactRequest.vacancy_id == v.id)
        )
    }
    results = []
    for m in ranked:
        c = people[m.candidate_id]
        r = requests.get(c.id)
        card = {
            "anon_id": anonymous_id(company.id, c.id),
            "skills": skill_refs(state.taxonomy, c.skills),
            "years_experience": c.years_experience,
            "region": region(c.location),
            "match": match_out(m, state.taxonomy),
            "contact": {"id": r.id, "status": r.status, "invited": r.invited} if r else None,
        }
        if r is not None and r.status == "accepted":
            card["profile"] = {"candidate_id": c.id, "name": c.name, "headline": c.headline, "email": c.email}
        results.append(card)
    return {
        "job": job_summary(v),
        "k": limit,
        "pool": len(pool),
        "algorithm": f"hash index prefilter, binary heap top {limit}",
        "results": results,
    }


@router.post("/jobs/{job_id}/contact", status_code=status.HTTP_201_CREATED)
def send_contact(
    job_id: int,
    payload: ContactCreate,
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
):
    v = _own_job(db, company, job_id)
    if company.status != "verified":
        raise HTTPException(status.HTTP_409_CONFLICT, "your company must be verified before contacting candidates")
    target = next((cid for cid in suggestion_pool(db, v.id) if anonymous_id(company.id, cid) == payload.anon_id), None)
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "this candidate is not in the suggested pool for the job")
    exists = db.scalar(
        select(ContactRequest.id).where(
            ContactRequest.company_id == company.id, ContactRequest.candidate_id == target, ContactRequest.vacancy_id == v.id
        )
    )
    if exists:
        raise HTTPException(status.HTTP_409_CONFLICT, "you already contacted this candidate for this job")
    r = ContactRequest(company_id=company.id, candidate_id=target, vacancy_id=v.id, message=payload.message)
    db.add(r)
    c = db.get(Candidate, target)
    notify(db, c.user_id, f"{company.name} would like to contact you about {v.title}", "/seeker/requests")
    db.commit()
    return {"id": r.id, "status": r.status}


@router.get("/contact-requests")
def contact_requests(
    company: Company = Depends(company_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    refresh_lifecycle(db, state.settings.contact_expiry_days)
    rows = db.execute(
        select(ContactRequest, Vacancy, Candidate)
        .join(Vacancy, Vacancy.id == ContactRequest.vacancy_id)
        .join(Candidate, Candidate.id == ContactRequest.candidate_id)
        .where(ContactRequest.company_id == company.id)
        .order_by(ContactRequest.id.desc())
    ).all()
    out = []
    for r, v, c in rows:
        item = {
            "id": r.id,
            "job": job_summary(v),
            "anon_id": anonymous_id(company.id, c.id),
            "message": r.message,
            "status": r.status,
            "invited": r.invited,
            "created_at": r.created_at,
            "responded_at": r.responded_at,
        }
        if r.status == "accepted":
            item["profile"] = {"candidate_id": c.id, "name": c.name, "headline": c.headline, "email": c.email}
        out.append(item)
    return out


@router.post("/contact-requests/{request_id}/invite")
def invite_to_apply(request_id: int, company: Company = Depends(company_profile), db: Session = Depends(get_db)):
    r = db.get(ContactRequest, request_id)
    if r is None or r.company_id != company.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "contact request not found")
    if r.status != "accepted":
        raise HTTPException(status.HTTP_409_CONFLICT, "the candidate has not accepted contact yet")
    v = db.get(Vacancy, r.vacancy_id)
    c = db.get(Candidate, r.candidate_id)
    r.invited = True
    notify(db, c.user_id, f"{company.name} invites you to apply for {v.title}", f"/seeker/jobs/{v.id}")
    db.commit()
    return {"id": r.id, "invited": True}


@router.get("/candidates/{candidate_id}")
def candidate_profile(
    candidate_id: int,
    company: Company = Depends(company_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    """Full profile of a seeker who applied to this company or accepted its contact request."""
    c = db.get(Candidate, candidate_id)
    if c is None or not company_can_see_candidate(db, company.id, candidate_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "candidate not found")
    return seeker_out(c, state.taxonomy, with_cv=True)
