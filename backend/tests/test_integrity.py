"""Mission 02: consistency between dashboard, case progress and report; progress-engine invariants."""

from datetime import timedelta

from app.serializers import today
from tests.conftest import plan_of


def _goal_statuses(client, cid):
    return {g["id"]: g["status"] for g in plan_of(client, cid)["goals"]}


def test_report_and_case_progress_share_the_same_numbers(spec1, cases):
    cid = cases["BRG-0001"]
    prog = spec1.get(f"/api/children/{cid}/progress").json()
    rep = spec1.get(f"/api/children/{cid}/report").json()
    assert rep["overall"]["tasks"] == prog["tasks"]
    assert rep["overall"]["goals"]["by_status"] == prog["goals"]["by_status"]
    assert [g["goal_id"] for g in rep["overall"]["goals"]["needs_review"]] == [
        g["goal_id"] for g in prog["goals"]["needs_review"]
    ]
    # per-plan activity stats add up to the overall figure for a single-plan case
    assert sum(p["activity_stats"]["total"] for p in rep["plans"]) == prog["tasks"]["total"]
    # and activities listed on the case page agree with the counts
    acts = spec1.get("/api/activities", params={"child_id": cid}).json()
    live = [a for a in acts if a["status"] != "cancelled"]
    assert len(live) == prog["tasks"]["total"]
    assert sum(a["status"] == "completed" for a in live) == prog["tasks"]["completed"]
    assert sum(a["is_overdue"] for a in live) == prog["tasks"]["overdue"]


def test_dashboard_equals_sum_over_active_plans(admin):
    d = admin.get("/api/dashboard").json()
    plans = admin.get("/api/plans", params={"status": "active"}).json()
    acts = [a for p in plans for a in p["activities"] if a["status"] != "cancelled"]
    assert d["active_plans"] == len(plans)
    assert d["pending_activities"] == sum(a["status"] in ("pending", "in_progress") for a in acts)
    assert d["overdue_activities"] == sum(a["is_overdue"] for a in acts)
    assert d["completion_rate"] == round(sum(a["status"] == "completed" for a in acts) / len(acts), 4)


def test_progress_is_deterministic(spec1, cases):
    cid = cases["BRG-0001"]
    a = spec1.get(f"/api/children/{cid}/progress").json()
    b = spec1.get(f"/api/children/{cid}/progress").json()
    assert a == b


def test_observations_and_feedback_never_change_goal_status(spec1, parent1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    before = _goal_statuses(spec1, cid)
    goal = plan["goals"][0]
    spec1.post(
        f"/api/plans/{plan['id']}/observations",
        json={
            "session_date": today().isoformat(),
            "goal_id": goal["id"],
            "observations": "Excellent session, goal clearly achieved.",
        },
    )
    act = next(a for a in plan["activities"] if a["status"] == "pending" and a["assignee"]["email"] == "madina@birge.demo")
    parent1.post(f"/api/activities/{act['id']}/feedback", json={"content": "She mastered it!"})
    parent1.post(f"/api/activities/{act['id']}/complete")
    assert _goal_statuses(spec1, cid) == before
    prog = spec1.get(f"/api/children/{cid}/progress").json()
    assert len(prog["milestone_history"]) == 5  # only documented milestones, not observations/feedback


def test_milestone_documentation_is_the_only_status_change_and_is_ordered(spec1, cases):
    cid = cases["BRG-0001"]
    goal = plan_of(spec1, cid)["goals"][0]
    spec1.post(f"/api/goals/{goal['id']}/milestones", json={"status": "milestone_reached", "note": "Documented."})
    g = spec1.get(f"/api/goals/{goal['id']}").json()
    assert g["status"] == "milestone_reached"
    stamps = [m["recorded_at"] for m in g["milestones"]]
    assert stamps == sorted(stamps) and g["milestones"][-1]["note"] == "Documented."
    # a goal that reached its milestone no longer counts as "requiring review"
    prog = spec1.get(f"/api/children/{cid}/progress").json()
    assert goal["id"] not in [x["goal_id"] for x in prog["goals"]["needs_review"]]


def test_overdue_boundary_is_calendar_day_in_almaty(spec1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    t = today()

    def mk(due):
        return spec1.post(f"/api/plans/{plan['id']}/activities", json={"title": f"due {due}", "due_date": due.isoformat()}).json()

    assert mk(t)["is_overdue"] is False
    assert mk(t + timedelta(days=1))["is_overdue"] is False
    assert mk(t - timedelta(days=1))["is_overdue"] is True
    done = spec1.post(f"/api/activities/{mk(t - timedelta(days=3))['id']}/complete").json()
    assert done["is_overdue"] is False  # completed work is never overdue


def test_cancelling_or_reopening_keeps_stats_consistent(spec1, cases):
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    base = spec1.get(f"/api/children/{cid}/progress").json()["tasks"]
    act = next(a for a in plan["activities"] if a["status"] == "pending")
    spec1.patch(f"/api/activities/{act['id']}", json={"status": "cancelled"})
    t = spec1.get(f"/api/children/{cid}/progress").json()["tasks"]
    assert t["total"] == base["total"] - 1  # cancelled work leaves the denominator
    done = next(a for a in plan["activities"] if a["status"] == "completed")
    spec1.post(f"/api/activities/{done['id']}/reopen")
    t2 = spec1.get(f"/api/children/{cid}/progress").json()["tasks"]
    assert t2["completed"] == t["completed"] - 1
    assert spec1.get("/api/activities", params={"status": "completed"}).json()
    assert all(a["completed_at"] is None for a in spec1.get("/api/activities", params={"status": "pending"}).json())


def test_relationship_validation_blocks_cross_case_and_cross_org_links(admin, spec1, cases):
    users = {u["email"]: u["id"] for u in admin.get("/api/users").json()}
    # assigning a specialist/parent account from another case or role into a wrong slot is refused
    assert (
        admin.put(f"/api/children/{cases['BRG-0001']}/specialists", json={"ids": [users["madina@birge.demo"]]}).status_code == 422
    )
    assert admin.put(f"/api/children/{cases['BRG-0001']}/parents", json={"ids": [users["aigerim@birge.demo"]]}).status_code == 422
    plan = plan_of(spec1, cases["BRG-0001"])
    # Timur is a parent of other cases but not of BRG-0001
    r = spec1.post(f"/api/plans/{plan['id']}/activities", json={"title": "x", "assignee_id": users["timur@birge.demo"]})
    assert r.status_code == 422
    assert (
        spec1.post(
            f"/api/children/{cases['BRG-0001']}/plans", json={"title": "x", "specialist_ids": [users["daniyar@birge.demo"] + 100]}
        ).status_code
        == 422
    )
