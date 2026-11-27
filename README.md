# Predictive Autoscaling with Load Forecasting — Final Aligned Implementation

A complete research prototype for the supplied paper:

**Predictive Autoscaling with Load Forecasting: A Forecast-Driven Framework for Kubernetes Resource Elasticity Using KEDA, Prophet, and LSTM**

The project supports two execution layers:

1. **UI / paper-reference mode** — runs on any laptop with Python and shows the architecture, paper-reference simulated results, model views, experiment evidence, and fault-test status.
2. **Measured Kubernetes mode** — deploys the workload into Kubernetes, compares reactive HPA against forecast-driven KEDA under the same frozen workload trace, captures Prometheus telemetry, and computes the paper KPIs.

## Architecture

```text
Frozen Workload Trace
        |
        +------------------------------+
        |                              |
        v                              v
 FastAPI Workload               FastAPI Workload
        |                              |
 Prometheus                         Prometheus
        |                              |
  CPU/current load            Forecast schedule/model
        |                              |
       HPA                    Forecast metric -> KEDA
        |                              |
        +---------- Kubernetes --------+
                         |
                 Evaluation/KPI engine
                         |
                   Research dashboard
```

## Fastest way to see the project and UI

### Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts/generate_reference_data.py
python run_dashboard.py
```

Open: `http://127.0.0.1:9000`

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts/generate_reference_data.py
python run_dashboard.py
```

## Full Kubernetes experiment prerequisites

- Python 3.11+
- Docker Desktop with Kubernetes enabled, or another local Kubernetes cluster
- `kubectl`
- `helm`
- Kubernetes Metrics Server
- KEDA
- Prometheus (the included Helm values use a 5-second scrape interval)
- Optional: TensorFlow for LSTM training and Prophet for Prophet training (`pip install -r requirements-ml.txt`)

Run the preflight check:

```powershell
python scripts/preflight.py
```

## Build images

```powershell
docker build -t predictive-autoscaling-workload:final .
docker build -f Dockerfile.forecast -t predictive-autoscaling-forecast:final .
```

## Install / deploy the research stack

```powershell
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -f k8s/base/deployment.yaml
kubectl apply -f k8s/base/service.yaml

helm repo add prometheus-community https://prometheus-community.github.io/helm-charts
helm repo update
helm upgrade --install prometheus prometheus-community/prometheus --namespace monitoring --create-namespace -f k8s/monitoring/prometheus-values.yaml

helm repo add kedacore https://kedacore.github.io/charts
helm repo update
helm upgrade --install keda kedacore/keda --namespace keda --create-namespace
```

Verify the Kubernetes Metrics API required by HPA:

```powershell
kubectl top nodes
kubectl top pods -n predictive-autoscaling
```

If `kubectl top` is unavailable, install/enable Metrics Server for your Kubernetes distribution before running the HPA baseline.

## Generate the five frozen workload archetypes

```powershell
python scripts/generate_workload_traces.py --duration 300 --step 5 --seed 42
```

This creates:

- `data/traces/steady.csv`
- `data/traces/daily_cyclical.csv`
- `data/traces/weekly_seasonal.csv`
- `data/traces/sudden_burst.csv`
- `data/traces/chaotic.csv`

The "daily" and "weekly" names describe the paper's workload archetypes; in a laptop experiment they are intentionally time-compressed so a repeatable run completes in minutes rather than days.

## Train forecasts from a captured trace

Install the ML extras first:

```powershell
pip install -r requirements-ml.txt
```

Then preprocess and train:

```powershell
python forecasting/preprocess.py --input data/raw/workload_trace.csv --output data/processed/workload_series.csv
python forecasting/train_prophet.py --input data/processed/workload_series.csv --output models/prophet_forecast.csv --horizon-steps 6
python forecasting/train_lstm.py --input data/processed/workload_series.csv --output models/lstm_forecast.csv --horizon-steps 6
python forecasting/evaluate.py --actual data/processed/workload_series.csv --prophet models/prophet_forecast.csv --lstm models/lstm_forecast.csv --output results/processed/forecast_metrics.csv
python scripts/select_forecast.py --model prophet
python scripts/create_evaluation_trace.py --forecast models/active_forecast.csv --output data/traces/evaluation.csv --profile heldout_evaluation
```

`evaluation.csv` is the held-out workload slice paired with the active forecast. Use this exact file for both the HPA and predictive comparison so the forecast schedule and workload clock remain aligned.

Rebuild the forecast image after selecting or retraining a forecast:

```powershell
docker build -f Dockerfile.forecast -t predictive-autoscaling-forecast:final .
```

## Run a controlled trial

The runner switches controllers so HPA and KEDA never compete for the same Deployment. It also creates its own port-forwards, synchronizes the forecast clock, replays the chosen frozen trace, exports Prometheus data, and computes KPIs. The default six 5-second lead steps are a time-compressed 30-second experimental lead; for a literal 5-minute horizon on a longer trace, set `FORECAST_LEAD_STEPS=60` in the forecast Deployment and use `--lead-steps 60` in analysis.

Baseline:

```powershell
python scripts/run_trial.py --mode hpa --profile heldout_evaluation --trace data/traces/evaluation.csv
```

Predictive:

```powershell
python scripts/run_trial.py --mode predictive --profile heldout_evaluation --trace data/traces/evaluation.csv
```

Refresh the dashboard after the runs. Measured files under `results/processed` automatically replace paper-reference preview values where available.

## Run the five paper fault scenarios

```powershell
python scripts/run_fault_campaign.py --trace data/traces/sudden_burst.csv
```

The campaign records `PASS`, `HOLD`, or `FAIL`, the injected condition, recovery evidence, and recovery time in `results/processed/fault_results.json`.

## KPI definitions implemented

The evaluator computes the six metrics specified in the paper:

1. SLO adherence.
2. Estimated cost per successful transaction.
3. Over-provisioned replica/resource-hours per workload unit.
4. Forecast accuracy (MAE, RMSE, MAPE).
5. Successful fault recovery rate.
6. Service error rate at declared load.

It additionally reports P95/P99 latency, replica-hours, request volume, successful requests, and scale efficiency.

## Results provenance

`results/reference/` contains values from the paper and is marked `paper_reference_simulated`. Real trials are stored under `results/raw/` and `results/processed/`. The dashboard displays the provenance badge so simulated paper values cannot be mistaken for measured cluster output.

## Validation

```powershell
python scripts/validate_project.py
python -m unittest discover -s tests -v
```

A local validation does not prove Kubernetes/KEDA/Prometheus integration on your machine; `scripts/preflight.py` and an actual trial are required for that.
