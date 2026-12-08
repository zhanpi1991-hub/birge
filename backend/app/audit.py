from datetime import datetime

from sqlalchemy.orm import Session

from app.models import AuditEvent


def record(
    db: Session,
    *,
    org_id: int | None,
    actor_id: int | None,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    child_id: int | None = None,
    detail: dict | None = None,
    created_at: datetime | None = None,
) -> AuditEvent:
    """Append an audit event to the current transaction (caller commits).

    `detail` must never contain secrets or free-text clinical content: only
    identifiers and field names.
    """
    ev = AuditEvent(
        organization_id=org_id,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        child_id=child_id,
        detail=detail,
    )
    if created_at is not None:
        ev.created_at = created_at
    db.add(ev)
    return ev
