# Result artifacts and provenance

- `reference/` — values reproduced from the supplied paper's explicitly **simulated / literature-calibrated** results. They exist to make the UI useful before a cluster run and must not be cited as measured evidence.
- `raw/<trial-id>/` — Prometheus, client replay, and metadata from actual local/cluster experiments.
- `processed/` — KPI summaries, forecast metrics, and fault-campaign results derived from raw measured evidence.

The dashboard prefers measured files whenever they exist, but retains a provenance badge in every view.
