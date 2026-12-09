"""At most one active support plan per case is guaranteed by the database (partial unique index), also under concurrency.

The sequential test runs on every database. The concurrent tests need real parallel connections, which an in-memory SQLite
engine (one shared connection) cannot provide, so they run only when the suite runs against PostgreSQL
(`BIRGE_TEST_DATABASE_URL`, see tests/conftest.py). They are not skipped there.
"""

import threading
import time

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import ChildProfile, SupportPlan


def _is_postgres(factory) -> bool:
    with factory() as s:
        return s.get_bind().dialect.name == "postgresql"


@pytest.fixture()
def contested(db_factory):
    """One case whose plans are all suspended, plus two extra suspended plans: three candidates for activation."""
    with db_factory() as s:
        child = s.scalar(select(ChildProfile).where(ChildProfile.case_code == "BRG-0001"))
        first = s.scalar(select(SupportPlan).where(SupportPlan.child_id == child.id, SupportPlan.status == "active"))
        cols = {c.key: getattr(first, c.key) for c in SupportPlan.__table__.columns if c.key != "id"}
        first.status = "on_hold"
        extra = []
        for n in (2, 3):
            p = SupportPlan(**{**cols, "title": f"Candidate {n}", "status": "on_hold"})
            s.add(p)
            extra.append(p)
        s.commit()
        ids = [first.id, *[p.id for p in extra]]
        child_id = child.id
    return child_id, ids


def _active_count(factory, child_id) -> int:
    with factory() as s:
        return s.scalar(
            select(func.count()).select_from(SupportPlan).where(SupportPlan.child_id == child_id, SupportPlan.status == "active")
        )


def test_database_refuses_a_second_active_plan_sequentially(db_factory, contested):
    child_id, ids = contested
    with db_factory() as s:
        s.get(SupportPlan, ids[0]).status = "active"
        s.commit()
    with db_factory() as s:
        s.get(SupportPlan, ids[1]).status = "active"
        with pytest.raises(IntegrityError):
            s.commit()
        s.rollback()
        assert s.get(SupportPlan, ids[1]).status == "on_hold"  # the session is usable and nothing was half-applied
    assert _active_count(db_factory, child_id) == 1


def test_two_concurrent_transactions_cannot_both_activate_a_plan(db_factory, contested):
    if not _is_postgres(db_factory):
        pytest.skip("needs two real parallel connections; run the suite against PostgreSQL (BIRGE_TEST_DATABASE_URL)")
    child_id, ids = contested
    first_updated = threading.Event()
    second_started = threading.Event()
    outcome: dict[str, object] = {}

    def winner():
        with db_factory() as s:
            s.get(SupportPlan, ids[0]).status = "active"
            s.flush()  # UPDATE sent, transaction still open
            first_updated.set()
            assert second_started.wait(10)
            time.sleep(1.0)  # keep the transaction open so the second UPDATE has to wait for it
            s.commit()
            outcome["winner_committed"] = time.monotonic()

    def loser():
        assert first_updated.wait(10)
        with db_factory() as s:
            s.get(SupportPlan, ids[1]).status = "active"
            second_started.set()
            began = time.monotonic()
            try:
                s.commit()
                outcome["loser"] = "committed"
            except IntegrityError:
                s.rollback()
                outcome["loser"] = "integrity_error"
            outcome["loser_waited"] = time.monotonic() - began
            outcome["loser_returned"] = time.monotonic()

    threads = [threading.Thread(target=winner), threading.Thread(target=loser)]
    [t.start() for t in threads]
    [t.join(30) for t in threads]
    assert not any(t.is_alive() for t in threads), "a transaction hung"
    assert outcome["loser"] == "integrity_error"
    assert outcome["loser_waited"] >= 0.5, "the second transaction did not actually contend with the first"
    assert outcome["loser_returned"] >= outcome["winner_committed"]  # it was waiting on the first one
    assert _active_count(db_factory, child_id) == 1
    with db_factory() as s:
        assert s.get(SupportPlan, ids[0]).status == "active" and s.get(SupportPlan, ids[1]).status == "on_hold"


def test_concurrent_api_activations_yield_one_success_and_conflicts(db_factory, contested, make_client):
    if not _is_postgres(db_factory):
        pytest.skip("needs two real parallel connections; run the suite against PostgreSQL (BIRGE_TEST_DATABASE_URL)")
    child_id, ids = contested
    clients = [make_client("specialist1") for _ in ids]
    barrier = threading.Barrier(len(ids))
    codes: list[int] = []
    lock = threading.Lock()

    def activate(client, plan_id):
        barrier.wait(10)
        r = client.patch(f"/api/plans/{plan_id}", json={"status": "active"})
        with lock:
            codes.append(r.status_code)

    threads = [threading.Thread(target=activate, args=(c, i)) for c, i in zip(clients, ids, strict=True)]
    [t.start() for t in threads]
    [t.join(60) for t in threads]
    assert not any(t.is_alive() for t in threads)
    assert sorted(codes) == [200, 409, 409], codes
    assert _active_count(db_factory, child_id) == 1
