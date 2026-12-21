"""Tests for the 77301c909189 education migration.

The migration inserts the 2026 course row at order_index 3, unless a row with
its institution and degree exists, and moves the 2024 course from the same
school from order_index 3 to 5 while it is at 3; an empty table is left alone.
Downgrade deletes the row while it is as inserted and moves the 2024 course
back to 3 while it is at 5 and no row holds 3. These run the real upgrade() and
downgrade() against sync in-memory SQLite tables built from the Education
model, compare the rows this revision, 6672340fd89e (which clears the course's
field_of_study) and dfbdcf635949 (which shortens its description) leave with
what seed_education writes to an empty table, and run the Alembic chain on a
SQLite file from the previous head to this revision, down one step and up
again.
"""

import importlib.util
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import StaticPool

from alembic import command  # type: ignore[attr-defined, unused-ignore]
from app.database import Base
from app.models.education import Education
from app.seed_data import seed_education

_BACKEND = Path(__file__).resolve().parents[1]
_VERSIONS = _BACKEND / "alembic" / "versions"


def _load(filename: str, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, _VERSIONS / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_migration = _load(
    "77301c909189_education_course_row_and_order.py", "education_course_row_migration"
)
# The next revisions: 6672340fd89e clears the course's field_of_study, and
# dfbdcf635949 shortens its description. seed_data.py carries the rows as the
# three revisions leave them.
_next = _load("6672340fd89e_education_course_field_of_study.py", "education_course_field_migration")
_shorter = _load(
    "dfbdcf635949_education_course_shorter_description.py", "education_course_description_migration"
)

# The model's table, which the chain leaves unchanged at the previous head.
_EDUCATION = Base.metadata.tables[Education.__tablename__]

_KTH = "KTH Royal Institute of Technology"
_LUND = "Lund University"
_SCHOOL = "Företagsuniversitetet"
_COURSE_2024 = "Cybersecurity Fundamentals (Course)"
_COURSE_2026 = "Management and Coordination of Information and Cyber Security (Course)"
_CERTIFICATE_URL = (
    "https://foretagsuniversitetet-yh.trueoriginal.com/"
    "utbildningsbevis-226768-datacourse-select-title-4437/?lang=en"
)

# (institution, degree, order_index) of the rows the previous revision leaves.
_ORDER_BEFORE = [
    (_KTH, "Master of Science", 1),
    (_LUND, "Bachelor of Science", 2),
    (_SCHOOL, _COURSE_2024, 3),
    ("CompTIA", "Security+", 4),
]

# The same rows after the upgrade.
_ORDER_AFTER = [
    (_KTH, "Master of Science", 1),
    (_LUND, "Bachelor of Science", 2),
    (_SCHOOL, _COURSE_2026, 3),
    ("CompTIA", "Security+", 4),
    (_SCHOOL, _COURSE_2024, 5),
]


def _deployed_rows() -> list[dict[str, Any]]:
    """The four rows the previous revision leaves, with seed_data.py's dates and flags."""
    return [
        {
            "id": 1,
            "institution": _KTH,
            "degree": "Master of Science",
            "start_date": date(2018, 8, 1),
            "end_date": date(2021, 6, 30),
            "location": "Stockholm, Sweden",
            "is_certification": False,
            "order_index": 1,
        },
        {
            "id": 2,
            "institution": _LUND,
            "degree": "Bachelor of Science",
            "start_date": date(2015, 8, 1),
            "end_date": date(2018, 6, 30),
            "location": "Lund, Sweden",
            "is_certification": False,
            "order_index": 2,
        },
        {
            "id": 3,
            "institution": _SCHOOL,
            "degree": _COURSE_2024,
            "start_date": date(2024, 10, 1),
            "end_date": date(2024, 12, 31),
            "location": "Stockholm, Sweden",
            "is_certification": False,
            "order_index": 3,
        },
        {
            "id": 4,
            "institution": "CompTIA",
            "degree": "Security+",
            "start_date": date(2026, 1, 4),
            "end_date": date(2029, 1, 4),
            "location": "Online",
            "is_certification": True,
            "order_index": 4,
        },
    ]


def _make_db(rows: Sequence[dict[str, Any]] = ()) -> sa.engine.Engine:
    engine = sa.create_engine("sqlite://")
    _EDUCATION.create(engine)
    with engine.begin() as conn:
        # One INSERT per row: the rows need not name the same columns.
        for row in rows:
            conn.execute(_EDUCATION.insert().values(**row))
    return engine


def _run(
    engine: sa.engine.Engine, step: str = "upgrade", migration: ModuleType = _migration
) -> None:
    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            getattr(migration, step)()


def _rows(engine: sa.engine.Engine) -> list[dict[str, Any]]:
    """Every row, with every column, by id."""
    with engine.connect() as conn:
        query = sa.select(_EDUCATION).order_by(_EDUCATION.c.id)
        return [dict(row) for row in conn.execute(query).mappings()]


def _with_degree(engine: sa.engine.Engine, degree: str) -> list[dict[str, Any]]:
    return [row for row in _rows(engine) if row["degree"] == degree]


def _order_of(rows: Sequence[dict[str, Any]]) -> list[tuple[str, str, int]]:
    """(institution, degree, order_index) of each row, by order_index."""
    by_order = sorted(rows, key=lambda row: row["order_index"])
    return [(row["institution"], row["degree"], row["order_index"]) for row in by_order]


def _order(engine: sa.engine.Engine) -> list[tuple[str, str, int]]:
    return _order_of(_rows(engine))


def _set(engine: sa.engine.Engine, degree: str, **values: Any) -> None:
    with engine.begin() as conn:
        conn.execute(_EDUCATION.update().where(_EDUCATION.c.degree == degree).values(**values))


class TestUpgrade:
    def test_the_2026_course_sits_between_the_degrees_and_the_certification(self):
        engine = _make_db(_deployed_rows())
        _run(engine)
        assert _order(engine) == _ORDER_AFTER

    def test_the_inserted_row_is_the_2026_course(self):
        engine = _make_db(_deployed_rows())
        _run(engine)

        [row] = _with_degree(engine, _COURSE_2026)
        assert row["institution"] == _SCHOOL
        assert row["field_of_study"] == "Information and Cyber Security"
        assert (row["start_date"], row["end_date"]) == (date(2026, 8, 31), date(2026, 12, 18))
        assert row["location"] == "Stockholm, Sweden"
        assert row["description"].startswith("Sixteen-week YH course at half pace")
        # A course, never a certification: the CV export lists it under education.
        assert row["is_certification"] is False
        assert row["certificate_url"] == _CERTIFICATE_URL
        assert row["order_index"] == 3
        assert row["logo_url"] is None
        assert row["certificate_number"] is None
        assert {column: row[column] for column in _migration._ROW} == _migration._ROW

    def test_only_the_order_index_of_the_2024_course_changes(self):
        engine = _make_db(_deployed_rows())
        before = _rows(engine)
        _run(engine)

        before[2]["order_index"] = 5
        assert [row for row in _rows(engine) if row["degree"] != _COURSE_2026] == before

    def test_a_row_with_the_same_institution_and_degree_is_not_inserted_again(self):
        rows = _deployed_rows()
        rows.append(
            {
                "id": 5,
                "institution": _SCHOOL,
                "degree": _COURSE_2026,
                "description": "Added in /admin.",
                "order_index": 0,
            }
        )
        engine = _make_db(rows)
        _run(engine)

        [row] = _with_degree(engine, _COURSE_2026)
        assert (row["id"], row["description"], row["order_index"]) == (5, "Added in /admin.", 0)
        # The 2024 course still moves below the certification.
        assert _with_degree(engine, _COURSE_2024)[0]["order_index"] == 5

    def test_a_2024_course_moved_in_admin_stays_where_it_is(self):
        rows = _deployed_rows()
        rows[2]["order_index"] = 7
        engine = _make_db(rows)
        _run(engine)

        assert _with_degree(engine, _COURSE_2024)[0]["order_index"] == 7
        assert _with_degree(engine, _COURSE_2026)[0]["order_index"] == 3

    def test_rerun_changes_nothing(self):
        engine = _make_db(_deployed_rows())
        _run(engine)
        first = _rows(engine)
        _run(engine)
        assert _rows(engine) == first

    def test_an_empty_table_stays_empty(self):
        engine = _make_db()
        _run(engine)
        assert _rows(engine) == []


class TestDowngrade:
    def test_downgrade_restores_the_rows_the_previous_revision_left(self):
        engine = _make_db(_deployed_rows())
        before = _rows(engine)
        _run(engine)
        _run(engine, "downgrade")
        assert _rows(engine) == before

    @pytest.mark.parametrize(
        ("column", "value", "order_2024"),
        [
            ("description", "Edited in /admin.", 5),
            ("order_index", 6, 3),
            ("logo_url", "https://example.com/logo.png", 5),
        ],
    )
    def test_downgrade_keeps_a_row_edited_after_the_upgrade(
        self, column: str, value: Any, order_2024: int
    ):
        engine = _make_db(_deployed_rows())
        _run(engine)
        _set(engine, _COURSE_2026, **{column: value})
        _run(engine, "downgrade")

        [row] = _with_degree(engine, _COURSE_2026)
        assert row[column] == value
        # The 2024 course moves back to 3 only when the kept row has left it:
        # the CV export orders by order_index alone, so no two rows may share one.
        assert _with_degree(engine, _COURSE_2024)[0]["order_index"] == order_2024
        orders = [entry["order_index"] for entry in _rows(engine)]
        assert len(orders) == len(set(orders))

    def test_downgrade_leaves_the_2024_course_at_5_while_another_row_holds_3(self):
        engine = _make_db(_deployed_rows())
        _run(engine)
        _set(engine, "Security+", order_index=3)
        _run(engine, "downgrade")

        assert _with_degree(engine, _COURSE_2026) == []
        assert _with_degree(engine, _COURSE_2024)[0]["order_index"] == 5

    def test_downgrade_leaves_a_2024_course_moved_after_the_upgrade(self):
        engine = _make_db(_deployed_rows())
        _run(engine)
        _set(engine, _COURSE_2024, order_index=8)
        _run(engine, "downgrade")

        assert _with_degree(engine, _COURSE_2026) == []
        assert _with_degree(engine, _COURSE_2024)[0]["order_index"] == 8

    def test_downgrade_on_an_empty_table_changes_nothing(self):
        engine = _make_db()
        _run(engine, "downgrade")
        assert _rows(engine) == []


async def _seeded_rows() -> list[dict[str, Any]]:
    """The education rows seed_education writes to an empty table, by id."""
    engine = create_async_engine("sqlite+aiosqlite://", poolclass=StaticPool)
    try:
        async with engine.begin() as conn:
            await conn.run_sync(_EDUCATION.create)
        async with AsyncSession(engine) as session:
            await seed_education(session)
            query = sa.select(_EDUCATION).order_by(_EDUCATION.c.id)
            return [dict(row) for row in (await session.execute(query)).mappings()]
    finally:
        await engine.dispose()


class TestSeed:
    @pytest.mark.asyncio
    async def test_a_seeded_table_holds_the_upgraded_rows_and_order(self):
        """A fresh database (seed_data.py) and one upgraded through this revision,
        6672340fd89e and dfbdcf635949 end up with the same rows."""
        seeded = await _seeded_rows()
        engine = _make_db(_deployed_rows())
        _run(engine)
        _run(engine, migration=_next)
        _run(engine, migration=_shorter)

        assert _order_of(seeded) == _order(engine) == _ORDER_AFTER
        [course] = [row for row in seeded if row["degree"] == _COURSE_2026]
        # _ROW without the field_of_study that 6672340fd89e clears, and with the
        # description dfbdcf635949 writes.
        assert {column: course[column] for column in _migration._ROW} == {
            **_migration._ROW,
            "field_of_study": None,
            "description": _shorter._NEW,
        }
        assert course["logo_url"] is None
        assert course["certificate_number"] is None
        # The database upgraded through the three revisions holds the same course row, id aside.
        [upgraded] = _with_degree(engine, _COURSE_2026)
        assert {**upgraded, "id": None} == {**course, "id": None}

    @pytest.mark.asyncio
    async def test_downgrading_a_seeded_table_leaves_the_previous_four_rows(self):
        engine = _make_db(await _seeded_rows())
        _run(engine, "downgrade", migration=_shorter)
        _run(engine, "downgrade", migration=_next)
        _run(engine, "downgrade")
        assert _order(engine) == _ORDER_BEFORE


class TestChain:
    @staticmethod
    def _config() -> Config:
        # No ini file: env.py then skips logging.config.fileConfig, which would
        # replace the root logger's handlers and level for every test after it.
        config = Config()
        config.set_main_option("script_location", str(_BACKEND / "alembic"))
        return config

    def test_revision_follows_the_single_previous_head(self):
        assert _migration.revision == "77301c909189"
        assert _migration.down_revision == "0c6c75e2c56f"

    def test_the_chain_upgrades_rows_from_the_previous_head_and_back(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        db_path = tmp_path / "chain.db"
        monkeypatch.setenv("ALEMBIC_DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
        config = self._config()
        command.upgrade(config, "0c6c75e2c56f")

        engine = sa.create_engine(f"sqlite:///{db_path}")
        try:
            with engine.begin() as conn:
                conn.execute(_EDUCATION.insert(), _deployed_rows())

            command.upgrade(config, "77301c909189")
            assert _order(engine) == _ORDER_AFTER

            command.downgrade(config, "0c6c75e2c56f")
            assert _order(engine) == _ORDER_BEFORE

            command.upgrade(config, "77301c909189")
            assert _order(engine) == _ORDER_AFTER
        finally:
            engine.dispose()
