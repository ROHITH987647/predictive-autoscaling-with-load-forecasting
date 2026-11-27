import tempfile
import unittest
from pathlib import Path
import pandas as pd
from experiment.kpi import analyze_trial

class KpiTests(unittest.TestCase):
    def test_basic_kpis(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)/"prom.csv"
            c = Path(td)/"client.csv"
            pd.DataFrame({
                "timestamp": pd.date_range("2026-01-01", periods=20, freq="5s", tz="UTC"),
                "request_rate": [10]*20,
                "latency_p95": [0.2]*20,
                "latency_p99": [0.3]*20,
                "replicas": [2]*20,
                "forecast_rate": [10]*20,
            }).to_csv(p,index=False)
            pd.DataFrame({"sent":[50]*4,"success":[50]*4,"failed":[0]*4}).to_csv(c,index=False)
            r=analyze_trial(p,c,mode="hpa",profile="steady",trial_id="t",forecast_lead_steps=2)
            self.assertAlmostEqual(r["slo_adherence_percent"],100.0)
            self.assertAlmostEqual(r["service_error_rate_percent"],0.0)
            self.assertGreater(r["replica_hours"],0)
            self.assertIsNotNone(r["forecast_mae"])

if __name__ == "__main__": unittest.main()
