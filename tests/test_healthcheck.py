import asyncio

import httpx
import pytest

import app.services.snapshot_service as snapshot_service
from app.core.config import settings
from app.services import cycle_stats, healthcheck

FAKE_URL = "https://hc.invalid/test-uuid"


@pytest.fixture
def pings_sent(monkeypatch):
    """Record requests instead of sending them."""
    sent = []

    async def fake_get(self, url):
        sent.append(url)
        return httpx.Response(200, text="OK", request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)
    return sent


@pytest.mark.parametrize("healthy, expected", [
    (True, FAKE_URL),
    (False, FAKE_URL + "/fail"),
])
def test_ping_url_matches_the_result(monkeypatch, pings_sent, healthy, expected):
    monkeypatch.setattr(settings, "HEALTHCHECK_PING_URL", FAKE_URL)

    asyncio.run(healthcheck.ping_healthcheck(healthy))

    assert pings_sent == [expected]


def test_no_url_means_no_ping(pings_sent, capsys):
    asyncio.run(healthcheck.ping_healthcheck(True))

    assert pings_sent == []
    assert "not set" in capsys.readouterr().out


def test_unknown_check_is_logged(monkeypatch, capsys):
    async def fake_get(self, url):
        request = httpx.Request("GET", url)
        return httpx.Response(200, text="OK (not found)", request=request)

    monkeypatch.setattr(settings, "HEALTHCHECK_PING_URL", FAKE_URL)
    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    asyncio.run(healthcheck.ping_healthcheck(True))

    output = capsys.readouterr().out
    assert "not accepted" in output
    assert "test-uuid" not in output


def test_failed_ping_does_not_raise_or_log_the_url(monkeypatch, capsys):
    async def fake_get(self, url):
        raise httpx.ConnectTimeout(f"timed out calling {url}")

    monkeypatch.setattr(settings, "HEALTHCHECK_PING_URL", FAKE_URL)
    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    asyncio.run(healthcheck.ping_healthcheck(True))

    output = capsys.readouterr().out
    assert "ConnectTimeout" in output
    assert "test-uuid" not in output


class StopLoop(Exception):
    pass


def test_one_bad_sport_fails_the_whole_cycle(monkeypatch):
    pings = []

    async def fake_cycle(sport):
        stats = cycle_stats.new_stats()
        if sport == "nba":
            stats["api_errors"] = 1
        return stats

    async def fake_ping(healthy):
        pings.append(healthy)

    async def stop_after_one_cycle(seconds):
        raise StopLoop

    live = {"nfl": {"status": "live"}, "nba": {"status": "live"}}
    monkeypatch.setattr(snapshot_service, "SPORTS_CONFIG", live)
    monkeypatch.setattr(snapshot_service, "snapshot_all_matches", fake_cycle)
    monkeypatch.setattr(snapshot_service, "ping_healthcheck", fake_ping)
    monkeypatch.setattr(snapshot_service.asyncio, "sleep", stop_after_one_cycle)
    monkeypatch.setattr(cycle_stats, "latest_cycles", {})

    with pytest.raises(StopLoop):
        asyncio.run(snapshot_service.start_snapshot_loop())

    assert pings == [False]
