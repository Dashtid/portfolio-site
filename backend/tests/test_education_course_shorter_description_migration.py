"""Tests for the dfbdcf635949 education migration.

The migration sets the description of the 2026 course from
Företagsuniversitetet to a three-line text while it holds the text
77301c909189 inserts, and downgrade puts that text back while the row holds
the three-line one. These run the real upgrade() and downgrade() against sync
in-memory SQLite tables built from the Education model, starting from the rows
the upgrades of 77301c909189 and 6672340fd89e leave, and run the Alembic chain
on a SQLite file from 0c6c75e2c56f to this revision and back. The comparison
with seed_data.py is in test_education_course_row_and_order_migration.py.
"""

import importlib.util
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations

from alembic import command  # type: ignore[attr-defined, unused-ignore]
from app.database import Base
from app.models.education import Education

_BACKEND = Path(__file__).resolve().parents[1]
_VERSIONS = _BACKEND / "alembic" / "versions"


def _load(filename: str, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, _VERSIONS / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_migration = _load(
    "dfbdcf635949_education_course_shorter_description.py", "education_course_description"
)
# The two revisions before: 77301c909189 inserts the course with the six-line
# description, and 6672340fd89e clears its field_of_study.
_inserting = _load("77301c909189_education_course_row_and_order.py", "education_course_row")
_previous = _load("6672340fd89e_education_course_field_of_study.py", "education_course_field")

# The model's table, which the chain leaves unchanged at 0c6c75e2c56f.
_EDUCATION = Base.metadata.tables[Education.__tablename__]

_SCHOOL = "Företagsuniversitetet"
_COURSE = "Management and Coordination of Information and Cyber Security (Course)"
_OLD = _inserting._ROW["description"]
_NEW = (
    "Sixteen-week YH course at half pace (40 YH credits) in two parts: Governance, Risk & "
    "Compliance (ISO 27000 series, NIST and CIS Controls, risk analysis, supply-chain "
    "security) and Cybersecurity (cyber kill chain, CVSS, threat hunting, IT forensics)."
)
_EDITED = "Edited in /admin."


def _deployed_rows() -> list[dict[str, Any]]:
    """Two of the rows 0c6c75e2c56f leaves: the 2024 course at 3, the certification at 4."""
    return [
        {
            "id": 1,
            "institution": _SCHOOL,
            "degree": "Cybersecurity Fundamentals (Course)",
            "description": "Eight-week YH course covering the threat landscape.",
            "is_certification": False,
            "order_index": 3,
        },
        {
            "id": 2,
            "institution": "CompTIA",
            "degree": "Security+",
            "description": "Industry-standard certification.",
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


def _after_previous() -> sa.engine.Engine:
    """The deployed rows after the upgrades of 77301c909189 and 6672340fd89e."""
    engine = _make_db(_deployed_rows())
    _run(engine, migration=_inserting)
    _run(engine, migration=_previous)
    return engine


def _rows(engine: sa.engine.Engine) -> list[dict[str, Any]]:
    """Every row, with every column, by id."""
    with engine.connect() as conn:
        query = sa.select(_EDUCATION).order_by(_EDUCATION.c.id)
        return [dict(row) for row in conn.execute(query).mappings()]


def _course(rows: Sequence[dict[str, Any]]) -> dict[str, Any]:
    [course] = [row for row in rows if row["degree"] == _COURSE]
    return course


def _set_description(engine: sa.engine.Engine, value: str | None) -> None:
    with engine.begin() as conn:
        conn.execute(
            _EDUCATION.update().where(_EDUCATION.c.degree == _COURSE).values(description=value)
        )


def test_upgrade_replaces_the_inserted_description_with_the_three_line_one():
    assert _migration._OLD == _OLD
    assert _migration._NEW == _NEW


class TestUpgrade:
    def test_only_the_course_description_changes(self):
        engine = _after_previous()
        before = _rows(engine)
        assert _course(before)["description"] == _OLD
        _run(engine)

        _course(before)["description"] = _NEW
        assert _rows(engine) == before

    @pytest.mark.parametrize(
        "edited",
        [_EDITED, _OLD + " ", _OLD.removesuffix("."), None],
        ids=["edited", "trailing-space", "no-full-stop", "cleared"],
    )
    def test_a_description_edited_in_admin_stays(self, edited: str | None):
        engine = _after_previous()
        _set_description(engine, edited)
        _run(engine)
        assert _course(_rows(engine))["description"] == edited

    def test_rerun_changes_nothing(self):
        engine = _after_previous()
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
        engine = _after_previous()
        before = _rows(engine)
        _run(engine)
        _run(engine, "downgrade")
        assert _rows(engine) == before

    def test_downgrade_keeps_a_description_set_after_the_upgrade(self):
        engine = _after_previous()
        _run(engine)
        _set_description(engine, _EDITED)
        _run(engine, "downgrade")
        assert _course(_rows(engine))["description"] == _EDITED

    def test_downgrade_rerun_changes_nothing(self):
        engine = _after_previous()
        _run(engine)
        _run(engine, "downgrade")
        first = _rows(engine)
        _run(engine, "downgrade")
        assert _rows(engine) == first

    def test_downgrade_on_an_empty_table_changes_nothing(self):
        engine = _make_db()
        _run(engine, "downgrade")
        assert _rows(engine) == []


@pytest.mark.parametrize("step", ["upgrade", "downgrade"])
@pytest.mark.parametrize(
    ("institution", "degree"), [(_SCHOOL, "Another Course"), ("Another School", _COURSE)]
)
def test_a_row_with_another_institution_or_degree_is_left_alone(
    step: str, institution: str, degree: str
):
    rows = [
        {"id": 1, "institution": institution, "degree": degree, "description": _OLD},
        {"id": 2, "institution": institution, "degree": degree, "description": _NEW},
    ]
    engine = _make_db(rows)
    before = _rows(engine)
    _run(engine, step)
    assert _rows(engine) == before


class TestChain:
    @staticmethod
    def _config() -> Config:
        # No ini file: env.py then skips logging.config.fileConfig, which would
        # replace the root logger's handlers and level for every test after it.
        config = Config()
        config.set_main_option("script_location", str(_BACKEND / "alembic"))
        return config

    def test_revision_follows_6672340fd89e(self):
        assert _migration.revision == "dfbdcf635949"
        assert _migration.down_revision == "6672340fd89e"

    def test_the_chain_shortens_the_description_and_downgrades_to_0c6c75e2c56f(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """Downgrading to 0c6c75e2c56f removes the course: this revision's downgrade puts the
        six-line description back, 6672340fd89e's the field of study, and 77301c909189's
        deletes the row only while every column is as inserted."""
        db_path = tmp_path / "chain.db"
        monkeypatch.setenv("ALEMBIC_DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
        config = self._config()
        command.upgrade(config, "0c6c75e2c56f")

        engine = sa.create_engine(f"sqlite:///{db_path}")
        try:
            with engine.begin() as conn:
                conn.execute(_EDUCATION.insert(), _deployed_rows())
            before = _rows(engine)

            command.upgrade(config, "dfbdcf635949")
            upgraded = _rows(engine)
            assert _course(upgraded)["description"] == _NEW
            assert _course(upgraded)["field_of_study"] is None

            command.downgrade(config, "0c6c75e2c56f")
            assert _rows(engine) == before

            command.upgrade(config, "dfbdcf635949")
            assert _rows(engine) == upgraded
        finally:
            engine.dispose()
