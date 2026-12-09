from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, ratelimit
from app.access import Principal, get_any_principal
from app.config import get_settings
from app.db import get_db
from app.models import Membership, Organization, User
from app.schemas import LanguageIn, LoginIn, MeOut, OrgOut, UserBrief
from app.security import DUMMY_HASH, create_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def set_session_cookie(response: Response, user: User) -> None:
    s = get_settings()
    response.set_cookie(
        s.cookie_name,
        create_token(user.id, user.password_hash),
        httponly=True,
        samesite="lax",
        secure=s.cookie_secure,
        max_age=s.access_token_minutes * 60,
        path="/",
    )


@router.post("/login", response_model=MeOut)
def login(data: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    email = data.email.lower()
    limit_key = (email, ratelimit.client_ip(request))
    ratelimit.check(limit_key)
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    membership = None
    if user and ok and user.is_active:
        membership = db.scalar(
            select(Membership).where(Membership.user_id == user.id, Membership.is_active.is_(True)).order_by(Membership.id)
        )
    if not membership:
        ratelimit.record_failure(limit_key)
        # Attribute failures against a known account to its organization so admins can see them.
        org_id = None
        if user:
            org_id = db.scalar(select(Membership.organization_id).where(Membership.user_id == user.id).order_by(Membership.id))
        audit.record(
            db,
            org_id=org_id,
            actor_id=user.id if user else None,
            action="auth.login_failed",
            detail={"email_known": user is not None},
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    set_session_cookie(response, user)
    ratelimit.reset(limit_key)
    audit.record(db, org_id=membership.organization_id, actor_id=user.id, action="auth.login")
    db.commit()
    org = db.get(Organization, membership.organization_id)
    return MeOut(
        user=UserBrief.model_validate(user),
        role=membership.role,
        organization=OrgOut.model_validate(org),
        language=user.language,
    )


@router.post("/logout", status_code=204)
def logout(response: Response, db: Session = Depends(get_db)):
    response.delete_cookie(get_settings().cookie_name, path="/")


@router.get("/me", response_model=MeOut)
def me(p: Principal = Depends(get_any_principal), db: Session = Depends(get_db)):
    org = db.get(Organization, p.org_id)
    return MeOut(
        user=UserBrief.model_validate(p.user),
        role=p.role,
        organization=OrgOut.model_validate(org),
        language=p.user.language,
    )


@router.patch("/me/language", response_model=MeOut)
def set_language(data: LanguageIn, p: Principal = Depends(get_any_principal), db: Session = Depends(get_db)):
    p.user.language = data.language
    db.commit()
    org = db.get(Organization, p.org_id)
    return MeOut(
        user=UserBrief.model_validate(p.user),
        role=p.role,
        organization=OrgOut.model_validate(org),
        language=p.user.language,
    )
