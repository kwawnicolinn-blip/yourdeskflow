$folder = Split-Path $PSScriptRoot -Parent
$pidFile = Join-Path $folder 'demo.pid'
if (-not (Test-Path $pidFile)) { Write-Host 'The demo does not appear to be running.'; exit }
$demoPid = 0
if (-not [int]::TryParse((Get-Content $pidFile -Raw).Trim(), [ref]$demoPid)) { Write-Host 'Could not identify the demo process.'; exit }
$process = Get-CimInstance Win32_Process -Filter "ProcessId=$demoPid" -ErrorAction SilentlyContinue
$server = Join-Path $PSScriptRoot 'server.py'
if ($process -and $process.CommandLine -and $process.CommandLine.Contains($server)) {
  Stop-Process -Id $demoPid
  Remove-Item $pidFile -Force
  Write-Host 'The local demo has stopped.'
} else { Write-Host 'No matching demo process is running.' }
