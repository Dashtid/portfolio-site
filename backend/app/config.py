"""
Application configuration using Pydantic Settings
"""

import json
import logging
import os
import warnings
from typing import Annotated
from urllib.parse import urlparse

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Marker for explicitly allowing insecure development mode
# Set SECRET_KEY=dev-mode-insecure to explicitly enable insecure development
_DEV_MODE_MARKER = "dev-mode-insecure"

# Production refuses a SECRET_KEY that contains one of these template or
# placeholder substrings, or that uses fewer distinct characters than
# _MIN_KEY_DISTINCT_CHARS: such a value is public or guessable, and every
# token signed with it could be forged. A generated key passes both.
_PLACEHOLDER_MARKERS = ("change-this", "changeme", "change-me", "your-", "example", "placeholder")
_MIN_KEY_DISTINCT_CHARS = 8


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "Portfolio API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False  # Must explicitly enable in development
    ENVIRONMENT: str = "development"  # development, testing, production

    @field_validator("ENVIRONMENT")
    @classmethod
    def validate_environment(cls, v: str) -> str:
        """Reject unknown environment names instead of failing open.

        Every hardening control (strict CSP, HSTS, Secure cookies, docs
        exposure, SECRET_KEY strength) keys on ENVIRONMENT == "production".
        A typo like "prod" or "Production" would silently disable all of
        it — validate against the closed set so misconfiguration is a boot
        failure, not a quiet downgrade.
        """
        allowed = {"development", "testing", "production"}
        if v not in allowed:
            raise ValueError(
                f"ENVIRONMENT must be one of {sorted(allowed)}, got {v!r}. "
                "Security hardening keys on the exact string 'production'."
            )
        return v

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database
    DATABASE_URL: str | None = "sqlite+aiosqlite:///./portfolio.db"

    # Filesystem directory for admin-uploaded documents. Defaults to the
    # repo's static/documents for local dev; production points this at the
    # Fly volume (/data/uploads/documents) via fly.toml [env] — the previous
    # hardcoded static/documents lived on the ephemeral rootfs, so every
    # deploy silently wiped uploaded PDFs.
    UPLOAD_DIR: str = "static/documents"

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, v: str | None, info) -> str | None:
        """Fail loudly if production would silently fall back to SQLite.

        The DATABASE_URL secret is what points production at Postgres. If
        it ever goes missing, the app would otherwise boot against an
        empty SQLite file and quietly serve a blank site — a failure mode
        that has actually happened, and that the SQLite pin fly.toml once
        carried (see its DATABASE_URL note) could have caused again.
        """
        environment = info.data.get("ENVIRONMENT", "development")
        if environment == "production" and (v is None or v.startswith("sqlite")):
            raise ValueError(
                "DATABASE_URL must point at the production database in "
                "production — refusing to fall back to SQLite."
            )
        return v

    @property
    def async_database_url(self) -> str:
        """
        Convert DATABASE_URL to async-compatible format.
        Fly.io provides postgres:// but SQLAlchemy async needs postgresql+asyncpg://
        """
        if self.DATABASE_URL is None:
            return "sqlite+aiosqlite:///./portfolio.db"

        url = self.DATABASE_URL
        # Convert postgres:// to postgresql+asyncpg://
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        # Ensure postgresql:// becomes postgresql+asyncpg://
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)

        return url

    # CORS - environment-specific origins
    # In production, only production origins are allowed (override via CORS_ORIGINS env var)
    # In development, localhost origins are included
    #
    # NoDecode is load-bearing, not decoration. Without it pydantic-settings
    # treats a list-typed field as "complex" and runs json.loads() on the raw
    # env value BEFORE any validator sees it — so the comma-separated form the
    # validator below explicitly supports raised SettingsError at import time
    # and the app refused to boot. That took production down for ~7 minutes on
    # 2026-08-04 while tightening this very setting. NoDecode hands the raw
    # string to parse_cors_origins, which accepts comma-separated OR a JSON
    # array. Keep it if this field is ever retyped.
    CORS_ORIGINS: Annotated[list, NoDecode] = []

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v, info):
        """Parse and set CORS_ORIGINS based on environment"""
        environment = info.data.get("ENVIRONMENT", "development")

        if isinstance(v, str) and v.strip():
            raw = v.strip()
            # Accept BOTH shapes. The deployed Fly secret is a JSON array
            # (that is what pydantic-settings required before NoDecode), and
            # the documented .env form is comma-separated — silently
            # comma-splitting a JSON array yields origins like '["https://x"'
            # that match nothing, which fails OPEN-looking (no CORS errors in
            # CI) but blocks the real site in production.
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"CORS_ORIGINS looks like JSON but is invalid: {exc}") from exc
                if not isinstance(parsed, list):
                    raise ValueError("CORS_ORIGINS JSON must be an array of origin strings")
                return [str(o).strip() for o in parsed if str(o).strip()]
            return [origin.strip() for origin in raw.split(",") if origin.strip()]
        if isinstance(v, list) and v:
            return v

        # Default origins based on environment
        production_origins = [
            "https://dashti.se",
            "https://www.dashti.se",
        ]
        development_origins = [
            "http://localhost:3000",
            "http://localhost:5173",
        ]

        if environment == "production":
            return production_origins
        return development_origins + production_origins

    # Frontend URL (for OAuth redirect)
    FRONTEND_URL: str = "http://localhost:3000"

    @field_validator("FRONTEND_URL")
    @classmethod
    def validate_frontend_url(cls, v: str, info) -> str:
        """Ensure FRONTEND_URL is HTTPS in production"""
        environment = info.data.get("ENVIRONMENT", "development")
        if environment == "production" and not v.startswith("https://"):
            warnings.warn(
                f"FRONTEND_URL '{v}' should use HTTPS in production",
                stacklevel=2,
            )
        return v

    # Origin of this API as browsers reach it. Uploaded documents' file_url
    # values are built from it: the site renders them on its own host, where
    # a bare path would point at the frontend. fly.toml [env] sets it.
    PUBLIC_API_URL: str = "http://localhost:8000"

    @field_validator("PUBLIC_API_URL")
    @classmethod
    def validate_public_api_url(cls, v: str, info) -> str:
        """Require a public HTTPS origin in production; drop a trailing slash."""
        environment = info.data.get("ENVIRONMENT", "development")
        host = urlparse(v).hostname or ""
        if environment == "production" and (
            not v.startswith("https://") or host in ("localhost", "127.0.0.1")
        ):
            raise ValueError(
                "PUBLIC_API_URL must be the API's public https:// origin in production."
            )
        return v.rstrip("/")

    # Security
    # SECRET_KEY MUST be set via environment variable (no fallback for security)
    # For development: set SECRET_KEY=dev-mode-insecure to explicitly enable insecure mode
    # For production: generate with: python -c "import secrets; print(secrets.token_urlsafe(32))"
    SECRET_KEY: str | None = None
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30  # 30 minutes for security (2025 best practice)
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7  # 7 days for refresh tokens

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, v: str | None, info) -> str:
        """Ensure SECRET_KEY is properly configured"""
        environment = info.data.get("ENVIRONMENT", "development")

        # SECRET_KEY must always be explicitly set
        if v is None:
            raise ValueError(
                "SECRET_KEY environment variable is required. "
                "For development: set SECRET_KEY=dev-mode-insecure. "
                'For production: generate with: python -c "import secrets; print(secrets.token_urlsafe(32))"'
            )

        if environment == "production":
            # In production, reject the dev mode marker
            if v == _DEV_MODE_MARKER:
                raise ValueError(
                    "SECRET_KEY=dev-mode-insecure is not allowed in production. "
                    'Generate a secure key with: python -c "import secrets; print(secrets.token_urlsafe(32))"'
                )
            # Ensure key is sufficiently long
            if len(v) < 32:
                raise ValueError("SECRET_KEY must be at least 32 characters in production")
            lowered = v.lower()
            if (
                any(marker in lowered for marker in _PLACEHOLDER_MARKERS)
                or len(set(v)) < _MIN_KEY_DISTINCT_CHARS
            ):
                # The message never echoes the key.
                raise ValueError(
                    "SECRET_KEY looks like a template or placeholder value in production. "
                    'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(32))"'
                )
        elif v == _DEV_MODE_MARKER:
            # Warn but allow explicit insecure mode in development
            warnings.warn(
                "Running with insecure development SECRET_KEY. Do not use in production!",
                stacklevel=2,
            )
        return v

    # GitHub OAuth (will be configured later)
    GITHUB_CLIENT_ID: str | None = None
    GITHUB_CLIENT_SECRET: str | None = None
    GITHUB_REDIRECT_URI: str = os.getenv(
        "GITHUB_REDIRECT_URI", "http://localhost:8000/api/v1/auth/github/callback"
    )

    @field_validator("GITHUB_REDIRECT_URI")
    @classmethod
    def validate_github_redirect(cls, v: str, info) -> str:
        """Ensure GITHUB_REDIRECT_URI is properly configured for production"""
        environment = info.data.get("ENVIRONMENT", "development")
        if environment == "production":
            # Block localhost in production
            if "localhost" in v or "127.0.0.1" in v:
                raise ValueError(
                    "GITHUB_REDIRECT_URI must not use localhost in production. "
                    "Set GITHUB_REDIRECT_URI environment variable to your production callback URL."
                )
            # Require HTTPS in production
            if not v.startswith("https://"):
                raise ValueError("GITHUB_REDIRECT_URI must use HTTPS in production for security.")
        return v

    @model_validator(mode="after")
    def validate_oauth_redirect_domain(self):
        """
        Validate that GITHUB_REDIRECT_URI and FRONTEND_URL are consistent.

        In production, both should point to the same domain to prevent
        OAuth redirect attacks where a malicious domain could intercept tokens.
        """
        if self.ENVIRONMENT != "production":
            return self

        if not self.GITHUB_REDIRECT_URI or not self.FRONTEND_URL:
            return self

        try:
            redirect_parsed = urlparse(self.GITHUB_REDIRECT_URI)
            frontend_parsed = urlparse(self.FRONTEND_URL)

            redirect_domain = redirect_parsed.netloc.lower()
            frontend_domain = frontend_parsed.netloc.lower()

            # Extract base domain (handle subdomains like api.example.com and www.example.com)
            def get_base_domain(domain: str) -> str:
                parts = domain.split(".")
                if len(parts) >= 2:
                    return ".".join(parts[-2:])  # Get last 2 parts (e.g., example.com)
                return domain

            redirect_base = get_base_domain(redirect_domain)
            frontend_base = get_base_domain(frontend_domain)

            if redirect_base != frontend_base:
                warnings.warn(
                    f"GITHUB_REDIRECT_URI domain ({redirect_domain}) differs from "
                    f"FRONTEND_URL domain ({frontend_domain}). Ensure this is intentional.",
                    stacklevel=2,
                )
        except Exception as e:
            # Log parsing errors but don't fail - allows app to start with misconfigured URLs
            logging.getLogger(__name__).warning(
                "OAuth domain validation skipped due to parsing error: %s",
                str(e),
            )

        return self

    @model_validator(mode="after")
    def refuse_fail_open_boot_on_fly(self):
        """Refuse to serve on Fly with a non-production environment.

        fly.toml pins ENVIRONMENT=production, but one deleted line there
        would boot the app in "development" — dev CSP, no HSTS, docs
        exposed, weak-key tolerance — while looking perfectly healthy.
        FLY_APP_NAME is injected by the Fly runtime on every machine, so
        its presence is the reliable "we are in production infra" signal.
        Override hatch: FLY_ALLOW_NONPROD=1 for a deliberate staging app on
        Fly, so the guard can't be mistaken for a bug.
        """
        if (
            os.getenv("FLY_APP_NAME")
            and self.ENVIRONMENT != "production"
            and os.getenv("FLY_ALLOW_NONPROD") != "1"
        ):
            raise ValueError(
                f"Running on Fly (FLY_APP_NAME={os.getenv('FLY_APP_NAME')!r}) but "
                f"ENVIRONMENT={self.ENVIRONMENT!r}. Refusing to boot with development "
                "hardening in production infrastructure. Set ENVIRONMENT=production "
                "in fly.toml [env], or FLY_ALLOW_NONPROD=1 for a deliberate staging app."
            )
        return self

    # Admin
    ADMIN_GITHUB_ID: str | None = None  # Your GitHub user ID

    # GitHub API Token (for authenticated requests and GraphQL)
    GITHUB_TOKEN: str | None = None

    # GitHub PAT for the admin OSS contribution dashboard (separate from the
    # public-profile GITHUB_TOKEN so the dashboard can use a scoped, rotatable
    # token without disturbing the existing public-stats path). Needs
    # public_repo scope; every repo in oss_queries.TRACKED_REPOS is public.
    GITHUB_OSS_DASHBOARD_PAT: str | None = None

    # Logging
    LOG_LEVEL: str = "INFO"  # DEBUG, INFO, WARNING, ERROR, CRITICAL

    # Database — slow-query observability and Postgres statement_timeout.
    # SLOW_QUERY_THRESHOLD_MS: a query slower than this logs at WARNING with
    #   its SQL and duration. It is an alarm for a pathological query, not a
    #   profile. On the production PostgreSQL database on 2026-12-03, 20 GETs
    #   to each public list route took this much server time (X-Response-Time,
    #   the whole request), p50 / p95 in ms: companies 12.5 / 16.8, projects
    #   8.4 / 10.9, skills 8.7 / 11.1, education 8.3 / 11.4, OSS contributions
    #   9.2 / 12.9.
    # DB_STATEMENT_TIMEOUT_MS: hard cap enforced by the database itself
    #   (Postgres SET statement_timeout). SQLite has no equivalent; the
    #   setting is silently no-op there. 5_000 ms (5s) caps any single
    #   request-path query well below typical web request timeouts.
    SLOW_QUERY_THRESHOLD_MS: int = 250
    DB_STATEMENT_TIMEOUT_MS: int = 5000

    # Error Tracking (Sentry)
    ERROR_TRACKING_ENABLED: bool = True
    SENTRY_DSN: str | None = None  # Sentry DSN for error tracking
    SENTRY_TRACES_SAMPLE_RATE: float = 0.1  # 10% of transactions for performance monitoring
    SENTRY_PROFILES_SAMPLE_RATE: float = 0.1  # 10% of sampled transactions for profiling
    # Deep-link target for the admin dashboard's Sentry panel, e.g.
    # "https://my-org.sentry.io/issues/?project=12345&statsPeriod=24h".
    # Optional — when unset the admin dashboard hides the panel rather
    # than rendering a broken link.
    SENTRY_ISSUES_URL: str | None = None

    # Performance Monitoring
    METRICS_ENABLED: bool = True

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_DEFAULT: str = "100/minute"  # Default rate limit for all endpoints
    RATE_LIMIT_AUTH: str = "5/minute"  # Auth endpoints (login, token refresh)
    RATE_LIMIT_API: str = "60/minute"  # General API endpoints
    RATE_LIMIT_PUBLIC: str = "120/minute"  # Public read-only endpoints
    RATE_LIMIT_STORAGE_URI: str | None = None  # Redis URI for distributed rate limiting

    # hide_input_in_errors: a refused value, a SECRET_KEY above all, stays
    # out of the validation error a failed boot prints.
    model_config = SettingsConfigDict(
        env_file=".env", case_sensitive=True, hide_input_in_errors=True
    )


settings = Settings()
