"""First-admin bootstrap (app/bootstrap_admin.py): refusals, creation, sign-in, repeat runs, concurrency, rollback, secrets.

Tests that exercise the command end to end (`run`) need a migrated PostgreSQL schema, because the command refuses SQLite by
design; they run when the suite runs against PostgreSQL (BIRGE_TEST_DATABASE_URL, see tests/conftest.py) and are not
skipped there. Everything that does not depend on that runs on SQLite too. All names, e-mails and passwords are synthetic.
"""

import getpass as getpass_module
import itertools
import logging
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from alembic import command
from app import bootstrap_admin as ba
from app.config import DEV_SECRET, Settings, production_config_errors
from app.db import Base, get_db
from app.main import app
from app.models import AuditEvent, ChildProfile, Membership, Organization, User
from app.security import hash_password
from tests.conftest import _test_engine

BACKEND = Path(__file__).resolve().parent.parent
PASSWORD = "Correct-Horse-Battery-9"  # synthetic
INPUTS = ba.Inputs(
    email="first.admin@example.org", full_name="First Admin", organization_name="Example Support Org", language="en"
)
PG_URL = os.environ.get("BIRGE_TEST_DATABASE_URL")
needs_pg = pytest.mark.skipif(
    not PG_URL, reason="needs a migrated PostgreSQL schema (BIRGE_TEST_DATABASE_URL); the command refuses SQLite"
)
_ids = itertools.count(1)


def counts(factory) -> dict[str, int]:
    with factory() as s:
        return {
            "orgs": s.scalar(select(func.count()).select_from(Organization)),
            "users": s.scalar(select(func.count()).select_from(User)),
            "memberships": s.scalar(select(func.count()).select_from(Membership)),
            "admins": s.scalar(select(func.count()).select_from(Membership).where(Membership.role == "admin")),
            "children": s.scalar(select(func.count()).select_from(ChildProfile)),
            "audit": s.scalar(select(func.count()).select_from(AuditEvent)),
        }


NOTHING = {"orgs": 0, "users": 0, "memberships": 0, "admins": 0, "children": 0, "audit": 0}


@pytest.fixture()
def empty():
    """An empty schema built from the models on whichever database the suite runs on (no seed, no demo data)."""
    engine = _test_engine()
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


# ------------------------------------------------------------------------------------------------ creation (every database)
def test_creates_exactly_one_org_one_admin_one_membership_and_one_audit_event(empty):
    with empty() as db:
        user_id, org_id = ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
    assert counts(empty) == {"orgs": 1, "users": 1, "memberships": 1, "admins": 1, "children": 0, "audit": 1}
    with empty() as s:
        u = s.get(User, user_id)
        m = s.scalar(select(Membership))
        ev = s.scalar(select(AuditEvent))
        assert (u.email, u.full_name, u.is_active, u.language) == (INPUTS.email, INPUTS.full_name, True, "en")
        assert u.password_hash.startswith("scrypt$") and PASSWORD not in u.password_hash
        assert (m.user_id, m.organization_id, m.role, m.is_active) == (user_id, org_id, "admin", True)
        assert s.get(Organization, org_id).name == INPUTS.organization_name
        assert (ev.action, ev.actor_id, ev.entity_type, ev.entity_id, ev.organization_id) == (
            "admin.bootstrap",
            user_id,
            "user",
            user_id,
            org_id,
        )
        assert ev.detail == {"role": "admin", "method": "cli"}  # no e-mail, name, password or hash


