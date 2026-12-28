from datetime import datetime, timezone

# Latest cycle per sport, held in memory (works because there is one uvicorn worker)
latest_cycles: dict[str, dict] = {}


def new_stats() -> dict:
    return {
        "events_found": 0,
        "rows_saved": 0,
        "api_errors": 0,
        "match_errors": 0,
        "matches_without_rows": 0,
        "crashed": False,
        # Information only, is_healthy ignores it
        "used_spare_key": False,
    }


def record_cycle(sport: str, stats: dict) -> None:
    finished_at = datetime.now(timezone.utc).isoformat()
    latest_cycles[sport] = {**stats, "finished_at": finished_at}


def is_healthy(stats: dict) -> bool:
    if stats["crashed"] or stats["api_errors"] or stats["match_errors"]:
        return False
    if stats["matches_without_rows"]:
        return False
    # Zero events is a quiet day. Events with nothing saved is not.
    if stats["events_found"] > 0 and stats["rows_saved"] == 0:
        return False
    return True
