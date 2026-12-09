"""Rehearse migrations 0003-0006 on COPIES of a SQLite database. The source file is opened read-only and never modified.

Usage (from the repository root):
    backend\\.venv\\Scripts\\python scripts\\migration_rehearsal.py [path\\to\\source.db] [work_dir]

Steps performed on a copy: backup (SQLite online backup API) -> verify backup -> upgrade to head -> alembic check ->
integrity and foreign-key checks -> row counts unchanged for old tables -> downgrade to 0002 and upgrade again ->
restore the backup over the copy and confirm it is byte-identical to the backup and back at the old revision.
A fresh empty database is also migrated to head. Exits non-zero on any failure.
"""

import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
PY = BACKEND / ".venv" / "Scripts" / "python.exe"
if not PY.exists():
    PY = BACKEND / ".venv" / "bin" / "python"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def alembic(db: Path, *args: str) -> str:
    env = {**os.environ, "BIRGE_DATABASE_URL": f"sqlite:///{db.as_posix()}"}
    r = subprocess.run([str(PY), "-m", "alembic", *args], cwd=BACKEND, env=env, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"alembic {' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
    return (r.stdout + r.stderr).strip()


def query(db: Path, sql: str):
    with sqlite3.connect(db) as c:
        return c.execute(sql).fetchall()


def counts(db: Path) -> dict[str, int]:
    tables = [t for (t,) in query(db, "select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
    return {t: query(db, f'select count(*) from "{t}"')[0][0] for t in tables if t != "alembic_version"}


def revision(db: Path) -> str:
    rows = query(db, "select version_num from alembic_version")
    return rows[0][0] if rows else "none"


def check(label: str, ok: bool, detail: str = ""):
    print(("PASS " if ok else "FAIL ") + label + (f" ({detail})" if detail else ""))
    if not ok:
        raise SystemExit(1)


def main():
    source = Path(sys.argv[1] if len(sys.argv) > 1 else BACKEND / "birge.db").resolve()
    work = Path(sys.argv[2] if len(sys.argv) > 2 else tempfile.mkdtemp(prefix="birge-rehearsal-"))
    work.mkdir(parents=True, exist_ok=True)
    before = sha(source)
    print(f"source: {source}\nsource sha256: {before}\nwork dir: {work}")

    # 1. Backup with the SQLite online backup API, opening the source read-only.
    backup, copy = work / "backup.db", work / "copy.db"
    src = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
    dst = sqlite3.connect(backup)
    src.backup(dst)
    dst.close()
    src.close()
    check("backup integrity_check", query(backup, "pragma integrity_check")[0][0] == "ok")
    check("backup foreign_key_check empty", query(backup, "pragma foreign_key_check") == [])
    start_rev, start_counts = revision(backup), counts(backup)
    print(f"revision before: {start_rev}; tables: {len(start_counts)}")

    # 2. Upgrade a working copy.
    shutil.copy2(backup, copy)
    alembic(copy, "upgrade", "head")
    head = revision(copy)
    check("upgraded to head", head == "0006", head)
    alembic(copy, "check")
    check("alembic check clean (models match schema)", True)
    check("integrity_check ok", query(copy, "pragma integrity_check")[0][0] == "ok")
    check("foreign_key_check empty", query(copy, "pragma foreign_key_check") == [])
    after = counts(copy)
    check("no rows lost in existing tables", all(after.get(t) == n for t, n in start_counts.items()), "")

    # 3. Downgrade/upgrade round trip.
    alembic(copy, "downgrade", start_rev)
    check(f"downgrade to {start_rev}", revision(copy) == start_rev)
    alembic(copy, "upgrade", "head")
    check("upgrade again to head", revision(copy) == "0006")
    check("integrity after round trip", query(copy, "pragma integrity_check")[0][0] == "ok")

    # 4. Restore: put the backup back and prove it is the same as before the upgrade.
    shutil.copy2(backup, copy)
    check("restore is byte-identical to backup", sha(copy) == sha(backup))
    check("restored database is at the old revision", revision(copy) == start_rev, revision(copy))

    # 5. Fresh database.
    fresh = work / "fresh.db"
    alembic(fresh, "upgrade", "head")
    check("fresh database reaches head", revision(fresh) == "0006")
    alembic(fresh, "check")
    check("fresh database alembic check clean", True)
    check("fresh database integrity_check", query(fresh, "pragma integrity_check")[0][0] == "ok")

    check("source file unchanged", sha(source) == before)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
