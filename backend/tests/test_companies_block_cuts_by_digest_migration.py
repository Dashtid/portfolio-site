"""Tests for the af4663c33414 companies migration.

The migration finds three texts on any companies row by the SHA-256 digest of
their exact current value: an outcomes element it replaces, a
detailed_description paragraph it replaces and a responsibilities element it
removes. This file does not hold the texts behind the real digests, so a
fixture points the three digest constants at stand-in texts, and these run the
real upgrade() and downgrade() against sync in-memory SQLite: the three texts
change, updated_at moves on a changed row only, edited texts, NULL columns and
other rows are left alone, a re-run and an empty table change nothing, and
downgrade is a no-op. The Alembic chain runs on a SQLite file with the real
digests, which match no row there.
"""

import hashlib
import importlib.util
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
    _BACKEND / "alembic" / "versions" / "af4663c33414_companies_block_cuts_by_digest.py"
)

_spec = importlib.util.spec_from_file_location("companies_block_cuts", _MIGRATION_PATH)
assert _spec and _spec.loader
_migration = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_migration)

# The real digests, read before the fixture below replaces them for each test.
_REAL_DIGESTS = (
    _migration._OUTCOME_SHA256,
    _migration._PARAGRAPH_SHA256,
    _migration._RESPONSIBILITY_SHA256,
)

_METADATA = sa.MetaData()
_COMPANIES = sa.Table(
    "companies",
    _METADATA,
    sa.Column("id", sa.String, primary_key=True),
    sa.Column("name", sa.String(255), nullable=False),
    sa.Column("detailed_description", sa.Text),
    sa.Column("responsibilities", sa.JSON),
    sa.Column("outcomes", sa.JSON),
    sa.Column("updated_at", sa.DateTime(timezone=True)),
)

_STAMP = datetime(2026, 7, 20, 19, 55, 27)

# Stand-ins for the three current texts.
_OUTCOME = "Stand-in outcome the upgrade replaces"
_PARAGRAPH = "**Stand-in:** a paragraph the upgrade replaces."
_RESPONSIBILITY = "Stand-in responsibility the upgrade removes"


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@pytest.fixture(autouse=True)
def _stand_in_digests(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_migration, "_OUTCOME_SHA256", _sha256(_OUTCOME))
    monkeypatch.setattr(_migration, "_PARAGRAPH_SHA256", _sha256(_PARAGRAPH))
    monkeypatch.setattr(_migration, "_RESPONSIBILITY_SHA256", _sha256(_RESPONSIBILITY))


def _description(*paragraphs: str) -> str:
    return "\n\n".join(paragraphs)


def _row(row_id: str, **values: Any) -> dict[str, Any]:
    """A companies row that holds the three stand-ins among other texts, unless overridden."""
    row: dict[str, Any] = {
        "id": row_id,
        "name": f"Company {row_id}",
        "detailed_description": _description("First paragraph.", _PARAGRAPH, "Last paragraph."),
        "responsibilities": ["First duty", _RESPONSIBILITY, "Last duty"],
        "outcomes": ["First outcome", _OUTCOME, "Last outcome"],
        "updated_at": _STAMP,
    }
    row.update(values)
    return row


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
    def test_the_digests_are_three_distinct_sha256_values(self):
        assert len(set(_REAL_DIGESTS)) == 3
        assert all(len(d) == 64 and set(d) <= set("0123456789abcdef") for d in _REAL_DIGESTS)

    def test_no_new_text_has_a_digest_the_upgrade_looks_for(self):
        # Otherwise a re-run could match its own output.
        for text in (_migration._OUTCOME_NEW, _migration._PARAGRAPH_NEW):
            assert _sha256(text) not in _REAL_DIGESTS

    def test_the_new_paragraph_is_one_paragraph(self):
        assert _migration._PARAGRAPH_BREAK not in _migration._PARAGRAPH_NEW


