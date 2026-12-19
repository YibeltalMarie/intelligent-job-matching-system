"""Request and response models."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

Mode = Literal["combined", "keyword", "semantic", "no_gap"]
EmploymentType = Literal["full_time", "part_time", "contract", "internship"]


def _password_ok(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("password must be at most 72 bytes")
    if len(value) < 8:
        raise ValueError("password must be at least 8 characters")
    return value


def _email_ok(value: str) -> str:
    value = value.strip().lower()
    local, _, domain = value.partition("@")
    if not local or "." not in domain or " " in value:
        raise ValueError("enter a valid email address")
    return value


# ------------------------------------------------------------------ accounts
class LoginRequest(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)

    _email = field_validator("email")(_email_ok)


class SeekerRegister(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    email: str = Field(max_length=200)
    password: str
    location: str | None = Field(default=None, max_length=120)

    _email = field_validator("email")(_email_ok)
    _password = field_validator("password")(_password_ok)


class CompanyRegister(BaseModel):
    company_name: str = Field(min_length=1, max_length=200)
    email: str = Field(max_length=200)
    password: str
    website: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=120)

    _email = field_validator("email")(_email_ok)
    _password = field_validator("password")(_password_ok)


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str

    _password = field_validator("new_password")(_password_ok)


# -------------------------------------------------------------------- seeker
class SeekerProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    headline: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=40)
    years_experience: float | None = Field(default=None, ge=0, le=50)
    remote_ok: bool | None = None
    open_to_offers: bool | None = None


class SkillsUpdate(BaseModel):
    skills: list[str] = Field(max_length=80)


class ApplyRequest(BaseModel):
    cover_note: str | None = Field(default=None, max_length=2000)


# ------------------------------------------------------------------- company
class CompanyProfileUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    website: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=120)
    about: str | None = Field(default=None, max_length=4000)


class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=20, max_length=20_000)
    required_skills: list[str] | None = Field(
        default=None, max_length=40, description="When omitted, extracted from the description"
    )
    preferred_skills: list[str] = Field(default_factory=list, max_length=40)
    min_years: float | None = Field(default=None, ge=0, le=45)
    location: str | None = Field(default=None, max_length=120)
    remote: bool = False
    employment_type: EmploymentType = "full_time"
    openings: int = Field(default=1, ge=1, le=100)
    top_k: int = Field(default=10, ge=1, le=100)
    closing_date: date | None = None


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=20, max_length=20_000)
    required_skills: list[str] | None = Field(default=None, min_length=1, max_length=40)
    preferred_skills: list[str] | None = Field(default=None, max_length=40)
    min_years: float | None = Field(default=None, ge=0, le=45)
    location: str | None = Field(default=None, max_length=120)
    remote: bool | None = None
    employment_type: EmploymentType | None = None
    openings: int | None = Field(default=None, ge=1, le=100)
    top_k: int | None = Field(default=None, ge=1, le=100)
    closing_date: date | None = None


class StatusChange(BaseModel):
    status: Literal["shortlisted", "interview", "offered", "hired", "rejected"]


class NoteCreate(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ContactCreate(BaseModel):
    anon_id: str = Field(min_length=3, max_length=20)
    message: str = Field(default="", max_length=1000)


# --------------------------------------------------------------------- admin
class SeedRequest(BaseModel):
    candidates: int = Field(default=120, ge=10, le=600)
    vacancies: int = Field(default=24, ge=3, le=120)
    reset: bool = True


class TaxonomyEdit(BaseModel):
    op: Literal["add_skill", "add_alias", "add_related", "remove_related", "add_prerequisite", "remove_prerequisite"]
    payload: dict[str, Any]


# ---------------------------------------------------------------- utilities
class ExtractRequest(BaseModel):
    text: str = Field(min_length=1, max_length=50_000)


class LabRunRequest(BaseModel):
    input: dict[str, Any]


class TeamRequest(BaseModel):
    required_skills: list[str] = Field(min_length=1, max_length=20)


class MatchingScenarioRequest(BaseModel):
    threshold: float = Field(default=0.35, ge=0, le=1)
    max_vacancies: int = Field(default=6, ge=1, le=20)
    max_candidates: int = Field(default=12, ge=1, le=60)


class BenchmarkRequest(BaseModel):
    experiment: str
    sizes: list[int] | None = None
    repeats: int = Field(default=3, ge=1, le=10)


class SeekerWalkthroughRequest(BaseModel):
    candidate_id: int
    k: int = Field(default=10, ge=1, le=30)
    job_id: int | None = None


class CompanyWalkthroughRequest(BaseModel):
    job_id: int
    k: int | None = Field(default=None, ge=1, le=30)
    application_id: int | None = None


class DuplicateWalkthroughRequest(BaseModel):
    signature: str = Field(min_length=3, max_length=400)
    threshold: float = Field(default=0.45, ge=0.05, le=1.0)


class CycleCheckRequest(BaseModel):
    before: str = Field(min_length=1, max_length=60)
    after: str = Field(min_length=1, max_length=60)
