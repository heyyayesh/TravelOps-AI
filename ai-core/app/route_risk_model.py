"""
Loads the trained route-risk classifier (see training/train_route_risk_model.py) and
serves predictions. Falls back cleanly if the model artifacts aren't present (e.g. fresh
clone before anyone's run the training script) rather than crashing the whole service.
"""
import json
import numpy as np
from pathlib import Path
from typing import Optional

ARTIFACT_DIR = Path(__file__).parent / "model_artifacts"
SEVERITY_WEIGHTS = {"LOW": 0.05, "MEDIUM": 0.35, "HIGH": 0.65, "CRITICAL": 0.95}

_model = None
_encoders = None
_metrics = None
_load_error: Optional[str] = None


def _try_load():
    global _model, _encoders, _metrics, _load_error
    try:
        import joblib
        _model = joblib.load(ARTIFACT_DIR / "route_risk_model.joblib")
        with open(ARTIFACT_DIR / "encoders.json") as f:
            _encoders = json.load(f)
        with open(ARTIFACT_DIR / "metrics.json") as f:
            _metrics = json.load(f)
    except FileNotFoundError:
        _load_error = (
            "Model artifacts not found — run `python training/train_route_risk_model.py` "
            "first. Falling back to the heuristic-only score in the meantime."
        )
    except Exception as e:  # noqa: BLE001 - want any load failure to degrade, not crash
        _load_error = f"Failed to load route-risk model: {e}"


_try_load()


def is_available() -> bool:
    return _model is not None


def get_metrics() -> dict:
    if _metrics is None:
        return {"available": False, "reason": _load_error}
    return {"available": True, **_metrics}


def _build_feature_row(carrier_code: str, airport_code: str, month: int, scheduled_flights: int):
    cols = _encoders["featureColumns"]
    row = {c: 0 for c in cols}

    carrier_col = f"carrier_{carrier_code}"
    if carrier_col in row:
        row[carrier_col] = 1
    # unseen carrier -> all carrier_* stay 0, model falls back to its learned baseline

    airport_bucket = airport_code if airport_code in _encoders["topAirports"] else "OTHER"
    airport_col = f"airport_{airport_bucket}"
    if airport_col in row:
        row[airport_col] = 1

    angle = 2 * np.pi * (max(1, min(12, month)) - 1) / 12
    row["month_sin"] = np.sin(angle)
    row["month_cos"] = np.cos(angle)
    row["log_arr_flights"] = np.log1p(max(1, scheduled_flights))

    return [row[c] for c in cols]


def predict_route_risk(carrier_code: str, airport_code: str, month: int, scheduled_flights: int = 30):
    """
    Returns (propensity 0-1, severity_bucket, note) for how delay-prone this
    carrier/airport/month/volume combination looks historically. Returns None if the
    model isn't loaded.
    """
    if _model is None:
        return None

    x = [_build_feature_row(carrier_code, airport_code, month, scheduled_flights)]
    proba = _model.predict_proba(x)[0]
    classes = list(_model.classes_)

    propensity = sum(proba[classes.index(label)] * SEVERITY_WEIGHTS[label] for label in classes)
    top_idx = int(np.argmax(proba))
    severity_bucket = classes[top_idx]

    is_known_route = (
        f"carrier_{carrier_code}" in _encoders["featureColumns"] and carrier_code in _encoders["carrierVocab"]
    )
    note = (
        f"Route-risk model (trained on BTS 2016-2018, tested on 2019, {_metrics['accuracy']*100:.0f}% "
        f"accuracy vs 25% random baseline on 4 classes): "
        + (
            f"carrier/airport recognized from training data, predicted {severity_bucket} propensity."
            if is_known_route
            else f"carrier/airport not in US training data (this is a simulated non-US route) — "
                 f"falling back to the model's general seasonal baseline, predicted {severity_bucket} propensity."
        )
    )
    return round(float(propensity), 3), severity_bucket, note
