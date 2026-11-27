from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import requests

from experiment.kpi import analyze_trial
from experiment.replay_load import replay
from scripts.export_prometheus_trace import export_trace

NAMESPACE = "predictive-autoscaling"


def run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    print("+", " ".join(cmd))
    return subprocess.run(cmd, check=check, text=True, capture_output=False)


def kubectl(*args: str, check: bool = True):
    return run(["kubectl", *args], check=check)


class PortForward:
    def __init__(self, namespace: str, target: str, local: int, remote: int):
        self.namespace = namespace
        self.target = target
        self.local = local
        self.remote = remote
        self.proc: subprocess.Popen | None = None

    def __enter__(self):
        cmd = ["kubectl", "port-forward", "-n", self.namespace, self.target, f"{self.local}:{self.remote}"]
        print("+", " ".join(cmd))
        self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 30
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(f"Port-forward exited early for {self.target}")
            with socket.socket() as s:
                s.settimeout(0.25)
                if s.connect_ex(("127.0.0.1", self.local)) == 0:
                    return self
            time.sleep(0.35)
        raise RuntimeError(f"Timed out waiting for port-forward {self.target} on {self.local}")

    def __exit__(self, exc_type, exc, tb):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()


def prepare_mode(mode: str) -> None:
    kubectl("apply", "-f", "k8s/base/namespace.yaml")
    kubectl("apply", "-f", "k8s/base/deployment.yaml")
    kubectl("apply", "-f", "k8s/base/service.yaml")
    kubectl("rollout", "status", "deployment/workload-api", "-n", NAMESPACE, "--timeout=120s")

    if mode == "hpa":
        kubectl("delete", "scaledobject", "workload-api-predictive", "-n", NAMESPACE, "--ignore-not-found=true", check=False)
        kubectl("delete", "hpa", "workload-api-predictive-hpa", "-n", NAMESPACE, "--ignore-not-found=true", check=False)
        kubectl("apply", "-f", "k8s/base/hpa.yaml")
    else:
        kubectl("delete", "hpa", "workload-api-hpa", "-n", NAMESPACE, "--ignore-not-found=true", check=False)
        kubectl("apply", "-f", "k8s/predictive/forecast-deployment.yaml")
        kubectl("apply", "-f", "k8s/predictive/forecast-service.yaml")
        kubectl("rollout", "status", "deployment/forecast-service", "-n", NAMESPACE, "--timeout=120s")
        kubectl("apply", "-f", "k8s/predictive/scaledobject.yaml")
    # Give controller reconciliation a short, fixed settling period.
    time.sleep(8)


def main() -> None:
    p = argparse.ArgumentParser(description="Run one controlled HPA or predictive KEDA trial with a frozen trace.")
    p.add_argument("--mode", choices=["hpa", "predictive"], required=True)
    p.add_argument("--profile", required=True)
    p.add_argument("--trace", required=True)
    p.add_argument("--units", type=int, default=18)
    p.add_argument("--jitter-ms", type=int, default=6)
    p.add_argument("--max-workers", type=int, default=180)
    p.add_argument("--lead-steps", type=int, default=6)
    p.add_argument("--post-seconds", type=int, default=20)
    a = p.parse_args()

    trace_path = Path(a.trace)
    if not trace_path.exists():
        raise SystemExit(f"Trace not found: {trace_path}")
    if a.mode == "predictive":
        active = Path("models/active_forecast.csv")
        if not active.exists():
            raise SystemExit("models/active_forecast.csv is missing. Train Prophet/LSTM and run scripts/select_forecast.py first.")
        try:
            import pandas as pd
            probe = pd.read_csv(active, nrows=3)
            if "model" in probe and probe["model"].astype(str).str.contains("reference_preview", case=False).any():
                raise SystemExit("The active forecast is only the reference UI preview. Train a real Prophet/LSTM forecast before a measured predictive trial.")
        except SystemExit:
            raise
        except Exception as exc:
            raise SystemExit(f"Could not validate active forecast: {exc}")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    trial_id = f"{a.profile}_{a.mode}_{stamp}"
    raw_dir = Path("results/raw") / trial_id
    processed_dir = Path("results/processed")
    raw_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)

    prepare_mode(a.mode)

    with ExitStack() as stack:
        stack.enter_context(PortForward(NAMESPACE, "svc/workload-service", 8080, 80))
        stack.enter_context(PortForward("monitoring", "svc/prometheus-server", 9090, 80))
        if a.mode == "predictive":
            stack.enter_context(PortForward(NAMESPACE, "svc/forecast-service", 8010, 80))
            requests.post("http://127.0.0.1:8010/admin/reset", timeout=5).raise_for_status()
            requests.post("http://127.0.0.1:8010/admin/start", timeout=5).raise_for_status()

        start = time.time()
        client_path = raw_dir / "client_replay.csv"
        replay(
            trace_path,
            base_url="http://127.0.0.1:8080/work",
            units=a.units,
            jitter_ms=a.jitter_ms,
            max_workers=a.max_workers,
            output=client_path,
        )
        time.sleep(max(a.post_seconds, 0))
        end = time.time()

        prom_path = raw_dir / "prometheus.csv"
        export_trace("http://127.0.0.1:9090", start - 15, end + 5, 5, prom_path)

    summary = analyze_trial(
        prom_path,
        client_path,
        mode=a.mode,
        profile=a.profile,
        trial_id=trial_id,
        forecast_lead_steps=a.lead_steps,
    )
    summary_path = processed_dir / f"{trial_id}_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    import pandas as pd
    all_path = processed_dir / "experiment_summary.csv"
    new = pd.DataFrame([summary])
    if all_path.exists():
        old = pd.read_csv(all_path)
        if "trial_id" in old:
            old = old[old["trial_id"].astype(str) != trial_id]
        new = pd.concat([old, new], ignore_index=True)
    new.to_csv(all_path, index=False)

    meta = {
        "trial_id": trial_id,
        "mode": a.mode,
        "profile": a.profile,
        "trace": str(trace_path),
        "start_utc": datetime.fromtimestamp(start, timezone.utc).isoformat(),
        "end_utc": datetime.fromtimestamp(end, timezone.utc).isoformat(),
        "forecast_lead_steps": a.lead_steps,
    }
    (raw_dir / "trial_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("\nTrial complete")
    print(json.dumps(summary, indent=2))
    print(f"Raw evidence: {raw_dir}")
    print(f"Summary: {summary_path}")


if __name__ == "__main__":
    main()
