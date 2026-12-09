"""Parent Hub: family-only visibility, consent effects, approved reports, parent messages and the full three-role flow."""

import json
from datetime import date

import pytest
from sqlalchemy import select

from app.models import (
    Activity,
    AuditEvent,
    ChildProfile,
    ConsentRecord,
    FamilyMessage,
    Goal,
    ParentChild,
    ReportNote,
    SessionObservation,
    SupportPlan,
    User,
)

PARENT = "madina@birge.demo"
OTHER_PARENT = "bakyt@birge.demo"
SPEC = "aigerim@birge.demo"
CHILD = "child.a@birge.demo"
PERIOD = {"period_from": "2026-11-12", "period_to": "2026-12-09"}
MARK = "ZXQ-HUB-MARKER"


def _child(db, code="BRG-0001"):
    return db.scalar(select(ChildProfile).where(ChildProfile.case_code == code))


def _uid(db, email):
    return db.scalar(select(User.id).where(User.email == email))


def _set_consent(db, child_id, ctype, status):
    db.add(ConsentRecord(child_id=child_id, consent_type=ctype, status=status))
    db.commit()


def _share_report(login, db, summary="Family summary."):
    s = login(SPEC)
    rep = s.post(f"/api/children/{_child(db).id}/reports", json=PERIOD).json()
    s.patch(f"/api/reports/{rep['id']}", json={"family_summary": summary, "interpretation": f"{MARK}-interp"})
    out = s.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True, "share_with_family": True})
    assert out.status_code == 200, out.text
    return out.json()


def test_setup_assumptions(v2, db):
    assert db.scalar(
        select(ParentChild.id).where(ParentChild.child_id == _child(db).id, ParentChild.parent_id == _uid(db, PARENT))
    )
    assert not db.scalar(
        select(ParentChild.id).where(ParentChild.child_id == _child(db).id, ParentChild.parent_id == _uid(db, OTHER_PARENT))
    )


# ---------------------------------------------------------------- who can reach the hub
def test_parent_sees_only_their_own_children_and_never_another_family(v2, login, db):
    mine = login(PARENT).get("/api/family/children").json()
    theirs = login(OTHER_PARENT).get("/api/family/children").json()
    assert mine and theirs and not ({c["id"] for c in mine} & {c["id"] for c in theirs})
    foreign = theirs[0]["id"]
    c = login(PARENT)
    for path in (f"/api/family/children/{foreign}/hub", f"/api/family/children/{foreign}/reports/1"):
        assert c.get(path).status_code == 404
    assert c.post(f"/api/family/children/{foreign}/messages", json={"kind": "question", "content": "hi"}).status_code == 404
    assert c.get(f"/api/children/{foreign}/consents").status_code == 404
    assert (
        c.post(f"/api/children/{foreign}/consents", json={"consent_type": "data_processing", "status": "withdrawn"}).status_code
        == 404
    )
    assert db.scalar(select(AuditEvent.id).where(AuditEvent.action == "access.denied")) is not None


@pytest.mark.parametrize("who", ["admin@birge.demo", SPEC, CHILD])
def test_other_roles_cannot_use_family_routes(v2, login, db, who):
    cid = _child(db).id
    c = login(who)
    assert c.get("/api/family/children").status_code == 403
    assert c.get(f"/api/family/children/{cid}/hub").status_code == 403
    assert c.post(f"/api/family/children/{cid}/messages", json={"kind": "question", "content": "x"}).status_code == 403


def test_unauthenticated_requests_are_refused(v2, make_client, db):
    c = make_client()
    assert c.get("/api/family/children").status_code == 401
    assert c.get(f"/api/family/children/{_child(db).id}/hub").status_code == 401


