# Model training

`route_risk_model.joblib` (already trained and committed under `../app/model_artifacts/`)
was built from the real US DOT/BTS "Airline Delay Cause" dataset. The raw CSV (~11MB)
isn't bundled in this repo to keep it lightweight.

To retrain from scratch:
```bash
./download_dataset.sh          # pulls airline_delay_causes.csv (~11MB, real BTS data)
python train_route_risk_model.py
```

This overwrites `../app/model_artifacts/{route_risk_model.joblib,encoders.json,metrics.json}`.
See the docstring at the top of `train_route_risk_model.py` for the full methodology,
train/test split rationale, and honest limitations (US-only training data vs. the
Indian-carrier demo data).
