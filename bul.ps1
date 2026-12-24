param(
    [string]$PythonExe = "python"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "[bul] lead_expander.py calistiriliyor..."
& $PythonExe lead_expander.py
if ($LASTEXITCODE -ne 0) {
    throw "lead_expander.py basarisiz oldu: $LASTEXITCODE"
}

Write-Host "[bul] tamamlandi. buyers.csv ve suppliers.csv guncellendi."