from fastapi.testclient import TestClient

import app.services.snapshot_service as snapshot_service
from app.core.config import SPORTS_CONFIG
from app.main import app
from app.services import cycle_stats

# No `with`, so the snapshot loop never starts
client = TestClient(app)


def test_status_shows_numbers_for_a_live_sport(monkeypatch, tmp_path):
    monkeypatch.setattr(snapshot_service, "DB_PATH", str(tmp_path / "test.db"))
    snapshot_service.init_db()
    monkeypatch.setitem(SPORTS_CONFIG["nfl"], "status", "live")
    monkeypatch.setitem(
        cycle_stats.latest_cycles,
        "nfl",
        {**cycle_stats.new_stats(), "events_found": 5, "rows_saved": 10},
    )

    response = client.get("/status")

    assert response.status_code == 200
    nfl = response.json()["sports"]["nfl"]
    assert nfl["healthy"] is True
    assert nfl["last_cycle"]["rows_saved"] == 10
    assert nfl["last_saved_at"] is None