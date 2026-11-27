from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
        return x if math.isfinite(x) else default
    except Exception:
        return default


def analyze_trial(
    prometheus_csv: str | Path,
    client_csv: str | Path | None = None,
    *,
    mode: str = "unknown",
    profile: str = "unknown",
    trial_id: str = "trial",
    step_seconds: int = 5,
    target_rps_per_replica: float = 10.0,
    cpu_request_cores: float = 0.1,
    memory_request_gib: float = 0.125,
    cost_per_vcpu_hour: float = 0.04,
    cost_per_gib_hour: float = 0.005,
    slo_p95_seconds: float = 0.50,
    allowed_error_rate: float = 0.01,
    forecast_lead_steps: int = 6,
) -> dict[str, Any]:
    d = pd.read_csv(prometheus_csv)
    if d.empty:
        raise ValueError("Prometheus trace is empty")
    for c in ["request_rate", "latency_p95", "latency_p99", "replicas", "forecast_rate"]:
        if c not in d:
            d[c] = 0.0
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)

    if "timestamp" in d:
        ts = pd.to_datetime(d["timestamp"], utc=True, errors="coerce")
        diffs = ts.diff().dt.total_seconds().dropna()
        dt = float(diffs.median()) if not diffs.empty and float(diffs.median()) > 0 else float(step_seconds)
    else:
        dt = float(step_seconds)

    total_requests = float((d["request_rate"] * dt).sum())
    client_error_rate = 0.0
    successful_requests = total_requests
    if client_csv and Path(client_csv).exists():
        client = pd.read_csv(client_csv)
        sent = float(pd.to_numeric(client.get("sent", 0), errors="coerce").fillna(0).sum())
        failed = float(pd.to_numeric(client.get("failed", 0), errors="coerce").fillna(0).sum())
        success = float(pd.to_numeric(client.get("success", 0), errors="coerce").fillna(0).sum())
        if sent > 0:
            client_error_rate = failed / sent
            total_requests = sent
            successful_requests = success

    slo_ok = (d["latency_p95"] <= slo_p95_seconds)
    if client_error_rate > allowed_error_rate:
        # A client-visible error-rate breach makes the run non-adherent even if server histograms look healthy.
        slo_adherence = 0.0
    else:
        slo_adherence = float(slo_ok.mean() * 100.0)

    replicas = d["replicas"].clip(lower=0)
    required = np.ceil(d["request_rate"].clip(lower=0) / max(target_rps_per_replica, 1e-9))
    over = np.maximum(replicas.to_numpy(float) - required.to_numpy(float), 0.0)
    replica_hours = float((replicas * dt).sum() / 3600.0)
    overprovision_hours = float(over.sum() * dt / 3600.0)
    workload_units = max(total_requests, 1.0)
    overprovision_per_1k = overprovision_hours / workload_units * 1000.0

    hourly_replica_cost = cpu_request_cores * cost_per_vcpu_hour + memory_request_gib * cost_per_gib_hour
    estimated_cost = replica_hours * hourly_replica_cost
    cost_per_success = estimated_cost / max(successful_requests, 1.0)

    forecast_metrics = {"forecast_mae": None, "forecast_rmse": None, "forecast_mape_percent": None}
    if (d["forecast_rate"] > 0).any() and len(d) > forecast_lead_steps:
        yhat = d["forecast_rate"].to_numpy(float)[:-forecast_lead_steps or None]
        actual = d["request_rate"].to_numpy(float)[forecast_lead_steps:]
        n = min(len(yhat), len(actual))
        yhat, actual = yhat[:n], actual[:n]
        if n:
            err = actual - yhat
            nonzero = np.abs(actual) > 1e-8
            forecast_metrics = {
                "forecast_mae": float(np.mean(np.abs(err))),
                "forecast_rmse": float(np.sqrt(np.mean(err**2))),
                "forecast_mape_percent": float(np.mean(np.abs(err[nonzero] / actual[nonzero])) * 100.0) if nonzero.any() else 0.0,
            }

    return {
        "trial_id": trial_id,
        "mode": mode,
        "profile": profile,
        "provenance": "measured_cluster_run",
        "samples": int(len(d)),
        "duration_seconds": float(len(d) * dt),
        "slo_adherence_percent": slo_adherence,
        "service_error_rate_percent": client_error_rate * 100.0,
        "latency_p95_seconds": float(d["latency_p95"].quantile(0.95)),
        "latency_p99_seconds": float(d["latency_p99"].quantile(0.99)),
        "replica_hours": replica_hours,
        "overprovisioned_replica_hours": overprovision_hours,
        "overprovisioned_replica_hours_per_1000_requests": overprovision_per_1k,
        "estimated_compute_cost": estimated_cost,
        "cost_per_successful_transaction": cost_per_success,
        "successful_transactions": successful_requests,
        "total_transactions": total_requests,
        **forecast_metrics,
    }
