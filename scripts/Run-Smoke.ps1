$ErrorActionPreference = "Stop"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
Set-Location (Split-Path -Parent $PSScriptRoot)
$TaskPython = Join-Path (Get-Location) ".venv\Scripts\python.exe"
if (-not (Test-Path $TaskPython)) { throw "Create .venv and install requirements-cpu.txt first. See README.md." }
& $TaskPython -m flyflash doctor
if ($LASTEXITCODE -ne 0) { throw "Environment detection failed" }
$TaskResume = Test-Path "runs/smoke/manifest.json"
if ($TaskResume) { & $TaskPython -m flyflash run --config configs/smoke.json --resume }
else { & $TaskPython -m flyflash run --config configs/smoke.json }
if ($LASTEXITCODE -ne 0) { throw "Search failed" }
& $TaskPython -m flyflash explain --run runs/smoke
if ($LASTEXITCODE -ne 0) { throw "Interpretation failed" }
& $TaskPython -m flyflash report --run runs/smoke
if ($LASTEXITCODE -ne 0) { throw "Report failed" }
