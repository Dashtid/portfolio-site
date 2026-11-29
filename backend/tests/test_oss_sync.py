"""Tests for the OSS sync service.

Avoids the network entirely. Covers the pure-function pipeline
(_classify_response + _node_to_row) against the real fixture, the
PAT-missing failure mode and refresh() with _fetch_payload replaced.
TestFetchPayloadThroughGitHubKit runs _fetch_payload itself through
githubkit's client with a mock transport.
"""

import json
import logging
import os
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from app.config import settings
from app.models.oss import OssContribution
from app.schemas.oss import OssDashboardResponse
from app.services.bucket_classifier import Bucket
from app.services.oss_queries import (
    DONE_WINDOW_DAYS,
    MERGE_INFO_PREVIEW_ACCEPT,
    OSS_DASHBOARD_QUERY,
    TRACKED_REPOS,
    build_dashboard_variables,
    shard_tracked_repos,
)
from app.services.oss_sync import (
    OssSyncError,
    OssSyncService,
    _node_to_row,
    _truncated_searches,
)
from tests import github_fetch_scenario
from tests.conftest import TestSessionLocal

_BACKEND = Path(__file__).resolve().parents[1]
FIXTURE_PATH = Path(__file__).parent / "fixtures" / "oss_dashboard_response.json"

# The fixture's grype PR merged before the closed window: only the
# authoredMerged search returns it.
OLD_MERGED_NODE_ID = "PR_kwDOExampleMERGEDOLD01"


@pytest.fixture
def parsed_fixture() -> OssDashboardResponse:
    with FIXTURE_PATH.open("r", encoding="utf-8") as fh:
        return OssDashboardResponse.model_validate(json.load(fh))


class _RecordList(logging.Handler):
    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[logging.LogRecord] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.fixture
def sync_log_records() -> Iterator[list[logging.LogRecord]]:
    """The records the oss_sync logger emits during the test.

    The app loggers do not propagate, so caplog never sees them. Real records
    let a test format each message, which a mocked logger never builds.
    """
    sync_logger = logging.getLogger("app.services.oss_sync")
    handler = _RecordList()
    previous_level = sync_logger.level
    sync_logger.setLevel(logging.DEBUG)
    sync_logger.addHandler(handler)
    yield handler.records
    sync_logger.removeHandler(handler)
    sync_logger.setLevel(previous_level)


