"""Adult-side endpoints for BIRGE 2.0: child accounts, help requests, check-in history."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app import audit
from app.access import Principal, accessible_child_ids, child_for, get_principal, require_roles
from app.db import get_db, utcnow
from app.models import ChildAccount, ChildProfile, FeelingCheckin, HelpRequest, Membership, User
from app.schemas import In, UserOut
from app.security import hash_password

router = APIRouter(tags=["family"])


class ChildAccountCreate(In):
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=10, max_length=200)


class HelpRequestOut(BaseModel):
    """What an adult sees. The child chooses only a recipient (and optionally a task): there is no free text."""

    id: int
    child_id: int
    child_code: str
    child_name: str
    target: str
    status: str
    activity_title: str | None
    created_at: datetime
    acknowledged_at: datetime | None
    resolved_at: datetime | None


class CheckinOut(BaseModel):
    feeling: str
    created_at: datetime


@router.post("/children/{child_id}/child-account", response_model=UserOut, status_code=201)
def create_child_account(
    child_id: int, data: ChildAccountCreate, p: Principal = Depends(require_roles("admin")), db: Session = Depends(get_db)
):
    child = child_for(db, p, child_id, portal_gate=False)
    if db.scalar(select(ChildAccount.id).where(ChildAccount.child_id == child.id)):
        raise HTTPException(status_code=409, detail="This case already has a child account")
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    u = User(email=email, full_name=data.full_name, password_hash=hash_password(data.password))
    db.add(u)
    try:
        db.flush()
        db.add(Membership(user_id=u.id, organization_id=p.org_id, role="child"))
        db.add(ChildAccount(user_id=u.id, child_id=child.id))
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="child_account.create",
            entity_type="user",
            entity_id=u.id,
            child_id=child.id,
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A user with this email already exists") from None
    return UserOut(id=u.id, email=u.email, full_name=u.full_name, role="child", is_active=True)


def _help_scope(db: Session, p: Principal):
    stmt = select(HelpRequest).where(HelpRequest.child_id.in_(accessible_child_ids(db, p)))
    if p.role == "parent":
        stmt = stmt.where(HelpRequest.target == "parent")
    elif p.role == "specialist":
        stmt = stmt.where(HelpRequest.target == "specialist")
    return stmt


def _help_out(h: HelpRequest, child: ChildProfile) -> HelpRequestOut:
    return HelpRequestOut(
        id=h.id,
        child_id=h.child_id,
        child_code=child.case_code,
        child_name=child.display_name,
        target=h.target,
        status=h.status,
        activity_title=h.activity.title if h.activity else None,
        created_at=h.created_at,
        acknowledged_at=h.acknowledged_at,
        resolved_at=h.resolved_at,
    )


@router.get("/help-requests", response_model=list[HelpRequestOut])
def list_help_requests(status: str = "active", p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """status: active (open + acknowledged, default), open, acknowledged or resolved."""
    wanted = {"active": ("open", "acknowledged"), "open": ("open",), "acknowledged": ("acknowledged",), "resolved": ("resolved",)}
    if status not in wanted:
        raise HTTPException(status_code=422, detail="Unknown status")
    rows = db.scalars(
        _help_scope(db, p)
        .where(HelpRequest.status.in_(wanted[status]))
        .options(selectinload(HelpRequest.activity))
        .order_by(HelpRequest.id.desc())
        .limit(50)
    ).all()
    children = (
        {c.id: c for c in db.scalars(select(ChildProfile).where(ChildProfile.id.in_({h.child_id for h in rows})))} if rows else {}
    )
    if rows:  # reading a child's request is a sensitive read: record who looked, never what the child chose
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="help.read",
            entity_type="help_request",
            detail={"count": len(rows), "status": status},
        )
        db.commit()
    return [_help_out(h, children[h.child_id]) for h in rows]


def _transition(db: Session, p: Principal, request_id: int, to: str) -> HelpRequestOut:
    h = db.scalar(_help_scope(db, p).where(HelpRequest.id == request_id).options(selectinload(HelpRequest.activity)))
    if h is None:
        raise HTTPException(status_code=404, detail="Request not found")
    order = {"open": 0, "acknowledged": 1, "resolved": 2}
    if order[to] > order[h.status]:  # forward only; repeating a step changes nothing
        h.status = to
        now = utcnow()
        if to == "acknowledged":
            h.acknowledged_at, h.acknowledged_by_id = now, p.id
        else:
            h.resolved_at, h.resolved_by_id = now, p.id
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action=f"help.{'acknowledge' if to == 'acknowledged' else 'resolve'}",
            entity_type="help_request",
            entity_id=h.id,
            child_id=h.child_id,
        )
        db.commit()
    return _help_out(h, db.get(ChildProfile, h.child_id))


@router.post("/help-requests/{request_id}/acknowledge", response_model=HelpRequestOut)
def acknowledge_help_request(request_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    return _transition(db, p, request_id, "acknowledged")


@router.post("/help-requests/{request_id}/resolve", response_model=HelpRequestOut)
def resolve_help_request(request_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    return _transition(db, p, request_id, "resolved")


@router.get("/children/{child_id}/checkins", response_model=list[CheckinOut])
def checkin_history(child_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """Raw one-tap feelings, newest first. Recorded as given: no scoring and no interpretation."""
    child = child_for(db, p, child_id)
    rows = db.scalars(
        select(FeelingCheckin).where(FeelingCheckin.child_id == child.id).order_by(FeelingCheckin.id.desc()).limit(30)
    ).all()
    return [CheckinOut(feeling=r.feeling, created_at=r.created_at) for r in rows]
