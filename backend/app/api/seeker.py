"""Job seeker area: profile, CV, matched jobs, applications and contact requests.

Every query here is scoped to the signed in seeker's own Candidate row, so a
seeker can never read another seeker's data.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import WITHDRAWABLE, Application, Candidate, Company, ContactRequest, CvVersion, User, Vacancy
from ..schemas import ApplyRequest, EmploymentType, SeekerProfileUpdate, SkillsUpdate
from ..security import seeker_profile
from ..services.catalog import UnknownSkillError, candidate_record
from ..services.documents import UnsupportedDocument, extract_text
from ..services.workflow import audit, notify, now, refresh_lifecycle, visible_job_ids
from ..state import AppState, get_state
from .serializers import application_for_seeker, contact_for_seeker, job_out, match_out, seeker_out, skill_refs

router = APIRouter(prefix="/api/seeker", tags=["job seeker"])


def _company_user(db: Session, v: Vacancy) -> tuple[Company | None, User | None]:
    company = db.get(Company, v.company_id) if v.company_id else None
    user = db.get(User, company.user_id) if company else None
    return company, user


# ------------------------------------------------------------------ profile
@router.get("/profile")
def get_profile(me: Candidate = Depends(seeker_profile), state: AppState = Depends(get_state)):
    return seeker_out(me, state.taxonomy, with_cv=True)


@router.patch("/profile")
def update_profile(
    payload: SeekerProfileUpdate,
    me: Candidate = Depends(seeker_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    for key, value in payload.model_dump(exclude_unset=True).items():
        if value is not None:
            setattr(me, key, value)
    db.commit()
    db.refresh(me)
    state.catalog.refresh_candidate(me)
    return seeker_out(me, state.taxonomy, with_cv=True)


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(me: Candidate = Depends(seeker_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    """Remove the profile and CV. Applications stay with companies, anonymous."""
    for a in db.scalars(select(Application).where(Application.candidate_id == me.id)):
        a.anonymized = True
        a.candidate_id = None
        a.cv_text = ""
        a.cover_note = None
    user = db.get(User, me.user_id)
    audit(db, user, "delete_account", f"user:{me.user_id}")
    db.flush()
    cid = me.id
    db.delete(me)
    if user is not None:
        db.delete(user)
    db.commit()
    state.engine.remove_candidate(cid)


# ----------------------------------------------------------------------- CV
@router.post("/cv")
async def upload_cv(
    file: UploadFile = File(...),
    me: Candidate = Depends(seeker_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    data = await file.read()
    if len(data) > state.settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "the file is larger than 5 MB")
    try:
        text = extract_text(file.filename or "cv.txt", data)
    except UnsupportedDocument as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(err)) from err
    corrections = state.catalog.set_cv(db, me, text, file.filename)
    return {"profile": seeker_out(me, state.taxonomy, with_cv=True), "corrections": corrections}


@router.get("/cv")
def get_cv(me: Candidate = Depends(seeker_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    history = db.scalars(select(CvVersion).where(CvVersion.candidate_id == me.id).order_by(CvVersion.id.desc())).all()
    return {
        "filename": me.cv_filename,
        "updated_at": me.cv_updated_at,
        "cv_text": me.cv_text,
        "skills": skill_refs(state.taxonomy, me.skills),
        "years_experience": me.years_experience,
        "history": [
            {"id": h.id, "filename": h.filename, "created_at": h.created_at, "skills": skill_refs(state.taxonomy, h.skills)}
            for h in history
        ],
    }


@router.put("/cv/skills")
def update_skills(
    payload: SkillsUpdate,
    me: Candidate = Depends(seeker_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    try:
        state.catalog.set_skills(db, me, payload.skills)
    except UnknownSkillError as err:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(err)) from err
    return {"skills": skill_refs(state.taxonomy, me.skills)}


# ------------------------------------------------------------------ matches
@router.get("/matches")
def matches(
    k: int = Query(default=10, ge=1, le=50),
    location: str | None = Query(default=None, max_length=120),
    remote: bool | None = None,
    employment_type: EmploymentType | None = None,
    me: Candidate = Depends(seeker_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    """Top k open jobs for the seeker's active CV (binary heap top k over the filtered pool)."""
    if not me.has_cv:
        raise HTTPException(status.HTTP_409_CONFLICT, "upload your CV first to see matched jobs")
    refresh_lifecycle(db, state.settings.contact_expiry_days)
    allowed = visible_job_ids(db)
    if allowed and (location or remote is not None or employment_type):
        rows = db.scalars(select(Vacancy).where(Vacancy.id.in_(allowed))).all()
        loc = (location or "").strip().lower()
        allowed = {
            v.id
            for v in rows
            if (not loc or loc in (v.location or "").lower() or (v.remote and "remote" in loc))
            and (remote is None or v.remote == remote)
            and (employment_type is None or v.employment_type == employment_type)
        }
    results = state.engine.rank_vacancies(me.id, k=k, allowed=allowed) if allowed else []
    jobs = {v.id: v for v in db.scalars(select(Vacancy).where(Vacancy.id.in_([m.vacancy_id for m in results])))}
    applied = {a.vacancy_id: a.status for a in db.scalars(select(Application).where(Application.candidate_id == me.id))}
    return {
        "algorithm": f"binary heap top {k}",
        "pool": len(allowed),
        "results": [
            {
                "job": job_out(jobs[m.vacancy_id], state.taxonomy),
                "match": match_out(m, state.taxonomy),
                "application_status": applied.get(m.vacancy_id),
            }
            for m in results
            if m.vacancy_id in jobs
        ],
    }


