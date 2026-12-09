"""Mission 02 audit: negative / regression tests for authorization and session handling."""

import re
from datetime import UTC, datetime, timedelta

import pytest

from app.main import app
from app.models import Activity, AuditEvent, User
from app.seed import ACCOUNTS, DEMO_PASSWORD
from app.serializers import ALMATY, today
from tests.conftest import plan_of

PUBLIC = {
    ("POST", "/api/auth/login"),
    ("POST", "/api/auth/logout"),
    ("GET", "/api/health"),
    ("GET", "/api/demo/accounts"),
    ("POST", "/api/demo/login"),
}  # 404 unless BIRGE_DEMO_MODE


def _api_routes():
    """Route table from the OpenAPI schema (robust to how routers are mounted)."""
    for path, ops in app.openapi()["paths"].items():
        for method in ops:
            yield method.upper(), path


def test_every_route_requires_authentication(make_client):
    """Enumerates the real route table so a newly added endpoint cannot ship unauthenticated."""
    c = make_client()
    checked = 0
    for method, path in _api_routes():
        if (method, path) in PUBLIC:
            continue
        url = re.sub(r"\{[^}]+\}", "1", path)
        r = c.request(method, url, json={} if method != "GET" else None)
        assert r.status_code == 401, (method, path, r.status_code)
        checked += 1
    assert checked >= 30


def _victim_resources(spec1, cases):
    """Resources belonging to BRG-0001 (family of parent1; specialists 1 & 2)."""
    cid = cases["BRG-0001"]
    plan = plan_of(spec1, cid)
    return {
        "child": cid,
        "plan": plan["id"],
        "goal": plan["goals"][0]["id"],
        "activity": next(a["id"] for a in plan["activities"] if a["status"] == "pending"),
    }


def _attack_requests(r):
    c, p, g, a = r["child"], r["plan"], r["goal"], r["activity"]
    return [
        ("GET", f"/api/children/{c}", None),
        ("PATCH", f"/api/children/{c}", {"status": "closed"}),
        ("PUT", f"/api/children/{c}/specialists", {"ids": []}),
        ("PUT", f"/api/children/{c}/parents", {"ids": []}),
        ("GET", f"/api/children/{c}/consents", None),
        ("POST", f"/api/children/{c}/consents", {"consent_type": "data_processing", "status": "withdrawn"}),
        ("GET", f"/api/children/{c}/progress", None),
        ("GET", f"/api/children/{c}/report", None),
        ("GET", f"/api/plans/{p}", None),
        ("PATCH", f"/api/plans/{p}", {"title": "pwned"}),
        ("POST", f"/api/children/{c}/plans", {"title": "pwned"}),
        ("POST", f"/api/plans/{p}/goals", {"title": "pwned"}),
        ("POST", f"/api/plans/{p}/activities", {"title": "pwned"}),
        ("POST", f"/api/plans/{p}/observations", {"session_date": "2020-01-01", "observations": "pwned"}),
        ("GET", f"/api/goals/{g}", None),
        ("PATCH", f"/api/goals/{g}", {"title": "pwned"}),
        ("POST", f"/api/goals/{g}/milestones", {"status": "milestone_reached", "note": "pwned"}),
        ("GET", f"/api/activities/{a}", None),
        ("PATCH", f"/api/activities/{a}", {"title": "pwned"}),
        ("POST", f"/api/activities/{a}/complete", None),
        ("POST", f"/api/activities/{a}/reopen", None),
        ("POST", f"/api/activities/{a}/feedback", {"content": "pwned"}),
        ("GET", f"/api/observations?child_id={c}", None),
    ]


@pytest.mark.parametrize("attacker", ["parent2", "parent3", "other_admin", "other_specialist"])
def test_idor_matrix_outsiders_never_succeed(make_client, spec1, cases, attacker):
    """parent2 (other family), parent3 (portal consent pending) and other-org users get no 2xx anywhere."""
    victim = _victim_resources(spec1, cases)
    c = make_client(attacker)
    for method, url, body in _attack_requests(victim):
        r = c.request(method, url, json=body)
        assert r.status_code in (403, 404), (attacker, method, url, r.status_code, r.text[:120])
    # nothing was modified
    plan = plan_of(spec1, cases["BRG-0001"])
    assert plan["title"] != "pwned" and plan["status"] == "active"


