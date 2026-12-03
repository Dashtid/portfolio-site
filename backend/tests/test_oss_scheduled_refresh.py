"""Tests for the background OSS-dashboard refresh in ``app.main``.

Context: until 2026-08-25 the dashboard refreshed only when a human clicked
the admin button. Nobody did for four weeks, so a NOT NULL crash inside
``refresh()`` stayed invisible while the homepage served a frozen strip.
The scheduler exists so freshness stops depending on someone remembering;
these tests pin the properties that make it safe to run unattended.
"""

import asyncio
import contextlib
from unittest.mock import patch

import pytest

from app.main import (
    OSS_REFRESH_FIRST_DELAY_SECONDS,
    OSS_REFRESH_INTERVAL_SECONDS,
    refresh_oss_dashboard_periodically,
)


class _Result:
    contributions_count = 7
    rate_limit_remaining = 4990


async def _run_loop(*, refresh, sleeps: int = 2) -> list[float]:
    """Drive the loop until its `sleeps`-th sleep cancels it; return every delay asked for.

    The default of two sleeps is exactly one loop pass.
    """
    delays: list[float] = []
    real_sleep = asyncio.sleep

    async def fake_sleep(delay):
        delays.append(delay)
        if len(delays) >= sleeps:
            raise asyncio.CancelledError
        await real_sleep(0)

    class _Service:
        def __init__(self):
            self.refresh = refresh

    with (
        patch("app.main.asyncio.sleep", fake_sleep),
        patch("app.services.oss_sync.oss_sync_service", _Service()),
        contextlib.suppress(asyncio.CancelledError),
    ):
        await refresh_oss_dashboard_periodically()
    return delays


class TestScheduledOssRefresh:
    def test_interval_is_six_hours(self):
        """Cheap against a 5000/hour budget, and the cadence the sync
        service's own httpx-lifecycle comment already assumes."""
        assert OSS_REFRESH_INTERVAL_SECONDS == 6 * 60 * 60

    def test_first_run_comes_two_minutes_after_boot(self):
        """A deploy restarts the process; the strip must not wait a whole
        interval for its first refresh after one."""
        assert OSS_REFRESH_FIRST_DELAY_SECONDS == 120

    @pytest.mark.anyio
    async def test_first_refresh_after_the_boot_delay_then_every_interval(self, monkeypatch):
        """One short wait after boot, then the six-hour cadence as before."""
        monkeypatch.setattr("app.config.settings.GITHUB_OSS_DASHBOARD_PAT", "token")
        events: list[str] = []

        async def refresh(_session):
            events.append("refresh")
            return _Result()

        delays = await _run_loop(refresh=refresh, sleeps=3)

        assert delays == [
            OSS_REFRESH_FIRST_DELAY_SECONDS,
            OSS_REFRESH_INTERVAL_SECONDS,
            OSS_REFRESH_INTERVAL_SECONDS,
        ]
        assert events == ["refresh", "refresh"]

    @pytest.mark.anyio
    async def test_a_failed_first_refresh_still_waits_the_full_interval(self, monkeypatch):
        """A refresh that raises must not put the loop back on the short boot
        delay: a failing GitHub call is retried every interval, no sooner."""
        monkeypatch.setattr("app.config.settings.GITHUB_OSS_DASHBOARD_PAT", "token")
        called = {"n": 0}

        async def exploding_refresh(_session):
            called["n"] += 1
            raise RuntimeError("GitHub is down")

        delays = await _run_loop(refresh=exploding_refresh, sleeps=3)

        assert delays == [
            OSS_REFRESH_FIRST_DELAY_SECONDS,
            OSS_REFRESH_INTERVAL_SECONDS,
            OSS_REFRESH_INTERVAL_SECONDS,
        ]
        assert called["n"] == 2

    @pytest.mark.anyio
    async def test_without_a_pat_the_loop_still_moves_to_the_interval(self, monkeypatch):
        """A skipped pass counts as the first run: no PAT means one check per
        interval after the boot delay, not one every two minutes."""
        monkeypatch.setattr("app.config.settings.GITHUB_OSS_DASHBOARD_PAT", None)
        called = {"n": 0}

        async def refresh(_session):
            called["n"] += 1
            return _Result()

        delays = await _run_loop(refresh=refresh, sleeps=3)

        assert delays == [
            OSS_REFRESH_FIRST_DELAY_SECONDS,
            OSS_REFRESH_INTERVAL_SECONDS,
            OSS_REFRESH_INTERVAL_SECONDS,
        ]
        assert called["n"] == 0

    @pytest.mark.anyio
    async def test_sleeps_before_the_first_refresh(self, monkeypatch):
        """Boot must stay fast, and a crash-looping machine must not be able
        to hammer the GitHub API on every restart."""
        order = []

        async def refresh(_session):
            order.append("refresh")
            return _Result()

        real_sleep = asyncio.sleep
        calls = {"n": 0}

        async def fake_sleep(_delay):
            calls["n"] += 1
            order.append("sleep")
            if calls["n"] >= 2:
                raise asyncio.CancelledError
            await real_sleep(0)

        monkeypatch.setattr("app.config.settings.GITHUB_OSS_DASHBOARD_PAT", "token")

        class _Service:
            pass

        service = _Service()
        service.refresh = refresh  # type: ignore[attr-defined]

        with (
            patch("app.main.asyncio.sleep", fake_sleep),
            patch("app.services.oss_sync.oss_sync_service", service),
            contextlib.suppress(asyncio.CancelledError),
        ):
            await refresh_oss_dashboard_periodically()

        assert order[0] == "sleep"

    @pytest.mark.anyio
    async def test_a_github_failure_never_escapes_the_loop(self, monkeypatch):
        """A GitHub outage or an expired PAT must not take the API process
        down — the strip keeps serving the last good rows instead."""
        monkeypatch.setattr("app.config.settings.GITHUB_OSS_DASHBOARD_PAT", "token")
        called = {"n": 0}

        async def exploding_refresh(_session):
            called["n"] += 1
            raise RuntimeError("GitHub is down")

        # Must not raise.
        await _run_loop(refresh=exploding_refresh)
        # ...and it must have actually reached the refresh, or this test
        # would be passing for the wrong reason (a silently-failed patch
        # would skip the call and swallow nothing at all).
        assert called["n"] == 1

    @pytest.mark.anyio
    async def test_skips_entirely_when_no_pat_is_configured(self, monkeypatch):
        """No PAT (dev, CI, a fresh environment) means no pointless GitHub
        call and no error-log noise every six hours."""
        monkeypatch.setattr("app.config.settings.GITHUB_OSS_DASHBOARD_PAT", None)
        called = {"n": 0}

        async def refresh(_session):
            called["n"] += 1
            return _Result()

        await _run_loop(refresh=refresh)
        assert called["n"] == 0
