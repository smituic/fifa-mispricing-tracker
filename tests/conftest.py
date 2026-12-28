import os
os.environ.setdefault("ODDS_API_KEY", "test-key")
# WHY: app/core/config.py runs Settings() as soon as it is imported, and
# ODDS_API_KEY has no default. pytest loads conftest.py before any test module,
# so the variable exists before anything imports the app. setdefault keeps a
# value that is already set in your shell.

import pytest


def make_book(prices):
    """Build one bookmaker entry from a {outcome name: decimal odds} dict."""
    outcomes = [{"name": name, "price": price} for name, price in prices.items()]
    return {"markets": [{"key": "h2h", "outcomes": outcomes}]}


@pytest.fixture
def sample_event():
    """A 3-way Odds API event (home / draw / away) quoted by three books."""
    return {
        "home_team": "France",
        "away_team": "Senegal",
        "commence_time": "2026-06-16T19:00:00Z",
        "bookmakers": [
            make_book({"France": 2.0, "Draw": 3.0, "Senegal": 4.0}),
            make_book({"France": 2.0, "Draw": 4.0, "Senegal": 4.0}),
            make_book({"France": 2.5, "Draw": 2.5, "Senegal": 5.0}),
        ],
    }


@pytest.fixture
def two_way_event():
    """A 2-way (moneyline) Odds API event quoted by three books."""
    return {
        "home_team": "Boston Celtics",
        "away_team": "New York Knicks",
        "commence_time": "2026-12-25T17:00:00Z",
        "bookmakers": [
            make_book({"Boston Celtics": 1.6, "New York Knicks": 2.0}),
            make_book({"Boston Celtics": 2.0, "New York Knicks": 2.0}),
            make_book({"Boston Celtics": 1.25, "New York Knicks": 5.0}),
        ],
    }


@pytest.fixture
def kalshi_match():
    """A match in the shape MispricingEngine.analyze_match expects."""
    return {
        "match": "France vs Senegal",
        "outcomes": [
            {"team": "France", "implied_bid_prob": 0.48, "implied_ask_prob": 0.52,
             "mid_price": 0.50, "confidence_score": 7.0, "liquidity_score": 8.0},
            {"team": "Tie", "implied_bid_prob": 0.28, "implied_ask_prob": 0.32,
             "mid_price": 0.30, "confidence_score": 6.0, "liquidity_score": 5.0},
            {"team": "Senegal", "implied_bid_prob": 0.18, "implied_ask_prob": 0.22,
             "mid_price": 0.20, "confidence_score": 5.0, "liquidity_score": 4.0},
        ],
    }


@pytest.fixture(autouse=True)
def no_real_healthcheck_ping(monkeypatch):
    """Blank the ping URL in every test, even if .env holds the real one."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "HEALTHCHECK_PING_URL", None)
