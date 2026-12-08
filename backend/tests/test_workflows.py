from datetime import timedelta

from app.models import AuditEvent
from app.serializers import today
from tests.conftest import plan_of


def _user_ids(admin):
    return {u["email"]: u["id"] for u in admin.get("/api/users").json()}


# ------------------------------------------------------------------ cases & consent
def test_admin_creates_case_and_full_onboarding(admin, make_client):
    ids = _user_ids(admin)
    r = admin.post(
        "/api/children",
        json={
            "case_code": "BRG-0100",
            "display_name": "Learner Z",
            "age_range": "6-8",
            "specialist_ids": [ids["aigerim@birge.demo"]],
            "parent_ids": [ids["aliya@birge.demo"]],
        },
    )
    assert r.status_code == 201, r.text
    child = r.json()
    assert child["consents"] == {"data_processing": "pending", "parent_portal_access": "pending"}
    assert [s["email"] for s in child["specialists"]] == ["aigerim@birge.demo"]
    dup = admin.post("/api/children", json={"case_code": "BRG-0100", "display_name": "Dup"})
    assert dup.status_code == 409
    bad = admin.post(
        "/api/children", json={"case_code": "BRG-0101", "display_name": "B", "specialist_ids": [ids["madina@birge.demo"]]}
    )
    assert bad.status_code == 422  # a parent cannot be assigned as specialist
    # Plans are blocked until data-processing consent is granted
    spec = make_client("specialist1")
    blocked = spec.post(f"/api/children/{child['id']}/plans", json={"title": "Plan"})
    assert blocked.status_code == 409
    assert (
        admin.post(
            f"/api/children/{child['id']}/consents", json={"consent_type": "data_processing", "status": "granted"}
        ).status_code
        == 201
    )
    ok = spec.post(f"/api/children/{child['id']}/plans", json={"title": "Plan"})
    assert ok.status_code == 201
    assert admin.patch(f"/api/children/{child['id']}", json={"status": "paused", "admin_notes": "n"}).status_code == 200


def test_parent_portal_consent_gate_and_withdrawal(make_client, admin, cases):
    parent3 = make_client("parent3")
    cid = cases["BRG-0003"]
    assert parent3.get(f"/api/children/{cid}").json()["consents"]["parent_portal_access"] == "pending"
    assert parent3.get(f"/api/children/{cid}").json()["active_plan"] is None
    assert parent3.get(f"/api/children/{cid}/progress").status_code == 403
    assert parent3.get("/api/plans", params={"child_id": cid}).json() == []
    r = parent3.post(f"/api/children/{cid}/consents", json={"consent_type": "parent_portal_access", "status": "granted"})
    assert r.status_code == 201 and r.json()["granted_at"]
    assert parent3.get(f"/api/children/{cid}/progress").status_code == 200
    # withdrawing closes access again, and history is append-only
    parent3.post(f"/api/children/{cid}/consents", json={"consent_type": "parent_portal_access", "status": "withdrawn"})
    assert parent3.get(f"/api/children/{cid}/progress").status_code == 403
    hist = admin.get(f"/api/children/{cid}/consents").json()
    assert [h["status"] for h in hist if h["consent_type"] == "parent_portal_access"][:2] == ["withdrawn", "granted"]
    # a parent cannot alter consent for someone else's child
    assert (
        parent3.post(
            f"/api/children/{cases['BRG-0001']}/consents", json={"consent_type": "data_processing", "status": "withdrawn"}
        ).status_code
        == 404
    )


