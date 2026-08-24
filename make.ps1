# PowerShell-friendly task runner (Windows). Prefer: .\make.ps1 setup
param(
  [Parameter(Position=0)]
  [ValidateSet("setup","lint","format","test","quality","deploy","run-e2e","bootstrap","clean")]
  [string]$Target = "setup",
  [string]$Env = "dev"
)

$ErrorActionPreference = "Stop"
$env:PYTHONPATH = ".;src;$env:PYTHONPATH"
$py = if (Get-Command python -ErrorAction SilentlyContinue) { "python" } else { "py -3" }

switch ($Target) {
  "setup" {
    Invoke-Expression "$py -m pip install -r requirements.txt"
    Invoke-Expression "$py scripts/bootstrap_env.py --env $Env"
  }
  "lint" {
    Invoke-Expression "$py -m ruff check src scripts quality support tests fabric"
    Invoke-Expression "$py -m ruff format --check src scripts quality support tests fabric"
  }
  "format" {
    Invoke-Expression "$py -m ruff format src scripts quality support tests fabric"
    Invoke-Expression "$py -m ruff check --fix src scripts quality support tests fabric"
  }
  "test" {
    Invoke-Expression "$py -m pytest tests/unit tests/contract tests/quality tests/dax tests/integration -q --tb=short"
  }
  "quality" {
    Invoke-Expression "$py -m pytest tests/quality -q --tb=short"
    Invoke-Expression "$py -m quality.engine.validate_catalog"
  }
  "deploy" {
    Invoke-Expression "$py scripts/deploy.py --env $Env"
  }
  "run-e2e" {
    Invoke-Expression "$py scripts/bootstrap_and_run.py --env $Env"
  }
  "bootstrap" {
    Invoke-Expression "$py scripts/bootstrap_env.py --env $Env"
  }
  "clean" {
    if (Test-Path .local) { Remove-Item -Recurse -Force .local }
    Write-Host "cleaned .local"
  }
}
