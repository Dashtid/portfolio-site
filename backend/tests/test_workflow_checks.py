"""The Python that scheduled workflows run inline, run here against fakes.

A step that runs `python3 - <<'PY'` is read from its workflow file and run in
this process with the network replaced, so each check is tested as CI runs it.
"""

import datetime
import email.message
import io
import json
import socket
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Self

import pytest
import yaml

from app.services.oss_queries import GITHUB_USERNAME, TRACKED_REPOS

WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"
DAY = 86400
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _steps(workflow: str) -> list[dict[str, Any]]:
    jobs = yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))["jobs"]
    return [step for job in jobs.values() for step in job["steps"]]


def _step(workflow: str, name: str) -> dict[str, Any]:
    [step] = [step for step in _steps(workflow) if step.get("name") == name]
    return step


def _heredoc(step: dict[str, Any]) -> str:
    """The Python of a step whose whole run is `python3 - [args] <<'PY'` ... `PY`."""
    head, _, rest = step["run"].partition("<<'PY'\n")
    body, end, tail = rest.partition("\nPY\n")
    assert head.startswith("python3 - "), step["name"]
    assert end, step["name"]
    assert not tail.strip(), step["name"]
    return body


def _run(step: dict[str, Any], argv: list[str], monkeypatch: pytest.MonkeyPatch) -> int:
    """Run a step's Python with `argv` and return its exit code."""
    monkeypatch.setattr(sys, "argv", ["-", *argv])
    try:
        exec(compile(_heredoc(step), step["name"], "exec"), {"__name__": "__main__"})
    except SystemExit as stop:
        assert isinstance(stop.code, int)
        return stop.code
    return 0


def _errors(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("::error::")]


TLS = ("security-txt-expiry.yml", "Check the TLS certificates")
HOSTS = ["dashti.se", "www.dashti.se", "api.dashti.se"]
VERCEL = "check the Vercel project's Domains settings"
FLY = "check `fly certs show api.dashti.se`"


def _cert_time(seconds: float) -> str:
    """A date as getpeercert() gives it, e.g. 'Jan  8 23:45:38 2027 GMT'."""
    t = time.gmtime(seconds)
    clock = f"{t.tm_hour:02d}:{t.tm_min:02d}:{t.tm_sec:02d}"
    return f"{MONTHS[t.tm_mon - 1]} {t.tm_mday:2d} {clock} {t.tm_year} GMT"


def _cert(days_left: float, lifetime: float = 90) -> dict[str, str]:
    not_after = time.time() + days_left * DAY
    return {"notBefore": _cert_time(not_after - lifetime * DAY), "notAfter": _cert_time(not_after)}


class _Peer:
    """A connected socket; after the handshake it holds the peer's certificate."""

    def __init__(self, cert: dict[str, str] | None = None) -> None:
        self.cert = cert

    def __enter__(self) -> "_Peer":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def getpeercert(self) -> dict[str, str] | None:
        return self.cert


class _Network:
    """socket.create_connection and ssl.create_default_context, answered per host."""

    def __init__(self, answers: dict[str, dict[str, str] | Exception]) -> None:
        self.answers = answers
        self.calls: list[tuple[str, object]] = []

    def create_connection(self, address: tuple[str, int], timeout: float) -> _Peer:
        self.calls.append(("connect", (address, timeout)))
        return _Peer()

    def create_default_context(self, *args: object, **kwargs: object) -> "_Network":
        self.calls.append(("context", (args, kwargs)))
        return self

    def wrap_socket(self, sock: _Peer, server_hostname: str) -> _Peer:
        self.calls.append(("handshake", server_hostname))
        answer = self.answers[server_hostname]
        if isinstance(answer, Exception):
            raise answer
        return _Peer(answer)


def _check_tls(
    monkeypatch: pytest.MonkeyPatch, answers: dict[str, dict[str, str] | Exception]
) -> tuple[int, _Network]:
    network = _Network(answers)
    monkeypatch.setattr(socket, "create_connection", network.create_connection)
    monkeypatch.setattr(ssl, "create_default_context", network.create_default_context)
    return _run(_step(*TLS), [], monkeypatch), network


def test_the_tls_check_runs_even_when_the_security_txt_check_failed() -> None:
    names = [step.get("name") for step in _steps(TLS[0])]
    assert names.index(TLS[1]) > names.index("Check both live copies")
    assert _step(*TLS)["if"] == "${{ !cancelled() }}"


def test_each_host_gets_a_verified_handshake_under_its_own_name(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    code, network = _check_tls(monkeypatch, {host: _cert(60) for host in HOSTS})
    out = capsys.readouterr().out
    assert code == 0
    assert _errors(out) == []
    # One default context, which verifies the chain and the host name.
    assert network.calls[0] == ("context", ((), {}))
    assert [call for call in network.calls if call[0] != "context"] == [
        call for host in HOSTS for call in (("connect", ((host, 443), 15)), ("handshake", host))
    ]
    for host in HOSTS:
        assert f"\n{host}: valid until " in f"\n{out}"


@pytest.mark.parametrize(
    ("days_left", "lifetime", "fails"),
    [(23, 90, False), (22, 90, True), (17, 64, False), (15, 64, True)],
)
def test_a_certificate_fails_with_under_a_quarter_of_its_lifetime_left(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    days_left: float,
    lifetime: float,
    fails: bool,
) -> None:
    answers: dict[str, dict[str, str] | Exception] = {host: _cert(60) for host in HOSTS}
    answers["api.dashti.se"] = _cert(days_left, lifetime)
    code, _ = _check_tls(monkeypatch, answers)
    errors = _errors(capsys.readouterr().out)
    assert code == int(fails)
    if fails:
        [error] = errors
        assert error.startswith("::error::api.dashti.se: ")
        assert f"under a quarter of its {lifetime}-day lifetime" in error
        assert error.endswith(FLY)
    else:
        assert errors == []


@pytest.mark.parametrize(
    "failure",
    [
        ssl.SSLCertVerificationError(1, "certificate has expired"),
        TimeoutError("timed out"),
        OSError("Name or service not known"),
    ],
)
def test_a_failed_connection_is_reported_and_the_other_hosts_still_checked(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], failure: Exception
) -> None:
    answers: dict[str, dict[str, str] | Exception] = {host: _cert(60) for host in HOSTS}
    answers["www.dashti.se"] = failure
    code, network = _check_tls(monkeypatch, answers)
    out = capsys.readouterr().out
    assert code == 1
    assert _errors(out) == [f"::error::www.dashti.se: {failure} - {VERCEL}"]
    assert [call[1] for call in network.calls if call[0] == "handshake"] == HOSTS
    assert "\ndashti.se: valid until " in f"\n{out}"
    assert "\napi.dashti.se: valid until " in out


FILTER = ("image-scan.yml", "Keep the High and Critical matches")
GATE = ("image-scan.yml", "Fail while a High or Critical match has a fix")


