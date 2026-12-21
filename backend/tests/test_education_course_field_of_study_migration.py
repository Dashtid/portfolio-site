"""Tests for the 6672340fd89e education migration.

The migration sets field_of_study to NULL on the 2026 course from
Företagsuniversitetet while it holds the value 77301c909189 inserts, and
downgrade puts that value back while the field is NULL. These run the real
upgrade() and downgrade() against sync in-memory SQLite tables built from the
Education model, starting from the rows 77301c909189's upgrade leaves, and run
the Alembic chain on a SQLite file from 0c6c75e2c56f to this revision and
back. The comparison with seed_data.py is in
test_education_course_row_and_order_migration.py.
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


_migration = _load("6672340fd89e_education_course_field_of_study.py", "education_course_field")
# The revision before, which inserts the course with its field_of_study.
_previous = _load("77301c909189_education_course_row_and_order.py", "education_course_row")

# The model's table, which the chain leaves unchanged at 0c6c75e2c56f.
_EDUCATION = Base.metadata.tables[Education.__tablename__]

_SCHOOL = "Företagsuniversitetet"
_COURSE = "Management and Coordination of Information and Cyber Security (Course)"
_FIELD = "Information and Cyber Security"
_EDITED = "Edited in /admin."


def _deployed_rows() -> list[dict[str, Any]]:
    """Two of the rows 0c6c75e2c56f leaves: the 2024 course at 3, the certification at 4."""
    return [
        {
            "id": 1,
            "institution": _SCHOOL,
            "degree": "Cybersecurity Fundamentals (Course)",
            "field_of_study": "Information Security",
            "is_certification": False,
            "order_index": 3,
        },
        {
            "id": 2,
            "institution": "CompTIA",
            "degree": "Security+",
            "field_of_study": "Cybersecurity",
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
    """The deployed rows after 77301c909189's upgrade, which inserts the course."""
    engine = _make_db(_deployed_rows())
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


def _set_field(engine: sa.engine.Engine, value: str) -> None:
    with engine.begin() as conn:
        conn.execute(
            _EDUCATION.update().where(_EDUCATION.c.degree == _COURSE).values(field_of_study=value)
        )


class TestUpgrade:
    def test_only_the_course_field_of_study_becomes_null(self):
        engine = _after_previous()
        before = _rows(engine)
        assert _course(before)["field_of_study"] == _FIELD
        _run(engine)

        _course(before)["field_of_study"] = None
        assert _rows(engine) == before

    def test_a_field_edited_in_admin_stays(self):
        engine = _after_previous()
        _set_field(engine, _EDITED)
        _run(engine)
        assert _course(_rows(engine))["field_of_study"] == _EDITED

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

    def test_downgrade_keeps_a_field_set_after_the_upgrade(self):
        engine = _after_previous()
        _run(engine)
        _set_field(engine, _EDITED)
        _run(engine, "downgrade")
        assert _course(_rows(engine))["field_of_study"] == _EDITED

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
        {"id": 1, "institution": institution, "degree": degree, "field_of_study": _FIELD},
        {"id": 2, "institution": institution, "degree": degree, "field_of_study": None},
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

    def test_revision_follows_77301c909189(self):
        assert _migration.revision == "6672340fd89e"
        assert _migration.down_revision == "77301c909189"

    def test_the_chain_clears_the_field_and_downgrades_to_0c6c75e2c56f(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """Downgrading to 0c6c75e2c56f removes the course: this revision's downgrade puts its
        field back, and 77301c909189's deletes the row only while every column is as inserted."""
        db_path = tmp_path / "chain.db"
        monkeypatch.setenv("ALEMBIC_DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
        config = self._config()
        command.upgrade(config, "0c6c75e2c56f")

        engine = sa.create_engine(f"sqlite:///{db_path}")
        try:
            with engine.begin() as conn:
                conn.execute(_EDUCATION.insert(), _deployed_rows())
            before = _rows(engine)

            command.upgrade(config, "6672340fd89e")
            upgraded = _rows(engine)
            assert _course(upgraded)["field_of_study"] is None

            command.downgrade(config, "0c6c75e2c56f")
            assert _rows(engine) == before

            command.upgrade(config, "6672340fd89e")
            assert _rows(engine) == upgraded
        finally:
            engine.dispose()
