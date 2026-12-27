"""matched_route names the route the router then picks.

The rate limiter and the metrics middleware take the endpoint and the path
template from it before the request is routed.
"""

import pytest
from fastapi.testclient import TestClient
from starlette.types import Receive, Scope, Send

from app.main import app
from app.middleware.matched_route import matched_route


@pytest.mark.parametrize(
    ("method", "path", "template"),
    [
        ("GET", "/", "/"),
        ("GET", "/api/v1/health", "/api/v1/health"),
        ("HEAD", "/api/v1/health", "/api/v1/health"),
        ("GET", "/api/v1/skills/admin/all", "/api/v1/skills/admin/all"),
        ("GET", "/api/v1/skills/no-such-id", "/api/v1/skills/{skill_id}"),
        ("POST", "/api/v1/documents/upload", "/api/v1/documents/upload"),
    ],
)
def test_it_is_the_route_that_answers(
    client: TestClient, method: str, path: str, template: str
) -> None:
    seen: list[tuple[str | None, bool]] = []

    async def probe(scope: Scope, receive: Receive, send: Send) -> None:
        route = matched_route({**scope, "app": app})
        await app(scope, receive, send)
        assert route is not None
        # The router leaves the endpoint it picked in the scope.
        seen.append((route.path, route.endpoint is scope["endpoint"]))

    TestClient(probe).request(method, path)
    assert seen == [(template, True)]


@pytest.mark.parametrize(
    ("method", "path"), [("GET", "/no-such-path"), ("DELETE", "/api/v1/health")]
)
def test_a_404_and_a_405_have_none(method: str, path: str) -> None:
    assert matched_route({"type": "http", "method": method, "path": path, "app": app}) is None


def test_a_file_has_its_mount_and_no_endpoint() -> None:
    route = matched_route({"type": "http", "method": "GET", "path": "/static/x.pdf", "app": app})
    assert route is not None
    assert (route.path, route.endpoint) == ("/static", None)
