"""Run one OSS dashboard fetch through githubkit's client with a mock transport.

fetch() runs OssSyncService._fetch_payload for the first shard. GitHub()
keeps the service's own arguments and also gets an async MockTransport from
the httpx flavour githubkit imported. A client given a transport reads no
proxy from the environment, and the service passes none, so no request can
be routed past the mock. oss_queries' clock reads NOW, so the search strings
are known. It returns that flavour, every request the transport received,
and the payload _fetch_payload returned or the OssSyncError it raised.

tests/test_oss_sync.py calls fetch() in its own process, where githubkit
imports httpx2 (the dev extra installs it), and runs this module in a child
process with GITHUBKIT_HTTPX2_DISABLE_FLAG set, where githubkit imports
httpx, as in the production image, which installs no httpx2.

Usage: python -m tests.github_fetch_scenario <output.json>
"""

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import patch

from githubkit._httpx import httpx

from app.config import settings
from app.services import oss_queries, oss_sync

FIXTURE = Path(__file__).parent / "fixtures" / "oss_dashboard_response.json"
TOKEN = "oss-dashboard-test-token"
NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


class _FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


def graphql_data() -> dict[str, Any]:
    """The data object of the GraphQL response the transport answers with."""
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


async def fetch(token: str | None) -> dict[str, Any]:
    """Run _fetch_payload with `token` as the PAT; return what was sent and returned."""
    received: list[dict[str, Any]] = []

    def answer(request: httpx.Request) -> httpx.Response:
        received.append(
            {
                "method": request.method,
                "scheme": request.url.scheme,
                "host": request.url.host,
                "path": request.url.path,
                "query": request.url.query.decode(),
                "headers": {key.lower(): value for key, value in request.headers.items()},
                "body": json.loads(request.content),
            }
        )
        return httpx.Response(200, json={"data": graphql_data()})

    transport = httpx.MockTransport(answer)
    github = oss_sync.GitHub

    def github_with_mock_transport(*args: Any, **kwargs: Any) -> Any:
        return github(*args, async_transport=transport, **kwargs)

    result: dict[str, Any] = {"httpx": httpx.__name__, "requests": received}
    with (
        patch.object(oss_sync, "GitHub", github_with_mock_transport),
        patch.object(oss_queries, "datetime", _FixedClock),
        patch.object(settings, "GITHUB_OSS_DASHBOARD_PAT", token),
    ):
        try:
            result["payload"] = await oss_sync.OssSyncService()._fetch_payload(
                oss_queries.shard_tracked_repos()[0]
            )
        except oss_sync.OssSyncError as exc:
            result["error"] = {"message": str(exc), "is_pat_missing": exc.is_pat_missing}
    return result


def main(out_path: str) -> None:
    result = asyncio.run(fetch(TOKEN))
    Path(out_path).write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
