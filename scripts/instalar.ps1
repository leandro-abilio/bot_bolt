$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$python = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
if (-not (Test-Path $python)) {
    $python = (Get-Command python -ErrorAction SilentlyContinue).Source
}
if (-not $python) {
    throw "Python nao encontrado. Instale o Python 3.13 em python.org."
}

& $python -m venv .venv
& ".venv\Scripts\python.exe" -m pip install --upgrade pip
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt
& ".venv\Scripts\python.exe" -m playwright install chromium

Write-Host ""
Write-Host "Instalacao concluida." -ForegroundColor Green
Write-Host "Agora edite config.yaml e .env antes de rodar." -ForegroundColor Yellow
