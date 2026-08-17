#!/bin/bash
# Re-downloads the real BTS Airline Delay Cause dataset used to train
# app/model_artifacts/route_risk_model.joblib. Not bundled in the repo (11MB) —
# run this before re-running train_route_risk_model.py from scratch.
set -e
cd "$(dirname "$0")"
curl -sL -o airline_delay_causes.csv \
  "https://raw.githubusercontent.com/raghav-19/Flight-Delay-Analysis-with-Tableau/master/airline_delay_causes.csv"
echo "Downloaded $(wc -l < airline_delay_causes.csv) rows to training/airline_delay_causes.csv"
