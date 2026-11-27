from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("results/raw/kubernetes_snapshot.json")
OUT.parent.mkdir(parents=True, exist_ok=True)


def run_json(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=15)
        if p.returncode != 0:
            return {"error": p.stderr.strip(), "command": args}
        return json.loads(p.stdout)
    except Exception as exc:
        return {"error": str(exc), "command": args}

snapshot = {
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "namespace": "predictive-autoscaling",
    "deployment": run_json(["kubectl", "get", "deployment", "workload-api", "-n", "predictive-autoscaling", "-o", "json"]),
    "pods": run_json(["kubectl", "get", "pods", "-n", "predictive-autoscaling", "-o", "json"]),
    "hpas": run_json(["kubectl", "get", "hpa", "-n", "predictive-autoscaling", "-o", "json"]),
    "scaledobjects": run_json(["kubectl", "get", "scaledobject", "-n", "predictive-autoscaling", "-o", "json"]),
    "events": run_json(["kubectl", "get", "events", "-n", "predictive-autoscaling", "-o", "json"]),
}
OUT.write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
print(OUT)