def test_the_new_admin_can_sign_in_and_create_a_specialist_but_normal_rules_still_apply(empty):
    with empty() as db:
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))

    def override():
        s = empty()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override
    try:
        c = TestClient(app)
        assert c.post("/api/auth/login", json={"email": INPUTS.email, "password": "wrong-password-123"}).status_code == 401
        r = c.post("/api/auth/login", json={"email": INPUTS.email.upper(), "password": PASSWORD})
        assert r.status_code == 200 and r.json()["role"] == "admin"
        made = c.post(
            "/api/users",
            json={
                "email": "spec.one@example.org",
                "full_name": "Spec One",
                "role": "specialist",
                "password": "another-long-pass-1",
            },
        )
        assert made.status_code == 201 and made.json()["role"] == "specialist"
        assert (
            c.post(
                "/api/users",
                json={"email": "x@example.org", "full_name": "X", "role": "admin", "password": "another-long-pass-1"},
            ).status_code
            == 422
        )
        spec = TestClient(app)
        assert (
            spec.post("/api/auth/login", json={"email": "spec.one@example.org", "password": "another-long-pass-1"}).status_code
            == 200
        )
        assert (
            spec.post(
                "/api/users",
                json={"email": "y@example.org", "full_name": "Y", "role": "parent", "password": "another-long-pass-1"},
            ).status_code
            == 403
        )
        assert TestClient(app).get("/api/users").status_code == 401
        assert TestClient(app).post("/api/demo/login", json={"email": "admin@birge.demo"}).status_code in (
            403,
            404,
        )  # demo sign-in stays off
    finally:
        app.dependency_overrides.clear()
    assert counts(empty)["admins"] == 1 and counts(empty)["children"] == 0


def test_a_second_run_is_refused_and_changes_nothing(empty):
    with empty() as db:
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
    before = counts(empty)
    other = ba.Inputs("second@example.org", "Second", "Another Org", "ru")
    with empty() as db, pytest.raises(ba.Refused, match="administrator already exists"):
        ba.bootstrap(db, other, hash_password(PASSWORD))
    assert counts(empty) == before


# ------------------------------------------------------------------------------------------------ refusals (every database)
def test_refuses_when_the_database_is_not_empty_and_changes_nothing(empty):
    with empty() as s:
        s.add(Organization(name="Pre-existing org"))
        s.commit()
    with empty() as db, pytest.raises(ba.Refused, match="not empty"):
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
    assert counts(empty) == {**NOTHING, "orgs": 1}
    with empty() as s:
        s.add(User(email="someone@example.org", full_name="Someone", password_hash="x"))
        s.commit()
    with empty() as db, pytest.raises(ba.Refused, match="not empty"):
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
    assert counts(empty) == {**NOTHING, "orgs": 1, "users": 1}


def test_refuses_when_demo_accounts_are_present(empty):
    with empty() as s:
        s.add(User(email="admin@birge.demo", full_name="Demo", password_hash="x"))
        s.commit()
    with empty() as db, pytest.raises(ba.Refused, match="demo accounts"):
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
    assert counts(empty)["orgs"] == 0


def test_a_failure_inside_the_transaction_leaves_nothing_behind(empty, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("audit store unavailable")

    monkeypatch.setattr(ba.audit, "record", boom)
    with empty() as db, pytest.raises(RuntimeError):
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
    assert counts(empty) == NOTHING  # organization, user and membership were written first, then rolled back
    monkeypatch.undo()
    with empty() as db:
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))  # and the database is still usable for the real run
    assert counts(empty)["admins"] == 1


def test_a_failure_after_the_audit_event_still_rolls_everything_back(empty, monkeypatch):
    with empty() as db:
        real_commit = db.commit

        def failing_commit():
            raise RuntimeError("commit failed")

        monkeypatch.setattr(db, "commit", failing_commit)
        with pytest.raises(RuntimeError):
            ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
        monkeypatch.setattr(db, "commit", real_commit)
    assert counts(empty) == NOTHING


@pytest.mark.parametrize(
    "email,name,org,language,match",
    [
        ("not-an-email", "A", "B", "en", "e-mail"),
        ("a@" + "x" * 250 + ".org", "A", "B", "en", "e-mail"),
        ("a@example.org", "   ", "B", "en", "full name"),
        ("a@example.org", "N" * 201, "B", "en", "full name"),
        ("a@example.org", "A", "", "en", "organization"),
        ("a@example.org", "A", "O" * 201, "en", "organization"),
        ("a@example.org", "A", "B", "de", "language"),
    ],
)
def test_input_validation(email, name, org, language, match):
    with pytest.raises(ba.Refused, match=match):
        ba.validate_inputs(email, name, org, language)


