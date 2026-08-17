"""
Trains a real classifier on real historical data: the US Bureau of Transportation
Statistics' "Airline Delay Cause" dataset (aggregated by carrier + airport + month,
2016–2019), mirrored at:
https://github.com/raghav-19/Flight-Delay-Analysis-with-Tableau/blob/master/airline_delay_causes.csv

WHAT THIS MODEL DOES: predicts how delay-prone a given (carrier, airport, month, flight
volume) combination is likely to be — a "route disruption propensity" prior. This is
DIFFERENT from and complementary to the heuristic in app/risk_model.py, which scores the
severity of a disruption that has already been reported (real delay minutes, real cause).
This model instead answers "how risky does this route/season/carrier combination look
historically, before anything has gone wrong yet" — which is what actually earns the
"predicts disruptions" claim in the pitch.

HONEST LIMITATION: the live event simulator uses Indian carriers/airports (matching the
domain background this project leans on); this model is trained on US carrier/airport
codes. At inference, unseen carriers/airports fall back to the model's "OTHER airport" /
unknown-carrier baseline rather than crashing — see app/route_risk_model.py. For a real
airline deployment you'd retrain this on that airline's own historical ops data; this
demonstrates the full pipeline (data -> features -> trained classifier -> evaluated
metrics -> served predictions) end to end on real data in the meantime.

No leakage: the target (delay-rate severity bucket) is derived from arr_del15/arr_flights;
none of carrier_ct/weather_ct/nas_ct/etc. (which are literally components of that same
count) are used as features. Only carrier, airport, month, and scheduled flight volume are
used — all knowable before the fact.

Train/test split is by YEAR (train on 2016–2018, test on 2019) rather than a random
shuffle, so the reported metrics reflect predicting an unseen future year, not
leaking similar rows across the split.
"""
import json
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score, precision_recall_fscore_support, confusion_matrix, classification_report
)
import joblib

HERE = Path(__file__).parent
DATA_PATH = HERE / "airline_delay_causes.csv"
ARTIFACT_DIR = HERE.parent / "app" / "model_artifacts"
ARTIFACT_DIR.mkdir(exist_ok=True)

TOP_N_AIRPORTS = 50
SEVERITY_LABELS = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]


def load_and_clean():
    df = pd.read_csv(DATA_PATH)
    df.columns = [c.strip() for c in df.columns]
    df = df.dropna(subset=["arr_flights", "arr_del15", "carrier", "airport", "month", "year"])
    df = df[df["arr_flights"] > 0].copy()
    df["delay_rate"] = df["arr_del15"] / df["arr_flights"]
    return df


def engineer_features(df, top_airports, carrier_vocab):
    feats = pd.DataFrame(index=df.index)

    for c in carrier_vocab:
        feats[f"carrier_{c}"] = (df["carrier"] == c).astype(int)

    airport_bucketed = df["airport"].where(df["airport"].isin(top_airports), other="OTHER")
    for a in list(top_airports) + ["OTHER"]:
        feats[f"airport_{a}"] = (airport_bucketed == a).astype(int)

    month_angle = 2 * np.pi * (df["month"].astype(int) - 1) / 12
    feats["month_sin"] = np.sin(month_angle)
    feats["month_cos"] = np.cos(month_angle)
    feats["log_arr_flights"] = np.log1p(df["arr_flights"])

    return feats


def main():
    df = load_and_clean()
    train_df = df[df["year"] <= 2018].copy()
    test_df = df[df["year"] == 2019].copy()
    print(f"Train rows: {len(train_df)} (2016-2018)  |  Test rows: {len(test_df)} (2019)")

    # bucket thresholds computed on TRAIN ONLY, then applied to both splits
    q25, q50, q75 = train_df["delay_rate"].quantile([0.25, 0.5, 0.75])
    print(f"Train-derived delay_rate quantiles -> q25={q25:.3f} q50={q50:.3f} q75={q75:.3f}")

    def bucket(rate):
        if rate <= q25:
            return "LOW"
        if rate <= q50:
            return "MEDIUM"
        if rate <= q75:
            return "HIGH"
        return "CRITICAL"

    train_df["severity"] = train_df["delay_rate"].apply(bucket)
    test_df["severity"] = test_df["delay_rate"].apply(bucket)

    carrier_vocab = sorted(train_df["carrier"].unique().tolist())
    top_airports = train_df["airport"].value_counts().head(TOP_N_AIRPORTS).index.tolist()

    X_train = engineer_features(train_df, top_airports, carrier_vocab)
    X_test = engineer_features(test_df, top_airports, carrier_vocab)
    y_train = train_df["severity"]
    y_test = test_df["severity"]

    clf = RandomForestClassifier(
        n_estimators=300, max_depth=12, min_samples_leaf=5,
        class_weight="balanced", random_state=42, n_jobs=-1
    )
    clf.fit(X_train, y_train)

    y_pred = clf.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    precision, recall, f1, support = precision_recall_fscore_support(
        y_test, y_pred, labels=SEVERITY_LABELS, zero_division=0
    )
    cm = confusion_matrix(y_test, y_pred, labels=SEVERITY_LABELS)

    print(f"\nTest accuracy (2019, unseen year): {acc:.3f}\n")
    print(classification_report(y_test, y_pred, labels=SEVERITY_LABELS, zero_division=0))

    feature_importances = sorted(
        zip(X_train.columns, clf.feature_importances_), key=lambda x: -x[1]
    )[:15]

    metrics = {
        "modelVersion": "rf-route-risk-v1-bts2016_2019",
        "trainedOn": "US DOT/BTS Airline Delay Cause dataset, 2016-2018 (train) predicting 2019 (test)",
        "sourceUrl": "https://github.com/raghav-19/Flight-Delay-Analysis-with-Tableau/blob/master/airline_delay_causes.csv",
        "trainRows": int(len(train_df)),
        "testRows": int(len(test_df)),
        "accuracy": round(float(acc), 4),
        "severityLabels": SEVERITY_LABELS,
        "precisionPerClass": dict(zip(SEVERITY_LABELS, [round(float(x), 4) for x in precision])),
        "recallPerClass": dict(zip(SEVERITY_LABELS, [round(float(x), 4) for x in recall])),
        "f1PerClass": dict(zip(SEVERITY_LABELS, [round(float(x), 4) for x in f1])),
        "supportPerClass": dict(zip(SEVERITY_LABELS, [int(x) for x in support])),
        "confusionMatrix": {
            "labels": SEVERITY_LABELS,
            "matrix": cm.tolist(),
        },
        "topFeatureImportances": [{"feature": f, "importance": round(float(i), 4)} for f, i in feature_importances],
        "bucketThresholds": {"q25": round(float(q25), 4), "q50": round(float(q50), 4), "q75": round(float(q75), 4)},
    }

    joblib.dump(clf, ARTIFACT_DIR / "route_risk_model.joblib")
    with open(ARTIFACT_DIR / "encoders.json", "w") as f:
        json.dump({
            "carrierVocab": carrier_vocab,
            "topAirports": top_airports,
            "featureColumns": X_train.columns.tolist(),
        }, f, indent=2)
    with open(ARTIFACT_DIR / "metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)

    print(f"\nSaved model + encoders + metrics to {ARTIFACT_DIR}")


if __name__ == "__main__":
    main()