class TestClassifyResponsePipeline:
    def test_fixture_produces_expected_bucket_distribution(
        self, parsed_fixture: OssDashboardResponse
    ):
        rows = OssSyncService._classify_response(parsed_fixture)

        bucket_counts: dict[str, int] = {}
        for row in rows:
            bucket_counts[row.bucket] = bucket_counts.get(row.bucket, 0) + 1

        # Fixture composition (see oss_dashboard_response.json):
        # - 1 PR -> NOW (DefectDojo Garak parser)
        # - 1 PR -> WAITING (syft empty-SBOM fix)
        # - 1 Issue -> WATCHING (stereoscope cache TTL)
        # - 1 PR + 1 Issue -> DONE (presidio merged, pydicom not-planned)
        # - 1 Issue -> WATCHING (grype false-positive, substantive comment)
        # - 1 PR -> WATCHING (fo-dicom drop, but len(comment)=80? — < threshold,
        #   so it's dropped; only the grype issue survives the heuristic)
        # - 1 PR -> DONE (dependency-track substantive comment, now merged)
        # - 2 PRs from authoredMerged: the presidio one again (same node id,
        #   so no second row) and a grype PR merged before the closed window,
        #   which only authoredMerged returns -> DONE
        assert bucket_counts[Bucket.NOW.value] == 1
        assert bucket_counts[Bucket.WAITING.value] == 1
        # 1 authored-open issue + 1 substantive-commented open issue.
        # The fo-dicom PR's lone Dashtid comment is "+1, this matches the
        # pattern we landed in pydicom last quarter." (62 chars < 80) so
        # it's dropped, leaving 2 WATCHING rows.
        assert bucket_counts[Bucket.WATCHING.value] == 2
        # 1 merged authored + 1 closed authored issue + 1 commented-merged
        # + 1 merged authored that only the merged-history search returns.
        assert bucket_counts[Bucket.DONE.value] == 4

    def test_every_row_has_node_id_and_bucket(self, parsed_fixture: OssDashboardResponse):
        rows = OssSyncService._classify_response(parsed_fixture)
        assert all(r.github_node_id for r in rows)
        assert all(r.bucket in {b.value for b in Bucket if b != Bucket.LATER} for r in rows)

    def test_pr_rows_have_kind_pr_and_issue_rows_have_kind_issue(
        self, parsed_fixture: OssDashboardResponse
    ):
        rows = OssSyncService._classify_response(parsed_fixture)
        for row in rows:
            if row.url.startswith("https://github.com/") and "/pull/" in row.url:
                assert row.kind == "pr"
            elif "/issues/" in row.url:
                assert row.kind == "issue"

    def test_node_id_dedup(self, parsed_fixture: OssDashboardResponse):
        """Same fixture run twice must not produce duplicates."""
        rows = OssSyncService._classify_response(parsed_fixture)
        node_ids = [r.github_node_id for r in rows]
        assert len(node_ids) == len(set(node_ids))

    def test_merged_pr_from_both_authored_searches_is_one_row(
        self, parsed_fixture: OssDashboardResponse
    ):
        """A PR merged inside the closed window comes back from authoredClosed
        and authoredMerged; it is stored once, as a merged DONE row."""
        closed_ids = {n.id for n in parsed_fixture.authored_closed.nodes}
        merged_ids = {n.id for n in parsed_fixture.authored_merged.nodes}
        assert closed_ids & merged_ids == {"PR_kwDOExampleDONE01"}

        rows = OssSyncService._classify_response(parsed_fixture)
        matching = [r for r in rows if r.github_node_id == "PR_kwDOExampleDONE01"]
        assert len(matching) == 1
        assert matching[0].state == "MERGED"
        assert matching[0].bucket == Bucket.DONE.value

    def test_merged_pr_only_the_merged_search_returns_is_a_done_row(
        self, parsed_fixture: OssDashboardResponse
    ):
        rows = OssSyncService._classify_response(parsed_fixture)
        row = next(r for r in rows if r.github_node_id == OLD_MERGED_NODE_ID)
        assert row.kind == "pr"
        assert row.state == "MERGED"
        assert row.bucket == Bucket.DONE.value
        assert row.author_login == "Dashtid"
        assert row.is_draft is False
        assert row.merged_at == datetime(2026, 3, 12, 10, 0, tzinfo=UTC)


class TestTruncatedSearches:
    """Each search fetches at most ``first`` nodes and is never paginated."""

    def test_fixture_has_no_truncated_search(self, parsed_fixture: OssDashboardResponse):
        assert _truncated_searches(parsed_fixture) == []

    def test_a_count_above_the_returned_nodes_names_that_alias(
        self, parsed_fixture: OssDashboardResponse
    ):
        parsed_fixture.authored_merged.issue_count = 60
        parsed_fixture.commented_open.issue_count = 9
        assert _truncated_searches(parsed_fixture) == ["authoredMerged", "commentedOpen"]

    def test_a_count_at_or_below_the_returned_nodes_is_not_truncated(
        self, parsed_fixture: OssDashboardResponse
    ):
        parsed_fixture.authored_merged.issue_count = len(parsed_fixture.authored_merged.nodes)
        parsed_fixture.authored_open_prs.issue_count = 0
        assert _truncated_searches(parsed_fixture) == []