def test_withdrawn_data_consent_blocks_clinical_writes(admin, spec1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    admin.post(f"/api/children/{cid}/consents", json={"consent_type": "data_processing", "status": "withdrawn"})
    assert spec1.post(f"/api/plans/{plan['id']}/goals", json={"title": "New"}).status_code == 409
    assert spec1.post(f"/api/plans/{plan['id']}/activities", json={"title": "New"}).status_code == 409
    assert spec1.get(f"/api/plans/{plan['id']}").status_code == 200  # read still allowed


# ------------------------------------------------------------------ plans
def test_plan_creation_visibility_and_single_active(make_client, spec1, cases):
    cid = cases["BRG-0003"]  # has a draft plan only
    parent3 = make_client("parent3")
    parent3.post(f"/api/children/{cid}/consents", json={"consent_type": "parent_portal_access", "status": "granted"})
    draft = plan_of(spec1, cid, "draft")
    assert draft["status"] == "draft"
    assert parent3.get(f"/api/plans/{draft['id']}").status_code == 404  # drafts hidden from parents
    r = spec1.patch(f"/api/plans/{draft['id']}", json={"status": "active", "title": "Final plan"})
    assert r.status_code == 200 and r.json()["status"] == "active"
    assert parent3.get(f"/api/plans/{draft['id']}").status_code == 200
    # a second active plan for the same child is refused
    second = spec1.post(f"/api/children/{cid}/plans", json={"title": "Another", "status": "active"})
    assert second.status_code == 409
    created = spec1.post(f"/api/children/{cid}/plans", json={"title": "Another", "review_date": "2027-03-01"})
    assert created.status_code == 201 and created.json()["status"] == "draft"
    assert spec1.patch(f"/api/plans/{draft['id']}", json={"status": "completed"}).json()["status"] == "completed"


def test_admin_can_read_but_not_write_clinical_content(admin, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(admin, cid)
    assert plan and len(plan["goals"]) == 4
    assert admin.post(f"/api/children/{cid}/plans", json={"title": "x"}).status_code == 403
    assert admin.post(f"/api/plans/{plan['id']}/goals", json={"title": "x"}).status_code == 403
    assert admin.patch(f"/api/plans/{plan['id']}", json={"title": "x"}).status_code == 403


def test_plan_input_validation(spec1, cases):
    cid = cases["BRG-0001"]
    assert spec1.post(f"/api/children/{cid}/plans", json={"title": ""}).status_code == 422
    assert spec1.post(f"/api/children/{cid}/plans", json={"title": "x", "status": "archived"}).status_code == 422
    assert spec1.post(f"/api/children/{cid}/plans", json={"title": "x", "bogus": 1}).status_code == 422
    assert spec1.post(f"/api/children/{cid}/plans", json={"title": "x", "specialist_ids": [3 + 100]}).status_code == 422


# ------------------------------------------------------------------ goals
def test_goal_crud_and_documented_milestones(spec1, parent1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    r = spec1.post(
        f"/api/plans/{plan['id']}/goals",
        json={
            "title": "Names three feelings",
            "expected_outcome": "Labels feelings",
            "baseline": "Names one",
            "target_milestone": "Names three",
            "review_date": "2027-01-15",
            "approved_for_parent": False,
        },
    )
    assert r.status_code == 201
    goal = r.json()
    assert goal["status"] == "not_started" and goal["milestones"] == []
    # parents cannot see goals that are not approved
    pgoals = [g["id"] for g in parent1.get(f"/api/plans/{plan['id']}").json()["goals"]]
    assert goal["id"] not in pgoals
    assert parent1.get(f"/api/goals/{goal['id']}").status_code == 404
    # status cannot be edited directly; it needs a documented milestone
    assert spec1.patch(f"/api/goals/{goal['id']}", json={"status": "milestone_reached"}).status_code == 422
    assert (
        spec1.patch(
            f"/api/goals/{goal['id']}", json={"approved_for_parent": True, "title": "Names three feelings (v2)"}
        ).status_code
        == 200
    )
    assert goal["id"] in [g["id"] for g in parent1.get(f"/api/plans/{plan['id']}").json()["goals"]]
    m = spec1.post(
        f"/api/goals/{goal['id']}/milestones", json={"status": "in_progress", "note": "Named two feelings with picture support."}
    )
    assert m.status_code == 201
    body = m.json()
    assert body["status"] == "in_progress" and len(body["milestones"]) == 1
    assert body["milestones"][0]["recorded_by"]["full_name"] == "Aigerim Sadykova"
    assert spec1.post(f"/api/goals/{goal['id']}/milestones", json={"status": "in_progress", "note": ""}).status_code == 422
    assert (
        parent1.post(f"/api/goals/{goal['id']}/milestones", json={"status": "milestone_reached", "note": "I did it"}).status_code
        == 403
    )


def test_activity_completion_never_changes_goal_status(parent1, spec1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    goal = next(g for g in plan["goals"] if g["title"].startswith("Follows two-step"))
    before = goal["status"]
    acts = [a for a in plan["activities"] if a["goal_id"] == goal["id"] and a["status"] == "pending"]
    assert acts
    assert parent1.post(f"/api/activities/{acts[0]['id']}/complete").status_code == 200
    after = spec1.get(f"/api/goals/{goal['id']}").json()
    assert after["status"] == before
    assert after["activity_counts"]["completed"] == goal["activity_counts"]["completed"] + 1


# ------------------------------------------------------------------ activities
def test_specialist_creates_and_assigns_activity_parent_completes_and_gives_feedback(spec1, parent1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    goal = plan["goals"][0]
    pid = next(p["id"] for p in spec1.get(f"/api/children/{cid}").json()["parents"])
    due = (today() + timedelta(days=3)).isoformat()
    r = spec1.post(
        f"/api/plans/{plan['id']}/activities",
        json={
            "title": "Story time labelling",
            "instructions": "Point and name feelings in a picture book.",
            "goal_id": goal["id"],
            "assignee_id": pid,
            "due_date": due,
        },
    )
    assert r.status_code == 201, r.text
    act = r.json()
    assert act["status"] == "pending" and act["completed_at"] is None and act["assignee"]["id"] == pid
    # parent sees it, can submit feedback, then complete it
    assert act["id"] in [a["id"] for a in parent1.get("/api/activities", params={"assignee_id": pid}).json()]
    fb = parent1.post(f"/api/activities/{act['id']}/feedback", json={"content": "Loved the dinosaur book."})
    assert fb.status_code == 201
    done = parent1.post(f"/api/activities/{act['id']}/complete")
    assert done.status_code == 200
    assert done.json()["status"] == "completed" and done.json()["completed_at"]
    # specialist sees the parent's feedback and completion
    seen = spec1.get(f"/api/activities/{act['id']}").json()
    assert seen["feedback"][0]["content"] == "Loved the dinosaur book."
    assert seen["feedback"][0]["author"]["full_name"] == "Madina Abenova"
    assert seen["status"] == "completed"
    # reopening clears completion data
    re = spec1.post(f"/api/activities/{act['id']}/reopen").json()
    assert re["status"] == "pending" and re["completed_at"] is None


def test_activity_rules(spec1, parent1, spec2, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    # assignee must belong to the case
    bad = spec1.post(f"/api/plans/{plan['id']}/activities", json={"title": "x", "assignee_id": 5})  # Timur
    assert bad.status_code == 422
    # goal must belong to the plan
    other_goal = plan_of(spec2, cases["BRG-0002"])["goals"][0]["id"]
    assert spec1.post(f"/api/plans/{plan['id']}/activities", json={"title": "x", "goal_id": other_goal}).status_code == 422
    # parents cannot create or edit
    assert parent1.post(f"/api/plans/{plan['id']}/activities", json={"title": "x"}).status_code == 403
    act = next(a for a in plan["activities"] if a["status"] == "pending")
    assert parent1.patch(f"/api/activities/{act['id']}", json={"title": "hack"}).status_code == 403
    # completing through PATCH is not allowed; specialists edit and cancel
    assert spec1.patch(f"/api/activities/{act['id']}", json={"status": "completed"}).status_code == 422
    upd = spec1.patch(f"/api/activities/{act['id']}", json={"title": "Renamed", "status": "in_progress"})
    assert upd.status_code == 200 and upd.json()["title"] == "Renamed"
    # a parent can complete only activities assigned to them
    spec_act = next(
        a
        for a in plan["activities"]
        if a["assignee"] and a["assignee"]["email"] == "daniyar@birge.demo" and a["status"] != "completed"
    )
    assert parent1.post(f"/api/activities/{spec_act['id']}/complete").status_code == 403
    # cancelled activities cannot be completed
    cancelled = next(a for a in plan["activities"] if a["status"] == "cancelled")
    assert spec1.post(f"/api/activities/{cancelled['id']}/complete").status_code == 409
    assert parent1.post(f"/api/activities/{act['id']}/feedback", json={"content": ""}).status_code == 422


def test_activity_filters_and_overdue(spec2, cases):
    cid = cases["BRG-0002"]
    allacts = spec2.get("/api/activities", params={"child_id": cid}).json()
    overdue = spec2.get("/api/activities", params={"child_id": cid, "overdue": True}).json()
    assert {a["title"] for a in overdue} == {"Paired reading, week 2", "Choose and decorate strategy cards"}
    assert all(a["is_overdue"] and a["status"] in ("pending", "in_progress") for a in overdue)
    done = spec2.get("/api/activities", params={"child_id": cid, "status": "completed"}).json()
    assert len(done) == 1 and all(a["status"] == "completed" and not a["is_overdue"] for a in done)
    pid = allacts[0]["assignee"]["id"]
    mine = spec2.get("/api/activities", params={"child_id": cid, "assignee_id": pid}).json()
    assert len(mine) == len(allacts)
    assert spec2.get("/api/activities", params={"status": "nonsense"}).status_code == 422


def test_parent_sees_only_approved_goal_activities(parent1, spec1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    hidden = next(g for g in plan["goals"] if not g["approved_for_parent"])
    created = spec1.post(
        f"/api/plans/{plan['id']}/activities", json={"title": "Break card practice", "goal_id": hidden["id"]}
    ).json()
    pacts = [a["id"] for a in parent1.get("/api/activities").json()]
    assert created["id"] not in pacts
    assert parent1.get(f"/api/activities/{created['id']}").status_code == 404
    pp = parent1.get(f"/api/plans/{plan['id']}").json()
    assert hidden["id"] not in [g["id"] for g in pp["goals"]]


# ------------------------------------------------------------------ observations
def test_session_observations(spec1, spec2, admin, parent1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    goal = plan["goals"][0]
    r = spec1.post(
        f"/api/plans/{plan['id']}/observations",
        json={
            "session_date": today().isoformat(),
            "goal_id": goal["id"],
            "activities_performed": "Cue cards",
            "observations": "Responded after one prompt.",
            "follow_up": "Repeat next week.",
        },
    )
    assert r.status_code == 201
    assert r.json()["specialist"]["full_name"] == "Aigerim Sadykova"
    assert r.json()["goal_title"] == goal["title"]
    future = (today() + timedelta(days=2)).isoformat()
    assert (
        spec1.post(f"/api/plans/{plan['id']}/observations", json={"session_date": future, "observations": "x"}).status_code == 422
    )
    assert (
        spec1.post(
            f"/api/plans/{plan['id']}/observations", json={"session_date": today().isoformat(), "observations": ""}
        ).status_code
        == 422
    )
    listed = spec2.get("/api/observations", params={"child_id": cid}).json()  # co-assigned specialist
    assert len(listed) == 4
    assert admin.get("/api/observations", params={"child_id": cid}).status_code == 200
    assert (
        admin.post(
            f"/api/plans/{plan['id']}/observations", json={"session_date": today().isoformat(), "observations": "x"}
        ).status_code
        == 403
    )
    assert parent1.get("/api/observations", params={"child_id": cid}).status_code == 403
    assert (
        parent1.post(
            f"/api/plans/{plan['id']}/observations", json={"session_date": today().isoformat(), "observations": "x"}
        ).status_code
        == 403
    )


# ------------------------------------------------------------------ audit
def test_audit_events_for_sensitive_operations(admin, spec1, parent1, spec2, cases, db):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    goal = plan["goals"][0]
    spec1.post(f"/api/goals/{goal['id']}/milestones", json={"status": "in_progress", "note": "SECRET-CLINICAL-NOTE"})
    spec1.patch(f"/api/plans/{plan['id']}", json={"status": "on_hold"})
    act = next(a for a in plan_of(spec1, cid, "on_hold")["activities"] if a["status"] == "pending")
    spec1.get(f"/api/children/{cid}")  # allowed view, audited as child.view
    spec2.get(f"/api/children/{cases['BRG-0002']}/report")  # allowed: spec2 is assigned to BRG-0002
    spec1.get(f"/api/children/{cases['BRG-0002']}")  # denied (not assigned)
    parent1.get(f"/api/children/{cases['BRG-0002']}")  # denied
    events = admin.get("/api/audit", params={"limit": 500}).json()
    actions = [e["action"] for e in events]
    for expected in ("auth.login", "goal.milestone", "plan.status_change", "report.generate", "access.denied", "child.view"):
        assert expected in actions, expected
    denied = [e for e in events if e["action"] == "access.denied"]
    assert len(denied) >= 2 and all(e["actor"] for e in denied)
    change = next(e for e in events if e["action"] == "plan.status_change")
    assert change["detail"] == {"from": "active", "to": "on_hold"}
    # audit details store identifiers only, never free-text clinical content
    assert "SECRET-CLINICAL-NOTE" not in str(events)
    assert admin.get("/api/audit", params={"action": "goal."}).json()[0]["action"].startswith("goal.")
    assert db.query(AuditEvent).count() >= len(events) - 0
    assert act  # (activity exists in the on-hold plan)
