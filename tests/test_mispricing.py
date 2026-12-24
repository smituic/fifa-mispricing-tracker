import pytest

from app.services.mispricing import MispricingEngine


# autouse=True means every test in this file gets this fixture automatically.
@pytest.fixture(autouse=True)
def fixed_threshold(monkeypatch):
    # THRESHOLD = settings.MIN_EV_SIGNAL is a CLASS attribute, evaluated once
    # when the module is imported. Changing settings or the env var afterwards
    # does nothing, so the class attribute itself has to be patched.
    monkeypatch.setattr(MispricingEngine, "THRESHOLD", 0.05)


def one_outcome(team, ask=0.52, mid=0.50):
    """A match with a single Kalshi outcome."""
    return {"outcomes": [{
        "team": team,
        "implied_bid_prob": 0.48,
        "implied_ask_prob": ask,
        "mid_price": mid,
    }]}


@pytest.mark.parametrize("fair, spread, signal", [
    (0.60, 0.10, "Undervalued"),   # 0.60 - 0.50 is above +0.05
    (0.40, -0.10, "Overvalued"),   # 0.40 - 0.50 is below -0.05
    (0.52, 0.02, "Fair"),          # inside the band
    (0.55, 0.05, "Fair"),          # exactly +0.05: the code uses >, not >=
    (0.45, -0.05, "Fair"),         # exactly -0.05: the code uses <, not <=
])
def test_signal_classification(fair, spread, signal):
    """The signal depends on how far the fair probability is from Kalshi's mid."""
    result = MispricingEngine().analyze_match(one_outcome("France"), {"France": fair})

    assert result[0]["spread"] == pytest.approx(spread)
    assert result[0]["expected_value"] == pytest.approx(spread)
    assert result[0]["signal"] == signal


def test_full_match(kalshi_match):
    """Each outcome in a match is compared with its own fair probability."""
    fair = {"France": 0.60, "Draw": 0.30, "Senegal": 0.10}
    # France 0.60-0.50 = +0.10, Draw 0.30-0.30 = 0, Senegal 0.10-0.20 = -0.10

    result = MispricingEngine().analyze_match(kalshi_match, fair)

    assert [(r["team"], r["signal"]) for r in result] == [
        ("France", "Undervalued"),
        ("Draw", "Fair"),
        ("Senegal", "Overvalued"),
    ]


@pytest.mark.parametrize("kalshi_name, sportsbook_name", [
    ("Tie", "Draw"),
    ("IR Iran", "Iran"),
])
def test_kalshi_names_are_translated(kalshi_name, sportsbook_name):
    """Kalshi's wording is renamed so it can be found in the sportsbook data."""
    result = MispricingEngine().analyze_match(
        one_outcome(kalshi_name), {sportsbook_name: 0.60}
    )

    assert result[0]["team"] == sportsbook_name


def test_outcome_without_fair_probability_is_skipped(kalshi_match):
    """No sportsbook price means no signal for that outcome."""
    result = MispricingEngine().analyze_match(kalshi_match, {"France": 0.60})

    assert [r["team"] for r in result] == ["France"]


@pytest.mark.parametrize("outcome_prices, expected_spread", [
    ({"mid_price": 0.40}, 0.20),    # mid is used: 0.60 - 0.40
    ({"mid_price": None}, 0.08),    # falls back to ask: 0.60 - 0.52
    ({}, 0.08),                     # key missing: same fallback
])
def test_mid_price_with_ask_fallback(outcome_prices, expected_spread):
    """The comparison uses the mid price, or the ask when there is no mid."""
    outcome = {"team": "France", "implied_bid_prob": None, "implied_ask_prob": 0.52}
    outcome.update(outcome_prices)

    result = MispricingEngine().analyze_match(
        {"outcomes": [outcome]}, {"France": 0.60}
    )

    assert result[0]["spread"] == pytest.approx(expected_spread)
