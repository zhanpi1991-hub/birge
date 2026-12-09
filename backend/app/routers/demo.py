"""Demo-only role switcher. Every route answers 404 unless BIRGE_DEMO_MODE is on (and it can never be on in production)."""

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db import get_db
from app.models import Membership, Organization, User
from app.routers.auth import set_session_cookie
from app.schemas import In, MeOut, OrgOut, UserBrief
from app.seed_v2 import DEMO_SWITCH

router = APIRouter(prefix="/demo", tags=["demo"])


class DemoAccount(BaseModel):
    email: str
    role: str
    full_name: str


class DemoLoginIn(In):
    email: str


def _require_demo() -> None:
    if not get_settings().demo_mode:
        raise HTTPException(status_code=404, detail="Not found")


@router.get("/accounts", response_model=list[DemoAccount])
def accounts(db: Session = Depends(get_db)):
    _require_demo()
    out = []
    for email, role in DEMO_SWITCH:
        u = db.scalar(select(User).where(User.email == email))
        if u is not None:
            out.append(DemoAccount(email=email, role=role, full_name=u.full_name))
    return out


@router.post("/login", response_model=MeOut)
def demo_login(data: DemoLoginIn, response: Response, db: Session = Depends(get_db)):
    _require_demo()
    email = data.email.lower()
    if email not in {e for e, _ in DEMO_SWITCH}:  # only the listed synthetic accounts, never an arbitrary user
        raise HTTPException(status_code=404, detail="Not found")
    user = db.scalar(select(User).where(User.email == email))
    m = db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.is_active.is_(True))) if user else None
    if user is None or m is None or not user.is_active:
        raise HTTPException(status_code=404, detail="Not found")
    set_session_cookie(response, user)
    audit.record(db, org_id=m.organization_id, actor_id=user.id, action="auth.login", detail={"demo": True})
    db.commit()
    org = db.get(Organization, m.organization_id)
    return MeOut(
        user=UserBrief.model_validate(user), role=m.role, organization=OrgOut.model_validate(org), language=user.language
    )
