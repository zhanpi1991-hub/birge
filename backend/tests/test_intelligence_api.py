"""Specialist Intelligence API: access rules, evidence, review workflow, drafts and privacy."""

import json

import pytest
from sqlalchemy import func, select

from app import ai_service
from app.config import get_settings
from app.models import (
    Activity,
    ActivityFeedback,
    AuditEvent,
    ChildProfile,
    Goal,
    InsightReview,
    ReportNote,
    SessionObservation,
    SupportPlan,
)

SPEC = "aigerim@birge.demo"  # assigned to BRG-0001
OTHER_SPEC = "daniyar@birge.demo"


@pytest.fixture()
def stranger(db, make_client):
    """A specialist in the same organization with NO case assignments."""
    from app.models import Membership, User
    from app.security import hash_password

    org = db.scalar(select(Membership.organization_id).join(User, User.id == Membership.user_id).where(User.email == SPEC))
    u = User(email="stranger@birge.demo", full_name="Unassigned Specialist", password_hash=hash_password("Stranger-Pass-2026"))
    db.add(u)
    db.flush()
    db.add(Membership(user_id=u.id, organization_id=org, role="specialist"))
    db.commit()
    c = make_client()
    assert c.post("/api/auth/login", json={"email": u.email, "password": "Stranger-Pass-2026"}).status_code == 200
    return c


def _child(db, code="BRG-0001"):
    return db.scalar(select(ChildProfile).where(ChildProfile.case_code == code))


def _url(db, code="BRG-0001", q="?from=2026-09-01&to=2026-12-09"):
    return f"/api/children/{_child(db, code).id}/intelligence{q}"


def _snapshot(db):
    db.expire_all()
    return (
        [(g.id, g.title, g.status, g.review_date, g.approved_for_parent) for g in db.scalars(select(Goal).order_by(Goal.id))],
        [(p.id, p.title, p.status, p.review_date) for p in db.scalars(select(SupportPlan).order_by(SupportPlan.id))],
        [(a.id, a.status, a.due_date, a.title) for a in db.scalars(select(Activity).order_by(Activity.id))],
    )


# ---------------------------------------------------------------- access
def test_only_admin_and_assigned_specialists_can_read(v2, login, db):
    url = _url(db)
    assert login("admin@birge.demo").get(url).status_code == 200
    assert login(SPEC).get(url).status_code == 200
    for who in ("madina@birge.demo", "child.a@birge.demo"):
        assert login(who).get(url).status_code == 403
    assert login("admin@other.demo").get(url).status_code == 404  # another organization: existence is not revealed


def test_specialist_cannot_read_a_case_they_are_not_assigned_to(v2, login, db):
    from app.models import CaseAssignment, User

    spec_id = db.scalar(select(User.id).where(User.email == OTHER_SPEC))
    assigned = set(
        db.scalars(
            select(CaseAssignment.child_id).where(CaseAssignment.specialist_id == spec_id, CaseAssignment.is_active.is_(True))
        )
    )
    c = login(OTHER_SPEC)
    for child in db.scalars(select(ChildProfile)):
        r = c.get(f"/api/children/{child.id}/intelligence")
        assert (r.status_code == 200) == (child.id in assigned), child.case_code
        if child.id not in assigned:
            assert r.status_code == 404
    denied = db.scalars(select(AuditEvent).where(AuditEvent.action == "access.denied")).all()
    assert denied  # refused reads are audited


# ---------------------------------------------------------------- content and evidence
def test_response_is_consistent_and_every_number_points_at_records(v2, login, db):
    d = login(SPEC).get(_url(db)).json()
    assert d["period"]["from"] == "2026-09-01" and d["period"]["to"] == "2026-12-09" and d["period"]["days"] == 100
    c = d["completion"]
    assert c["due"] == len(c["evidence"]["due"]) > 0
    assert sum(p["due"] for p in d["series"]["points"]) == c["due"]  # chart and tiles agree
    assert d["series"]["granularity"] == "week"
    assert d["overdue"]["count"] == len(d["overdue"]["items"]) == sum(d["overdue"]["bands"].values())
    assert d["comparison"]["current"]["due"] == c["due"]
    assert d["previous_period"]["to"] == "2026-08-31"
    assert d["insights"], "the seeded case produces insights"
    for i in d["insights"]:
        assert i["period"]["from"] <= i["period"]["to"] and i["evidence"] and i["caveat"] and i["review"] is None
    assert d["ai"] == {"configured": False, "provider": "deterministic", "is_ai": False, "message": d["ai"]["message"]}
    assert "diagnosis" in d["notice"] and set(d["definitions"]) >= {"due", "completed", "completion_rate", "timezone"}
    assert all(t["kind"] in ("observation", "milestone") for t in d["timeline"])
    dates = [t["date"] for t in d["timeline"]]
    assert dates == sorted(dates, reverse=True)


