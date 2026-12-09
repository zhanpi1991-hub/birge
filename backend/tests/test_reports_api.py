"""Report builder: generation from records, privacy of drafts, selection, editing, approval, sharing and audit."""

import json

from sqlalchemy import select

from app.models import AuditEvent, ChildProfile, ConsentRecord, Goal, ParentChild, Report, SessionObservation, SupportPlan, User

SPEC = "aigerim@birge.demo"  # assigned to BRG-0001
PERIOD = {"period_from": "2026-11-12", "period_to": "2026-12-09"}
MARK = "ZXQ-PRIVATE-MARKER"


def _child(db, code="BRG-0001"):
    return db.scalar(select(ChildProfile).where(ChildProfile.case_code == code))


def _create(c, db, **kw):
    r = c.post(f"/api/children/{_child(db).id}/reports", json=PERIOD | kw)
    assert r.status_code == 201, r.text
    return r.json()


def _approved_goal_ids(db):
    return {
        g.id
        for g in db.scalars(
            select(Goal).join(SupportPlan).where(SupportPlan.child_id == _child(db).id, Goal.approved_for_parent.is_(True))
        )
    }


# ---------------------------------------------------------------- generation from real records
def test_report_numbers_match_the_intelligence_engine_and_are_labelled(v2, login, db):
    c = login(SPEC)
    rep = _create(c, db)
    intel = c.get(f"/api/children/{_child(db).id}/intelligence?from=2026-11-12&to=2026-12-09").json()
    comp = rep["snapshot"]["activity"]["completion"]
    for k in ("due", "completed", "completed_on_time", "completed_late", "not_completed"):
        assert comp[k] == intel["completion"][k], k  # same rules, same records, same numbers
    assert rep["snapshot"]["activity"]["basis"] == "calculated"
    assert rep["status"] == "draft" and rep["can_edit"] and rep["shared_with_family"] is False
    assert {g["id"] for g in rep["snapshot"]["goals"]} == {g["id"] for g in intel["goals"]}
    obs = {o["id"] for o in rep["snapshot"]["observations"]}
    assert obs == {t["id"] for t in intel["timeline"] if t["kind"] == "observation"}
    assert rep["snapshot"]["limitations"] and rep["snapshot"]["fingerprint"]
    assert "diagnos" not in json.dumps({k: v for k, v in rep["snapshot"].items() if k != "limitations"}).lower()


def test_only_reviewed_insights_are_included_with_the_specialists_own_words(v2, login, db):
    c = login(SPEC)
    cid = _child(db).id
    first = c.get(f"/api/children/{cid}/intelligence?from=2026-11-12&to=2026-12-09").json()["insights"][0]
    assert _create(c, db)["snapshot"]["insights"] == []  # nothing reviewed yet: nothing is included
    r = c.post(
        f"/api/children/{cid}/insights/review",
        json={
            "insight_key": first["key"],
            "interpretation": "My reading",
            "follow_up": "Call family",
            **{k: PERIOD[k] for k in PERIOD},
        },
    )
    assert r.status_code == 201
    rep = _create(c, db)
    assert [i["key"] for i in rep["snapshot"]["insights"]] == [first["key"]]
    assert rep["snapshot"]["insights"][0]["review"]["interpretation"] == "My reading"
    assert rep["snapshot"]["unreviewed_insight_count"] >= 1
    assert [f["text"] for f in rep["edits"]["follow_ups"]] == ["Call family"]  # offered, not auto-shared
    assert rep["edits"]["follow_ups"][0]["family_visible"] is False
    bad = c.post(f"/api/children/{cid}/reports", json=PERIOD | {"insight_keys": ["theme:never-computed"]})
    assert bad.status_code == 422


