$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Push-Location $projectRoot
try {
    $python = Join-Path $projectRoot ".venv/Scripts/python.exe"
    $ruff = Join-Path $projectRoot ".venv/Scripts/ruff.exe"
    $bandit = Join-Path $projectRoot ".venv/Scripts/bandit.exe"
    $pipAudit = Join-Path $projectRoot ".venv/Scripts/pip-audit.exe"
    foreach ($tool in @($python, $ruff, $bandit, $pipAudit)) {
        if (-not (Test-Path -LiteralPath $tool -PathType Leaf)) {
            throw "Missing project tool: $tool. Follow the install steps in README.md."
        }
    }

    & $python -m pytest
    if ($LASTEXITCODE -ne 0) { throw "pytest failed with exit code $LASTEXITCODE" }

    & $ruff format --check src tests scripts
    if ($LASTEXITCODE -ne 0) { throw "Ruff format check failed with exit code $LASTEXITCODE" }

    & $ruff check src tests scripts
    if ($LASTEXITCODE -ne 0) { throw "Ruff lint failed with exit code $LASTEXITCODE" }

    & $bandit -q -r src
    if ($LASTEXITCODE -ne 0) { throw "Bandit failed with exit code $LASTEXITCODE" }

    & $pipAudit -r requirements.lock
    if ($LASTEXITCODE -ne 0) { throw "pip-audit failed with exit code $LASTEXITCODE" }

    & $python -m pip check
    if ($LASTEXITCODE -ne 0) { throw "pip check failed with exit code $LASTEXITCODE" }
}
finally {
    Pop-Location
}
