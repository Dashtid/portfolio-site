# Security Policy

## Reporting a Vulnerability

Please report privately. Do not open a public GitHub issue.

**Preferred — GitHub private vulnerability reporting:**
[open a draft advisory](https://github.com/Dashtid/portfolio-site/security/advisories/new).
It is enabled on this repository, it is private until published, and it gives
you a thread you can see rather than a mail you cannot tell arrived.

**Alternative:** a direct message on
[LinkedIn](https://www.linkedin.com/in/david-dashti/).

> [!] `security@dashti.se` does not work: the domain receives no mail. Copies
> of `security.txt` saved before 2026-11-06 may still list it.

Include in your report:

- A description of the issue and the potential impact
- Steps to reproduce, or a proof-of-concept where possible
- Any relevant version, branch, or commit information

You can expect an initial acknowledgement within a few business days.
If the report is valid, a fix will be prepared on a private branch and
disclosed publicly together with the patch release.

## Scope

This repository powers a personal portfolio site, not a product. Reports
are welcome for:

- The frontend (`frontend/`) — Vue 3 application deployed to Vercel
- The backend (`backend/`) — FastAPI service deployed to Fly.io
- The CI/CD configuration (`.github/workflows/`)

The live site is **[dashti.se](https://dashti.se)** and the backend API is at
`api.dashti.se`.

## Out of Scope

- Vulnerabilities in third-party services this site uses (Vercel, Fly.io,
  GitHub OAuth, ipapi.co) — please report those upstream.
- Social engineering attempts.
- Denial-of-service issues that require an unrealistic traffic profile
  for a single-author portfolio site.

## Supported Versions

Only the current `main` branch is supported. Older versions are not patched.

## Accepted Dependency-Audit Residuals

What the scanners report, or cannot see, and why it is accepted. Checked
**2026-12-27**; earlier reviews are in this file's git history.

This covers the advisories that GitHub's database links to a package, which
`npm audit` and Dependabot read. Any other has an entry when the package is in
the deployed site or the API.

`npm audit` lists **7 entries for four advisories**, all in the minimatch
and glob entry, and `npm audit --omit=dev` lists **none**. npm adds an entry
for every package that depends on a vulnerable one, so count advisories, not
entries: group `npm audit --json` by `via`.

### FastAPI — slow matching of many parameter names (bounded)

- [GHSA-f56c-v883-vx8r](https://github.com/fastapi/fastapi/security/advisories/GHSA-f56c-v883-vx8r),
  high: a request with thousands of parameter names costs quadratic time. It
  covers FastAPI 0.136.3 and is fixed in 0.163.2. Dependabot does not report
  it, because GitHub's database does not hold it.
- `backend/pyproject.toml` holds FastAPI below 0.137, because slowapi 0.1.10
  stops applying its default rate limits from that release on.
- What bounds it here: the API answers 414 to a query string over 2,048 bytes
  (`MAX_QUERY_LENGTH` in `backend/app/main.py`), starlette refuses a form with
  more than 1,000 fields, and no route declares a header parameter.
- **Re-check trigger:** a slowapi release that works with FastAPI 0.137, or a
  different rate limiter.

### Shipped packages — advisories Dependabot does not report (accepted)

- httpx 0.29.0, [GHSA-f8mw-528c-5fc8](https://github.com/advisories/GHSA-f8mw-528c-5fc8),
  high, and [GHSA-43xr-r7wq-4q5v](https://github.com/advisories/GHSA-43xr-r7wq-4q5v),
  medium; httpx2 2.18.1,
  [GHSA-wwwj-544w-g5v6](https://github.com/pydantic/httpx2/security/advisories/GHSA-wwwj-544w-g5v6)
  and
  [GHSA-h5wf-h55x-73m2](https://github.com/pydantic/httpx2/security/advisories/GHSA-h5wf-h55x-73m2),
  medium: a server's crafted answer exhausts the client's memory. The API sends
  requests only to github.com, api.github.com and ipapi.co with them.
- anyio 4.16.0,
  [GHSA-g36m-r6gw-cj73](https://github.com/agronholm/anyio/security/advisories/GHSA-g36m-r6gw-cj73),
  high: `run_process()` and `open_process()` run a command given as a path
  object through a shell. Neither the API nor a package it installs does that.
- python-dotenv 1.2.4,
  [GHSA-3f4c-pq79-c39p](https://github.com/theskumar/python-dotenv/security/advisories/GHSA-3f4c-pq79-c39p),
  high: the output of `dotenv list --format=shell` can carry commands. Nothing
  here runs that tool.
- axios 1.22.0,
  [GHSA-5gxj-9r28-x6r4](https://github.com/axios/axios/security/advisories/GHSA-5gxj-9r28-x6r4),
  medium: its Fetch adapter can skip `maxContentLength` for a `data:` URL. The
  site sets neither that limit nor that adapter, and calls only its own API.
- **Re-check trigger:** httpx2 2.18.2 and python-dotenv 1.2.5 hold the fixes.
  uv takes only releases at least seven days old (`exclude-newer` in
  `backend/pyproject.toml`), so they can be locked from 2026-12-30 and
  2027-01-02. httpx, anyio and axios have no fixed release yet.

### minimatch and glob — denial of service and wrong matches (accepted)

| Advisory                                                                 | Covers here      | Needs                          | Fixed in |
| ------------------------------------------------------------------------ | ---------------- | ------------------------------ | -------- |
| [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) | minimatch 10.2.6 | a pattern with `..`            | 11.0.1   |
| [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) | minimatch 10.2.6 | a name given to `escape()`     | 11.0.8   |
| [GHSA-qxr8-q827-836c](https://github.com/advisories/GHSA-qxr8-q827-836c) | glob 13.0.7      | an `ignore` pattern            | 14.0.6   |
| [GHSA-3g3m-2fjr-6pw4](https://github.com/advisories/GHSA-3g3m-2fjr-6pw4) | glob 11.1.0      | a caller with an `AbortSignal` | 13.0.7   |

- All three copies are development dependencies. `workbox-build` 7.4.1 runs
  glob 11.1.0, on minimatch 10.2.6, during `build:ssg`. Its patterns are the
  literals in `frontend/vite.config.ts` and two names the package adds, and it
  passes no signal. File names are matched against them, never compiled.
- glob 13.0.7, and the one caller of minimatch 10.2.6's `escape()`, load only
  in `js-beautify`'s command-line tool, which nothing here runs.
- No fixed release fits: `workbox-build` asks for `glob ^11.0.1`,
  `js-beautify` 2.0.3 for `glob ^13.0.6`, `editorconfig` 3.0.2 for
  `minimatch ~10.2.4`. Forcing minimatch 11 breaks the build: glob 11 matches
  a wildcard segment only as a `RegExp`, which minimatch 11 replaced, so the
  service worker's precache loses all entries but one.
- [`frontend/osv-scanner.toml`](frontend/osv-scanner.toml) lists all four
  until 2027-02-24, so OpenSSF Scorecard's Vulnerabilities check does not
  count them before then.
- Sentry's build plugin loads glob 14.0.9, whose bundle inlines older copies
  of minimatch and brace-expansion that no scanner sees. It compiles patterns
  only when `SENTRY_AUTH_TOKEN` is set: the plugin's own, the build's output
  paths and one literal in `frontend/vite.config.ts`.
- **Re-check trigger:** a `workbox-build` or `js-beautify` release that asks
  for a newer glob, or 2027-02-24.

### Lighthouse action — bundled packages no scanner reads (accepted)

- `treosh/lighthouse-ci-action` 13.9.0 ships its own `node_modules`. By name
  and version, OSV listed 47 advisories over 10 of its 378 packages on
  2026-12-27.
- The job that runs it holds no secret and a read-only token, and it loads
  this repository's own build on `127.0.0.1`.
- **Re-check trigger:** every bump of the action.

### Scorecard image — a tag the action's commit pin does not fix (accepted)

- `scorecard.yml` pins `ossf/scorecard-action` by commit, but the action
  itself runs `ghcr.io/ossf/scorecard-action:v2.6.0`, a tag. The workflow
  records that tag's digest in an `# image:` comment, and its `image-pin` job
  fails unless ghcr.io still serves it. `security-scan` runs the same check
  on every push to `main` and every pull request into it.
- What is left: an image pushed to the tag in the minutes between that job
  and the analysis would run with `id-token: write`, `security-events: write`
  and read access to the code. The job holds no repository secret.
- A step that names the image by digest is no way out while `publish_results`
  is on: the results API behind the README badge accepts only the action or
  an image by tag.
- **Re-check trigger:** an action release that names its image by digest, or
  a results API that accepts one.

### Vercel CLI — a prebuilt binary, locked by its hash (accepted)

- Both production deploy paths run the CLI from `scripts/vercel-cli`. Its
  lock holds one package, `@vercel/vc-native-linux-x64` 69.6.0, with a sha512
  hash, no dependencies and no install script. `install.sh` installs it with
  `npm ci --ignore-scripts` outside the checkout and fails unless it prints
  the locked version.
- The binary packs the CLI's own JavaScript, and no scanner sees which
  packages that includes. Accepted because deploys need a current CLI (Vercel
  refuses old ones) and its bytes change only through a bump of the lock.
- **Re-check trigger:** every bump. The `vercel-cli` job runs `install.sh` on
  the pull request, without secrets, and the lock must still hold one package.

### Backend base image — scanned weekly, gating no deploy (accepted)

- `image-scan.yml` runs grype over the base that `backend/Dockerfile` pins by
  digest: every Monday, on changes to the Dockerfile or the workflow, and by
  hand. High and Critical matches that have a fix go to code scanning and
  fail the run. It is grype because Trivy's image scan lists no CPython for
  this image.
- No deploy waits for it. A red run asks for a newer digest, which holding a
  deploy back would not bring, and it must not block unrelated pull requests.
- `python:3.15-slim` at `614f3605` (CPython 3.15.3 on Debian 13.8) had no
  High or Critical match with a fix on 2026-12-27, and eight lower ones in
  CPython that grype lists as fixed in 3.16.
- **Re-check trigger:** a red run. Move both `FROM` lines to the newest index
  of the tag that is at least seven days old.
