from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "dashboard" / "static"
RESULTS = ROOT / "results"
REFERENCE = RESULTS / "reference"

app = FastAPI(title="Predictive Autoscaling Research Console", version="2.0")
app.mount("/static", StaticFiles(directory=STATIC), name="static")


def _json(path: Path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _records(path: Path):
    try:
        return pd.read_csv(path).replace({float("nan"): None}).to_dict(orient="records")
    except Exception:
        return []


def _latest_prometheus() -> Path | None:
    candidates = sorted((RESULTS / "raw").glob("*/prometheus.csv"), key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0] if candidates else None


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/overview")
def overview():
    ref = _json(REFERENCE / "paper_reference.json", {})
    measured = _records(RESULTS / "processed" / "experiment_summary.csv")
    source = "measured_cluster_run" if measured else "paper_reference_simulated"
    if measured:
        latest = measured[-1]
        headline = {
            "slo_adherence_percent": latest.get("slo_adherence_percent"),
            "error_rate_percent": latest.get("service_error_rate_percent"),
            "p95_seconds": latest.get("latency_p95_seconds"),
            "cost_per_transaction": latest.get("cost_per_successful_transaction"),
        }
    else:
        headline = ref.get("headline", {})
    return {
        "source": source,
        "headline": headline,
        "reference_warning": ref.get("warning"),
        "measured_run_count": len(measured),
        "paper_title": "Predictive Autoscaling with Load Forecasting",
    }


@app.get("/api/slo")
def slo():
    measured = _records(RESULTS / "processed" / "experiment_summary.csv")
    if measured:
        df = pd.DataFrame(measured)
        needed = {"profile", "mode", "slo_adherence_percent"}
        if needed.issubset(df.columns):
            rows = []
            for profile, g in df.groupby("profile"):
                hpa = g[g["mode"] == "hpa"]
                pred = g[g["mode"] == "predictive"]
                if len(hpa) and len(pred):
                    h = float(hpa.iloc[-1]["slo_adherence_percent"])
                    q = float(pred.iloc[-1]["slo_adherence_percent"])
                    rows.append({"profile": profile.replace("_", " ").title(), "hpa": h, "predictive": q, "delta_pp": q - h})
            if rows:
                return {"source": "measured_cluster_run", "rows": rows}
    ref = _json(REFERENCE / "paper_reference.json", {})
    return {"source": "paper_reference_simulated", "rows": ref.get("slo_by_pattern", [])}


@app.get("/api/models")
def models():
    measured = _records(RESULTS / "processed" / "forecast_metrics.csv")
    if measured:
        return {"source": "measured_forecast_evaluation", "rows": measured}
    ref = _json(REFERENCE / "paper_reference.json", {})
    return {"source": "paper_reference_simulated", "rows": ref.get("model_tradeoff", [])}


@app.get("/api/timeseries")
def timeseries():
    latest = _latest_prometheus()
    if latest:
        rows = _records(latest)
        # Keep the browser payload bounded.
        if len(rows) > 500:
            stride = max(1, len(rows) // 500)
            rows = rows[::stride]
        return {"source": "measured_cluster_run", "file": str(latest.relative_to(ROOT)), "rows": rows}
    return {"source": "paper_reference_simulated", "file": "results/reference/reference_timeseries.csv", "rows": _records(REFERENCE / "reference_timeseries.csv")}


@app.get("/api/experiments")
def experiments():
    rows = _records(RESULTS / "processed" / "experiment_summary.csv")
    return {"source": "measured_cluster_run" if rows else "not_run", "rows": rows[-30:]}


@app.get("/api/faults")
def faults():
    measured = RESULTS / "processed" / "fault_results.json"
    if measured.exists():
        return _json(measured, {})
    return _json(REFERENCE / "faults_not_run.json", {"provenance": "not_run", "scenarios": []})


@app.get("/api/cluster")
def cluster():
    if not shutil.which("kubectl"):
        return {"available": False, "reason": "kubectl not found on PATH"}
    try:
        context = subprocess.check_output(["kubectl", "config", "current-context"], text=True, timeout=3).strip()
        pods = subprocess.check_output(["kubectl", "get", "pods", "-n", "predictive-autoscaling", "--no-headers"], text=True, timeout=4).strip()
        pod_count = len([x for x in pods.splitlines() if x.strip()])
        return {"available": True, "context": context, "pod_count": pod_count, "namespace": "predictive-autoscaling"}
    except Exception as exc:
        return {"available": False, "reason": str(exc)}


@app.get("/api/evidence")
def evidence():
    files = []
    for base in [RESULTS / "raw", RESULTS / "processed", RESULTS / "reference"]:
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file():
                files.append({
                    "path": str(path.relative_to(ROOT)).replace("\\", "/"),
                    "bytes": path.stat().st_size,
                    "kind": "reference" if "reference" in path.parts else ("measured" if "raw" in path.parts or "processed" in path.parts else "other"),
                })
    return {"files": files[-200:]}


@app.get("/api/health")
def health():
    return JSONResponse({"status": "ok"})
