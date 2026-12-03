"""scripts/migrate.py, the release command, run on a SQLite file with alembic stubbed.

migrate.Config and migrate.command are replaced, so alembic.ini is never read
and env.py never runs: its logging.config.fileConfig would replace the root
logger's handlers and level for every test after it in this process. The seed
step is replaced too. A file database gets SQLAlchemy's queue pool, so a
connection stays in the pool after use, as an asyncpg connection does in
production.
"""

import asyncio
import sqlite3
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from scripts import migrate

_BACKEND = Path(__file__).resolve().parents[1]


class _RecordingEngine:
    """Passes begin() and dispose() to an AsyncEngine and notes the running loop of each.

    dispose() also notes how many connections the pool holds when it is called.
    """

    def __init__(self, engine: AsyncEngine) -> None:
        self.engine = engine
        self.calls: list[tuple[str, asyncio.AbstractEventLoop]] = []
        self.pooled_at_dispose: list[int] = []

    def begin(self) -> Any:
        self.calls.append(("begin", asyncio.get_running_loop()))
        return self.engine.begin()

    async def dispose(self) -> None:
        self.calls.append(("dispose", asyncio.get_running_loop()))
        self.pooled_at_dispose.append(self.engine.sync_engine.pool.checkedin())  # type: ignore[attr-defined]
        await self.engine.dispose()


class _Config:
    """Takes the place of alembic's Config: keeps the path and the options set on it."""

    def __init__(self, path: str) -> None:
        self.path = path
        self.options: dict[str, str] = {}

    def set_main_option(self, name: str, value: str) -> None:
        self.options[name] = value


@pytest.fixture
def release(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[SimpleNamespace]:
    """migrate.py pointed at tmp_path/release.db, with its alembic and seed steps recorded."""
    recorded = SimpleNamespace(database=tmp_path / "release.db", commands=[], seeds=[])

    def use_database(database: Path) -> _RecordingEngine:
        recorded.engine = _RecordingEngine(
            create_async_engine(f"sqlite+aiosqlite:///{database.as_posix()}")
        )
        monkeypatch.setattr(migrate, "engine", recorded.engine)
        return recorded.engine

    async def seed() -> None:
        pool = recorded.engine.engine.sync_engine.pool
        recorded.seeds.append((asyncio.get_running_loop(), pool.checkedin()))

    def record(name: str) -> Any:
        return lambda config, revision: recorded.commands.append((name, config, revision))

    recorded.use_database = use_database
    use_database(recorded.database)
    monkeypatch.setattr(migrate, "Config", _Config)
    monkeypatch.setattr(
        migrate, "command", SimpleNamespace(stamp=record("stamp"), upgrade=record("upgrade"))
    )
    monkeypatch.setattr("app.seed_data.main", seed)
    yield recorded
    asyncio.run(recorded.engine.engine.dispose())


def _create_tables(database: Path, tables: list[str]) -> None:
    connection = sqlite3.connect(database)
    for table in tables:
        connection.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY)")
    connection.commit()
    connection.close()


class TestReleaseEventLoops:
    """The engine is disposed once, in the event loop that used it."""

    @pytest.mark.parametrize(
        ("tables", "command"),
        [([], "stamp"), (["alembic_version"], "upgrade"), (["page_views"], "upgrade")],
        ids=["fresh", "alembic-managed", "legacy"],
    )
    def test_inspection_and_dispose_share_one_loop(
        self, release: SimpleNamespace, tables: list[str], command: str
    ):
        _create_tables(release.database, tables)

        migrate.main()

        assert [name for name, _ in release.engine.calls] == ["begin", "dispose"]
        (_, used_in), (_, disposed_in) = release.engine.calls
        assert disposed_in is used_in
        assert release.engine.pooled_at_dispose == [1]
        [(name, config, revision)] = release.commands
        assert (name, revision) == (command, "head")
        assert config.path == str(_BACKEND / "alembic.ini")
        assert config.options == {"script_location": str(_BACKEND / "alembic")}

    def test_seed_starts_in_a_new_loop_with_an_empty_pool(self, release: SimpleNamespace):
        migrate.main()

        (_, used_in), _ = release.engine.calls
        [(seeded_in, pooled)] = release.seeds
        assert seeded_in is not used_in
        assert pooled == 0

    def test_failed_inspection_still_disposes_in_its_loop(self, release: SimpleNamespace):
        engine = release.use_database(release.database.parent / "missing" / "release.db")

        with pytest.raises(OperationalError):
            migrate.main()

        assert [name for name, _ in engine.calls] == ["begin", "dispose"]
        (_, used_in), (_, disposed_in) = engine.calls
        assert disposed_in is used_in
        assert engine.pooled_at_dispose == [0]
        assert release.commands == []
        assert release.seeds == []
