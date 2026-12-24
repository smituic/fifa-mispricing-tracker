import pytest

from app.core.config import settings
from app.services.archive_service import _signal_from_ev, _spread_pct


@pytest.mark.parametrize("ev, expected", [
    (None, "Fair"),
    (0.08, "Undervalued"),
    (-0.08, "Overvalued"),
    (0.02, "Fair"),
    (0.05, "Fair"),    # exactly the threshold
    (-0.05, "Fair"),
])
def test_signal_from_ev(monkeypatch, ev, expected):
    """Archived results are classified with the same rules as live ones."""
    # Unlike test_mispricing.py: _signal_from_ev reads settings.MIN_EV_SIGNAL
    # every time it is CALLED, so patching the settings object works here.
    # MispricingEngine copied the value into a class attribute at import time.
    monkeypatch.setattr(settings, "MIN_EV_SIGNAL", 0.05)

    assert _signal_from_ev(ev) == expected


@pytest.mark.parametrize("bid, ask, expected", [
    (None, 0.52, 0.0),
    (0.48, None, 0.0),
    (0.0, 0.0, 0.0),        # mid is 0: must not divide by zero
    (0.48, 0.52, 0.08),     # (0.52 - 0.48) / 0.50 = 0.08
    (0.10, 0.20, 0.6667),   # 0.10 / 0.15 = 0.66666..., rounded to 4 places
])
def test_spread_pct(bid, ask, expected):
    """Spread is the bid-ask gap as a fraction of the mid price."""
    assert _spread_pct(bid, ask) == pytest.approx(expected)
