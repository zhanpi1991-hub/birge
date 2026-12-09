"""Authentication dependency and all authorization rules (single source of truth)."""

from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db import get_db
from app.models import (
    CaseAssignment,
    ChildAccount,
    ChildProfile,
    ConsentRecord,
    Membership,
    ParentChild,
    SupportPlan,
    User,
)
from app.security import decode_token, session_version


@dataclass
class Principal:
    user: User
    org_id: int
    role: str

    @property
    def id(self) -> int:
        return self.user.id


def get_any_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    """Authenticate any role. Only /auth/me and the child-space routes use this directly."""
    token = request.cookies.get(get_settings().cookie_name)
    auth = request.headers.get("authorization", "")
    if not token and auth.lower().startswith("bearer "):
        token = auth[7:].strip()
    unauth = HTTPException(status_code=401, detail="Not authenticated")
    if not token:
        raise unauth
    decoded = decode_token(token)
    if decoded is None:
        raise unauth
    user_id, sv = decoded
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise unauth
    # A password change/reset invalidates every session issued before it.
    if sv != session_version(user.password_hash):
        raise unauth
    # Role and organization always come from the database, never from the client/token.
    m = db.scalar(select(Membership).where(Membership.user_id == user.id, Membership.is_active.is_(True)).order_by(Membership.id))
    if m is None:
        raise unauth
    return Principal(user=user, org_id=m.organization_id, role=m.role)


def get_principal(p: Principal = Depends(get_any_principal), db: Session = Depends(get_db)) -> Principal:
    """Principal for every adult route. Children are fenced out here (deny by default): several adult
    helpers treat 'not specialist, not parent' as organization-wide, so a child must never reach them."""
    if p.role == "child":
        audit.record(db, org_id=p.org_id, actor_id=p.id, action="access.denied", detail={"reason": "child_role_fence"})
        db.commit()
        raise HTTPException(status_code=403, detail="You do not have permission to do this")
    return p


@dataclass
class ChildContext:
    principal: Principal
    child: ChildProfile


def get_child_context(p: Principal = Depends(get_any_principal), db: Session = Depends(get_db)) -> ChildContext:
    """The only way a child reaches data: their own linked profile, with both consents granted."""
    if p.role != "child":
        raise HTTPException(status_code=403, detail="You do not have permission to do this")
    account = db.scalar(select(ChildAccount).where(ChildAccount.user_id == p.id))
    child = db.get(ChildProfile, account.child_id) if account else None
    if child is None or child.organization_id != p.org_id or child.status == "closed":
        raise HTTPException(status_code=403, detail="This account is not set up yet")
    if not consent_granted(db, child.id, "child_space_access") or not consent_granted(db, child.id, "data_processing"):
        raise HTTPException(status_code=403, detail="Child space is not switched on for this account")
    return ChildContext(principal=p, child=child)


def require_roles(*roles: str):
    def dep(p: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> Principal:
        if p.role not in roles:
            audit.record(
                db,
                org_id=p.org_id,
                actor_id=p.id,
                action="access.denied",
                detail={"reason": "role", "required": list(roles)},
            )
            db.commit()
            raise HTTPException(status_code=403, detail="You do not have permission to do this")
        return p

    return dep


def _deny_child(db: Session, p: Principal, child_id: int, reason: str):
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="access.denied",
        entity_type="child",
        entity_id=child_id,
        detail={"reason": reason},
    )
    db.commit()
    # 404 (not 403) so that the existence of other cases is not disclosed.
    raise HTTPException(status_code=404, detail="Case not found")


def accessible_child_ids(db: Session, p: Principal):
    """Subquery of child ids the principal may read."""
    base = select(ChildProfile.id).where(ChildProfile.organization_id == p.org_id)
    if p.role == "admin":
        return base
    if p.role == "specialist":
        return base.where(
            ChildProfile.id.in_(
                select(CaseAssignment.child_id).where(CaseAssignment.specialist_id == p.id, CaseAssignment.is_active.is_(True))
            )
        )
    # Consent history is append-only: only the LATEST portal-consent record per child counts.
    latest_portal = (
        select(func.max(ConsentRecord.id))
        .where(ConsentRecord.consent_type == "parent_portal_access")
        .group_by(ConsentRecord.child_id)
    )
    return base.where(
        ChildProfile.id.in_(select(ParentChild.child_id).where(ParentChild.parent_id == p.id)),
        ChildProfile.id.in_(
            select(ConsentRecord.child_id).where(ConsentRecord.id.in_(latest_portal), ConsentRecord.status == "granted")
        ),
    )


def consent_granted(db: Session, child_id: int, consent_type: str) -> bool:
    latest = db.scalar(
        select(ConsentRecord)
        .where(ConsentRecord.child_id == child_id, ConsentRecord.consent_type == consent_type)
        .order_by(ConsentRecord.id.desc())
    )
    return latest is not None and latest.status == "granted"


def child_for(db: Session, p: Principal, child_id: int, *, portal_gate: bool = True) -> ChildProfile:
    """Return a child the principal may read, otherwise 404."""
    child = db.get(ChildProfile, child_id)
    if child is None or child.organization_id != p.org_id:
        _deny_child(db, p, child_id, "organization")
    if p.role == "specialist":
        ok = db.scalar(
            select(CaseAssignment.id).where(
                CaseAssignment.child_id == child_id,
                CaseAssignment.specialist_id == p.id,
                CaseAssignment.is_active.is_(True),
            )
        )
        if not ok:
            _deny_child(db, p, child_id, "not_assigned")
    elif p.role == "parent":
        linked = db.scalar(select(ParentChild.id).where(ParentChild.child_id == child_id, ParentChild.parent_id == p.id))
        if not linked:
            _deny_child(db, p, child_id, "not_parent")
        if portal_gate and not consent_granted(db, child_id, "parent_portal_access"):
            raise HTTPException(status_code=403, detail="Portal access requires granted parent consent")
    return child


def child_for_clinical_write(db: Session, p: Principal, child_id: int) -> ChildProfile:
    """Assigned specialist only, and data-processing consent must be granted."""
    if p.role != "specialist":
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="access.denied",
            entity_type="child",
            entity_id=child_id,
            detail={"reason": "role"},
        )
        db.commit()
        raise HTTPException(status_code=403, detail="Only assigned specialists can do this")
    child = child_for(db, p, child_id)
    if child.status == "closed":
        raise HTTPException(status_code=409, detail="This case is closed")
    if not consent_granted(db, child_id, "data_processing"):
        raise HTTPException(status_code=409, detail="Data-processing consent has not been granted for this case")
    return child


def plan_for(db: Session, p: Principal, plan_id: int, *, portal_gate: bool = True) -> SupportPlan:
    plan = db.get(SupportPlan, plan_id)
    if plan is None or plan.organization_id != p.org_id:
        raise HTTPException(status_code=404, detail="Plan not found")
    try:
        child_for(db, p, plan.child_id, portal_gate=portal_gate)
    except HTTPException as e:
        if e.status_code == 404:
            raise HTTPException(status_code=404, detail="Plan not found") from None
        raise
    if p.role == "parent" and plan.status in ("draft", "archived"):
        raise HTTPException(status_code=404, detail="Plan not found")
    return plan
