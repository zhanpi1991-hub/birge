import pytest

from app.config import get_settings
from app.main import create_app


@pytest.fixture()
def demo_on(monkeypatch):
    monkeypatch.setenv("BIRGE_DEMO_MODE", "true")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_demo_endpoints_are_404_unless_demo_mode(v2, make_client):
    c = make_client()
    assert c.get("/api/demo/accounts").status_code == 404
    assert c.post("/api/demo/login", json={"email": "admin@birge.demo"}).status_code == 404


def test_demo_switcher_signs_in_each_listed_role_and_nobody_else(v2, make_client, demo_on):
    c = make_client()
    roles = {a["role"]: a["email"] for a in c.get("/api/demo/accounts").json()}
    assert set(roles) == {"admin", "specialist", "parent", "child"}
    for role, email in roles.items():
        r = c.post("/api/demo/login", json={"email": email})
        assert r.status_code == 200 and r.json()["role"] == role
        assert c.get("/api/auth/me").json()["role"] == role  # the cookie really switched the session
    for other in ("admin@other.demo", "daniyar@birge.demo", "timur@birge.demo", "nobody@birge.demo"):
        assert c.post("/api/demo/login", json={"email": other}).status_code == 404


def test_demo_mode_is_refused_in_production(monkeypatch):
    monkeypatch.setenv("BIRGE_ENVIRONMENT", "production")
    monkeypatch.setenv("BIRGE_SECRET_KEY", "s" * 48)
    monkeypatch.setenv("BIRGE_COOKIE_SECURE", "true")
    monkeypatch.setenv("BIRGE_DEMO_MODE", "true")
    get_settings.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="DEMO_MODE"):
            create_app()
    finally:
        get_settings.cache_clear()
