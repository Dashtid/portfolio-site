"""
D3-BE-04: the migration chain must produce exactly the model schema.

Production's schema is owned by Alembic (fly.toml release_command);
create_all no longer runs there. That means any model edit that ships
without a migration would silently never reach prod — SELECTs naming the
new column would 500 while every test (running on create_all) stayed
green. This test closes that gap: upgrade an EMPTY database to head,
then autogenerate-compare it against Base.metadata and demand zero diffs.

Runs on SQLite. Type rendering differs between dialects, so the compare
uses Alembic's default type comparison (which normalises the common
cases); if a future diff is provably dialect noise rather than real
drift, filter it explicitly here with a comment — do not loosen the
assertion wholesale.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine

# Import every model so Base.metadata is fully populated.
import app.models  # noqa: F401
from app.database import Base

_BACKEND_DIR = Path(__file__).resolve().parent.parent


@pytest.fixture
def empty_db_at_head(tmp_path):
    """Yield a sync SQLAlchemy engine for an empty DB migrated to head.

    The upgrade runs the alembic CLI with alembic.ini in a child process, so
    env.py's logging.config.fileConfig configures that process; run here, it
    would disable the app's loggers for every test that runs after this one.
    """
    db_path = tmp_path / "drift-check.db"
    # env.py honours ALEMBIC_DATABASE_URL over the settings singleton.
    env = {**os.environ, "ALEMBIC_DATABASE_URL": f"sqlite+aiosqlite:///{db_path}"}
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(_BACKEND_DIR / "alembic.ini"),
            "upgrade",
            "head",
        ],
        cwd=_BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr[-4000:]

    engine = create_engine(f"sqlite:///{db_path}")
    yield engine
    engine.dispose()


def test_upgrade_from_empty_matches_models(empty_db_at_head):
    with empty_db_at_head.connect() as connection:
        context = MigrationContext.configure(connection)
        diffs = compare_metadata(context, Base.metadata)

    assert diffs == [], (
        "Migration chain and models disagree — a model was edited without "
        f"a migration (or vice versa). Autogenerate diff:\n{diffs}"
    )


def test_head_has_no_page_views_client_columns_or_oauth_states_client_ip(empty_db_at_head):
    """page_views has no city, ip_address or user_agent at head, and oauth_states no client_ip."""
    from sqlalchemy import inspect

    inspector = inspect(empty_db_at_head)
    page_views = {col["name"] for col in inspector.get_columns("page_views")}
    oauth_states = {col["name"] for col in inspector.get_columns("oauth_states")}
    assert page_views == {"id", "page_path", "referrer", "country", "session_id", "created_at"}
    assert oauth_states == {"state", "expires_at", "created_at"}