def _sarif(*levels: str) -> dict[str, Any]:
    """A grype-shaped SARIF report with one result per level, in order."""
    results = [
        {"ruleId": f"CVE-2026-{n}-pkg", "level": level, "message": {"text": f"match {n}"}}
        for n, level in enumerate(levels, 1)
    ]
    rules = [{"id": result["ruleId"]} for result in results]
    return {
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "grype", "rules": rules}}, "results": results}],
    }


def _filter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, report: dict[str, Any]
) -> dict[str, Any]:
    source, target = tmp_path / "grype.sarif", tmp_path / "high.sarif"
    source.write_text(json.dumps(report), encoding="utf-8")
    assert _run(_step(*FILTER), [str(source), str(target)], monkeypatch) == 0
    kept: dict[str, Any] = json.loads(target.read_text(encoding="utf-8"))
    return kept


def test_only_high_and_critical_matches_go_to_code_scanning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = _sarif("error", "warning", "note", "error")
    kept = _filter(tmp_path, monkeypatch, report)
    [run] = kept["runs"]
    # grype's SARIF level is "error" for High and Critical, "warning" for Medium.
    assert [result["ruleId"] for result in run["results"]] == ["CVE-2026-1-pkg", "CVE-2026-4-pkg"]
    assert run["tool"] == report["runs"][0]["tool"]
    assert kept["version"] == report["version"]


def test_the_gate_fails_on_each_kept_match_and_passes_without_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    high = tmp_path / "high.sarif"
    high.write_text(json.dumps(_sarif("error", "error")), encoding="utf-8")
    assert _run(_step(*GATE), [str(high)], monkeypatch) == 1
    errors = _errors(capsys.readouterr().out)
    assert [error.split(" - ")[0] for error in errors] == [
        "::error::CVE-2026-1-pkg: match 1",
        "::error::CVE-2026-2-pkg: match 2",
    ]
    assert all("FROM lines of backend/Dockerfile" in error for error in errors)

    high.write_text(json.dumps(_sarif()), encoding="utf-8")
    assert _run(_step(*GATE), [str(high)], monkeypatch) == 0
    assert _errors(capsys.readouterr().out) == []


def test_medium_and_low_matches_alone_leave_the_gate_open(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _filter(tmp_path, monkeypatch, _sarif("warning", "note"))
    assert _run(_step(*GATE), [str(tmp_path / "high.sarif")], monkeypatch) == 0
    assert _errors(capsys.readouterr().out) == []


COMMIT = ("security-txt-expiry.yml", "Check that production serves main's frontend")
SHORT = "b5f4fe6"
FULL = SHORT + "0" * 33
HEAD = "c" * 40
# A failed deploy fails its push run, which the rebake's gate then skips.
REDEPLOY = (
    "re-run the failed jobs of main's CI/CD Pipeline push run if it failed; otherwise"
    " run rebake-frontend.yml, which deploys main's frontend once that run has passed"
)


def _page(*commits: str) -> bytes:
    """The home page with one footer build stamp per commit, as the build renders it."""
    stamps = "".join(
        '<p class="build-stamp"> Build <a href="https://github.com/Dashtid/portfolio-site/'
        f'commit/{commit}" target="_blank" rel="noopener noreferrer">{commit}</a></p>'
        for commit in commits
    )
    return f"<html><body><footer>{stamps}</footer></body></html>".encode()


class _Response:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self) -> bytes:
        return self.body


class _Site:
    """urllib.request.build_opener, answering every request with one page or error."""

    def __init__(self, answer: bytes | Exception) -> None:
        self.answer = answer
        self.handlers: tuple[Any, ...] = ()
        self.requests: list[tuple[str, float]] = []

    def build_opener(self, *handlers: Any) -> "_Site":
        self.handlers = handlers
        return self

    def open(self, request: urllib.request.Request, timeout: float) -> _Response:
        self.requests.append((request.full_url, timeout))
        if isinstance(self.answer, Exception):
            raise self.answer
        return _Response(self.answer)


