"""Tests for the 9919bef2d2d8 companies migration.

The migration replaces description, detailed_description, responsibilities and
outcomes on any companies row, each only while the column's value has the
SHA-256 digest listed beside the new one. This file does not hold the values
behind the real digests, so a fixture points them at stand-in values, and these
run the real upgrade() and downgrade() against sync in-memory SQLite: the four
columns change together and each on its own, updated_at moves on a changed row
only, edited values, NULL columns and other rows are left alone, a re-run and
an empty table change nothing, and downgrade is a no-op. The Alembic chain runs
on a SQLite file with the real digests, which match no row there. The new
description is compared with seed_data.py.
"""

import hashlib
import importlib.util
import json
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
import sqlalchemy as sa
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.operations import Operations

from alembic import command  # type: ignore[attr-defined, unused-ignore]

_BACKEND = Path(__file__).resolve().parents[1]
_MIGRATION_PATH = (
    _BACKEND / "alembic" / "versions" / "9919bef2d2d8_companies_four_columns_by_digest.py"
)

_spec = importlib.util.spec_from_file_location("companies_four_columns", _MIGRATION_PATH)
assert _spec and _spec.loader
_migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_migration)

# The real digests and new values, read before the fixture below changes the digests.
_REAL_DIGESTS = {name: digest for name, (digest, _new) in _migration._TEXTS.items()}
_NEW = {name: new for name, (_digest, new) in _migration._TEXTS.items()}

_METADATA = sa.MetaData()
_COMPANIES = sa.Table(
    "companies",
    _METADATA,
    sa.Column("id", sa.String, primary_key=True),
    sa.Column("name", sa.String(255), nullable=False),
    sa.Column("description", sa.Text),
    sa.Column("detailed_description", sa.Text),
    sa.Column("responsibilities", sa.JSON),
    sa.Column("outcomes", sa.JSON),
    sa.Column("updated_at", sa.DateTime(timezone=True)),
)

_STAMP = datetime(2026, 7, 20, 19, 55, 27)

# Stand-ins for the four current values.
_OLD: dict[str, Any] = {
    "description": "A stand-in card text — with a dash & an ampersand.",
    "detailed_description": "First stand-in paragraph.\n\n**Second:** stand-in paragraph.",
    "responsibilities": ["Stand-in duty", "Another stand-in duty — åäö"],
    "outcomes": ["Stand-in outcome"],
}
_EMPTY = dict.fromkeys(_OLD)


def _sha256(value: Any) -> str:
    if isinstance(value, list):
        value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


@pytest.fixture(autouse=True)
def _stand_in_digests(monkeypatch: pytest.MonkeyPatch) -> None:
    texts = {name: (_sha256(_OLD[name]), new) for name, new in _NEW.items()}
    monkeypatch.setattr(_migration, "_TEXTS", texts)


def _row(row_id: str, **values: Any) -> dict[str, Any]:
    """A companies row that holds the four stand-ins, unless overridden."""
    row = {"id": row_id, "name": f"Company {row_id}", **_OLD, "updated_at": _STAMP}
    return {**row, **values}


def _make_db(rows: list[dict[str, Any]] | None = None) -> sa.engine.Engine:
    engine = sa.create_engine("sqlite://")
    _METADATA.create_all(engine)
    with engine.begin() as conn:
        for row in rows or []:
            conn.execute(_COMPANIES.insert().values(**row))
    return engine


def _run(engine: sa.engine.Engine, step: str = "upgrade") -> None:
    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            getattr(_migration, step)()


def _rows(engine: sa.engine.Engine) -> dict[str, dict[str, Any]]:
    """Every row by id, with every column."""
    with engine.connect() as conn:
        return {row["id"]: dict(row) for row in conn.execute(sa.select(_COMPANIES)).mappings()}


