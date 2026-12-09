"""Report builder endpoints (specialists and administrators). Parents read approved reports via family_hub."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app import audit
from app import reports as rp
from app.access import Principal, child_for, child_for_clinical_write, get_principal, require_roles
from app.db import get_db, utcnow
from app.models import ChildProfile, Report
from app.routers.intelligence import Records, _insights, _latest_reviews, _period
from app.schemas import In
from app.serializers import today

router = APIRouter(tags=["reports"])
NOT_IN_CASE = {
    "observation_ids": "Some selected observation ids do not belong to this case",
    "milestone_ids": "Some selected milestone ids do not belong to this case",
}


class FollowUpIn(In):
    text: str = Field(min_length=1, max_length=500)
    due: date | None = None
    family_visible: bool = False


class GoalTextIn(In):
    specialist: str | None = Field(default=None, max_length=2000)
    family: str | None = Field(default=None, max_length=1000)


class EditsIn(In):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    interpretation: str | None = Field(default=None, max_length=4000)
    limitations_note: str | None = Field(default=None, max_length=2000)
    family_summary: str | None = Field(default=None, max_length=2000)
    goal_texts: dict[str, GoalTextIn] | None = None
    follow_ups: list[FollowUpIn] | None = Field(default=None, max_length=20)


class ReportCreate(In):
    title: str | None = Field(default=None, max_length=200)
    period_from: date | None = None
    period_to: date | None = None
    evidence_days: int = Field(default=21, ge=7, le=90)
    goal_ids: list[int] | None = Field(default=None, max_length=100)
    observation_ids: list[int] | None = Field(default=None, max_length=500)
    milestone_ids: list[int] | None = Field(default=None, max_length=500)
    insight_keys: list[str] | None = Field(default=None, max_length=50)


class ApproveIn(In):
    confirm: bool
    share_with_family: bool = False


class SharingIn(In):
    shared: bool


def _as_input(selection: dict) -> dict:
    """Turns a stored selection back into generation input: evidence that was chosen automatically is chosen again."""
    auto = selection.get("auto", {})
    out = {"goal_ids": selection["goal_ids"]}
    for k in ("observation_ids", "milestone_ids", "insight_keys"):
        out[k] = None if auto.get(k) else selection.get(k)
    out["auto"] = auto
    return out


def _generate(
    db: Session, child: ChildProfile, per, evidence_days: int, sel_in: dict, *, lenient: bool = False
) -> tuple[dict, dict]:
    """Returns (selection, snapshot). Every selected id is checked against this child's own records."""
    rec = Records(db, child)
    valid = {
        "goal_ids": {g.id for g in rec.goals if g.plan_status != "archived"},
        "observation_ids": {o.id for o in rec.obs},
        "milestone_ids": {m.id for m in rec.miles},
    }
    chosen = sel_in.get("goal_ids")
    if lenient and chosen is not None:  # a goal may have been archived since the draft was made
        chosen = [g for g in chosen if g in valid["goal_ids"]]
    if chosen is not None and set(chosen) - valid["goal_ids"]:
        raise HTTPException(status_code=422, detail="Some selected goal ids do not belong to this case")
    default = rp.default_selection(rec, per, sorted(set(chosen)) if chosen is not None else None)
    sel = {"goal_ids": default["goal_ids"]}
    for k in ("observation_ids", "milestone_ids"):
        wanted = sel_in.get(k)
        if wanted is None:
            sel[k] = default[k]
        else:
            if lenient:
                wanted = [w for w in wanted if w in valid[k]]
            if set(wanted) - valid[k]:
                raise HTTPException(status_code=422, detail=NOT_IN_CASE[k])
            sel[k] = sorted(set(wanted))
    insights = _insights(rec, per, evidence_days)
    reviews = _latest_reviews(db, child.id)
    reviewed_keys = [i["key"] for i in insights if i["key"] in reviews]
    keys = sel_in.get("insight_keys")
    if keys is None:
        keys = reviewed_keys
    elif lenient:
        keys = [k for k in keys if k in reviewed_keys]
    elif set(keys) - set(reviewed_keys):
        raise HTTPException(status_code=422, detail="Only insights that a specialist has reviewed can be included")
    sel["insight_keys"] = sorted(set(keys))
    sel["auto"] = {k: sel_in.get(k) is None for k in ("observation_ids", "milestone_ids", "insight_keys")}
    snap = rp.build_snapshot(
        rec=rec,
        per=per,
        evidence_days=evidence_days,
        selection=sel,
        insights=insights,
        reviews=reviews,
        today=today(),
        visible_goals=rp.family_goal_ids(db, child),
        generated_at=utcnow(),
    )
    return sel, snap


def _empty_edits(snapshot: dict) -> dict:
    return {
        "interpretation": None,
        "limitations_note": None,
        "family_summary": None,
        "goal_texts": {},
        "follow_ups": [
            {"text": i["review"]["follow_up"], "due": i["review"]["follow_up_due"], "family_visible": False}
            for i in snapshot["insights"]
            if i["review"]["follow_up"]
        ],
    }


