"""Tests for the 060ebe8fd107 cv_profile migration.

The migration replaces the label's leading words _OLD_WORDS with _NEW_WORDS
and keeps the rest of the label; downgrade swaps them back. These run the real
upgrade() and downgrade() against sync in-memory SQLite tables built from the
CvProfile model, compare the new words with seed_data.py, and run the Alembic
chain on a SQLite file from the start to this revision and back.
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
from app.models.cv_profile import CvProfile

_BACKEND = Path(__file__).resolve().parents[1]
_VERSIONS = _BACKEND / "alembic" / "versions"


def _load(filename: str, name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, _VERSIONS / filename)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_migration = _load("060ebe8fd107_cv_profile_label_words.py", "cv_profile_label_words")

_CV_PROFILE = Base.metadata.tables[CvProfile.__tablename__]

_OLD_WORDS = "Product & Application Security Engineer"
_NEW_WORDS = "Product Security Engineer"
_TAIL = " — Regulated Medical Software (FDA 524B, IEC 81001-5-1)"


def _make_db(labels: Sequence[str] = ()) -> sa.engine.Engine:
    engine = sa.create_engine("sqlite://")
    _CV_PROFILE.create(engine)
    with engine.begin() as conn:
        for row_id, label in enumerate(labels, start=1):
            conn.execute(_CV_PROFILE.insert().values(id=row_id, label=label, summary="Summary."))
    return engine


def _run(engine: sa.engine.Engine, step: str = "upgrade") -> None:
    with engine.begin() as conn:
        ctx = MigrationContext.configure(conn)
        with Operations.context(ctx):
            getattr(_migration, step)()


def _rows(engine: sa.engine.Engine) -> list[dict[str, Any]]:
    """Every row, with every column, by id."""
    with engine.connect() as conn:
        query = sa.select(_CV_PROFILE).order_by(_CV_PROFILE.c.id)
        return [dict(row) for row in conn.execute(query).mappings()]


def _labels(engine: sa.engine.Engine) -> list[str]:
    return [row["label"] for row in _rows(engine)]


def test_the_words_are_the_ones_the_migration_swaps():
    assert _migration._OLD_WORDS == _OLD_WORDS
    assert _migration._NEW_WORDS == _NEW_WORDS
    assert _migration._SEPARATOR == " — "


class TestUpgrade:
    @pytest.mark.parametrize(
        "tail",
        [_TAIL, " — Regulated Medical Software (FDA 524B, IEC 81001-5-1, EU AI Act)", ""],
        ids=["standards-tail", "longer-tail", "words-only"],
    )
    def test_the_leading_words_change_and_the_tail_stays(self, tail: str):
        engine = _make_db([_OLD_WORDS + tail])
        before = _rows(engine)
        _run(engine)

        before[0]["label"] = _NEW_WORDS + tail
        assert _rows(engine) == before

    @pytest.mark.parametrize(
        "label",
        [
            "Edited in /admin/cv",
            _NEW_WORDS + _TAIL,
            "Senior " + _OLD_WORDS + _TAIL,
            _OLD_WORDS + "s" + _TAIL,
            _OLD_WORDS + " - Regulated Medical Software",
            "",
        ],
        ids=["edited", "already-new", "prefixed", "longer-word", "hyphen-not-dash", "empty"],
    )
    def test_a_label_that_does_not_start_with_the_words_stays(self, label: str):
        engine = _make_db([label])
        before = _rows(engine)
        _run(engine)
        assert _rows(engine) == before

    def test_rerun_changes_nothing(self):
        engine = _make_db([_OLD_WORDS + _TAIL])
        _run(engine)
        first = _rows(engine)
        _run(engine)
        assert _rows(engine) == first

    def test_an_empty_table_stays_empty(self):
        engine = _make_db()
        _run(engine)
        assert _rows(engine) == []


class TestDowngrade:
    def test_downgrade_restores_the_label_the_upgrade_changed(self):
        engine = _make_db([_OLD_WORDS + _TAIL])
        before = _rows(engine)
        _run(engine)
        _run(engine, "downgrade")
        assert _rows(engine) == before

    def test_downgrade_keeps_a_label_rewritten_after_the_upgrade(self):
        engine = _make_db([_OLD_WORDS + _TAIL])
        _run(engine)
        with engine.begin() as conn:
            conn.execute(_CV_PROFILE.update().values(label="Edited in /admin/cv"))
        _run(engine, "downgrade")
        assert _labels(engine) == ["Edited in /admin/cv"]

    def test_downgrade_on_an_empty_table_changes_nothing(self):
        engine = _make_db()
        _run(engine, "downgrade")
        assert _rows(engine) == []


def test_seed_data_carries_the_new_words_and_not_the_old():
    seed = (_BACKEND / "app" / "seed_data.py").read_text(encoding="utf-8")
    assert f'label="{_NEW_WORDS}{_TAIL}",' in seed
    assert _OLD_WORDS not in seed


class TestChain:
    @staticmethod
    def _config() -> Config:
        # No ini file: env.py then skips logging.config.fileConfig, which would
        # replace the root logger's handlers and level for every test after it.
        config = Config()
        config.set_main_option("script_location", str(_BACKEND / "alembic"))
        return config

    def test_revision_follows_dfbdcf635949(self):
        assert _migration.revision == "060ebe8fd107"
        assert _migration.down_revision == "dfbdcf635949"

    def test_the_chain_swaps_the_words_on_the_inserted_label_and_back(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """The table's own migration inserts the singleton row; its label reaches this
        revision with the leading words and a standards tail."""
        db_path = tmp_path / "chain.db"
        monkeypatch.setenv("ALEMBIC_DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
        config = self._config()
        command.upgrade(config, "dfbdcf635949")

        engine = sa.create_engine(f"sqlite:///{db_path}")
        try:
            [before] = _labels(engine)
            assert before.startswith(_OLD_WORDS + " — ")

            command.upgrade(config, "060ebe8fd107")
            assert _labels(engine) == [_NEW_WORDS + before.removeprefix(_OLD_WORDS)]

            command.downgrade(config, "dfbdcf635949")
            assert _labels(engine) == [before]
        finally:
            engine.dispose()
