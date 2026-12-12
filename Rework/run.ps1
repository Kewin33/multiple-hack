$ErrorActionPreference = "Stop"
$python = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$main = Join-Path $PSScriptRoot "main.py"

if (-not (Test-Path $python)) {
    throw "Rework environment missing. Follow the setup commands in Rework/README.md."
}

# Keep output unbuffered even when this launcher is used through a pipe.
& $python -u $main --verbose @args
exit $LASTEXITCODE
