from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import pandas as pd
import requests

DEFAULT_URL = os.getenv("PROMETHEUS_URL", "http://127.0.0.1:9090")

QUERIES = {
    "request_rate": 'sum(rate(workload_http_requests_total{path="/work"}[30s]))',
    "latency_p50": 'histogram_quantile(0.50,sum(rate(workload_http_request_duration_seconds_bucket{path="/work"}[30s])) by (le))',
    "latency_p95": 'histogram_quantile(0.95,sum(rate(workload_http_request_duration_seconds_bucket{path="/work"}[30s])) by (le))',
    "latency_p99": 'histogram_quantile(0.99,sum(rate(workload_http_request_duration_seconds_bucket{path="/work"}[30s])) by (le))',
    "inflight": 'sum(workload_inflight_requests)',
    "replicas": 'kube_deployment_status_replicas_available{namespace="predictive-autoscaling",deployment="workload-api"}',
    "forecast_rate": 'max(predictive_forecast_request_rate)',
    "forecast_uncertainty": 'max(predictive_forecast_error_estimate)',
    "forecast_active": 'max(predictive_forecast_active)',
}


def _query_range(url: str, query: str, start: float, end: float, step: int) -> pd.DataFrame | None:
    r = requests.get(
        f"{url.rstrip('/')}/api/v1/query_range",
        params={"query": query, "start": start, "end": end, "step": step},
        timeout=30,
    )
    r.raise_for_status()
    payload = r.json()
    result = payload.get("data", {}).get("result", [])
    if not result:
        return None
    series = []
    for item in result:
        for ts, value in item.get("values", []):
            series.append((float(ts), value))
    if not series:
        return None
    d = pd.DataFrame(series, columns=["unix", "value"])
    d["value"] = pd.to_numeric(d["value"], errors="coerce")
    return d.groupby("unix", as_index=False)["value"].mean()


def export_trace(url: str, start: float, end: float, step: int, output: str | Path) -> pd.DataFrame:
    frame: pd.DataFrame | None = None
    for name, query in QUERIES.items():
        try:
            d = _query_range(url, query, start, end, step)
        except Exception as exc:
            print(f"WARN {name}: {exc}")
            d = None
        if d is None:
            continue
        d = d.rename(columns={"value": name})
        frame = d if frame is None else frame.merge(d, on="unix", how="outer")
    if frame is None or frame.empty:
        raise RuntimeError("No Prometheus data found in the requested window")
    frame = frame.sort_values("unix")
    frame["timestamp"] = pd.to_datetime(frame["unix"], unit="s", utc=True)
    frame = frame.drop(columns=["unix"])
    numeric = frame.select_dtypes(include=["number"]).columns
    frame[numeric] = frame[numeric].interpolate(limit_direction="both").fillna(0)
    cols = ["timestamp"] + [c for c in QUERIES if c in frame.columns]
    frame = frame[cols]
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(output, index=False)
    return frame


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--url", default=DEFAULT_URL)
    p.add_argument("--start", type=float, help="Unix start time; defaults to now - minutes")
    p.add_argument("--end", type=float, help="Unix end time; defaults to now")
    p.add_argument("--minutes", type=int, default=int(os.getenv("TRACE_MINUTES", "10")))
    p.add_argument("--step", type=int, default=5)
    p.add_argument("--output", default=os.getenv("TRACE_OUTPUT", "data/raw/workload_trace.csv"))
    a = p.parse_args()
    end = a.end or time.time()
    start = a.start or end - a.minutes * 60
    df = export_trace(a.url, start, end, a.step, a.output)
    print(df.tail().to_string(index=False))
    print(a.output)


if __name__ == "__main__":
    main()
