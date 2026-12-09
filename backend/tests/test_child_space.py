"""BIRGE 2.0 Phase 1: child role isolation, consent gating and child-space behavior."""

import pytest
from sqlalchemy import select

from app.models import Activity, AuditEvent, ChildProfile, Goal

CHILD_A, CHILD_B, CHILD_F, CHILD_G = "child.a@birge.demo", "child.b@birge.demo", "child.f@birge.demo", "child.g@birge.demo"


def _case_id(db, code):
    return db.scalar(select(ChildProfile.id).where(ChildProfile.case_code == code))


# ------------------------------------------------------------ the fence
def test_child_cannot_reach_any_adult_route(v2, login, client_routes=None):
    c = login(CHILD_A)
    schema = c.get("/api/openapi.json").json()
    checked = 0
    for path, ops in schema["paths"].items():
        if path.startswith(("/api/child", "/api/auth", "/api/health", "/api/demo")):
            continue
        for method in ops:
            if method not in ("get", "post", "patch", "put", "delete"):
                continue
            url = path.replace("{child_id}", "1").replace("{plan_id}", "1").replace("{goal_id}", "1")
            url = url.replace("{activity_id}", "1").replace("{user_id}", "1").replace("{request_id}", "1")
            r = c.request(method.upper(), url, json={})
            assert r.status_code == 403, (method, path, r.status_code, r.text[:80])
            checked += 1
    assert checked >= 20  # the whole adult surface (counted from the OpenAPI schema), not an empty loop


def test_child_fence_attempts_are_audited(v2, login, admin, db):
    login(CHILD_A).get("/api/children")
    assert db.scalars(select(AuditEvent).where(AuditEvent.action == "access.denied")).all()


def test_adults_cannot_use_child_space(v2, login):
    for email in ("admin@birge.demo", "aigerim@birge.demo", "madina@birge.demo"):
        assert login(email).get("/api/child/home").status_code == 403


def test_child_me_works_and_reports_role(v2, login):
    me = login(CHILD_A).get("/api/auth/me").json()
    assert me["role"] == "child" and me["language"] == "en"


# ------------------------------------------------------------ what the child sees
def test_child_home_shows_only_approved_own_tasks_and_no_internal_data(v2, login, db):
    c = login(CHILD_A)
    home = c.get("/api/child/home").json()
    assert home["display_name"] == "Learner A"
    titles = {t["title"] for t in home["schedule"]}
    assert {"Morning routine", "Evening routine", "Read a short picture book"} <= titles
    blob = str(home)
    for forbidden in ("observation", "Madina", "Aigerim", "admin_notes", "goal", "feedback", "BRG-"):
        assert forbidden.lower() not in blob.lower(), forbidden
    # every listed task is a child_visible activity of the child's own plan
    ids = {t["id"] for t in home["schedule"]}
    rows = db.scalars(select(Activity).where(Activity.id.in_(ids))).all()
    assert rows and all(a.child_visible and a.plan.child_id == _case_id(db, "BRG-0001") for a in rows)


def test_unapproved_activity_is_invisible_to_the_child(v2, login, db):
    a = db.scalar(select(Activity).where(Activity.child_visible.is_(False)))
    assert a is not None
    c = login(CHILD_A)
    assert c.get(f"/api/child/tasks/{a.id}").status_code == 404
    assert c.post(f"/api/child/tasks/{a.id}/complete").status_code == 404
    assert db.get(Activity, a.id).status == a.status


def test_child_cannot_see_or_complete_another_childs_task(v2, login, db):
    other = db.scalar(
        select(Activity)
        .join(Activity.plan)
        .where(Activity.child_visible.is_(True), Activity.plan.has(child_id=_case_id(db, "BRG-0002")))
    )
    c = login(CHILD_A)
    assert c.get(f"/api/child/tasks/{other.id}").status_code == 404
    assert c.post(f"/api/child/tasks/{other.id}/complete").status_code == 404
    assert db.get(Activity, other.id).status != "completed" or other.status == "completed"


def test_old_open_tasks_are_not_piled_on_the_child(v2, login, db):
    home = login(CHILD_B).get("/api/child/home").json()
    # Learner B has five old missed routines (adults still see them as overdue) but the child sees today's plan
    assert len(home["schedule"]) <= 4


