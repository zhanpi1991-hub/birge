"""Read-only checks against the hosted demo database. Prints counts and yes/no only: never the URL, host or password.

Usage (from backend/, with BIRGE_DATABASE_URL set):  python ../scripts/supabase_preflight.py empty|final <project-ref>
  empty : the target must be the named Supabase project and brand new: no tables at all in `public`, no alembic_version.
  final : after setup: alembic_version is the migration head, tables exist, synthetic users were seeded.

Before connecting it checks the URL itself (pooler host, port 5432, user postgres.<project-ref>, database postgres).
On the Supabase pooler the user name carries the project ref and the pooler routes by it, so a different project cannot be
reached with this URL. Once connected it also checks for Supabase's own `auth` schema. It never changes anything.
"""

import sys
from pathlib import Path

# Python puts this script's own folder (scripts/) on sys.path, not the caller's, so `app` (in backend/) would not be found.
# Resolve backend/ from this file's location instead of relying on the current directory or PYTHONPATH.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402

from app.config import get_settings  # noqa: E402


def identity_problems(url: str, ref: str) -> list[str]:
    """Static checks on the URL (no connection). Returns human-readable problems, never the URL or password."""
    u = make_url(url)
    problems = []
    if u.drivername != "postgresql+psycopg":
        problems.append("not a PostgreSQL (psycopg) URL")
    if not (u.host or "").endswith(".pooler.supabase.com"):
        problems.append("host is not a Supabase pooler")
    if u.port != 5432:
        problems.append("port is not 5432 (session pooler)")
    if u.username != f"postgres.{ref}":
        problems.append("user is not postgres.<the expected project ref>")
    if u.database != "postgres":
        problems.append("database name is not postgres")
    return problems


def main(mode: str, ref: str) -> int:
    url = get_settings().database_url
    problems = identity_problems(url, ref)
    if problems:
        print("FAIL: target is not the expected Supabase project: " + "; ".join(problems))
        return 1
    print("target identity: pooler host, port 5432, user bound to the expected project ref, database postgres")
    engine = create_engine(url, connect_args={"sslmode": "require", "connect_timeout": 15})
    with engine.connect() as conn:
        db = conn.scalar(text("select current_database()"))
        is_supabase = conn.scalar(text("select to_regnamespace('auth') is not null"))
        tables = conn.scalar(text("select count(*) from information_schema.tables where table_schema = 'public'"))
        has_version = conn.scalar(text("select to_regclass('public.alembic_version') is not null"))
        print(f"database: {db}; supabase auth schema: {is_supabase}; tables in public: {tables}; alembic_version: {has_version}")
        if not is_supabase or db != "postgres":
            print("RESULT: this does not look like a Supabase project database. Stop.")
            return 1
        if mode == "empty":
            ok = tables == 0 and not has_version
            print("RESULT: EMPTY, safe to set up" if ok else "RESULT: NOT EMPTY. Stop.")
            return 0 if ok else 1
        if mode == "final":
            rev = conn.scalar(text("select version_num from alembic_version")) if has_version else None
            users = conn.scalar(text("select count(*) from users")) if tables else 0
            print(f"migration revision: {rev}; users: {users}")
            ok = rev == "0006" and users > 0
            print("RESULT: OK" if ok else "RESULT: UNEXPECTED STATE")
            return 0 if ok else 1
    return 1


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("empty", "final"):
        raise SystemExit("usage: supabase_preflight.py empty|final <project-ref>")
    sys.exit(main(sys.argv[1], sys.argv[2]))