def test_idor_matrix_unassigned_specialist_and_parent_writes(make_client, spec1, cases):
    """specialist1 is not assigned to BRG-0002; every access to its resources is refused."""
    spec2 = make_client("specialist2")
    victim = {
        "child": cases["BRG-0002"],
        "plan": plan_of(spec2, cases["BRG-0002"])["id"],
    }
    p = plan_of(spec2, cases["BRG-0002"])
    victim["goal"], victim["activity"] = p["goals"][0]["id"], p["activities"][0]["id"]
    for method, url, body in _attack_requests(victim):
        r = spec1.request(method, url, json=body)
        assert r.status_code in (403, 404), (method, url, r.status_code)


def test_admin_cannot_write_clinical_content_or_act_as_parent(admin, spec1, cases):
    v = _victim_resources(spec1, cases)
    for method, url, body in [
        ("POST", f"/api/plans/{v['plan']}/goals", {"title": "x"}),
        ("POST", f"/api/goals/{v['goal']}/milestones", {"status": "in_progress", "note": "x"}),
        ("POST", f"/api/activities/{v['activity']}/complete", None),
        ("POST", f"/api/activities/{v['activity']}/feedback", {"content": "x"}),
        ("PATCH", f"/api/activities/{v['activity']}", {"title": "x"}),
    ]:
        assert admin.request(method, url, json=body).status_code == 403, url


def test_parent_cannot_escalate_via_user_or_child_endpoints(parent1, cases):
    assert parent1.patch("/api/users/1", json={"is_active": False}).status_code == 403
    assert parent1.patch(f"/api/children/{cases['BRG-0001']}", json={"status": "closed"}).status_code == 403
    assert parent1.put(f"/api/children/{cases['BRG-0001']}/parents", json={"ids": [4, 5]}).status_code == 403
    assert parent1.get("/api/users").status_code == 403


# ------------------------------------------------------------------ consent (confirmed bug: history bypass)
def test_withdrawn_portal_consent_closes_every_parent_endpoint(make_client, admin, cases):
    """Regression: list endpoints used any historical 'granted' row, so withdrawal did not hide data."""
    parent1 = make_client("parent1")
    cid = cases["BRG-0001"]
    assert parent1.get("/api/activities", params={"child_id": cid}).json() != []
    parent1.post(f"/api/children/{cid}/consents", json={"consent_type": "parent_portal_access", "status": "withdrawn"})
    assert parent1.get("/api/plans", params={"child_id": cid}).json() == []
    assert parent1.get("/api/activities").json() == []
    assert parent1.get(f"/api/children/{cid}/progress").status_code == 403
    assert parent1.get(f"/api/children/{cid}").json()["active_plan"] is None
    # re-granting restores access
    parent1.post(f"/api/children/{cid}/consents", json={"consent_type": "parent_portal_access", "status": "granted"})
    assert parent1.get("/api/activities").json() != []


# ------------------------------------------------------------------ sessions
def test_password_change_invalidates_existing_sessions(make_client, admin, db):
    victim = make_client("parent1")
    assert victim.get("/api/auth/me").status_code == 200
    uid = db.query(User).filter_by(email="madina@birge.demo").one().id
    assert admin.patch(f"/api/users/{uid}", json={"password": "a-brand-new-password"}).status_code == 200
    assert victim.get("/api/auth/me").status_code == 401  # old token no longer valid
    c = make_client()
    assert c.post("/api/auth/login", json={"email": "madina@birge.demo", "password": "a-brand-new-password"}).status_code == 200


def test_expired_token_rejected(make_client):
    import jwt

    from app.config import get_settings

    c = make_client()
    tok = jwt.encode({"sub": "1", "exp": datetime.now(UTC) - timedelta(minutes=1)}, get_settings().secret_key, algorithm="HS256")
    c.cookies.set("birge_session", tok)
    assert c.get("/api/auth/me").status_code == 401
    none_alg = jwt.encode({"sub": "1", "exp": datetime.now(UTC) + timedelta(hours=1)}, "", algorithm="none")
    c.cookies.set("birge_session", none_alg)
    assert c.get("/api/auth/me").status_code == 401


