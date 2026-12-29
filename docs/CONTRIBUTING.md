# Contributing

This repository is published as a portfolio showcase rather than as a
project soliciting outside contributions. The notes below describe how
the codebase is set up locally for the author's own reference.

## Development Setup

```bash
# Backend — uv drives the environment from pyproject.toml + uv.lock.
# (requirements.txt is the hash-pinned PRODUCTION lockfile, compiled for
# the Linux deploy image — don't install from it locally.)
cd backend
uv sync --extra dev
SECRET_KEY=dev-mode-insecure uv run uvicorn app.main:app --reload

# Frontend (separate terminal)
cd frontend
npm install
VITE_API_URL=http://localhost:8000 npm run dev
```

## Code Style

- **Python**: ruff for lint + format (replaces black), mypy for types
- **TypeScript**: ESLint + Prettier, vue-tsc for types
- **Commits**: Conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`, `chore:`, …)

## Testing

```bash
# Backend (1927 tests collected on 2026-11-30, 95% coverage floor)
cd backend && uv run pytest

# Type-check with the settings CI's backend-quality job uses ([tool.mypy] in
# pyproject.toml); the pre-commit mypy hook runs without them
cd backend && uv run mypy

# Backend on PostgreSQL 17, like CI's backend-postgres job, which pins the
# image by digest. The suite drops all tables in the TEST_DATABASE_URL
# database, whose name must start or end with "test". The image first
# initialises its database behind a server with no TCP listener, so wait
# for the listener before the tests start.
docker run -d --name portfolio-test-db -p 5432:5432 \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=portfolio_test postgres:17
until docker exec portfolio-test-db pg_isready -q -h localhost -U postgres; do sleep 1; done
cd backend && TEST_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/portfolio_test \
  uv run pytest --no-cov

# Frontend unit (869 tests on 2026-11-30)
cd frontend && npm test

# Frontend e2e — run via Docker for parity with CI, which runs the
# chromium project (the harness image pins the browser build the visual
# baselines were generated with)
cd frontend && npm run test:e2e:visual:docker

# Enforced-CSP check (serves the built dist under the real policy)
cd frontend && npm run build:ssg && npm run verify:csp
```

## Pre-commit Hooks

`.pre-commit-config.yaml` carries the shared hook set (prettier, eslint,
ruff check + format, mypy, markdownlint, actionlint, shellcheck, gitleaks,
detect-private-key, conventional-commit message check, and assorted
hygiene checks). Install once with:

```bash
pre-commit install
```

After that, every `git commit` runs the matching hooks and aborts if any
file is modified — re-stage and commit again. The same hook set runs
against the full tree in CI (`.github/workflows/pre-commit.yml`), so a
skipped local hook still gets caught.
