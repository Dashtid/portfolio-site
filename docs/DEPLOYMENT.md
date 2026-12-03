# Production Deployment

Vercel serves the statically-generated frontend; Fly.io runs the FastAPI
backend next to a Fly Postgres app. Everything deploys from
`.github/workflows/ci-cd.yml` on pushes to `main`; content edits and the
API's OSS list are republished by `rebake-frontend.yml`, which rebuilds
`main`'s tip daily at 04:17 UTC and on a manual dispatch, once that
commit's pipeline push run has passed.

**Production URLs**: <https://dashti.se> (frontend), <https://api.dashti.se> (backend)

---

## Backend (Fly.io)

Configured in `backend/fly.toml`:

| Setting         | Value                                               |
| --------------- | --------------------------------------------------- |
| App name        | `dashti-portfolio-backend`                          |
| Region          | `arn` (Stockholm)                                   |
| Memory / CPU    | 512 MB, 1 shared                                    |
| Port            | 8000                                                |
| Release command | `python -m scripts.migrate` (Alembic, every deploy) |

Migrations run in a Fly release machine before new app machines start, so
a deploy whose migration fails never replaces the running version.

Secrets (set via `fly secrets set`; names only, as `fly secrets list -a
dashti-portfolio-backend` showed them on 2026-10-10): `SECRET_KEY`,
`ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `GITHUB_CLIENT_ID`,
`GITHUB_CLIENT_SECRET`, `GITHUB_REDIRECT_URI`, `ADMIN_GITHUB_ID`,
`GITHUB_OSS_DASHBOARD_PAT`, `GITHUB_TOKEN`, `CORS_ORIGINS`,
`FRONTEND_URL`, `ENVIRONMENT`, `DEBUG`, and `DATABASE_URL` (written by
`flyctl postgres attach`). Each `fly secrets set` restarts the machine,
so it is a deploy. `SENTRY_DSN` is optional and unset, so backend Sentry
is off (see Monitoring). Setting it starts backend reports at once,
without a commit, and /privacy (`frontend/src/views/PrivacyView.vue`)
describes browser reports only, so that page changes first.

Operational commands:

```bash
fly status                                  # machine state
fly logs -a dashti-portfolio-backend        # logs (--follow for live)
fly ssh console                             # shell in the container
curl https://api.dashti.se/api/v1/health    # liveness
```

Ending admin sessions: Sign Out revokes every refresh token the account
holds, and its last access token expires within
`ACCESS_TOKEN_EXPIRE_MINUTES`. Every admin route and every token refresh
check the account's GitHub id against `ADMIN_GITHUB_ID`, so changing that
secret locks the previous account out at once and its session renews no
more. A session ends at most 30 days after its GitHub sign-in
(`SESSION_MAX_AGE` in `backend/app/api/v1/auth.py`). Rotating
`SECRET_KEY` ends every session and changes the keyed IP digest that
the rate-limit and security-event log lines carry; the daily visitor
key of analytics rows does not depend on it.

## Frontend (Vercel)

The deploy job runs `vercel deploy --prod` from Actions; Vercel builds
from source using `vercel.json`'s `buildCommand` (`npm run build:ssg`).
CI env vars only reach that remote build when forwarded explicitly with
`--build-env`: `VITE_APP_VERSION` carries the commit SHA (it becomes the
footer build stamp and the Sentry release tag), and the `SENTRY_*` trio
powers sourcemap upload when set.

Security headers (hash-locked CSP, HSTS on the browser preload list,
which hstspreload.org reported as `preloaded` on 2026-10-20,
X-Content-Type-Options, X-Frame-Options, Permissions-Policy,
Referrer-Policy) live in `frontend/vercel.json` and are served by the
Vercel edge — the backend never sets them for the static site. Before a
pipeline deploy the CSP's hashes are checked three ways: unit tests
recompute each hash from source, `scripts/verify-dist-invariants.mjs`
scans the built pages for uncovered styling, and `scripts/csp-check.mjs`
drives the built bundle under the real policy in a browser. A rebake
(`rebake-frontend.yml`) runs only the build-time scan, at the end of the
Vercel build's `npm run build:ssg`, then the post-deploy header check.

Caching (also `vercel.json`): `/assets/*` one year immutable, `/images/*`
24 h + stale-while-revalidate, `/sw.js` must-revalidate.

---

## CI/CD pipeline

One workflow, `.github/workflows/ci-cd.yml`, with a `changes` filter so
frontend-only and backend-only commits run only their own lane (`cv/**`
rides the frontend lane for the CV scrub guard). Through the `text`
filter, a change to a file at the repository root or under `.github/`,
`cv/`, `docs/` or `scripts/` also runs `backend-quality`, where
`backend/tests/test_tracked_text_ids.py` checks those files for
tracking ids. A change to one of CI's own scripts under `scripts/`
runs `backend-quality`, where their tests live, and deploys no backend:

| Job                 | What it does                                                                                                                                |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `frontend-quality`  | ESLint, vue-tsc, the vitest unit suite (869 tests on 2026-11-30) with coverage floors, vite-ssg build + dist invariants, Codecov              |
| `backend-quality`   | `scripts/check-lock-parity.py` (uv.lock against pyproject.toml's exact pins and both requirements files), hash-pinned install, ruff lint + format, mypy with the settings in `backend/pyproject.toml`, the pytest suite (1927 collected on 2026-11-30) with a 95% coverage floor, Codecov; the mypy hook in `pre-commit.yml` stays a lenient pass without those settings |
| `backend-postgres`  | The same pytest suite on a digest-pinned PostgreSQL 17 service container, through `TEST_DATABASE_URL`, after the same hash-pinned install; the drift test also upgrades an empty database there to Alembic's head. No coverage, no secrets |
| `*-coverage-comment` | Pull requests only: the vitest and pytest coverage comments, in jobs that hold `pull-requests: write` and run no project code         |
| `e2e-tests`         | Playwright (chromium) against the built dist — functional, visual-regression and the enforced-CSP check                                     |
| `lighthouse`        | LHCI budgets: all four category scores and the script and total byte budgets are hard errors (`.github/lighthouse/lighthouserc.json`)       |
| `vercel-cli`        | Pull requests only: the deploy jobs' Vercel CLI install and version check (`scripts/vercel-cli/install.sh`), with no secrets                |
| `security-scan`     | Trivy filesystem scan (checksum-verified binary), action-pin audit, TruffleHog scan of the pushed or PR commits for live-verified secrets   |
| `dependency-review` | Blocks PRs, and the deploys of a push to `main`, that introduce vulnerable or denied-licence dependencies (that push only; see below)      |
| `deploy-frontend`   | Vercel CLI deploy, gated on quality + e2e + lighthouse + security-scan (+ dependency-review when it runs), then `scripts/check-live-headers.py` holds the live headers of three pages to `vercel.json` |
| `deploy-backend`    | `flyctl deploy --remote-only`, gated on backend-quality + backend-postgres + security-scan (+ dependency-review when it runs); frontend deploys serialize behind it so the SSG bake never reads a mid-rollout API |

Only `main` deploys: each deploy job, and the rebake, checks the ref. A
branch cut before the rebake got that check keeps its own copy of
`rebake-frontend.yml` without it, and only a main-only deployment branch
policy on the production environment covers such a branch. A rebake also
deploys only `main`'s tip, after that commit's pipeline push run passed:
its `gate` job waits up to 25 minutes for a run in progress or not yet
listed, and a failed run or a newer tip on `main` skips the deploy. The
`rebake` job reads `main`'s tip again right before it deploys and fails
unless that is still its commit, because a re-run of that job alone
reuses the gate's answer.

On a push the `changes` job also filters the range from each lane's last
successful deploy, which `scripts/deployed-commits.py` reads from the
production environment's deployment records, so a lane whose deploy
failed, was skipped or never ran checks and deploys again with the next
push.

That catch-up does not repeat a push's dependency review. The review,
like the TruffleHog scan in `security-scan`, covers only the commits the
push added, so a failed review stops the deploys of that push alone: the
next push, even a docs-only one, reviews only its own commits, and its
catch-up deploys the tree with the flagged dependency. Fix the
dependency in that next push. An advisory accepted instead belongs in
the action's `allow-ghsas` list, where the acceptance is on record.

The installs in `backend-quality` and `backend-postgres` use
`--require-hashes` against the committed lockfiles — including a
hash-pinned bootstrap of pip itself (`requirements-pip.txt`) — and
`pre-commit.yml` installs pre-commit itself the same way
(`.github/pre-commit-requirements.txt`); the hook environments
pre-commit then builds are pinned by version, not hash.
`requirements.txt` is compiled from `pyproject.toml` for the Linux deploy
image (`--python-platform x86_64-unknown-linux-gnu`); regenerating it on
another platform silently drops platform-markered packages like uvloop,
so keep the flags.

Supporting workflows:

| Workflow              | Trigger                     | Purpose                                                                                                      |
| --------------------- | --------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `codeql.yml`          | push / PR + weekly          | CodeQL SAST for JS/TS, Python and the Actions workflows                                                      |
| `scorecard.yml`       | push + weekly               | OpenSSF Scorecard                                                                                            |
| `image-scan.yml`      | Dockerfile change + weekly  | grype scan of the backend base image: Debian packages and CPython                                            |
| `pre-commit.yml`      | push / PR                   | The shared pre-commit hook set against the full tree                                                         |
| `db-backup.yml`       | nightly 03:30 UTC           | Postgres dump, encrypted to a public key before storage                                                      |
| `restore-drill.yml`   | quarterly (Jan/Apr/Jul/Oct) | Files a restore-checklist issue — backups are rehearsed, not assumed                                         |
| `rebake-frontend.yml` | daily 04:17 UTC + manual    | Re-bakes `main`'s tip once its pipeline push run passed, so CMS edits and the OSS list reach the baked pages |

---

## Monitoring

- **Fly health checks**: `[[http_service.checks]]` in `backend/fly.toml`
  GETs `/api/v1/health/ready` every 30 s. It runs a `SELECT 1`, so a
  database outage fails the check, not only a dead process.
- **Uptime**: UptimeRobot watches `https://dashti.se` and
  `HEAD /api/v1/health/ready` from outside Fly, and emails the owner on
  DOWN and again on UP. It caught the 2026-10-16 Postgres crash, when the
  API was not ready for about 16 minutes (DOWN 18:01, UP 18:17 UTC). The
  repository's own
  `uptime.yml` probe was retired on 2026-10-20: GitHub ran its hourly
  schedule once between 17:00 and 20:00 UTC that day, so it never saw
  that outage.
- **Certificates**: every Monday `security-txt-expiry.yml` also reads the
  TLS certificates of `dashti.se`, `www.dashti.se` and `api.dashti.se`,
  and fails once one has less than a quarter of its lifetime left (22.5
  days of a 90-day certificate). Vercel and Fly renew with about a third
  left, so a failure means a renewal has stalled.
- **Production commit**: the same weekly workflow reads the commit in the
  footer of `https://dashti.se/` and fails when `frontend/` on `main`
  differs from it. The catch-up reads only GitHub's deployment records,
  so it misses a rollback in the Vercel dashboard, a deploy from outside
  the pipeline and a failed deploy that no later push retried. After a
  failed deploy, re-run the failed jobs of that CI/CD Pipeline push run,
  whose `deploy-frontend` then deploys; after a rollback or an outside
  deploy, run `rebake-frontend.yml`, which deploys `main`'s frontend
  again once `main`'s tip has passed its pipeline push run. The API
  states no commit, so its half has no such check.
- **OSS list**: the same weekly workflow fails when the profile README's
  `oss.toml` (`Dashtid/Dashtid`) lists a repository missing from
  `TRACKED_REPOS` (`backend/app/services/oss_queries.py`), when a pull
  request that GitHub's search lists as merged by `GITHUB_USERNAME` in a
  tracked repository more than 24 hours ago is not in the API's
  `/api/v1/oss/contributions`, or when a row there merged more than 48
  hours ago has no link on `https://dashti.se/`. A row GitHub does not
  list is a warning only: the API keeps merged rows after a repository
  leaves `TRACKED_REPOS`.
- **Sentry**: live on the **frontend**. The `VITE_SENTRY_DSN` GitHub
  secret (set 2026-08-16) is forwarded with `--build-env` by `ci-cd.yml`
  and `rebake-frontend.yml`; without it the whole init is
  dead-code-eliminated at build. Release `portfolio-frontend@<sha12>`,
  tracing at a 10% sample, no session replay, and a `beforeSend` that
  drops errors raised only by code the site never shipped (browser
  automation, extensions, userscripts; see
  `frontend/src/utils/sentryForeignCode.ts`). Stack traces arrive
  minified: no `SENTRY_AUTH_TOKEN` secret is set, so no sourcemaps are
  uploaded. The **backend** is **not** reporting: the Fly app has no
  `SENTRY_DSN` secret (checked 2026-10-10 with `fly secrets list`), and
  `backend/app/main.py` starts Sentry only when `SENTRY_DSN` is set and
  `ERROR_TRACKING_ENABLED` is true (its default).
- **Metrics**: `/api/v1/metrics/*` (admin-gated) returns request counts,
  response times and error rates per endpoint.
- **Security events**: the backend writes one JSON log line per
  authentication decision on the `app.security` logger, named in its
  `event` field: `auth.login_success`, `auth.login_refused`,
  `auth.login_failed`, `auth.oauth_state_rejected`,
  `auth.refresh_superseded`, `auth.refresh_reuse_detected`,
  `auth.refresh_cross_user`, `auth.session_expired`, `auth.logout`,
  `auth.admin_denied` and `admin.metrics_reset`. A refresh-token reuse
  that revoked live sessions and a cross-user refresh are ERROR. They
  appear in `fly logs`, and the admin Metrics page counts each event since
  the last restart or metrics reset.

## Troubleshooting

| Issue                                 | First move                                                                                                                                            |
| ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| 502 Bad Gateway                       | `fly status` / `fly logs`; restart with `fly apps restart dashti-portfolio-backend`                                                                   |
| CORS errors                           | Verify `CORS_ORIGINS` in backend config                                                                                                               |
| OAuth failure                         | Check `GITHUB_CLIENT_ID` and the callback URL                                                                                                         |
| Stale public content after a CMS edit | Pages are baked at build time: run `rebake-frontend.yml` or wait for its daily run; either deploys once `main`'s tip has passed its pipeline push run |