class TestNodeToRowMapping:
    def test_pr_node_maps_merge_state_to_row(self, parsed_fixture: OssDashboardResponse):
        first_pr = parsed_fixture.authored_open_prs.nodes[0]
        row = _node_to_row(first_pr, bucket=Bucket.NOW)
        assert row.kind == "pr"
        assert row.repo_name_with_owner == "DefectDojo/django-DefectDojo"
        assert row.number == 14878
        assert row.state == "OPEN"
        assert row.bucket == Bucket.NOW.value
        assert row.author_login == "Dashtid"

    def test_issue_node_maps_state_and_no_merge_fields(self, parsed_fixture: OssDashboardResponse):
        issue = parsed_fixture.authored_open_issues.nodes[0]
        row = _node_to_row(issue, bucket=Bucket.WATCHING)
        assert row.kind == "issue"
        assert row.merged_at is None
        assert row.is_draft is False

    def test_pr_with_no_author_lands_null(self, parsed_fixture: OssDashboardResponse):
        """Forced edge case: GitHub returns null author on ghost-user threads."""
        pr = parsed_fixture.authored_open_prs.nodes[0]
        pr.author = None
        row = _node_to_row(pr, bucket=Bucket.NOW)
        assert row.author_login is None


class TestRefreshGuards:
    @pytest.mark.asyncio
    async def test_refresh_raises_when_pat_missing(self, monkeypatch):
        """If the dashboard PAT isn't configured, the service raises
        OssSyncError instead of attempting a token-less call to GitHub."""
        monkeypatch.setattr(settings, "GITHUB_OSS_DASHBOARD_PAT", None)
        service = OssSyncService()
        with pytest.raises(OssSyncError, match="GITHUB_OSS_DASHBOARD_PAT") as exc_info:
            async with service._github_client():
                pass
        # The endpoint discriminates 503 vs 502 on this attribute.
        assert exc_info.value.is_pat_missing is True


