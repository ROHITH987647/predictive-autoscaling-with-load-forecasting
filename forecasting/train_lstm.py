from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import MinMaxScaler
from tensorflow.keras.callbacks import EarlyStopping
from tensorflow.keras.layers import Dense, Dropout, LSTM
from tensorflow.keras.models import Sequential

p = argparse.ArgumentParser(description="Train a direct multi-step-ahead LSTM forecaster on the baseline trace.")
p.add_argument("--input", required=True)
p.add_argument("--output", required=True)
p.add_argument("--window", type=int, default=24)
p.add_argument("--epochs", type=int, default=30)
p.add_argument("--train-fraction", type=float, default=0.70)
p.add_argument("--horizon-steps", type=int, default=6)
p.add_argument("--seed", type=int, default=42)
a = p.parse_args()

np.random.seed(a.seed)
d = pd.read_csv(a.input)
d["timestamp"] = pd.to_datetime(d["timestamp"], utc=True)
d = d[["timestamp", "y"]].dropna().sort_values("timestamp").reset_index(drop=True)
values = d["y"].astype(float).to_numpy().reshape(-1, 1)
split = int(len(values) * a.train_fraction)
if split <= a.window + a.horizon_steps or len(values) - split < 10:
    raise SystemExit("Not enough samples for the requested window, horizon, and train/test split")

scaler = MinMaxScaler()
scaler.fit(values[:split])
scaled = scaler.transform(values)


def make_samples(target_start: int, target_end: int):
    xs, ys, target_indices = [], [], []
    for target in range(target_start, target_end):
        input_end = target - a.horizon_steps + 1
        input_start = input_end - a.window
        if input_start < 0 or input_end <= input_start:
            continue
        xs.append(scaled[input_start:input_end])
        ys.append(scaled[target])
        target_indices.append(target)
    return np.asarray(xs), np.asarray(ys), np.asarray(target_indices)

X_train, y_train, _ = make_samples(a.window + a.horizon_steps - 1, split)
X_test, y_test, target_idx = make_samples(split, len(values))

model = Sequential([
    LSTM(64, input_shape=(a.window, 1)),
    Dropout(0.10),
    Dense(32, activation="relu"),
    Dense(1),
])
model.compile(optimizer="adam", loss="mse")
model.fit(
    X_train,
    y_train,
    epochs=a.epochs,
    batch_size=32,
    validation_split=0.10,
    callbacks=[EarlyStopping(patience=5, restore_best_weights=True)],
    verbose=1,
)

pred = scaler.inverse_transform(model.predict(X_test, verbose=0)).reshape(-1)
actual = scaler.inverse_transform(y_test).reshape(-1)
ts = d.loc[target_idx, "timestamp"].reset_index(drop=True)
residual_std = float(np.std(actual - pred)) if len(pred) else 0.0

out = pd.DataFrame({
    "timestamp": ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
    "actual": actual,
    "yhat": np.maximum(pred, 0),
    "yhat_lower": np.maximum(pred - 1.645 * residual_std, 0),
    "yhat_upper": np.maximum(pred + 1.645 * residual_std, 0),
    "forecast_horizon_steps": a.horizon_steps,
    "model": "LSTM",
})
Path(a.output).parent.mkdir(parents=True, exist_ok=True)
out.to_csv(a.output, index=False)
model.save(Path(a.output).with_name("lstm_model.keras"))
print(a.output)
