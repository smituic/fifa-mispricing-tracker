import asyncio

import httpx

from app.services.odds_client import OddsClient


def test_failed_request_does_not_log_api_key(monkeypatch, capsys):
    """A rejected Odds API call logs the status code, never the key."""
    async def fake_get(self, url, params=None):
        request = httpx.Request("GET", url, params=params)
        return httpx.Response(401, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "get", fake_get)

    client = OddsClient(sport="nfl")
    client.api_key = "secret-key-123"

    assert asyncio.run(client.fetch_events()) == []

    output = capsys.readouterr().out
    assert "secret-key-123" not in output
    assert "HTTP 401" in output
    assert client.failed