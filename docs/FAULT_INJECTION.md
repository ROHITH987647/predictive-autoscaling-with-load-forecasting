# Paper-Aligned Fault / Negative-Test Campaign

Run only in an isolated research cluster:

```powershell
python scripts/run_fault_campaign.py --trace data/traces/sudden_burst.csv
```

The campaign implements:

- **FS-1 — Forecast error / under-provisioning:** temporarily applies a 0.45 forecast bias, then restores 1.0 and measures recovery.
- **FS-2 — Scaling lag / cold-start pressure:** replays the steep sudden-burst trace and measures whether latency returns under the SLO.
- **FS-3 — Out-of-distribution synthetic load:** substitutes the chaotic trace for the expected workload shape.
- **FS-4 — Predictive path / dependency outage:** makes the forecast `/metrics` path return 503 temporarily; KEDA's configured fallback protects minimum capacity.
- **FS-5 — Configuration drift:** patches the live KEDA threshold away from the version-controlled value, verifies detection, then reapplies the manifest and records restoration.

Each scenario produces PASS/HOLD/FAIL, observations, raw Prometheus/client evidence, and recovery time where applicable. `HOLD` means the service remained materially available but the configured recovery acceptance condition was not fully met.
