"""
Test configuration and fixtures for pytest
"""

import asyncio
import logging
import os
from collections.abc import Generator
from typing import Any
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool, StaticPool

from app.config import settings
from app.core.security import create_access_token
from app.database import Base, get_db
from app.main import app, cleanup_oauth_states_periodically
from app.middleware import limiter

# Import all models to ensure they're registered with Base.metadata
from app.models.analytics import PageView  # noqa: F401
from app.models.company import Company  # noqa: F401
from app.models.cv_profile import CvProfile  # noqa: F401
from app.models.document import Document  # noqa: F401
from app.models.education import Education  # noqa: F401
from app.models.oauth_state import OAuthState  # noqa: F401
from app.models.oss import OssContribution  # noqa: F401
from app.models.project import Project  # noqa: F401
from app.models.refresh_token import RefreshToken  # noqa: F401
from app.models.skill import Skill  # noqa: F401
from app.models.user import User  # noqa: F401


def _test_database_url(raw: str | None) -> URL:
    """TEST_DATABASE_URL as a URL; unset or empty, the SQLite file ./test.db.

    postgres:// and postgresql:// get the asyncpg driver, as DATABASE_URL does
    in app.config. Every client test drops all tables at teardown, so a server
    URL must name a database whose name starts or ends with "test".
    """
    url = make_url(raw or "sqlite+aiosqlite:///./test.db")
    if url.get_backend_name() == "sqlite":
        return url
    if url.drivername in ("postgres", "postgresql"):
        url = url.set(drivername="postgresql+asyncpg")
    name = url.database or ""
    if not (name.startswith("test") or name.endswith("test")):
        raise ValueError(
            f"TEST_DATABASE_URL names the database {name!r}: the suite drops all "
            "tables there, so its name must start or end with 'test'"
        )
    return url


# The database the fixtures use: a SQLite file in the working directory
# unless TEST_DATABASE_URL names another one.
TEST_DATABASE_URL = _test_database_url(os.environ.get("TEST_DATABASE_URL"))

# The GitHub id of admin_user_in_db, configured as ADMIN_GITHUB_ID for every test.
ADMIN_GITHUB_ID = "67890"

