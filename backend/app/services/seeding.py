"""Demo data: companies with jobs, job seekers with CVs, applications and
contact requests. Used by ``scripts/seed_data.py`` and the admin Seed button.

Every demo account shares one password (``demo12345`` by default). Three
fixed logins make the demo easy to follow:

    seeker@demo.local   a backend developer with a full CV
    company@demo.local  a verified company with open jobs and applicants
    pending@demo.local  a company still waiting for verification
"""

from __future__ import annotations

import random
import re
from datetime import date, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..config import Settings
from ..models import (
    Application,
    ApplicationNote,
    Candidate,
    Company,
    ContactRequest,
    CvVersion,
    DuplicateDismissal,
    Notification,
    User,
    Vacancy,
)
from ..security import hash_password
from .synthetic import COMPANIES, Generator
from .workflow import audit, now

DEMO_SEEKER_CV = """Hana Tesfaye
Backend Developer | Addis Ababa

SUMMARY
Backend developer with 4 years of experience building REST APIs with Python, Flask and Django.

EXPERIENCE
Backend Developer, Abay Software (4 yrs)
- Built REST API services in Python with Flask and PostgreSQL.
- Containerised services with Docker and deployed them on AWS.
- Wrote unit tests with pytest and set up CI with GitHub Actions.

SKILLS
Python, Flask, Django, PostgreSQL, SQL, Docker, AWS, Git, Linux, Javscript

EDUCATION
B.Sc. in Software Engineering, Adama Science and Technology University
"""


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", text.lower())


def ensure_admin(db: Session, settings: Settings) -> User:
    admin = db.scalar(select(User).where(User.role == "admin").order_by(User.id))
    if admin is None:
        admin = User(email=settings.admin_email.lower(), password_hash=hash_password(settings.admin_password), role="admin")
        db.add(admin)
        db.commit()
    return admin


def reset_data(db: Session) -> None:
    """Remove every record except admin accounts, the audit log and taxonomy edits."""
    for model in (
        ApplicationNote,
        ContactRequest,
        Application,
        Notification,
        CvVersion,
        DuplicateDismissal,
        Vacancy,
        Candidate,
        Company,
    ):
        db.execute(delete(model))
    db.execute(delete(User).where(User.role != "admin"))
    db.commit()


