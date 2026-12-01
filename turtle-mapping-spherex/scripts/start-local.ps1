param([int]$Port = 0)

$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path -Parent $PSScriptRoot
$apiDirectory = Join-Path $repoRoot 'apps/api'
$runtimePython = Join-Path $repoRoot 'work/venv312/Scripts/python.exe'
$fallbackPython = Join-Path $apiDirectory '.venv/Scripts/python.exe'
$envFile = Join-Path $repoRoot '.env'
$runtimeDirectory = Join-Path $repoRoot 'work'
$activePortFile = Join-Path $runtimeDirectory 'local-api.port'

if (Test-Path $envFile) {
  foreach ($line in Get-Content -LiteralPath $envFile) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
      $name = $matches[1]
      $value = $matches[2]
      if ($value.Length -ge 2 -and (($value.StartsWith('"') -and $value.EndsWith('"')) -or ($value.StartsWith("'") -and $value.EndsWith("'")))) {
        $value = $value.Substring(1, $value.Length - 2)
      }
      Set-Item -Path "Env:$name" -Value $value
    }
  }
}

if ($Port -le 0) { $Port = 8000 }

if (-not (Test-Path $runtimePython) -and (Test-Path $fallbackPython)) { $runtimePython = $fallbackPython }
if (-not (Test-Path $runtimePython)) {
  $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
  if (-not $pythonCommand) { throw 'Python was not found. Install the project dependencies first.' }
  $runtimePython = $pythonCommand.Source
}

$lastDetails = ''
for ($candidatePort = $Port; $candidatePort -lt ($Port + 20); $candidatePort++) {
  $healthUrl = "http://127.0.0.1:$candidatePort/api/v1/health"
  $pidFile = Join-Path $runtimeDirectory "local-api-$candidatePort.pid"
  $stdoutFile = Join-Path $runtimeDirectory "local-api-$candidatePort.stdout.log"
  $stderrFile = Join-Path $runtimeDirectory "local-api-$candidatePort.stderr.log"

  try {
    $health = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
    Set-Content -LiteralPath $activePortFile -Value $candidatePort -NoNewline
    Write-Output "Turtle Mapping is already running at http://localhost:$candidatePort (health: $($health.status))."
    exit 0
  } catch { }

  $listener = Get-NetTCPConnection -State Listen -LocalPort $candidatePort -ErrorAction SilentlyContinue | Select-Object -First 1
  if ($listener) {
    Write-Output "Port $candidatePort is in use and is not serving Turtle Mapping; trying port $($candidatePort + 1)."
    continue
  }

  $process = Start-Process -FilePath $runtimePython `
    -ArgumentList @('-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', "$candidatePort") `
    -WorkingDirectory $apiDirectory -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput $stdoutFile -RedirectStandardError $stderrFile
  Set-Content -LiteralPath $pidFile -Value $process.Id -NoNewline

  for ($attempt = 0; $attempt -lt 30; $attempt++) {
    Start-Sleep -Seconds 1
    try {
      $health = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 2
      Set-Content -LiteralPath $activePortFile -Value $candidatePort -NoNewline
      Write-Output "Turtle Mapping is ready at http://localhost:$candidatePort (health: $($health.status))."
      exit 0
    } catch { }
    if ($process.HasExited) { break }
  }

  if (-not $process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
  Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
  $lastDetails = if (Test-Path $stderrFile) { (Get-Content -LiteralPath $stderrFile -Tail 12) -join "`n" } else { 'No startup log was written.' }
  if ($lastDetails -match '10048|address already in use|Only one usage of each socket address') {
    Write-Output "Port $candidatePort became occupied during startup; trying port $($candidatePort + 1)."
    continue
  }
  throw "Turtle Mapping did not start on port $candidatePort. $lastDetails"
}

throw "Could not start Turtle Mapping on ports $Port through $($Port + 19). $lastDetails"
