import pytest

from app.services.sportsbook_fair_model import SportsbookConsensusModel

model = SportsbookConsensusModel()


def test_known_three_way_odds(sample_event):
    """Decimal odds are converted to probabilities with the bookmaker margin removed."""
    event = {"bookmakers": sample_event["bookmakers"][:1]}  # first book: 2.0 / 3.0 / 4.0
    # implied: 1/2 = 6/12, 1/3 = 4/12, 1/4 = 3/12, total = 13/12 (the extra is vig)
    # fair:    6/13 = 0.4615, 4/13 = 0.3077, 3/13 = 0.2308

    result = model.compute_fair_probabilities(event)

    assert result == pytest.approx(
        {"France": 0.4615, "Draw": 0.3077, "Senegal": 0.2308}
    )
    assert sum(result.values()) == pytest.approx(1.0, abs=0.001)


def test_three_books_still_sum_to_one(sample_event):
    """The consensus of several books is still a set of probabilities adding to 1."""
    result = model.compute_fair_probabilities(sample_event)

    # Each value is rounded to 4 places, so allow a tiny gap from 1.0.
    assert sum(result.values()) == pytest.approx(1.0, abs=0.001)


def test_two_way_market(two_way_event):
    """Moneyline sports with no draw are priced when market_type is '2way'."""
    event = {"bookmakers": two_way_event["bookmakers"][:1]}  # 1.6 / 2.0
    # implied: 0.625 and 0.5, total 1.125
    # fair:    0.625/1.125 = 5/9 = 0.5556, 0.5/1.125 = 4/9 = 0.4444

    result = model.compute_fair_probabilities(event, market_type="2way")

    assert result == pytest.approx(
        {"Boston Celtics": 0.5556, "New York Knicks": 0.4444}
    )


def test_two_books_are_averaged(sample_event):
    """The consensus is the plain average of each book's fair probability."""
    event = {"bookmakers": sample_event["bookmakers"][:2]}
    # book 1 (2.0/3.0/4.0): 6/13, 4/13, 3/13 = 0.461538, 0.307692, 0.230769
    # book 2 (2.0/4.0/4.0): 0.5, 0.25, 0.25 (total is already 1)
    # mean France  = (0.461538 + 0.50) / 2 = 0.4808
    # mean Draw    = (0.307692 + 0.25) / 2 = 0.2788
    # mean Senegal = (0.230769 + 0.25) / 2 = 0.2404

    result = model.compute_fair_probabilities(event)

    assert result == pytest.approx(
        {"France": 0.4808, "Draw": 0.2788, "Senegal": 0.2404}
    )


def test_book_with_wrong_outcome_count_is_skipped(sample_event):
    """A book missing an outcome does not distort the consensus."""
    good_book = sample_event["bookmakers"][0]
    short_book = {"markets": [{"key": "h2h", "outcomes": [
        {"name": "France", "price": 1.1},
        {"name": "Senegal", "price": 9.0},
    ]}]}

    result = model.compute_fair_probabilities({"bookmakers": [good_book, short_book]})

    assert result == pytest.approx(
        {"France": 0.4615, "Draw": 0.3077, "Senegal": 0.2308}
    )


@pytest.mark.parametrize("bad_price", ["abc", None, 0, -2.0])
def test_bad_price_outcome_is_left_out(bad_price):
    """An unusable price does not crash the model or produce a probability."""
    event = {"bookmakers": [{"markets": [{"key": "h2h", "outcomes": [
        {"name": "France", "price": 2.0},
        {"name": "Draw", "price": bad_price},
        {"name": "Senegal", "price": 4.0},
    ]}]}]}

    result = model.compute_fair_probabilities(event)

    # Only check which outcomes come back. The model currently rescales the two
    # survivors to sum to 1, which looks like a bug, so it is not locked in here.
    assert set(result) == {"France", "Senegal"}


@pytest.mark.parametrize("event", [None, {}, {"bookmakers": []}])
def test_empty_event_returns_none(event):
    """No data means None, not a crash or an empty dict."""
    assert model.compute_fair_probabilities(event) is None


def test_unknown_market_type_returns_none(sample_event):
    """A market type the model does not know is refused."""
    assert model.compute_fair_probabilities(sample_event, market_type="4way") is None


def test_non_h2h_market_is_skipped(sample_event):
    """Only head-to-head markets are priced; spreads and totals are ignored."""
    for book in sample_event["bookmakers"]:
        book["markets"][0]["key"] = "spreads"

    assert model.compute_fair_probabilities(sample_event) is None