class _Git:
    """subprocess.run for the step's git commands, answered from its settings."""

    def __init__(self, resolves: bool = True, diff: int = 0) -> None:
        self.resolves, self.diff = resolves, diff
        self.calls: list[list[str]] = []

    def run(self, args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert args[0] == "git"
        command = list(args[1:])
        self.calls.append(command)
        if command[:3] == ["rev-parse", "--verify", "--quiet"]:
            found = f"{FULL}\n" if self.resolves else ""
            return subprocess.CompletedProcess(args, 0 if self.resolves else 1, found, "")
        if command == ["rev-parse", "HEAD"]:
            return subprocess.CompletedProcess(args, 0, f"{HEAD}\n", "")
        assert command[0] == "diff", command
        stderr = "fatal: bad object" if self.diff > 1 else ""
        return subprocess.CompletedProcess(args, self.diff, "", stderr)


def _check_commit(
    monkeypatch: pytest.MonkeyPatch, answer: bytes | Exception, git: _Git
) -> tuple[int, _Site]:
    site = _Site(answer)
    monkeypatch.setattr(urllib.request, "build_opener", site.build_opener)
    monkeypatch.setattr(subprocess, "run", git.run)
    return _run(_step(*COMMIT), [], monkeypatch), site


def test_the_commit_check_runs_weekly_on_full_history_with_read_access() -> None:
    workflow = yaml.safe_load((WORKFLOWS / COMMIT[0]).read_text(encoding="utf-8"))
    assert "schedule" in workflow.get("on", workflow.get(True))
    job = workflow["jobs"]["frontend-commit"]
    assert job["permissions"] == {"contents": "read"}
    [checkout] = [step for step in job["steps"] if "uses" in step]
    assert checkout["uses"].startswith("actions/checkout@")
    assert checkout["with"] == {"fetch-depth": 0, "persist-credentials": False}
    assert "secrets." not in yaml.safe_dump(job)


def test_the_commit_check_passes_when_main_has_the_served_frontend(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    git = _Git()
    code, site = _check_commit(monkeypatch, _page(SHORT), git)
    out = capsys.readouterr().out
    assert (code, _errors(out)) == (0, [])
    assert site.requests == [("https://dashti.se/", 15)]
    # A redirect is reported as an error instead of being followed.
    [handler] = site.handlers
    assert handler().redirect_request(None, None, 308, "Moved", {}, "https://x.test/") is None
    assert git.calls == [
        ["rev-parse", "--verify", "--quiet", f"{SHORT}^{{commit}}"],
        ["rev-parse", "HEAD"],
        ["diff", "--quiet", FULL, HEAD, "--", "frontend"],
    ]
    assert f"serves {SHORT}; frontend/ is the same on main at ccccccc" in out


@pytest.mark.parametrize(
    ("answer", "git", "problem"),
    [
        (_page(SHORT), _Git(diff=1), f"serves {SHORT}, and frontend/ differs from it on main"),
        (_page(SHORT), _Git(resolves=False), "a commit this repository's history does not resolve"),
        (_page(SHORT), _Git(diff=128), f"git diff {SHORT} ccccccc failed: fatal: bad object"),
        (_page(), _Git(), "expected one footer build stamp, found []"),
        (_page(SHORT, "1234567"), _Git(), "expected one footer build stamp, found ['1234567',"),
        (urllib.error.URLError("timed out"), _Git(), "https://dashti.se/: <urlopen error"),
    ],
)
def test_the_commit_check_fails_when_main_has_moved_on_or_the_stamp_is_unusable(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answer: bytes | Exception,
    git: _Git,
    problem: str,
) -> None:
    code, _ = _check_commit(monkeypatch, answer, git)
    [error] = _errors(capsys.readouterr().out)
    assert code == 1
    assert problem in error
    assert error.endswith(f" - {REDEPLOY}")


DATE = ("security-txt-expiry.yml", "Warn when the colophon's verification date passes 90 days")
COLOPHON = WORKFLOWS.parents[1] / "frontend" / "src" / "views" / "ColophonView.vue"
MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
TODAY = datetime.date(2026, 11, 30)
RECHECK = "re-check the page's claims against the live site and the repository"


class _Clock(datetime.datetime):
    """datetime.datetime with now() at 06:00 UTC on TODAY, the schedule's hour."""

    @classmethod
    def now(cls, tz: datetime.tzinfo | None = None) -> Self:
        return cls(TODAY.year, TODAY.month, TODAY.day, 6, tzinfo=datetime.UTC)


def _days_before_today(days: int) -> str:
    """A date `days` before TODAY, written the way the colophon writes VERIFIED_ON."""
    day = TODAY - datetime.timedelta(days=days)
    return f"{day.day} {MONTH_NAMES[day.month - 1]} {day.year}"


def _colophon(tmp_path: Path, *literals: str) -> Path:
    """A ColophonView.vue with one VERIFIED_ON line per literal."""
    page = tmp_path / "ColophonView.vue"
    lines = "".join(f"const VERIFIED_ON = '{literal}'\n" for literal in literals)
    page.write_text(f'<script setup lang="ts">\n{lines}</script>\n', encoding="utf-8")
    return page


def _check_date(monkeypatch: pytest.MonkeyPatch, page: Path) -> int:
    monkeypatch.setattr(datetime, "datetime", _Clock)
    return _run(_step(*DATE), [str(page)], monkeypatch)


def test_the_date_check_reads_the_colophon_whatever_the_commit_check_found() -> None:
    workflow = yaml.safe_load((WORKFLOWS / DATE[0]).read_text(encoding="utf-8"))
    names = [step.get("name") for step in workflow["jobs"]["frontend-commit"]["steps"]]
    assert names.index(DATE[1]) > names.index(COMMIT[1])
    step = _step(*DATE)
    assert step["if"] == "${{ !cancelled() }}"
    # The job's checkout is the step's working directory.
    head = step["run"].partition(" <<'PY'\n")[0]
    assert head == "python3 - frontend/src/views/ColophonView.vue"
    assert COLOPHON.is_file()


def test_the_date_check_reads_the_literal_the_page_carries(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # Under the fixed clock, so the page's date growing old fails the weekly
    # run and ColophonView.spec, not this test.
    code = _check_date(monkeypatch, COLOPHON)
    out = capsys.readouterr().out
    assert (code, _errors(out)) == (0, [])
    assert f"{COLOPHON}: VERIFIED_ON 20" in out


@pytest.mark.parametrize(("days", "fails"), [(0, False), (90, False), (91, True), (400, True)])
def test_the_date_check_fails_once_the_date_is_more_than_90_days_old(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    days: int,
    fails: bool,
) -> None:
    page = _colophon(tmp_path, _days_before_today(days))
    code = _check_date(monkeypatch, page)
    out = capsys.readouterr().out
    verified = TODAY - datetime.timedelta(days=days)
    assert f"{page}: VERIFIED_ON {verified.isoformat()}, {days} days ago" in out
    errors = _errors(out)
    assert code == int(fails)
    if fails:
        [error] = errors
        assert error.startswith(f"::error::{page}: VERIFIED_ON is {days} days old")
        assert f"more than 90 - {RECHECK}" in error
    else:
        assert errors == []


@pytest.mark.parametrize(
    ("literals", "problem"),
    [
        ((), "expected one VERIFIED_ON literal, found 0"),
        (("1 May 2026", "2 May 2026"), "expected one VERIFIED_ON literal, found 2"),
        (("4 Sept 2026",), "VERIFIED_ON '4 Sept 2026' is not 'D Month YYYY'"),
        (("4 september 2026",), "VERIFIED_ON '4 september 2026' is not 'D Month YYYY'"),
        (("2026-11-30",), "VERIFIED_ON '2026-11-30' is not 'D Month YYYY'"),
        (("31 April 2026",), "VERIFIED_ON '31 April 2026' names no such day"),
    ],
)
def test_the_date_check_fails_on_a_literal_it_cannot_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    literals: tuple[str, ...],
    problem: str,
) -> None:
    page = _colophon(tmp_path, *literals)
    code = _check_date(monkeypatch, page)
    out = capsys.readouterr().out
    assert code == 1
    assert _errors(out) == [f"::error::{page}: {problem}"]


def test_the_date_check_fails_when_the_page_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "ColophonView.vue"
    code = _check_date(monkeypatch, missing)
    [error] = _errors(capsys.readouterr().out)
    assert code == 1
    assert error.startswith(f"::error::{missing}: ")


REBAKE_GATE = ("rebake-frontend.yml", "Wait for this commit's CI/CD Pipeline push run")
REPOSITORY = "Dashtid/portfolio-site"
TIP_SHA = "0123456789ab" + "c" * 28
NEWER_SHA = "fedcba987654" + "e" * 28
GH_TOKEN = "sentinel-token-of-these-tests"
RUNS_QUERY = f"head_sha={TIP_SHA}&event=push&per_page=10"
RUNS_ENDPOINT = f"repos/{REPOSITORY}/actions/workflows/ci-cd.yml/runs?{RUNS_QUERY}"
TIP_ENDPOINT = f"repos/{REPOSITORY}/commits/main"
GH_OPTIONS = {"check": False, "capture_output": True, "text": True, "timeout": 30}
PIPELINE_RUN = "the CI/CD Pipeline push run for 0123456789ab"


def _runs(
    *states: tuple[str | None, str | None], sha: str = TIP_SHA, event: str = "push"
) -> list[dict[str, Any]]:
    """Runs of ci-cd.yml for `sha`, newest first, one per (status, conclusion)."""
    return [
        {
            "id": 900 - n,
            "status": status,
            "conclusion": conclusion,
            "head_sha": sha,
            "event": event,
            "created_at": f"2026-11-30T04:{17 - n:02d}:00Z",
        }
        for n, (status, conclusion) in enumerate(states)
    ]


GREEN = _runs(("completed", "success"))
RUNNING = _runs(("in_progress", None))


class _Exit:
    """A gh call that exits 1 with this message on stderr."""

    def __init__(self, stderr: str) -> None:
        self.stderr = stderr


class _Gh:
    """subprocess.run for the gate's two gh api calls.

    Each call takes the next answer for its endpoint, and the last one again once
    they run out: data (a run list or a raw body, or main's tip), an _Exit, or an
    exception to raise.
    """

    def __init__(self, runs: list[Any], tips: list[Any] | None = None) -> None:
        self.answers = {RUNS_ENDPOINT: list(runs), TIP_ENDPOINT: list(tips or [TIP_SHA])}
        self.calls: list[list[str]] = []
        self.options: list[dict[str, Any]] = []

    def run(self, args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
        assert args[:2] == ["gh", "api"], args
        endpoint = args[2]
        assert args[3:] == ([] if endpoint == RUNS_ENDPOINT else ["--jq", ".sha"]), args
        self.calls.append(args[2:])
        self.options.append(kwargs)
        queue = self.answers[endpoint]
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, BaseException):
            raise answer
        if isinstance(answer, _Exit):
            return subprocess.CompletedProcess(args, 1, "", answer.stderr)
        if endpoint == TIP_ENDPOINT:
            return subprocess.CompletedProcess(args, 0, f"{answer}\n", "")
        if isinstance(answer, str):
            return subprocess.CompletedProcess(args, 0, answer, "")
        body = json.dumps({"total_count": len(answer), "workflow_runs": answer})
        return subprocess.CompletedProcess(args, 0, body, "")


class _Timer:
    """time.monotonic and time.sleep for a clock that moves only while the step sleeps."""

    def __init__(self) -> None:
        self.now = 5000.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _gate_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, gh: _Gh, timer: _Timer) -> Path:
    """Point the gate at `gh` and `timer`, and return the GITHUB_OUTPUT file it writes."""
    output = tmp_path / "github-output"
    monkeypatch.setenv("GITHUB_REPOSITORY", REPOSITORY)
    monkeypatch.setenv("GITHUB_SHA", TIP_SHA)
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setenv("GH_TOKEN", GH_TOKEN)
    monkeypatch.setattr(subprocess, "run", gh.run)
    monkeypatch.setattr(time, "monotonic", timer.monotonic)
    monkeypatch.setattr(time, "sleep", timer.sleep)
    return output


def _check_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], gh: _Gh
) -> tuple[int, str, str, _Timer]:
    """Run the gate against `gh`: its exit code, log, GITHUB_OUTPUT and clock."""
    timer = _Timer()
    output = _gate_env(tmp_path, monkeypatch, gh, timer)
    code = _run(_step(*REBAKE_GATE), [], monkeypatch)
    out = capsys.readouterr().out
    written = output.read_text(encoding="utf-8") if output.exists() else ""
    # gh takes the token from the environment it inherits; nothing prints it.
    assert GH_TOKEN not in out + written
    assert all(GH_TOKEN not in " ".join(call) for call in gh.calls)
    assert all(options == GH_OPTIONS for options in gh.options)
    return code, out, written, timer


