"""One-time creation of the first administrator on a fresh PRODUCTION database.

    python -m app.bootstrap_admin --email you@example.org --full-name "Your Name" \\
        --organization-name "Your Organization" --confirm-database <database name>

Why this exists: the API cannot create an admin (POST /users only creates specialists and parents, and an admin is needed
to call it), and the demo seed refuses to run in production. This is a command-line tool, not an HTTP endpoint, so nothing
on the network can trigger it.

It refuses, and writes nothing, unless ALL of these hold (each is checked again inside the creating transaction):
  * BIRGE_ENVIRONMENT=production and the production settings are valid (shared with the API start-up guard);
  * the database is PostgreSQL, not a demo or development file name, and its name was typed back to confirm the target;
  * the schema is exactly at the Alembic head (this tool never migrates);
  * the database is empty: no users, organizations, child profiles or memberships, no admin, no demo accounts.
It then creates ONE organization, ONE active admin user and ONE admin membership, plus the audit event `admin.bootstrap`,
in a single transaction. It creates no demo accounts and no children.

The password is read twice with getpass (no echo). It is never accepted as an argument, an environment variable or
standard input, and it, its hash and the database password are never printed, logged or put in the audit event.
The database URL comes only from BIRGE_DATABASE_URL.

Recovery from a wrong entry is to recreate the empty schema and run the tool again; there is deliberately no way to run it
twice. A separate, guarded password-reset tool is planned and is NOT part of this module. See docs/DEPLOYMENT.md.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from dataclasses import dataclass
from pathlib import Path

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app import audit
from app.config import Settings, get_settings, production_config_errors
from app.models import ChildProfile, Membership, Organization, User
from app.security import hash_password

BACKEND = Path(__file__).resolve().parent.parent
LANGUAGES = ("en", "ru", "kk")
MIN_PASSWORD = 12
_LOCK_KEY = 727_001  # arbitrary constant: serialises concurrent bootstrap runs on PostgreSQL
_EMAIL = TypeAdapter(EmailStr)
_FORBIDDEN_DB_NAMES = ("demo", ".db", "sqlite")  # development / demo database names are never a valid production target


class Refused(Exception):
    """A precondition failed. Nothing was written. The message never contains a secret."""


@dataclass(frozen=True)
class Inputs:
    email: str
    full_name: str
    organization_name: str
    language: str


# ---------------------------------------------------------------------------------------------------- validation
def validate_inputs(email: str, full_name: str, organization_name: str, language: str) -> Inputs:
    try:
        clean_email = str(_EMAIL.validate_python(email.strip())).lower()
    except ValidationError:
        raise Refused("the e-mail address is not valid") from None
    if len(clean_email) > 254:
        raise Refused("the e-mail address is too long")
    name, org = full_name.strip(), organization_name.strip()
    if not 1 <= len(name) <= 200:
        raise Refused("the full name must be 1 to 200 characters")
    if not 1 <= len(org) <= 200:
        raise Refused("the organization name must be 1 to 200 characters")
    if language not in LANGUAGES:
        raise Refused("the language must be one of: " + ", ".join(LANGUAGES))
    return Inputs(clean_email, name, org, language)


def validate_password(password: str, inputs: Inputs) -> None:
    if len(password) < MIN_PASSWORD:
        raise Refused(f"the password must be at least {MIN_PASSWORD} characters")
    if len(password) > 200:
        raise Refused("the password must be at most 200 characters")
    if password.strip().lower() in (inputs.email, inputs.full_name.lower()):
        raise Refused("the password must not be the e-mail address or the name")
    if len(set(password)) < 5:
        raise Refused("the password is too repetitive")


def mask_email(email: str) -> str:
    local, _, domain = email.partition("@")
    return f"{local[:1]}***@{domain}"


# ---------------------------------------------------------------------------------------------------- preconditions
def check_environment(settings: Settings) -> None:
    if settings.environment != "production":
        raise Refused("BIRGE_ENVIRONMENT must be 'production'; this tool never runs against development or demo data")
    problems = production_config_errors(settings)
    if problems:
        raise Refused(problems[0])
    try:
        url = make_url(settings.database_url)
    except Exception:
        raise Refused("BIRGE_DATABASE_URL is not a valid database URL") from None
    if url.get_backend_name() != "postgresql":
        raise Refused("the production database must be PostgreSQL (SQLite is refused)")
    name = (url.database or "").lower()
    if not name or any(w in name for w in _FORBIDDEN_DB_NAMES):
        raise Refused("the database name looks like a development or demo database")


def target_name(settings: Settings) -> str:
    url = make_url(settings.database_url)
    return url.database or ""


def describe_target(settings: Settings) -> str:
    url = make_url(settings.database_url)
    return f"{url.host or '?'}:{url.port or '?'}/{url.database}"  # never the user name or password


def check_schema_at_head(db: Session) -> None:
    """The schema must be exactly at the Alembic head. This tool never runs migrations."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    heads = ScriptDirectory.from_config(cfg).get_heads()
    if len(heads) != 1:
        raise Refused("the migration history has no single head")
    db.execute(text("select 1"))  # a connection problem is an unexpected failure, not a "no schema" refusal
    try:
        current = db.execute(text("select version_num from alembic_version")).scalars().all()
    except ProgrammingError:
        db.rollback()
        raise Refused("the database has no migration version table; run 'alembic upgrade head' first") from None
    if current != [heads[0]]:
        raise Refused(f"the database schema is not at the latest migration ({heads[0]}); run 'alembic upgrade head' first")


