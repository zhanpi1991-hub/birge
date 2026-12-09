"""Child Space API. Every route depends on get_child_context: own profile only, consent required."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import audit, childspace, milo
from app.access import ChildContext, consent_granted, get_child_context
from app.db import get_db, utcnow
from app.models import CaseAssignment, FeelingCheckin, HelpRequest, ParentChild
from app.schemas_child import Achievements, CheckinIn, ChildHome, HelpIn, HelpOut, MiloIn, MiloInfo, MiloOut, TaskDetail
from app.serializers import today

router = APIRouter(prefix="/child", tags=["child"])


def _own_task(db: Session, ctx: ChildContext, task_id: int):
    for a in childspace.visible_activities(db, ctx.child.id):
        if a.id == task_id:
            return a
    # Same answer for "does not exist", "not yours" and "not approved for the child".
    raise HTTPException(status_code=404, detail="Task not found")


@router.get("/home", response_model=ChildHome)
def home(ctx: ChildContext = Depends(get_child_context), db: Session = Depends(get_db)):
    t = today()
    lang = ctx.principal.user.language
    acts = childspace.visible_activities(db, ctx.child.id)
    shown, later = childspace.todays_schedule(acts, t)
    open_help = db.scalars(
        select(HelpRequest)
        .where(HelpRequest.child_id == ctx.child.id, HelpRequest.status.in_(("open", "acknowledged")))
        .order_by(HelpRequest.id.desc())
    ).all()
    return ChildHome(
        as_of=t,
        display_name=ctx.child.display_name,
        language=ctx.principal.user.language,
        schedule=[childspace.task_item(a, t, lang) for a in shown],
        later_count=later,
        reminders=childspace.reminders(shown, utcnow(), lang),
        checkin_today=childspace.checkin_today(db, ctx.child.id, t),
        open_help=[HelpOut.model_validate(h) for h in open_help],
        achievements=childspace.achievements(acts, t),
        milo_enabled=consent_granted(db, ctx.child.id, "ai_companion"),
    )


@router.get("/tasks/{task_id}", response_model=TaskDetail)
def task(task_id: int, ctx: ChildContext = Depends(get_child_context), db: Session = Depends(get_db)):
    return childspace.task_detail(_own_task(db, ctx, task_id), today(), ctx.principal.user.language)


@router.post("/tasks/{task_id}/complete", response_model=TaskDetail)
def complete(task_id: int, ctx: ChildContext = Depends(get_child_context), db: Session = Depends(get_db)):
    a = _own_task(db, ctx, task_id)
    if a.status != "completed":
        a.status = "completed"
        a.completed_at = utcnow()
        a.completed_by_id = ctx.principal.id
        audit.record(
            db,
            org_id=ctx.principal.org_id,
            actor_id=ctx.principal.id,
            action="activity.complete",
            entity_type="activity",
            entity_id=a.id,
            child_id=ctx.child.id,
            detail={"by": "child"},
        )
        db.commit()
    return childspace.task_detail(a, today(), ctx.principal.user.language)


@router.get("/achievements", response_model=Achievements)
def get_achievements(ctx: ChildContext = Depends(get_child_context), db: Session = Depends(get_db)):
    return childspace.achievements(childspace.visible_activities(db, ctx.child.id), today())


@router.post("/checkin", status_code=201)
def checkin(data: CheckinIn, ctx: ChildContext = Depends(get_child_context), db: Session = Depends(get_db)):
    db.add(FeelingCheckin(child_id=ctx.child.id, feeling=data.feeling))
    audit.record(
        db,
        org_id=ctx.principal.org_id,
        actor_id=ctx.principal.id,
        action="child.checkin",
        entity_type="child",
        entity_id=ctx.child.id,
        child_id=ctx.child.id,
    )
    db.commit()
    return {"feeling": data.feeling}


@router.post("/help", response_model=HelpOut, status_code=201)
def ask_for_help(data: HelpIn, ctx: ChildContext = Depends(get_child_context), db: Session = Depends(get_db)):
    if data.activity_id is not None:
        _own_task(db, ctx, data.activity_id)
    if data.target == "parent":
        has_adult = db.scalar(select(ParentChild.id).where(ParentChild.child_id == ctx.child.id))
    else:
        has_adult = db.scalar(
            select(CaseAssignment.id).where(CaseAssignment.child_id == ctx.child.id, CaseAssignment.is_active.is_(True))
        )
    if not has_adult:
        raise HTTPException(status_code=409, detail="No trusted adult is set up for this choice")
    existing = db.scalar(
        select(HelpRequest).where(
            HelpRequest.child_id == ctx.child.id,
            HelpRequest.target == data.target,
            HelpRequest.status.in_(("open", "acknowledged")),
        )
    )
    if existing:  # asking twice must not flood the adults; the first request is still open
        return HelpOut.model_validate(existing)
    req = HelpRequest(child_id=ctx.child.id, activity_id=data.activity_id, target=data.target)
    db.add(req)
    db.flush()
    audit.record(
        db,
        org_id=ctx.principal.org_id,
        actor_id=ctx.principal.id,
        action="help.request",
        entity_type="help_request",
        entity_id=req.id,
        child_id=ctx.child.id,
        detail={"target": data.target},
    )
    db.commit()
    return HelpOut.model_validate(req)


@router.get("/milo", response_model=MiloInfo)
def milo_info(ctx: ChildContext = Depends(get_child_context), db: Session = Depends(get_db)):
    lang = ctx.principal.user.language
    return MiloInfo(
        enabled=consent_granted(db, ctx.child.id, "ai_companion"), disclosure=milo.DISCLOSURE.get(lang, milo.DISCLOSURE["en"])
    )


@router.post("/milo", response_model=MiloOut)
def milo_say(data: MiloIn, ctx: ChildContext = Depends(get_child_context), db: Session = Depends(get_db)):
    """Milo answers from the child's own approved tasks. Nothing the child typed is stored or repeated."""
    if not consent_granted(db, ctx.child.id, "ai_companion"):
        raise HTTPException(status_code=403, detail="Milo is not switched on for this account")
    if data.intent is None and not (data.message and data.message.strip()):
        raise HTTPException(status_code=422, detail="Choose a button or write a short message")
    lang = ctx.principal.user.language
    t = today()
    shown, _ = childspace.todays_schedule(childspace.visible_activities(db, ctx.child.id), t)
    plain = []
    for a in shown:
        if a.status == "completed":
            continue
        loc = childspace.localized(a, lang)
        steps = list(loc["steps"]) or ([loc["instructions"]] if loc["instructions"] else [])
        plain.append({"id": a.id, "title": loc["title"], "steps": steps})
    intent = data.intent or milo.classify(data.message or "")
    task = None
    if data.task_id is not None:
        task = next((x for x in plain if x["id"] == data.task_id), None)
        if task is None:
            _own_task(db, ctx, data.task_id)  # 404 for foreign or unapproved tasks
    reply = milo.respond(intent, lang, plain, t.toordinal(), task)
    audit.record(
        db,
        org_id=ctx.principal.org_id,
        actor_id=ctx.principal.id,
        action="milo.use",
        entity_type="child",
        entity_id=ctx.child.id,
        child_id=ctx.child.id,
        detail={"intent": reply.intent, "safety": reply.safety},  # never the message text
    )
    db.commit()
    return MiloOut(
        intent=reply.intent,
        text=reply.text,
        action=reply.action,
        task_id=reply.task_id,
        safety=reply.safety,
        disclosure=milo.DISCLOSURE.get(lang, milo.DISCLOSURE["en"]),
    )
