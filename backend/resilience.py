# Models simulated service load, botnet attack impact, downtime, and network resilience.
from __future__ import annotations

from math import isfinite
from numbers import Real
from typing import Any

LEGITIMATE_LOAD = 20.0
LOAD_PER_BOT = 2.0
DEGRADED_AT = 70.0
DOWN_AT = 100.0


def _non_negative_number(name: str, value: Real) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a number")
    number = float(value)
    if not isfinite(number) or number < 0:
        raise ValueError(f"{name} must be finite and non-negative")
    return number


def calculate_service_load(
    compromised_devices: int,
    legitimate_load: float = LEGITIMATE_LOAD,
    load_per_bot: float = LOAD_PER_BOT,
) -> float:
    """Return total abstract service load as a percentage of capacity."""
    if isinstance(compromised_devices, bool) or not isinstance(compromised_devices, int):
        raise TypeError("compromised_devices must be an integer")
    bots = _non_negative_number("compromised_devices", compromised_devices)
    legitimate = _non_negative_number("legitimate_load", legitimate_load)
    per_bot = _non_negative_number("load_per_bot", load_per_bot)
    return legitimate + bots * per_bot


def service_status(
    total_load: float,
    degraded_at: float = DEGRADED_AT,
    down_at: float = DOWN_AT,
) -> str:
    """Classify load as healthy, degraded, or down."""
    load = _non_negative_number("total_load", total_load)
    degraded = _non_negative_number("degraded_at", degraded_at)
    down = _non_negative_number("down_at", down_at)
    if down <= degraded:
        raise ValueError("down_at must be greater than degraded_at")
    if load >= down:
        return "down"
    if load >= degraded:
        return "degraded"
    return "healthy"


def service_metrics(
    compromised_devices: int,
    legitimate_load: float = LEGITIMATE_LOAD,
    load_per_bot: float = LOAD_PER_BOT,
    degraded_at: float = DEGRADED_AT,
    down_at: float = DOWN_AT,
) -> dict[str, Any]:
    """Return the fields used by each frontend simulation-history snapshot."""
    load = calculate_service_load(compromised_devices, legitimate_load, load_per_bot)
    return {
        "serviceLoad": load,
        "serviceStatus": service_status(load, degraded_at, down_at),
    }


def calculate_downtime(statuses: list[str] | tuple[str, ...]) -> int:
    """Count simulated steps for which the service was down."""
    return sum(status == "down" for status in statuses)

