"""BIRGE 2.0 synthetic demo additions. Fictional children and families only; no real data.

Run after the base seed (python -m app.seed does this). Adds child accounts, child-visible daily routines
with history, check-ins, observations, notes, sessions and two more profiles with different scenarios:
  A  BRG-0001  steady engagement, Milo enabled          B  BRG-0002  uneven completion, Milo switched off
  F  BRG-0006  data gaps / warnings                      G  BRG-0007  new case, consents pending (child space off)
"""

from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Activity,
    ActivityFeedback,
    CaseAssignment,
    ChildAccount,
    ChildProfile,
    ConsentRecord,
    FeelingCheckin,
    Goal,
    HelpRequest,
    Membership,
    Organization,
    ParentChild,
    PlanSpecialist,
    ReportNote,
    ScheduledSession,
    SessionObservation,
    SupportPlan,
    User,
)
from app.security import hash_password

ACCOUNTS_V2 = {
    "parent4": ("bakyt@birge.demo", "Bakyt Omarov", "parent"),
    "child_a": ("child.a@birge.demo", "Learner A", "child"),
    "child_b": ("child.b@birge.demo", "Learner B", "child"),
    "child_f": ("child.f@birge.demo", "Learner F", "child"),
    "child_g": ("child.g@birge.demo", "Learner G", "child"),
}
# One quick account per role for the demo switcher (all synthetic).
DEMO_SWITCH = [
    ("admin@birge.demo", "admin"),
    ("aigerim@birge.demo", "specialist"),
    ("madina@birge.demo", "parent"),
    ("child.a@birge.demo", "child"),
]

HOUR = {"morning": 8, "afternoon": 15, "evening": 19}
TR = {
    "morning": {
        "ru": {"title": "Утренние дела", "steps": ["Проснуться", "Умыться", "Почистить зубы", "Одеться", "Позавтракать"]},
        "kk": {"title": "Таңертеңгі істер", "steps": ["Ояну", "Жуыну", "Тіс тазалау", "Киіну", "Таңғы ас ішу"]},
    },
    "evening": {
        "ru": {
            "title": "Вечерние дела",
            "steps": ["Убрать игрушки", "Принять душ", "Почистить зубы", "Надеть пижаму", "Лечь спать"],
        },
        "kk": {"title": "Кешкі істер", "steps": ["Ойыншықтарды жинау", "Душ қабылдау", "Тіс тазалау", "Пижама киіну", "Ұйықтау"]},
    },
    "greet": {
        "ru": {
            "title": "Поздороваться с одноклассником",
            "steps": ["Найди одноклассника", "Посмотри на него", "Скажи «Привет!»", "Улыбнись"],
        },
        "kk": {"title": "Сыныптасқа сәлем беру", "steps": ["Сыныптасыңды тап", "Оған қара", "«Сәлем!» деп айт", "Күл"]},
    },
    "book": {
        "ru": {
            "title": "Прочитать короткую книжку с картинками",
            "steps": ["Выбери книжку", "Сядь удобно", "Прочитай вместе со взрослым", "Положи книжку на место"],
        },
        "kk": {
            "title": "Суретті қысқа кітап оқу",
            "steps": ["Кітап таңда", "Ыңғайлы отыр", "Ересек адаммен бірге оқы", "Кітапты орнына қой"],
        },
    },
    "bag": {
        "ru": {
            "title": "Собрать сумку на завтра",
            "steps": ["Достань тетради", "Положи пенал", "Положи бутылку воды", "Застегни сумку"],
        },
        "kk": {
            "title": "Ертеңге сөмкені жинау",
            "steps": ["Дәптерлерді ал", "Қалам қапты сал", "Су бөтелкесін сал", "Сөмкені жап"],
        },
    },
}
TASKS = {
    "morning": (
        "Morning routine",
        "sun",
        "morning",
        ["Wake up", "Wash your face", "Brush your teeth", "Get dressed", "Eat breakfast"],
    ),
    "evening": (
        "Evening routine",
        "moon",
        "evening",
        ["Tidy the toys", "Have a shower", "Brush your teeth", "Put on pajamas", "Go to bed"],
    ),
    "greet": ("Say hello to a classmate", "hand", "afternoon", ["Find a classmate", "Look at them", "Say “Hello!”", "Smile"]),
    "book": (
        "Read a short picture book",
        "book",
        "afternoon",
        ["Choose a book", "Sit comfortably", "Read with a grown-up", "Put the book back"],
    ),
    "bag": (
        "Pack the school bag for tomorrow",
        "bag",
        "evening",
        ["Take out your notebooks", "Put in your pencil case", "Put in your water bottle", "Close the bag"],
    ),
}


