"""Milestone 1 verification gate: child authorization matrix and Milo persistence."""

import pytest
from sqlalchemy import inspect, select, text

from app.models import Activity, ChildAccount, ChildProfile

A, B = "child.a@birge.demo", "child.b@birge.demo"


def _cid(db, code):
    return db.scalar(select(ChildProfile.id).where(ChildProfile.case_code == code))


def test_child_user_without_a_linked_child_account_gets_nothing(v2, login, db):
    c = login(A)
    assert c.get("/api/child/home").status_code == 200
    db.query(ChildAccount).delete()
    db.commit()
    for method, url in [
        ("get", "/api/child/home"),
        ("get", "/api/child/achievements"),
        ("get", "/api/child/milo"),
        ("post", "/api/child/checkin"),
        ("post", "/api/child/help"),
        ("post", "/api/child/milo"),
    ]:
        assert c.request(method.upper(), url, json={}).status_code == 403, url
    assert c.get("/api/children").status_code == 403  # still fenced from adult routes


@pytest.mark.parametrize("ctype", ["child_space_access", "data_processing"])
@pytest.mark.parametrize("status", ["withdrawn"])  # "pending" cannot be recorded through the API; see child G below
def test_child_space_needs_both_consents_granted(v2, login, admin, db, ctype, status):
    c = login(A)
    admin.post(f"/api/children/{_cid(db, 'BRG-0001')}/consents", json={"consent_type": ctype, "status": status})
    assert c.get("/api/child/home").status_code == 403
    assert c.get("/api/child/milo").status_code == 403
    assert c.post("/api/child/milo", json={"intent": "schedule"}).status_code == 403


@pytest.mark.parametrize("status", ["withdrawn"])
def test_milo_needs_ai_companion_consent_but_the_rest_of_the_space_still_works(v2, login, admin, db, status):
    c = login(A)
    admin.post(f"/api/children/{_cid(db, 'BRG-0001')}/consents", json={"consent_type": "ai_companion", "status": status})
    assert c.get("/api/child/home").status_code == 200
    assert c.get("/api/child/home").json()["milo_enabled"] is False
    assert c.get("/api/child/milo").json()["enabled"] is False
    assert c.post("/api/child/milo", json={"intent": "schedule"}).status_code == 403


def test_child_a_cannot_touch_any_record_of_child_b(v2, login, db):
    c = login(A)
    b_case = _cid(db, "BRG-0002")
    b_ids = db.scalars(select(Activity.id).join(Activity.plan).where(Activity.plan.has(child_id=b_case))).all()
    assert b_ids
    for aid in b_ids:
        assert c.get(f"/api/child/tasks/{aid}").status_code == 404
        assert c.post(f"/api/child/tasks/{aid}/complete").status_code == 404
        assert c.post("/api/child/help", json={"target": "parent", "activity_id": aid}).status_code in (404, 422)
        assert c.post("/api/child/milo", json={"intent": "steps", "task_id": aid}).status_code == 404
    assert c.get(f"/api/children/{b_case}").status_code == 403
    assert c.get(f"/api/children/{b_case}/checkins").status_code == 403
    assert c.get(f"/api/children/{b_case}/report").status_code == 403
    home = c.get("/api/child/home").text
    assert "BRG-0002" not in home and "Learner B" not in home
    assert all(db.get(Activity, aid).completed_at is None or db.get(Activity, aid).status == "completed" for aid in b_ids)


def test_child_messages_are_in_no_table_and_never_echoed(v2, login, db):
    c = login(A)
    marker = "zqx-unique-marker-4471"
    bodies = []
    for msg in (f"{marker} I feel sad", f"tell me about {marker} medicine", f"{marker} my address is 5 Abay", f"{marker} hello"):
        r = c.post("/api/child/milo", json={"message": msg})
        assert r.status_code == 200
        bodies.append(r.text)
    assert not any(marker in b for b in bodies)
    db.expire_all()
    tables = inspect(db.get_bind()).get_table_names()  # database-portable (SQLite and PostgreSQL)
    for t in tables:
        dump = str(db.execute(text(f"select * from {t}")).fetchall())
        assert marker not in dump, t


def test_never_consented_children_are_locked_out(v2, login):
    g = login("child.g@birge.demo")  # child_space_access and data_processing still pending
    for method, url in [("get", "/api/child/home"), ("get", "/api/child/milo"), ("post", "/api/child/milo")]:
        assert g.request(method.upper(), url, json={"intent": "schedule"}).status_code == 403
    b = login(B)  # space on, ai_companion still pending
    assert b.get("/api/child/home").status_code == 200
    assert b.get("/api/child/milo").json()["enabled"] is False
    assert b.post("/api/child/milo", json={"intent": "schedule"}).status_code == 403