# ---------------------------------------------------------------- what the hub contains
def test_hub_shows_the_approved_plan_and_leaves_out_everything_internal(v2, login, db):
    cid = _child(db).id
    plan = db.scalar(select(SupportPlan).where(SupportPlan.child_id == cid, SupportPlan.status == "active"))
    spec_id = _uid(db, SPEC)
    db.add(
        SessionObservation(
            plan_id=plan.id, child_id=cid, specialist_id=spec_id, session_date=date(2026, 12, 5), observations=f"{MARK}-obs"
        )
    )
    child = _child(db)
    child.admin_notes = f"{MARK}-admin"
    db.add(ReportNote(child_id=cid, kind="conclusion", source="specialist", content=f"{MARK}-note", approved_by_id=spec_id))
    hidden = Goal(plan_id=plan.id, title=f"{MARK}-hidden-goal", status="in_progress", approved_for_parent=False)
    db.add(hidden)
    db.flush()
    db.add(Activity(plan_id=plan.id, goal_id=hidden.id, title=f"{MARK}-hidden-activity", created_by_id=spec_id))
    db.commit()
    hub = login(PARENT).get(f"/api/family/children/{cid}/hub")
    assert hub.status_code == 200
    body = hub.json()
    assert MARK not in json.dumps(body)
    assert body["plan"]["title"] == plan.title
    approved = {g.id for g in plan.goals if g.approved_for_parent}
    assert {g["id"] for g in body["goals"]} == approved
    assert all(a["goal_title"] is None or a["goal_title"] in {g["title"] for g in body["goals"]} for a in body["activities"])
    assert body["last_updated"] and body["child"]["id"] == cid and body["specialists"]
    assert {"due_28", "completed_28", "overdue"} == set(body["activity_summary"])
    assert body["completion_history"] and all(h["status"] == "completed" for h in body["completion_history"])
    # no key that could carry specialist-only data
    assert not ({"observations", "insights", "interpretation", "admin_notes", "drafts", "case_code"} & set(body))


def test_draft_and_unshared_reports_are_invisible_to_parents_until_shared(v2, login, db):
    s, p = login(SPEC), login(PARENT)
    cid = _child(db).id
    draft = s.post(f"/api/children/{cid}/reports", json=PERIOD).json()
    assert p.get(f"/api/family/children/{cid}/hub").json()["reports"] == []
    assert p.get(f"/api/family/children/{cid}/reports/{draft['id']}").status_code == 404
    s.patch(f"/api/reports/{draft['id']}", json={"family_summary": "Hello."})
    s.post(f"/api/reports/{draft['id']}/approve", json={"confirm": True})  # approved, not shared
    assert p.get(f"/api/family/children/{cid}/reports/{draft['id']}").status_code == 404
    assert s.post(f"/api/reports/{draft['id']}/sharing", json={"shared": True}).status_code == 200
    listed = p.get(f"/api/family/children/{cid}/hub").json()["reports"]
    assert [r["id"] for r in listed] == [draft["id"]]
    got = p.get(f"/api/family/children/{cid}/reports/{draft['id']}").json()
    assert got["summary"] == "Hello." and "snapshot" not in got and "edits" not in got
    s.post(f"/api/reports/{draft['id']}/sharing", json={"shared": False})  # withdrawn: gone at once
    assert p.get(f"/api/family/children/{cid}/reports/{draft['id']}").status_code == 404
    assert p.get(f"/api/family/children/{cid}/hub").json()["reports"] == []


def test_another_family_cannot_read_a_shared_report(v2, login, db):
    shared = _share_report(login, db)
    other_child = login(OTHER_PARENT).get("/api/family/children").json()[0]["id"]
    assert login(OTHER_PARENT).get(f"/api/family/children/{other_child}/reports/{shared['id']}").status_code == 404
    assert login(OTHER_PARENT).get(f"/api/family/children/{_child(db).id}/reports/{shared['id']}").status_code == 404


def test_parent_report_has_no_specialist_text_and_reads_are_audited(v2, login, db):
    shared = _share_report(login, db)
    cid = _child(db).id
    p = login(PARENT)
    body = p.get(f"/api/family/children/{cid}/reports/{shared['id']}").json()
    assert MARK not in json.dumps(body)
    assert set(body) == {
        "id",
        "shared_at",
        "title",
        "period",
        "approved_at",
        "approved_by",
        "summary",
        "activity",
        "goals",
        "follow_ups",
        "limitations",
    }
    # the staff endpoints stay closed to parents
    assert p.get(f"/api/reports/{shared['id']}").status_code == 403
    assert p.get(f"/api/children/{cid}/reports").status_code == 403
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "report.read", AuditEvent.actor_id == _uid(db, PARENT))).all()
    assert ev and ev[0].detail == {"audience": "family"}