def test_timezone_boundary_in_the_api(v2, login, db):
    from datetime import UTC, datetime

    child = _child(db)
    plan = db.scalar(select(SupportPlan).where(SupportPlan.child_id == child.id, SupportPlan.status == "active"))
    from app.models import User

    uid = db.scalar(select(User.id).where(User.email == SPEC))
    from datetime import date

    mk = lambda title, done: Activity(  # noqa: E731
        plan_id=plan.id,
        title=title,
        due_date=date(2025, 6, 2),
        status="completed",
        completed_at=done,
        completed_by_id=uid,
        created_by_id=uid,
    )
    db.add_all([mk("TZ-in", datetime(2025, 6, 2, 18, 59, tzinfo=UTC)), mk("TZ-out", datetime(2025, 6, 2, 19, 0, tzinfo=UTC))])
    db.commit()
    c = login(SPEC).get(f"/api/children/{child.id}/intelligence?from=2025-06-02&to=2025-06-02").json()["completion"]
    assert (c["due"], c["completed"], c["completed_after_period"]) == (2, 1, 1)  # 19:00 UTC is already June 3 in Almaty


def test_invalid_periods_are_rejected(v2, login, db):
    c = login(SPEC)
    base = f"/api/children/{_child(db).id}/intelligence"
    assert c.get(base + "?from=2026-12-09&to=2026-12-01").status_code == 422
    assert c.get(base + "?from=2024-01-01&to=2026-12-09").status_code == 422
    assert c.get(base + "?from=not-a-date").status_code == 422
    assert c.get(base + "?evidence_days=3").status_code == 422
    assert c.get(base + "?compare=false").json()["comparison"] is None


def test_empty_case_gives_empty_states_not_errors(v2, login, db):
    d = login("admin@birge.demo").get(_url(db, "BRG-0007", "?from=2020-01-01&to=2020-01-10")).json()  # child G: new, no records
    assert d["completion"]["due"] == 0 and d["completion"]["completion_rate"] is None
    assert d["timeline"] == [] and d["overdue"]["count"] == 0


def test_private_and_child_originated_data_never_appear(v2, login, db):
    marker = "zzprivate-marker-9187"
    act = db.scalar(select(Activity).join(Activity.plan).where(SupportPlan.child_id == _child(db).id))
    db.add(
        ActivityFeedback(activity_id=act.id, author_id=db.scalar(select(SupportPlan.id)) and 1, content=f"parent note {marker}")
    )
    child = _child(db)
    child.admin_notes = f"admin only {marker}"
    db.commit()
    s = login(SPEC)
    body = s.get(_url(db)).text
    assert marker not in body
    for kind in ("summary", "report_section", "review_questions"):
        r = s.post(
            f"/api/children/{child.id}/drafts", json={"kind": kind, "period_from": "2026-09-01", "period_to": "2026-12-09"}
        )
        assert r.status_code == 200 and marker not in r.text
    assert "feeling" not in body and "help_request" not in body  # child check-ins and help requests are separate data


def test_reading_is_audited_without_copying_the_content(v2, login, db):
    login(SPEC).get(_url(db))
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "intelligence.read")).all()
    assert len(ev) == 1 and set(ev[0].detail) == {"from", "to", "observations"} and ev[0].child_id == _child(db).id


# ---------------------------------------------------------------- review workflow
def _first_insight(c, db, kind=None):
    items = c.get(_url(db)).json()["insights"]
    return next(i for i in items if kind is None or i["type"] == kind)


def test_review_records_interpretation_and_follow_up_and_changes_nothing_else(v2, login, db):
    c = login(SPEC)
    ins = _first_insight(c, db)
    before = _snapshot(db)
    notes_before = db.scalar(select(func.count()).select_from(ReportNote))
    body = {
        "insight_key": ins["key"],
        "period_from": "2026-09-01",
        "period_to": "2026-12-09",
        "interpretation": "SECRET-INTERPRETATION the team already knew about the schedule change",
        "follow_up": "Ask the family about mornings",
        "follow_up_due": "2026-12-20",
    }
    r = c.post(f"/api/children/{_child(db).id}/insights/review", json=body)
    assert r.status_code == 201
    rv = r.json()
    assert rv["reviewed_by"] and rv["follow_up_due"] == "2026-12-20" and rv["changed_since_review"] is False
    again = next(i for i in c.get(_url(db)).json()["insights"] if i["key"] == ins["key"])
    assert again["review"]["interpretation"].startswith("SECRET") and again["review"]["follow_up_done"] is False
    assert _snapshot(db) == before  # goals, plans and activities are untouched
    assert db.scalar(select(func.count()).select_from(ReportNote)) == notes_before
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "insight.review")).all()
    assert len(ev) == 1 and "SECRET" not in json.dumps(ev[0].detail) and ev[0].detail["has_follow_up"] is True
    done = c.post(f"/api/children/{_child(db).id}/insights/reviews/{rv['id']}/follow-up-done")
    assert done.status_code == 200
    assert next(i for i in c.get(_url(db)).json()["insights"] if i["key"] == ins["key"])["review"]["follow_up_done"] is True


