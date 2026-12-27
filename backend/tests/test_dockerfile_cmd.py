"""The production uvicorn command line: parsed as uvicorn parses it, and run.

TestClient never starts uvicorn, so nothing else in the suite sees these
flags: a regression in the image's CMD would pass every other test.
"""

import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
from uvicorn.main import main as uvicorn_cli

from tests.conftest import TEST_DATABASE_URL

_BACKEND = Path(__file__).resolve().parents[1]
DOCKERFILE = _BACKEND / "Dockerfile"


def _cmd() -> list[str]:
    """The exec-form CMD array of the final stage, line continuations joined."""
    text = re.sub(r"\\\r?\n", " ", DOCKERFILE.read_text(encoding="utf-8"))
    cmds = [line for line in text.splitlines() if line.startswith("CMD [")]
    return json.loads(cmds[-1].removeprefix("CMD "))


def _uvicorn_params() -> dict[str, Any]:
    cmd = _cmd()
    assert cmd[:4] == ["python", "-m", "uvicorn", "app.main:app"]
    return uvicorn_cli.make_context("uvicorn", cmd[3:]).params


def test_proxy_headers_are_off() -> None:
    """uvicorn must not take the client address or scheme from forwarding headers.

    With proxy headers on and every peer trusted, request.client became the
    leftmost X-Forwarded-For entry, which Fly's proxy passes through from the
    client. uvicorn turns proxy headers on by default, so the flag is explicit.
    """
    assert _uvicorn_params()["proxy_headers"] is False


def test_access_log_is_off() -> None:
    """uvicorn's access line prints the peer address and the raw query string.

    The OAuth callback carries its code and state in the query string, which
    LoggingMiddleware redacts; uvicorn's own line would print them as sent.
    """
    assert _uvicorn_params()["access_log"] is False


def test_websocket_upgrades_are_off() -> None:
    """The app has no WebSocket route, so uvicorn upgrades no connection.

    With the default --ws auto and a WebSocket library installed, uvicorn hands
    every request asking to upgrade to that library before the app's
    middleware runs; with none, the request is served as plain HTTP.
    """
    assert _uvicorn_params()["ws"] == "none"


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
    return port


def _first_answer(server: subprocess.Popen[bytes], url: str) -> httpx.Response | None:
    """The first response from url; None if the server ends or 60 seconds pass."""
    deadline = time.monotonic() + 60
    with httpx.Client(trust_env=False, timeout=10) as http:
        while server.poll() is None and time.monotonic() < deadline:
            try:
                return http.get(url)
            except httpx.TransportError:
                time.sleep(0.25)
    return None


@pytest.mark.usefixtures("client")
def test_the_command_starts_a_server_that_reaches_the_database(tmp_path: Path) -> None:
    """The CMD's server answers the readiness check fly.toml asks for, then stops.

    A release of uvicorn, httptools, uvloop or asyncpg that fails only behind
    a real server would otherwise show first in a deploy. The client fixture
    creates the tables and drops them again; the server opens the same database.
    """
    if sys.platform == "linux":
        # uvicorn falls back to asyncio without it, and the image has it.
        assert importlib.util.find_spec("uvloop")
    port = _free_port()
    env = {
        **os.environ,
        "DATABASE_URL": TEST_DATABASE_URL.render_as_string(hide_password=False),
        "UPLOAD_DIR": str(tmp_path / "uploads"),
        "SENTRY_DSN": "",
    }
    for name in ("ENVIRONMENT", "FLY_APP_NAME"):
        env.pop(name, None)
    log = tmp_path / "server.log"
    with log.open("wb") as output:
        server = subprocess.Popen(
            # uvicorn takes the last of a repeated option.
            [sys.executable, *_cmd()[1:], "--host", "127.0.0.1", "--port", str(port)],
            cwd=_BACKEND,
            env=env,
            stdout=output,
            stderr=subprocess.STDOUT,
        )
        try:
            answer = _first_answer(server, f"http://127.0.0.1:{port}/api/v1/health/ready")
        finally:
            server.terminate()
            try:
                server.wait(timeout=30)
            except subprocess.TimeoutExpired:
                server.kill()
                raise

    assert answer is not None, log.read_text(encoding="utf-8", errors="replace")[-4000:]
    assert answer.status_code == 200, answer.text
    assert answer.json()["checks"]["database"]["status"] == "connected"
