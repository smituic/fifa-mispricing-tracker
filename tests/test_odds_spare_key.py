import asyncio
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

import app.services.snapshot_service as snapshot_service
from app.core.config import SPORTS_CONFIG, settings
from app.main import app
from app.services import cycle_stats
from app.services.odds_client import OddsClient

OWN_KEY = "own-key-111"
SPARE_KEY = "spare-key-222"
EVENTS = [{"home_team": "Boston Celtics", "away_team": "New York Knicks"}]
NO_CREDITS = (401, {"json": {"error_code": "OUT_OF_USAGE_CREDITS"}})
SUCCESS = (200, {"json": EVENTS, "headers": {"x-requests-remaining": "321"}})


@pytest.fixture(autouse=True)
def fake_keys(monkeypatch):
    """Set both keys, so the local .env cannot change the results."""
    monkeypatch.setattr(settings, "ODDS_API_KEY_NBA", OWN_KEY)
    monkeypatch.setattr(settings, "ODDS_API_KEY", SPARE_KEY)


@pytest.fixture
def odds_api(monkeypatch):
    """Answer each request from a queue and record which key it used."""
    api = SimpleNamespace(replies=[], keys_used=[])

    async def fake_get(self, url, params=None):
        api.keys_used.append(params["apiKey"])
        reply = api.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        status, content = reply
        request = httpx.Request("GET", url, params=params)
        return httpx.Response(status, request=request, **content)

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)
    return api


def fetch(client):
    return asyncio.run(client.fetch_events())


def test_working_key_never_touches_the_spare(odds_api):
    odds_api.replies = [SUCCESS]
    client = OddsClient(sport="nba")

    assert fetch(client) == EVENTS
    assert odds_api.keys_used == [OWN_KEY]
    assert not client.failed
    assert not client.used_spare_key


def test_out_of_credits_retries_with_the_spare(odds_api, capsys):
    odds_api.replies = [NO_CREDITS, SUCCESS]
    client = OddsClient(sport="nba")

    assert fetch(client) == EVENTS
    assert odds_api.keys_used == [OWN_KEY, SPARE_KEY]
    assert client.api_key == OWN_KEY
    assert client.used_spare_key
    assert not client.failed

    output = capsys.readouterr().out
    assert "[nba] Spare Odds API key used, credits remaining: 321" in output
    assert OWN_KEY not in output
    assert SPARE_KEY not in output


@pytest.mark.parametrize("second_reply", [
    NO_CREDITS,
    (500, {"text": "server error"}),
    (200, {"text": "not json"}),
    httpx.ConnectTimeout(f"timed out calling ?apiKey={SPARE_KEY}"),
])
def test_failed_retry_is_an_error_and_stops_there(odds_api, capsys, second_reply):
    odds_api.replies = [NO_CREDITS, second_reply]
    client = OddsClient(sport="nba")

    assert fetch(client) == []
    assert odds_api.keys_used == [OWN_KEY, SPARE_KEY]
    assert client.failed
    assert not client.used_spare_key

    output = capsys.readouterr().out
    assert "spare key): " in output
    assert OWN_KEY not in output
    assert SPARE_KEY not in output


@pytest.mark.parametrize("reply", [
    (401, {"json": {"error_code": "INVALID_KEY"}}),
    (429, {"json": {"error_code": "EXCEEDED_FREQ_LIMIT"}}),
    (401, {"json": {"message": "no code here"}}),
    (401, {"json": ["OUT_OF_USAGE_CREDITS"]}),
    (401, {"text": "OUT_OF_USAGE_CREDITS"}),
    (401, {}),
    (500, {"text": "server error"}),
    httpx.ReadTimeout("timed out"),
    httpx.ConnectError("no connection"),
])
def test_other_errors_do_not_retry(odds_api, reply):
    odds_api.replies = [reply]
    client = OddsClient(sport="nba")

    assert fetch(client) == []
    assert odds_api.keys_used == [OWN_KEY]
    assert client.failed
    assert not client.used_spare_key


@pytest.mark.parametrize("own_key", [SPARE_KEY, None])
def test_no_retry_when_both_keys_are_the_same(monkeypatch, odds_api, own_key):
    monkeypatch.setattr(settings, "ODDS_API_KEY_NBA", own_key)
    odds_api.replies = [NO_CREDITS]
    client = OddsClient(sport="nba")

    assert fetch(client) == []
    assert odds_api.keys_used == [SPARE_KEY]
    assert client.failed


def test_next_call_tries_the_own_key_first_and_resets_the_flag(odds_api):
    odds_api.replies = [NO_CREDITS, SUCCESS, SUCCESS]
    client = OddsClient(sport="nba")

    fetch(client)
    assert client.used_spare_key
    client._cache_data = None
    fetch(client)

    assert odds_api.keys_used == [OWN_KEY, SPARE_KEY, OWN_KEY]
    assert not client.used_spare_key


def test_failed_resets_on_the_next_call(odds_api):
    odds_api.replies = [(500, {}), SUCCESS]
    client = OddsClient(sport="nba")

    fetch(client)
    assert client.failed
    fetch(client)

    assert not client.failed


def test_cached_result_did_not_use_the_spare(odds_api):
    odds_api.replies = [NO_CREDITS, SUCCESS]
    client = OddsClient(sport="nba")

    fetch(client)
    assert fetch(client) == EVENTS

    assert odds_api.keys_used == [OWN_KEY, SPARE_KEY]
    assert not client.used_spare_key


@pytest.mark.parametrize("second_reply, api_errors, used_spare, healthy", [
    (SUCCESS, 0, True, True),
    (NO_CREDITS, 1, False, False),
])
def test_cycle_and_status_report_the_spare(
    monkeypatch, tmp_path, odds_api, second_reply, api_errors, used_spare, healthy
):
    class FakeKalshi:
        def __init__(self, base_url):
            pass

        async def get_markets(self, **kwargs):
            return {"markets": []}

        async def close(self):
            pass

    monkeypatch.setattr(snapshot_service, "KalshiClient", FakeKalshi)
    monkeypatch.setattr(snapshot_service, "DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setitem(SPORTS_CONFIG["nba"], "status", "live")
    snapshot_service.init_db()
    odds_api.replies = [NO_CREDITS, second_reply]

    stats = asyncio.run(snapshot_service.snapshot_all_matches(sport="nba"))
    monkeypatch.setitem(cycle_stats.latest_cycles, "nba", stats)
    # No `with`, so the snapshot loop never starts
    nba = TestClient(app).get("/status").json()["sports"]["nba"]

    assert nba["healthy"] is healthy
    assert nba["last_cycle"]["api_errors"] == api_errors
    assert nba["last_cycle"]["used_spare_key"] is used_spare
