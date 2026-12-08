from datetime import date, timedelta
from pathlib import Path

from alembic.config import Config
from sqlalchemy import create_engine, inspect

from alembic import command
from app.models import Activity
from app.progress import is_overdue, task_stats
from app.serializers import today
from tests.conftest import plan_of


# ------------------------------------------------------------------ pure progress logic
def _act(status, due=None):
    return Activity(status=status, due_date=due, title="t", plan_id=1, created_by_id=1)


def test_task_stats_rules():
    t = date(2026, 12, 9)
    acts = [
        _act("completed"),
        _act("pending", t - timedelta(days=1)),
        _act("in_progress", t),
        _act("pending"),
        _act("cancelled", t - timedelta(days=9)),
    ]
    s = task_stats(acts, t)
    assert s == {"total": 4, "completed": 1, "pending": 3, "overdue": 1, "completion_rate": 0.25}
    assert task_stats([], t)["completion_rate"] is None  # no fabricated 0% or 100%
    assert not is_overdue(_act("completed", t - timedelta(days=5)), t)
    assert not is_overdue(_act("pending", t), t)  # due today is not overdue


# ------------------------------------------------------------------ progress endpoint
def test_child_progress_reflects_database_and_updates(spec1, parent1, cases):
    cid = cases["BRG-0001"]
    p = spec1.get(f"/api/children/{cid}/progress").json()
    assert p["tasks"] == {"total": 7, "completed": 4, "pending": 3, "overdue": 1, "completion_rate": round(4 / 7, 4)}
    assert p["goals"]["total"] == 4
    assert p["goals"]["milestones_reached"] == 1
    assert [g["title"] for g in p["goals"]["needs_review"]] == ["Uses a visual schedule to move between activities"]
    assert len(p["milestone_history"]) == 5 and p["observation_count"] == 3
    assert len(p["weekly_completions"]) == 8
    assert sum(w["completed"] for w in p["weekly_completions"]) == 4
    assert p["recent_changes"] == sorted(p["recent_changes"], key=lambda e: e["at"], reverse=True)
    overdue = next(a for a in spec1.get("/api/activities", params={"child_id": cid, "overdue": True}).json())
    parent1.post(f"/api/activities/{overdue['id']}/complete")
    q = spec1.get(f"/api/children/{cid}/progress").json()
    assert q["tasks"]["completed"] == 5 and q["tasks"]["overdue"] == 0
    assert q["tasks"]["completion_rate"] == round(5 / 7, 4)
    assert q["goals"]["by_status"] == p["goals"]["by_status"]  # milestones untouched by task completion
    assert sum(w["completed"] for w in q["weekly_completions"]) == 5


def test_parent_progress_hides_unapproved_goals_and_observations(parent1, cases):
    p = parent1.get(f"/api/children/{cases['BRG-0001']}/progress").json()
    assert p["goals"]["total"] == 3  # the unapproved goal is excluded
    assert p["observation_count"] is None
    assert all(e["type"] != "observation" for e in p["recent_changes"])
    assert "clinical assessment" in p["notice"]


# ------------------------------------------------------------------ dashboard
def test_dashboard_metrics_come_from_records(admin, spec1, spec2, cases):
    d = admin.get("/api/dashboard").json()
    assert d["scope"] == "organization"
    assert (d["active_cases"], d["active_specialists"], d["active_plans"]) == (4, 2, 2)
    assert d["pending_activities"] == 3 + 4 and d["overdue_activities"] == 1 + 2
    review_cases = {c["case_code"] for c in d["cases_requiring_review"]}
    assert review_cases == {"BRG-0001", "BRG-0002"}
    assert d["recent_activity"] and d["recent_activity"][0]["at"] >= d["recent_activity"][-1]["at"]
    # metrics change when records change
    plan = plan_of(spec2, cases["BRG-0002"])
    spec2.post(f"/api/plans/{plan['id']}/activities", json={"title": "Extra", "due_date": "2020-01-01"})
    d2 = admin.get("/api/dashboard").json()
    assert d2["pending_activities"] == d["pending_activities"] + 1
    assert d2["overdue_activities"] == d["overdue_activities"] + 1
    # a specialist only sees their own caseload
    s = spec1.get("/api/dashboard").json()
    assert s["scope"] == "assigned_cases" and s["active_cases"] == 2  # BRG-0001 + BRG-0003 (0005 paused)
    assert s["active_plans"] == 1


# ------------------------------------------------------------------ report
def test_report_generated_from_records(admin, spec1, cases):
    cid = cases["BRG-0001"]
    r = spec1.get(f"/api/children/{cid}/report")
    assert r.status_code == 200
    rep = r.json()
    assert rep["case"]["case_code"] == "BRG-0001"
    plan = rep["plans"][0]
    assert len(plan["goals"]) == 4 and plan["activity_stats"]["total"] == 7
    assert {g["status"] for g in plan["goals"]} >= {"milestone_reached", "in_progress", "not_started"}
    assert plan["review_date"] == (today() + timedelta(days=9)).isoformat()
    assert len(rep["recent_observations"]) == 3
    assert rep["overall"]["tasks"]["completed"] == 4
    assert "not a medical" in rep["disclaimer"]
    assert admin.get(f"/api/children/{cid}/report").status_code == 200
    ev = [e["action"] for e in admin.get("/api/audit", params={"action": "report"}).json()]
    assert ev.count("report.generate") >= 2


# ------------------------------------------------------------------ migrations
def test_alembic_migrations_build_the_full_schema(tmp_path):
    root = Path(__file__).resolve().parent.parent
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    url = f"sqlite:///{(tmp_path / 'm.db').as_posix()}"
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    tables = set(inspect(create_engine(url)).get_table_names())
    expected = {
        "organizations",
        "users",
        "memberships",
        "child_profiles",
        "case_assignments",
        "parent_children",
        "consent_records",
        "support_plans",
        "plan_specialists",
        "goals",
        "goal_milestones",
        "activities",
        "activity_feedback",
        "session_observations",
        "audit_events",
    }
    assert expected <= tables
    command.check(cfg)  # models and migrations are in sync