class TestRealConstants:
    def test_the_digests_are_four_distinct_sha256_values(self):
        assert list(_REAL_DIGESTS) == list(_OLD)
        digests = list(_REAL_DIGESTS.values())
        assert len(set(digests)) == 4
        assert all(len(d) == 64 and set(d) <= set("0123456789abcdef") for d in digests)

    def test_no_new_value_has_a_digest_the_upgrade_looks_for(self):
        # Otherwise a re-run could match its own output.
        assert not {_sha256(new) for new in _NEW.values()} & set(_REAL_DIGESTS.values())

    def test_the_new_values_have_the_shape_the_page_reads(self):
        for name, new in _NEW.items():
            texts = new if isinstance(new, list) else new.split("\n\n")
            assert isinstance(new, type(_OLD[name]))
            assert texts and all(text and text == text.strip() for text in texts)

    def test_the_new_description_is_the_seed_value(self):
        """A seeded database and an upgraded one end up with the same text."""
        seed = (_BACKEND / "app" / "seed_data.py").read_text(encoding="utf-8")
        assert f'"description": "{_NEW["description"]}"' in seed


class TestUpgrade:
    def test_the_four_columns_change_and_the_rest_stays(self):
        engine = _make_db([_row("c-1")])
        _run(engine)
        [after] = _rows(engine).values()

        assert {name: after[name] for name in _NEW} == _NEW
        assert after["name"] == "Company c-1"
        assert after["updated_at"] > _STAMP

    @pytest.mark.parametrize("column", list(_OLD))
    def test_each_column_changes_on_its_own(self, column: str):
        engine = _make_db([_row("c-1", **{**_EMPTY, column: _OLD[column]})])
        _run(engine)
        [after] = _rows(engine).values()

        assert {name: after[name] for name in _OLD} == {**_EMPTY, column: _NEW[column]}
        assert after["updated_at"] > _STAMP

    @pytest.mark.parametrize(
        "values",
        [
            {
                "description": _OLD["description"] + " ",
                "detailed_description": _OLD["detailed_description"].replace("\n\n", "\n"),
                "responsibilities": _OLD["responsibilities"][::-1],
                "outcomes": [*_OLD["outcomes"], "One more"],
            },
            _EMPTY,
            {
                "description": "",
                "detailed_description": "",
                "responsibilities": [],
                "outcomes": {"not": "a list"},
            },
        ],
        ids=["edited", "null", "empty-or-other-shapes"],
    )
    def test_a_row_without_the_values_stays_as_it_is(self, values: dict[str, Any]):
        engine = _make_db([_row("c-1", **values)])
        before = _rows(engine)
        _run(engine)
        assert _rows(engine) == before

    def test_only_the_row_that_holds_the_values_changes(self):
        other = _row("c-2", **{**_EMPTY, "description": "Another company's text."})
        engine = _make_db([_row("c-1"), other])
        before = _rows(engine)
        _run(engine)
        after = _rows(engine)

        assert after["c-1"]["updated_at"] > _STAMP
        assert after["c-2"] == before["c-2"]

    def test_rerun_changes_nothing(self):
        engine = _make_db([_row("c-1")])
        _run(engine)
        first = _rows(engine)
        _run(engine)
        assert _rows(engine) == first

    def test_an_empty_table_stays_empty(self):
        engine = _make_db()
        _run(engine)
        assert _rows(engine) == {}


class TestDowngrade:
    def test_downgrade_changes_nothing(self):
        engine = _make_db([_row("c-1")])
        _run(engine)
        upgraded = _rows(engine)
        _run(engine, "downgrade")
        assert _rows(engine) == upgraded


class TestChain:
    @staticmethod
    def _config() -> Config:
        # No ini file: env.py then skips logging.config.fileConfig, which would
        # replace the root logger's handlers and level for every test after it.
        config = Config()
        config.set_main_option("script_location", str(_BACKEND / "alembic"))
        return config

    def test_revision_follows_af4663c33414(self):
        assert _migration.revision == "9919bef2d2d8"
        assert _migration.down_revision == "af4663c33414"

    def test_the_chain_leaves_rows_without_the_real_values_alone(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """Alembic loads its own copy of the revision, with the real digests, and no row
        here holds a value with one of them: upgrade and downgrade change nothing."""
        db_path = tmp_path / "chain.db"
        monkeypatch.setenv("ALEMBIC_DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
        config = self._config()
        command.upgrade(config, "af4663c33414")

        engine = sa.create_engine(f"sqlite:///{db_path}")
        try:
            with engine.begin() as conn:
                conn.execute(_COMPANIES.insert().values(**_row("c-1")))
            before = _rows(engine)

            command.upgrade(config, "9919bef2d2d8")
            assert _rows(engine) == before

            command.downgrade(config, "af4663c33414")
            assert _rows(engine) == before
        finally:
            engine.dispose()
