import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.db import Base, get_db, make_engine
from app.main import app
from app.models import ChildProfile
from app.seed import ACCOUNTS, DEMO_PASSWORD, seed


@pytest.fixture()
def db_factory():
    engine = make_engine("sqlite://")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as s:
        seed(s)
    yield factory
    engine.dispose()


@pytest.fixture()
def db(db_factory):
    with db_factory() as s:
        yield s


@pytest.fixture()
def make_client(db_factory):
    clients: list[TestClient] = []

    def override():
        s = db_factory()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override

    def _make(account: str | None = None) -> TestClient:
        c = TestClient(app)
        clients.append(c)
        if account:
            r = c.post("/api/auth/login", json={"email": ACCOUNTS[account][0], "password": DEMO_PASSWORD})
            assert r.status_code == 200, r.text
        return c

    yield _make
    for c in clients:
        c.close()
    app.dependency_overrides.clear()


@pytest.fixture()
def admin(make_client):
    return make_client("admin")


@pytest.fixture()
def spec1(make_client):
    return make_client("specialist1")


@pytest.fixture()
def spec2(make_client):
    return make_client("specialist2")


@pytest.fixture()
def parent1(make_client):
    return make_client("parent1")


@pytest.fixture()
def parent2(make_client):
    return make_client("parent2")


@pytest.fixture()
def cases(db):
    """case_code -> child id"""
    return {c.case_code: c.id for c in db.query(ChildProfile).all()}


def plan_of(client, child_id, status="active"):
    plans = client.get("/api/plans", params={"child_id": child_id, "status": status}).json()
    return plans[0] if plans else None


@pytest.fixture(autouse=True)
def _reset_milo_limits():
    from app import milo_limits

    milo_limits.reset()
    yield
    milo_limits.reset()


@pytest.fixture(autouse=True)
def _reset_login_limiter():
    from app import ratelimit

    ratelimit.clear_all()
    yield
    ratelimit.clear_all()


@pytest.fixture()
def v2(db_factory):
    """Adds the BIRGE 2.0 synthetic data (child accounts, routines, notes) on top of the base seed."""
    from app import seed_v2

    with db_factory() as s:
        seed_v2.run(s)


@pytest.fixture()
def login(make_client):
    def _login(email: str) -> TestClient:
        c = make_client()
        r = c.post("/api/auth/login", json={"email": email, "password": DEMO_PASSWORD})
        assert r.status_code == 200, r.text
        return c

    return _login


@pytest.fixture()
def stranger(db, make_client):
    """A specialist in the same organization with NO case assignments."""
    from app.models import Membership, User
    from app.security import hash_password

    org = db.scalar(
        select(Membership.organization_id).join(User, User.id == Membership.user_id).where(User.email == "aigerim@birge.demo")
    )
    u = User(email="stranger@birge.demo", full_name="Unassigned Specialist", password_hash=hash_password("Stranger-Pass-2026"))
    db.add(u)
    db.flush()
    db.add(Membership(user_id=u.id, organization_id=org, role="specialist"))
    db.commit()
    c = make_client()
    assert c.post("/api/auth/login", json={"email": u.email, "password": "Stranger-Pass-2026"}).status_code == 200
    return c
