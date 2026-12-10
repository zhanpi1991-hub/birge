"""Deterministic synthetic demo data. ALL people and records here are fictional.

Usage:  python -m app.seed [--reset [--yes]]   (--reset asks for confirmation unless --yes)
Dates are expressed as offsets from a reference date (today, or BIRGE_SEED_REFERENCE_DATE)
so the demo always has realistic overdue / upcoming items; the structure is identical every run.
"""

import sys
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import audit
from app.config import get_settings
from app.db import Base, SessionLocal
from app.models import (
    Activity,
    ActivityFeedback,
    CaseAssignment,
    ChildProfile,
    ConsentRecord,
    Goal,
    GoalMilestone,
    Membership,
    Organization,
    ParentChild,
    PlanSpecialist,
    SessionObservation,
    SupportPlan,
    User,
)
from app.security import hash_password
from app.serializers import today as almaty_today

DEMO_PASSWORD = "BirgeDemo2026!"  # synthetic demo accounts only
ACCOUNTS = {
    "admin": ("admin@birge.demo", "Dana Seitkali"),
    "specialist1": ("aigerim@birge.demo", "Aigerim Sadykova"),
    "specialist2": ("daniyar@birge.demo", "Daniyar Kenzhebek"),
    "parent1": ("madina@birge.demo", "Madina Abenova"),
    "parent2": ("timur@birge.demo", "Timur Bekov"),
    "parent3": ("aliya@birge.demo", "Aliya Nurgali"),
    "other_admin": ("admin@other.demo", "Other Org Admin"),
    "other_specialist": ("spec@other.demo", "Other Org Specialist"),
}


def reference_date() -> date:
    ref = get_settings().seed_reference_date
    return date.fromisoformat(ref) if ref else almaty_today()


def reset(db: Session) -> None:
    for table in reversed(Base.metadata.sorted_tables):
        db.execute(delete(table))
    db.commit()


