import pytest

from app.models import User
from app.seed import ACCOUNTS, DEMO_PASSWORD


@pytest.mark.parametrize(
    "account,role",
    [("admin", "admin"), ("specialist1", "specialist"), ("parent1", "parent")],
)
def test_login_for_each_role(make_client, account, role):
    c = make_client()
    r = c.post("/api/auth/login", json={"email": ACCOUNTS[account][0], "password": DEMO_PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["role"] == role
    assert "password" not in r.text and "scrypt" not in r.text
    assert "httponly" in r.headers["set-cookie"].lower()
    me = c.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["role"] == role


def test_wrong_password_and_unknown_email_give_same_error(make_client):
    c = make_client()
    a = c.post("/api/auth/login", json={"email": "admin@birge.demo", "password": "wrong-password"})
    b = c.post("/api/auth/login", json={"email": "nobody@birge.demo", "password": "wrong-password"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_validation_errors_do_not_echo_submitted_secret(make_client):
    c = make_client()
    r = c.post("/api/auth/login", json={"email": "not-an-email", "password": "super-secret-value"})
    assert r.status_code == 422
    assert "super-secret-value" not in r.text


def test_protected_routes_require_authentication(make_client):
    c = make_client()
    for path in ["/api/auth/me", "/api/children", "/api/dashboard", "/api/plans", "/api/activities", "/api/audit"]:
        assert c.get(path).status_code == 401, path


def test_tampered_token_rejected(make_client):
    c = make_client("admin")
    c.cookies.set("birge_session", "x.y.z")
    assert c.get("/api/auth/me").status_code == 401


def test_logout_ends_session(make_client):
    c = make_client("admin")
    assert c.post("/api/auth/logout").status_code == 204
    c.cookies.clear()
    assert c.get("/api/auth/me").status_code == 401


def test_deactivated_user_cannot_use_existing_session_or_login(make_client, admin, db):
    parent = make_client("parent1")
    uid = db.query(User).filter_by(email="madina@birge.demo").one().id
    assert admin.patch(f"/api/users/{uid}", json={"is_active": False}).status_code == 200
    assert parent.get("/api/auth/me").status_code == 401
    r = make_client().post("/api/auth/login", json={"email": "madina@birge.demo", "password": DEMO_PASSWORD})
    assert r.status_code == 401


def test_role_cannot_be_declared_by_client(parent1):
    r = parent1.post("/api/users", json={"email": "x@y.kz", "full_name": "X", "role": "admin",
                                         "password": "longenough-pass"})
    assert r.status_code == 403
    # a "role" field smuggled into a login payload is rejected outright
    r = parent1.post("/api/auth/login", json={"email": "madina@birge.demo", "password": DEMO_PASSWORD,
                                              "role": "admin"})
    assert r.status_code == 422


def test_admin_user_management(admin, make_client):
    r = admin.post("/api/users", json={"email": "New.Spec@birge.demo", "full_name": "New Specialist",
                                       "role": "specialist", "password": "a-long-password-1"})
    assert r.status_code == 201
    assert r.json()["email"] == "new.spec@birge.demo"
    assert "password" not in r.text
    assert admin.post("/api/users", json={"email": "new.spec@birge.demo", "full_name": "Dup",
                                          "role": "specialist", "password": "a-long-password-1"}).status_code == 409
    assert admin.post("/api/users", json={"email": "weak@birge.demo", "full_name": "Weak",
                                          "role": "parent", "password": "short"}).status_code == 422
    c = make_client()
    assert c.post("/api/auth/login", json={"email": "new.spec@birge.demo",
                                           "password": "a-long-password-1"}).status_code == 200
    users = admin.get("/api/users").json()
    assert all("password" not in u for u in users)
    assert not any(u["email"].endswith("@other.demo") for u in users)


def test_admin_cannot_deactivate_self(admin, db):
    uid = db.query(User).filter_by(email="admin@birge.demo").one().id
    assert admin.patch(f"/api/users/{uid}", json={"is_active": False}).status_code == 409


def test_parent_cannot_see_other_families(parent1, cases):
    mine = parent1.get("/api/children").json()
    assert [c["case_code"] for c in mine] == ["BRG-0001"]
    for code in ("BRG-0002", "BRG-0003", "BRG-0005", "BRG-9001"):
        cid = cases[code]
        for path in (f"/api/children/{cid}", f"/api/children/{cid}/progress",
                     f"/api/children/{cid}/consents"):
            assert parent1.get(path).status_code == 404, (code, path)
        assert parent1.get("/api/plans", params={"child_id": cid}).json() == []
        assert parent1.get("/api/activities", params={"child_id": cid}).json() == []


def test_parent_cannot_reach_other_family_plan_activity_goal_by_id(parent1, parent2, cases):
    other_plan = parent2.get("/api/plans", params={"child_id": cases["BRG-0002"]}).json()[0]
    assert parent1.get(f"/api/plans/{other_plan['id']}").status_code == 404
    act = other_plan["activities"][0]
    assert parent1.get(f"/api/activities/{act['id']}").status_code == 404
    assert parent1.post(f"/api/activities/{act['id']}/complete").status_code == 404
    assert parent1.post(f"/api/activities/{act['id']}/feedback", json={"content": "hi"}).status_code == 404
    assert parent1.get(f"/api/goals/{other_plan['goals'][0]['id']}").status_code == 404


def test_specialist_limited_to_assigned_cases(spec1, spec2, cases):
    assert {c["case_code"] for c in spec1.get("/api/children").json()} == {"BRG-0001", "BRG-0003", "BRG-0005"}
    # BRG-0002 is assigned only to specialist2
    assert spec1.get(f"/api/children/{cases['BRG-0002']}").status_code == 404
    assert spec1.get(f"/api/children/{cases['BRG-0002']}/report").status_code == 404
    plan = spec2.get("/api/plans", params={"child_id": cases["BRG-0002"]}).json()[0]
    assert spec1.get(f"/api/plans/{plan['id']}").status_code == 404
    assert spec1.post(f"/api/plans/{plan['id']}/goals", json={"title": "Sneaky"}).status_code == 404


def test_organization_isolation(make_client, cases):
    other = make_client("other_admin")
    assert other.get("/api/children").json()[0]["case_code"] == "BRG-9001"
    assert len(other.get("/api/children").json()) == 1
    assert other.get(f"/api/children/{cases['BRG-0001']}").status_code == 404
    assert other.get("/api/dashboard").json()["active_cases"] == 1
    assert other.get("/api/audit").json() != []  # only its own org's events
    assert all(e["child_code"] in (None, "BRG-9001") for e in other.get("/api/audit").json())
    admin = make_client("admin")
    assert admin.get(f"/api/children/{cases['BRG-9001']}").status_code == 404
    assert admin.patch(f"/api/children/{cases['BRG-9001']}", json={"status": "closed"}).status_code == 404
    # cannot assign users from another org
    r = admin.put(f"/api/children/{cases['BRG-0001']}/specialists", json={"ids": [8]})
    assert r.status_code == 422


def test_role_restricted_endpoints(parent1, spec1, cases):
    assert parent1.get("/api/audit").status_code == 403
    assert spec1.get("/api/audit").status_code == 403
    assert parent1.get("/api/dashboard").status_code == 403
    assert parent1.get(f"/api/children/{cases['BRG-0001']}/report").status_code == 403
    assert spec1.post("/api/children", json={"case_code": "X-1", "display_name": "X"}).status_code == 403
    assert parent1.get("/api/observations", params={"child_id": cases["BRG-0001"]}).status_code == 403