def test_review_flags_when_the_records_behind_an_insight_change(v2, login, db):
    c = login(SPEC)
    ins = _first_insight(c, db, "repeated_theme")
    c.post(
        f"/api/children/{_child(db).id}/insights/review",
        json={"insight_key": ins["key"], "period_from": "2026-09-01", "period_to": "2026-12-09", "interpretation": "ok"},
    )
    term = ins["key"].split(":", 1)[1]
    child = _child(db)
    plan = db.scalar(select(SupportPlan).where(SupportPlan.child_id == child.id, SupportPlan.status == "active"))
    from datetime import date

    from app.models import User

    db.add(
        SessionObservation(
            plan_id=plan.id,
            child_id=child.id,
            specialist_id=db.scalar(select(User.id).where(User.email == SPEC)),
            session_date=date(2026, 12, 8),
            observations=f"New note about {term}",
        )
    )
    db.commit()
    now = next(i for i in c.get(_url(db)).json()["insights"] if i["key"] == ins["key"])
    assert now["review"]["changed_since_review"] is True  # new evidence since the review


def test_review_permissions_and_validation(v2, login, admin, db):
    # (an unassigned specialist is covered in test_unassigned_specialist_is_blocked_everywhere)
    ins = _first_insight(login(SPEC), db)
    url = f"/api/children/{_child(db).id}/insights/review"
    body = {"insight_key": ins["key"], "period_from": "2026-09-01", "period_to": "2026-12-09", "interpretation": "x"}
    assert admin.post(url, json=body).status_code == 403  # read-only for admins: reviewing is a specialist decision
    assert login("madina@birge.demo").post(url, json=body).status_code == 403
    assert login("child.a@birge.demo").post(url, json=body).status_code == 403
    s = login(SPEC)
    assert s.post(url, json={**body, "insight_key": "theme:doesnotexist"}).status_code == 404  # only server-calculated insights
    assert s.post(url, json={**body, "interpretation": "x" * 3001}).status_code == 422
    assert s.post(url, json={**body, "interpretation": "bad\x00text"}).status_code == 422
    assert s.post(url, json={**body, "extra": 1}).status_code == 422
    admin.post(f"/api/children/{_child(db).id}/consents", json={"consent_type": "data_processing", "status": "withdrawn"})
    assert s.post(url, json=body).status_code == 409  # no consent to process data: no new clinical records
    assert db.scalar(select(func.count()).select_from(InsightReview)) == 0


# ---------------------------------------------------------------- drafts
def test_drafts_are_labelled_unsaved_and_require_approval(v2, login, db):
    s = login(SPEC)
    cid = _child(db).id
    notes = db.scalar(select(func.count()).select_from(ReportNote))
    for kind in ("summary", "report_section", "review_questions"):
        d = s.post(
            f"/api/children/{cid}/drafts", json={"kind": kind, "period_from": "2026-09-01", "period_to": "2026-12-09"}
        ).json()
        assert d["kind"] == kind and d["is_ai"] is False and d["provider"] == "deterministic" and d["requires_approval"] is True
        assert d["label"].startswith("Calculated draft") and "Not AI-generated" in d["label"]
        assert d["text"].strip()
    assert db.scalar(select(func.count()).select_from(ReportNote)) == notes  # generating saves nothing
    q = s.post(
        f"/api/children/{cid}/drafts", json={"kind": "review_questions", "period_from": "2026-09-01", "period_to": "2026-12-09"}
    ).json()
    assert q["items"] and all(x.strip().endswith("?") for x in q["items"])
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "draft.generate")).all()
    assert len(ev) == 4 and all(set(e.detail) == {"kind", "provider", "observations"} for e in ev)


def test_summary_covers_only_the_selected_observations_of_this_child(v2, login, db):
    s = login(SPEC)
    cid = _child(db).id
    mine = [o.id for o in db.scalars(select(SessionObservation).where(SessionObservation.child_id == cid))][:2]
    d = s.post(f"/api/children/{cid}/drafts", json={"kind": "summary", "observation_ids": mine}).json()
    assert {e["id"] for e in d["evidence"]} == set(mine) and d["text"].startswith("2 observation(s)")
    foreign = db.scalar(select(SessionObservation.id).where(SessionObservation.child_id != cid))
    assert s.post(f"/api/children/{cid}/drafts", json={"kind": "summary", "observation_ids": [foreign]}).status_code == 404
    assert s.post(f"/api/children/{cid}/drafts", json={"kind": "summary", "observation_ids": [999999]}).status_code == 404


