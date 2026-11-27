$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
if (-not (Test-Path .venv)) { py -m venv .venv }
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python scripts\generate_reference_data.py
python scripts\generate_workload_traces.py --duration 300 --step 5 --seed 42
python scripts\validate_project.py
Write-Host "Setup complete. Run: python run_dashboard.py" -ForegroundColor Green