def _editable_report(db: Session, p: Principal, report_id: int) -> tuple[Report, ChildProfile]:
    r, _ = _staff_report(db, p, report_id)
    child = child_for_clinical_write(db, p, r.child_id)
    if r.created_by_id != p.id:
        raise HTTPException(status_code=404, detail="Report not found")
    return r, child


def _staff_report(db: Session, p: Principal, report_id: int) -> tuple[Report, ChildProfile]:
    r = db.get(Report, report_id)
    if r is None or r.organization_id != p.org_id:
        raise HTTPException(status_code=404, detail="Report not found")
    try:
        child = child_for(db, p, r.child_id)
    except HTTPException as e:
        if e.status_code == 404:
            raise HTTPException(status_code=404, detail="Report not found") from None
        raise
    if r.status == "draft" and r.created_by_id != p.id:  # drafts are private to their author
        raise HTTPException(status_code=404, detail="Report not found")
    return r, child


def _meta(r: Report) -> dict:
    return {
        "id": r.id,
        "child_id": r.child_id,
        "title": r.title,
        "status": r.status,
        "period": {"from": r.period_from, "to": r.period_to},
        "created_by": r.created_by.full_name,
        "created_at": r.created_at,
        "updated_at": r.updated_at,
        "approved_by": r.approved_by.full_name if r.approved_by else None,
        "approved_at": r.approved_at,
        "shared_with_family": r.shared_with_family,
        "shared_at": r.shared_at,
    }


def _detail(db: Session, r: Report, child: ChildProfile, p: Principal) -> dict:
    out = _meta(r) | {
        "child": {"id": child.id, "case_code": child.case_code, "display_name": child.display_name},
        "evidence_days": r.evidence_days,
        "selection": r.selection,
        "snapshot": r.snapshot,
        "edits": r.edits,
        "can_edit": r.status == "draft" and r.created_by_id == p.id and p.role == "specialist",
        "stale": False,
    }
    if r.status == "approved":
        out["family_preview"] = r.family_content
    else:
        out["family_preview"] = rp.build_family_content(
            snapshot=r.snapshot, edits=r.edits, title=r.title, approved_at=None, approved_by=r.created_by.full_name
        )
        _, fresh = _generate(
            db, child, _period(r.period_from, r.period_to), r.evidence_days, _as_input(r.selection), lenient=True
        )
        out["stale"] = fresh["fingerprint"] != r.snapshot["fingerprint"]
    return out


def _load(db: Session, report_id: int) -> Report:
    db.expire_all()  # the session keeps loaded objects after commit; re-read so relationships are current
    return db.scalars(
        select(Report).where(Report.id == report_id).options(selectinload(Report.created_by), selectinload(Report.approved_by))
    ).one()


@router.get("/children/{child_id}/reports")
def list_reports(child_id: int, p: Principal = Depends(require_roles("admin", "specialist")), db: Session = Depends(get_db)):
    child = child_for(db, p, child_id)
    rows = db.scalars(
        select(Report)
        .where(Report.child_id == child.id)
        .options(selectinload(Report.created_by), selectinload(Report.approved_by))
        .order_by(Report.id.desc())
    ).all()
    return [_meta(r) for r in rows if r.status == "approved" or r.created_by_id == p.id]


@router.post("/children/{child_id}/reports", status_code=201)
def create_report(child_id: int, data: ReportCreate, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    child = child_for_clinical_write(db, p, child_id)
    per = _period(data.period_from, data.period_to)
    sel, snap = _generate(
        db, child, per, data.evidence_days, data.model_dump(exclude={"title", "period_from", "period_to", "evidence_days"})
    )
    r = Report(
        organization_id=p.org_id,
        child_id=child.id,
        title=data.title or f"Support report {per.start.isoformat()} – {per.end.isoformat()}",
        period_from=per.start,
        period_to=per.end,
        evidence_days=data.evidence_days,
        status="draft",
        selection=sel,
        snapshot=snap,
        edits=_empty_edits(snap),
        created_by_id=p.id,
    )
    db.add(r)
    db.flush()
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="report.create",
        entity_type="report",
        entity_id=r.id,
        child_id=child.id,
        detail={"from": per.start.isoformat(), "to": per.end.isoformat(), "goals": len(sel["goal_ids"])},
    )
    db.commit()
    return _detail(db, _load(db, r.id), child, p)


@router.get("/reports/{report_id}")
def get_report(report_id: int, p: Principal = Depends(require_roles("admin", "specialist")), db: Session = Depends(get_db)):
    r, child = _staff_report(db, p, report_id)
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="report.read",
        entity_type="report",
        entity_id=r.id,
        child_id=child.id,
        detail={"status": r.status},
    )
    db.commit()
    return _detail(db, _load(db, r.id), child, p)