def seed(db: Session, ref: date | None = None) -> dict[str, int]:
    """Create the demo dataset in an empty database. Returns {key: user_id} for accounts."""
    if db.scalar(select(Organization.id).limit(1)):
        raise RuntimeError("Database is not empty; run with --reset first")
    T = ref or reference_date()

    def d(offset: int) -> date:
        return T + timedelta(days=offset)

    def ts(offset: int, hour: int = 10) -> datetime:  # Almaty local time -> UTC
        return datetime(*(T + timedelta(days=offset)).timetuple()[:3], hour, 0, tzinfo=UTC) - timedelta(hours=5)

    pw = hash_password(DEMO_PASSWORD)
    org = Organization(name="Aq Zhol Inclusive Support Center (synthetic demo)")
    other = Organization(name="Other Center (isolation test org)")
    db.add_all([org, other])
    db.flush()

    users: dict[str, User] = {}
    roles = {
        "admin": "admin",
        "specialist1": "specialist",
        "specialist2": "specialist",
        "parent1": "parent",
        "parent2": "parent",
        "parent3": "parent",
        "other_admin": "admin",
        "other_specialist": "specialist",
    }
    for key, (email, name) in ACCOUNTS.items():
        u = User(email=email, full_name=name, password_hash=pw)
        db.add(u)
        db.flush()
        o = other if key.startswith("other") else org
        db.add(Membership(user_id=u.id, organization_id=o.id, role=roles[key]))
        users[key] = u
    admin, s1, s2 = users["admin"], users["specialist1"], users["specialist2"]
    p1, p2, p3 = users["parent1"], users["parent2"], users["parent3"]

    def child(code, name, age, status, specs, parents, notes, consents, org_=org):
        c = ChildProfile(
            organization_id=org_.id, case_code=code, display_name=name, age_range=age, status=status, admin_notes=notes
        )
        db.add(c)
        db.flush()
        for s in specs:
            db.add(CaseAssignment(child_id=c.id, specialist_id=s.id))
        for p in parents:
            db.add(ParentChild(child_id=c.id, parent_id=p.id, relationship_label="parent/guardian"))
        for ctype, st in consents.items():
            db.add(
                ConsentRecord(
                    child_id=c.id,
                    consent_type=ctype,
                    status=st,
                    recorded_by_id=admin.id,
                    parent_id=parents[0].id if parents and st == "granted" else None,
                    granted_at=ts(-60) if st == "granted" else None,
                    note="Synthetic demo consent record",
                )
            )
        return c

    granted = {"data_processing": "granted", "parent_portal_access": "granted"}
    c1 = child(
        "BRG-0001",
        "Learner A",
        "6-8",
        "active",
        [s1, s2],
        [p1],
        "Synthetic demo case. Referred by school inclusion coordinator.",
        granted,
    )
    c2 = child(
        "BRG-0002", "Learner B", "9-11", "active", [s2], [p2], "Synthetic demo case. Weekly family check-in preferred.", granted
    )
    c3 = child(
        "BRG-0003",
        "Learner C",
        "6-8",
        "active",
        [s1],
        [p3],
        "Synthetic demo case. Parent portal consent still to be collected.",
        {"data_processing": "granted", "parent_portal_access": "pending"},
    )
    c4 = child(
        "BRG-0004",
        "Learner D",
        "12-14",
        "active",
        [s2],
        [],
        "Synthetic demo case. Intake in progress; parent not yet associated.",
        {"data_processing": "pending", "parent_portal_access": "pending"},
    )
    c5 = child(
        "BRG-0005",
        "Learner E",
        "9-11",
        "paused",
        [s1],
        [p2],
        "Synthetic demo case. Support paused during family relocation.",
        granted,
    )
    oc = child(
        "BRG-9001",
        "Other Org Learner",
        "6-8",
        "active",
        [users["other_specialist"]],
        [],
        "Belongs to a different organization (isolation test).",
        granted,
        org_=other,
    )

    def plan(c, title, desc, status, review, specs, by):
        pl = SupportPlan(
            organization_id=c.organization_id,
            child_id=c.id,
            title=title,
            description=desc,
            status=status,
            review_date=review,
            created_by_id=by.id,
            created_at=ts(-45),
        )
        db.add(pl)
        db.flush()
        for s in specs:
            db.add(PlanSpecialist(plan_id=pl.id, specialist_id=s.id))
        return pl

    def goal(pl, title, desc, outcome, baseline, target, status, review, approved, notes=()):
        g = Goal(
            plan_id=pl.id,
            title=title,
            description=desc,
            expected_outcome=outcome,
            baseline=baseline,
            target_milestone=target,
            status=status,
            review_date=review,
            approved_for_parent=approved,
        )
        db.add(g)
        db.flush()
        for st, note, at, by in notes:
            db.add(GoalMilestone(goal_id=g.id, status=st, note=note, recorded_at=at, recorded_by_id=by.id))
        return g

    def act(pl, g, title, instr, assignee, due, status="pending", completed=None, by=s1):
        a = Activity(
            plan_id=pl.id,
            goal_id=g.id if g else None,
            title=title,
            instructions=instr,
            assignee_id=assignee.id if assignee else None,
            due_date=due,
            status=status,
            created_by_id=by.id,
            created_at=ts(-30),
            completed_at=completed,
            completed_by_id=(assignee.id if completed and assignee else None),
        )
        db.add(a)
        db.flush()
        return a

    def fb(a, author, text, at):
        db.add(ActivityFeedback(activity_id=a.id, author_id=author.id, content=text, created_at=at))

    def obs(c, pl, g, by, offset, performed, text, follow):
        db.add(
            SessionObservation(
                plan_id=pl.id,
                child_id=c.id,
                goal_id=g.id if g else None,
                specialist_id=by.id,
                session_date=d(offset),
                activities_performed=performed,
                observations=text,
                follow_up=follow,
                created_at=ts(offset, 15),
            )
        )

    # ---------------- Plan 1: Learner A
    pl1 = plan(
        c1,
        "Communication and classroom participation plan",
        "Coordinated plan across school and home to build everyday communication routines.",
        "active",
        d(9),
        [s1, s2],
        s1,
    )
    g1 = goal(
        pl1,
        "Follows two-step classroom instructions",
        "Learner responds to short two-step spoken instructions during routine activities.",
        "Follows a two-step instruction without a repeated prompt in most routine situations.",
        "Follows one-step instructions with a gesture prompt in about 3 of 5 observed opportunities (teacher note).",
        "Follows two-step instructions with at most one prompt in 4 of 5 opportunities.",
        "in_progress",
        d(9),
        True,
        [
            ("in_progress", "Started with visual cue cards; first consistent responses seen in small-group time.", ts(-20), s1),
            (
                "in_progress",
                "Fewer repeated prompts needed during morning routine. Still needs support in noisy settings.",
                ts(-6),
                s1,
            ),
        ],
    )
    g2 = goal(
        pl1,
        "Initiates greetings with peers",
        "Learner greets familiar peers at arrival time.",
        "Initiates a greeting without adult prompting.",
        "Greets only when an adult prompts (teacher note).",
        "Initiates a greeting unprompted on 4 of 5 school days.",
        "milestone_reached",
        None,
        True,
        [
            ("in_progress", "Practising greeting scripts with a peer buddy.", ts(-40), s1),
            ("milestone_reached", "Documented: greeted peers unprompted on 4 of 5 observed days this fortnight.", ts(-12), s1),
        ],
    )
    g3 = goal(
        pl1,
        "Uses a visual schedule to move between activities",
        "Learner checks the picture schedule at transitions.",
        "Transitions with reduced adult reminders.",
        "Needs verbal reminders at most transitions.",
        "Checks the schedule independently at 3 of 4 transitions.",
        "in_progress",
        d(-3),
        True,
        [("in_progress", "Schedule introduced at home and in class; home use is inconsistent.", ts(-25), s2)],
    )
    goal(
        pl1,
        "Requests a break using a card",
        "Draft goal under discussion with the family.",
        "Uses a break card when overwhelmed.",
        None,
        "Uses card with a single prompt.",
        "not_started",
        d(21),
        False,
    )

    a = act(
        pl1,
        g1,
        "Two-step instruction game at breakfast",
        "Give two short instructions in a row (e.g. 'get the cup, then put it on the table'). Note how many needed a repeat.",
        p1,
        d(-18),
        "completed",
        ts(-17, 9),
    )
    fb(a, p1, "Went well on most days; needed a repeat when the TV was on.", ts(-17, 9))
    a = act(
        pl1,
        g1,
        "Instruction cue cards at home",
        "Use the cue cards for 5 minutes after school.",
        p1,
        d(-9),
        "completed",
        ts(-9, 17),
    )
    fb(a, p1, "Enjoyed the picture cards. Struggled when tired.", ts(-9, 17))
    act(pl1, g1, "Weekly two-step practice (week 3)", "Repeat the instruction game three times this week.", p1, d(-4), "pending")
    act(
        pl1,
        g2,
        "Greeting practice with peer buddy",
        "Peer buddy visits at arrival; coach a simple greeting.",
        s2,
        d(-10),
        "completed",
        ts(-11, 8),
        by=s2,
    )
    a = act(
        pl1,
        g3,
        "Set up picture schedule on the fridge",
        "Place the four-step morning schedule where the learner can reach it.",
        p1,
        d(-24),
        "completed",
        ts(-22, 18),
    )
    fb(a, p1, "Done. We moved it lower so it is at eye level.", ts(-22, 18))
    act(
        pl1,
        g3,
        "Review schedule use at home (photo or note)",
        "Write a short note on how many transitions used the schedule this week.",
        p1,
        d(2),
        "pending",
    )
    act(
        pl1, g3, "Introduce transition timer in class", "Trial a visual timer at two transitions.", s2, d(5), "in_progress", by=s2
    )
    act(pl1, None, "Parent-specialist check-in call", "15-minute call to review the plan.", s1, d(-6), "cancelled")

    obs(
        c1,
        pl1,
        g1,
        s1,
        -20,
        "Cue cards; two-step instruction game",
        "Learner responded to 3 of 5 two-step instructions after one prompt. Attention drifted near the window.",
        "Try seating away from the window next session.",
    )
    obs(
        c1,
        pl1,
        g2,
        s2,
        -12,
        "Greeting practice with peer buddy",
        "Greeted the buddy first in 4 of 5 trials; smiled and made eye contact briefly.",
        "Discuss moving the milestone to documented status at the next review.",
    )
    obs(
        c1,
        pl1,
        g3,
        s2,
        -3,
        "Visual schedule walk-through",
        "Used the schedule at 2 of 4 transitions with a gesture prompt. Home use inconsistent per parent note.",
        "Agree one consistent cue with the family; review goal this week.",
    )

    # ---------------- Plan 2: Learner B
    pl2 = plan(
        c2,
        "Reading routines and self-regulation plan",
        "Short daily routines to support reading confidence and calm transitions.",
        "active",
        d(30),
        [s2],
        s2,
    )
    h1 = goal(
        pl2,
        "Reads a short passage aloud with support",
        "Learner reads a 4-5 sentence passage with a partner.",
        "Reads aloud with fewer stops for help.",
        "Stops to ask for help roughly every 2 sentences.",
        "Stops no more than once per passage.",
        "in_progress",
        d(30),
        True,
        [("in_progress", "Paired reading started; learner chooses the book.", ts(-14), s2)],
    )
    h2 = goal(
        pl2,
        "Uses a calming strategy when frustrated",
        "Learner chooses one strategy from a card set.",
        "Selects a strategy before leaving the task.",
        "Leaves the task about 3 times per session.",
        "Uses a strategy and stays in the room in 4 of 5 sessions.",
        "needs_review",
        d(7),
        True,
        [("needs_review", "Strategy use improved; family reports different outcomes at home. Review together.", ts(-4), s2)],
    )
    h3 = goal(
        pl2,
        "Packs school bag using a checklist",
        "Checklist routine at home.",
        "Packs the bag independently.",
        "Needs reminders for each item.",
        "Completes the checklist with one reminder.",
        "not_started",
        d(40),
        True,
    )
    a = act(
        pl2,
        h1,
        "Paired reading, 10 minutes",
        "Read together at bedtime; learner reads every second sentence.",
        p2,
        d(-8),
        "completed",
        ts(-8, 20),
        by=s2,
    )
    fb(a, p2, "Read 3 of the 5 nights. Asked for help less on the last two.", ts(-8, 20))
    act(pl2, h1, "Paired reading, week 2", "Repeat the routine.", p2, d(-5), "pending", by=s2)
    act(pl2, h2, "Choose and decorate strategy cards", "Make the card set together.", p2, d(-2), "pending", by=s2)
    act(pl2, h2, "Log strategy use for one week", "Tick when a strategy card is used.", p2, d(4), "pending", by=s2)
    act(pl2, h3, "Create packing checklist", "Draft with the learner.", p2, d(10), "pending", by=s2)
    obs(
        c2,
        pl2,
        h1,
        s2,
        -14,
        "Paired reading",
        "Read 4 sentences before asking for help; chose a book about animals.",
        "Increase passage length gradually.",
    )
    obs(
        c2,
        pl2,
        h2,
        s2,
        -4,
        "Strategy card trial",
        "Used a card in 2 of 3 frustrating moments; stayed in the room.",
        "Share the card set with home.",
    )

    # ---------------- Plan 3: Learner C (draft) and Plan 5: Learner E (on hold)
    pl3 = plan(
        c3, "Initial support plan (draft)", "Draft pending family consent for the parent portal.", "draft", d(45), [s1], s1
    )
    goal(
        pl3,
        "Participates in circle time",
        "Draft goal.",
        "Joins circle time for 5 minutes.",
        "Joins for under 2 minutes.",
        "Joins for 5 minutes with one prompt.",
        "not_started",
        d(45),
        False,
    )
    pl5 = plan(c5, "Learner E support plan (on hold)", "Paused during family relocation.", "on_hold", d(60), [s1], s1)
    goal(
        pl5,
        "Follows a morning routine",
        "Goal on hold.",
        "Completes routine steps.",
        None,
        "Completes 4 of 5 steps.",
        "in_progress",
        d(60),
        True,
        [("in_progress", "Routine established before relocation.", ts(-35), s1)],
    )

    # ---------------- Audit history (synthetic)
    for off, actor, action, et, eid, cid in [
        (-60, admin, "child.create", "child", c1.id, c1.id),
        (-60, admin, "consent.granted", "consent", None, c1.id),
        (-45, s1, "plan.create", "plan", pl1.id, c1.id),
        (-30, s1, "activity.create", "activity", None, c1.id),
        (-12, s2, "goal.milestone", "goal", g2.id, c1.id),
        (-1, admin, "report.generate", "child", c1.id, c1.id),
    ]:
        audit.record(
            db,
            org_id=org.id,
            actor_id=actor.id,
            action=action,
            entity_type=et,
            entity_id=eid,
            child_id=cid,
            detail={"synthetic_seed": True},
            created_at=ts(off, 11),
        )
    db.commit()
    _ = (p3, c4, oc, h3)
    return {k: u.id for k, u in users.items()}


