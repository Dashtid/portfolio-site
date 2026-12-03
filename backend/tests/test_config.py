"""
Tests for configuration module
"""

import secrets
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from app.config import Settings

_BACKEND = Path(__file__).resolve().parents[1]


class TestSettings:
    """Tests for Settings configuration class."""

    def test_default_settings(self):
        """Test default settings values."""
        settings = Settings()

        # Check some defaults based on actual config
        assert settings.APP_NAME == "Portfolio API"
        assert settings.APP_VERSION == "0.1.0"
        assert settings.ALGORITHM == "HS256"
        assert settings.ACCESS_TOKEN_EXPIRE_MINUTES > 0

    def test_cors_origins_default(self):
        """Test CORS origins default."""
        settings = Settings()

        # Should be a list (either default or parsed from env)
        assert isinstance(settings.CORS_ORIGINS, list)

    def test_cors_origins_accepts_comma_separated_env(self, monkeypatch):
        """Comma-separated CORS_ORIGINS must boot.

        Regression guard for a real production outage (2026-08-04): the field
        was a bare `list`, so pydantic-settings ran json.loads() on the env
        value BEFORE parse_cors_origins ran. Setting the documented
        comma-separated form raised SettingsError at import and the app would
        not start. NoDecode on the field is what makes this pass.
        """
        monkeypatch.setenv("CORS_ORIGINS", "https://dashti.se,https://www.dashti.se")
        settings = Settings()
        assert settings.CORS_ORIGINS == ["https://dashti.se", "https://www.dashti.se"]

    def test_cors_origins_accepts_json_array_env(self, monkeypatch):
        """The JSON-array form must ALSO boot — it is what is deployed on Fly.

        With NoDecode the raw string reaches the validator, so a JSON array
        would be comma-split into '["https://dashti.se"' unless explicitly
        handled. That fails silently in CI and blocks the real site in prod.
        """
        monkeypatch.setenv("CORS_ORIGINS", '["https://dashti.se","https://www.dashti.se"]')
        settings = Settings()
        assert settings.CORS_ORIGINS == ["https://dashti.se", "https://www.dashti.se"]

    def test_cors_origins_rejects_malformed_json(self, monkeypatch):
        """A truncated JSON array fails loudly instead of silently allowing
        an origin list that matches nothing."""
        monkeypatch.setenv("CORS_ORIGINS", '["https://dashti.se"')
        with pytest.raises(ValidationError):
            Settings()

    def test_cors_origins_production_default_excludes_localhost(self, monkeypatch):
        """With no override, production must not trust localhost.

        Prod was serving Access-Control-Allow-Origin for http://localhost:3000
        WITH credentials until 2026-08-04 because a deployed secret overrode
        this default. The default itself was always correct — assert it stays
        that way so a future edit cannot quietly reintroduce it.
        """
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        monkeypatch.setenv("ENVIRONMENT", "production")
        # ENVIRONMENT=production arms the other fail-closed validators, so
        # supply values that satisfy them; this test is about CORS only.
        monkeypatch.setenv("SECRET_KEY", secrets.token_urlsafe(32))
        monkeypatch.setenv("DATABASE_URL", "postgresql://u:p@db.internal:5432/app")
        monkeypatch.setenv(
            "GITHUB_REDIRECT_URI", "https://api.dashti.se/api/v1/auth/github/callback"
        )
        monkeypatch.setenv("PUBLIC_API_URL", "https://api.dashti.se")
        # _env_file=None ignores the developer's local backend/.env, which
        # legitimately sets localhost origins. Fly has no .env file, so this
        # models the real production environment.
        settings = Settings(_env_file=None)
        assert settings.CORS_ORIGINS == ["https://dashti.se", "https://www.dashti.se"]
        assert not any("localhost" in o for o in settings.CORS_ORIGINS)

    def test_database_url_default(self):
        """Test database URL has a default."""
        settings = Settings()

        assert settings.DATABASE_URL is not None
        assert len(settings.DATABASE_URL) > 0

    def test_log_level_default(self):
        """Test log level default."""
        settings = Settings()

        assert settings.LOG_LEVEL in ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

    def test_debug_default(self):
        """Test debug mode default."""
        settings = Settings()

        # Debug should be a boolean
        assert isinstance(settings.DEBUG, bool)

    def test_error_tracking_settings(self):
        """Test error tracking settings."""
        settings = Settings()

        assert isinstance(settings.ERROR_TRACKING_ENABLED, bool)

    def test_metrics_enabled_settings(self):
        """Test metrics monitoring settings."""
        settings = Settings()

        assert isinstance(settings.METRICS_ENABLED, bool)

    def test_async_database_url_property(self):
        """Test async_database_url property converts URL correctly."""
        settings = Settings()

        # Should return a string
        async_url = settings.async_database_url
        assert isinstance(async_url, str)

    def test_server_settings(self):
        """Test server configuration defaults."""
        settings = Settings()

        assert settings.HOST == "0.0.0.0"
        assert settings.PORT == 8000

    def test_secret_key_exists(self):
        """Test that secret key is generated."""
        settings = Settings()

        assert settings.SECRET_KEY is not None
        assert len(settings.SECRET_KEY) > 0

    def test_environment_setting(self):
        """Test environment setting."""
        settings = Settings()

        assert settings.ENVIRONMENT in ["development", "production", "testing"]