@router.patch("/reports/{report_id}")
def edit_report(report_id: int, data: EditsIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r, child = _editable_report(db, p, report_id)
    if r.status != "draft":
        raise HTTPException(status_code=409, detail="An approved report cannot be edited")
    fields = data.model_dump(exclude_unset=True)
    goal_ids = {str(i) for i in r.selection["goal_ids"]}
    if "goal_texts" in fields and fields["goal_texts"] is not None and set(fields["goal_texts"]) - goal_ids:
        raise HTTPException(status_code=422, detail="Goal text can only be written for goals included in the report")
    edits = dict(r.edits)
    for k, v in fields.items():
        if k == "title":
            if v:
                r.title = v
        elif k == "follow_ups":
            edits[k] = [
                {"text": f["text"], "due": f.get("due"), "family_visible": f.get("family_visible", False)} for f in (v or [])
            ]
        else:
            edits[k] = v if v is not None else ({} if k == "goal_texts" else None)
    r.edits = rp.jsonable(edits)
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="report.edit",
        entity_type="report",
        entity_id=r.id,
        child_id=child.id,
        detail={"fields": sorted(fields)},  # field names only, never the text
    )
    db.commit()
    return _detail(db, _load(db, r.id), child, p)


@router.post("/reports/{report_id}/refresh")
def refresh_report(report_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    """Re-reads the records for a draft. The specialist's own text is kept."""
    r, child = _editable_report(db, p, report_id)
    if r.status != "draft":
        raise HTTPException(status_code=409, detail="An approved report cannot be refreshed")
    sel, snap = _generate(db, child, _period(r.period_from, r.period_to), r.evidence_days, _as_input(r.selection), lenient=True)
    r.selection, r.snapshot = sel, snap
    audit.record(
        db, org_id=p.org_id, actor_id=p.id, action="report.refresh", entity_type="report", entity_id=r.id, child_id=child.id
    )
    db.commit()
    return _detail(db, _load(db, r.id), child, p)


@router.post("/reports/{report_id}/approve")
def approve_report(report_id: int, data: ApproveIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r, child = _editable_report(db, p, report_id)
    if r.status != "draft":
        raise HTTPException(status_code=409, detail="This report is already approved")
    if not data.confirm:
        raise HTTPException(status_code=422, detail="Approval must be confirmed")
    detail = _detail(db, _load(db, r.id), child, p)
    if detail["stale"]:
        raise HTTPException(
            status_code=409, detail="Records have changed since this draft was generated. Refresh the draft and review it again"
        )
    if data.share_with_family and not (r.edits.get("family_summary") or "").strip():
        raise HTTPException(status_code=422, detail="Write a summary for the family before sharing")
    now = utcnow()
    r.status, r.approved_by_id, r.approved_at = "approved", p.id, now
    r.family_content = rp.build_family_content(
        snapshot=r.snapshot, edits=r.edits, title=r.title, approved_at=now, approved_by=p.user.full_name
    )
    if data.share_with_family:
        r.shared_with_family, r.shared_at = True, now
    audit.record(
        db,
        org_id=p.org_id,
        actor_id=p.id,
        action="report.approve",
        entity_type="report",
        entity_id=r.id,
        child_id=child.id,
        detail={"shared_with_family": data.share_with_family},
    )
    db.commit()
    return _detail(db, _load(db, r.id), child, p)


@router.post("/reports/{report_id}/sharing")
def set_sharing(report_id: int, data: SharingIn, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r, _ = _staff_report(db, p, report_id)
    child = child_for_clinical_write(db, p, r.child_id)
    if r.status != "approved":
        raise HTTPException(status_code=409, detail="Only an approved report can be shared")
    if data.shared and not ((r.family_content or {}).get("summary") or "").strip():
        raise HTTPException(status_code=422, detail="This report has no family summary to share")
    if r.shared_with_family != data.shared:
        r.shared_with_family = data.shared
        r.shared_at = utcnow() if data.shared else None
        audit.record(
            db,
            org_id=p.org_id,
            actor_id=p.id,
            action="report.share" if data.shared else "report.unshare",
            entity_type="report",
            entity_id=r.id,
            child_id=child.id,
        )
        db.commit()
    return _detail(db, _load(db, r.id), child, p)


@router.delete("/reports/{report_id}", status_code=204)
def delete_draft(report_id: int, p: Principal = Depends(get_principal), db: Session = Depends(get_db)):
    r, child = _editable_report(db, p, report_id)
    if r.status != "draft":
        raise HTTPException(status_code=409, detail="An approved report cannot be deleted")
    audit.record(
        db, org_id=p.org_id, actor_id=p.id, action="report.delete", entity_type="report", entity_id=r.id, child_id=child.id
    )
    db.delete(r)
    db.commit()


@router.post("/reports/{report_id}/print-log", status_code=204)
def log_print(report_id: int, p: Principal = Depends(require_roles("admin", "specialist")), db: Session = Depends(get_db)):
    """Records that someone printed or saved the report as PDF (the browser does the printing)."""
    r, child = _staff_report(db, p, report_id)
    audit.record(
        db, org_id=p.org_id, actor_id=p.id, action="report.print", entity_type="report", entity_id=r.id, child_id=child.id
    )
    db.commit()