def _visible_job(db: Session, me: Candidate, job_id: int) -> tuple[Vacancy, Application | None]:
    v = db.get(Vacancy, job_id)
    application = db.scalar(select(Application).where(Application.candidate_id == me.id, Application.vacancy_id == job_id))
    if v is None or (application is None and job_id not in visible_job_ids(db)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "job not found")
    return v, application


@router.get("/jobs/{job_id}")
def job_detail(
    job_id: int, me: Candidate = Depends(seeker_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    refresh_lifecycle(db, state.settings.contact_expiry_days)
    v, application = _visible_job(db, me, job_id)
    company, _ = _company_user(db, v)
    match = path = None
    if me.has_cv:
        m = state.engine.score(candidate_record(me), state.engine.get_vacancy(v.id))
        match = match_out(m, state.taxonomy)
        path = skill_refs(state.taxonomy, state.engine.learning_path_for(list(me.skills), v.id))
    return {
        "job": job_out(v, state.taxonomy, company),
        "match": match,
        "learning_path": path,
        "application": application_for_seeker(application, v) if application else None,
        "can_apply": application is None and v.status == "open" and me.has_cv,
    }


# ------------------------------------------------------------- applications
@router.post("/jobs/{job_id}/apply", status_code=status.HTTP_201_CREATED)
def apply(
    job_id: int,
    payload: ApplyRequest,
    me: Candidate = Depends(seeker_profile),
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
):
    refresh_lifecycle(db, state.settings.contact_expiry_days)
    v, existing = _visible_job(db, me, job_id)
    if existing is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "you already applied to this job")
    if v.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "this job is closed")
    if not me.has_cv:
        raise HTTPException(status.HTTP_409_CONFLICT, "upload your CV before applying")
    a = Application(
        candidate_id=me.id,
        vacancy_id=v.id,
        cv_text=me.cv_text,
        skills=list(me.skills or []),
        years_experience=me.years_experience,
        cover_note=payload.cover_note,
    )
    db.add(a)
    _, company_user = _company_user(db, v)
    notify(
        db, company_user.id if company_user else None, f"New application from {me.name} for {v.title}", f"/company/jobs/{v.id}"
    )
    db.commit()
    db.refresh(a)
    return application_for_seeker(a, v)


@router.get("/applications")
def my_applications(me: Candidate = Depends(seeker_profile), db: Session = Depends(get_db)):
    rows = db.execute(
        select(Application, Vacancy)
        .join(Vacancy, Vacancy.id == Application.vacancy_id)
        .where(Application.candidate_id == me.id)
        .order_by(Application.updated_at.desc())
    ).all()
    return [application_for_seeker(a, v) for a, v in rows]


@router.post("/applications/{application_id}/withdraw")
def withdraw(application_id: int, me: Candidate = Depends(seeker_profile), db: Session = Depends(get_db)):
    a = db.get(Application, application_id)
    if a is None or a.candidate_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "application not found")
    if a.status not in WITHDRAWABLE:
        raise HTTPException(status.HTTP_409_CONFLICT, f"an application in status '{a.status}' cannot be withdrawn")
    v = db.get(Vacancy, a.vacancy_id)
    _, company_user = _company_user(db, v)
    if company_user is not None and company_user.suspended:
        raise HTTPException(status.HTTP_409_CONFLICT, "this company's account is suspended; the application is read only")
    a.status = "withdrawn"
    a.updated_at = now()
    notify(db, company_user.id if company_user else None, f"{me.name} withdrew from {v.title}", f"/company/jobs/{v.id}")
    db.commit()
    return application_for_seeker(a, v)


# --------------------------------------------------------- contact requests
@router.get("/contact-requests")
def contact_requests(
    me: Candidate = Depends(seeker_profile), db: Session = Depends(get_db), state: AppState = Depends(get_state)
):
    refresh_lifecycle(db, state.settings.contact_expiry_days)
    rows = db.execute(
        select(ContactRequest, Company, Vacancy)
        .join(Company, Company.id == ContactRequest.company_id)
        .join(Vacancy, Vacancy.id == ContactRequest.vacancy_id)
        .where(ContactRequest.candidate_id == me.id)
        .order_by(ContactRequest.id.desc())
    ).all()
    return [contact_for_seeker(r, c, v) for r, c, v in rows]


def _respond(request_id: int, accept: bool, me: Candidate, db: Session) -> dict:
    r = db.get(ContactRequest, request_id)
    if r is None or r.candidate_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "contact request not found")
    if r.status != "sent":
        raise HTTPException(status.HTTP_409_CONFLICT, f"this request is already {r.status}")
    r.status = "accepted" if accept else "declined"
    r.responded_at = now()
    company = db.get(Company, r.company_id)
    v = db.get(Vacancy, r.vacancy_id)
    word = "accepted" if accept else "declined"
    notify(
        db,
        company.user_id,
        f"A suggested candidate {word} your contact request for {v.title}",
        f"/company/jobs/{v.id}?tab=suggested",
    )
    db.commit()
    return contact_for_seeker(r, company, v)


@router.post("/contact-requests/{request_id}/accept")
def accept_contact(request_id: int, me: Candidate = Depends(seeker_profile), db: Session = Depends(get_db)):
    return _respond(request_id, True, me, db)


@router.post("/contact-requests/{request_id}/decline")
def decline_contact(request_id: int, me: Candidate = Depends(seeker_profile), db: Session = Depends(get_db)):
    return _respond(request_id, False, me, db)
