import pytest

from app.services.match_analysis_service import (
    clamp_score,
    confidence_label,
    liquidity_label,
    normalize_team_name,
    strip_reg_time_prefix,
)


@pytest.mark.parametrize("value, expected", [
    (None, 0.0),
    (-5, 0.0),
    (3.456, 3.46),
    (11, 10.0),
])
def test_clamp_score(value, expected):
    """Scores always stay between 0 and 10, with 2 decimal places."""
    assert clamp_score(value) == pytest.approx(expected)


@pytest.mark.parametrize("score, confidence, liquidity", [
    (0, "Very Low", "Very Thin"),
    (2.49, "Very Low", "Very Thin"),
    (2.5, "Low", "Thin"),
    (4.49, "Low", "Thin"),
    (4.5, "Moderate", "Tradable"),
    (6.49, "Moderate", "Tradable"),
    (6.5, "High", "Liquid"),
    (8.49, "High", "Liquid"),
    (8.5, "Very High", "Deep"),
    (10, "Very High", "Deep"),
])
def test_score_labels(score, confidence, liquidity):
    """Each label changes exactly at its boundary."""
    assert confidence_label(score) == confidence
    assert liquidity_label(score) == liquidity


@pytest.mark.parametrize("name, expected", [
    ("IR Iran", "Iran"),
    ("Korea Republic", "South Korea"),
    ("DR Congo", "Congo"),
    ("Tie", "Draw"),
    ("Spain", "Spain"),   # unknown names are unchanged
    ("", ""),
    (None, None),
])
def test_normalize_team_name(name, expected):
    """Kalshi team names are translated to sportsbook names."""
    assert normalize_team_name(name) == expected


# Regression: Kalshi prefixes knockout subtitles with "Reg Time: ". Nothing
# matched the sportsbook names, so the analysis came back EMPTY without any
# error, all through the knockout stage.
@pytest.mark.parametrize("raw, expected", [
    ("Reg Time: Spain", "Spain"),
    ("Spain", "Spain"),
    (None, None),
    ("Reg Time: Tie", "Tie"),
])
def test_strip_reg_time_prefix(raw, expected):
    """The knockout-stage prefix is removed and nothing else changes."""
    assert strip_reg_time_prefix(raw) == expected


def test_prefixed_name_matches_sportsbook_name():
    """After stripping and normalizing, a knockout outcome matches the sportsbook."""
    sportsbook_fair = {"South Korea": 0.40}

    team = normalize_team_name(strip_reg_time_prefix("Reg Time: Korea Republic"))

    assert team in sportsbook_fair
