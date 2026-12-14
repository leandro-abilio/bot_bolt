$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$pythonw = Join-Path $raiz ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pythonw)) { throw "Rode scripts\instalar.ps1 primeiro." }

Start-Process -FilePath $pythonw -ArgumentList "-m", "src.gui" -WorkingDirectory $raiz
