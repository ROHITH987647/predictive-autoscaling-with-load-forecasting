from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error

p = argparse.ArgumentParser(description="Compare Prophet and LSTM forecast accuracy on their common held-out timestamps.")
p.add_argument("--actual", required=True)
p.add_argument("--prophet", required=True)
p.add_argument("--lstm", required=True)
p.add_argument("--output", required=True)
a = p.parse_args()

actual = pd.read_csv(a.actual)
actual["timestamp"] = pd.to_datetime(actual["timestamp"], utc=True)
actual = actual[["timestamp", "y"]].rename(columns={"y": "actual"})


def score(name: str, path: str) -> dict:
    d = pd.read_csv(path)
    d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True)
    merged = actual.merge(d[["timestamp", "yhat"]], on="timestamp", how="inner")
    x = merged["actual"].to_numpy(float)
    y = merged["yhat"].to_numpy(float)
    if not len(merged):
        raise ValueError(f"No aligned timestamps for {name}")
    nonzero = np.abs(x) > 1e-8
    mape = float(np.mean(np.abs((x[nonzero] - y[nonzero]) / x[nonzero])) * 100) if nonzero.any() else 0.0
    return {
        "model": name,
        "MAE": float(mean_absolute_error(x, y)),
        "RMSE": float(np.sqrt(mean_squared_error(x, y))),
        "MAPE_percent": mape,
        "n": int(len(merged)),
    }

out = pd.DataFrame([score("Prophet", a.prophet), score("LSTM", a.lstm)])
Path(a.output).parent.mkdir(parents=True, exist_ok=True)
out.to_csv(a.output, index=False)
print(out.to_string(index=False))