if TEST_DATABASE_URL.get_backend_name() == "sqlite":
    # One connection, shared across async operations (StaticPool).
    test_engine = create_async_engine(
        TEST_DATABASE_URL,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
else:
    # A new connection for each checkout (NullPool). An asyncpg connection
    # works only in the event loop that opened it, and the fixtures run in
    # several: asyncio.run, pytest-asyncio's loop per test and TestClient's.
    # The lock timeout makes a session left holding a lock fail the next
    # DDL instead of hanging the run.
    test_engine = create_async_engine(
        TEST_DATABASE_URL,
        poolclass=NullPool,
        connect_args={"server_settings": {"lock_timeout": "20s"}},
    )


# SQLite ignores ondelete="CASCADE" unless `PRAGMA foreign_keys = ON` is set
# per connection. Production runs Postgres which enforces FKs by default; we
# enable the pragma in tests so cascade-delete behaviour stays in test/prod
# parity and so an orphaned-row insert fails loudly instead of silently.
def _enable_sqlite_fk(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.close()


if test_engine.dialect.name == "sqlite":
    event.listen(test_engine.sync_engine, "connect", _enable_sqlite_fk)


# Create test session factory
TestSessionLocal = sessionmaker(
    test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def run_one_cleanup_pass() -> None:
    """Run the body of app.main's cleanup loop once, against the test database.

    The loop sleeps before each pass: the first sleep returns at once and the
    second raises CancelledError, on which the loop ends. The loop imports
    AsyncSessionLocal from app.database inside its body, so patching it there
    points the pass at the test engine.
    """
    real_sleep = asyncio.sleep
    sleeps = 0

    async def sleep_once(_delay: float) -> None:
        nonlocal sleeps
        sleeps += 1
        if sleeps >= 2:
            raise asyncio.CancelledError
        await real_sleep(0)

    with (
        patch("app.main.asyncio.sleep", sleep_once),
        patch("app.database.AsyncSessionLocal", TestSessionLocal),
    ):
        await cleanup_oauth_states_periodically()


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, Any, None]:
    """Create an instance of the default event loop for the test session."""
    policy = asyncio.get_event_loop_policy()
    loop = policy.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> Generator[None, Any, None]:
    """Reset limiter storage before EVERY test, not just `client` users.

    With SlowAPIASGIMiddleware installed (D3-BE-01), default limits apply
    to all undecorated routes. The limiter's fixed windows live in
    process-global storage keyed by client IP — "unknown" for every
    TestClient, whose "testclient" peer is not an address — so without an
    unconditional reset, tests that build their own TestClient would
    accumulate into a shared window and 429 an unrelated test later in
    the run.
    """
    limiter.reset()
    yield


@pytest.fixture(autouse=True)
def _admin_github_id(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make admin_user_in_db the configured admin.

    get_current_admin_user checks the user's GitHub id against
    ADMIN_GITHUB_ID on every request and admits nobody while it is unset.
    """
    monkeypatch.setattr(settings, "ADMIN_GITHUB_ID", ADMIN_GITHUB_ID)


class _ListHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def security_records() -> Generator[list[logging.LogRecord], Any, None]:
    """The records the app.security logger emits during the test.

    The app loggers do not propagate, so caplog never sees them; a real
    handler also runs makeRecord, which a mocked logger would skip.
    """
    security_logger = logging.getLogger("app.security")
    handler = _ListHandler()
    security_logger.addHandler(handler)
    yield handler.records
    security_logger.removeHandler(handler)


@pytest.fixture(scope="function")
def client() -> Generator[TestClient, Any, None]:
    """Create a test client with fresh database tables for each test."""

    async def setup_db():
        """Create all tables in the test database."""
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def teardown_db():
        """Drop all tables after test."""
        async with test_engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    async def get_test_db():
        """Override database dependency."""
        async with TestSessionLocal() as session:
            try:
                yield session
            finally:
                await session.rollback()

    # Create tables before test using asyncio.run for proper event loop handling
    asyncio.run(setup_db())

    # Override the database dependency
    app.dependency_overrides[get_db] = get_test_db

    with TestClient(app) as test_client:
        yield test_client

    # Clean up
    app.dependency_overrides.clear()
    asyncio.run(teardown_db())


@pytest.fixture
def test_user_token() -> str:
    """Create a test user access token."""
    return create_access_token(subject="test_user")


@pytest.fixture
def test_admin_token() -> str:
    """Create a test admin access token."""
    return create_access_token(subject="admin_user")


@pytest.fixture
def auth_headers(test_user_token: str) -> dict[str, str]:
    """Create authorization headers with user token."""
    return {"Authorization": f"Bearer {test_user_token}"}


@pytest.fixture
def admin_headers(test_admin_token: str) -> dict[str, str]:
    """Create authorization headers with admin token."""
    return {"Authorization": f"Bearer {test_admin_token}"}


def _seed_user_with_tokens(
    *,
    user_id: str,
    github_id: str,
    username: str,
    email: str,
    name: str,
    avatar_url: str,
    is_admin: bool,
) -> dict[str, Any]:
    """Create the user row + a server-side refresh-token record, mint tokens."""
    import asyncio

    from app.core.security import create_refresh_token
    from app.models.refresh_token import RefreshToken as _RefreshToken

    access_token = create_access_token(subject=user_id)
    refresh_token, refresh_jti, refresh_exp = create_refresh_token(subject=user_id)

    async def setup():
        async with TestSessionLocal() as session:
            user = User(
                id=user_id,
                github_id=github_id,
                username=username,
                email=email,
                name=name,
                avatar_url=avatar_url,
                is_admin=is_admin,
            )
            session.add(user)
            # Commit the user first so the FK on refresh_tokens.user_id has
            # a target row by the time we insert the token. SQLAlchemy does
            # not automatically order dependency-only inserts when no
            # relationship() is declared on the model.
            await session.commit()
            session.add(_RefreshToken(jti=refresh_jti, user_id=user_id, expires_at=refresh_exp))
            await session.commit()

    asyncio.run(setup())

    return {
        "user_id": user_id,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "refresh_jti": refresh_jti,
        "headers": {"Authorization": f"Bearer {access_token}"},
    }


@pytest.fixture
def test_user_in_db(client: TestClient) -> dict[str, Any]:
    """Create a test user in the database and return user data with tokens."""
    return _seed_user_with_tokens(
        user_id="test-user-id-12345",
        github_id="12345",
        username="testuser",
        email="test@example.com",
        name="Test User",
        avatar_url="https://example.com/avatar.png",
        is_admin=False,
    )


@pytest.fixture
def admin_user_in_db(client: TestClient) -> dict[str, Any]:
    """Create an admin user in the database and return user data with tokens."""
    return _seed_user_with_tokens(
        user_id="admin-user-id-12345",
        github_id=ADMIN_GITHUB_ID,
        username="adminuser",
        email="admin@example.com",
        name="Admin User",
        avatar_url="https://example.com/admin-avatar.png",
        is_admin=True,
    )
