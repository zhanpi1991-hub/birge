"""Mission 03 regression tests (written before the fixes)."""

import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models import AuditEvent, SupportPlan
from app.seed import ACCOUNTS, DEMO_PASSWORD
from tests.conftest import plan_of

BACKEND = Path(__file__).resolve().parent.parent


# --- P1: malformed / extreme input must never become a 500
@pytest.mark.parametrize(
    "path",
    [
        "/api/children/99999999999999999999",
        "/api/plans/99999999999999999999",
        "/api/activities?child_id=99999999999999999999",
        "/api/children/99999999999999999999/progress",
    ],
)
def test_oversized_ids_are_client_errors_not_server_errors(admin, path):
    r = admin.get(path)
    assert r.status_code in (404, 422), (path, r.status_code)
    assert "Traceback" not in r.text


def test_oversized_ids_in_bodies_and_huge_lists_are_rejected(admin, spec1, cases):
    r = admin.post("/api/children", json={"case_code": "Y", "display_name": "n", "specialist_ids": [99999999999999999999]})
    assert r.status_code == 422
    r = admin.post("/api/children", json={"case_code": "Z", "display_name": "n", "parent_ids": [1] * 5000})
    assert r.status_code == 422
    plan = plan_of(spec1, cases["BRG-0001"])
    r = spec1.post(f"/api/plans/{plan['id']}/activities", json={"title": "x", "assignee_id": 99999999999999999999})
    assert r.status_code == 422


def test_nul_bytes_and_control_characters_are_rejected(admin, spec1, cases):
    assert admin.post("/api/children", json={"case_code": "X\x00", "display_name": "n"}).status_code == 422
    plan = plan_of(spec1, cases["BRG-0001"])
    assert spec1.post(f"/api/plans/{plan['id']}/goals", json={"title": "a\x00b"}).status_code == 422
    # ordinary newlines in free text remain allowed
    assert spec1.post(f"/api/plans/{plan['id']}/goals", json={"title": "ok", "description": "line1\nline2"}).status_code == 201


# --- P1: login throttle must not be defeated or weaponised behind the Next.js proxy
def test_login_throttle_keys_on_real_client_behind_trusted_proxy(make_client, monkeypatch):
    from app.config import get_settings

    monkeypatch.setenv("BIRGE_TRUSTED_PROXIES", "testclient")
    get_settings.cache_clear()
    try:
        c = make_client()
        attacker = {"X-Forwarded-For": "203.0.113.9"}
        for _ in range(5):
            assert (
                c.post(
                    "/api/auth/login", headers=attacker, json={"email": "admin@birge.demo", "password": "bad-guess-1"}
                ).status_code
                == 401
            )
        assert (
            c.post("/api/auth/login", headers=attacker, json={"email": "admin@birge.demo", "password": DEMO_PASSWORD}).status_code
            == 429
        )
        # the real admin, arriving from a different client address, is NOT locked out
        ok = c.post(
            "/api/auth/login",
            headers={"X-Forwarded-For": "198.51.100.7"},
            json={"email": ACCOUNTS["admin"][0], "password": DEMO_PASSWORD},
        )
        assert ok.status_code == 200
        # a spoofed leftmost entry does not help: the entry appended by the trusted proxy (rightmost) is used
        for _ in range(5):
            c.post(
                "/api/auth/login",
                headers={"X-Forwarded-For": "1.1.1.1, 203.0.113.50"},
                json={"email": "madina@birge.demo", "password": "bad-guess-2"},
            )
        spoof = c.post(
            "/api/auth/login",
            headers={"X-Forwarded-For": "2.2.2.2, 203.0.113.50"},
            json={"email": "madina@birge.demo", "password": DEMO_PASSWORD},
        )
        assert spoof.status_code == 429
    finally:
        get_settings.cache_clear()


def test_forwarded_header_ignored_from_untrusted_peers(make_client):
    c = make_client()  # peer "testclient" is not a trusted proxy by default
    for i in range(5):
        c.post(
            "/api/auth/login",
            headers={"X-Forwarded-For": f"10.0.0.{i}"},
            json={"email": "admin@birge.demo", "password": "bad-guess"},
        )
    r = c.post(
        "/api/auth/login", headers={"X-Forwarded-For": "10.9.9.9"}, json={"email": "admin@birge.demo", "password": DEMO_PASSWORD}
    )
    assert r.status_code == 429  # rotating a forged header does not evade the limit