# ---------------------------------------------------------------- consent
def test_withdrawing_portal_consent_closes_the_hub_immediately_and_regranting_reopens_it(v2, login, db):
    shared = _share_report(login, db)
    cid = _child(db).id
    p = login(PARENT)
    assert p.get(f"/api/family/children/{cid}/hub").status_code == 200
    r = p.post(f"/api/children/{cid}/consents", json={"consent_type": "parent_portal_access", "status": "withdrawn"})
    assert r.status_code == 201
    for path in (f"/api/family/children/{cid}/hub", f"/api/family/children/{cid}/reports/{shared['id']}"):
        assert p.get(path).status_code == 403
    assert p.post(f"/api/family/children/{cid}/messages", json={"kind": "question", "content": "x"}).status_code == 403
    mine = p.get("/api/family/children").json()  # still reachable, so the parent can switch it back on
    assert mine[0]["consents"]["parent_portal_access"] == "withdrawn"
    assert (
        p.post(f"/api/children/{cid}/consents", json={"consent_type": "parent_portal_access", "status": "granted"}).status_code
        == 201
    )
    assert p.get(f"/api/family/children/{cid}/hub").status_code == 200
    actions = [a.action for a in db.scalars(select(AuditEvent).where(AuditEvent.actor_id == _uid(db, PARENT)))]
    assert "consent.withdrawn" in actions and "consent.granted" in actions and "family.hub.read" in actions


def test_parent_consent_choices_affect_child_space_and_milo_at_once(v2, login, db):
    cid = _child(db).id
    p, kid = login(PARENT), login(CHILD)
    assert kid.get("/api/child/home").status_code == 200
    p.post(f"/api/children/{cid}/consents", json={"consent_type": "child_space_access", "status": "withdrawn"})
    assert kid.get("/api/child/home").status_code == 403
    state = {c["id"]: c for c in p.get("/api/family/children").json()}[cid]
    assert state["consents"]["child_space_access"] == "withdrawn"
    assert any(h["type"] == "child_space_access" and h["status"] == "withdrawn" for h in state["consent_history"])


# ---------------------------------------------------------------- messages from parents
def test_parent_message_reaches_assigned_specialists_only_and_is_audited_without_text(v2, login, db):
    cid = _child(db).id
    p = login(PARENT)
    r = p.post(f"/api/family/children/{cid}/messages", json={"kind": "observation", "content": f"{MARK}-home note"})
    assert r.status_code == 201 and r.json()["seen_by_team"] is False
    inbox = login(SPEC).get(f"/api/children/{cid}/family-messages").json()
    assert [m["content"] for m in inbox] == [f"{MARK}-home note"] and inbox[0]["read_at"] is None
    assert login("admin@birge.demo").get(f"/api/children/{cid}/family-messages").status_code == 200
    assert login("daniyar@birge.demo").get(f"/api/children/{cid}/family-messages").status_code in (200, 404)
    assert p.get(f"/api/children/{cid}/family-messages").status_code == 403
    assert login(CHILD).get(f"/api/children/{cid}/family-messages").status_code == 403
    mid = inbox[0]["id"]
    assert login(SPEC).post(f"/api/children/{cid}/family-messages/{mid}/read").status_code == 200
    assert p.post(f"/api/children/{cid}/family-messages/{mid}/read").status_code == 403  # parents cannot mark their own as seen
    seen = p.get(f"/api/family/children/{cid}/hub").json()["messages"]
    assert seen[0]["seen_by_team"] is True
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action.like("family.message.%"))).all()
    assert {e.action for e in ev} >= {"family.message.create", "family.message.read", "family.message.seen"}
    assert MARK not in json.dumps([e.detail for e in ev])


def test_other_specialists_and_families_do_not_see_the_message(v2, login, db, stranger):
    cid = _child(db).id
    login(PARENT).post(f"/api/family/children/{cid}/messages", json={"kind": "feedback", "content": f"{MARK}-x"})
    assert stranger.get(f"/api/children/{cid}/family-messages").status_code == 404
    assert stranger.post(f"/api/children/{cid}/family-messages/1/read").status_code == 404
    other = login(OTHER_PARENT)
    other_child = other.get("/api/family/children").json()[0]["id"]
    assert other.get(f"/api/family/children/{other_child}/hub").json()["messages"] == []
    assert login("admin@other.demo").get(f"/api/children/{cid}/family-messages").status_code == 404