def test_only_assigned_specialists_can_generate_or_approve_drafts(v2, login, admin, db):
    cid = _child(db).id
    for who in (admin, login("madina@birge.demo"), login("child.a@birge.demo")):
        assert who.post(f"/api/children/{cid}/drafts", json={"kind": "summary"}).status_code == 403
        assert who.post(f"/api/children/{cid}/drafts/approve", json={"kind": "summary", "content": "x"}).status_code == 403


def test_approving_saves_the_edited_text_privately_and_audits_it(v2, login, db):
    s = login(SPEC)
    cid = _child(db).id
    before = db.scalar(select(func.count()).select_from(ReportNote))
    r = s.post(
        f"/api/children/{cid}/drafts/approve",
        json={"kind": "report_section", "content": "Edited by the specialist: ADOPTED-TEXT"},
    )
    assert r.status_code == 201 and r.json()["shared_with_parent"] is False and r.json()["source"] == "calculated_draft"
    note = db.get(ReportNote, r.json()["id"])
    assert note.content.endswith("ADOPTED-TEXT") and note.shared_with_parent is False and note.child_id == cid
    assert db.scalar(select(func.count()).select_from(ReportNote)) == before + 1
    own = s.post(
        f"/api/children/{cid}/drafts/approve", json={"kind": "review_questions", "content": "mine", "from_draft": False}
    ).json()
    assert own["source"] == "specialist" and own["kind"] == "review_questions"
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "draft.approve")).all()
    assert len(ev) == 2 and all("ADOPTED" not in json.dumps(e.detail) for e in ev)
    assert s.post(f"/api/children/{cid}/drafts/approve", json={"kind": "summary", "content": ""}).status_code == 422
    assert s.post(f"/api/children/{cid}/drafts/approve", json={"kind": "bogus", "content": "x"}).status_code == 422


def test_configured_but_unsupported_provider_falls_back_honestly(v2, login, db, monkeypatch):
    monkeypatch.setenv("BIRGE_AI_PROVIDER", "acme-llm")
    get_settings.cache_clear()
    try:
        s = login(SPEC)
        d = s.get(_url(db)).json()["ai"]
        assert d["configured"] is False and d["is_ai"] is False and "no adapter" in d["message"]
        draft = s.post(f"/api/children/{_child(db).id}/drafts", json={"kind": "summary"}).json()
        assert draft["is_ai"] is False and draft["provider"] == "deterministic"
    finally:
        get_settings.cache_clear()
    assert ai_service.ADAPTERS == {}


@pytest.mark.parametrize("path", ["intelligence", "drafts", "drafts/approve", "insights/review"])
def test_unauthenticated_requests_are_refused(v2, make_client, db, path):
    c = make_client()
    url = f"/api/children/{_child(db).id}/{path}"
    r = c.get(url) if path == "intelligence" else c.post(url, json={})
    assert r.status_code == 401


def test_unassigned_specialist_is_blocked_everywhere(v2, login, stranger, db):
    cid = _child(db).id
    ins = _first_insight(login(SPEC), db)
    review = (
        login(SPEC)
        .post(
            f"/api/children/{cid}/insights/review",
            json={"insight_key": ins["key"], "period_from": "2026-09-01", "period_to": "2026-12-09", "follow_up": "call"},
        )
        .json()
    )
    checks = [
        stranger.get(f"/api/children/{cid}/intelligence"),
        stranger.post(f"/api/children/{cid}/drafts", json={"kind": "summary"}),
        stranger.post(f"/api/children/{cid}/drafts/approve", json={"kind": "summary", "content": "x"}),
        stranger.post(
            f"/api/children/{cid}/insights/review",
            json={"insight_key": ins["key"], "period_from": "2026-09-01", "period_to": "2026-12-09"},
        ),
        stranger.post(f"/api/children/{cid}/insights/reviews/{review['id']}/follow-up-done"),
    ]
    assert [r.status_code for r in checks] == [404] * 5
    assert db.get(InsightReview, review["id"]).follow_up_done_at is None


def test_a_review_cannot_be_completed_through_another_childs_url(v2, login, db):
    s = login(SPEC)
    a = _child(db).id
    ins = _first_insight(s, db)
    rid = s.post(
        f"/api/children/{a}/insights/review",
        json={"insight_key": ins["key"], "period_from": "2026-09-01", "period_to": "2026-12-09", "follow_up": "x"},
    ).json()["id"]
    other = db.scalar(
        select(ChildProfile.id).where(ChildProfile.id != a, ChildProfile.organization_id == _child(db).organization_id)
    )
    assert s.post(f"/api/children/{other}/insights/reviews/{rid}/follow-up-done").status_code in (403, 404)
    assert db.get(InsightReview, rid).follow_up_done_at is None
