$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run setup.ps1 first.' }
if (-not (Test-Path 'frontend\dist\index.html')) { throw 'Run setup.ps1 to build the frontend first.' }
Write-Host 'Open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop.'
& .\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
