param(
    [ValidateRange(1, 65535)]
    [int]$Port = 8000
)
$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $PSScriptRoot
$pythonPath = Join-Path $projectDir '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
    [Console]::Error.WriteLine('Ambiente .venv mancante. Dalla radice: uv sync --locked --no-dev --no-editable')
    exit 2
}
& $pythonPath (Join-Path $PSScriptRoot 'check_install.py') --project-dir $projectDir
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Aprire http://127.0.0.1:$Port/ - Ctrl+C per arrestare il server. Salvare prima di uscire."
& $pythonPath -m economic_sim.cli serve --project-dir $projectDir --port $Port
exit $LASTEXITCODE
