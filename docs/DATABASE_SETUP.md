# Database

The backend uses **SQLAlchemy async** (`asyncpg` in production, `aiosqlite`
in development and, by default, in tests) with Alembic-managed migrations.

## Configuration

The connection string lives in the `DATABASE_URL` environment variable
and falls back to a local SQLite file (`./portfolio.db`) when unset.

- **Production**: Fly Postgres app `dashti-portfolio-db`, attached to
  `dashti-portfolio-backend` via `flyctl postgres attach`. The attach
  command writes `DATABASE_URL` as a Fly secret and configures the
  internal-network DNS name.
- **Development**: SQLite default — no setup required beyond the first
  `uvicorn` run, which creates the file and applies migrations.
- **Tests**: a separate SQLite database (`./test.db`) defined in
  `backend/tests/conftest.py`. The test conftest also enables SQLite
  foreign-key enforcement so cascade-delete behaviour is covered. Set
  `TEST_DATABASE_URL` to a PostgreSQL URL to run the same suite there
  instead; the database name must start or end with `test`, because
  the suite drops all tables in it, and the drift test creates and
  drops a database of its own on that server. CI's `backend-postgres`
  job runs the suite that way on PostgreSQL 17. Either way, only one
  pytest process may use the test database at a time.

The backend normalises `postgres://` URLs (Fly's default scheme) to
`postgresql+asyncpg://` automatically in `app/config.py`.

## Migrations

Alembic is initialised under `backend/alembic/` and runs on every backend
deploy via `fly.toml`'s `release_command = 'python -m scripts.migrate'` —
a Fly release machine applies migrations before new app machines start,
so a failed migration never replaces the running version. Generate a new
revision with:

```bash
cd backend
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

## Health Checks

`/api/v1/health/ready` reports DB connectivity and the round-trip
latency of a `SELECT 1` probe — used by both Fly's `[[http_service.checks]]`
and UptimeRobot, the external uptime monitor.