class TestAsyncDatabaseUrl:
    """Tests for async_database_url property."""

    def test_async_url_with_postgres_prefix(self):
        """Test conversion of postgres:// to postgresql+asyncpg://."""
        settings = Settings()
        settings.DATABASE_URL = "postgres://user:pass@host:5432/db"
        async_url = settings.async_database_url
        assert async_url.startswith("postgresql+asyncpg://")
        assert "user:pass@host:5432/db" in async_url

    def test_async_url_with_postgresql_prefix(self):
        """Test conversion of postgresql:// to postgresql+asyncpg://."""
        settings = Settings()
        settings.DATABASE_URL = "postgresql://user:pass@host:5432/db"
        async_url = settings.async_database_url
        assert async_url.startswith("postgresql+asyncpg://")
        assert "user:pass@host:5432/db" in async_url

    def test_async_url_with_none_database_url(self):
        """Test fallback when DATABASE_URL is None."""
        settings = Settings()
        settings.DATABASE_URL = None
        async_url = settings.async_database_url
        assert async_url == "sqlite+aiosqlite:///./portfolio.db"

    def test_async_url_preserves_sqlite(self):
        """Test that sqlite URL is preserved."""
        settings = Settings()
        settings.DATABASE_URL = "sqlite+aiosqlite:///./test.db"
        async_url = settings.async_database_url
        assert async_url == "sqlite+aiosqlite:///./test.db"


class TestGitHubOAuthConfig:
    """Tests for GitHub OAuth configuration."""

    def test_github_client_id_type(self):
        """Test GitHub client ID is string or None."""
        settings = Settings()
        assert settings.GITHUB_CLIENT_ID is None or isinstance(settings.GITHUB_CLIENT_ID, str)

    def test_github_client_secret_type(self):
        """Test GitHub client secret is string or None."""
        settings = Settings()
        assert settings.GITHUB_CLIENT_SECRET is None or isinstance(
            settings.GITHUB_CLIENT_SECRET, str
        )

    def test_github_redirect_uri_default(self):
        """Test GitHub redirect URI default."""
        settings = Settings()
        assert "callback" in settings.GITHUB_REDIRECT_URI

    def test_admin_github_id_type(self):
        """Test admin GitHub ID is string or None."""
        settings = Settings()
        assert settings.ADMIN_GITHUB_ID is None or isinstance(settings.ADMIN_GITHUB_ID, str)


class TestEnvironmentGuards:
    """Misconfigured ENVIRONMENT must fail loudly, not fail open."""

    def test_unknown_environment_rejected(self, monkeypatch):
        monkeypatch.delenv("FLY_APP_NAME", raising=False)
        with pytest.raises(ValidationError, match="ENVIRONMENT must be one of"):
            Settings(ENVIRONMENT="prod")  # the classic typo

    def test_case_matters(self, monkeypatch):
        monkeypatch.delenv("FLY_APP_NAME", raising=False)
        with pytest.raises(ValidationError, match="ENVIRONMENT must be one of"):
            Settings(ENVIRONMENT="Production")

    def test_known_environments_accepted(self, monkeypatch):
        monkeypatch.delenv("FLY_APP_NAME", raising=False)
        for env in ("development", "testing"):
            assert env == Settings(ENVIRONMENT=env).ENVIRONMENT

    def test_fly_with_nonprod_environment_refuses_boot(self, monkeypatch):
        monkeypatch.setenv("FLY_APP_NAME", "dashti-portfolio-backend")
        monkeypatch.delenv("FLY_ALLOW_NONPROD", raising=False)
        with pytest.raises(ValidationError, match="Refusing to boot"):
            Settings(ENVIRONMENT="development")

    def test_fly_with_explicit_staging_override_boots(self, monkeypatch):
        monkeypatch.setenv("FLY_APP_NAME", "dashti-portfolio-staging")
        monkeypatch.setenv("FLY_ALLOW_NONPROD", "1")
        assert Settings(ENVIRONMENT="development").ENVIRONMENT == "development"

    def test_fly_with_production_boots(self, monkeypatch):
        monkeypatch.setenv("FLY_APP_NAME", "dashti-portfolio-backend")
        settings = Settings(
            ENVIRONMENT="production",
            SECRET_KEY=secrets.token_urlsafe(32),
            DATABASE_URL="postgresql://u:p@host:5432/db",
            GITHUB_REDIRECT_URI="https://api.dashti.se/api/v1/auth/github/callback",
            FRONTEND_URL="https://dashti.se",
            PUBLIC_API_URL="https://api.dashti.se",
        )
        assert settings.ENVIRONMENT == "production"