class TestFetchPayloadThroughGitHubKit:
    """_fetch_payload with githubkit's own client: only the transport is a mock.

    tests/github_fetch_scenario.py runs the fetch, in this process with
    httpx2 and in a child process with httpx, the flavour githubkit falls
    back to when httpx2 is not installed.
    """

    @staticmethod
    def _assert_one_graphql_post(sent: dict[str, Any], flavour: str) -> None:
        assert sent["httpx"] == flavour
        [request] = sent["requests"]
        assert request["method"] == "POST"
        assert (request["scheme"], request["host"], request["path"]) == (
            "https",
            "api.github.com",
            "/graphql",
        )
        assert request["query"] == ""
        headers = request["headers"]
        assert headers["authorization"] == f"token {github_fetch_scenario.TOKEN}"
        assert headers["accept"] == MERGE_INFO_PREVIEW_ACCEPT
        assert headers["user-agent"] == "portfolio-oss-dashboard/0.1"
        assert headers["content-type"] == "application/json"
        assert request["body"] == {
            "query": OSS_DASHBOARD_QUERY,
            "variables": build_dashboard_variables(
                repos=shard_tracked_repos()[0], as_of=github_fetch_scenario.NOW
            ),
        }
        assert "error" not in sent
        assert sent["payload"] == github_fetch_scenario.graphql_data()
        parsed = OssDashboardResponse.model_validate(sent["payload"])
        assert parsed.rate_limit.remaining == 4993
        assert [node.id for node in parsed.authored_merged.nodes] == [
            "PR_kwDOExampleDONE01",
            OLD_MERGED_NODE_ID,
        ]

    @pytest.mark.asyncio
    async def test_one_graphql_post_with_the_pat_returns_the_data_object(self):
        sent = await github_fetch_scenario.fetch(github_fetch_scenario.TOKEN)
        self._assert_one_graphql_post(sent, "httpx2")

    def test_the_httpx_fallback_sends_the_same_request(self, tmp_path: Path):
        out = tmp_path / "sent.json"
        proc = subprocess.run(
            [sys.executable, "-m", "tests.github_fetch_scenario", str(out)],
            cwd=_BACKEND,
            env={**os.environ, "GITHUBKIT_HTTPX2_DISABLE_FLAG": "1"},
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr[-4000:]
        self._assert_one_graphql_post(json.loads(out.read_text(encoding="utf-8")), "httpx")

    @pytest.mark.asyncio
    async def test_no_request_without_a_pat(self):
        sent = await github_fetch_scenario.fetch(None)
        assert sent["requests"] == []
        assert "payload" not in sent
        assert sent["error"]["is_pat_missing"] is True


class TestPatSanitization:
    def test_sanitize_replaces_configured_pat(self, monkeypatch):
        """A leaked PAT in any string gets redacted before logging/return."""
        from app.services.oss_sync import _sanitize_pat

        fake_pat = "ghp_fakefakefakefakefakefakefakefake1234"
        monkeypatch.setattr(settings, "GITHUB_OSS_DASHBOARD_PAT", fake_pat)
        original = f"401 Unauthorized — Authorization: Bearer {fake_pat}"
        sanitized = _sanitize_pat(original)
        assert fake_pat not in sanitized
        assert "***REDACTED***" in sanitized

    def test_sanitize_passthrough_when_no_pat_configured(self, monkeypatch):
        """In tests/dev where the PAT is unset, the helper must not raise."""
        from app.services.oss_sync import _sanitize_pat

        monkeypatch.setattr(settings, "GITHUB_OSS_DASHBOARD_PAT", None)
        assert _sanitize_pat("nothing to redact") == "nothing to redact"


class TestRefreshIntegration:
    """End-to-end refresh: mock GraphQL fetch, real DB swap, real classifier."""

    @pytest.mark.asyncio
    async def test_refresh_replaces_table_and_returns_telemetry(
        self,
        client,
        monkeypatch,
        parsed_fixture: OssDashboardResponse,
    ):
        """Refresh wipes existing rows and inserts the classifier output.

        ``client`` fixture is unused beyond DB table creation but is needed
        to populate the conftest-managed schema; without it the OSS table
        doesn't exist.
        """
        _ = client

        # Seed a row that should be wiped by the refresh.
        stale = OssContribution(
            id="stale-row-id",
            github_node_id="STALE_NODE",
            kind="pr",
            repo_name_with_owner="anchore/syft",
            number=1,
            title="stale",
            url="https://example.com",
            state="OPEN",
            is_draft=False,
            author_login="Dashtid",
            bucket="WAITING",
            created_at=parsed_fixture.authored_open_prs.nodes[0].created_at,
            last_activity_at=parsed_fixture.authored_open_prs.nodes[0].updated_at,
            closed_at=None,
            merged_at=None,
        )
        async with TestSessionLocal() as setup_session:
            setup_session.add(stale)
            await setup_session.commit()

        # Mock the network: bypass _fetch_payload to return the fixture.
        async def fake_fetch(self, repos):
            return parsed_fixture.model_dump(by_alias=True)

        monkeypatch.setattr(OssSyncService, "_fetch_payload", fake_fetch)

        service = OssSyncService()
        async with TestSessionLocal() as session:
            result = await service.refresh(session)

        # Telemetry mirrors the fixture's rateLimit selection.
        # The fixture reports cost 7 and the fake serves it once per shard,
        # so the aggregated cost is 7 x the shard count (2 today).
        assert result.rate_limit_cost == 7 * len(shard_tracked_repos())
        assert result.rate_limit_remaining == 4993
        assert result.contributions_count > 0

        # Stale row is gone; new rows replaced it.
        async with TestSessionLocal() as verify_session:
            rows = (await verify_session.execute(select(OssContribution))).scalars().all()
            assert len(rows) == result.contributions_count
            assert all(r.id != "stale-row-id" for r in rows)
            # Buckets distributed across all classifier outputs.
            buckets = {r.bucket for r in rows}
            assert "NOW" in buckets
            assert "WAITING" in buckets
            assert "DONE" in buckets

    @pytest.mark.asyncio
    async def test_refresh_preserves_merged_history_outside_window(
        self,
        client,
        monkeypatch,
        parsed_fixture: OssDashboardResponse,
    ):
        """Merged self-authored PRs are permanent public evidence (the
        homepage Open Source strip reads them) — a refresh that no longer
        returns them (past the search's node cap, or after a repo rename)
        must NOT delete them. Non-merged rows and other-author rows are
        still replaced wholesale.
        """
        _ = client

        old_merged = OssContribution(
            id="old-merged-id",
            github_node_id="OLD_MERGED_NODE",
            kind="pr",
            repo_name_with_owner="anchore/syft",
            number=4791,
            title="fix(cyclonedx): exclude distro group from package name",
            url="https://github.com/anchore/syft/pull/4791",
            state="MERGED",
            is_draft=False,
            author_login="Dashtid",
            bucket="DONE",
            created_at=parsed_fixture.authored_open_prs.nodes[0].created_at,
            last_activity_at=parsed_fixture.authored_open_prs.nodes[0].updated_at,
            closed_at=parsed_fixture.authored_open_prs.nodes[0].created_at,
            merged_at=parsed_fixture.authored_open_prs.nodes[0].created_at,
        )
        other_author_merged = OssContribution(
            id="other-author-id",
            github_node_id="OTHER_AUTHOR_NODE",
            kind="pr",
            repo_name_with_owner="anchore/grype",
            number=9999,
            title="someone else's merged PR",
            url="https://github.com/anchore/grype/pull/9999",
            state="MERGED",
            is_draft=False,
            author_login="someone-else",
            bucket="DONE",
            created_at=parsed_fixture.authored_open_prs.nodes[0].created_at,
            last_activity_at=parsed_fixture.authored_open_prs.nodes[0].updated_at,
            closed_at=parsed_fixture.authored_open_prs.nodes[0].created_at,
            merged_at=parsed_fixture.authored_open_prs.nodes[0].created_at,
        )
        async with TestSessionLocal() as setup_session:
            setup_session.add_all([old_merged, other_author_merged])
            await setup_session.commit()

        async def fake_fetch(self, repos):
            return parsed_fixture.model_dump(by_alias=True)

        monkeypatch.setattr(OssSyncService, "_fetch_payload", fake_fetch)

        service = OssSyncService()
        async with TestSessionLocal() as session:
            result = await service.refresh(session)

        async with TestSessionLocal() as verify_session:
            rows = (await verify_session.execute(select(OssContribution))).scalars().all()
            ids = {r.id for r in rows}
            # Self-authored merged history survives the refresh...
            assert "old-merged-id" in ids
            # ...other-author rows are replaced like everything else...
            assert "other-author-id" not in ids
            # ...and the fresh classification set landed alongside it.
            assert len(rows) == result.contributions_count + 1

    async def test_refresh_restamps_a_preserved_row_that_is_still_in_the_window(
        self,
        client,
        monkeypatch,
        parsed_fixture: OssDashboardResponse,
    ):
        """A merged self-authored PR that is BOTH preserved AND still returned
        by the 30-day fetch takes the update-in-place branch. That branch used
        to copy ``synced_at`` off the incoming transient row, where the
        server_default has not materialized yet — writing NULL into a NOT NULL
        column and aborting the whole refresh. Prod froze on exactly this
        (grype #3611), and the existing preservation test never caught it
        because its preserved row is absent from the fresh payload.
        """
        _ = client

        node = parsed_fixture.authored_open_prs.nodes[0]
        already_present = OssContribution(
            id="preserved-and-refetched",
            github_node_id=node.id,  # the SAME node the fresh fetch returns
            kind="pr",
            repo_name_with_owner=node.repository.name_with_owner,
            number=node.number,
            title="stale title from the previous refresh",
            url=node.url,
            state="MERGED",
            is_draft=False,
            author_login="Dashtid",
            bucket="DONE",
            created_at=node.created_at,
            last_activity_at=node.updated_at,
            closed_at=node.created_at,
            merged_at=node.created_at,
        )
        async with TestSessionLocal() as setup_session:
            setup_session.add(already_present)
            await setup_session.commit()

        async def fake_fetch(self, repos):
            return parsed_fixture.model_dump(by_alias=True)

        monkeypatch.setattr(OssSyncService, "_fetch_payload", fake_fetch)

        service = OssSyncService()
        async with TestSessionLocal() as session:
            # Before the fix this raised IntegrityError (NotNullViolation).
            await service.refresh(session)

        async with TestSessionLocal() as verify_session:
            row = (
                await verify_session.execute(
                    select(OssContribution).where(
                        OssContribution.github_node_id == already_present.github_node_id
                    )
                )
            ).scalar_one()
            assert row.synced_at is not None
            # The row was genuinely refreshed in place, not left stale.
            assert row.title == node.title

    @pytest.mark.asyncio
    async def test_merged_pr_only_the_merged_search_returns_is_stored_and_public(
        self,
        client,
        monkeypatch,
        parsed_fixture: OssDashboardResponse,
    ):
        """A merged PR older than the closed window reaches the table only
        through authoredMerged: the refresh stores it as a MERGED, DONE row
        and the public endpoint serves it."""
        old = next(n for n in parsed_fixture.authored_merged.nodes if n.id == OLD_MERGED_NODE_ID)
        assert all(n.id != OLD_MERGED_NODE_ID for n in parsed_fixture.authored_closed.nodes)
        assert old.merged_at is not None
        assert old.merged_at < datetime.now(UTC) - timedelta(days=DONE_WINDOW_DAYS)

        async def fake_fetch(self, repos):
            return parsed_fixture.model_dump(by_alias=True)

        monkeypatch.setattr(OssSyncService, "_fetch_payload", fake_fetch)

        async with TestSessionLocal() as session:
            await OssSyncService().refresh(session)

        async with TestSessionLocal() as verify_session:
            row = (
                await verify_session.execute(
                    select(OssContribution).where(
                        OssContribution.github_node_id == OLD_MERGED_NODE_ID
                    )
                )
            ).scalar_one()
        assert row.state == "MERGED"
        assert row.bucket == Bucket.DONE.value

        response = client.get("/api/v1/oss/contributions")
        assert response.status_code == 200
        served = [(item["repoNameWithOwner"], item["number"]) for item in response.json()]
        # Newest merge first. The other author's merged PR, stored from the
        # commented searches, is not served.
        assert served == [("data-privacy-stack/presidio", 8765), ("anchore/grype", 2501)]

    @pytest.mark.asyncio
    async def test_refresh_warns_when_a_search_count_exceeds_its_nodes(
        self,
        client,
        monkeypatch,
        parsed_fixture: OssDashboardResponse,
        sync_log_records: list[logging.LogRecord],
    ):
        """No search is paginated, so a count above the nodes returned means
        matches were left out; the warning names the alias and shard index."""
        _ = client
        payload = parsed_fixture.model_dump(by_alias=True)
        payload["authoredMerged"]["issueCount"] = 60

        async def fake_fetch(self, repos):
            return payload

        monkeypatch.setattr(OssSyncService, "_fetch_payload", fake_fetch)

        async with TestSessionLocal() as session:
            await OssSyncService().refresh(session)

        warnings = [r for r in sync_log_records if r.levelno == logging.WARNING]
        shard_count = len(shard_tracked_repos())
        assert [r.args for r in warnings] == [("authoredMerged", i) for i in range(shard_count)]
        for record in warnings:
            message = record.getMessage()
            assert "authoredMerged" in message
            assert not any(repo in message for repo in TRACKED_REPOS)
