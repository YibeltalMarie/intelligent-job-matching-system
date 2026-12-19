"""Registration, sign in and the signed in user's own account."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Candidate, Company, Notification, User
from ..schemas import CompanyRegister, LoginRequest, PasswordChange, SeekerRegister
from ..security import LoginLimiter, create_token, current_user, get_limiter, hash_password, verify_password
from ..services.workflow import audit, now
from ..state import AppState, get_state
from .serializers import company_out, seeker_out, user_out

router = APIRouter(prefix="/api/auth", tags=["accounts"])
me_router = APIRouter(prefix="/api/me", tags=["accounts"])


def _session(user: User, db: Session, state: AppState) -> dict:
    return {"access_token": create_token(user), "token_type": "bearer", "user": account_view(user, db, state)}


def account_view(user: User, db: Session, state: AppState) -> dict:
    data = user_out(user)
    if user.role == "seeker":
        c = db.scalar(select(Candidate).where(Candidate.user_id == user.id))
        data["name"] = c.name if c else user.email
        data["seeker"] = seeker_out(c, state.taxonomy) if c else None
    elif user.role == "company":
        co = db.scalar(select(Company).where(Company.user_id == user.id))
        data["name"] = co.name if co else user.email
        data["company"] = company_out(co) if co else None
    else:
        data["name"] = "Administrator"
    data["unread_notifications"] = (
        db.query(Notification).filter(Notification.user_id == user.id, Notification.read.is_(False)).count()
    )
    return data


def _email_free(db: Session, email: str) -> None:
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "an account with this email already exists")


@router.post("/register/seeker", status_code=status.HTTP_201_CREATED)
def register_seeker(payload: SeekerRegister, db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    _email_free(db, payload.email)
    user = User(email=payload.email, password_hash=hash_password(payload.password), role="seeker", last_login_at=now())
    db.add(user)
    db.flush()
    state.catalog.create_candidate(
        db, name=payload.name, user_id=user.id, email=payload.email, location=payload.location, commit=False
    )
    audit(db, user, "register", f"user:{user.id}", role="seeker")
    db.commit()
    return _session(user, db, state)


@router.post("/register/company", status_code=status.HTTP_201_CREATED)
def register_company(payload: CompanyRegister, db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    _email_free(db, payload.email)
    user = User(email=payload.email, password_hash=hash_password(payload.password), role="company", last_login_at=now())
    db.add(user)
    db.flush()
    db.add(Company(user_id=user.id, name=payload.company_name.strip(), website=payload.website, location=payload.location))
    audit(db, user, "register", f"user:{user.id}", role="company")
    db.commit()
    return _session(user, db, state)


@router.post("/login")
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    state: AppState = Depends(get_state),
    limiter: LoginLimiter = Depends(get_limiter),
):
    limiter.check(payload.email)
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is None or not verify_password(payload.password, user.password_hash):
        limiter.fail(payload.email)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "email or password is incorrect")
    if user.suspended:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "this account is suspended")
    limiter.clear(payload.email)
    user.last_login_at = now()
    audit(db, user, "sign_in", f"user:{user.id}")
    db.commit()
    return _session(user, db, state)


@me_router.get("")
def me(user: User = Depends(current_user), db: Session = Depends(get_db), state: AppState = Depends(get_state)):
    return account_view(user, db, state)


@me_router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: PasswordChange, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "current password is incorrect")
    user.password_hash = hash_password(payload.new_password)
    audit(db, user, "password_change", f"user:{user.id}")
    db.commit()


@me_router.get("/notifications")
def notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Notification).where(Notification.user_id == user.id).order_by(Notification.id.desc()).limit(50)
    ).all()
    return [{"id": n.id, "text": n.text, "link": n.link, "read": n.read, "created_at": n.created_at} for n in rows]


@me_router.post("/notifications/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == user.id, Notification.read.is_(False)).update({"read": True})
    db.commit()