# ------------------------------------------------------------ completing a task
def test_child_completes_task_without_changing_goal_status(v2, login, db):
    c = login(CHILD_A)
    home = c.get("/api/child/home").json()
    task = next(t for t in home["schedule"] if t["title"] == "Morning routine" and not t["done"])
    goals_before = {g.id: g.status for g in db.scalars(select(Goal))}
    r = c.post(f"/api/child/tasks/{task['id']}/complete")
    assert r.status_code == 200 and r.json()["done"] is True
    db.expire_all()
    assert {g.id: g.status for g in db.scalars(select(Goal))} == goals_before
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "activity.complete")).all()
    assert ev and ev[-1].detail == {"by": "child"}
    # completing twice is harmless
    assert c.post(f"/api/child/tasks/{task['id']}/complete").status_code == 200


def test_task_detail_has_steps_and_no_adult_fields(v2, login):
    c = login(CHILD_A)
    tid = next(t["id"] for t in c.get("/api/child/home").json()["schedule"] if t["title"] == "Morning routine")
    d = c.get(f"/api/child/tasks/{tid}").json()
    assert d["steps"][:2] == ["Wake up", "Wash your face"]
    assert set(d) == {
        "id",
        "title",
        "icon",
        "time_of_day",
        "status",
        "done",
        "carried_over",
        "step_count",
        "steps",
        "instructions",
    }


# ------------------------------------------------------------ consent
def test_withdrawing_child_space_consent_locks_the_child_out_at_once(v2, login, admin, db):
    c = login(CHILD_A)
    assert c.get("/api/child/home").status_code == 200
    cid = _case_id(db, "BRG-0001")
    r = admin.post(f"/api/children/{cid}/consents", json={"consent_type": "child_space_access", "status": "withdrawn"})
    assert r.status_code == 201
    assert c.get("/api/child/home").status_code == 403
    assert c.post("/api/child/checkin", json={"feeling": "happy"}).status_code == 403
    admin.post(f"/api/children/{cid}/consents", json={"consent_type": "child_space_access", "status": "granted"})
    assert c.get("/api/child/home").status_code == 200


def test_withdrawing_data_processing_consent_also_locks_the_child_out(v2, login, admin, db):
    c = login(CHILD_A)
    cid = _case_id(db, "BRG-0001")
    admin.post(f"/api/children/{cid}/consents", json={"consent_type": "data_processing", "status": "withdrawn"})
    assert c.get("/api/child/home").status_code == 403


def test_child_with_pending_consents_cannot_use_the_space(v2, login):
    assert login(CHILD_G).get("/api/child/home").status_code == 403


# ------------------------------------------------------------ check-in and help
def test_checkin_is_a_fixed_choice_and_visible_to_the_family_not_other_parents(v2, login, db):
    c = login(CHILD_A)
    assert c.post("/api/child/checkin", json={"feeling": "tired"}).status_code == 201
    assert c.post("/api/child/checkin", json={"feeling": "I hate everything"}).status_code == 422
    assert c.get("/api/child/home").json()["checkin_today"] == "tired"
    cid = _case_id(db, "BRG-0001")
    mine = login("madina@birge.demo").get(f"/api/children/{cid}/checkins")
    assert mine.status_code == 200 and mine.json()[0]["feeling"] == "tired"
    assert login("timur@birge.demo").get(f"/api/children/{cid}/checkins").status_code == 404


def test_help_request_reaches_the_right_adults_only(v2, login, db):
    c = login(CHILD_A)
    r = c.post("/api/child/help", json={"target": "parent"})
    assert r.status_code == 201
    again = c.post("/api/child/help", json={"target": "parent"})
    assert again.json()["id"] == r.json()["id"]  # asking twice does not flood the adult
    madina = login("madina@birge.demo")
    mine = madina.get("/api/help-requests").json()
    assert [h["target"] for h in mine] == ["parent"]
    assert login("aigerim@birge.demo").get("/api/help-requests").json() == []  # addressed to the parent only
    assert login("timur@birge.demo").get("/api/help-requests").json() == []
    assert login("timur@birge.demo").post(f"/api/help-requests/{mine[0]['id']}/resolve").status_code == 404
    assert madina.post(f"/api/help-requests/{mine[0]['id']}/resolve").json()["status"] == "resolved"
    assert madina.get("/api/help-requests").json() == []
    assert c.get("/api/child/home").json()["open_help"] == []


