import pytest

from app.services.cycle_stats import is_healthy, new_stats


def make_stats(**changes):
    """A normal cycle, with any fields overridden."""
    return {**new_stats(), "events_found": 10, "rows_saved": 20, **changes}


def test_normal_cycle_is_healthy():
    assert is_healthy(make_stats())


def test_sport_with_no_events_is_healthy():
    assert is_healthy(new_stats())


@pytest.mark.parametrize("problem", [
    {"crashed": True},
    {"api_errors": 1},
    {"match_errors": 1},
    {"matches_without_rows": 1},
    {"rows_saved": 0},
])
def test_any_problem_is_unhealthy(problem):
    assert not is_healthy(make_stats(**problem))