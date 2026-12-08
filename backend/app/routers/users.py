from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import audit
from app.access import Principal, require_roles
from app.db import get_db
from app.models import Membership, User
from app.schemas import Role, UserCreate, UserOut, UserUpdate
from app.security import hash_password

router = APIRouter(prefix="/users", tags=["users"])


def _out(u: User, role: str) -> UserOut:
    return UserOut(id=u.id, email=u.email, full_name=u.full_name, role=role, is_active=u.is_active)


@router.get("", response_model=list[UserOut])
def list_users(
    role: Role | None = Query(default=None),
    p: Principal = Depends(require_roles("admin", "specialist")),
    db: Session = Depends(get_db),
):
    stmt = (
        select(User, Membership.role)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.organization_id == p.org_id)
        .order_by(User.full_name)
    )
    if role:
        stmt = stmt.where(Membership.role == role)
    if p.role == "specialist":  # specialists may only see colleagues and nothing about parents
        stmt = stmt.where(Membership.role == "specialist", Membership.is_active.is_(True))
    return [_out(u, r) for u, r in db.execute(stmt)]


@router.post("", response_model=UserOut, status_code=201)
def create_user(data: UserCreate, p: Principal = Depends(require_roles("admin")), db: Session = Depends(get_db)):
    email = data.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=409, detail="A user with this email already exists")
    u = User(email=email, full_name=data.full_name, password_hash=hash_password(data.password))
    db.add(u)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A user with this email already exists") from None
    db.add(Membership(user_id=u.id, organization_id=p.org_id, role=data.role))
    audit.record(db, org_id=p.org_id, actor_id=p.id, action="user.create", entity_type="user",
                 entity_id=u.id, detail={"role": data.role})
    db.commit()
    return _out(u, data.role)


@router.patch("/{user_id}", response_model=UserOut)
def update_user(user_id: int, data: UserUpdate, p: Principal = Depends(require_roles("admin")),
                db: Session = Depends(get_db)):
    row = db.execute(
        select(User, Membership).join(Membership, Membership.user_id == User.id)
        .where(User.id == user_id, Membership.organization_id == p.org_id)
    ).first()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    u, m = row
    changed = []
    if data.full_name is not None:
        u.full_name = data.full_name
        changed.append("full_name")
    if data.is_active is not None:
        if u.id == p.id and data.is_active is False:
            raise HTTPException(status_code=409, detail="You cannot deactivate your own account")
        u.is_active = data.is_active
        changed.append("is_active")
    if data.password is not None:
        u.password_hash = hash_password(data.password)
        changed.append("password")
    audit.record(db, org_id=p.org_id, actor_id=p.id, action="user.update", entity_type="user",
                 entity_id=u.id, detail={"fields": changed})
    db.commit()
    return _out(u, m.role)