@pytest.mark.parametrize(
    "password,match",
    [
        ("short-1", "at least 12"),
        ("a" * 201, "at most 200"),
        ("first.admin@example.org", "e-mail address or the name"),
        ("First Admin", "at least 12|e-mail address or the name"),
        ("aaaaaaaaaaaaaaaa", "repetitive"),
        ("abababababab", "repetitive"),
    ],
)
def test_password_rules(password, match):
    with pytest.raises(ba.Refused, match=match):
        ba.validate_password(password, INPUTS)
    ba.validate_password(PASSWORD, INPUTS)


def _settings(**over) -> Settings:
    base = {
        "environment": "production",
        "secret_key": "s" * 48,
        "cookie_secure": True,
        "demo_mode": False,
        "database_url": "postgresql+psycopg://u:pw@db.example.org:5432/birge_prod",
    }
    return Settings(**{**base, **over})


@pytest.mark.parametrize(
    "over,match",
    [
        ({"environment": "development"}, "must be 'production'"),
        ({"environment": "staging"}, "must be 'production'"),
        ({"demo_mode": True}, "DEMO_MODE"),
        ({"secret_key": DEV_SECRET}, "SECRET_KEY"),
        ({"secret_key": "short"}, "SECRET_KEY"),
        ({"cookie_secure": False}, "COOKIE_SECURE"),
        ({"database_url": "sqlite:///./birge.db"}, "PostgreSQL"),
        ({"database_url": "sqlite://"}, "PostgreSQL"),
        ({"database_url": "mysql+pymysql://u:pw@h/x"}, "PostgreSQL"),
        ({"database_url": "postgresql+psycopg://u:pw@h:5432/birge_demo"}, "development or demo"),
        ({"database_url": "postgresql+psycopg://u:pw@h:5432/demo"}, "development or demo"),
        ({"database_url": "postgresql+psycopg://u:pw@h:5432/"}, "development or demo"),
    ],
)
def test_environment_refusals(over, match):
    with pytest.raises(ba.Refused, match=match):
        ba.check_environment(_settings(**over))


def test_a_valid_production_environment_passes_without_connecting():
    ba.check_environment(_settings())
    assert ba.describe_target(_settings()) == "db.example.org:5432/birge_prod"  # host, port, name only


def test_production_config_errors_keep_the_start_up_order_and_wording():
    s = Settings(environment="production", demo_mode=True, secret_key=DEV_SECRET, cookie_secure=False)
    msgs = production_config_errors(s)
    assert [m.split()[0] for m in msgs] == ["BIRGE_DEMO_MODE", "BIRGE_SECRET_KEY", "BIRGE_COOKIE_SECURE"]
    assert production_config_errors(Settings(environment="production", secret_key="k" * 40, cookie_secure=True)) == []