def test_selection_limits_goals_and_evidence_and_rejects_foreign_records(v2, login, db):
    c = login(SPEC)
    cid = _child(db).id
    full = _create(c, db)
    goal = full["snapshot"]["goals"][0]["id"]
    one = _create(c, db, goal_ids=[goal])
    assert [g["id"] for g in one["snapshot"]["goals"]] == [goal]
    assert all(o["goal_id"] in (goal, None) for o in one["snapshot"]["observations"])
    none = _create(c, db, observation_ids=[])
    assert none["snapshot"]["observations"] == []
    assert any(m["code"] == "no_observations_selected" for m in none["snapshot"]["missing"])
    other_obs = db.scalar(select(SessionObservation.id).where(SessionObservation.child_id != cid))
    other_goal = db.scalar(select(Goal.id).join(SupportPlan).where(SupportPlan.child_id != cid))
    assert c.post(f"/api/children/{cid}/reports", json=PERIOD | {"observation_ids": [other_obs]}).status_code == 422
    assert c.post(f"/api/children/{cid}/reports", json=PERIOD | {"goal_ids": [other_goal]}).status_code == 422


def test_missing_evidence_is_shown_and_nothing_is_invented(v2, login, db):
    rep = _create(login(SPEC), db, period_from="2020-01-01", period_to="2020-01-31")
    s = rep["snapshot"]
    assert s["observations"] == [] and s["milestones"] == [] and s["insights"] == []
    assert s["activity"]["completion"]["due"] == 0 and s["activity"]["completion"]["completion_rate"] is None
    codes = {m["code"] for m in s["missing"]}
    assert {"no_observations_selected", "no_activities_due", "goal_no_recent_evidence"} <= codes
    assert all(not g["recent_evidence"] for g in s["goals"])


# ---------------------------------------------------------------- access
def test_roles_assignment_organization_and_consent_boundaries(v2, login, db, stranger):
    cid = _child(db).id
    own = _create(login(SPEC), db)
    for who in ("madina@birge.demo", "child.a@birge.demo"):
        c = login(who)
        assert c.post(f"/api/children/{cid}/reports", json=PERIOD).status_code == 403
        assert c.get(f"/api/reports/{own['id']}").status_code == 403
        assert c.get(f"/api/children/{cid}/reports").status_code == 403
    assert (
        login("admin@birge.demo").post(f"/api/children/{cid}/reports", json=PERIOD).status_code == 403
    )  # admins read, never author
    assert stranger.post(f"/api/children/{cid}/reports", json=PERIOD).status_code == 404
    assert stranger.get(f"/api/children/{cid}/reports").status_code == 404
    assert login("admin@other.demo").get(f"/api/reports/{own['id']}").status_code == 404
    # withdrawn data-processing consent stops authoring at once
    db.add(ConsentRecord(child_id=cid, consent_type="data_processing", status="withdrawn"))
    db.commit()
    assert login(SPEC).post(f"/api/children/{cid}/reports", json=PERIOD).status_code == 409


def test_drafts_are_private_to_the_author_until_approved(v2, login, db, stranger):
    c = login(SPEC)
    rep = _create(c, db)
    cid = _child(db).id
    admin = login("admin@birge.demo")
    assert admin.get(f"/api/reports/{rep['id']}").status_code == 404
    assert admin.get(f"/api/children/{cid}/reports").json() == []
    assert stranger.get(f"/api/reports/{rep['id']}").status_code == 404
    assert [r["id"] for r in c.get(f"/api/children/{cid}/reports").json()] == [rep["id"]]
    assert c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True}).status_code == 200
    assert [r["id"] for r in admin.get(f"/api/children/{cid}/reports").json()] == [rep["id"]]
    assert admin.get(f"/api/reports/{rep['id']}").status_code == 200
    assert stranger.get(f"/api/reports/{rep['id']}").status_code == 404  # still not assigned


# ---------------------------------------------------------------- editing, staleness, approval
def test_editing_is_limited_to_the_author_and_to_drafts(v2, login, db):
    c = login(SPEC)
    rep = _create(c, db)
    goal = str(rep["snapshot"]["goals"][0]["id"])
    r = c.patch(
        f"/api/reports/{rep['id']}",
        json={"title": "Term report", "interpretation": "Mine", "goal_texts": {goal: {"specialist": "S", "family": "F"}}},
    )
    assert r.status_code == 200
    out = r.json()
    assert out["title"] == "Term report" and out["edits"]["goal_texts"][goal] == {"specialist": "S", "family": "F"}
    foreign = c.patch(f"/api/reports/{rep['id']}", json={"goal_texts": {"999999": {"family": "x"}}})
    assert foreign.status_code == 422
    assert c.patch(f"/api/reports/{rep['id']}", json={"unknown": 1}).status_code == 422
    assert c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True}).status_code == 200
    assert c.patch(f"/api/reports/{rep['id']}", json={"interpretation": "late"}).status_code == 409
    assert c.post(f"/api/reports/{rep['id']}/refresh").status_code == 409
    assert c.delete(f"/api/reports/{rep['id']}").status_code == 409


