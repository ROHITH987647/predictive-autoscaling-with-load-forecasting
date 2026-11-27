# Fault campaign

The five paper-aligned faults are orchestrated by `scripts/run_fault_campaign.py` because they require timed injection, recovery, and evidence capture rather than static manifests. The script mutates only the `predictive-autoscaling` research namespace and restores version-controlled KEDA configuration after the drift test.
