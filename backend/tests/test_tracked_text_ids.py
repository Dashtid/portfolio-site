"""No tracking id or planning label outside the other two rules' folders.

backend/tests/test_docstring_provenance.py reads the comments and docstrings
of the Python files under backend/app, backend/tests and
backend/alembic/versions, and frontend/tests/unit/cvPublicScrub.spec.ts reads
every tracked text file under frontend/ but package-lock.json. This rule
reads the tracked text files outside those four folders: the workflows and
settings under .github/, the scripts under scripts/, docs/, cv/, the files at
the repository root and the rest of backend/, such as its Dockerfile,
fly.toml, alembic.ini, alembic/env.py and requirements files. An id that a
reader cannot look up tells them nothing, in a step name or a run block as
much as in a comment, so every line of each file is matched against the
"tracking id" and "planning label" patterns of the provenance rule.

git ls-files lists the files, so an untracked file never counts. Files with
the extensions cvPublicScrub.spec.ts skips as binary are not read, and
neither are lock files (*.lock and package-lock.json): npm and uv write them,
and a base64 hash in one can hold a capital S and one digit between two
separators by chance. Content with a NUL byte is skipped as binary.

The tests that list files skip when git is not on PATH, the repository root
has no .git entry or git ls-files fails. On a GitHub Actions run, where CI is
"true" and GITHUB_RUN_ID is set, they fail instead, so the job never passes
this rule by skipping it. A run that sets CI without GITHUB_RUN_ID, such as a
container that repeats the job's steps without git, skips.

That job is backend-quality: ci-cd.yml's backend filter starts it for a
change under backend/, and its text filter for a change to a root file or to
a file under .github/, cv/, docs/ or scripts/. A test fails on a file this
rule reads that neither filter covers, since a change to that file alone
would not run the rule.
"""

import os
import shutil
import subprocess
from pathlib import Path, PurePosixPath

import pytest

from tests.test_ci_workflows import _path_filters
from tests.test_docstring_provenance import _PATTERNS

_ROOT = Path(__file__).resolve().parents[2]

# The folders the two other rules scan; this rule reads none of their files.
_READ_ELSEWHERE = ("frontend/", "backend/app/", "backend/tests/", "backend/alembic/versions/")

# cvPublicScrub.spec.ts's SKIP_EXT, which holds .lock as well.
_BINARY_EXTENSIONS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".avif",
        ".ico",
        ".svg",
        ".pdf",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
        ".zip",
        ".gz",
        ".lock",
    }
)

# The lock files without a .lock extension.
_LOCK_FILE_NAMES = frozenset({"package-lock.json"})

_RULES = {label: _PATTERNS[label] for label in ("tracking id", "planning label")}


def in_scope(rel: str) -> bool:
    """Whether this rule reads the tracked file at ``rel``, a path from the repository root."""
    path = PurePosixPath(rel)
    return not (
        rel.startswith(_READ_ELSEWHERE)
        or path.suffix.lower() in _BINARY_EXTENSIONS
        or path.name in _LOCK_FILE_NAMES
    )


def scan(path: Path, root: Path = _ROOT) -> list[str]:
    """Every id and label on the lines of one file, as path:line: label: 'match' lines."""
    raw = path.read_bytes()
    if b"\0" in raw:
        return []
    rel = path.relative_to(root).as_posix()
    return [
        f"{rel}:{number}: {label}: {match.group(0)!r}"
        for number, line in enumerate(raw.decode("utf-8", errors="replace").split("\n"), 1)
        for label, pattern in _RULES.items()
        for match in pattern.finditer(line)
    ]


def _no_git_reason(root: Path) -> str | None:
    """Why git cannot run at ``root`` (not on PATH, or no .git entry), or None."""
    if shutil.which("git") is None:
        return "git is not on PATH"
    if not (root / ".git").exists():
        return f"{root} has no .git entry"
    return None


def _skip_or_fail(reason: str) -> None:
    """Skip the calling test; on a GitHub Actions run, fail it instead."""
    if os.environ.get("CI") == "true" and os.environ.get("GITHUB_RUN_ID"):
        pytest.fail(f"{reason}: a GitHub Actions run must read the files, not skip them")
    pytest.skip(reason)


def tracked_files(root: Path = _ROOT) -> list[str]:
    """The files this rule reads, from git ls-files run at ``root``.

    A tracked file deleted from the working tree is left out.
    """
    reason = _no_git_reason(root)
    if reason is not None:
        _skip_or_fail(reason)
    listed = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=False)
    if listed.returncode != 0:
        _skip_or_fail(f"git ls-files failed: {listed.stderr.decode(errors='replace').strip()}")
    return [
        rel
        for rel in listed.stdout.decode("utf-8").split("\0")
        if rel and in_scope(rel) and (root / rel).is_file()
    ]


def test_tracked_files_outside_the_other_rules_carry_no_id_or_label() -> None:
    hits = [hit for rel in tracked_files() for hit in scan(_ROOT / rel)]
    assert not hits, (
        "A tracking id or planning label points into a list this repository does "
        "not hold. Say what the line does instead:\n" + "\n".join(hits)
    )


