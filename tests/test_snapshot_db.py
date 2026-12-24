import sqlite3
from datetime import datetime, timedelta, timezone

import pytest

from app.services import snapshot_service


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    # tmp_path is built into pytest: a new empty folder for each test.
    db_path = str(tmp_path / "test.db")
    # DB_PATH is a plain module-level string, so patch it where it is read.
    # TRAP: archive_service does `from snapshot_service import DB_PATH`, which
    # copies the value. A test that touches archive functions must ALSO patch
    # archive_service.DB_PATH. None of these tests do.
    monkeypatch.setattr(snapshot_service, "DB_PATH", db_path)
    snapshot_service.init_db()
    return db_path


def hours_ago(hours):
    """A timestamp in the format the app stores: UTC with no timezone suffix."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return (now - timedelta(hours=hours)).isoformat()


def make_row(sport="fifa", team="France", hours=1, ev=0.10):
    return {
        "sport": sport, "timestamp": hours_ago(hours), "match_id": "M1",
        "team": team, "ask_probability": 0.52, "bid_probability": 0.48,
        "mid_price": 0.50, "fair_probability": 0.60, "expected_value": ev,
        "liquidity_score": 8.0, "confidence_score": 7.0,
        "volume": 300, "open_interest": 250,
    }


def count_rows(db_path):
    conn = sqlite3.connect(db_path)
    count = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
    conn.close()
    return count


def test_init_db_creates_snapshots_table(temp_db):
    """Starting up on an empty database creates the table the app writes to."""
    conn = sqlite3.connect(temp_db)
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='snapshots'"
    ).fetchone()
    conn.close()

    assert row == ("snapshots",)


def test_bulk_save_inserts_rows(temp_db):
    """Every row passed in is written to the database."""
    snapshot_service._save_snapshot_rows_bulk(
        [make_row(team="France"), make_row(team="Senegal")]
    )

    assert count_rows(temp_db) == 2


def test_bulk_save_with_empty_list_inserts_nothing(temp_db):
    """A cycle with no results writes nothing and does not fail."""
    snapshot_service._save_snapshot_rows_bulk([])

    assert count_rows(temp_db) == 0


def test_history_only_returns_rows_inside_the_window(temp_db):
    """Rows older than the requested number of hours are left out."""
    recent = make_row(hours=1, ev=0.10)
    old = make_row(hours=10, ev=-0.20)
    snapshot_service._save_snapshot_rows_bulk([recent, old])

    history = snapshot_service.get_match_history("M1", hours=6)

    # Shape: {team name: [one dict per snapshot, oldest first]}
    assert history == {"France": [{
        "timestamp": recent["timestamp"],
        "ask_probability": 0.52,
        "bid_probability": 0.48,
        "mid_price": 0.50,
        "fair_probability": 0.60,
        "expected_value": 0.10,
        "signal": "Undervalued",
        "liquidity_score": 8.0,
        "confidence_score": 7.0,
        "volume": 300,
        "open_interest": 250,
    }]}


def test_history_filters_by_sport(temp_db):
    """Asking for one sport does not return another sport's rows."""
    snapshot_service._save_snapshot_rows_bulk([
        make_row(sport="fifa", team="France"),
        make_row(sport="mlb", team="Seattle Mariners"),
    ])

    history = snapshot_service.get_match_history("M1", sport="mlb")

    assert list(history) == ["Seattle Mariners"]