def test_login_rate_limit_blocks_brute_force_but_not_valid_users_elsewhere(make_client):
    c = make_client()
    for _ in range(5):
        assert c.post("/api/auth/login", json={"email": "admin@birge.demo", "password": "bad-guess"}).status_code == 401
    r = c.post("/api/auth/login", json={"email": "admin@birge.demo", "password": DEMO_PASSWORD})
    assert r.status_code == 429 and "Retry-After" in r.headers
    # a different account is unaffected
    assert (
        make_client().post("/api/auth/login", json={"email": "madina@birge.demo", "password": DEMO_PASSWORD}).status_code == 200
    )


def test_failed_logins_are_visible_to_the_organization_admin(make_client, admin, db):
    make_client().post("/api/auth/login", json={"email": "madina@birge.demo", "password": "wrong-password"})
    events = admin.get("/api/audit", params={"action": "auth.login_failed"}).json()
    assert len(events) == 1 and events[0]["actor"]["full_name"] == "Madina Abenova"
    assert "wrong-password" not in str(events)
    # unknown emails are logged without an org and never leak into another org's log
    make_client().post("/api/auth/login", json={"email": "ghost@nowhere.kz", "password": "x"})
    assert db.query(AuditEvent).filter_by(action="auth.login_failed", organization_id=None).count() == 1


# ------------------------------------------------------------------ browser-facing hardening
def test_cross_origin_state_changes_are_refused(make_client, cases):
    c = make_client("parent1")
    evil = c.post(
        f"/api/children/{cases['BRG-0001']}/consents",
        headers={"Origin": "https://evil.example"},
        json={"consent_type": "data_processing", "status": "withdrawn"},
    )
    assert evil.status_code == 403
    good = c.post(
        f"/api/children/{cases['BRG-0001']}/consents",
        headers={"Origin": "http://localhost:3000"},
        json={"consent_type": "data_processing", "status": "granted"},
    )
    assert good.status_code == 201
    assert c.get("/api/auth/me", headers={"Origin": "https://evil.example"}).status_code == 200  # reads unaffected by Origin


def test_non_json_content_type_cannot_mutate(make_client, cases):
    c = make_client("parent1")
    r = c.post(
        f"/api/children/{cases['BRG-0001']}/consents",
        content='{"consent_type":"data_processing","status":"withdrawn"}',
        headers={"Content-Type": "text/plain"},
    )
    assert r.status_code == 422


def test_security_headers_and_no_store(make_client):
    r = make_client("admin").get("/api/children")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert "no-store" in r.headers["cache-control"]
    assert "set-cookie" not in make_client().get("/api/health").headers


def test_cookie_flags(make_client):
    r = make_client().post("/api/auth/login", json={"email": ACCOUNTS["admin"][0], "password": DEMO_PASSWORD})
    sc = r.headers["set-cookie"].lower()
    assert "httponly" in sc and "samesite=lax" in sc and "path=/" in sc


def test_openapi_docs_hidden_in_production(monkeypatch):
    from app.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("BIRGE_ENVIRONMENT", "production")
    monkeypatch.setenv("BIRGE_SECRET_KEY", "x" * 40)
    monkeypatch.setenv("BIRGE_COOKIE_SECURE", "true")
    get_settings.cache_clear()
    try:
        a = create_app()
        assert a.docs_url is None and a.openapi_url is None
    finally:
        get_settings.cache_clear()


# ------------------------------------------------------------------ data integrity (timezone)
def test_weekly_completion_buckets_use_almaty_calendar(spec1, db, cases):
    """Completed at Monday 00:30 Almaty (= Sunday 19:30 UTC) belongs to the *current* Almaty week."""
    t = today()
    monday = t - timedelta(days=t.weekday())
    stamp = datetime(monday.year, monday.month, monday.day, 0, 30, tzinfo=ALMATY).astimezone(UTC)
    if stamp > datetime.now(UTC):
        pytest.skip("Monday 00:30 Almaty has not happened yet this week")
    a = db.query(Activity).filter(Activity.status == "completed").first()
    a.completed_at = stamp
    db.commit()
    plan_child = a.plan.child_id
    p = spec1.get(f"/api/children/{plan_child}/progress")
    if p.status_code != 200:  # activity may belong to a case specialist1 cannot see
        pytest.skip("first completed activity belongs to another specialist's case")
    assert p.json()["weekly_completions"][-1]["completed"] == 1
