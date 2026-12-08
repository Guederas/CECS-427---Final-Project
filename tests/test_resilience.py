# Tests simulated service load, overload conditions, downtime, and resilience calculations.
import pytest

from backend.resilience import (
    calculate_downtime,
    calculate_service_load,
    service_metrics,
    service_status,
)


def test_service_load_uses_legitimate_load_and_load_per_bot():
    assert calculate_service_load(10) == 40


@pytest.mark.parametrize(
    ("load", "expected"),
    [(69.9, "healthy"), (70, "degraded"), (99.9, "degraded"), (100, "down")],
)
def test_service_status_thresholds(load, expected):
    assert service_status(load) == expected


def test_service_metrics_matches_frontend_field_names():
    assert service_metrics(25) == {"serviceLoad": 70, "serviceStatus": "degraded"}


def test_downtime_counts_only_down_steps():
    assert calculate_downtime(["healthy", "down", "degraded", "down"]) == 2


def test_load_rejects_negative_bot_count():
    with pytest.raises(ValueError):
        calculate_service_load(-1)

