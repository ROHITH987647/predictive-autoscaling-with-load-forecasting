from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

p = argparse.ArgumentParser(description="Create the frozen evaluation workload from the held-out actual values in a forecast CSV.")
p.add_argument("--forecast", default="models/active_forecast.csv")
p.add_argument("--output", default="data/traces/evaluation.csv")
p.add_argument("--profile", default="heldout_evaluation")
p.add_argument("--step", type=int, default=5)
a = p.parse_args()

d = pd.read_csv(a.forecast)
if "actual" not in d.columns:
    raise SystemExit("Forecast CSV must contain an 'actual' column")
out = pd.DataFrame({
    "elapsed_s": range(0, len(d) * a.step, a.step),
    "target_rps": pd.to_numeric(d["actual"], errors="coerce").fillna(0).clip(lower=0),
    "profile": a.profile,
    "seed": -1,
    "step_seconds": a.step,
})
Path(a.output).parent.mkdir(parents=True, exist_ok=True)
out.to_csv(a.output, index=False)
print(f"Wrote {len(out)} held-out evaluation points to {a.output}")
