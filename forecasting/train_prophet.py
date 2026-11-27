from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from prophet import Prophet

p = argparse.ArgumentParser(description="Train Prophet on the frozen baseline trace and forecast the held-out evaluation window.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
p.add_argument("--train-fraction", type=float, default=0.70)
p.add_argument("--horizon-steps", type=int, default=6, help="Lead steps recorded for KEDA playback; default 6 x 5s = 30s.")
p.add_argument("--frequency", default="5s")
a = p.parse_args()

if not 0.5 <= a.train_fraction < 0.95:
    raise SystemExit("--train-fraction must be in [0.5, 0.95)")

d = pd.read_csv(a.input)
d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True)
d = d[["timestamp", "y"]].dropna().sort_values("timestamp")
if len(d) < 40:
    raise SystemExit("At least 40 samples are required for a meaningful train/test split")

split = int(len(d) * a.train_fraction)
train = d.iloc[:split].copy()
test = d.iloc[split:].copy()
train["ds"] = train["timestamp"].dt.tz_convert(None)
test["ds"] = test["timestamp"].dt.tz_convert(None)

model = Prophet(
    daily_seasonality=False,
    weekly_seasonality=False,
    yearly_seasonality=False,
    interval_width=0.90,
    changepoint_prior_scale=0.15,
)
model.fit(train[["ds", "y"]])
forecast = model.predict(test[["ds"]])

out = pd.DataFrame({
    "timestamp": test["timestamp"].dt.strftime("%Y-%m-%dT%H:%M:%SZ").to_numpy(),
    "actual": test["y"].to_numpy(float),
    "yhat": forecast["yhat"].clip(lower=0).to_numpy(float),
    "yhat_lower": forecast["yhat_lower"].clip(lower=0).to_numpy(float),
    "yhat_upper": forecast["yhat_upper"].clip(lower=0).to_numpy(float),
    "forecast_horizon_steps": a.horizon_steps,
    "model": "Prophet",
})
Path(a.output).parent.mkdir(parents=True, exist_ok=True)
out.to_csv(a.output, index=False)
print(a.output)