def test_git_lists_files_from_each_part_of_the_scope() -> None:
    assert {
        ".github/workflows/ci-cd.yml",
        ".pre-commit-config.yaml",
        "README.md",
        "backend/Dockerfile",
        "backend/alembic/env.py",
        "cv/resume.json",
        "docs/DEPLOYMENT.md",
        "scripts/verify_action_pins.py",
    } <= set(tracked_files())


def test_a_change_to_any_file_this_rule_reads_runs_backend_quality() -> None:
    # A root file needs the text filter's '*'; any other file needs a /** glob
    # for its top folder in the backend or the text filter.
    filters = _path_filters()
    globs = {*filters["backend"], *filters["text"]}
    missed = [
        rel
        for rel in tracked_files()
        if not (("/" not in rel and "*" in globs) or f"{rel.split('/')[0]}/**" in globs)
    ]
    assert not missed, f"No ci-cd.yml filter that runs backend-quality covers {missed}"


def _id(*parts: object) -> str:
    """An example id joined from its parts, so this file spells none out."""
    return "-".join(str(part) for part in parts)


def _joined(*fragments: str) -> str:
    """An example label joined from fragments, for the same reason."""
    return "".join(fragments)


def test_scan_reports_an_id_and_a_label_on_their_lines(tmp_path: Path) -> None:
    tag, label = _id("PERF", 41), _joined("Pha", "se 9")
    path = tmp_path / ".github" / "workflows" / "example.yml"
    path.parent.mkdir(parents=True)
    path.write_text(
        f"jobs:\n  build:\n    steps:\n      - name: Page the list ({tag})\n"
        f"        run: echo {label}\n",
        encoding="utf-8",
    )
    assert scan(path, root=tmp_path) == [
        f".github/workflows/example.yml:4: tracking id: {tag!r}",
        f".github/workflows/example.yml:5: planning label: {label!r}",
    ]


def test_scan_skips_content_with_a_nul_byte(tmp_path: Path) -> None:
    path = tmp_path / "example.dat"
    path.write_bytes(b"\0" + _id("PERF", 41).encode())
    assert scan(path, root=tmp_path) == []


def test_scope_drops_the_other_rules_folders_binaries_and_lock_files() -> None:
    kept = [
        ".github/workflows/ci-cd.yml",
        "scripts/verify_action_pins.py",
        "docs/DEPLOYMENT.md",
        "backend/alembic/env.py",
        "backend/fly.toml",
        "README.md",
    ]
    dropped = [
        "frontend/src/main.ts",
        "backend/app/main.py",
        "backend/tests/test_health.py",
        "backend/alembic/versions/example_revision.py",
        "scripts/vercel-cli/package-lock.json",
        "backend/uv.lock",
        "docs/images/diagram.png",
    ]
    assert [rel for rel in kept + dropped if in_scope(rel)] == kept


def _outcome(root: Path) -> tuple[str, str]:
    """What tracked_files does for ``root`` ("run", "skip" or "fail") and why."""
    try:
        tracked_files(root)
    except pytest.skip.Exception as exc:
        return "skip", str(exc)
    except pytest.fail.Exception as exc:
        return "fail", str(exc)
    return "run", ""


_ACTIONS = {"CI": "true", "GITHUB_ACTIONS": "true", "GITHUB_RUN_ID": "1"}


# The environment, what is broken and the outcome. "ls-files" is a git
# ls-files that exits 128, as it does when .git names a missing gitdir.
@pytest.mark.parametrize(
    ("env", "broken", "expected"),
    [
        (_ACTIONS, "git", "fail"),
        (_ACTIONS, ".git", "fail"),
        (_ACTIONS, "ls-files", "fail"),
        ({"CI": "true", "GITHUB_ACTIONS": "true"}, "git", "skip"),
        ({}, "git", "skip"),
        ({}, ".git", "skip"),
        ({}, "ls-files", "skip"),
        (_ACTIONS, None, "run"),
    ],
    ids=[
        "actions-without-git-fails",
        "actions-without-a-checkout-fails",
        "actions-with-a-failing-ls-files-fails",
        "ci-without-a-run-id-skips",
        "local-without-git-skips",
        "local-without-a-checkout-skips",
        "local-with-a-failing-ls-files-skips",
        "actions-with-git-and-a-checkout-runs",
    ],
)
def test_without_a_working_git_a_github_actions_run_fails_and_any_other_run_skips(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    env: dict[str, str],
    broken: str | None,
    expected: str,
) -> None:
    for name in ("CI", "GITHUB_ACTIONS", "GITHUB_RUN_ID"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(shutil, "which", lambda cmd: None if broken == "git" else cmd)
    if broken != ".git":
        (tmp_path / ".git").mkdir()
    code = 128 if broken == "ls-files" else 0
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **kwargs: subprocess.CompletedProcess(args, code, b"", b"fatal: example"),
    )
    outcome, reason = _outcome(tmp_path)
    assert outcome == expected
    if broken == "ls-files":
        assert "git ls-files failed: fatal: example" in reason