def run(db: Session, ref: date | None = None) -> None:
    from app.seed import DEMO_PASSWORD, reference_date

    T = ref or reference_date()

    def d(off: int) -> date:
        return T + timedelta(days=off)

    def ts(off: int, hour: int = 10) -> datetime:  # Almaty local time -> UTC
        return datetime(*(T + timedelta(days=off)).timetuple()[:3], hour, 0, tzinfo=UTC) - timedelta(hours=5)

    org = db.scalar(select(Organization).order_by(Organization.id))
    pw = hash_password(DEMO_PASSWORD)
    users: dict[str, User] = {}
    for key, (email, name, role) in ACCOUNTS_V2.items():
        u = User(email=email, full_name=name, password_hash=pw)
        db.add(u)
        db.flush()
        db.add(Membership(user_id=u.id, organization_id=org.id, role=role))
        users[key] = u

    def by_email(email: str) -> User:
        return db.scalar(select(User).where(User.email == email))

    admin, s1, s2 = by_email("admin@birge.demo"), by_email("aigerim@birge.demo"), by_email("daniyar@birge.demo")
    p1, p2, p3 = by_email("madina@birge.demo"), by_email("timur@birge.demo"), by_email("aliya@birge.demo")

    def consent(c, kinds: dict[str, str]):
        for k, st in kinds.items():
            db.add(
                ConsentRecord(
                    child_id=c.id,
                    consent_type=k,
                    status=st,
                    recorded_by_id=admin.id,
                    granted_at=ts(-30) if st == "granted" else None,
                    note="Synthetic demo consent record",
                )
            )

    def new_case(code, name, age, specs, parents, notes):
        c = ChildProfile(
            organization_id=org.id, case_code=code, display_name=name, age_range=age, status="active", admin_notes=notes
        )
        db.add(c)
        db.flush()
        for s in specs:
            db.add(CaseAssignment(child_id=c.id, specialist_id=s.id))
        for p in parents:
            db.add(ParentChild(child_id=c.id, parent_id=p.id, relationship_label="parent/guardian"))
        return c

    def case(code):
        return db.scalar(select(ChildProfile).where(ChildProfile.case_code == code))

    def link_child(c, key):
        db.add(ChildAccount(user_id=users[key].id, child_id=c.id))

    def active_plan(c):
        return db.scalar(select(SupportPlan).where(SupportPlan.child_id == c.id, SupportPlan.status == "active"))

    def mk_plan(c, title, specs, by):
        pl = SupportPlan(
            organization_id=org.id,
            child_id=c.id,
            title=title,
            status="active",
            review_date=d(20),
            created_by_id=by.id,
            created_at=ts(-40),
        )
        db.add(pl)
        db.flush()
        for s in specs:
            db.add(PlanSpecialist(plan_id=pl.id, specialist_id=s.id))
        return pl

    def mk_goal(
        pl,
        title,
        status="in_progress",
        baseline="Needs frequent adult prompts",
        target="Completes it with one reminder",
        review=None,
        approved=True,
    ):
        g = Goal(
            plan_id=pl.id,
            title=title,
            status=status,
            baseline=baseline,
            target_milestone=target,
            expected_outcome=None,
            review_date=review,
            approved_for_parent=approved,
        )
        db.add(g)
        db.flush()
        return g

    def task(pl, g, key, due, assignee, by, status="pending", done_by=None, offset_done=None):
        title, icon, slot, steps = TASKS[key]
        a = Activity(
            plan_id=pl.id,
            goal_id=g.id if g else None,
            title=title,
            instructions=None,
            assignee_id=assignee.id,
            due_date=due,
            status=status,
            created_by_id=by.id,
            created_at=ts(-25),
            child_visible=True,
            steps=steps,
            icon=icon,
            time_of_day=slot,
            translations=TR[key],
        )
        if status == "completed":
            off = offset_done if offset_done is not None else (due - T).days
            a.completed_at = ts(off, HOUR[slot] + 1)
            a.completed_by_id = (done_by or assignee).id
        db.add(a)
        db.flush()
        return a

    def checkins(c, seq):
        for i, f in enumerate(seq):
            db.add(FeelingCheckin(child_id=c.id, feeling=f, created_at=ts(-(len(seq) - i), 8)))

    def observe(c, pl, g, by, off, text, follow=None, performed=None):
        db.add(
            SessionObservation(
                plan_id=pl.id,
                child_id=c.id,
                goal_id=g.id if g else None,
                specialist_id=by.id,
                session_date=d(off),
                activities_performed=performed,
                observations=text,
                follow_up=follow,
                created_at=ts(off, 15),
            )
        )

    def feedback(a, author, text):
        db.add(ActivityFeedback(activity_id=a.id, author_id=author.id, content=text, created_at=a.completed_at or ts(-1)))

    def session(c, spec, off, hour, title):
        db.add(ScheduledSession(child_id=c.id, specialist_id=spec.id, title=title, starts_at=ts(off, hour)))

    # ---------------- Profile A: BRG-0001, steady engagement, Milo enabled
    a_case = case("BRG-0001")
    consent(a_case, {"child_space_access": "granted", "ai_companion": "granted"})
    link_child(a_case, "child_a")
    pl = active_plan(a_case)
    g = db.scalar(select(Goal).where(Goal.plan_id == pl.id, Goal.title.like("Uses a visual schedule%")))
    for off in range(-20, 0):
        if off != -7:  # one missed morning routine
            a = task(pl, g, "morning", d(off), p1, s1, "completed", done_by=users["child_a"])
            if off in (-1, -3, -9):
                feedback(a, p1, "Synthetic parent note: used the picture steps with one reminder.")
        else:
            task(pl, g, "morning", d(off), p1, s1)
        if off not in (-4, -7):  # -7: the whole day missed (breaks the streak); -4: evening only
            task(pl, g, "evening", d(off), p1, s1, "completed", done_by=p1 if off % 3 == 0 else users["child_a"])
        if off in (-10, -6, -2):
            task(pl, g, "greet", d(off), p1, s1, "completed", done_by=users["child_a"])
    task(pl, g, "bag", d(-1), p1, s1)  # carried over: still waiting from yesterday
    task(pl, g, "morning", d(0), p1, s1)
    task(pl, g, "greet", d(0), p1, s1)
    task(pl, g, "book", d(0), p1, s1)
    task(pl, g, "evening", d(0), p1, s1)
    checkins(a_case, ["happy", "calm", "calm", "tired", "happy", "calm", "happy", "calm"])
    for off, text, follow in [
        (
            -38,
            "Needed adult prompts at each transition between activities; the visual schedule was introduced.",
            "Try the schedule at home.",
        ),
        (-31, "Used the visual schedule for the first two transitions, then asked for a prompt.", None),
        (-24, "Greeting a peer happened once with a gesture prompt. Transition to snack was calmer with the schedule.", None),
        (
            -17,
            "Moved between three activities using the schedule with one prompt. Peer greeting needed a reminder.",
            "Practise greeting with a buddy.",
        ),
        (-10, "Schedule used independently for two transitions. Greeting a classmate happened without a prompt.", None),
        (
            -3,
            "Two transitions with the visual schedule and no prompts; one transition needed a reminder after a noisy break.",
            "Review the schedule goal next week.",
        ),
    ]:
        observe(a_case, pl, g, s1, off, text, follow, "Visual schedule practice")
    db.add(
        ReportNote(
            child_id=a_case.id,
            kind="conclusion",
            source="specialist",
            approved_by_id=s1.id,
            shared_with_parent=False,
            content="Synthetic specialist conclusion: routines are being completed consistently at home and in session; continue the visual schedule and review the greeting goal at the next meeting.",
        )
    )
    db.add(
        ReportNote(
            child_id=a_case.id,
            kind="recommendation",
            source="specialist",
            approved_by_id=s1.id,
            shared_with_parent=True,
            content="Keep the picture schedule at breakfast and let the child move the marker after each step. Praise the effort, not only the result.",
        )
    )
    session(a_case, s1, 2, 10, "Weekly support session")
    session(a_case, s1, 9, 11, "Plan review meeting")
    db.add(
        HelpRequest(
            child_id=a_case.id,
            target="parent",
            status="resolved",
            created_at=ts(-5, 9),
            resolved_at=ts(-5, 10),
            resolved_by_id=p1.id,
        )
    )

    # ---------------- Profile B: BRG-0002, uneven completion, Milo off
    b_case = case("BRG-0002")
    consent(b_case, {"child_space_access": "granted", "ai_companion": "pending"})
    link_child(b_case, "child_b")
    plb = active_plan(b_case)
    gb = db.scalar(select(Goal).where(Goal.plan_id == plb.id))
    done_days = {-1, -2, -5, -6, -9}
    for off in range(-10, 0):
        if off in done_days:
            task(plb, gb, "morning", d(off), p2, s2, "completed", done_by=users["child_b"])
        else:
            task(plb, gb, "morning", d(off), p2, s2)
    task(plb, gb, "morning", d(0), p2, s2)
    task(plb, gb, "book", d(0), p2, s2)
    checkins(b_case, ["tired", "calm", "worried", "tired", "calm", "happy"])
    observe(
        b_case, plb, gb, s2, -12, "Needed support to start the reading task; completed it with a timer.", None, "Paired reading"
    )
    observe(
        b_case,
        plb,
        gb,
        s2,
        -5,
        "Started the reading task after a reminder and finished the page.",
        "Check timing of home tasks.",
        "Paired reading",
    )
    session(b_case, s2, 3, 14, "Family check-in")

    # ---------------- Profile F: BRG-0006, data gaps
    f_case = new_case(
        "BRG-0006",
        "Learner F",
        "12-14",
        [s2],
        [users["parent4"]],
        "Synthetic demo case. Records are incomplete on purpose (shows data warnings).",
    )
    consent(
        f_case,
        {
            "data_processing": "granted",
            "parent_portal_access": "granted",
            "child_space_access": "granted",
            "ai_companion": "granted",
        },
    )
    link_child(f_case, "child_f")
    plf = mk_plan(f_case, "Independence at school plan", [s2], s2)
    gf1 = mk_goal(plf, "Organises own materials before lessons", baseline=None, target=None)
    gf2 = mk_goal(
        plf,
        "Asks for help using the help card",
        baseline="Rarely asks for help",
        target="Asks at least once per lesson",
        review=None,
    )
    for off in (-14, -13, -8):
        task(plf, gf1, "bag", d(off), users["parent4"], s2, "completed", done_by=users["child_f"])
    task(plf, gf1, "bag", d(-2), users["parent4"], s2)
    task(plf, gf2, "greet", d(0), users["parent4"], s2)
    observe(
        f_case, plf, gf1, s2, -46, "Packed the bag with a checklist; forgot the pencil case once.", None, "Checklist practice"
    )
    checkins(f_case, ["calm", "calm", "tired"])

    # ---------------- Profile G: BRG-0007, new case, consents pending
    g_case = new_case(
        "BRG-0007", "Learner G", "6-8", [s1], [p3], "Synthetic demo case. Just onboarded; family consents still to be collected."
    )
    consent(
        g_case,
        {
            "data_processing": "granted",
            "parent_portal_access": "pending",
            "child_space_access": "pending",
            "ai_companion": "pending",
        },
    )
    link_child(g_case, "child_g")
    plg = mk_plan(g_case, "Settling-in plan", [s1], s1)
    gg = mk_goal(
        plg,
        "Follows the start-of-day routine",
        status="not_started",
        baseline="Not yet assessed",
        target="Completes the routine with prompts",
    )
    task(plg, gg, "morning", d(0), p3, s1)
    task(plg, gg, "bag", d(1), p3, s1)
    db.commit()