def test_the_module_never_imports_the_api_or_the_seed():
    code = (
        "import sys, app.bootstrap_admin; "
        "assert not {'app.main', 'app.seed', 'app.seed_v2'} & set(sys.modules), sorted(sys.modules)"
    )
    r = subprocess.run([sys.executable, "-c", code], cwd=BACKEND, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    src = (BACKEND / "app" / "bootstrap_admin.py").read_text(encoding="utf8")
    assert (
        "import app.main" not in src
        and "from app.main" not in src
        and "app.seed" not in src
        and "from app import seed" not in src
    )


def _cli(args, env):
    e = {**os.environ, **env}
    return subprocess.run(
        [sys.executable, "-m", "app.bootstrap_admin", *args],
        cwd=BACKEND,
        env=e,
        capture_output=True,
        text=True,
        timeout=120,
        input="",
    )


ARGS = [
    "--email",
    "first.admin@example.org",
    "--full-name",
    "First Admin",
    "--organization-name",
    "Example Org",
    "--confirm-database",
    "x",
]


def test_command_refuses_outside_production_and_on_sqlite_without_touching_anything(tmp_path):
    db_file = tmp_path / "must-not-be-created.db"
    secret = "S3cretValue-" + "z" * 40
    base = {"BIRGE_DATABASE_URL": f"sqlite:///{db_file.as_posix()}", "BIRGE_SECRET_KEY": secret}
    dev = _cli(ARGS, {**base, "BIRGE_ENVIRONMENT": "development"})
    assert dev.returncode == 2 and "REFUSED" in dev.stderr and "'production'" in dev.stderr
    prod_sqlite = _cli(ARGS, {**base, "BIRGE_ENVIRONMENT": "production", "BIRGE_COOKIE_SECURE": "true"})
    assert prod_sqlite.returncode == 2 and "PostgreSQL" in prod_sqlite.stderr
    weak = _cli(ARGS, {**base, "BIRGE_ENVIRONMENT": "production", "BIRGE_SECRET_KEY": "short", "BIRGE_COOKIE_SECURE": "true"})
    assert weak.returncode == 2 and "SECRET_KEY" in weak.stderr
    demo = _cli(ARGS, {**base, "BIRGE_ENVIRONMENT": "production", "BIRGE_COOKIE_SECURE": "true", "BIRGE_DEMO_MODE": "true"})
    assert demo.returncode == 2 and "DEMO_MODE" in demo.stderr
    for r in (dev, prod_sqlite, weak, demo):
        assert secret not in r.stdout + r.stderr and "Nothing was created" in r.stderr
    assert not db_file.exists()


def test_demo_seed_still_refuses_production():
    r = subprocess.run(
        [sys.executable, "-m", "app.seed"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "BIRGE_ENVIRONMENT": "production", "BIRGE_SECRET_KEY": "x" * 40, "BIRGE_DATABASE_URL": "sqlite://"},
    )
    assert r.returncode != 0 and "production" in (r.stderr + r.stdout).lower()


# ---------------------------------------------------------------------------------- the command end to end (PostgreSQL)
class Pg:
    def __init__(self, migrated: bool):
        base = make_url(PG_URL)
        assert (base.database or "").endswith(("_scratch", "_test"))
        self.schema = f"b_{os.getpid()}_{next(_ids)}"
        self.admin = create_engine(base, isolation_level="AUTOCOMMIT")
        with self.admin.connect() as c:
            c.execute(text(f'CREATE SCHEMA "{self.schema}"'))
        self.url = base.set(query={**base.query, "options": f"-csearch_path={self.schema}"})
        self.url_text = self.url.render_as_string(hide_password=False)
        self.password = base.password
        self.engine = create_engine(self.url)
        self.factory = sessionmaker(bind=self.engine, autoflush=False, expire_on_commit=False)
        if migrated:
            self.upgrade()

    def upgrade(self, target="head"):
        cfg = Config(str(BACKEND / "alembic.ini"))
        cfg.set_main_option("script_location", str(BACKEND / "alembic"))
        cfg.set_main_option("sqlalchemy.url", self.url_text.replace("%", "%%"))
        command.upgrade(cfg, target)

    def close(self):
        self.engine.dispose()
        with self.admin.connect() as c:
            c.execute(text(f'DROP SCHEMA IF EXISTS "{self.schema}" CASCADE'))
        self.admin.dispose()


@pytest.fixture()
def pg():
    made: list[Pg] = []

    def make(migrated=True):
        p = Pg(migrated)
        made.append(p)
        return p

    yield make
    for p in made:
        p.close()


@pytest.fixture()
def prod(monkeypatch):
    """Point the command at a given Pg schema as a production environment; returns a runner."""
    state = {"secret": "K" * 48}

    def use(p: Pg, passwords=("unused-password-1", "unused-password-1")):
        s = Settings(environment="production", secret_key=state["secret"], cookie_secure=True, database_url=p.url_text)
        monkeypatch.setattr(ba, "get_settings", lambda: s)
        answers = iter(passwords)
        prompts: list[str] = []
        monkeypatch.setattr(getpass_module, "getpass", lambda prompt="": (prompts.append(prompt), next(answers))[1])
        return prompts

    use.secret = state["secret"]
    return use


def args(p: Pg, *extra, confirm=None):
    name = make_url(PG_URL).database
    return [
        "--email",
        INPUTS.email,
        "--full-name",
        INPUTS.full_name,
        "--organization-name",
        INPUTS.organization_name,
        "--confirm-database",
        confirm or name,
        *extra,
    ]


@needs_pg
def test_end_to_end_creates_exactly_one_org_admin_and_membership(pg, prod, capsys, caplog):
    caplog.set_level(logging.DEBUG)
    p = pg()
    prompts = prod(p, (PASSWORD, PASSWORD))
    assert ba.run(args(p)) == 0
    out = capsys.readouterr()
    assert counts(p.factory) == {"orgs": 1, "users": 1, "memberships": 1, "admins": 1, "children": 0, "audit": 1}
    assert len(prompts) == 2 and "not shown" in prompts[0]
    assert "f***@example.org" in out.out and INPUTS.email not in out.out + out.err  # only the masked address is printed
    for text_ in (out.out + out.err + caplog.text, str(counts(p.factory))):
        assert PASSWORD not in text_ and p.password not in text_ and prod.secret not in text_
    with p.factory() as s:
        assert PASSWORD not in str(s.scalar(select(AuditEvent.detail))) and s.scalar(select(User.password_hash)).startswith(
            "scrypt$"
        )
        assert not s.scalar(select(func.count()).select_from(User).where(User.email.like("%.demo")))
    # a second run is refused and prompts for no password
    prompts.clear()
    assert ba.run(args(p)) == 2
    assert "administrator already exists" in capsys.readouterr().err and prompts == []
    assert counts(p.factory)["admins"] == 1


@needs_pg
def test_dry_run_checks_everything_but_creates_nothing_and_asks_for_no_password(pg, prod, capsys):
    p = pg()
    prompts = prod(p)
    assert ba.run(args(p, "--dry-run")) == 0
    assert "Dry run" in capsys.readouterr().out and prompts == []
    assert counts(p.factory) == NOTHING


@needs_pg
def test_refuses_a_wrong_or_missing_database_name_confirmation(pg, prod, capsys, monkeypatch):
    p = pg()
    prompts = prod(p)
    assert ba.run(args(p, confirm="some_other_db")) == 2
    assert "does not match" in capsys.readouterr().err and prompts == []
    monkeypatch.setattr(sys.stdin, "isatty", lambda: False, raising=False)
    no_flag = [a for a in args(p) if a not in ("--confirm-database", make_url(PG_URL).database)]
    assert ba.run(no_flag) == 2
    assert "no terminal" in capsys.readouterr().err
    assert counts(p.factory) == NOTHING


@needs_pg
def test_refuses_when_the_schema_is_missing_or_behind_the_latest_migration(pg, prod, capsys):
    unmigrated = pg(migrated=False)
    prod(unmigrated)
    assert ba.run(args(unmigrated)) == 2
    assert "migration" in capsys.readouterr().err
    behind = pg(migrated=False)
    behind.upgrade("0005")
    prod(behind)
    assert ba.run(args(behind)) == 2
    assert "not at the latest migration" in capsys.readouterr().err
    with behind.factory() as s:
        assert s.execute(text("select count(*) from users")).scalar() == 0


@needs_pg
def test_refuses_a_non_empty_database_and_creates_nothing_more(pg, prod, capsys):
    p = pg()
    with p.factory() as s:
        s.add(Organization(name="Existing"))
        s.commit()
    prod(p)
    assert ba.run(args(p)) == 2
    assert "not empty" in capsys.readouterr().err
    assert counts(p.factory) == {**NOTHING, "orgs": 1}


@needs_pg
@pytest.mark.parametrize(
    "answers,message", [((PASSWORD, "different-Password-1"), "do not match"), (("short-pw", "short-pw"), "at least 12")]
)
def test_password_problems_create_nothing_and_never_echo_the_password(pg, prod, capsys, answers, message):
    p = pg()
    prod(p, answers)
    assert ba.run(args(p)) == 2
    err = capsys.readouterr()
    assert message in err.err and all(a not in err.out + err.err for a in answers)
    assert counts(p.factory) == NOTHING


@needs_pg
def test_an_unexpected_error_fails_closed_without_leaking_its_message(pg, prod, capsys, monkeypatch):
    p = pg()
    prod(p, (PASSWORD, PASSWORD))

    def boom(*a, **k):
        raise RuntimeError(f"cannot reach {p.url_text} with {PASSWORD}")

    monkeypatch.setattr(ba, "bootstrap", boom)
    assert ba.run(args(p)) == 1
    err = capsys.readouterr()
    assert "RuntimeError" in err.err and "nothing was created" in err.err
    assert (
        p.password not in err.out + err.err
        and PASSWORD not in err.out + err.err
        and "postgresql" not in (err.out + err.err).lower()
    )
    assert counts(p.factory) == NOTHING


@needs_pg
def test_an_unreachable_database_is_refused_without_printing_connection_details(prod, capsys, monkeypatch):
    s = Settings(
        environment="production",
        secret_key="K" * 48,
        cookie_secure=True,
        database_url="postgresql+psycopg://user:topsecretpw@127.0.0.1:1/birge_unreachable",
    )
    monkeypatch.setattr(ba, "get_settings", lambda: s)
    assert (
        ba.run(
            ["--email", INPUTS.email, "--full-name", "A", "--organization-name", "B", "--confirm-database", "birge_unreachable"]
        )
        == 1
    )
    out = capsys.readouterr()
    assert "topsecretpw" not in out.out + out.err and "FAILED" in out.err


# ------------------------------------------------------------------------------------------------ concurrency (PostgreSQL)
@needs_pg
def test_two_simultaneous_bootstraps_create_exactly_one_admin(pg, monkeypatch):
    p = pg()
    other = ba.Inputs("second@example.org", "Second Admin", "Another Org", "kk")
    results: dict[str, object] = {}
    first_inside = threading.Event()
    real_record = ba.audit.record
    me = threading.local()

    def slow_record(*a, **k):
        if getattr(me, "name", "") == "first":
            first_inside.set()
            time.sleep(1.5)  # hold the transaction (and the advisory lock) open while the second run starts
        return real_record(*a, **k)

    monkeypatch.setattr(ba.audit, "record", slow_record)

    def go(name, inputs):
        me.name = name
        if name == "second":
            assert first_inside.wait(10)
        began = time.monotonic()
        with p.factory() as db:
            try:
                ba.bootstrap(db, inputs, hash_password(PASSWORD))
                results[name] = "created"
            except ba.Refused as e:
                results[name] = f"refused: {e}"
        results[name + "_waited"] = time.monotonic() - began

    threads = [threading.Thread(target=go, args=("first", INPUTS)), threading.Thread(target=go, args=("second", other))]
    [t.start() for t in threads]
    [t.join(60) for t in threads]
    assert not any(t.is_alive() for t in threads)
    assert results["first"] == "created" and str(results["second"]).startswith("refused")
    assert results["second_waited"] >= 0.5, "the second run did not actually wait for the first"
    assert counts(p.factory) == {"orgs": 1, "users": 1, "memberships": 1, "admins": 1, "children": 0, "audit": 1}
    with p.factory() as s:
        assert s.scalar(select(User.email)) == INPUTS.email


@needs_pg
def test_rollback_on_the_real_schema_then_a_clean_retry(pg, monkeypatch):
    p = pg()
    monkeypatch.setattr(ba.audit, "record", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("down")))
    with p.factory() as db, pytest.raises(RuntimeError):
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
    assert counts(p.factory) == NOTHING
    monkeypatch.undo()
    with p.factory() as db:
        ba.bootstrap(db, INPUTS, hash_password(PASSWORD))
    assert counts(p.factory)["admins"] == 1