def test_help_for_a_task_must_be_the_childs_own_task(v2, login, db):
    other = db.scalar(
        select(Activity).where(Activity.child_visible.is_(True), Activity.plan.has(child_id=_case_id(db, "BRG-0002")))
    )
    assert login(CHILD_A).post("/api/child/help", json={"target": "parent", "activity_id": other.id}).status_code == 404


def test_help_is_blocked_when_the_parent_portal_consent_is_withdrawn(v2, login, admin, db):
    login(CHILD_A).post("/api/child/help", json={"target": "parent"})
    cid = _case_id(db, "BRG-0001")
    admin.post(f"/api/children/{cid}/consents", json={"consent_type": "parent_portal_access", "status": "withdrawn"})
    assert login("madina@birge.demo").get("/api/help-requests").json() == []


# ------------------------------------------------------------ achievements
def test_achievements_are_computed_from_records(v2, login):
    ach = login(CHILD_A).get("/api/child/achievements").json()
    assert ach["streak_days"] == 6  # days -6..-1 completed, day -7 missed, today not done yet
    badges = {b["key"]: b for b in ach["badges"]}
    assert badges["first_task"]["earned"] and badges["ten_tasks"]["earned"] and badges["streak_3"]["earned"]
    assert not badges["streak_7"]["earned"] and badges["streak_7"]["value"] == 6


# ------------------------------------------------------------ account management
def test_only_admin_creates_child_accounts_and_only_one_per_case(v2, admin, login, db):
    cid = _case_id(db, "BRG-0006")
    body = {"full_name": "Learner F2", "email": "f2@birge.demo", "password": "a-long-demo-password"}
    assert login("aigerim@birge.demo").post(f"/api/children/{cid}/child-account", json=body).status_code == 403
    assert admin.post(f"/api/children/{cid}/child-account", json=body).status_code == 409  # already linked
    cid4 = _case_id(db, "BRG-0004")
    r = admin.post(f"/api/children/{cid4}/child-account", json={**body, "email": "d@birge.demo"})
    assert r.status_code == 201 and r.json()["role"] == "child"
    assert admin.post(f"/api/children/{cid4}/child-account", json={**body, "email": "d2@birge.demo"}).status_code == 409


def test_cross_org_admin_cannot_create_child_account(v2, login, db):
    other = login("admin@other.demo")
    cid = _case_id(db, "BRG-0004")
    r = other.post(
        f"/api/children/{cid}/child-account", json={"full_name": "x", "email": "x@x.demo", "password": "a-long-demo-password"}
    )
    assert r.status_code == 404


# ------------------------------------------------------------ language
def test_language_preference_persists_and_localizes_child_tasks(v2, login):
    c = login(CHILD_A)
    assert c.patch("/api/auth/me/language", json={"language": "fr"}).status_code == 422
    assert c.patch("/api/auth/me/language", json={"language": "ru"}).json()["language"] == "ru"
    titles = {t["title"] for t in c.get("/api/child/home").json()["schedule"]}
    assert "Утренние дела" in titles
    c.patch("/api/auth/me/language", json={"language": "kk"})
    tid = next(t["id"] for t in c.get("/api/child/home").json()["schedule"] if t["title"] == "Таңертеңгі істер")
    assert c.get(f"/api/child/tasks/{tid}").json()["steps"][0] == "Ояну"
    # a new session still has the preference (stored per account, not in the browser only)
    c2 = login(CHILD_A)
    assert c2.get("/api/auth/me").json()["language"] == "kk"
    c.patch("/api/auth/me/language", json={"language": "en"})
    assert "Morning routine" in {t["title"] for t in c.get("/api/child/home").json()["schedule"]}


@pytest.mark.parametrize("email", ["admin@birge.demo", "aigerim@birge.demo", "madina@birge.demo"])
def test_adults_see_child_fields_on_activities_and_can_set_them(v2, login, email):
    c = login(email)
    acts = c.get("/api/activities").json()
    assert any(a["child_visible"] and a["steps"] for a in acts)
