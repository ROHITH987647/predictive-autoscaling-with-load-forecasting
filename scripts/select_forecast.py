import argparse
import shutil
from pathlib import Path

p = argparse.ArgumentParser(description="Select the precomputed forecast schedule that the KEDA forecast service should publish.")
p.add_argument("--model", choices=["prophet", "lstm"], required=True)
p.add_argument("--models-dir", default="models")
a = p.parse_args()

root = Path(a.models_dir)
src = root / f"{a.model}_forecast.csv"
dst = root / "active_forecast.csv"
if not src.exists():
    raise SystemExit(f"Missing {src}. Train the model first.")
shutil.copy2(src, dst)
print(f"Selected {a.model}: {dst}")
