# Forecast model artifacts

- `prophet_forecast.csv` — Prophet predictions from the held-out baseline trace.
- `lstm_forecast.csv` — LSTM predictions from the held-out baseline trace.
- `lstm_model.keras` — optional trained LSTM model artifact.
- `active_forecast.csv` — schedule served to KEDA. Select with `python scripts/select_forecast.py --model prophet|lstm`.

The repository initially contains a `reference_preview` active schedule only so the forecast service can be inspected. The measured trial and fault-campaign scripts deliberately refuse to use that preview as research evidence; train and select a real Prophet/LSTM schedule first.
