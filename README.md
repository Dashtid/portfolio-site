# dashti.se

[![CI/CD](https://github.com/Dashtid/portfolio-site/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/Dashtid/portfolio-site/actions/workflows/ci-cd.yml)
[![CodeQL](https://github.com/Dashtid/portfolio-site/actions/workflows/codeql.yml/badge.svg)](https://github.com/Dashtid/portfolio-site/security/code-scanning)
[![codecov](https://codecov.io/gh/Dashtid/portfolio-site/branch/main/graph/badge.svg)](https://codecov.io/gh/Dashtid/portfolio-site)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/Dashtid/portfolio-site/badge)](https://scorecard.dev/viewer/?uri=github.com/Dashtid/portfolio-site)
[![License](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)

The code behind my website, [dashti.se](https://dashti.se), public so that anyone can check how it is
built and secured. The pages are built ahead of time with Vue 3 and served by Vercel. My experience,
education, projects and theses come from a FastAPI backend on Fly.io, and I edit them in an admin
panel that only my GitHub account can sign in to.

[<img src="https://raw.githubusercontent.com/Dashtid/portfolio-site/main/frontend/public/images/share-card.png" width="420" alt="David Dashti, Product Security: the card that dashti.se shows when it is shared">](https://dashti.se)

## Security and engineering choices

- **A Content Security Policy without `'unsafe-inline'`.** An inline script or style takes effect only
  if its SHA-256 hash is in the policy. [A unit test](frontend/tests/unit/cspHashes.spec.ts)
  recomputes every hash from source, and on every frontend change
  [CI opens the main pages in a browser](frontend/scripts/csp-check.mjs) under the real policy and
  fails on any violation.
- **An admin panel for one account.** Sign-in goes through GitHub, and
  [every admin request](backend/app/core/deps.py) is checked against one fixed account. The session
  lives in HTTP-only cookies that no script can read, and
  [a change that carries them from another website is refused](backend/app/middleware/origin_check.py).
  A script injected here could still act while I am signed in; the policy above is there to stop it
  from running.
- **No cookies and no IP addresses in the visit statistics.** A visit is stored as page, country,
  referring site, time and a visitor key: [a keyed hash](backend/app/utils/visitor_key.py) of the IP
  address and browser details, used to count visitors per day. Its random salt is kept only in
  memory and replaced every day.
- **Pinned dependencies.** Every GitHub Action is pinned to a commit SHA. The Python packages in the
  backend image and the npm packages of the frontend install only if they match the hashes in the
  lockfiles, and the install scripts of the frontend's packages [never run](frontend/.npmrc).
- **A deploy waits for its checks.** The frontend and the backend deploy separately: each waits for
  its own lint, type checks and tests, and both wait for the security scan and the dependency review.
  The backend tests need 95% coverage and run a second time on PostgreSQL 17, the version in
  production. After a frontend deploy, [a check](scripts/check-live-headers.py) compares the security
  headers of three live pages with the configuration. A stamp in the site's footer links to the exact
  commit it was built from.
- **2 KB instead of 122 KB.** In the dark theme, the starfield on the home page used to load about
  122 KB of gzipped JavaScript (three.js). A field of points and faint lines, drawn by a 2 KB canvas
  script, has replaced it.

[docs/ENGINEERING.md](docs/ENGINEERING.md) goes deeper on most of these points and adds two more
choices. The site also describes its own build and security in plain words, on
[dashti.se/colophon](https://dashti.se/colophon).

## Tech stack

| Frontend            | Backend              | Infrastructure       |
| ------------------- | -------------------- | -------------------- |
| Vue 3 + TypeScript  | FastAPI + SQLAlchemy | Vercel (frontend)    |
| vite-ssg (SSG)      | PostgreSQL + Alembic | Fly.io (backend)     |
| Pinia state         | Pydantic v2          | GitHub Actions CI/CD |
| Vitest + Playwright | pytest + ruff + mypy | Codecov + Scorecard  |

## Run locally

```bash
# Backend — uv manages the environment from pyproject.toml + uv.lock.
# (requirements.txt is the production lockfile: hash-pinned and compiled
# for the Linux deploy image, not for local installs.)
cd backend && uv sync --extra dev
SECRET_KEY=dev-mode-insecure uv run uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend && npm install && VITE_API_URL=http://localhost:8000 npm run dev
```

Frontend: `http://localhost:3000` — API: `http://localhost:8000/api/docs`

## Deeper reading

- [docs/ENGINEERING.md](docs/ENGINEERING.md) — most of the choices above in more detail, and two more
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — system design
- [docs/API.md](docs/API.md) — endpoint reference
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — production deployment notes
- [docs/DATABASE_SETUP.md](docs/DATABASE_SETUP.md) — DB configuration
- [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) — local dev workflow
- [https://dashti.se/colophon](https://dashti.se/colophon) — the site describing its own security posture

## License

Split, deliberately — see [LICENSE](LICENSE) for the exact scope:

- **The code is MIT.** It is published to be read, and you are free to reuse it.
- **Site content is not**: page copy, role descriptions, the colophon, CV data
  (`cv/resume.json`), seed content and photographs are All Rights Reserved.
- **Company and university logos** under `frontend/public/images/` belong to
  their owners and are not the author's to license. Remove them if you fork.