def run_reports_demo(db: Session, ref: date | None = None) -> None:
    """Demo-only extras for Phase 5/6: one approved report shared with the family, one private draft, one reviewed
    insight and two parent messages on BRG-0001. Separate from ``run`` so the tests start from the plain dataset."""
    from app.seed import reference_date

    T = ref or reference_date()
    child = db.scalar(select(ChildProfile).where(ChildProfile.case_code == "BRG-0001"))
    spec = db.scalar(select(User).where(User.email == "aigerim@birge.demo"))
    parent = db.scalar(select(User).where(User.email == "madina@birge.demo"))
    from app import analytics as an
    from app import reports as rp
    from app.db import utcnow
    from app.models import FamilyMessage, InsightReview, Report
    from app.routers.intelligence import Records, _insights, _latest_reviews

    per = an.make_period(T - timedelta(days=27), T, T)
    rec = Records(db, child)
    first = next(iter(_insights(rec, per, 21)), None)
    if first:
        db.add(
            InsightReview(
                child_id=child.id,
                insight_key=first["key"],
                insight_type=first["type"],
                period_from=per.start,
                period_to=per.end,
                evidence_ids=sorted(e["ref"] for e in first["evidence"]),
                interpretation="Synthetic: this matches the visual schedule introduced earlier this term.",
                follow_up="Ask the family how the schedule is used at home.",
                follow_up_due=T + timedelta(days=14),
                reviewed_by_id=spec.id,
            )
        )
        db.flush()
    insights = _insights(rec, per, 21)
    reviews = _latest_reviews(db, child.id)
    sel = rp.default_selection(rec, per)
    sel["insight_keys"] = sorted(i["key"] for i in insights if i["key"] in reviews)
    sel["auto"] = {"observation_ids": True, "milestone_ids": True, "insight_keys": True}
    snap = rp.build_snapshot(
        rec=rec,
        per=per,
        evidence_days=21,
        selection=sel,
        insights=insights,
        reviews=reviews,
        today=T,
        visible_goals=rp.family_goal_ids(db, child),
        generated_at=utcnow(),
    )
    shared_goals = [g["id"] for g in snap["goals"] if g["id"] in snap["family_stats"]["goal_ids"]]
    edits = {
        "interpretation": "Synthetic interpretation (internal): recorded routines are being completed consistently; the schedule goal has regular evidence.",
        "limitations_note": None,
        "family_summary": "Thank you for the notes you sent from home. Over this period the morning and evening routines were recorded as completed on most days. We will review the plan together at the next meeting.",
        "goal_texts": {
            str(gid): {
                "specialist": "Synthetic internal summary.",
                "family": "We are practising this goal in sessions and with the daily routine.",
            }
            for gid in shared_goals[:2]
        },
        "follow_ups": [
            {"text": "Plan review meeting with the family", "due": (T + timedelta(days=14)).isoformat(), "family_visible": True},
            {"text": "Re-read the schedule observations before the review", "due": None, "family_visible": False},
        ],
    }
    now = utcnow()
    title = f"Term support report {per.start.isoformat()} – {per.end.isoformat()}"
    db.add(
        Report(
            organization_id=child.organization_id,
            child_id=child.id,
            title=title,
            period_from=per.start,
            period_to=per.end,
            evidence_days=21,
            status="approved",
            selection=sel,
            snapshot=snap,
            edits=edits,
            family_content=rp.build_family_content(
                snapshot=snap, edits=edits, title=title, approved_at=now, approved_by=spec.full_name
            ),
            created_by_id=spec.id,
            approved_by_id=spec.id,
            approved_at=now,
            shared_with_family=True,
            shared_at=now,
        )
    )
    empty = {"interpretation": None, "limitations_note": None, "family_summary": None, "goal_texts": {}, "follow_ups": []}
    db.add(
        Report(
            organization_id=child.organization_id,
            child_id=child.id,
            title="Working draft (private)",
            period_from=per.start,
            period_to=per.end,
            evidence_days=21,
            status="draft",
            selection=sel,
            snapshot=snap,
            edits=empty,
            created_by_id=spec.id,
        )
    )
    created = datetime(*(T - timedelta(days=4)).timetuple()[:3], 12, 0, tzinfo=UTC)
    db.add(
        FamilyMessage(
            child_id=child.id,
            parent_id=parent.id,
            kind="observation",
            content="Synthetic: at the shop he pointed to the picture card to ask for help, without being reminded.",
            created_at=created,
            read_at=created + timedelta(days=1),
            read_by_id=spec.id,
        )
    )
    db.add(
        FamilyMessage(
            child_id=child.id,
            parent_id=parent.id,
            kind="question",
            content="Synthetic: should we keep the picture schedule at breakfast during the holidays?",
            created_at=utcnow() - timedelta(hours=3),
        )
    )
    db.commit()
