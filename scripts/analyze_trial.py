import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import argparse
import json
from pathlib import Path

import pandas as pd

from experiment.kpi import analyze_trial

p = argparse.ArgumentParser()
p.add_argument("--prometheus", required=True)
p.add_argument("--client")
p.add_argument("--mode", required=True, choices=["hpa", "predictive"])
p.add_argument("--profile", required=True)
p.add_argument("--trial-id", required=True)
p.add_argument("--output", required=True)
p.add_argument("--lead-steps", type=int, default=6)
a = p.parse_args()

result = analyze_trial(
    a.prometheus,
    a.client,
    mode=a.mode,
    profile=a.profile,
    trial_id=a.trial_id,
    forecast_lead_steps=a.lead_steps,
)
Path(a.output).parent.mkdir(parents=True, exist_ok=True)
Path(a.output).write_text(json.dumps(result, indent=2), encoding="utf-8")

summary_path = Path("results/processed/experiment_summary.csv")
summary_path.parent.mkdir(parents=True, exist_ok=True)
row = pd.DataFrame([result])
if summary_path.exists():
    old = pd.read_csv(summary_path)
    old = old[old.get("trial_id", pd.Series(dtype=str)).astype(str) != a.trial_id] if not old.empty and "trial_id" in old else old
    row = pd.concat([old, row], ignore_index=True)
row.to_csv(summary_path, index=False)
print(json.dumps(result, indent=2))