def _guard_not_production() -> None:
    env = get_settings().environment
    if env not in ("development", "demo"):
        raise SystemExit(
            f"Refusing to run: BIRGE_ENVIRONMENT is {env!r}. The seed script creates demo accounts "
            "with a public password and runs only with BIRGE_ENVIRONMENT=development or demo, never against production."
        )


def _confirm_reset(db: Session, assume_yes: bool) -> None:
    from sqlalchemy import func
    from sqlalchemy.engine import make_url

    from app.models import ChildProfile, User

    target = make_url(get_settings().database_url)
    target = target.render_as_string(hide_password=True)
    try:
        users = db.scalar(select(func.count(User.id)))
        children = db.scalar(select(func.count(ChildProfile.id)))
        summary = f"{users} users and {children} child profiles"
    except Exception:
        db.rollback()
        summary = "all rows"
    print(f"--reset will DELETE ALL DATA ({summary}) in: {target}")
    if assume_yes:
        return
    if input("Type RESET to continue: ").strip() != "RESET":
        raise SystemExit("Aborted. Nothing was changed.")


def _confirm_hosted_demo_target() -> None:
    """In the hosted demo environment the target is a remote database: the operator must type its name back."""
    from sqlalchemy.engine import make_url

    if get_settings().environment != "demo":
        return
    name = make_url(get_settings().database_url).database or ""
    given = sys.argv[sys.argv.index("--confirm-database") + 1] if "--confirm-database" in sys.argv[:-1] else ""
    if not name or given != name:
        raise SystemExit("Refusing to seed the hosted demo database: pass --confirm-database <exact database name>.")


if __name__ == "__main__":
    _guard_not_production()
    _confirm_hosted_demo_target()
    with SessionLocal() as session:
        if "--reset" in sys.argv:
            _confirm_reset(session, assume_yes="--yes" in sys.argv)
            reset(session)
        seed(session)
        from app import seed_v2

        seed_v2.run(session)
        seed_v2.run_reports_demo(session)
    print("Seeded synthetic demo data. Demo password for all accounts:", DEMO_PASSWORD)
