# Controlled Experiment Protocol

The implementation follows the paper's frozen-envelope comparison: System A is **Workload → reactive HPA → Kubernetes → application** and System B is **Workload → forecast → KEDA → Kubernetes → application**.

## Frozen variables

Keep the following identical between compared trials: Kubernetes context/version, workload image, CPU/memory requests and limits, min/max replicas, workload trace, trace seed, request work units, Prometheus scrape interval, SLO threshold, trial duration, and post-run observation window. HPA and KEDA must never control the same Deployment at the same time.

## Five workload archetypes

`steady`, `daily_cyclical`, `weekly_seasonal`, `sudden_burst`, and `chaotic`. The periodic traces are time-compressed for laptop-scale execution. Generate them with `python scripts/generate_workload_traces.py`.

## Forecast workflow

Use a baseline historical trace to fit Prophet and LSTM. Forecast CSVs contain held-out target timestamps, predicted rate, interval bounds, and the configured lead. `scripts/select_forecast.py` copies the selected model to `models/active_forecast.csv`. The forecast service publishes the schedule as `predictive_forecast_request_rate`. After selecting a model, `scripts/create_evaluation_trace.py` extracts the held-out `actual` sequence into the frozen workload that both controllers replay. Its clock is reset at trial start so replay time, target timestamps, and forecast lead are synchronized. The packaged laptop configuration uses a time-compressed 30-second lead (6 × 5 s); a literal five-minute lead is configurable for longer experiments.

## Six paper KPIs

1. SLO adherence.
2. Estimated cost per successful transaction.
3. Over-provisioned resource-hours per workload unit.
4. Forecast accuracy (MAE, RMSE, MAPE).
5. Successful recovery rate under fault injection.
6. Service error rate at declared load.

P95/P99 latency and replica-hours are retained as supporting metrics.

## Provenance

`results/reference` is paper-reference simulated data only. A measured run writes raw evidence under `results/raw/<trial-id>/` and summaries under `results/processed/`. Do not replace the paper's word "simulated" with "measured" unless those measured files were actually produced by the target cluster.
