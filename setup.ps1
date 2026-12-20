$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw 'Install Git for Windows first.' }
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw 'Install Node.js 22.15 or newer first.' }
if ([version](node --version).TrimStart('v') -lt [version]'22.15') { throw 'Node.js 22.15 or newer is required.' }

if (-not (Test-Path '.venv\Scripts\python.exe')) {
    $created = $false
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($version in @('-3.12', '-3.11')) {
            & py $version -c 'import sys' 2>$null
            if ($LASTEXITCODE -eq 0) {
                & py $version -m venv .venv
                if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
                $created = $true
                break
            }
        }
    }
    if (-not $created) {
        & python -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the virtual environment.' }
    }
}
$python = '.\.venv\Scripts\python.exe'
& $python -c 'import sys; assert sys.version_info >= (3, 11)'
if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 or newer is required.' }
& $python -m pip install -r requirements.lock.txt
if ($LASTEXITCODE -ne 0) { throw 'Python dependency installation failed.' }
& npm.cmd --prefix frontend ci --no-audit --no-fund
if ($LASTEXITCODE -ne 0) { throw 'Frontend dependency installation failed.' }
& npm.cmd --prefix frontend run build
if ($LASTEXITCODE -ne 0) { throw 'Frontend build failed.' }
Write-Host 'Setup complete. Run .\start.ps1 to start RepoJourney.'