def _annotations(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("::")]


def _decisions(out: str) -> list[str]:
    """The plain lines that say what the gate decided and why."""
    return [line for line in out.splitlines() if line.startswith(("deploy=", "No deploy"))]


def test_the_gate_lets_the_tip_of_main_deploy_once_its_push_run_passed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = _Gh([GREEN])
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (0, "deploy=true\n")
    assert gh.calls == [[RUNS_ENDPOINT], [TIP_ENDPOINT, "--jq", ".sha"]]
    assert timer.sleeps == []
    assert _annotations(out) == []
    assert _decisions(out) == [
        f"deploy=true: {PIPELINE_RUN} passed, and 0123456789ab is still main's tip"
    ]


def test_the_gate_asks_for_the_pipeline_push_runs_of_this_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = _Gh([GREEN])
    _check_gate(tmp_path, monkeypatch, capsys, gh)
    path, _, query = gh.calls[0][0].partition("?")
    assert path == f"repos/{REPOSITORY}/actions/workflows/ci-cd.yml/runs"
    assert urllib.parse.parse_qs(query) == {
        "head_sha": [TIP_SHA],
        "event": ["push"],
        "per_page": ["10"],
    }


def test_the_gate_waits_for_a_run_in_progress(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = _Gh([RUNNING, RUNNING, GREEN])
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (0, "deploy=true\n")
    assert timer.sleeps == [30, 30]
    assert out.count(f"{PIPELINE_RUN} is in_progress; asking again in 30 s\n") == 2
    assert len(_decisions(out)) == 1


@pytest.mark.parametrize("conclusion", ["failure", "cancelled", "timed_out"])
def test_a_push_run_that_did_not_pass_skips_the_deploy_with_one_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    conclusion: str,
) -> None:
    # Main's push run already failed red; the gate adds a warning, not a second red run.
    gh = _Gh([_runs(("completed", conclusion), ("completed", "success"))])
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (0, "deploy=false\n")
    assert _annotations(out) == [
        f"::warning::{PIPELINE_RUN} concluded {conclusion}, so nothing is deployed"
    ]
    # The newest run decides, and main's tip is not read.
    assert gh.calls == [[RUNS_ENDPOINT]]
    assert timer.sleeps == []


@pytest.mark.parametrize(
    "runs",
    [
        [*_runs(("completed", "success"), sha=NEWER_SHA), *_runs(("completed", "failure"))],
        [
            *_runs(("completed", "success"), event="workflow_dispatch"),
            *_runs(("completed", "failure")),
        ],
        [*reversed(_runs(("completed", "failure"), ("completed", "success")))],
    ],
    ids=["another-commit-listed-first", "another-event-listed-first", "oldest-listed-first"],
)
def test_only_the_newest_push_run_of_this_commit_decides(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    runs: list[dict[str, Any]],
) -> None:
    # The query asks for this commit's push runs, and gives no order; the step
    # holds the answer to both.
    code, out, written, _ = _check_gate(tmp_path, monkeypatch, capsys, _Gh([runs]))
    assert (code, written) == (0, "deploy=false\n")
    assert _annotations(out) == [
        f"::warning::{PIPELINE_RUN} concluded failure, so nothing is deployed"
    ]


