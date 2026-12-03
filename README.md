# Portfolio Website — dashti.se

[![CI/CD](https://github.com/Dashtid/portfolio-site/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/Dashtid/portfolio-site/actions/workflows/ci-cd.yml)
[![CodeQL](https://github.com/Dashtid/portfolio-site/actions/workflows/codeql.yml/badge.svg)](https://github.com/Dashtid/portfolio-site/security/code-scanning)
[![codecov](https://codecov.io/gh/Dashtid/portfolio-site/branch/main/graph/badge.svg)](https://codecov.io/gh/Dashtid/portfolio-site)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/Dashtid/portfolio-site/badge)](https://scorecard.dev/viewer/?uri=github.com/Dashtid/portfolio-site)
[![License](https://img.shields.io/badge/code-MIT-blue.svg)](LICENSE)

My personal portfolio site. Vue 3 + FastAPI, deployed to Vercel and Fly.io.
Live at **[dashti.se](https://dashti.se)**.

Source is published as a showcase of the site's architecture and engineering
practice — not as a project intended for reuse or external API consumption.
The site's own [/colophon](https://dashti.se/colophon) is the human-readable
version of this story: what it is built with and how it is secured, with
every claim verifiable against this repository.

## What it does

- Dynamic portfolio content (experience, projects, education) served from an admin-managed backend
- GitHub OAuth sign-in for the admin panel (content CMS, analytics, CV export, OSS dashboard)
- Downloadable publications (thesis PDFs), GitHub stats and an open-source contributions strip rendered live
- Static-site pre-render of every public route for SEO + first-paint speed
- Visit statistics (page, country, referring site; no cookies, no stored IP addresses) with an admin dashboard
- Dark / light theme; a footer build stamp linking every deploy to its exact commit

## Tech stack

| Frontend            | Backend              | Infrastructure       |
| ------------------- | -------------------- | -------------------- |
| Vue 3 + TypeScript  | FastAPI + SQLAlchemy | Vercel (frontend)    |
| vite-ssg (SSG)      | PostgreSQL + Alembic | Fly.io (backend)     |
| Pinia state         | Pydantic v2          | GitHub Actions CI/CD |
| Vitest + Playwright | pytest + ruff + mypy | Codecov + Scorecard  |

## Engineering choices worth showing

A few decisions in the build that aren't obvious from the dependency list:

- **SSG pre-render with hydration handoff.** Every public route is pre-rendered at build time via vite-ssg. Pinia state populated server-side gets serialised into the page HTML and rehydrated on the client — no post-load refetch, no hydration mismatch.
- **Fully hash-locked CSP — no `'unsafe-inline'` anywhere.** `script-src` and `style-src` are `'self'` plus pinned SHA-256 hashes; every hash has a named owner in a unit test that recomputes it from source, the built pages are scanned for styling the policy would not cover, and a CI gate serves each frontend build under the real `vercel.json` policy in a browser (home, colophon, writing, privacy and an experience page, the theme flipped twice on each, the offline page, and the service worker registered under the policy) and fails on any violation. That last gate exists because it once caught a runtime `<style>` injection (the theme switcher's transition guard) that no static scan could see.
- **HTTP-only-cookie auth, no localStorage.** Tokens never touch JavaScript. The refresh endpoint sets cookies and returns `{"refreshed": true}` so an XSS can't lift credentials out of the response body either.
- **No stored visitor addresses.** Analytics rows hold no IP address and no user agent: a visitor is counted per day by an HMAC of address and user agent under a random salt that lives only in memory and is replaced daily. Request logs name no client; a rate-limit refusal names one only by a keyed HMAC-SHA256 digest of its address, and a security event (an authentication decision, such as a sign-in or a sign-out) by that digest and the first 64 characters of its User-Agent, plus the GitHub account a refused sign-in named.
- **Strict production posture.** `/api/docs`, `/api/redoc` and `/openapi.json` are disabled in production (the API has no third-party consumers); framing denied, MIME sniffing off, HSTS with the domain on the browser preload list.
- **A 2 KB canvas instead of a 122 KB library.** The dark-mode hero animation used to be a three.js starfield; measured against a seeded Canvas2D implementation the visual difference sat below perceptual threshold, so the library went and ~120 KB gzip of JavaScript went with it.
- **CI as a real gate.** Frontend lint + type-check + the vitest unit suite + Playwright e2e and visual regression against pixel-pinned baselines. Backend ruff + mypy with the settings in `backend/pyproject.toml` + the pytest suite with an enforced 95% coverage floor, and the same suite again on PostgreSQL 17, the database production runs; the pre-commit workflow's mypy hook stays a lenient pass without those settings. Lighthouse runs on every frontend change, with assertion-level budgets that fail CI, and after every frontend deploy, pipeline or content rebuild, a check holds each page's security headers, the hash-locked CSP included, to `vercel.json` exactly. Each deploy job waits for its own side's quality and test jobs, the security scan and the dependency review; the content-only republish (`rebake-frontend.yml`, daily and on demand) deploys `main`'s tip only after that commit's pipeline push run passed, and runs the build-time checks and the header check.
- **Supply chain treated as an attack surface.** Every GitHub Action is SHA-pinned (not version-tagged), and a pipeline script re-checks each pin against the version comment beside it. Every Python package in the backend image and its two test jobs installs only if its hash matches the committed lockfile — including pip itself; the lint hooks are pinned by version, not hash. Trivy is downloaded directly with a checksum check rather than via the (once-compromised) upstream action.

## Run locally

```bash
# Backend — uv manages the environment from pyproject.toml + uv.lock.
# (requirements.txt is the production lockfile: hash-pinned and compiled
# for the Linux deploy image, not for local installs.)
cd backend && uv sync --extra dev
uv run uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend && npm install && npm run dev
```

Frontend: `http://localhost:3000` — API: `http://localhost:8000/api/docs`

## Deeper reading

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — system design
- [docs/API.md](docs/API.md) — endpoint reference
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — production deployment notes
- [docs/DATABASE_SETUP.md](docs/DATABASE_SETUP.md) — DB configuration
- [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md) — local dev workflow
- [https://dashti.se/colophon](https://dashti.se/colophon) — the site describing its own security posture

## License

Split, deliberately — see [LICENSE](LICENSE) for the exact scope:

- **Code is MIT.** It is published to be read and judged, so take it.
- **Site content is not**: page copy, role descriptions, the colophon, CV data
  (`cv/resume.json`), seed content and photographs are All Rights Reserved.
- **Company and university logos** under `frontend/public/images/` belong to
  their owners and are not the author's to license. Remove them if you fork.
