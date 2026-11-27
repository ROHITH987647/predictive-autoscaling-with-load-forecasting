from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

checks = []
def add(name, ok, detail): checks.append((name, bool(ok), str(detail)))

add("Python >= 3.11", sys.version_info >= (3, 11), sys.version.split()[0])
for pkg in ["fastapi", "uvicorn", "prometheus_client", "pandas", "numpy", "requests", "sklearn"]:
    add(f"Python package: {pkg}", importlib.util.find_spec(pkg) is not None, "installed" if importlib.util.find_spec(pkg) else "missing")
for exe in ["docker", "kubectl", "helm"]:
    path = shutil.which(exe)
    add(exe, path is not None, path or "not found on PATH")
if shutil.which("kubectl"):
    try:
        context = subprocess.check_output(["kubectl", "config", "current-context"], text=True, timeout=4).strip()
        add("Kubernetes context", bool(context), context or "none")
    except Exception as exc:
        add("Kubernetes context", False, exc)

for f in [
    "k8s/base/deployment.yaml", "k8s/base/hpa.yaml", "k8s/predictive/scaledobject.yaml",
    "models/active_forecast.csv", "dashboard/static/index.html"
]:
    add(f, (ROOT/f).exists(), "present" if (ROOT/f).exists() else "missing")

width = max(len(x[0]) for x in checks)
print("\nPredictive Autoscaling Preflight\n" + "="*38)
for name, ok, detail in checks:
    print(f"{'PASS' if ok else 'FAIL':4}  {name:<{width}}  {detail}")
failed = [x for x in checks if not x[1]]
print(f"\n{len(checks)-len(failed)}/{len(checks)} checks passed.")
if failed:
    print("UI/reference mode can still run if only Docker/Kubernetes/Helm checks fail. Full measured mode requires them.")
