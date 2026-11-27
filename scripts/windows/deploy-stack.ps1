$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
python scripts\preflight.py
kubectl apply -f k8s\base\namespace.yaml
kubectl apply -f k8s\base\deployment.yaml
kubectl apply -f k8s\base\service.yaml
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts 2>$null
helm repo add kedacore https://kedacore.github.io/charts 2>$null
helm repo update
helm upgrade --install prometheus prometheus-community/prometheus --namespace monitoring --create-namespace -f k8s\monitoring\prometheus-values.yaml
helm upgrade --install keda kedacore/keda --namespace keda --create-namespace
kubectl rollout status deployment/workload-api -n predictive-autoscaling --timeout=120s
Write-Host "Base stack deployed. Build/train/select a forecast before predictive measured trials." -ForegroundColor Green
