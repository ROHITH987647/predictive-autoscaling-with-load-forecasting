from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

p = argparse.ArgumentParser(description="Normalize a Prometheus workload trace to a uniformly sampled forecast series.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
p.add_argument("--target", default="request_rate")
p.add_argument("--frequency", default="5s")
a = p.parse_args()

d = pd.read_csv(a.input)
if "timestamp" not in d.columns or a.target not in d.columns:
    raise SystemExit(f"Input must contain timestamp and {a.target!r} columns")
d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True)
d = d.sort_values("timestamp").drop_duplicates("timestamp").set_index("timestamp")
numeric = d.select_dtypes(include=["number"]).resample(a.frequency).mean().interpolate(limit_direction="both")
numeric["y"] = pd.to_numeric(numeric[a.target], errors="coerce").fillna(0).clip(lower=0)
numeric = numeric.replace([np.inf, -np.inf], np.nan).dropna(subset=["y"]).reset_index()
out = numeric[["timestamp", "y"]]
Path(a.output).parent.mkdir(parents=True, exist_ok=True)
out.to_csv(a.output, index=False)
print(a.output)