def _production_settings(secret_key: str, **overrides: str) -> Settings:
    """Production Settings with no .env file and every other value valid."""
    values: dict[str, Any] = {
        "ENVIRONMENT": "production",
        "SECRET_KEY": secret_key,
        "DATABASE_URL": "postgresql://u:p@host:5432/db",
        "GITHUB_REDIRECT_URI": "https://api.dashti.se/api/v1/auth/github/callback",
        "FRONTEND_URL": "https://dashti.se",
        "PUBLIC_API_URL": "https://api.dashti.se",
        **overrides,
    }
    return Settings(_env_file=None, **values)


class TestProductionSecretKey:
    """A production SECRET_KEY must not be a template, placeholder or low-variety value."""

    @pytest.fixture(autouse=True)
    def _off_fly(self, monkeypatch):
        monkeypatch.delenv("FLY_APP_NAME", raising=False)

    def test_the_production_template_value_is_refused(self):
        lines = (_BACKEND / ".env.production.example").read_text(encoding="utf-8").splitlines()
        [template] = [
            line.split("=", 1)[1].strip('"') for line in lines if line.startswith("SECRET_KEY=")
        ]
        with pytest.raises(ValidationError, match="SECRET_KEY"):
            _production_settings(template)

    @pytest.mark.parametrize(
        "key",
        [
            "your-production-secret-key-min-32-characters-long-change-this",
            "x" * 48,
            "changeme" * 5,
            "Placeholder-" + "0123456789abcdef" * 2,
            "EXAMPLE-" + "0123456789abcdef" * 2,
            "abcdefg" * 6,
        ],
    )
    def test_template_placeholder_and_low_variety_keys_are_refused(self, key: str):
        with pytest.raises(ValidationError, match="template or placeholder") as exc_info:
            _production_settings(key)
        # pydantic would print the start and end of a refused value.
        assert "input_value" not in str(exc_info.value)
        assert key[:12] not in str(exc_info.value)

    @pytest.mark.parametrize(
        ("generate", "nbytes"),
        [(secrets.token_urlsafe, 32), (secrets.token_hex, 32), (secrets.token_hex, 16)],
        ids=["token_urlsafe-32", "token_hex-32", "token_hex-16"],
    )
    def test_generated_keys_are_accepted(self, generate, nbytes: int):
        assert _production_settings(generate(nbytes)).ENVIRONMENT == "production"

    def test_development_keeps_accepting_any_key(self):
        """Only production checks the key's content; tests and local runs use short ones."""
        assert Settings(_env_file=None, SECRET_KEY="x" * 48).ENVIRONMENT == "development"


class TestPublicApiUrl:
    """The origin upload responses build each document's file_url on."""

    @pytest.fixture(autouse=True)
    def _off_fly(self, monkeypatch):
        monkeypatch.delenv("FLY_APP_NAME", raising=False)
        monkeypatch.delenv("PUBLIC_API_URL", raising=False)

    @pytest.mark.parametrize(
        "url", ["http://localhost:8000", "http://api.dashti.se", "https://localhost:8443"]
    )
    def test_production_refuses_a_local_or_plain_http_origin(self, url: str):
        with pytest.raises(ValidationError, match="PUBLIC_API_URL"):
            _production_settings(secrets.token_urlsafe(32), PUBLIC_API_URL=url)

    def test_production_refuses_the_local_default(self):
        values = {"PUBLIC_API_URL": Settings.model_fields["PUBLIC_API_URL"].default}
        with pytest.raises(ValidationError, match="PUBLIC_API_URL"):
            _production_settings(secrets.token_urlsafe(32), **values)

    def test_a_trailing_slash_is_dropped(self):
        settings = _production_settings(
            secrets.token_urlsafe(32), PUBLIC_API_URL="https://api.dashti.se/"
        )
        assert settings.PUBLIC_API_URL == "https://api.dashti.se"

    def test_development_defaults_to_the_local_server(self):
        assert Settings(_env_file=None).PUBLIC_API_URL == "http://localhost:8000"
