# Start Singit: the analysis engine (port 8000) and the web app (port 8080), then open the browser.
# Run from the Singit folder:  powershell -ExecutionPolicy Bypass -File .\start.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$engine = Join-Path $root 'ai_engine'
$frontend = Join-Path $root 'frontend'
$venvPy = Join-Path $engine 'venv\Scripts\python.exe'

if (-not (Test-Path $venvPy) -or -not (Test-Path (Join-Path $frontend 'node_modules'))) {
    Write-Host 'Singit is not set up yet. Running setup first...' -ForegroundColor Yellow
    & (Join-Path $root 'setup.ps1')
}

Write-Host 'Starting the Singit engine...' -ForegroundColor Cyan
$engineProc = Start-Process -FilePath $venvPy -ArgumentList 'main.py' -WorkingDirectory $engine -PassThru -WindowStyle Minimized

Write-Host 'Starting the web app...' -ForegroundColor Cyan
$webProc = Start-Process -FilePath 'cmd.exe' -ArgumentList '/c', 'npm run dev' -WorkingDirectory $frontend -PassThru -WindowStyle Minimized

# Wait until the engine answers
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Milliseconds 500
    try { Invoke-RestMethod 'http://127.0.0.1:8000/api/health' -TimeoutSec 2 | Out-Null; $ok = $true; break } catch { }
    if ($engineProc.HasExited) { break }
}
if (-not $ok) {
    Write-Host 'The engine did not start. Try running setup.ps1 again.' -ForegroundColor Red
    if (-not $webProc.HasExited) { Stop-Process -Id $webProc.Id -Force -ErrorAction SilentlyContinue }
    exit 1
}

Start-Sleep -Seconds 2
Start-Process 'http://localhost:8080'
Write-Host "`nSingit is running at http://localhost:8080" -ForegroundColor Green
Write-Host 'Press Enter here to stop it.'
[void][Console]::ReadLine()

Write-Host 'Stopping...'
Stop-Process -Id $engineProc.Id -Force -ErrorAction SilentlyContinue
# npm runs vite as a child of cmd; stop the whole tree
& taskkill /PID $webProc.Id /T /F | Out-Null
