"""python -m scripts.migrate, the release command, in a child process on a SQLite file.

alembic/env.py loads alembic.ini's logging configuration while the stamp and
upgrade commands run. Here that happens only in the child processes, never in
the pytest process, where it would reconfigure logging for the tests after it.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

_BACKEND = Path(__file__).resolve().parents[1]


def _release(database: Path) -> tuple[list[tuple[str, str]], str]:
    """Run the release command on database; return its (logger, message) pairs and stderr."""
    env = {**os.environ, "DATABASE_URL": f"sqlite+aiosqlite:///{database.as_posix()}"}
    env.pop("ALEMBIC_DATABASE_URL", None)
    proc = subprocess.run(
        [sys.executable, "-m", "scripts.migrate"],
        cwd=_BACKEND,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-4000:]
    records = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
    return [(record["logger"], record["message"]) for record in records], proc.stderr


def test_the_release_command_still_logs_after_alembic_configures_logging(tmp_path: Path):
    database = tmp_path / "release.db"

    fresh, fresh_stderr = _release(database)
    upgrade, upgrade_stderr = _release(database)

    # alembic's INFO lines reach stderr only through the handler alembic.ini
    # configures, so env.py's fileConfig ran in both processes.
    assert "[alembic.runtime.migration] Running stamp_revision" in fresh_stderr
    assert "[alembic.runtime.migration] Context impl SQLiteImpl." in upgrade_stderr
    assert ("__main__", "Stamped fresh database at head") in fresh
    assert ("__main__", "Seeded fresh database with initial content") in fresh
    assert ("__main__", "Existing Alembic-managed database: upgrading to head") in upgrade
    assert ("__main__", "Upgraded database to head") in upgrade