def test_messages_are_validated_limited_and_kept_out_of_analytics(v2, login, db):
    cid = _child(db).id
    p = login(PARENT)
    assert p.post(f"/api/family/children/{cid}/messages", json={"kind": "diagnosis", "content": "x"}).status_code == 422
    assert p.post(f"/api/family/children/{cid}/messages", json={"kind": "question", "content": ""}).status_code == 422
    assert p.post(f"/api/family/children/{cid}/messages", json={"kind": "question", "content": "x" * 2001}).status_code == 422
    assert (
        p.post(f"/api/family/children/{cid}/messages", json={"kind": "question", "content": "x", "extra": 1}).status_code == 422
    )
    other_act = db.scalar(select(Activity.id).join(SupportPlan).where(SupportPlan.child_id != cid))
    assert (
        p.post(
            f"/api/family/children/{cid}/messages", json={"kind": "question", "content": "x", "activity_id": other_act}
        ).status_code
        == 404
    )
    p.post(f"/api/family/children/{cid}/messages", json={"kind": "observation", "content": f"{MARK}-analytics"})
    intel = login(SPEC).get(f"/api/children/{cid}/intelligence?from=2026-11-12&to=2026-12-09")
    assert MARK not in intel.text
    rep = login(SPEC).post(f"/api/children/{cid}/reports", json=PERIOD)
    assert MARK not in rep.text
    for i in range(25):
        r = p.post(f"/api/family/children/{cid}/messages", json={"kind": "question", "content": f"q{i}"})
        if r.status_code == 429:
            break
    assert r.status_code == 429


def test_messages_need_data_processing_consent(v2, login, db):
    cid = _child(db).id
    _set_consent(db, cid, "data_processing", "withdrawn")
    r = login(PARENT).post(f"/api/family/children/{cid}/messages", json={"kind": "question", "content": "hello"})
    assert r.status_code == 409
    assert db.scalar(select(FamilyMessage.id)) is None


# ---------------------------------------------------------------- the three experiences together
def test_child_to_specialist_to_report_to_parent(v2, login, db):
    cid = _child(db).id
    kid, spec, par = login(CHILD), login(SPEC), login(PARENT)
    # 1. the child completes an assigned activity and asks for help
    tasks = (
        [t for g in kid.get("/api/child/home").json()["groups"] for t in g["tasks"]]
        if "groups" in kid.get("/api/child/home").json()
        else []
    )
    task = next((t for t in tasks if not t.get("done")), None)
    if task:
        assert kid.post(f"/api/child/tasks/{task['id']}/complete").status_code == 200
    assert kid.post("/api/child/help", json={"target": "specialist"}).status_code == 201
    # 2. the specialist sees the help request and the case
    inbox = spec.get("/api/help-requests").json()
    assert any(h["child_id"] == cid for h in inbox)
    assert not any(h["child_id"] == cid for h in par.get("/api/help-requests").json())  # that request was for the specialist
    assert spec.get(f"/api/children/{cid}/intelligence").status_code == 200
    # 3. the specialist writes, approves and shares a report
    shared = _share_report(login, db, "Thank you for the home notes.")
    # 4. the parent sees the approved family version and nothing else
    hub = par.get(f"/api/family/children/{cid}/hub").json()
    assert [r["id"] for r in hub["reports"]] == [shared["id"]]
    fam = par.get(f"/api/family/children/{cid}/reports/{shared['id']}").json()
    assert fam["summary"] == "Thank you for the home notes."
    assert MARK not in json.dumps(hub) + json.dumps(fam)
    assert hub["last_updated"]
    assert not any(h["target"] == "specialist" for h in hub["help_requests"])


def test_demo_seed_gives_the_parent_a_shared_report_and_keeps_the_draft_private(v2, db, login):
    from app import seed_v2

    seed_v2.run_reports_demo(db)
    cid = _child(db).id
    hub = login(PARENT).get(f"/api/family/children/{cid}/hub").json()
    assert len(hub["reports"]) == 1 and hub["messages"]
    fam = login(PARENT).get(f"/api/family/children/{cid}/reports/{hub['reports'][0]['id']}").json()
    assert fam["summary"] and "Synthetic interpretation" not in json.dumps(fam)
    staff = login(SPEC).get(f"/api/children/{cid}/reports").json()
    assert {r["status"] for r in staff} == {"approved", "draft"}
    assert [m["read_at"] is None for m in login(SPEC).get(f"/api/children/{cid}/family-messages").json()].count(True) == 1
