from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit
from app.access import Principal, child_for, get_principal, require_roles
from app.db import get_db, utcnow
from app.models import (
    CaseAssignment,
    ChildProfile,
    ConsentRecord,
    Membership,
    ParentChild,
    User,
)
from app.schemas import (
    ChildCreate,
    ChildOut,
    ChildStatus,
    ChildUpdate,
    ConsentIn,
    ConsentOut,
    IdList,
)
from app.serializers import child_out

router = APIRouter(prefix="/children", tags=["children"])
NOT_ACTIVE = {
    "specialist": "All specialist ids must be active specialists in your organization",
    "parent": "All parent ids must be active parents in your organization",
}


def _members(db: Session, org_id: int, ids: list[int], role: str) -> list[User]:
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    users = db.scalars(
        select(User)
        .join(Membership, Membership.user_id == User.id)
        .where(
            User.id.in_(ids),
            Membership.organization_id == org_id,
            Membership.role == role,
            Membership.is_active.is_(True),
            User.is_active.is_(True),
        )
    ).all()
    if len(users) != len(ids):
        raise HTTPException(status_code=422, detail=NOT_ACTIVE[role])
    return list(users)


def _set_specialists(db: Session, child: ChildProfile, specialists: list[User]):
    wanted = {u.id for u in specialists}
    existing = {a.specialist_id: a for a in db.scalars(select(CaseAssignment).where(CaseAssignment.child_id == child.id))}
    for sid, a in existing.items():
        a.is_active = sid in wanted
    for sid in wanted - set(existing):
        db.add(CaseAssignment(child_id=child.id, specialist_id=sid))


def _set_parents(db: Session, child: ChildProfile, parents: list[User]):
    wanted = {u.id for u in parents}
    existing = {l.parent_id: l for l in db.scalars(select(ParentChild).where(ParentChild.child_id == child.id))}
    for pid, link in existing.items():
        if pid not in wanted:
            db.delete(link)
    for pid in wanted - set(existing):
        db.add(ParentChild(child_id=child.id, parent_id=pid, relationship_label="parent/guardian"))


@router.get("", response_model=list[ChildOut])
def list_children(
    status: ChildStatus | None = None,
    q: str | None = Query(default=None, max_length=100),
    p: Principal = Depends(get_principal),
    db: Session = Depends(get_db),
):
    stmt = select(ChildProfile).where(ChildProfile.organization_id == p.org_id).order_by(ChildProfile.case_code)
    if p.role == "specialist":
        stmt = stmt.where(
            ChildProfile.id.in_(
                select(CaseAssignment.child_id).where(CaseAssignment.specialist_id == p.id, CaseAssignment.is_active.is_(True))
            )
        )
    elif p.role == "parent":
        stmt = stmt.where(ChildProfile.id.in_(select(ParentChild.child_id).where(ParentChild.parent_id == p.id)))
    if status:
        stmt = stmt.where(ChildProfile.status == status)
    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(ChildProfile.case_code.ilike(like) | ChildProfile.display_name.ilike(like))
    return [_visible(child_out(db, c, p), p) for c in db.scalars(stmt)]


def _visible(out: ChildOut, p: Principal) -> ChildOut:
    if p.role == "parent" and out.consents.get("parent_portal_access") != "granted":
        out.active_plan = None
    return out


@router.post("", response_model=ChildOut, status_code=201)
def create_child(data: ChildCreate, p: Principal = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    if db.scalar(
        select(ChildProfile.id).where(ChildProfile.organization_id == p.org_id, ChildProfile.case_code == data.case_code)
    ):
        raise HTTPException(status_code=409, detail="This case code is already in use")
    specialists = _members(db, p.org_id, data.specialist_ids, "specialist")
    parents = _members(db, p.org_id, data.parent_ids, "parent")
    child = ChildProfile(
        organization_id=p.org_id,
        case_code=data.case_code,
        display_name=data.display_name,
        age_range=data.age_range,
        admin_notes=data.admin_notes,
    )
    db.add(child)
    db.flush()
    _set_specialists(db, child, specialists)
    _set_parents(db, child, parents)
    for ctype in ("data_processing", "parent_portal_access"):
        db.add(ConsentRecord(child_id=child.id, consent_type=ctype, status="pending", recorded_by_id=p.id))
    audit.record(
        db, org_id=p.org_id, actor_id=p.id, action="child.create", entity_type="child", entity_id=child.id, child_id=child.id
    )
    db.commit()
    return child_out(db, child, p)


@router.get("/{child_id}", response_model=ChildOut)
def get_child(child_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id, portal_gate=False)
    audit.record(
        db, org_id=p.org_id, actor_id=p.id, action="child.view", entity_type="child", entity_id=child.id, child_id=child.id
    )
    db.commit()
    return _visible(child_out(db, child, p), p)


@router.patch("/{child_id}", response_model=ChildOut)
def update_child(child_id: int, data: ChildUpdate, p: Principal = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)
    fields = data.model_dump(exclude_unset=True)
    for k, v in fields.items():
        setattr(child, k, v)
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="child.update",
        entity_type="child",
        entity_id=child.id,
        child_id=child.id,
        detail={"fields": sorted(fields)},
    )
    db.commit()
    return child_out(db, child, p)


@router.put("/{child_id}/specialists", response_model=ChildOut)
def set_specialists(child_id: int, data: IdList, p: Principal = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)
    _set_specialists(db, child, _members(db, p.org_id, data.ids, "specialist"))
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="child.assign_specialists",
        entity_type="child",
        entity_id=child.id,
        child_id=child.id,
        detail={"specialist_ids": data.ids},
    )
    db.commit()
    return child_out(db, child, p)


@router.put("/{child_id}/parents", response_model=ChildOut)
def set_parents(child_id: int, data: IdList, p: Principal = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)
    _set_parents(db, child, _members(db, p.org_id, data.ids, "parent"))
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="child.associate_parents",
        entity_type="child",
        entity_id=child.id,
        child_id=child.id,
        detail={"parent_ids": data.ids},
    )
    db.commit()
    return child_out(db, child, p)


def _consent_out(c: ConsentRecord) -> ConsentOut:
    out = ConsentOut.model_validate(c)
    return out


@router.get("/{child_id}/consents", response_model=list[ConsentOut])
def list_consents(child_id: int, p: Principal = Depends(require_roles("admin", "parent")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id, portal_gate=False)
    rows = db.scalars(select(ConsentRecord).where(ConsentRecord.child_id == child.id).order_by(ConsentRecord.id.desc())).all()
    out = []
    for c in rows:
        o = ConsentOut.model_validate(c)
        o.parent = None
        out.append(o)
    return out


@router.post("/{child_id}/consents", response_model=ConsentOut, status_code=201)
def record_consent(
    child_id: int, data: ConsentIn, p: Principal = Depends(require_roles("admin", "parent")), db: Session = Depends(get_db)
):
    """Append-only consent history: each change is a new record."""
    child = child_for(db, p, child_id, portal_gate=False)
    now = utcnow()
    rec = ConsentRecord(
        child_id=child.id,
        consent_type=data.consent_type,
        status=data.status,
        note=data.note,
        parent_id=p.id if p.role == "parent" else None,
        recorded_by_id=p.id,
        granted_at=now if data.status == "granted" else None,
        withdrawn_at=now if data.status == "withdrawn" else None,
    )
    db.add(rec)
    db.flush()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action=f"consent.{data.status}",
        entity_type="consent",
        entity_id=rec.id,
        child_id=child.id,
        detail={"consent_type": data.consent_type},
    )
    db.commit()
    return ConsentOut.model_validate(rec)
