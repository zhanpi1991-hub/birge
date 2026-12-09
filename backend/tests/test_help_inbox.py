"""Adult-side help-request inbox: scoping, consent, audit and status changes."""

from sqlalchemy import select

from app.models import AuditEvent, CaseAssignment, ChildProfile, HelpRequest

CHILD_A = "child.a@birge.demo"
SPEC = ["aigerim@birge.demo", "daniyar@birge.demo"]


def _a(db):
    return db.scalar(select(ChildProfile).where(ChildProfile.case_code == "BRG-0001"))


def _assigned(db, child):
    return {
        e
        for e in SPEC
        if db.scalar(
            select(CaseAssignment.id).where(
                CaseAssignment.child_id == child.id,
                CaseAssignment.is_active.is_(True),
                CaseAssignment.specialist_id == _uid(db, e),
            )
        )
    }


def _uid(db, email):
    from app.models import User

    return db.scalar(select(User.id).where(User.email == email))


def test_specialist_inbox_shows_child_time_status_and_only_for_assigned_specialists(v2, login, db):
    child = _a(db)
    r = login(CHILD_A).post("/api/child/help", json={"target": "specialist"})
    assert r.status_code == 201
    assigned = _assigned(db, child)
    assert assigned  # the seed assigns at least one specialist to the case
    for email in SPEC:
        rows = login(email).get("/api/help-requests").json()
        if email in assigned:
            assert len(rows) == 1
            h = rows[0]
            assert h["child_code"] == "BRG-0001" and h["child_name"] == child.display_name
            assert h["status"] == "open" and h["created_at"] and h["target"] == "specialist"
            assert set(h) >= {"activity_title", "acknowledged_at", "resolved_at"}  # and no free text field exists
        else:
            assert rows == []  # an unassigned specialist sees nothing and cannot act on it
            assert login(email).post(f"/api/help-requests/{r.json()['id']}/acknowledge").status_code == 404
    assert login("madina@birge.demo").get("/api/help-requests").json() == []  # addressed to specialists, not the parent


def test_acknowledge_then_resolve_is_forward_only_audited_and_visible_to_the_child(v2, login, db):
    c = login(CHILD_A)
    hid = c.post("/api/child/help", json={"target": "parent"}).json()["id"]
    madina = login("madina@birge.demo")
    ack = madina.post(f"/api/help-requests/{hid}/acknowledge")
    assert ack.status_code == 200 and ack.json()["status"] == "acknowledged" and ack.json()["acknowledged_at"]
    assert madina.post(f"/api/help-requests/{hid}/acknowledge").json()["status"] == "acknowledged"  # repeat is a no-op
    ids = lambda q="": [h["id"] for h in madina.get(f"/api/help-requests{q}").json()]  # noqa: E731
    assert hid in ids()  # still active
    assert hid not in ids("?status=open")
    assert [h["status"] for h in c.get("/api/child/home").json()["open_help"]] == ["acknowledged"]
    assert c.post("/api/child/help", json={"target": "parent"}).json()["id"] == hid  # no flood while acknowledged
    done = madina.post(f"/api/help-requests/{hid}/resolve").json()
    assert done["status"] == "resolved" and done["resolved_at"]
    assert madina.post(f"/api/help-requests/{hid}/acknowledge").json()["status"] == "resolved"  # cannot go backwards
    assert hid not in ids()
    assert hid in ids("?status=resolved")
    assert madina.get("/api/help-requests?status=bogus").status_code == 422
    db.expire_all()
    actions = [e.action for e in db.scalars(select(AuditEvent).order_by(AuditEvent.id)) if e.action.startswith("help.")]
    assert actions.count("help.acknowledge") == 1 and actions.count("help.resolve") == 1 and "help.read" in actions
    reads = [e for e in db.scalars(select(AuditEvent).where(AuditEvent.action == "help.read"))]
    assert all(set(e.detail) == {"count", "status"} for e in reads)  # who looked, never what was in it


def test_other_parents_other_orgs_and_withdrawn_consent_cannot_see_or_change_a_request(v2, login, admin, db):
    hid = login(CHILD_A).post("/api/child/help", json={"target": "parent"}).json()["id"]
    for who in ("timur@birge.demo", "admin@other.demo"):
        c = login(who)
        assert c.get("/api/help-requests").json() == []
        assert c.post(f"/api/help-requests/{hid}/acknowledge").status_code == 404
        assert c.post(f"/api/help-requests/{hid}/resolve").status_code == 404
    admin.post(f"/api/children/{_a(db).id}/consents", json={"consent_type": "parent_portal_access", "status": "withdrawn"})
    madina = login("madina@birge.demo")
    assert madina.get("/api/help-requests").json() == []
    assert madina.post(f"/api/help-requests/{hid}/acknowledge").status_code == 404
    assert db.get(HelpRequest, hid).status == "open"


def test_admin_sees_all_targets_in_their_org_and_children_see_none_of_the_inbox(v2, login, admin, db):
    c = login(CHILD_A)
    c.post("/api/child/help", json={"target": "parent"})
    c.post("/api/child/help", json={"target": "specialist"})
    assert {h["target"] for h in admin.get("/api/help-requests").json()} == {"parent", "specialist"}
    b = login("child.b@birge.demo")
    assert b.get("/api/help-requests").status_code == 403
    hid = admin.get("/api/help-requests").json()[0]["id"]
    assert b.post(f"/api/help-requests/{hid}/acknowledge").status_code == 403
    assert b.get("/api/child/home").json()["open_help"] == []  # child B never sees child A's requests