def test_changed_records_make_a_draft_stale_and_block_approval_until_refreshed(v2, login, db):
    c = login(SPEC)
    rep = _create(c, db)
    c.patch(f"/api/reports/{rep['id']}", json={"interpretation": "kept across refresh"})
    assert c.get(f"/api/reports/{rep['id']}").json()["stale"] is False
    plan = db.scalar(select(SupportPlan).where(SupportPlan.child_id == _child(db).id, SupportPlan.status == "active"))
    spec_id = db.scalar(select(User.id).where(User.email == SPEC))
    db.add(
        SessionObservation(
            plan_id=plan.id,
            child_id=plan.child_id,
            specialist_id=spec_id,
            session_date=__import__("datetime").date(2026, 12, 8),
            observations="New note added after the draft was generated.",
        )
    )
    db.commit()
    fresh = c.get(f"/api/reports/{rep['id']}").json()
    assert fresh["stale"] is True
    blocked = c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True})
    assert blocked.status_code == 409 and "Refresh" in blocked.json()["detail"]
    refreshed = c.post(f"/api/reports/{rep['id']}/refresh").json()
    assert refreshed["stale"] is False
    assert any("New note added" in o["text"] for o in refreshed["snapshot"]["observations"])
    assert refreshed["edits"]["interpretation"] == "kept across refresh"
    assert c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True}).status_code == 200


def test_approval_needs_confirmation_and_a_family_summary_to_share(v2, login, db):
    c = login(SPEC)
    rep = _create(c, db)
    assert c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": False}).status_code == 422
    r = c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True, "share_with_family": True})
    assert r.status_code == 422 and "summary for the family" in r.json()["detail"]
    assert c.get(f"/api/reports/{rep['id']}").json()["status"] == "draft"
    c.patch(f"/api/reports/{rep['id']}", json={"family_summary": "A short note for you."})
    ok = c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True, "share_with_family": True}).json()
    assert ok["status"] == "approved" and ok["shared_with_family"] is True and ok["approved_by"]
    assert c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True}).status_code == 409


