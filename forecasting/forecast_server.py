from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, Gauge, generate_latest

app = FastAPI(title="Predictive Forecast Metric Service", version="2.0")

FILE = Path(os.getenv("FORECAST_FILE", "models/active_forecast.csv"))
STEP_SECONDS = max(1, int(os.getenv("FORECAST_STEP_SECONDS", "5")))
LEAD_STEPS = max(0, int(os.getenv("FORECAST_LEAD_STEPS", "6")))
DEFAULT_BIAS = float(os.getenv("FORECAST_BIAS", "1.0"))

PRED = Gauge("predictive_forecast_request_rate", "Forecasted request rate supplied to KEDA")
UNC = Gauge("predictive_forecast_error_estimate", "Half width of forecast interval")
INDEX = Gauge("predictive_forecast_schedule_index", "Current forecast schedule row")
ACTIVE = Gauge("predictive_forecast_active", "1 when the synchronized forecast clock is running")
BIAS = Gauge("predictive_forecast_bias", "Fault-injection multiplier applied to forecast")

lock = threading.Lock()
state = {
    "started_monotonic": None,
    "bias": DEFAULT_BIAS,
    "outage": False,
    "last_row": 0,
}
_cache = {"mtime": None, "df": None}


def _load() -> pd.DataFrame:
    if not FILE.exists():
        raise FileNotFoundError(str(FILE))
    mtime = FILE.stat().st_mtime
    if _cache["df"] is None or _cache["mtime"] != mtime:
        df = pd.read_csv(FILE)
        if "yhat" not in df.columns:
            raise ValueError("Forecast CSV must contain yhat")
        if "yhat_lower" not in df.columns:
            df["yhat_lower"] = df["yhat"]
        if "yhat_upper" not in df.columns:
            df["yhat_upper"] = df["yhat"]
        _cache["df"] = df.reset_index(drop=True)
        _cache["mtime"] = mtime
    return _cache["df"]


def _row_payload() -> dict:
    df = _load()
    if df.empty:
        raise ValueError("Forecast CSV is empty")
    with lock:
        started = state["started_monotonic"]
        if started is None:
            base_idx = 0
            active = False
        else:
            base_idx = int(max(0.0, time.monotonic() - started) // STEP_SECONDS)
            active = True
        idx = min(base_idx + LEAD_STEPS, len(df) - 1)
        state["last_row"] = idx
        bias = float(state["bias"])
        outage = bool(state["outage"])
    r = df.iloc[idx]
    y = max(float(r["yhat"]), 0.0) * bias
    lower = max(float(r["yhat_lower"]), 0.0) * bias
    upper = max(float(r["yhat_upper"]), 0.0) * bias
    uncertainty = max(upper - lower, 0.0) / 2.0
    return {
        "status": "outage" if outage else ("running" if active else "waiting_for_start"),
        "forecast_file": str(FILE),
        "schedule_index": idx,
        "rows": len(df),
        "lead_steps": LEAD_STEPS,
        "lead_seconds": LEAD_STEPS * STEP_SECONDS,
        "bias": bias,
        "predicted_request_rate": y,
        "uncertainty": uncertainty,
        "timestamp": str(r.get("timestamp", idx)),
        "model": str(r.get("model", "unknown")),
        "outage": outage,
    }


@app.get("/health")
def health():
    try:
        rows = len(_load())
        return {"status": "ok", "forecast_file": str(FILE), "rows": rows}
    except Exception as exc:
        return {"status": "degraded", "forecast_file": str(FILE), "error": str(exc)}


@app.get("/forecast")
def forecast():
    try:
        payload = _row_payload()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if payload["outage"]:
        raise HTTPException(status_code=503, detail="Injected forecast-service outage")
    return payload


@app.get("/state")
def get_state():
    try:
        return _row_payload()
    except Exception as exc:
        return {"status": "unavailable", "error": str(exc)}


@app.post("/admin/start")
def admin_start():
    with lock:
        state["started_monotonic"] = time.monotonic()
        state["outage"] = False
    return {"status": "started", "step_seconds": STEP_SECONDS, "lead_steps": LEAD_STEPS}


@app.post("/admin/reset")
def admin_reset():
    with lock:
        state["started_monotonic"] = None
        state["bias"] = DEFAULT_BIAS
        state["outage"] = False
        state["last_row"] = 0
    return {"status": "reset"}


@app.post("/admin/bias")
def admin_bias(factor: float = Query(..., ge=0.05, le=3.0)):
    with lock:
        state["bias"] = factor
    BIAS.set(factor)
    return {"status": "ok", "bias": factor}


@app.post("/admin/outage")
def admin_outage(enabled: bool = True):
    with lock:
        state["outage"] = enabled
    return {"status": "ok", "outage": enabled}


@app.get("/metrics")
def metrics():
    try:
        payload = _row_payload()
        if payload["outage"]:
            return Response("forecast service intentionally unavailable\n", status_code=503, media_type="text/plain")
        PRED.set(payload["predicted_request_rate"] if payload["status"] == "running" else 0.0)
        UNC.set(payload["uncertainty"] if payload["status"] == "running" else 0.0)
        INDEX.set(payload["schedule_index"])
        ACTIVE.set(1 if payload["status"] == "running" else 0)
        BIAS.set(payload["bias"])
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
    except Exception as exc:
        return Response(f"forecast unavailable: {exc}\n", status_code=503, media_type="text/plain")
