"""Creates, updates and deletes candidates and vacancies, keeping the database
and the in-memory matching engine in step."""

from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Candidate, CvVersion, Vacancy
from .matching import CandidateRecord, MatchingEngine, VacancyRecord
from .skill_extractor import SkillExtractor
from .taxonomy import SkillTaxonomy


class UnknownSkillError(ValueError):
    pass


def candidate_record(c: Candidate) -> CandidateRecord:
    return CandidateRecord(
        id=c.id,
        name=c.name,
        text=c.cv_text,
        skills=list(c.skills or []),
        years_experience=c.years_experience,
        headline=c.headline,
        location=c.location,
    )


def vacancy_record(v: Vacancy) -> VacancyRecord:
    return VacancyRecord(
        id=v.id,
        title=v.title,
        text=f"{v.title}\n{v.description}",
        required_skills=list(v.required_skills or []),
        min_years=v.min_years,
        openings=v.openings,
        company=v.company,
        location=v.location,
    )


class Catalog:
    def __init__(self, taxonomy: SkillTaxonomy, extractor: SkillExtractor, engine: MatchingEngine) -> None:
        self.taxonomy = taxonomy
        self.extractor = extractor
        self.engine = engine

    def load_engine(self, db: Session) -> None:
        candidates = [candidate_record(c) for c in db.scalars(select(Candidate)) if c.has_cv]
        vacancies = [vacancy_record(v) for v in db.scalars(select(Vacancy))]
        self.engine.load(candidates, vacancies)

    def resolve_skills(self, names: list[str]) -> list[str]:
        resolved, unknown = [], []
        for name in names:
            sid = self.taxonomy.resolve(name)
            if sid is None:
                unknown.append(name)
            elif sid not in resolved:
                resolved.append(sid)
        if unknown:
            raise UnknownSkillError(f"unknown skills: {', '.join(unknown)}")
        return resolved

    # ------------------------------------------------------------ candidates
    def create_candidate(
        self,
        db: Session,
        *,
        name: str,
        cv_text: str = "",
        user_id: int | None = None,
        email: str | None = None,
        location: str | None = None,
        headline: str | None = None,
        years_experience: float | None = None,
        open_to_offers: bool = False,
        remote_ok: bool = True,
        cv_filename: str | None = None,
        source: str = "manual",
        meta: dict | None = None,
        commit: bool = True,
    ) -> tuple[Candidate, list[dict]]:
        corrections: list[dict] = []
        skills: list[str] = []
        years = years_experience or 0.0
        if cv_text.strip():
            extraction = self.extractor.extract(cv_text)
            skills, corrections = extraction.skills, extraction.corrections
            if years_experience is None:
                years = extraction.years_experience
        candidate = Candidate(
            user_id=user_id,
            name=name.strip(),
            email=email,
            location=location,
            headline=headline,
            cv_text=cv_text,
            cv_filename=cv_filename,
            cv_updated_at=datetime.now(UTC) if cv_text.strip() else None,
            skills=skills,
            years_experience=years,
            open_to_offers=open_to_offers,
            remote_ok=remote_ok,
            source=source,
            meta=meta or {},
        )
        db.add(candidate)
        if commit:
            db.commit()
            db.refresh(candidate)
            if candidate.has_cv:
                self.engine.add_candidate(candidate_record(candidate))
        return candidate, corrections

    def set_cv(self, db: Session, candidate: Candidate, cv_text: str, filename: str | None) -> list[dict]:
        """Make a new CV active. The previous one moves to the history."""
        if candidate.has_cv:
            db.add(
                CvVersion(
                    candidate_id=candidate.id,
                    filename=candidate.cv_filename,
                    cv_text=candidate.cv_text,
                    skills=list(candidate.skills or []),
                )
            )
        extraction = self.extractor.extract(cv_text)
        candidate.cv_text = cv_text
        candidate.cv_filename = filename
        candidate.cv_updated_at = datetime.now(UTC)
        candidate.skills = extraction.skills
        if extraction.years_experience:
            candidate.years_experience = extraction.years_experience
        db.commit()
        db.refresh(candidate)
        self.engine.add_candidate(candidate_record(candidate))
        return extraction.corrections

    def set_skills(self, db: Session, candidate: Candidate, names: list[str]) -> None:
        candidate.skills = self.resolve_skills(names)
        db.commit()
        db.refresh(candidate)
        if candidate.has_cv:
            self.engine.add_candidate(candidate_record(candidate))

    def refresh_candidate(self, candidate: Candidate) -> None:
        if candidate.has_cv:
            self.engine.add_candidate(candidate_record(candidate))
        else:
            self.engine.remove_candidate(candidate.id)

    def delete_candidate(self, db: Session, candidate: Candidate) -> None:
        cid = candidate.id
        db.delete(candidate)
        db.commit()
        self.engine.remove_candidate(cid)

    # ------------------------------------------------------------- vacancies
    def create_vacancy(
        self,
        db: Session,
        *,
        title: str,
        description: str,
        company: str | None = None,
        company_id: int | None = None,
        location: str | None = None,
        remote: bool = False,
        employment_type: str = "full_time",
        required_skills: list[str] | None = None,
        preferred_skills: list[str] | None = None,
        min_years: float | None = None,
        openings: int = 1,
        top_k: int = 10,
        closing_date: date | None = None,
        status: str = "draft",
        source: str = "manual",
        meta: dict | None = None,
        commit: bool = True,
    ) -> Vacancy:
        extraction = self.extractor.extract(f"{title}\n{description}")
        required = self.resolve_skills(required_skills) if required_skills else extraction.skills
        preferred = [s for s in self.resolve_skills(preferred_skills or []) if s not in required]
        vacancy = Vacancy(
            title=title.strip(),
            company=company,
            company_id=company_id,
            location=location,
            remote=remote,
            employment_type=employment_type,
            description=description,
            required_skills=required,
            preferred_skills=preferred,
            min_years=min_years if min_years is not None else extraction.years_experience,
            openings=openings,
            top_k=top_k,
            closing_date=closing_date,
            status=status,
            published_at=datetime.now(UTC) if status == "open" else None,
            source=source,
            meta=meta or {},
        )
        db.add(vacancy)
        if commit:
            db.commit()
            db.refresh(vacancy)
            self.engine.add_vacancy(vacancy_record(vacancy))
        return vacancy

    def update_vacancy(self, db: Session, vacancy: Vacancy, changes: dict) -> Vacancy:
        if "required_skills" in changes and changes["required_skills"] is not None:
            changes["required_skills"] = self.resolve_skills(changes["required_skills"])
        if "preferred_skills" in changes and changes["preferred_skills"] is not None:
            changes["preferred_skills"] = self.resolve_skills(changes["preferred_skills"])
        for key, value in changes.items():
            if value is not None or key == "closing_date":
                setattr(vacancy, key, value)
        if vacancy.preferred_skills:
            vacancy.preferred_skills = [s for s in vacancy.preferred_skills if s not in set(vacancy.required_skills)]
        db.commit()
        db.refresh(vacancy)
        self.engine.add_vacancy(vacancy_record(vacancy))
        return vacancy

    def delete_vacancy(self, db: Session, vacancy: Vacancy) -> None:
        vid = vacancy.id
        db.delete(vacancy)
        db.commit()
        self.engine.remove_vacancy(vid)
