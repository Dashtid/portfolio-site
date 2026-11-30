"""TEST_DATABASE_URL: the database tests/conftest.py builds the fixtures' engine on."""

import pytest
from sqlalchemy.engine import URL

from tests.conftest import _test_database_url


def _server_url(database: str | None, drivername: str = "postgresql") -> str:
    """A database server's URL, as TEST_DATABASE_URL would hold it."""
    url = URL.create(
        drivername, username="ci", password="hidden", host="db", port=5432, database=database
    )
    return url.render_as_string(hide_password=False)


@pytest.mark.parametrize("raw", [None, ""])
def test_unset_or_empty_means_the_sqlite_file_in_the_working_directory(raw: str | None) -> None:
    assert _test_database_url(raw).render_as_string() == "sqlite+aiosqlite:///./test.db"


@pytest.mark.parametrize("drivername", ["postgres", "postgresql", "postgresql+asyncpg"])
def test_a_postgresql_url_gets_the_asyncpg_driver(drivername: str) -> None:
    url = _test_database_url(_server_url("portfolio_test", drivername))
    assert url.drivername == "postgresql+asyncpg"
    assert (url.host, url.port, url.database) == ("db", 5432, "portfolio_test")


@pytest.mark.parametrize("database", ["test_portfolio", "pytest"])
def test_a_database_named_for_tests_is_accepted(database: str) -> None:
    assert _test_database_url(_server_url(database)).database == database


@pytest.mark.parametrize("database", ["portfolio", None])
def test_any_other_database_is_refused_without_its_password(database: str | None) -> None:
    with pytest.raises(ValueError, match="must start or end with 'test'") as refused:
        _test_database_url(_server_url(database))
    assert "hidden" not in str(refused.value)
