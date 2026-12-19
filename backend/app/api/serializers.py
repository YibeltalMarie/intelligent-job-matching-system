"""Convert ORM objects and engine results into API responses.

Each role gets its own view of a record, so a response never carries more
than the visibility rules allow.
"""

from __future__ import annotations

from ..models import Application, Candidate, Company, ContactRequest, User, Vacancy
from ..services.matching import ScoredMatch
from ..services.taxonomy import SkillTaxonomy


def skill_ref(taxonomy: SkillTaxonomy, sid: str) -> dict:
    return {"id": sid, "name": taxonomy.name(sid)}


def skill_refs(taxonomy: SkillTaxonomy, ids: list[str] | None) -> list[dict]:
    return [skill_ref(taxonomy, s) for s in ids or []]


def user_out(u: User) -> dict:
    return {
        "id": u.id,
        "email": u.email,
        "role": u.role,
        "suspended": u.suspended,
        "created_at": u.created_at,
        "last_login_at": u.last_login_at,
    }


def company_out(c: Company) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "website": c.website,
        "location": c.location,
        "about": c.about,
        "status": c.status,
        "created_at": c.created_at,
    }


def seeker_out(c: Candidate, taxonomy: SkillTaxonomy, with_cv: bool = False) -> dict:
    data = {
        "id": c.id,
        "name": c.name,
        "email": c.email,
        "phone": c.phone,
        "location": c.location,
        "headline": c.headline,
        "years_experience": c.years_experience,
        "remote_ok": c.remote_ok,
        "open_to_offers": c.open_to_offers,
        "skills": skill_refs(taxonomy, c.skills),
        "has_cv": c.has_cv,
        "cv_filename": c.cv_filename,
        "cv_updated_at": c.cv_updated_at,
        "created_at": c.created_at,
    }
    if with_cv:
        data["cv_text"] = c.cv_text
    return data


def job_out(v: Vacancy, taxonomy: SkillTaxonomy, company: Company | None = None, owner: bool = False) -> dict:
    data = {
        "id": v.id,
        "title": v.title,
        "company": company.name if company else v.company,
        "company_id": v.company_id,
        "company_website": company.website if company else None,
        "location": v.location,
        "remote": v.remote,
        "employment_type": v.employment_type,
        "description": v.description,
        "required_skills": skill_refs(taxonomy, v.required_skills),
        "preferred_skills": skill_refs(taxonomy, v.preferred_skills),
        "min_years": v.min_years,
        "openings": v.openings,
        "closing_date": v.closing_date,
        "status": v.status,
        "published_at": v.published_at,
        "created_at": v.created_at,
    }
    if owner:
        data["top_k"] = v.top_k
    return data


def job_summary(v: Vacancy) -> dict:
    return {
        "id": v.id,
        "title": v.title,
        "company": v.company,
        "location": v.location,
        "remote": v.remote,
        "employment_type": v.employment_type,
        "min_years": v.min_years,
        "status": v.status,
        "closing_date": v.closing_date,
    }


def match_out(m: ScoredMatch, taxonomy: SkillTaxonomy) -> dict:
    return {
        "score": round(m.score, 4),
        "features": {k: round(v, 4) for k, v in m.features.items()},
        "contributions": {k: round(v, 4) for k, v in m.contributions.items()},
        "matched_skills": skill_refs(taxonomy, m.matched_skills),
        "missing_skills": skill_refs(taxonomy, m.missing_skills),
        "gap_details": [
            {
                "skill": skill_ref(taxonomy, g["skill"]),
                "distance": g["distance"],
                "nearest_known": skill_ref(taxonomy, g["nearest_known"]) if g["nearest_known"] else None,
                "path": [taxonomy.name(s) for s in g["path"]],
            }
            for g in m.gap_details
        ],
    }


def application_for_seeker(a: Application, v: Vacancy) -> dict:
    return {
        "id": a.id,
        "status": a.status,
        "job": job_summary(v),
        "cover_note": a.cover_note,
        "created_at": a.created_at,
        "updated_at": a.updated_at,
    }


def applicant_identity(a: Application, c: Candidate | None) -> dict:
    """Who applied, as the owning company sees it. Deleted accounts stay anonymous."""
    if a.anonymized or c is None:
        return {"candidate_id": None, "name": "Deleted account", "headline": None, "location": None, "email": None}
    return {"candidate_id": c.id, "name": c.name, "headline": c.headline, "location": c.location, "email": c.email}


def contact_for_seeker(r: ContactRequest, company: Company, v: Vacancy) -> dict:
    return {
        "id": r.id,
        "company": company.name,
        "company_website": company.website,
        "job": job_summary(v),
        "message": r.message,
        "status": r.status,
        "invited": r.invited,
        "created_at": r.created_at,
        "responded_at": r.responded_at,
    }
