"""
Day 1 placeholder risk model.

This is an explainable, weighted heuristic — NOT a trained model yet. It exists so
every downstream service (ops-backend, frontend dashboard) has a real contract to
build against from hour one.

Day 2 TODO: replace `score_event()` internals with a real classifier
(XGBoost/LightGBM) trained on DOT on-time-performance data or a Kaggle flight-delay
dataset, predicting delay/cancellation probability + severity. Keep the function
signature and return shape identical so nothing downstream has to change — only
swap what happens inside `score_event`.
"""
from typing import List, Tuple
from .schemas import FlightEvent

MODEL_VERSION = "heuristic-v0.1-day1"

# rough per-fare-class revenue-at-risk weights (placeholder figures)
FARE_VALUE = {"economy": 6500, "premium": 15000, "business": 32000}

CAUSE_WEIGHT = {
    "WEATHER": 0.85,
    "MECHANICAL": 0.70,
    "ATC": 0.55,
    "CREW": 0.60,
    "OVERBOOKING": 0.40,
    None: 0.0,
}


def _severity_bucket(score: float) -> str:
    if score >= 0.75:
        return "CRITICAL"
    if score >= 0.55:
        return "HIGH"
    if score >= 0.30:
        return "MEDIUM"
    return "LOW"


def score_event(event: FlightEvent) -> Tuple[float, str, float, List[str]]:
    """Returns (riskScore 0-1, severity bucket, estRevenueAtRisk, explanation lines)."""
    reasons: List[str] = []

    if event.status == "ON_TIME":
        return 0.02, "LOW", 0.0, ["Flight reporting on-time — no disruption signal."]

    status_weight = {"CANCELLED": 1.0, "DIVERTED": 0.9, "DELAYED": 0.0}[event.status]
    reasons.append(f"Status={event.status} contributes base weight {status_weight:.2f}")

    delay_weight = min(1.0, event.delayMinutes / 240) if event.status == "DELAYED" else status_weight
    if event.status == "DELAYED":
        reasons.append(f"Delay of {event.delayMinutes} min contributes weight {delay_weight:.2f}")

    cause_weight = CAUSE_WEIGHT.get(event.cause, 0.5)
    reasons.append(f"Cause={event.cause} contributes weight {cause_weight:.2f}")

    connection_ratio = event.connectingPassengers / max(1, event.passengerCount)
    connection_weight = min(1.0, connection_ratio * 2)
    reasons.append(f"{event.connectingPassengers} connecting passengers ({connection_ratio:.0%}) add weight {connection_weight:.2f}")

    weather_bump = 0.0
    if event.weatherContext:
        weather_bump = 0.05 * event.weatherContext.severity
        reasons.append(f"Weather severity {event.weatherContext.severity} adds {weather_bump:.2f}")

    raw = (
        0.35 * max(status_weight, delay_weight)
        + 0.25 * cause_weight
        + 0.20 * connection_weight
        + weather_bump
    )
    score = max(0.0, min(1.0, raw))
    severity = _severity_bucket(score)

    est_revenue = sum(
        event.fareClassBreakdown.get(cls, 0) * val for cls, val in FARE_VALUE.items()
    ) * score

    reasons.append(f"Combined risk score: {score:.2f} → severity {severity}")
    return round(score, 3), severity, round(est_revenue, 2), reasons
