$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$python = ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { throw "Rode scripts\instalar.ps1 primeiro." }

& $python -m src.bot @args
