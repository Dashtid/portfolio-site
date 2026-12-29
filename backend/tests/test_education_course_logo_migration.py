"""Tests for the 8f0d34de3aac education migration.

The migration gives the 2026 course from Företagsuniversitetet its school's
logo while the row has none, and downgrade takes that logo away again. These
run the real upgrade() and downgrade() against a sync in-memory SQLite table
built from the Education model, and run the Alembic chain on a SQLite file
from 0c6c75e2c56f, the revision before the course's row, to this revision and
back.
"""

import importlib.util
from collections.abc import Sequence
from pathlib import Path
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
_ROOT = _BACKEND.parent

_spec = importlib.util.spec_from_file_location(
    "education_course_logo",
    _BACKEND / "alembic" / "versions" / "8f0d34de3aac_education_course_logo.py",
)
assert _spec and _spec.loader
_migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_migration)

# The model's table, which the chain leaves unchanged at 0c6c75e2c56f.
_EDUCATION = Base.metadata.tables[Education.__tablename__]

_SCHOOL = "Företagsuniversitetet"
_COURSE = "Management and Coordination of Information and Cyber Security (Course)"
_LOGO = "/images/foretagsuniversitet.png"
_EDITED = "/images/set-in-admin.png"


def _row(row_id: int, institution: str, degree: str, logo_url: str | None) -> dict[str, Any]:
    return {"id": row_id, "institution": institution, "degree": degree, "logo_url": logo_url}


def _make_db(rows: Sequence[dict[str, Any]] = ()) -> sa.engine.Engine:
    engine = sa.create_engine("sqlite://")
    _EDUCATION.create(engine)
    if rows:
        with engine.begin() as conn:
            conn.execute(_EDUCATION.insert(), rows)
    return engine


def _run(engine: sa.engine.Engine, step: str) -> None:
    with engine.begin() as conn, Operations.context(MigrationContext.configure(conn)):
        getattr(_migration, step)()


def _logos(engine: sa.engine.Engine) -> list[str | None]:
    """Every row's logo_url, by id."""
    with engine.connect() as conn:
        return list(conn.scalars(sa.select(_EDUCATION.c.logo_url).order_by(_EDUCATION.c.id)))


# A step run on the course's row: the logo before it and the logo after it.
@pytest.mark.parametrize(
    ("step", "before", "after"),
    [
        ("upgrade", None, _LOGO),
        ("upgrade", _LOGO, _LOGO),
        ("upgrade", _EDITED, _EDITED),
        ("downgrade", _LOGO, None),
        ("downgrade", None, None),
        ("downgrade", _EDITED, _EDITED),
    ],
)
def test_the_course_logo(step: str, before: str | None, after: str | None):
    engine = _make_db([_row(1, _SCHOOL, _COURSE, before)])
    _run(engine, step)
    assert _logos(engine) == [after]


@pytest.mark.parametrize("step", ["upgrade", "downgrade"])
def test_every_other_row_is_left_alone(step: str):
    logos = [None, _LOGO, None, _LOGO]
    engine = _make_db(
        [
            _row(1, _SCHOOL, "Another Course", logos[0]),
            _row(2, _SCHOOL, "Another Course", logos[1]),
            _row(3, "Another School", _COURSE, logos[2]),
            _row(4, "Another School", _COURSE, logos[3]),
        ]
    )
    _run(engine, step)
    assert _logos(engine) == logos


@pytest.mark.parametrize("step", ["upgrade", "downgrade"])
def test_an_empty_table_stays_empty(step: str):
    engine = _make_db()
    _run(engine, step)
    assert _logos(engine) == []


def test_the_site_serves_the_logo():
    assert (_ROOT / "frontend" / "public" / _LOGO.lstrip("/")).is_file()


def test_the_chain_sets_the_logo_and_downgrades_to_0c6c75e2c56f(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Downgrading to 0c6c75e2c56f removes the course: this revision's downgrade takes its logo
    away, and 77301c909189's deletes the row only while it has none."""
    db_path = tmp_path / "chain.db"
    monkeypatch.setenv("ALEMBIC_DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    # No ini file: env.py then skips logging.config.fileConfig, which would
    # replace the root logger's handlers and level for every test after it.
    config = Config()
    config.set_main_option("script_location", str(_BACKEND / "alembic"))
    command.upgrade(config, "0c6c75e2c56f")

    engine = sa.create_engine(f"sqlite:///{db_path}")
    try:
        with engine.begin() as conn:
            conn.execute(
                _EDUCATION.insert(),
                [_row(1, _SCHOOL, "Cybersecurity Fundamentals (Course)", _LOGO)],
            )

        command.upgrade(config, "9919bef2d2d8")
        assert _logos(engine) == [_LOGO, None]

        command.upgrade(config, "8f0d34de3aac")
        assert _logos(engine) == [_LOGO, _LOGO]

        command.downgrade(config, "0c6c75e2c56f")
        assert _logos(engine) == [_LOGO]
    finally:
        engine.dispose()
