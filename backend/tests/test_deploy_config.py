"""Hosted-deployment configuration: environment names, the hosted demo guard, database URL normalisation, seed target check.

The hosted public demo runs with BIRGE_ENVIRONMENT=demo: synthetic data only, role switcher on, and every other safeguard the
same as production (strong secret, secure cookie, PostgreSQL, no API docs, no external AI). All values here are synthetic.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import DEV_SECRET, Settings, demo_config_errors, get_settings
from app.main import create_app

BACKEND = Path(__file__).resolve().parent.parent
PG = "postgresql+psycopg://u:pw@db.example.org:5432/postgres"


def demo(**over) -> Settings:
    base = {"environment": "demo", "demo_mode": True, "secret_key": "d" * 48, "cookie_secure": True, "database_url": PG}
    return Settings(**{**base, **over})


@pytest.fixture()
def env(monkeypatch):
    def apply(**values):
        for k in list(os.environ):
            if k.startswith("BIRGE_"):
                monkeypatch.delenv(k)
        for k, v in values.items():
            monkeypatch.setenv("BIRGE_" + k.upper(), str(v))
        get_settings.cache_clear()

    yield apply
    get_settings.cache_clear()


@pytest.mark.parametrize("value", ["prod", "Production", "staging", "", "test"])
def test_an_unknown_environment_name_is_refused_at_start_up(env, value):
    env(environment=value)
    with pytest.raises(RuntimeError, match="BIRGE_ENVIRONMENT must be one of"):
        create_app()


def test_the_valid_environment_names_start(env):
    env(environment="development")
    create_app()
    env(environment="demo", demo_mode="true", secret_key="d" * 48, cookie_secure="true", database_url=PG)
    create_app()


@pytest.mark.parametrize(
    "over,match",
    [
        ({"demo_mode": False}, "DEMO_MODE must be true"),
        ({"secret_key": DEV_SECRET}, "SECRET_KEY"),
        ({"secret_key": "short"}, "SECRET_KEY"),
        ({"cookie_secure": False}, "COOKIE_SECURE"),
        ({"database_url": "sqlite:///./x.db"}, "PostgreSQL"),
        ({"milo_provider": "anthropic"}, "no external AI"),
        ({"milo_api_key": "k"}, "no external AI"),
        ({"ai_provider": "x"}, "no external AI"),
    ],
)
def test_the_hosted_demo_refuses_an_unsafe_configuration(env, over, match):
    assert any(match in m for m in demo_config_errors(demo(**over)))
    env(
        **{
            "environment": "demo",
            "demo_mode": "true",
            "secret_key": "d" * 48,
            "cookie_secure": "true",
            "database_url": PG,
            **{k: str(v).lower() if isinstance(v, bool) else v for k, v in over.items()},
        }
    )
    with pytest.raises(RuntimeError, match=match):
        create_app()


def test_a_safe_hosted_demo_configuration_has_no_errors():
    assert demo_config_errors(demo()) == []


def test_the_hosted_demo_serves_the_role_switcher_but_no_api_docs(env):
    env(environment="demo", demo_mode="true", secret_key="d" * 48, cookie_secure="true", database_url=PG)
    c = TestClient(create_app())
    assert c.get("/api/docs").status_code == 404 and c.get("/api/openapi.json").status_code == 404
    assert c.get("/api/health").json() == {"status": "ok"}


def test_production_still_forbids_demo_mode_and_the_role_switcher_is_404_outside_demo(env):
    env(environment="production", demo_mode="true", secret_key="p" * 48, cookie_secure="true")
    with pytest.raises(RuntimeError, match="DEMO_MODE"):
        create_app()
    env(environment="development")
    c = TestClient(create_app())
    assert (
        c.get("/api/demo/accounts").status_code == 404
        and c.post("/api/demo/login", json={"email": "admin@birge.demo"}).status_code == 404
    )


@pytest.mark.parametrize("given", ["postgres://u:pw@h:5432/db", "postgresql://u:pw@h:5432/db"])
def test_postgres_urls_from_hosting_dashboards_use_the_installed_driver(given):
    assert Settings(database_url=given).database_url == "postgresql+psycopg://u:pw@h:5432/db"
    assert Settings(database_url="postgresql+psycopg://u:pw@h/db").database_url == "postgresql+psycopg://u:pw@h/db"
    assert Settings(database_url="sqlite:///./x.db").database_url == "sqlite:///./x.db"


def _seed(env_name, *args, url="sqlite://"):
    e = {
        **os.environ,
        "BIRGE_ENVIRONMENT": env_name,
        "BIRGE_SECRET_KEY": "s" * 48,
        "BIRGE_COOKIE_SECURE": "true",
        "BIRGE_DEMO_MODE": "true",
        "BIRGE_DATABASE_URL": url,
    }
    return subprocess.run(
        [sys.executable, "-m", "app.seed", *args], cwd=BACKEND, env=e, capture_output=True, text=True, timeout=120
    )


@pytest.mark.parametrize("name", ["production", "prod", "staging"])
def test_seed_refuses_every_environment_except_development_and_demo(name):
    r = _seed(name)
    assert r.returncode != 0 and "Refusing" in r.stderr + r.stdout


def test_seed_in_the_hosted_demo_needs_the_exact_database_name_and_leaks_no_password():
    pytest.importorskip("psycopg")  # the seed imports the database engine, which needs the PostgreSQL driver for this URL
    url = "postgresql+psycopg://u:pw@127.0.0.1:1/birge_demo_x"
    for args in ([], ["--confirm-database", "wrong"]):
        r = _seed("demo", *args, url=url)
        assert r.returncode != 0 and "--confirm-database" in r.stderr + r.stdout and "pw@" not in r.stderr + r.stdout
