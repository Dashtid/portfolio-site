"""
The migration chain must produce exactly the model schema.

Production's schema is owned by Alembic (fly.toml release_command);
create_all no longer runs there. That means any model edit that ships
without a migration would silently never reach prod — SELECTs naming the
new column would 500 while every test (running on create_all) stayed
green. This test closes that gap: upgrade an EMPTY database to head,
then autogenerate-compare it against Base.metadata and demand zero diffs.

Runs on a SQLite file, and on PostgreSQL as well when TEST_DATABASE_URL
names a PostgreSQL server: each case there creates an empty database on
that server, upgrades it and drops it afterwards. Type rendering differs
between dialects, so the compare uses Alembic's default type comparison
(which normalises the common cases); if a future diff is provably dialect
noise rather than real drift, filter it explicitly here with a comment —
do not loosen the assertion wholesale.
"""

import asyncio
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

# Import every model so Base.metadata is fully populated.
import app.models  # noqa: F401
from app.database import Base
from tests.conftest import TEST_DATABASE_URL

_BACKEND_DIR = Path(__file__).resolve().parent.parent

DIALECTS = ["sqlite"]
if TEST_DATABASE_URL.get_backend_name() == "postgresql":
    DIALECTS.append("postgresql")


async def _on(url, fn):
    """fn(sync connection) on a connection to url, through an engine with no pool."""
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            return await connection.run_sync(fn)
    finally:
        await engine.dispose()


async def _on_server(statement: str) -> None:
    """Run statement on the TEST_DATABASE_URL server, outside a transaction."""
    engine = create_async_engine(
        TEST_DATABASE_URL, poolclass=NullPool, isolation_level="AUTOCOMMIT"
    )
    try:
        async with engine.connect() as connection:
            await connection.exec_driver_sql(statement)
    finally:
        await engine.dispose()


@pytest.fixture(params=DIALECTS)
def empty_db_at_head(request, tmp_path):
    """Return the URL of an empty database migrated to head.

    The upgrade runs the alembic CLI with alembic.ini in a child process, so
    env.py's logging.config.fileConfig configures that process; run here, it
    would replace the root logger's handlers and level for every test that
    runs after this one.
    """
    if request.param == "sqlite":
        url = f"sqlite+aiosqlite:///{tmp_path / 'drift-check.db'}"
    else:
        name = f"drift_{uuid.uuid4().hex[:12]}"
        asyncio.run(_on_server(f'CREATE DATABASE "{name}"'))
        request.addfinalizer(
            lambda: asyncio.run(_on_server(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        )
        url = TEST_DATABASE_URL.set(database=name).render_as_string(hide_password=False)
    # env.py honours ALEMBIC_DATABASE_URL over the settings singleton.
    env = {**os.environ, "ALEMBIC_DATABASE_URL": url}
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
    return url


def test_upgrade_from_empty_matches_models(empty_db_at_head):
    diffs = asyncio.run(
        _on(
            empty_db_at_head,
            lambda connection: compare_metadata(
                MigrationContext.configure(connection), Base.metadata
            ),
        )
    )

    assert diffs == [], (
        "Migration chain and models disagree — a model was edited without "
        f"a migration (or vice versa). Autogenerate diff:\n{diffs}"
    )


def test_head_has_no_page_views_client_columns_or_oauth_states_client_ip(empty_db_at_head):
    """page_views has no city, ip_address or user_agent at head, and oauth_states no client_ip."""

    def columns(connection):
        inspector = inspect(connection)
        return (
            {col["name"] for col in inspector.get_columns("page_views")},
            {col["name"] for col in inspector.get_columns("oauth_states")},
        )

    page_views, oauth_states = asyncio.run(_on(empty_db_at_head, columns))
    assert page_views == {"id", "page_path", "referrer", "country", "session_id", "created_at"}
    assert oauth_states == {"state", "expires_at", "created_at"}
