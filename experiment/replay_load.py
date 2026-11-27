from __future__ import annotations

import argparse
import csv
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import pandas as pd
import requests


def _one_request(url: str, units: int, jitter_ms: int, timeout: float) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        r = requests.get(url, params={"units": units, "jitter_ms": jitter_ms}, timeout=timeout)
        return {"ok": 200 <= r.status_code < 300, "status": r.status_code, "latency_ms": (time.perf_counter() - start) * 1000}
    except Exception as exc:
        return {"ok": False, "status": 0, "latency_ms": (time.perf_counter() - start) * 1000, "error": str(exc)}


def replay(trace_path: str | Path, base_url: str = "http://127.0.0.1:8080/work", units: int = 18, jitter_ms: int = 6, max_workers: int = 180, output: str | Path | None = None) -> pd.DataFrame:
    trace = pd.read_csv(trace_path)
    required = {"elapsed_s", "target_rps"}
    if not required.issubset(trace.columns):
        raise ValueError(f"Trace must contain {sorted(required)}")
    step = int(trace.get("step_seconds", pd.Series([5])).iloc[0])
    rows: list[dict[str, Any]] = []
    start = time.monotonic()

    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        for idx, row in trace.iterrows():
            slot_start = start + float(row.elapsed_s)
            now = time.monotonic()
            if slot_start > now:
                time.sleep(slot_start - now)

            target_rps = max(float(row.target_rps), 0.0)
            total = max(0, int(round(target_rps * step)))
            if total == 0:
                continue
            spacing = step / total
            futures = []
            for j in range(total):
                intended = slot_start + j * spacing
                delay = intended - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                futures.append(pool.submit(_one_request, base_url, units, jitter_ms, max(10.0, step * 2)))

            ok = 0
            failed = 0
            latencies = []
            for f in as_completed(futures):
                result = f.result()
                latencies.append(result["latency_ms"])
                if result["ok"]:
                    ok += 1
                else:
                    failed += 1
            latencies.sort()
            def q(p: float) -> float:
                if not latencies:
                    return 0.0
                k = min(len(latencies) - 1, max(0, int(math.ceil(p * len(latencies))) - 1))
                return float(latencies[k])
            rows.append({
                "slot": idx,
                "elapsed_s": float(row.elapsed_s),
                "target_rps": target_rps,
                "sent": total,
                "success": ok,
                "failed": failed,
                "client_p95_ms": q(0.95),
                "client_p99_ms": q(0.99),
            })

    result_df = pd.DataFrame(rows)
    if output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        result_df.to_csv(output, index=False, quoting=csv.QUOTE_MINIMAL)
    return result_df


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--trace", required=True)
    p.add_argument("--url", default="http://127.0.0.1:8080/work")
    p.add_argument("--units", type=int, default=18)
    p.add_argument("--jitter-ms", type=int, default=6)
    p.add_argument("--max-workers", type=int, default=180)
    p.add_argument("--output", default="results/raw/client_replay.csv")
    a = p.parse_args()
    df = replay(a.trace, a.url, a.units, a.jitter_ms, a.max_workers, a.output)
    print(df.tail())
    print(a.output)


if __name__ == "__main__":
    main()