def seed(
    db: Session,
    state,
    *,
    candidates: int = 200,
    vacancies: int = 30,
    duplicates: int = 5,
    seed: int = 42,
    reset: bool = True,
    password: str = "demo12345",
    actor: User | None = None,
) -> dict:
    rng = random.Random(seed)
    gen = Generator(state.taxonomy, seed=seed)
    ensure_admin(db, state.settings)
    if reset:
        reset_data(db)
    shared_hash = hash_password(password, rounds=10)  # one hash for every demo account keeps seeding fast
    taken = set(db.scalars(select(User.email)))

    def new_user(email: str, role: str) -> User:
        base, n = email.lower(), 1
        while email.lower() in taken:
            n += 1
            local, _, domain = base.partition("@")
            email = f"{local}{n}@{domain}"
        taken.add(email.lower())
        u = User(email=email.lower(), password_hash=shared_hash, role=role)
        db.add(u)
        db.flush()
        return u

    # ----------------------------------------------------------- companies
    companies: dict[str, Company] = {}
    for i, name in enumerate(COMPANIES):
        email = "company@demo.local" if i == 0 else f"hr@{_slug(name)}.example"
        u = new_user(email, "company")
        co = Company(
            user_id=u.id,
            name=name,
            website=f"https://{_slug(name)}.example",
            location=rng.choice(["Addis Ababa", "Adama", "Bahir Dar"]),
            status="verified",
        )
        db.add(co)
        db.flush()
        companies[name] = co
    pending_user = new_user("pending@demo.local", "company")
    db.add(
        Company(user_id=pending_user.id, name="Awaiting Verification Ltd", website="https://awaiting.example", status="pending")
    )

    # ------------------------------------------------------------- seekers
    demo_user = new_user("seeker@demo.local", "seeker")
    state.catalog.create_candidate(
        db,
        name="Hana Tesfaye",
        cv_text=DEMO_SEEKER_CV,
        user_id=demo_user.id,
        email=demo_user.email,
        location="Addis Ababa",
        headline="Backend Developer",
        open_to_offers=True,
        cv_filename="hana_tesfaye_cv.txt",
        source="synthetic",
        meta={"role": "backend"},
        commit=False,
    )
    made = []
    for _ in range(candidates):
        c = gen.candidate()
        made.append(c)
        u = new_user(c.email, "seeker")
        state.catalog.create_candidate(
            db,
            name=c.name,
            cv_text=c.cv_text,
            user_id=u.id,
            email=u.email,
            location=c.location,
            headline=c.headline,
            open_to_offers=rng.random() < 0.55,
            remote_ok=rng.random() < 0.7,
            cv_filename=f"{_slug(c.name)}_cv.pdf",
            source="synthetic",
            meta={"role": c.role},
            commit=False,
        )
    for original in rng.sample(made, k=min(duplicates, len(made))):
        d = gen.near_duplicate(original)
        u = new_user(d.email, "seeker")
        state.catalog.create_candidate(
            db,
            name=d.name,
            cv_text=d.cv_text,
            user_id=u.id,
            email=u.email,
            location=d.location,
            headline=d.headline,
            open_to_offers=True,
            cv_filename=f"{_slug(d.name)}_cv.pdf",
            source="synthetic",
            meta={"role": d.role, "near_duplicate": True},
            commit=False,
        )

    # ---------------------------------------------------------------- jobs
    today = date.today()
    first = companies[COMPANIES[0]]
    for i in range(vacancies):
        v = gen.vacancy()
        co = first if i < 4 else companies.get(v.company, first)
        roll = rng.random()
        status = "draft" if roll < 0.08 else "closed" if roll < 0.16 else "open"
        if i < 3:
            status = "open"  # the demo company always has open jobs
        found = state.extractor.extract(v.description).skills
        state.catalog.create_vacancy(
            db,
            title=v.title,
            description=v.description.replace(v.company, co.name),
            required_skills=list(v.required_skills),
            preferred_skills=[s for s in found if s not in v.required_skills],
            company=co.name,
            company_id=co.id,
            location=v.location,
            remote=v.location == "Remote" or rng.random() < 0.2,
            employment_type=rng.choice(["full_time", "full_time", "full_time", "contract", "part_time", "internship"]),
            min_years=v.min_years,
            openings=v.openings,
            top_k=10,
            closing_date=today + timedelta(days=rng.randint(10, 60))
            if status != "closed"
            else today - timedelta(days=rng.randint(1, 20)),
            status=status,
            source="synthetic",
            meta={"role": v.role},
            commit=False,
        )
    db.commit()
    state.catalog.load_engine(db)

    # -------------------------------------------------------- applications
    flow = ["applied", "applied", "viewed", "shortlisted", "interview", "offered", "rejected"]
    jobs = db.scalars(select(Vacancy).where(Vacancy.status != "draft")).all()
    people = {c.id: c for c in db.scalars(select(Candidate))}
    demo = db.scalar(select(Candidate).where(Candidate.user_id == demo_user.id))
    applications = 0
    for v in jobs:
        top = state.engine.rank_candidates(v.id, k=24)
        for m in top:
            c = people[m.candidate_id]
            if c.id == demo.id or rng.random() > 0.45:
                continue
            status = rng.choice(flow) if v.status == "open" else rng.choice(["rejected", "offered", "hired", "rejected"])
            db.add(
                Application(
                    candidate_id=c.id,
                    vacancy_id=v.id,
                    status=status,
                    cv_text=c.cv_text,
                    skills=list(c.skills),
                    years_experience=c.years_experience,
                    created_at=now() - timedelta(days=rng.randint(0, 20), hours=rng.randint(0, 23)),
                )
            )
            applications += 1
    # the demo seeker has applied to two jobs, one of them already viewed
    demo_jobs = state.engine.rank_vacancies(
        demo.id, k=6, allowed={v.id for v in jobs if v.status == "open" and v.company_id != first.id}
    )
    for m, status in zip(demo_jobs[:2], ["viewed", "applied"], strict=False):
        db.add(
            Application(
                candidate_id=demo.id,
                vacancy_id=m.vacancy_id,
                status=status,
                cv_text=demo.cv_text,
                skills=list(demo.skills),
                years_experience=demo.years_experience,
            )
        )
        applications += 1

    # contact requests from the demo company, one of them to the demo seeker
    first_job = db.scalar(select(Vacancy).where(Vacancy.company_id == first.id, Vacancy.status == "open").order_by(Vacancy.id))
    contacts = 0
    if first_job is not None:
        db.add(
            ContactRequest(
                company_id=first.id,
                candidate_id=demo.id,
                vacancy_id=first_job.id,
                message="Your backend experience fits our team. Can we talk?",
            )
        )
        db.add(
            Notification(
                user_id=demo_user.id,
                text=f"{first.name} would like to contact you about {first_job.title}",
                link="/seeker/requests",
            )
        )
        contacts = 1
    audit(db, actor, "seed", None, candidates=candidates, vacancies=vacancies, applications=applications)
    db.commit()
    return {
        "companies": len(companies) + 1,
        "seekers": candidates + min(duplicates, len(made)) + 1,
        "jobs": vacancies,
        "applications": applications,
        "contact_requests": contacts,
        "logins": {
            "admin": state.settings.admin_email,
            "seeker": "seeker@demo.local",
            "company": "company@demo.local",
            "pending_company": "pending@demo.local",
            "password": password,
        },
    }
