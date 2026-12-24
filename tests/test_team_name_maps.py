import pytest

from app.services.team_name_maps import (
    SPORT_CODE_SETS,
    codes_to_names,
    normalize_team_name,
    parse_event_ticker,
    resolve_outcome_team,
)


@pytest.mark.parametrize("name, sport, expected", [
    ("IR Iran", "fifa", "Iran"),
    ("Tie", "fifa", "Draw"),
    ("Brazil", "fifa", "Brazil"),
    ("Seattle", "mlb", "Seattle"),       # the mlb map is empty
    ("IR Iran", "cricket", "IR Iran"),   # unknown sport: unchanged
])
def test_normalize_team_name(name, sport, expected):
    """Names are translated only for sports that have a map entry."""
    assert normalize_team_name(name, sport) == expected


@pytest.mark.parametrize("ticker, expected", [
    ("KXMLBGAME-26JUN251235SEAPIT", ("SEA", "PIT")),    # 3 + 3 letters
    ("KXMLBGAME-26JUN251940KCTB", ("KC", "TB")),        # 2 + 2
    ("KXMLBGAME-26JUN251310SDLAD", ("SD", "LAD")),      # 2 + 3
    ("KXMLBGAME-26JUN251705NYYBOS", ("NYY", "BOS")),    # 3 + 3
    ("KXMLBGAME26JUN251235SEAPIT", None),               # no hyphen
    ("KXWCGAME-26JUN21NZLEGY", None),                   # FIFA-shaped ticker
    ("KXMLBGAME-26JUN251235SEAZZZ", None),              # unknown code
])
def test_parse_event_ticker(ticker, expected):
    """Away and home codes are split correctly, or None if that is not possible."""
    assert parse_event_ticker(ticker, SPORT_CODE_SETS["mlb"]) == expected


@pytest.mark.parametrize("away, home, expected", [
    ("SEA", "PIT", ("Seattle Mariners", "Pittsburgh Pirates")),
    ("SEA", "ZZZ", ("Seattle Mariners", None)),
    ("ZZZ", "PIT", (None, "Pittsburgh Pirates")),
])
def test_codes_to_names(away, home, expected):
    """Codes become full team names; an unknown code gives None for that side."""
    assert codes_to_names(away, home, sport="mlb") == expected


def test_resolve_outcome_team_uses_ticker_code():
    """The team code on the market ticker wins over the subtitle text."""
    market = {
        "ticker": "KXMLBGAME-26JUN251235SEAPIT-PIT",
        "yes_sub_title": "Seattle",  # deliberately disagrees with the code
    }

    result = resolve_outcome_team(market, "Seattle Mariners", "Pittsburgh Pirates")

    assert result == "Pittsburgh Pirates"


@pytest.mark.parametrize("subtitle, expected", [
    ("Seattle", "Seattle Mariners"),
    ("Pittsburgh", "Pittsburgh Pirates"),
])
def test_resolve_outcome_team_falls_back_to_subtitle(subtitle, expected):
    """Without a code, the subtitle picks the closer of the game's two teams."""
    market = {"yes_sub_title": subtitle}

    result = resolve_outcome_team(market, "Seattle Mariners", "Pittsburgh Pirates")

    assert result == expected


def test_resolve_outcome_team_with_nothing_to_go_on():
    """No code and no subtitle means no guess."""
    market = {"ticker": "", "yes_sub_title": ""}

    result = resolve_outcome_team(market, "Seattle Mariners", "Pittsburgh Pirates")

    assert result is None
