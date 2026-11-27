import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import argparse
from experiment.workload_profiles import PROFILES, write_profiles

p = argparse.ArgumentParser(description="Generate deterministic frozen workload traces for the paper's five archetypes.")
p.add_argument("--output-dir", default="data/traces")
p.add_argument("--duration", type=int, default=300)
p.add_argument("--step", type=int, default=5)
p.add_argument("--seed", type=int, default=42)
p.add_argument("--profiles", default=",".join(PROFILES))
a = p.parse_args()

names = [x.strip() for x in a.profiles.split(",") if x.strip()]
paths = write_profiles(a.output_dir, names, a.duration, a.step, a.seed)
for path in paths:
    print(path)