def check_database_is_fresh(db: Session) -> None:
    """No users, organizations, children or memberships at all. Reasons are ordered from most to least specific."""
    emails = db.scalars(select(User.email)).all()
    if any(e.endswith(".demo") for e in emails):
        raise Refused("demo accounts are present in this database; it must not be used in production")
    if db.scalar(select(func.count()).select_from(Membership).where(Membership.role == "admin")):
        raise Refused("an administrator already exists; the bootstrap can run only once")
    for model, label in (
        (User, "users"),
        (Organization, "organizations"),
        (ChildProfile, "child profiles"),
        (Membership, "memberships"),
    ):
        if db.scalar(select(func.count()).select_from(model)):
            raise Refused(f"the database is not empty ({label} exist); the bootstrap needs a fresh database")


# ---------------------------------------------------------------------------------------------------- creation
def bootstrap(db: Session, inputs: Inputs, password_hash: str) -> tuple[int, int]:
    """Create the organization, admin user, membership and audit event in ONE transaction; return (user_id, org_id).

    Preconditions are re-checked here, after taking a transaction-scoped advisory lock on PostgreSQL, so two concurrent
    runs cannot both succeed. Any failure rolls everything back.
    """
    try:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("select pg_advisory_xact_lock(:k)"), {"k": _LOCK_KEY})
        check_database_is_fresh(db)
        org = Organization(name=inputs.organization_name)
        db.add(org)
        db.flush()
        user = User(
            email=inputs.email, full_name=inputs.full_name, password_hash=password_hash, is_active=True, language=inputs.language
        )
        db.add(user)
        db.flush()
        db.add(Membership(user_id=user.id, organization_id=org.id, role="admin", is_active=True))
        audit.record(
            db,
            org_id=org.id,
            actor_id=user.id,
            action="admin.bootstrap",
            entity_type="user",
            entity_id=user.id,
            detail={"role": "admin", "method": "cli"},
        )
        db.commit()
        return user.id, org.id
    except Exception:
        db.rollback()
        raise


# ---------------------------------------------------------------------------------------------------- command line
def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="python -m app.bootstrap_admin", description=__doc__.split("\n\n")[0])
    p.add_argument("--email", required=True)
    p.add_argument("--full-name", required=True)
    p.add_argument("--organization-name", required=True)
    p.add_argument("--language", choices=LANGUAGES, default="en")
    p.add_argument("--confirm-database", help="the exact database name; if omitted you are asked to type it")
    p.add_argument("--dry-run", action="store_true", help="run every check, create nothing, ask for no password")
    return p


def _prompt_password() -> str:
    first = getpass.getpass("Password for the new administrator (not shown): ")
    second = getpass.getpass("Repeat the password: ")
    if first != second:
        raise Refused("the two passwords do not match")
    return first


def _confirm_target(settings: Settings, given: str | None) -> None:
    expected = target_name(settings)
    if given is None:
        if not sys.stdin.isatty():
            raise Refused("no terminal to confirm the database name; pass --confirm-database <name>")
        given = input("Type the database name to confirm the target: ")
    if given.strip() != expected:
        raise Refused("the database name does not match; nothing was changed")


def _engine(settings: Settings) -> Engine:
    return create_engine(settings.database_url, pool_pre_ping=False)


def run(argv: list[str] | None = None) -> int:
    """Returns the process exit code: 0 done, 2 refused (precondition), 1 unexpected failure. Never prints a secret."""
    args = _parser().parse_args(argv)
    engine: Engine | None = None
    try:
        settings = get_settings()
        check_environment(settings)
        inputs = validate_inputs(args.email, args.full_name, args.organization_name, args.language)
        print(f"Target database: {describe_target(settings)}")
        _confirm_target(settings, args.confirm_database)
        engine = _engine(settings)
        with Session(engine) as db:
            try:
                check_schema_at_head(db)
                check_database_is_fresh(db)
            finally:
                db.rollback()
        if args.dry_run:
            print(f"Dry run: all checks passed. Would create 1 organization and 1 administrator ({mask_email(inputs.email)}).")
            return 0
        password = _prompt_password()
        validate_password(password, inputs)
        password_hash = hash_password(password)
        del password
        with Session(engine) as db:
            user_id, org_id = bootstrap(db, inputs, password_hash)
        print(f"Created administrator id={user_id} ({mask_email(inputs.email)}) in organization id={org_id}.")
        print("Sign in, then store the password in your password manager. This command cannot be run again.")
        return 0
    except Refused as e:
        print(f"REFUSED: {e}. Nothing was created.", file=sys.stderr)
        return 2
    except Exception as e:  # fail closed; the type only, because messages can contain connection details
        print(f"FAILED: unexpected {type(e).__name__}; the transaction was rolled back and nothing was created.", file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(run())
