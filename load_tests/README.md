# Load generation

The original k6 baseline/spike files are retained for exploratory stress testing. For controlled paper comparisons, use the deterministic frozen traces in `data/traces` through `experiment/replay_load.py` or `scripts/run_trial.py`; this guarantees both HPA and predictive trials receive the same declared workload schedule.
