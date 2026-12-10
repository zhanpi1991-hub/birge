# ruff: noqa: E501  (embedded PowerShell snippets)
"""Regression tests for the hosted-demo database setup scripts (scripts/supabase-demo-setup.ps1, native-run.ps1,
supabase_preflight.py). Nothing here connects to a database: the preflight is run only against URLs that its identity check
rejects before connecting, and the PowerShell helper is exercised with throwaway Python one-liners."""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
REF = "yipzqqvcsdormifnlwzm"
POWERSHELL = shutil.which("powershell") or shutil.which("pwsh")
needs_ps = pytest.mark.skipif(not POWERSHELL, reason="PowerShell not available")


def _load_preflight():
    spec = importlib.util.spec_from_file_location("supabase_preflight", SCRIPTS / "supabase_preflight.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_preflight_imports_app_from_any_directory_without_pythonpath(tmp_path):
    """Regression: `python ..\\scripts\\supabase_preflight.py` died with "No module named 'app'" because Python puts the
    script's folder, not backend/, on sys.path."""
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PYTHONPATH", "BIRGE_DATABASE_URL")}
    env["BIRGE_DATABASE_URL"] = "sqlite://"  # rejected by the identity check before any connection is attempted
    r = subprocess.run(
        [sys.executable, str(SCRIPTS / "supabase_preflight.py"), "empty", REF],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert "ModuleNotFoundError" not in r.stderr, r.stderr
    assert r.returncode == 1
    assert "not the expected Supabase project" in r.stdout


def test_preflight_requires_mode_and_project_ref():
    r = subprocess.run(
        [sys.executable, str(SCRIPTS / "supabase_preflight.py"), "empty"], capture_output=True, text=True, timeout=60
    )
    assert r.returncode != 0 and "usage" in (r.stderr + r.stdout).lower()


@pytest.mark.parametrize(
    ("url", "expected_problem"),
    [
        (f"postgresql+psycopg://postgres.{REF}:pw@aws-0-ap-northeast-1.pooler.supabase.com:5432/postgres", None),
        ("postgresql+psycopg://postgres.abcdefghijklmnopqrst:pw@aws-0-x.pooler.supabase.com:5432/postgres", "project ref"),
        (f"postgresql+psycopg://postgres:pw@db.{REF}.supabase.co:5432/postgres", "pooler"),
        (f"postgresql+psycopg://postgres.{REF}:pw@aws-0-x.pooler.supabase.com:6543/postgres", "5432"),
        (f"postgresql+psycopg://postgres.{REF}:pw@aws-0-x.pooler.supabase.com:5432/other", "database name"),
        ("sqlite:///./birge.db", "PostgreSQL"),
        ("postgresql+psycopg://u:pw@dpg-abc.oregon-postgres.render.com:5432/stocksapp", "pooler"),
    ],
)
def test_preflight_identity_accepts_only_the_birge_demo_pooler(url, expected_problem):
    problems = _load_preflight().identity_problems(url, REF)
    if expected_problem is None:
        assert problems == []
    else:
        assert any(expected_problem in p for p in problems), problems
    assert not any("pw" in p for p in problems), "messages must never echo the URL or password"


@pytest.mark.skipif(importlib.util.find_spec("psycopg") is None, reason="psycopg not installed in this environment")
def test_psycopg_comes_from_the_active_environment_not_a_user_site():
    import psycopg

    assert Path(psycopg.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())


def test_setup_script_installs_driver_into_the_venv_only_and_uses_the_safe_runner():
    text = (SCRIPTS / "supabase-demo-setup.ps1").read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    assert "--require-virtualenv" in code and "--isolated" in code
    assert "native-run.ps1" in code and "Invoke-Native" in code
    assert "2>&1" not in code, "stderr must go through Invoke-Native, not PowerShell redirection"
    assert '"--reset"' not in code, "the setup must never reset a database"
    assert "exit " not in code, "use return so a check-only run does not close the caller's shell"


@needs_ps
def test_setup_script_parses_cleanly_in_windows_powershell():
    cmd = (
        "$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile("
        f"'{SCRIPTS / 'supabase-demo-setup.ps1'}',[ref]$null,[ref]$e);"
        f"[void][System.Management.Automation.Language.Parser]::ParseFile('{SCRIPTS / 'native-run.ps1'}',[ref]$null,[ref]$e);"
        "if($e){$e|Out-String;exit 1}"
    )
    r = subprocess.run([POWERSHELL, "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr


def _run_ps(tmp_path, body: str) -> subprocess.CompletedProcess:
    script = tmp_path / "t.ps1"
    script.write_text(
        f'$ErrorActionPreference = "Stop"\n. "{SCRIPTS / "native-run.ps1"}"\n$py = "{sys.executable}"\n{body}\n', encoding="utf-8"
    )
    return subprocess.run(
        [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
        capture_output=True,
        text=True,
        timeout=120,
    )


@needs_ps
def test_stderr_output_is_shown_and_is_not_treated_as_failure(tmp_path):
    """Regression: PowerShell 5.1 turned normal stderr lines (alembic, pip) into NativeCommandError."""
    r = _run_ps(
        tmp_path,
        "$c = Invoke-Native $py @('-c','import sys; sys.stderr.write(\"INFO progress on stderr\\n\"); print(\"hello\")') (Get-Location).Path\n"
        'Write-Output "EXIT=$c"',
    )
    out = r.stdout + r.stderr
    assert "EXIT=0" in out, out
    assert "hello" in out and "INFO progress on stderr" in out
    assert "NativeCommandError" not in out and "RemoteException" not in out


@needs_ps
def test_a_failing_command_reports_its_exit_code_and_shows_its_error(tmp_path):
    r = _run_ps(
        tmp_path,
        "$c = Invoke-Native $py @('-c','import sys; sys.stderr.write(\"real failure text\\n\"); sys.exit(3)') (Get-Location).Path\n"
        'Write-Output "EXIT=$c"',
    )
    out = r.stdout + r.stderr
    assert "EXIT=3" in out, out
    assert "real failure text" in out
    assert "NativeCommandError" not in out


@needs_ps
def test_secrets_are_scrubbed_from_stdout_and_stderr(tmp_path):
    r = _run_ps(
        tmp_path,
        "$pw = 'p@ss/word#1'\n"
        "$c = Invoke-Native $py @('-c','import sys; print(sys.argv[1]); sys.stderr.write(sys.argv[2])', $pw, [Uri]::EscapeDataString($pw)) (Get-Location).Path @($pw)\n"
        'Write-Output "EXIT=$c"',
    )
    out = r.stdout + r.stderr
    assert "EXIT=0" in out and "***" in out, out
    assert "p@ss/word#1" not in out and "p%40ss%2Fword%231" not in out


@needs_ps
def test_arguments_with_spaces_and_quotes_arrive_intact(tmp_path):
    r = _run_ps(
        tmp_path,
        "$c = Invoke-Native $py @('-c','import sys; print(sys.argv[1] + \"|\" + sys.argv[2])', 'say \"hi\" there', 'two words') (Get-Location).Path\n"
        'Write-Output "EXIT=$c"',
    )
    out = r.stdout + r.stderr
    assert 'say "hi" there|two words' in out and "EXIT=0" in out, out