def test_a_newer_tip_on_main_skips_the_deploy_with_a_notice(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = _Gh([GREEN], tips=[NEWER_SHA])
    code, out, written, _ = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (0, "deploy=false\n")
    [notice] = _annotations(out)
    assert notice.startswith("::notice::main moved on from 0123456789ab to fedcba987654, and")
    # The newer commit's pipeline run deploys the frontend only when its path
    # filters ask for it, so the notice names the next rebake as well.
    assert notice.endswith(
        "when that deploys the frontend, or else with the next rebake (daily at 04:17 UTC,"
        " or a new dispatch)"
    )
    assert _decisions(out) == [f"deploy=false: {notice.removeprefix('::notice::')}"]


STILL_RUNNING = (
    f"::warning::{PIPELINE_RUN} did not complete within 25 minutes (it was in_progress when"
    " last read), so nothing is deployed"
)
LAST_TRY = ", on the last try at the 25-minute limit"


def test_a_run_still_going_after_25_minutes_skips_the_deploy_with_a_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = _Gh([RUNNING])
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (0, "deploy=false\n")
    # One look every 30 s, the last one at the 25-minute mark.
    assert timer.sleeps == [30] * 50
    assert len(gh.calls) == 51
    assert _annotations(out) == [STILL_RUNNING]


def test_a_push_run_not_listed_yet_is_waited_for(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # A dispatch right after a push can come before GitHub lists the push's run.
    gh = _Gh([[], _runs(("queued", None)), GREEN])
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (0, "deploy=true\n")
    assert timer.sleeps == [30, 30]
    assert out.splitlines()[:2] == [
        "no CI/CD Pipeline push run is listed for 0123456789ab; asking again in 30 s",
        f"{PIPELINE_RUN} is queued; asking again in 30 s",
    ]


def test_a_commit_without_a_push_run_fails_the_gate_at_the_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = _Gh([[]])
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (1, "")
    assert timer.sleeps == [30] * 50
    [error] = _annotations(out)
    assert error == f"::error::no CI/CD Pipeline push run is listed for 0123456789ab{LAST_TRY}"
    assert _decisions(out) == [f"No deploy, and this job fails: {error.removeprefix('::error::')}"]


def test_gh_failing_until_the_limit_fails_the_gate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    gh = _Gh([_Exit("HTTP 502: Bad Gateway\n")])
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (1, "")
    assert timer.sleeps == [30] * 50
    assert _annotations(out) == [
        f"::error::gh api {RUNS_ENDPOINT}: HTTP 502: Bad Gateway{LAST_TRY}"
    ]


@pytest.mark.parametrize(
    ("runs", "problem"),
    [
        (_runs((None, None)), f"{PIPELINE_RUN} has the status None, which this step does not know"),
        (
            _runs(("frobnicated", None)),
            f"{PIPELINE_RUN} has the status 'frobnicated', which this step does not know",
        ),
        (_runs(("completed", None)), f"{PIPELINE_RUN} is completed with no conclusion"),
        (
            '{"workflow_runs": [{"status": "completed"}]}',
            f"gh api {RUNS_ENDPOINT}: unexpected answer KeyError('head_sha')",
        ),
    ],
    ids=["no-status", "unknown-status", "no-conclusion", "no-commit"],
)
def test_a_run_the_gate_cannot_read_until_the_limit_fails_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    runs: list[dict[str, Any]] | str,
    problem: str,
) -> None:
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, _Gh([runs]))
    assert (code, written) == (1, "")
    assert timer.sleeps == [30] * 50
    assert _annotations(out) == [f"::error::{problem}{LAST_TRY}"]


@pytest.mark.parametrize(
    ("answers", "expected"),
    [
        # In progress all along, and gh failing on the last try only.
        (([RUNNING] * 50 + [_Exit("HTTP 502: Bad Gateway")], None), (0, STILL_RUNNING)),
        # gh failing all along, and the run in progress on the last try.
        (([_Exit("HTTP 502: Bad Gateway")] * 50 + [RUNNING], None), (0, STILL_RUNNING)),
        # The run passed, and main's tip could not be read until the limit.
        (
            ([RUNNING] * 10 + [GREEN], [_Exit("HTTP 500: Internal Server Error")]),
            (1, f"::error::gh api {TIP_ENDPOINT}: HTTP 500: Internal Server Error{LAST_TRY}"),
        ),
    ],
    ids=["running-then-gh-fails", "gh-fails-then-running", "passed-then-tip-unreadable"],
)
def test_at_the_limit_the_last_status_the_gate_read_decides(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answers: tuple[list[Any], list[Any] | None],
    expected: tuple[int, str],
) -> None:
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, _Gh(*answers))
    assert timer.sleeps == [30] * 50
    exit_code, annotation = expected
    assert (code, _annotations(out)) == (exit_code, [annotation])
    assert written == ("" if exit_code else "deploy=false\n")


@pytest.mark.parametrize(
    ("runs", "tips"),
    [
        ([_Exit("HTTP 502: Bad Gateway"), GREEN], None),
        ([subprocess.TimeoutExpired(["gh"], 30), GREEN], None),
        ([GREEN], [_Exit("HTTP 500: Internal Server Error"), TIP_SHA]),
        ([GREEN], ["", TIP_SHA]),
        ([_runs((None, None)), GREEN], None),
        ([_runs(("completed", None)), GREEN], None),
        (['{"workflow_runs": {"id": 1}}', GREEN], None),
    ],
)
def test_an_answer_the_gate_cannot_use_is_asked_for_again_after_30_seconds(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    runs: list[Any],
    tips: list[Any] | None,
) -> None:
    gh = _Gh(runs, tips)
    code, out, written, timer = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert (code, written) == (0, "deploy=true\n")
    assert timer.sleeps == [30]
    assert _annotations(out) == []


def test_gh_s_stderr_reaches_the_log_on_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # A line break would end the annotation, and the runner reads a line that
    # starts with "::" as a workflow command.
    gh = _Gh([_Exit("HTTP 502: Bad Gateway\n::notice::second line\n")])
    code, out, _, _ = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert code == 1
    assert _annotations(out) == [
        f"::error::gh api {RUNS_ENDPOINT}: HTTP 502: Bad Gateway ::notice::second line{LAST_TRY}"
    ]


class _Pipe:
    """sys.stdout as a pipe: what is written reaches `passed` only once it is flushed."""

    def __init__(self) -> None:
        self.held, self.passed = "", ""

    def write(self, text: str) -> int:
        self.held += text
        return len(text)

    def flush(self) -> None:
        self.passed, self.held = self.passed + self.held, ""


