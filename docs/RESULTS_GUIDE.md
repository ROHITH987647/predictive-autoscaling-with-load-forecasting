# Results and Dashboard Guide

Start the dashboard with `python run_dashboard.py`, then open `http://127.0.0.1:9000`.

The UI has seven views: Overview, Live Telemetry, Experiments, Forecast Models, Fault Campaign, Architecture, and Evidence. When no measured trial exists, the Overview reproduces the paper's simulated Table II/Table III values and labels them **PAPER REFERENCE · SIMULATED**. Measured artifacts automatically take precedence where available.

Recommended evidence for a paper revision includes: actual vs forecast, request rate vs replicas, P95/P99 latency, SLO adherence by workload, replica/resource-hours, cost proxy per successful transaction, forecast-error metrics, and each FS-1–FS-5 recovery timeline.
