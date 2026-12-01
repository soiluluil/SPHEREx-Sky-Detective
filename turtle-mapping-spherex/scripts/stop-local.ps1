param([int]$Port = 0)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$activePortFile = Join-Path $repoRoot 'work/local-api.port'
if ($Port -le 0) {
  if (Test-Path $activePortFile) { $Port = [int](Get-Content -LiteralPath $activePortFile -Raw) }
  else { $Port = 8000 }
}
$pidFile = Join-Path $repoRoot "work/local-api-$Port.pid"
if (-not (Test-Path $pidFile)) {
  if (Test-Path $activePortFile) { Remove-Item -LiteralPath $activePortFile -Force }
  Write-Output "No Turtle Mapping process started by this launcher is recorded on port $Port."
  exit 0
}
$apiProcessId = [int](Get-Content -LiteralPath $pidFile -Raw)
Stop-Process -Id $apiProcessId -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
if (Test-Path $activePortFile) { Remove-Item -LiteralPath $activePortFile -Force }
Write-Output "Turtle Mapping local API on port $Port stopped."
