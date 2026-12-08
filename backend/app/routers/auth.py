from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.access import Principal, get_principal
from app.config import get_settings
from app.db import get_db
from app.models import Membership, Organization, User
from app.schemas import LoginIn, MeOut, OrgOut, UserBrief
from app.security import DUMMY_HASH, create_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=MeOut)
def login(data: LoginIn, response: Response, db: Session = Depends(get_db)):
    email = data.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    ok = verify_password(data.password, user.password_hash if user else DUMMY_HASH)
    membership = None
    if user and ok and user.is_active:
        membership = db.scalar(
            select(Membership).where(Membership.user_id == user.id, Membership.is_active.is_(True))
            .order_by(Membership.id)
        )
    if not membership:
        audit.record(db, org_id=None, actor_id=user.id if user else None, action="auth.login_failed",
                     detail={"email_known": user is not None})
        db.commit()
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    s = get_settings()
    response.set_cookie(
        s.cookie_name, create_token(user.id), httponly=True, samesite="lax",
        secure=s.cookie_secure, max_age=s.access_token_minutes * 60, path="/",
    )
    audit.record(db, org_id=membership.organization_id, actor_id=user.id, action="auth.login")
    db.commit()
    org = db.get(Organization, membership.organization_id)
    return MeOut(user=UserBrief.model_validate(user), role=membership.role,
                 organization=OrgOut.model_validate(org))


@router.post("/logout", status_code=204)
def logout(response: Response, db: Session = Depends(get_db)):
    response.delete_cookie(get_settings().cookie_name, path="/")


@router.get("/me", response_model=MeOut)
def me(p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    org = db.get(Organization, p.org_id)
    return MeOut(user=UserBrief.model_validate(p.user), role=p.role,
                 organization=OrgOut.model_validate(org))
