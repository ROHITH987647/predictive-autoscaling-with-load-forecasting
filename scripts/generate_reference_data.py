from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd

from experiment.workload_profiles import write_profiles

ref = ROOT / "results" / "reference"
ref.mkdir(parents=True, exist_ok=True)

paper = {
    "provenance": "paper_reference_simulated",
    "warning": "These values are the simulated/literature-calibrated values reported in the supplied paper, not measured cluster results.",
    "slo_by_pattern": [
        {"profile": "Steady", "hpa": 97.8, "predictive": 98.3, "delta_pp": 0.5},
        {"profile": "Daily cyclical", "hpa": 94.1, "predictive": 97.6, "delta_pp": 3.5},
        {"profile": "Weekly seasonal", "hpa": 93.5, "predictive": 97.1, "delta_pp": 3.6},
        {"profile": "Sudden burst", "hpa": 78.4, "predictive": 89.6, "delta_pp": 11.2},
        {"profile": "Chaotic", "hpa": 81.2, "predictive": 88.0, "delta_pp": 6.8},
    ],
    "model_tradeoff": [
        {"model": "Reactive HPA", "cost_reduction_percent": 0.0, "overprovision_reduction_percent": 0.0, "forecast_accuracy_percent": None},
        {"model": "ARIMA-based predictive", "cost_reduction_percent": 9.5, "overprovision_reduction_percent": 12.0, "forecast_accuracy_percent": 84.3},
        {"model": "Prophet-based predictive", "cost_reduction_percent": 14.2, "overprovision_reduction_percent": 19.4, "forecast_accuracy_percent": 88.7},
        {"model": "LSTM-based predictive", "cost_reduction_percent": 18.6, "overprovision_reduction_percent": 23.8, "forecast_accuracy_percent": 91.5},
    ],
    "headline": {
        "sudden_burst_slo_uplift_pp": 11.2,
        "max_overprovision_reduction_percent": 23.8,
        "max_cost_reduction_percent": 18.6,
        "max_forecast_accuracy_percent": 91.5,
    },
}
(ref / "paper_reference.json").write_text(json.dumps(paper, indent=2), encoding="utf-8")

# A visually useful, explicitly simulated timeline inspired by Fig. 5. It is not treated as measured evidence.
n = 61
minute = np.arange(n)
actual = 8 + 82 / (1 + np.exp(-(minute - 30) / 3.6))
actual = np.minimum(actual, 91) - np.maximum(minute - 44, 0) * 0.45
actual = np.maximum(actual, 8)
required = np.ceil(actual / 10)
predictive = np.clip(np.ceil(1.8 + 8.3 / (1 + np.exp(-(minute - 24) / 2.7))), 2, 10)
reactive = np.clip(np.ceil(1.7 + 8.4 / (1 + np.exp(-(minute - 35) / 2.9))), 2, 10)
forecast = np.roll(actual, -5)
forecast[-5:] = actual[-1]
lat_hpa = 0.12 + np.maximum(required - reactive, 0) * 0.16
lat_pred = 0.10 + np.maximum(required - predictive, 0) * 0.12
timeline = pd.DataFrame({
    "minute": minute,
    "request_rate": np.round(actual, 3),
    "forecast_rate": np.round(forecast, 3),
    "required_replicas": required.astype(int),
    "hpa_replicas": reactive.astype(int),
    "predictive_replicas": predictive.astype(int),
    "hpa_p95_seconds": np.round(lat_hpa, 3),
    "predictive_p95_seconds": np.round(lat_pred, 3),
    "provenance": "paper_reference_simulated",
})
timeline.to_csv(ref / "reference_timeseries.csv", index=False)

# A safe placeholder lets the forecast container start for UI/demo inspection, but measured
# trial scripts refuse to use it as experimental evidence.
models = ROOT / "models"
models.mkdir(parents=True, exist_ok=True)
preview_path = models / "active_forecast.csv"
if not preview_path.exists():
    base = pd.Timestamp("2026-01-01T00:00:00Z")
    pd.DataFrame({
        "timestamp": [(base + pd.Timedelta(seconds=5*i)).isoformat() for i in range(len(timeline))],
        "actual": timeline["request_rate"],
        "yhat": timeline["forecast_rate"],
        "yhat_lower": np.maximum(timeline["forecast_rate"] * 0.88, 0),
        "yhat_upper": timeline["forecast_rate"] * 1.12,
        "forecast_horizon_steps": 6,
        "model": "reference_preview",
    }).to_csv(preview_path, index=False)

faults = {
    "provenance": "not_run",
    "successful_recovery_rate_percent": None,
    "scenarios": [
        {"id": "FS-1", "title": "Forecast error causing under-provisioning", "status": "NOT RUN", "observation": "Run the fault campaign to generate measured evidence."},
        {"id": "FS-2", "title": "Scaling lag and cold-start pressure", "status": "NOT RUN", "observation": "Run the fault campaign to generate measured evidence."},
        {"id": "FS-3", "title": "Out-of-distribution synthetic load", "status": "NOT RUN", "observation": "Run the fault campaign to generate measured evidence."},
        {"id": "FS-4", "title": "Predictive-path / dependency outage", "status": "NOT RUN", "observation": "Run the fault campaign to generate measured evidence."},
        {"id": "FS-5", "title": "Configuration drift detection and recovery", "status": "NOT RUN", "observation": "Run the fault campaign to generate measured evidence."},
    ],
}
(ref / "faults_not_run.json").write_text(json.dumps(faults, indent=2), encoding="utf-8")

write_profiles(ROOT / "data" / "traces", duration_seconds=300, step_seconds=5, seed=42)
print("Generated paper-reference UI data and five frozen workload traces.")