# --- P1: database-level integrity
def test_database_forbids_two_active_plans_for_one_case(db, cases):
    from sqlalchemy.exc import IntegrityError

    cid = cases["BRG-0001"]  # already has an active plan
    db.add(SupportPlan(organization_id=1, child_id=cid, title="dup", status="active", created_by_id=2))
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
    db.add(SupportPlan(organization_id=1, child_id=cid, title="draft ok", status="draft", created_by_id=2))
    db.commit()  # non-active duplicates remain allowed


def test_integrity_errors_surface_as_409(spec1, cases, monkeypatch):
    import app.routers.plans as plans_router

    monkeypatch.setattr(plans_router, "_ensure_single_active", lambda *a, **k: None)  # simulate a lost race
    cid = cases["BRG-0003"]
    draft = plan_of(spec1, cid, "draft")
    spec1.patch(f"/api/plans/{draft['id']}", json={"status": "active"})
    r = spec1.post(f"/api/children/{cid}/plans", json={"title": "second", "status": "active"})
    assert r.status_code == 409


# --- P1: audit completeness for the most sensitive free text
def test_reading_session_observations_is_audited(spec1, admin, cases, db):
    spec1.get("/api/observations", params={"child_id": cases["BRG-0001"]})
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "observation.view")).all()
    assert len(ev) == 1 and ev[0].child_id == cases["BRG-0001"] and ev[0].detail is None or ev[0].detail == {}


# --- P1: data destruction safeguards on the seed script
def _run_seed(*args, env=None):
    import os

    e = {**os.environ, "BIRGE_DATABASE_URL": f"sqlite:///{(BACKEND / 'tests' / '_seedguard.db').as_posix()}", **(env or {})}
    return subprocess.run(
        [sys.executable, "-m", "app.seed", *args], cwd=BACKEND, env=e, input="no\n", capture_output=True, text=True, timeout=120
    )


def test_seed_reset_refuses_in_production_and_requires_confirmation():
    db = BACKEND / "tests" / "_seedguard.db"
    try:
        prod = _run_seed("--reset", "--yes", env={"BIRGE_ENVIRONMENT": "production", "BIRGE_SECRET_KEY": "x" * 40})
        assert prod.returncode != 0 and "production" in (prod.stderr + prod.stdout).lower()
        # without --yes the script asks first; answering "no" aborts before touching anything
        ask = _run_seed("--reset")
        assert ask.returncode != 0 and "RESET" in (ask.stdout + ask.stderr)
    finally:
        db.unlink(missing_ok=True)


# --- P1: production startup configuration
def test_production_refuses_insecure_cookie_and_default_secret(monkeypatch):
    from app.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("BIRGE_ENVIRONMENT", "production")
    monkeypatch.setenv("BIRGE_SECRET_KEY", "s" * 48)
    monkeypatch.setenv("BIRGE_COOKIE_SECURE", "false")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="COOKIE_SECURE"):
            create_app()
        monkeypatch.setenv("BIRGE_COOKIE_SECURE", "true")
        monkeypatch.setenv("BIRGE_SECRET_KEY", "short")
        get_settings.cache_clear()
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            create_app()
    finally:
        get_settings.cache_clear()


# --- P2: report dates use the Almaty calendar
def test_report_plan_created_date_uses_almaty_calendar(spec1, db, cases):
    from datetime import UTC, datetime

    pl = db.scalars(select(SupportPlan).where(SupportPlan.child_id == cases["BRG-0001"])).first()
    pl.created_at = datetime(2026, 11, 30, 21, 30, tzinfo=UTC)  # 02:30 on 1 Dec in Almaty
    db.commit()
    rep = spec1.get(f"/api/children/{cases['BRG-0001']}/report").json()
    assert rep["plans"][0]["created_at"] == "2026-12-01"


def test_second_active_plan_gets_the_clear_message_on_create_and_on_activate(spec1, cases):
    cid = cases["BRG-0001"]
    r = spec1.post(f"/api/children/{cid}/plans", json={"title": "second", "status": "active"})
    assert r.status_code == 409 and "already has an active support plan" in r.json()["detail"]
    draft = spec1.post(f"/api/children/{cid}/plans", json={"title": "draft"}).json()
    r = spec1.patch(f"/api/plans/{draft['id']}", json={"status": "active"})
    assert r.status_code == 409 and "already has an active support plan" in r.json()["detail"]
