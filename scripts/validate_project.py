from __future__ import annotations

import ast
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
errors = []

required = [
    "README.md", "ALIGNMENT_REPORT.md", "app/main.py", "forecasting/forecast_server.py",
    "experiment/workload_profiles.py", "experiment/kpi.py", "scripts/run_trial.py",
    "scripts/run_fault_campaign.py", "dashboard/server.py", "dashboard/static/index.html",
    "k8s/base/hpa.yaml", "k8s/predictive/scaledobject.yaml", "results/reference/paper_reference.json"
]
for rel in required:
    if not (ROOT/rel).exists(): errors.append(f"Missing required file: {rel}")

for p in ROOT.rglob("*.py"):
    try: ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
    except Exception as exc: errors.append(f"Python syntax: {p.relative_to(ROOT)}: {exc}")

scaled = (ROOT/"k8s/predictive/scaledobject.yaml").read_text(encoding="utf-8")
for token in ['threshold: "10"', 'failureThreshold: 3', 'metricName: predictive_forecast_request_rate']:
    if token not in scaled: errors.append(f"ScaledObject missing expected token: {token}")

ref = json.loads((ROOT/"results/reference/paper_reference.json").read_text(encoding="utf-8"))
if ref.get("provenance") != "paper_reference_simulated": errors.append("Reference provenance label is missing")
if len(ref.get("slo_by_pattern", [])) != 5: errors.append("Expected five paper workload patterns")

for profile in ["steady","daily_cyclical","weekly_seasonal","sudden_burst","chaotic"]:
    p=ROOT/"data/traces"/f"{profile}.csv"
    if not p.exists(): errors.append(f"Missing trace: {profile}")
    else:
        with p.open(newline='',encoding='utf-8') as f:
            header=next(csv.reader(f),[])
        if not {"elapsed_s","target_rps"}.issubset(header): errors.append(f"Trace columns invalid: {profile}")

if errors:
    print("VALIDATION FAILED")
    for e in errors: print(" -",e)
    raise SystemExit(1)
print("VALIDATION PASSED: structure, Python syntax, paper-reference provenance, five workload traces, and key KEDA settings are consistent.")
