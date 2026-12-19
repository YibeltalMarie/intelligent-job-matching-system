"""Shared rules for the three roles: audit log, in app notifications, job
closing dates, contact request expiry and the visibility checks."""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import Application, AuditLog, Candidate, Company, ContactRequest, Notification, User, Vacancy


def now() -> datetime:
    return datetime.now(UTC)


def audit(db: Session, actor: User | None, action: str, target: str | None = None, **detail) -> None:
    db.add(
        AuditLog(
            actor_id=actor.id if actor else None,
            actor_email=actor.email if actor else None,
            action=action,
            target=target,
            detail=detail,
        )
    )


def notify(db: Session, user_id: int | None, text: str, link: str | None = None) -> None:
    if user_id is not None:
        db.add(Notification(user_id=user_id, text=text[:300], link=link))


def refresh_lifecycle(db: Session, contact_expiry_days: int = 14) -> None:
    """Close jobs past their closing date and expire old contact requests.

    Runs lazily at the start of requests that list jobs or requests, so no
    background scheduler is needed.
    """
    today = date.today()
    db.execute(
        update(Vacancy)
        .where(Vacancy.status == "open", Vacancy.closing_date.is_not(None), Vacancy.closing_date < today)
        .values(status="closed")
    )
    cutoff = now() - timedelta(days=contact_expiry_days)
    db.execute(
        update(ContactRequest).where(ContactRequest.status == "sent", ContactRequest.created_at < cutoff).values(status="expired")
    )
    db.commit()


def visible_job_ids(db: Session) -> set[int]:
    """Open jobs of verified companies whose accounts are active: what seekers can match against."""
    rows = db.execute(
        select(Vacancy.id)
        .join(Company, Company.id == Vacancy.company_id)
        .join(User, User.id == Company.user_id)
        .where(Vacancy.status == "open", Company.status == "verified", User.suspended.is_(False))
    )
    return {r[0] for r in rows}


def suggestion_pool(db: Session, vacancy_id: int) -> set[int]:
    """Opted in seekers with a CV and an active account who have not applied to the job."""
    applied = select(Application.candidate_id).where(Application.vacancy_id == vacancy_id, Application.candidate_id.is_not(None))
    rows = db.execute(
        select(Candidate.id)
        .join(User, User.id == Candidate.user_id)
        .where(
            Candidate.open_to_offers.is_(True),
            Candidate.cv_text != "",
            User.suspended.is_(False),
            Candidate.id.not_in(applied),
        )
    )
    return {r[0] for r in rows}


def company_can_see_candidate(db: Session, company_id: int, candidate_id: int) -> bool:
    """A company sees a full profile after the seeker applied to one of its
    jobs or accepted one of its contact requests."""
    applied = db.scalar(
        select(Application.id)
        .join(Vacancy, Vacancy.id == Application.vacancy_id)
        .where(Application.candidate_id == candidate_id, Vacancy.company_id == company_id)
        .limit(1)
    )
    if applied:
        return True
    accepted = db.scalar(
        select(ContactRequest.id)
        .where(
            ContactRequest.candidate_id == candidate_id,
            ContactRequest.company_id == company_id,
            ContactRequest.status == "accepted",
        )
        .limit(1)
    )
    return bool(accepted)


def region(location: str | None) -> str | None:
    """The coarse location shown on anonymous cards: the last part of 'City, Region'."""
    if not location:
        return None
    parts = [p.strip() for p in location.split(",") if p.strip()]
    return parts[-1] if parts else None
