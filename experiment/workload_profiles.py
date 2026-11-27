from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class WorkloadProfile:
    name: str
    description: str


PROFILES = {
    "steady": WorkloadProfile("steady", "Stable request rate with small deterministic noise."),
    "daily_cyclical": WorkloadProfile("daily_cyclical", "Time-compressed daily-style periodic demand."),
    "weekly_seasonal": WorkloadProfile("weekly_seasonal", "Time-compressed weekly-style multi-cycle seasonality."),
    "sudden_burst": WorkloadProfile("sudden_burst", "Low baseline followed by a fast burst and recovery."),
    "chaotic": WorkloadProfile("chaotic", "Correlated, irregular demand with several abrupt shocks."),
}


def _bounded(x: np.ndarray, floor: float = 0.5) -> np.ndarray:
    return np.maximum(x, floor)


def build_profile(name: str, duration_seconds: int = 300, step_seconds: int = 5, seed: int = 42) -> pd.DataFrame:
    if name not in PROFILES:
        raise ValueError(f"Unknown profile {name!r}; choose from {', '.join(PROFILES)}")
    if duration_seconds < 60:
        raise ValueError("duration_seconds must be >= 60")
    if step_seconds < 1:
        raise ValueError("step_seconds must be >= 1")

    rng = np.random.default_rng(seed)
    n = int(math.ceil(duration_seconds / step_seconds))
    t = np.arange(n, dtype=float) * step_seconds
    phase = np.linspace(0, 1, n, endpoint=False)

    if name == "steady":
        rps = 16 + rng.normal(0, 0.6, n)
    elif name == "daily_cyclical":
        rps = 15 + 9 * np.sin(2 * np.pi * phase - np.pi / 2) + 2.0 * np.sin(4 * np.pi * phase) + rng.normal(0, 0.7, n)
    elif name == "weekly_seasonal":
        rps = 14 + 6 * np.sin(2 * np.pi * phase) + 4 * np.sin(6 * np.pi * phase + 0.5) + rng.normal(0, 0.8, n)
    elif name == "sudden_burst":
        baseline = 7 + rng.normal(0, 0.4, n)
        center = 0.56
        width = 0.055
        burst = 75 * np.exp(-((phase - center) ** 2) / (2 * width**2))
        shoulder = 16 * np.exp(-((phase - 0.72) ** 2) / (2 * (0.09**2)))
        rps = baseline + burst + shoulder
    else:  # chaotic
        shocks = rng.normal(0, 2.2, n)
        ar = np.zeros(n)
        for i in range(1, n):
            ar[i] = 0.76 * ar[i - 1] + shocks[i]
        rps = 15 + ar
        for center, height, width in [(0.18, 20, 0.025), (0.43, 34, 0.035), (0.66, -8, 0.04), (0.82, 28, 0.02)]:
            rps += height * np.exp(-((phase - center) ** 2) / (2 * width**2))

    rps = _bounded(rps)
    df = pd.DataFrame({
        "elapsed_s": t.astype(int),
        "target_rps": np.round(rps, 3),
        "profile": name,
        "seed": seed,
        "step_seconds": step_seconds,
    })
    return df


def write_profiles(output_dir: str | Path, names: Iterable[str] | None = None, duration_seconds: int = 300, step_seconds: int = 5, seed: int = 42) -> list[Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for name in names or PROFILES.keys():
        df = build_profile(name, duration_seconds, step_seconds, seed)
        path = out / f"{name}.csv"
        df.to_csv(path, index=False)
        paths.append(path)
    return paths