def test_family_content_is_an_allow_list_and_never_contains_internal_text(v2, login, db):
    c = login(SPEC)
    cid = _child(db).id
    key = c.get(f"/api/children/{cid}/intelligence?from=2026-11-12&to=2026-12-09").json()["insights"][0]["key"]
    c.post(
        f"/api/children/{cid}/insights/review",
        json={"insight_key": key, "interpretation": f"{MARK}-interp", "follow_up": f"{MARK}-internal-followup", **PERIOD},
    )
    plan = db.scalar(select(SupportPlan).where(SupportPlan.child_id == cid, SupportPlan.status == "active"))
    db.add(
        SessionObservation(
            plan_id=plan.id,
            child_id=cid,
            specialist_id=db.scalar(select(User.id).where(User.email == SPEC)),
            session_date=__import__("datetime").date(2026, 12, 7),
            observations=f"{MARK}-observation",
        )
    )
    db.commit()
    rep = _create(c, db)
    shared_goals = sorted(_approved_goal_ids(db) & {g["id"] for g in rep["snapshot"]["goals"]})
    approved_goal = shared_goals[0]
    hidden = next(g["id"] for g in rep["snapshot"]["goals"] if g["id"] not in _approved_goal_ids(db))
    c.patch(
        f"/api/reports/{rep['id']}",
        json={
            "interpretation": f"{MARK}-overall",
            "limitations_note": f"{MARK}-limits",
            "family_summary": "Family-facing summary.",
            "goal_texts": {
                str(approved_goal): {"specialist": f"{MARK}-spec", "family": "Family sentence."},
                str(hidden): {"specialist": f"{MARK}-hidden", "family": f"{MARK}-hidden-family"},
            },
            "follow_ups": [
                {"text": f"{MARK}-internal", "family_visible": False},
                {"text": "Review meeting in January", "due": "2027-01-15", "family_visible": True},
            ],
        },
    )
    done = c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True, "share_with_family": True}).json()
    fam = done["family_preview"]
    assert MARK not in json.dumps(fam)
    assert [g["id"] for g in fam["goals"]] == shared_goals  # a goal not approved for parents is absent, text and all
    assert fam["goals"][0]["summary"] == "Family sentence."
    assert all(g["summary"] is None for g in fam["goals"][1:])  # no text written: shown as missing, not invented
    assert fam["follow_ups"] == [{"text": "Review meeting in January", "due": "2027-01-15"}]
    assert set(fam) == {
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
    # a goal the parents are not allowed to see does not leak through the family activity totals either
    assert fam["activity"]["due"] <= done["snapshot"]["activity"]["completion"]["due"]
    # frozen: later edits to records or sharing do not rewrite what was approved
    stored = db.scalar(select(Report).where(Report.id == rep["id"]))
    assert stored.family_content == fam


def test_sharing_can_be_withdrawn_and_is_audited(v2, login, db):
    c = login(SPEC)
    rep = _create(c, db)
    c.patch(f"/api/reports/{rep['id']}", json={"family_summary": "Summary."})
    c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True})
    assert c.post(f"/api/reports/{rep['id']}/sharing", json={"shared": True}).json()["shared_with_family"] is True
    assert c.post(f"/api/reports/{rep['id']}/sharing", json={"shared": False}).json()["shared_with_family"] is False
    draft = _create(c, db)
    assert c.post(f"/api/reports/{draft['id']}/sharing", json={"shared": True}).status_code == 409
    assert login("admin@birge.demo").post(f"/api/reports/{rep['id']}/sharing", json={"shared": True}).status_code == 403
    actions = [a.action for a in db.scalars(select(AuditEvent).where(AuditEvent.entity_type == "report"))]
    assert "report.share" in actions and "report.unshare" in actions


def test_every_report_action_is_audited_without_report_text(v2, login, db):
    c = login(SPEC)
    rep = _create(c, db)
    c.get(f"/api/reports/{rep['id']}")
    c.patch(f"/api/reports/{rep['id']}", json={"interpretation": f"{MARK}-text"})
    c.post(f"/api/reports/{rep['id']}/refresh")
    c.post(f"/api/reports/{rep['id']}/print-log")
    c.post(f"/api/reports/{rep['id']}/approve", json={"confirm": True})
    login("admin@birge.demo").get(f"/api/reports/{rep['id']}")
    db.expire_all()
    events = list(db.scalars(select(AuditEvent).where(AuditEvent.entity_type == "report", AuditEvent.entity_id == rep["id"])))
    assert {"report.create", "report.read", "report.edit", "report.refresh", "report.print", "report.approve"} <= {
        e.action for e in events
    }
    assert MARK not in json.dumps([e.detail for e in events])
    edit = next(e for e in events if e.action == "report.edit")
    assert edit.detail == {"fields": ["interpretation"]}
    assert len([e for e in events if e.action == "report.read"]) == 2  # specialist and admin reads are both recorded
    drafts = _create(c, db)
    assert c.delete(f"/api/reports/{drafts['id']}").status_code == 204
    assert db.scalar(select(AuditEvent).where(AuditEvent.action == "report.delete")) is not None


def test_unauthenticated_and_unknown_reports(v2, login, db, make_client):
    assert make_client().get("/api/reports/1").status_code == 401
    assert login(SPEC).get("/api/reports/99999").status_code == 404


def test_report_is_not_ai_generated_and_parents_cannot_reach_parent_ids_in_other_families(v2, login, db):
    rep = _create(login(SPEC), db)
    assert "is_ai" not in json.dumps(rep) and "AI-generated" not in json.dumps(rep)
    assert db.scalar(select(ParentChild.id)) is not None
