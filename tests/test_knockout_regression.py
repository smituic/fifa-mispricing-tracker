import asyncio

from app.services.match_analysis_service import build_match_analysis
from app.services.odds_client import OddsClient


def test_knockout_market_still_gets_analysis(sample_event):
    """A 'Reg Time: ' subtitle must still match the sportsbook outcomes."""
    markets = [{
        "event_ticker": "M1",
        "title": "France vs Senegal Winner?",
        "yes_sub_title": "Reg Time: France",
        "yes_bid_dollars": "0.48",
        "yes_ask_dollars": "0.52",
    }]

    result = asyncio.run(build_match_analysis(
        "M1", markets, [sample_event],
        client=object(),
        odds_client=OddsClient(sport="fifa"),
        sport="fifa",
    ))

    assert [o["team"] for o in result["analysis"]["outcomes"]] == ["France"]
