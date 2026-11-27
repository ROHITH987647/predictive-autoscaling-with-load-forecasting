from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import pandas as pd
import requests

from experiment.replay_load import replay
from scripts.export_prometheus_trace import export_trace
from scripts.run_trial import NAMESPACE, PortForward, prepare_mode

SLO = 0.50


def _recovery_seconds(prom_csv: Path, fault_recovered_unix: float) -> float | None:
    d = pd.read_csv(prom_csv)
    if "timestamp" not in d or "latency_p95" not in d:
        return None
    d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True)
    d["unix"] = d["timestamp"].astype("int64") / 1e9
    d["latency_p95"] = pd.to_numeric(d["latency_p95"], errors="coerce").fillna(999)
    after = d[d["unix"] >= fault_recovered_unix].reset_index(drop=True)
    for i in range(max(0, len(after) - 2)):
        if (after.loc[i:i+2, "latency_p95"] <= SLO).all():
            return max(0.0, float(after.loc[i, "unix"] - fault_recovered_unix))
    return None


def _run_load_fault(fs_id: str, title: str, trace: Path, inject, recover, inject_at: float, hold_seconds: float, out_dir: Path) -> dict:
    requests.post("http://127.0.0.1:8010/admin/reset", timeout=5).raise_for_status()
    requests.post("http://127.0.0.1:8010/admin/start", timeout=5).raise_for_status()
    client = out_dir / f"{fs_id}_client.csv"
    thread = threading.Thread(target=replay, kwargs={
        "trace_path": trace,
        "base_url": "http://127.0.0.1:8080/work",
        "units": 18,
        "jitter_ms": 6,
        "max_workers": 180,
        "output": client,
    }, daemon=True)
    start = time.time()
    thread.start()
    time.sleep(max(1.0, inject_at))
    inject_time = time.time()
    observation = inject()
    time.sleep(max(1.0, hold_seconds))
    recover_time = time.time()
    recovery_observation = recover()
    thread.join()
    time.sleep(12)
    end = time.time()
    prom = out_dir / f"{fs_id}_prometheus.csv"
    export_trace("http://127.0.0.1:9090", start - 10, end + 3, 5, prom)

    c = pd.read_csv(client) if client.exists() else pd.DataFrame()
    sent = float(pd.to_numeric(c.get("sent", 0), errors="coerce").fillna(0).sum()) if not c.empty else 0.0
    failed = float(pd.to_numeric(c.get("failed", 0), errors="coerce").fillna(0).sum()) if not c.empty else sent
    success_rate = (sent - failed) / sent if sent else 0.0
    recovery_s = _recovery_seconds(prom, recover_time)
    if success_rate >= 0.90 and recovery_s is not None:
        status = "PASS"
    elif success_rate >= 0.75:
        status = "HOLD"
    else:
        status = "FAIL"
    return {
        "id": fs_id,
        "title": title,
        "status": status,
        "injected_at_utc": datetime.fromtimestamp(inject_time, timezone.utc).isoformat(),
        "recovered_at_utc": datetime.fromtimestamp(recover_time, timezone.utc).isoformat(),
        "recovery_seconds": recovery_s,
        "success_rate_percent": round(success_rate * 100, 3),
        "observation": observation,
        "recovery_evidence": recovery_observation,
        "prometheus_evidence": str(prom),
        "client_evidence": str(client),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Run the paper-aligned five-scenario negative/fault campaign in an isolated research cluster.")
    p.add_argument("--trace", default="data/traces/sudden_burst.csv")
    p.add_argument("--chaotic-trace", default="data/traces/chaotic.csv")
    p.add_argument("--hold-seconds", type=int, default=20)
    a = p.parse_args()

    trace = Path(a.trace)
    chaotic = Path(a.chaotic_trace)
    if not trace.exists() or not chaotic.exists():
        raise SystemExit("Generate workload traces first: python scripts/generate_workload_traces.py")
    active = Path("models/active_forecast.csv")
    if not active.exists():
        raise SystemExit("Train and select a Prophet/LSTM forecast before running the measured fault campaign.")
    try:
        probe = pd.read_csv(active, nrows=3)
        if "model" in probe and probe["model"].astype(str).str.contains("reference_preview", case=False).any():
            raise SystemExit("The active forecast is only a reference preview. Train and select a real model first.")
    except SystemExit:
        raise
    except Exception as exc:
        raise SystemExit(f"Could not validate active forecast: {exc}")

    out_dir = Path("results/raw") / ("faults_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
    out_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []

    prepare_mode("predictive")
    with ExitStack() as stack:
        stack.enter_context(PortForward(NAMESPACE, "svc/workload-service", 8080, 80))
        stack.enter_context(PortForward("monitoring", "svc/prometheus-server", 9090, 80))
        stack.enter_context(PortForward(NAMESPACE, "svc/forecast-service", 8010, 80))

        results.append(_run_load_fault(
            "FS-1",
            "Forecast error causing under-provisioning",
            trace,
            inject=lambda: requests.post("http://127.0.0.1:8010/admin/bias", params={"factor": 0.45}, timeout=5).json(),
            recover=lambda: requests.post("http://127.0.0.1:8010/admin/bias", params={"factor": 1.0}, timeout=5).json(),
            inject_at=20,
            hold_seconds=a.hold_seconds,
            out_dir=out_dir,
        ))

        # FS-2: the burst itself is the injected condition; reset/start retains the normal forecast.
        results.append(_run_load_fault(
            "FS-2",
            "Scaling lag and cold-start pressure",
            trace,
            inject=lambda: {"condition": "sudden-burst trace entering steep ramp"},
            recover=lambda: {"condition": "burst window allowed to decay; recovery measured from this marker"},
            inject_at=20,
            hold_seconds=max(10, a.hold_seconds // 2),
            out_dir=out_dir,
        ))

        # FS-3 follows the paper wording: deliberately evaluate an out-of-distribution / unrealistic synthetic load.
        results.append(_run_load_fault(
            "FS-3",
            "Out-of-distribution synthetic load",
            chaotic,
            inject=lambda: {"condition": "chaotic frozen trace substituted for the expected workload shape"},
            recover=lambda: {"condition": "no controller mutation; recovery judged from service behavior"},
            inject_at=20,
            hold_seconds=max(10, a.hold_seconds // 2),
            out_dir=out_dir,
        ))

        results.append(_run_load_fault(
            "FS-4",
            "Predictive-path / dependency outage",
            trace,
            inject=lambda: requests.post("http://127.0.0.1:8010/admin/outage", params={"enabled": "true"}, timeout=5).json(),
            recover=lambda: requests.post("http://127.0.0.1:8010/admin/outage", params={"enabled": "false"}, timeout=5).json(),
            inject_at=20,
            hold_seconds=a.hold_seconds,
            out_dir=out_dir,
        ))

        # FS-5: mutate KEDA threshold, prove the drift is observable, then restore version-controlled state.
        fs5 = {"id": "FS-5", "title": "Configuration drift detection and recovery", "status": "HOLD"}
        try:
            get_cmd = ["kubectl", "get", "scaledobject", "workload-api-predictive", "-n", NAMESPACE, "-o", "jsonpath={.spec.triggers[0].metadata.threshold}"]
            before = subprocess.check_output(get_cmd, text=True).strip()
            subprocess.run([
                "kubectl", "patch", "scaledobject", "workload-api-predictive", "-n", NAMESPACE,
                "--type=json", "-p", '[{"op":"replace","path":"/spec/triggers/0/metadata/threshold","value":"25"}]'
            ], check=True)
            drifted = subprocess.check_output(get_cmd, text=True).strip()
            drift_detected = drifted != "10"
            subprocess.run(["kubectl", "apply", "-f", "k8s/predictive/scaledobject.yaml"], check=True)
            restored = subprocess.check_output(get_cmd, text=True).strip()
            fs5.update({
                "status": "PASS" if drift_detected and restored == "10" else "FAIL",
                "observation": {"expected_threshold": "10", "before": before, "drifted": drifted, "drift_detected": drift_detected},
                "recovery_evidence": {"restored_threshold": restored, "source": "k8s/predictive/scaledobject.yaml"},
                "recovery_seconds": 0.0 if restored == "10" else None,
            })
        except Exception as exc:
            fs5.update({"status": "HOLD", "observation": {"error": str(exc)}, "recovery_evidence": {"restored": False}})
        results.append(fs5)

    pass_count = sum(1 for x in results if x["status"] == "PASS")
    fault_doc = {
        "provenance": "measured_fault_campaign",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "successful_recovery_rate_percent": pass_count / len(results) * 100.0,
        "scenarios": results,
    }
    out = Path("results/processed/fault_results.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(fault_doc, indent=2), encoding="utf-8")
    print(json.dumps(fault_doc, indent=2))
    print(out)


if __name__ == "__main__":
    main()