def test_each_line_that_waits_reaches_the_log_before_the_pause(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # On the runner python3's stdout is a pipe, which holds text back until a flush.
    pipe, timer = _Pipe(), _Timer()
    passed: list[str] = []

    def sleep(seconds: float) -> None:
        passed.append(pipe.passed)
        timer.sleep(seconds)

    _gate_env(tmp_path, monkeypatch, _Gh([RUNNING, GREEN]), timer)
    monkeypatch.setattr(time, "sleep", sleep)
    monkeypatch.setattr(sys, "stdout", pipe)
    assert _run(_step(*REBAKE_GATE), [], monkeypatch) == 0
    assert passed == [f"{PIPELINE_RUN} is in_progress; asking again in 30 s\n"]


def test_the_gate_never_prints_the_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # _check_gate holds every gate test to this; here gh's refusal is printed as well.
    gh = _Gh([_Exit("HTTP 401: Bad credentials (https://api.github.com/)")])
    code, out, _, _ = _check_gate(tmp_path, monkeypatch, capsys, gh)
    assert code == 1
    assert "HTTP 401: Bad credentials" in out
    assert GH_TOKEN not in out


OSS = ("security-txt-expiry.yml", "Check that the public OSS list matches GitHub")
OSS_QUERIES = WORKFLOWS.parents[1] / "backend" / "app" / "services" / "oss_queries.py"
PROFILE_URL = "https://raw.githubusercontent.com/Dashtid/Dashtid/main/oss.toml"
API_URL = "https://api.dashti.se/api/v1/oss/contributions"
HOME_URL = "https://dashti.se/"
# The fixed clock's now(); _Clock serves it to the step.
NOW = datetime.datetime(TODAY.year, TODAY.month, TODAY.day, 6, tzinfo=datetime.UTC)
TRACKED = ("anchore/syft", "anchore/grype", "DependencyTrack/dependency-track")
# GitHub's merged pull requests per tracked repository: number -> hours since the merge.
MERGED: dict[str, dict[int, float]] = {
    "anchore/syft": {4963: 30 * 24, 4791: 60 * 24},
    "anchore/grype": {3611: 100},
    "DependencyTrack/dependency-track": {},
}
# oss.toml may list fewer repositories than TRACKED_REPOS.
PROFILE_SLUGS = ["anchore/syft", "anchore/grype"]
REFRESH_HINT = "the API's OSS refresh is not storing it"
REBAKE_HINT = (
    "the baked strip is behind the API: no rebake has deployed since the API stored the row"
    " (the daily rebake has not run since, failed, or its gate skipped the deploy, and its"
    " warning or notice says why); run rebake-frontend.yml once main's tip has passed its"
    " CI/CD Pipeline push run"
)


def _search_url(repo: str, user: str = "Dashtid") -> str:
    query = urllib.parse.urlencode(
        {"q": f"author:{user} is:pr is:merged repo:{repo}", "per_page": 100}
    )
    return f"https://api.github.com/search/issues?{query}"


def _ago(hours: float) -> str:
    """The time `hours` before NOW, written the way GitHub and the API write it."""
    return (NOW - datetime.timedelta(hours=hours)).isoformat().replace("+00:00", "Z")


def _rows(github: dict[str, dict[int, float]]) -> dict[tuple[str, int], float]:
    """GitHub's merged pull requests as API rows: (repository, number) -> hours since the merge."""
    return {(repo, number): hours for repo, prs in github.items() for number, hours in prs.items()}


def _tracked_module(tmp_path: Path, repos: tuple[str, ...], user: str = "Dashtid") -> Path:
    """An oss_queries.py that assigns the two constants the way the real one does."""
    module = tmp_path / "oss_queries.py"
    module.write_text(
        f'GITHUB_USERNAME: str = "{user}"\nTRACKED_REPOS: tuple[str, ...] = {repos!r}\n',
        encoding="utf-8",
    )
    return module


def _sources(
    github: dict[str, dict[int, float]],
    api: dict[tuple[str, int], float] | None = None,
    linked: list[tuple[str, int]] | None = None,
    slugs: list[str] | None = None,
    author: str = "Dashtid",
) -> dict[str, bytes | Exception]:
    """The step's pages, which agree unless an argument says otherwise.

    The API serves GitHub's merged pull requests unless `api` lists others, the
    homepage links the API's rows unless `linked` does, and oss.toml lists the
    repositories in `github` unless `slugs` does.
    """
    api = _rows(github) if api is None else api
    linked = list(api) if linked is None else linked
    slugs = list(github) if slugs is None else slugs
    profile = f'author = "{author}"\n' + "".join(
        f'\n[[repo]]\nslug = "{slug}"\nname = "{slug.partition("/")[2]}"\n' for slug in slugs
    )
    rows = [
        {
            "repoNameWithOwner": repo,
            "number": number,
            "title": f"Merged change {number}",
            "url": f"https://github.com/{repo}/pull/{number}",
            "mergedAt": _ago(hours),
        }
        for (repo, number), hours in api.items()
    ]
    links = "".join(
        f'<li><a href="https://github.com/{repo}/pull/{number}">{repo}#{number}</a></li>'
        for repo, number in linked
    )
    pages: dict[str, bytes | Exception] = {
        PROFILE_URL: profile.encode(),
        API_URL: json.dumps(rows).encode(),
        HOME_URL: f"<html><body><ul>{links}</ul></body></html>".encode(),
    }
    for repo, prs in github.items():
        items = [
            {"number": number, "closed_at": _ago(hours), "pull_request": {"merged_at": _ago(hours)}}
            for number, hours in prs.items()
        ]
        page = {"total_count": len(items), "incomplete_results": False, "items": items}
        pages[_search_url(repo)] = json.dumps(page).encode()
    return pages


class _Web:
    """urllib.request.build_opener, answering each URL from a table of pages and errors."""

    def __init__(self, pages: dict[str, bytes | Exception]) -> None:
        self.pages = pages
        self.handlers: tuple[Any, ...] = ()
        self.requests: list[urllib.request.Request] = []

    def build_opener(self, *handlers: Any) -> "_Web":
        self.handlers = handlers
        return self

    def open(self, request: urllib.request.Request, timeout: float) -> _Response:
        assert timeout == 15
        self.requests.append(request)
        answer = self.pages[request.full_url]
        if isinstance(answer, Exception):
            raise answer
        return _Response(answer)


def _check_oss(
    monkeypatch: pytest.MonkeyPatch, module: Path, pages: dict[str, bytes | Exception]
) -> tuple[int, _Web]:
    web = _Web(pages)
    monkeypatch.setattr(urllib.request, "build_opener", web.build_opener)
    monkeypatch.setattr(datetime, "datetime", _Clock)
    monkeypatch.setenv("GH_TOKEN", GH_TOKEN)
    return _run(_step(*OSS), [str(module)], monkeypatch), web


def _warnings(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("::warning::")]


def test_the_oss_list_check_runs_weekly_with_read_access_and_no_secret() -> None:
    workflow = yaml.safe_load((WORKFLOWS / OSS[0]).read_text(encoding="utf-8"))
    assert "schedule" in workflow.get("on", workflow.get(True))
    job = workflow["jobs"]["oss-list"]
    assert job["permissions"] == {"contents": "read"}
    assert "secrets." not in yaml.safe_dump(job)
    [checkout] = [step for step in job["steps"] if "uses" in step]
    [pinned] = [step for step in workflow["jobs"]["frontend-commit"]["steps"] if "uses" in step]
    assert checkout["uses"] == pinned["uses"]
    assert checkout["with"] == {"persist-credentials": False}
    step = _step(*OSS)
    assert step["env"] == {"GH_TOKEN": "${{ github.token }}"}
    # The job's checkout is the step's working directory.
    assert step["run"].partition(" <<'PY'\n")[0] == "python3 - backend/app/services/oss_queries.py"
    assert OSS_QUERIES.is_file()


def test_the_oss_list_check_passes_when_every_source_agrees(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    code, web = _check_oss(monkeypatch, module, _sources(MERGED, slugs=PROFILE_SLUGS))
    out = capsys.readouterr().out
    assert (code, _annotations(out)) == (0, [])
    assert out.splitlines()[-1] == (
        "3 tracked repositories, 2 of them in oss.toml; GitHub lists 3 merged pull requests,"
        " the API serves 3 and https://dashti.se/ links 3"
    )
    # One request per source, and one search per tracked repository.
    assert [request.full_url for request in web.requests] == [
        PROFILE_URL,
        *(_search_url(repo) for repo in TRACKED),
        API_URL,
        HOME_URL,
    ]
    # A redirect is reported as an error instead of being followed.
    [handler] = web.handlers
    assert handler().redirect_request(None, None, 308, "Moved", {}, "https://x.test/") is None


def test_repository_names_are_compared_without_regard_to_case(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    # A merged pull request in a tracked repository whose name mixes cases, so
    # GitHub's side of the comparison is folded as well as the API's.
    github: dict[str, dict[int, float]] = {**MERGED, "DependencyTrack/dependency-track": {5000: 50}}
    rows = _rows(github)
    pages = _sources(
        github,
        api={(repo.upper(), number): hours for (repo, number), hours in rows.items()},
        linked=[(repo.title(), number) for repo, number in rows],
        slugs=[slug.upper() for slug in PROFILE_SLUGS],
    )
    code, _ = _check_oss(monkeypatch, module, pages)
    assert (code, _annotations(capsys.readouterr().out)) == (0, [])


def test_a_profile_repository_missing_from_tracked_repos_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _tracked_module(tmp_path, TRACKED[1:])
    github = {repo: prs for repo, prs in MERGED.items() if repo != "anchore/syft"}
    code, _ = _check_oss(monkeypatch, module, _sources(github, slugs=PROFILE_SLUGS))
    [error] = _errors(capsys.readouterr().out)
    assert code == 1
    assert error == (
        f"::error::{PROFILE_URL} lists anchore/syft, which TRACKED_REPOS lacks: add it to"
        " TRACKED_REPOS in backend/app/services/oss_queries.py and to the tests that pin that"
        " list: KNOWN_PUBLIC_REPOS, the count and the shards in backend/tests/test_oss_schemas.py,"
        " and the count in backend/tests/test_oss_endpoint.py"
    )
    # The tests the message names are where the list is pinned.
    tests = WORKFLOWS.parents[1] / "backend" / "tests"
    schemas = (tests / "test_oss_schemas.py").read_text(encoding="utf-8")
    assert "KNOWN_PUBLIC_REPOS = frozenset(" in schemas
    assert f"assert len(TRACKED_REPOS) == {len(TRACKED_REPOS)}\n" in schemas
    endpoint = (tests / "test_oss_endpoint.py").read_text(encoding="utf-8")
    assert f'assert len(body["trackedRepos"]) == {len(TRACKED_REPOS)}\n' in endpoint


def test_a_profile_for_another_author_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    pages = _sources(MERGED, slugs=PROFILE_SLUGS, author="someone-else")
    code, _ = _check_oss(monkeypatch, module, pages)
    assert code == 1
    assert _errors(capsys.readouterr().out) == [
        f"::error::{PROFILE_URL}: author is 'someone-else', but GITHUB_USERNAME in {module}"
        " is 'Dashtid'"
    ]


def _merged_on(hours: float) -> str:
    """The time `hours` before NOW, written the way the step's messages write it."""
    return f"{NOW - datetime.timedelta(hours=hours):%Y-%m-%d %H:%M} UTC"


# Each side of the 24-hour window, and well past and well inside it.
@pytest.mark.parametrize(("hours", "fails"), [(30, True), (25, True), (23, False), (2, False)])
def test_a_pull_request_github_merged_over_a_day_ago_must_be_served_by_the_api(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    hours: float,
    fails: bool,
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    github = {**MERGED, "anchore/grype": {3611: 100, 3700: hours}}
    pages = _sources(github, api=_rows(MERGED), slugs=PROFILE_SLUGS)
    code, _ = _check_oss(monkeypatch, module, pages)
    errors = _errors(capsys.readouterr().out)
    assert code == int(fails)
    if fails:
        [error] = errors
        assert error.startswith(
            f"::error::GitHub lists anchore/grype#3700 as merged on {_merged_on(hours)},"
            f" and {API_URL} does not serve it: {REFRESH_HINT}"
        )
        assert error.endswith("GITHUB_OSS_DASHBOARD_PAT secret")
    else:
        assert errors == []


# Each side of the 48-hour window, and well past and well inside it.
@pytest.mark.parametrize(("hours", "fails"), [(72, True), (49, True), (47, False), (10, False)])
def test_an_api_row_merged_over_two_days_ago_must_be_linked_from_the_homepage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    hours: float,
    fails: bool,
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    github = {**MERGED, "anchore/grype": {3611: 100, 3700: hours}}
    pages = _sources(github, linked=list(_rows(MERGED)), slugs=PROFILE_SLUGS)
    code, _ = _check_oss(monkeypatch, module, pages)
    errors = _errors(capsys.readouterr().out)
    assert code == int(fails)
    if fails:
        assert errors == [
            f"::error::{HOME_URL} has no link to anchore/grype#3700, which {API_URL} serves as"
            f" merged on {_merged_on(hours)}: {REBAKE_HINT}"
        ]
    else:
        assert errors == []


@pytest.mark.parametrize(
    ("tracked", "row"),
    [
        # A tracked repository's row that GitHub's search does not list.
        (TRACKED, ("anchore/syft", 4800)),
        # A row kept after its repository left TRACKED_REPOS.
        (TRACKED[1:], ("anchore/syft", 4963)),
    ],
)
def test_an_api_row_github_does_not_list_is_only_a_warning(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    tracked: tuple[str, ...],
    row: tuple[str, int],
) -> None:
    module = _tracked_module(tmp_path, tracked)
    github = {repo: prs for repo, prs in MERGED.items() if repo in tracked}
    pages = _sources(github, api={**_rows(github), row: 500}, slugs=["anchore/grype"])
    code, _ = _check_oss(monkeypatch, module, pages)
    out = capsys.readouterr().out
    assert (code, _errors(out)) == (0, [])
    [warning] = _warnings(out)
    assert warning.startswith(f"::warning::{API_URL} serves anchore/syft#{row[1]}, which GitHub")
    assert "the API keeps merged rows after a repository leaves that list" in warning


@pytest.mark.parametrize(
    "url",
    [PROFILE_URL, _search_url("anchore/grype"), API_URL, HOME_URL],
    ids=["profile", "search", "api", "homepage"],
)
def test_a_request_that_fails_is_named_and_fails_the_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], url: str
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    pages = _sources(MERGED, slugs=PROFILE_SLUGS)
    pages[url] = urllib.error.URLError("timed out")
    code, _ = _check_oss(monkeypatch, module, pages)
    out = capsys.readouterr().out
    assert code == 1
    assert _errors(out) == [f"::error::{url}: <urlopen error timed out>"]
    # After a failed search GitHub's list is partial, so no row is held against it.
    assert _warnings(out) == []
    assert GH_TOKEN not in out


RENAMED = (
    "The listed users and repositories cannot be searched either because the resources do not"
    " exist or you do not have permission to view them."
)
REFUSAL = {
    "message": "Validation Failed",
    "errors": [{"message": f"{RENAMED}\n", "resource": "Search", "field": "q", "code": "invalid"}],
}


@pytest.mark.parametrize(
    ("answer", "said"),
    [
        # GitHub's body says why: here a repo: qualifier naming no repository it can search.
        (
            (_search_url("anchore/grype"), 422, "Unprocessable Entity", json.dumps(REFUSAL)),
            f"HTTP Error 422: Unprocessable Entity (Validation Failed; {RENAMED})",
        ),
        # Another host's body is left out.
        (
            (API_URL, 503, "Service Unavailable", '{"message": "not read"}'),
            "HTTP Error 503: Service Unavailable",
        ),
    ],
    ids=["github", "api"],
)
def test_an_http_error_from_github_carries_github_s_reason(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answer: tuple[str, int, str, str],
    said: str,
) -> None:
    url, status, reason, body = answer
    module = _tracked_module(tmp_path, TRACKED)
    pages = _sources(MERGED, slugs=PROFILE_SLUGS)
    headers, fp = email.message.Message(), io.BytesIO(body.encode())
    pages[url] = urllib.error.HTTPError(url, status, reason, headers, fp)
    code, _ = _check_oss(monkeypatch, module, pages)
    out = capsys.readouterr().out
    assert code == 1
    assert _errors(out) == [f"::error::{url}: {said}"]
    assert GH_TOKEN not in out


def test_a_search_with_more_results_than_one_page_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    pages = _sources(MERGED, slugs=PROFILE_SLUGS)
    url = _search_url("anchore/syft")
    body = pages[url]
    assert isinstance(body, bytes)
    pages[url] = json.dumps({**json.loads(body), "total_count": 101}).encode()
    code, _ = _check_oss(monkeypatch, module, pages)
    assert code == 1
    assert _errors(capsys.readouterr().out) == [
        f"::error::{url}: total_count is 101, but 2 items came back, and this step reads one"
        " page only"
    ]


def test_the_oss_list_check_reads_the_constants_of_the_real_module(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    github: dict[str, dict[int, float]] = {repo: {} for repo in TRACKED_REPOS}
    code, web = _check_oss(monkeypatch, OSS_QUERIES, _sources(github))
    out = capsys.readouterr().out
    assert (code, _annotations(out)) == (0, [])
    # The repositories and the user it searches are the ones the app imports.
    queries = [
        urllib.parse.parse_qs(urllib.parse.urlsplit(request.full_url).query)["q"]
        for request in web.requests
        if request.full_url.startswith("https://api.github.com/")
    ]
    assert queries == [
        [f"author:{GITHUB_USERNAME} is:pr is:merged repo:{repo}"] for repo in TRACKED_REPOS
    ]
    assert out.splitlines()[-1].startswith(f"{len(TRACKED_REPOS)} tracked repositories, ")


def test_only_api_github_com_gets_the_token(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    code, web = _check_oss(monkeypatch, module, _sources(MERGED, slugs=PROFILE_SLUGS))
    assert code == 0
    assert GH_TOKEN not in capsys.readouterr().out
    hosts = set()
    for request in web.requests:
        host = urllib.parse.urlsplit(request.full_url).hostname
        hosts.add(host)
        assert request.get_header("User-agent") == "oss-list"
        assert GH_TOKEN not in request.full_url
        if host == "api.github.com":
            assert request.get_header("Authorization") == f"Bearer {GH_TOKEN}"
            assert request.get_header("Accept") == "application/vnd.github+json"
            assert request.get_header("X-github-api-version") == "2022-11-28"
        else:
            assert request.get_header("Authorization") is None
    assert hosts == {"raw.githubusercontent.com", "api.github.com", "api.dashti.se", "dashti.se"}


def test_each_search_asks_for_one_repository_s_merged_pull_requests_by_the_user(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = _tracked_module(tmp_path, TRACKED)
    _, web = _check_oss(monkeypatch, module, _sources(MERGED, slugs=PROFILE_SLUGS))
    capsys.readouterr()
    searches = [r.full_url for r in web.requests if r.full_url.startswith("https://api.github.")]
    assert searches[0] == (
        "https://api.github.com/search/issues"
        "?q=author%3ADashtid+is%3Apr+is%3Amerged+repo%3Aanchore%2Fsyft&per_page=100"
    )
    for url, repo in zip(searches, TRACKED, strict=True):
        base, _, query = url.partition("?")
        assert base == "https://api.github.com/search/issues"
        assert urllib.parse.parse_qs(query) == {
            "q": [f"author:Dashtid is:pr is:merged repo:{repo}"],
            "per_page": ["100"],
        }


@pytest.mark.parametrize(
    ("source", "problem"),
    [
        ('GITHUB_USERNAME: str = "Dashtid"\n', "TRACKED_REPOS is not an annotated tuple"),
        (
            'GITHUB_USERNAME: str = "Dashtid"\nTRACKED_REPOS = ("anchore/syft",)\n',
            "TRACKED_REPOS is not an annotated tuple",
        ),
        (
            'GITHUB_USERNAME: str = "Dashtid"\nTRACKED_REPOS: list[str] = ["anchore/syft"]\n',
            "TRACKED_REPOS is not an annotated tuple",
        ),
        (
            'GITHUB_USERNAME: str = "Dashtid"\nTRACKED_REPOS: tuple[str, ...] = ("anchore", 7)\n',
            "TRACKED_REPOS is not an annotated tuple",
        ),
        (
            'GITHUB_USERNAME: str = "Dashtid"\nTRACKED_REPOS: tuple[str, ...] = ()\n',
            "TRACKED_REPOS is not an annotated tuple",
        ),
        (
            'TRACKED_REPOS: tuple[str, ...] = ("anchore/syft",)\n',
            "GITHUB_USERNAME is not an annotated string",
        ),
        ("TRACKED_REPOS: tuple[str, ...] = (\n", "was never closed"),
    ],
)
def test_constants_the_step_cannot_read_fail_it_before_any_request(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    source: str,
    problem: str,
) -> None:
    module = tmp_path / "oss_queries.py"
    module.write_text(source, encoding="utf-8")
    code, web = _check_oss(monkeypatch, module, {})
    [error] = _errors(capsys.readouterr().out)
    assert code == 1
    assert error.startswith(f"::error::{module}: ")
    assert problem in error
    assert web.requests == []


def test_a_missing_module_fails_the_step_before_any_request(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    missing = tmp_path / "oss_queries.py"
    code, web = _check_oss(monkeypatch, missing, {})
    [error] = _errors(capsys.readouterr().out)
    assert code == 1
    assert error.startswith(f"::error::{missing}: ")
    assert web.requests == []
