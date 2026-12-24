import pytest

from app.services.odds_client import OddsClient, _is_match, normalize_team_name


@pytest.mark.parametrize("kalshi, sportsbook, expected", [
    ("Spain", "spain", True),             # exact, ignoring case
    ("Korea", "South Korea", True),       # one contains the other
    ("usa", "united states", True),       # alias in TEAM_ALIASES
    ("netherlands", "holland", True),     # alias in TEAM_ALIASES
    ("colombia", "columbia", True),       # fuzzy: 7 letters line up, 2*7/16 = 0.875
    ("brazil", "japan", False),           # clearly different
])
def test_is_match(kalshi, sportsbook, expected):
    """Two spellings of the same team match, and different teams do not."""
    assert _is_match(kalshi, sportsbook) is expected


@pytest.mark.parametrize("name, expected", [
    ("IR Iran", "Iran"),
    ("Korea Republic", "South Korea"),
    ("Côte d'Ivoire", "Ivory Coast"),
    ("Spain", "Spain"),
    ("", ""),
    (None, None),
])
def test_normalize_team_name(name, expected):
    """Known aliases are renamed and everything else passes through."""
    assert normalize_team_name(name) == expected


# match_event only compares lists that are passed in, so no network is used.
# fetch_events (the method that calls the real API) is never called.
EVENTS = [
    {"home_team": "Brazil", "away_team": "Japan"},
    {"home_team": "France", "away_team": "Senegal"},
]


@pytest.mark.parametrize("home, away", [
    ("France", "Senegal"),   # same order as the sportsbook
    ("Senegal", "France"),   # home and away flipped
])
def test_match_event_finds_the_game(home, away):
    """The right event is found whichever team is listed as home."""
    result = OddsClient(sport="fifa").match_event(EVENTS, home, away)

    assert result == {"home_team": "France", "away_team": "Senegal"}


def test_match_event_returns_none_without_a_match():
    """A game the sportsbooks do not list gives None."""
    result = OddsClient(sport="fifa").match_event(EVENTS, "Spain", "Germany")

    assert result is None
