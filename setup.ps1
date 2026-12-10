# Singit one-time setup. Run from the Singit folder:  powershell -ExecutionPolicy Bypass -File .\setup.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot

function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }

Step 'Checking Python and Node'
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { throw 'Python is not installed. Install Python 3.11+ from https://www.python.org/downloads/ (tick "Add to PATH").' }
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'Node.js is not installed. Install it from https://nodejs.org/ (LTS).' }
python --version
node --version

$engine = Join-Path $root 'ai_engine'
$venvPy = Join-Path $engine 'venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) {
    Step 'Creating Python virtual environment'
    python -m venv (Join-Path $engine 'venv')
}

Step 'Installing Python packages (first time downloads ~1 GB, be patient)'
& $venvPy -m pip install --upgrade pip | Out-Null
& $venvPy -m pip install -r (Join-Path $engine 'requirements.txt')
if ($LASTEXITCODE -ne 0) { throw 'Python package install failed. Check your internet connection and run setup.ps1 again.' }

Step 'Downloading the voice-separation model (one time, ~80 MB)'
Push-Location $engine
& $venvPy -c "from demucs.pretrained import get_model; get_model('htdemucs'); print('model ready')"
Pop-Location
if ($LASTEXITCODE -ne 0) { throw 'Could not download the Demucs model. Check your internet connection and run setup.ps1 again.' }

Step 'Installing frontend packages'
Push-Location (Join-Path $root 'frontend')
npm install
$npmExit = $LASTEXITCODE
Pop-Location
if ($npmExit -ne 0) { throw 'npm install failed.' }

Write-Host "`nSetup complete! Start the app with:  .\start.ps1" -ForegroundColor Green