class TestUpgrade:
    def test_the_three_texts_change_and_the_rest_stays(self):
        engine = _make_db([_row("c-1")])
        _run(engine)
        [after] = _rows(engine).values()

        assert after["outcomes"] == ["First outcome", _migration._OUTCOME_NEW, "Last outcome"]
        assert after["responsibilities"] == ["First duty", "Last duty"]
        assert after["detailed_description"] == _description(
            "First paragraph.", _migration._PARAGRAPH_NEW, "Last paragraph."
        )
        assert after["name"] == "Company c-1"
        assert after["updated_at"] > _STAMP

    @pytest.mark.parametrize(
        ("column", "value", "expected"),
        [
            ("outcomes", [_OUTCOME], [_migration._OUTCOME_NEW]),
            ("responsibilities", [_RESPONSIBILITY, "Kept"], ["Kept"]),
            ("detailed_description", _PARAGRAPH, _migration._PARAGRAPH_NEW),
        ],
        ids=["outcome", "responsibility", "paragraph"],
    )
    def test_each_change_applies_on_its_own(self, column: str, value: Any, expected: Any):
        others = {"detailed_description": None, "responsibilities": None, "outcomes": None}
        engine = _make_db([_row("c-1", **{**others, column: value})])
        _run(engine)
        [after] = _rows(engine).values()

        assert after[column] == expected
        assert all(after[name] is None for name in others if name != column)
        assert after["updated_at"] > _STAMP

    @pytest.mark.parametrize(
        "values",
        [
            {
                "detailed_description": _description("First paragraph.", _PARAGRAPH + " "),
                "responsibilities": [_RESPONSIBILITY.lower()],
                "outcomes": [_OUTCOME.removesuffix("s")],
            },
            {"detailed_description": None, "responsibilities": None, "outcomes": None},
            {"detailed_description": "", "responsibilities": [], "outcomes": []},
            {
                "detailed_description": _PARAGRAPH + "\n" + "Same paragraph, one line break.",
                "responsibilities": {"not": "a list"},
                "outcomes": [None, 7],
            },
        ],
        ids=["edited", "null", "empty", "other-shapes"],
    )
    def test_a_row_without_the_texts_stays_as_it_is(self, values: dict[str, Any]):
        engine = _make_db([_row("c-1", **values)])
        before = _rows(engine)
        _run(engine)
        assert _rows(engine) == before

    def test_only_the_row_that_holds_the_texts_changes(self):
        other = _row(
            "c-2", detailed_description="Other.", responsibilities=["Other"], outcomes=["Other"]
        )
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

    def test_downgrade_on_an_empty_table_changes_nothing(self):
        engine = _make_db()
        _run(engine, "downgrade")
        assert _rows(engine) == {}


class TestChain:
    @staticmethod
    def _config() -> Config:
        # No ini file: env.py then skips logging.config.fileConfig, which would
        # replace the root logger's handlers and level for every test after it.
        config = Config()
        config.set_main_option("script_location", str(_BACKEND / "alembic"))
        return config

    def test_revision_follows_060ebe8fd107(self):
        assert _migration.revision == "af4663c33414"
        assert _migration.down_revision == "060ebe8fd107"

    def test_the_chain_leaves_rows_without_the_real_texts_alone(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """Alembic loads its own copy of the revision, with the real digests, and no row
        here holds a text with one of them: upgrade and downgrade change nothing."""
        db_path = tmp_path / "chain.db"
        monkeypatch.setenv("ALEMBIC_DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
        config = self._config()
        command.upgrade(config, "060ebe8fd107")

        engine = sa.create_engine(f"sqlite:///{db_path}")
        try:
            with engine.begin() as conn:
                conn.execute(_COMPANIES.insert().values(**_row("c-1")))
            before = _rows(engine)

            command.upgrade(config, "af4663c33414")
            assert _rows(engine) == before

            command.downgrade(config, "060ebe8fd107")
            assert _rows(engine) == before
        finally:
            engine.dispose()
