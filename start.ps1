$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.env')) { Copy-Item -LiteralPath '.env.example' -Destination '.env' }
if (-not (Test-Path -LiteralPath '.venv/Scripts/python.exe')) {
    uv venv --python 3.13
    if ($LASTEXITCODE) { throw 'Python environment creation failed.' }
    uv pip install -r requirements.txt
    if ($LASTEXITCODE) { throw 'Dependency installation failed.' }
}
& .venv/Scripts/python.exe app.py
