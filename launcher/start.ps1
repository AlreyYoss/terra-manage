<#
Terraform Generator - local launcher (Windows).

Responsibilities (decisions D14, D20, D21):
  * check installed runtimes (Python 3.11+, Node 20 LTS) - never auto-install
  * generate a per-session bearer token and hand it to the backend
  * bind the backend to loopback (127.0.0.1) with preferred port 8765
  * start the frontend (5173) when Node is available
  * open the browser, then shut everything down cleanly

Modes:
  -DryRun      check prerequisites + print the plan, do not start anything
  -SmokeTest   start only the backend, wait for /api/health, then stop
  -NoBrowser   do not open a browser window
#>
param(
    [switch]$DryRun,
    [switch]$SmokeTest,
    [switch]$NoBrowser,
    [int]$BackendPort = 8765,
    [int]$FrontendPort = 5173
)

# Native commands (python/node/taskkill) write to stderr; with "Stop" those
# become terminating errors in Windows PowerShell. Use "Continue" and check
# exit codes explicitly instead.
$ErrorActionPreference = "Continue"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$FrontendDir = Join-Path $RepoRoot "frontend"

function Write-Step([string]$Message) { Write-Host "[tfgen] $Message" -ForegroundColor Cyan }
function Write-Warn([string]$Message) { Write-Host "[tfgen] WARNING: $Message" -ForegroundColor Yellow }
function Fail([string]$Message) {
    Write-Host "[tfgen] ERROR: $Message" -ForegroundColor Red
    exit 1
}

function Test-PortFree([int]$Port) {
    $listener = $null
    try {
        $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $Port)
        $listener.Start()
        return $true
    }
    catch { return $false }
    finally { if ($listener) { try { $listener.Stop() } catch { } } }
}

function Resolve-Port([int]$Preferred) {
    for ($p = $Preferred; $p -lt ($Preferred + 20); $p++) {
        if (Test-PortFree $p) { return $p }
    }
    throw "No free loopback port found near $Preferred."
}

function New-SessionToken {
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $bytes = New-Object byte[] 32
    $rng.GetBytes($bytes)
    $rng.Dispose()
    return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

function Wait-Http([string]$Url, [int]$TimeoutSec = 30) {
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) { return $true }
        }
        catch { }
        Start-Sleep -Milliseconds 500
    }
    return $false
}

function Stop-Tree($Process) {
    if ($null -ne $Process -and -not $Process.HasExited) {
        & taskkill /PID $Process.Id /T /F 2>$null | Out-Null
    }
}

# --- Python -----------------------------------------------------------------
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Fail "Python was not found on PATH. Install Python 3.11+ and retry (the launcher does not install software)."
}
$python = $pythonCmd.Source
$pythonVersion = & $python -c "import sys; print('%d.%d.%d' % sys.version_info[:3])" 2>$null
if ($LASTEXITCODE -ne 0 -or -not $pythonVersion) {
    Fail "Could not determine the Python version for $python."
}
$parts = $pythonVersion.Split('.')
if ([int]$parts[0] -lt 3 -or ([int]$parts[0] -eq 3 -and [int]$parts[1] -lt 11)) {
    Fail "Python $pythonVersion found, but 3.11+ is required."
}

& $python -c "import fastapi, uvicorn" 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Fail "Backend dependencies are missing. Run: python -m pip install -r backend\requirements.txt"
}

# --- Node (optional for now) ------------------------------------------------
$nodeAvailable = $false
$nodeVersion = $null
$nodeExe = $null
foreach ($candidate in @((Join-Path $RepoRoot ".tools\node\node.exe"), (Join-Path $env:LOCALAPPDATA "tfgen-tools\node\node.exe"))) {
    if (Test-Path $candidate) { $nodeExe = $candidate; break }
}
if (-not $nodeExe) {
    $nodeCmd = Get-Command node -ErrorAction SilentlyContinue
    if ($nodeCmd) { $nodeExe = $nodeCmd.Source }
}
if ($nodeExe) {
    $env:PATH = "$(Split-Path -Parent $nodeExe);$env:PATH"
    $nodeVersion = (& node --version 2>$null)
    if ($nodeVersion) {
        $nodeVersion = $nodeVersion.Trim()
        $major = [int](($nodeVersion.TrimStart('v').Split('.'))[0])
        if ($major -ge 20) { $nodeAvailable = $true }
        else { Write-Warn "Node $nodeVersion found, but 20 LTS+ is required for the frontend." }
    }
}
else {
    Write-Warn "Node.js not found. The frontend will not start; the backend will still run."
}

# --- Ports + token ----------------------------------------------------------
$resolvedBackendPort = Resolve-Port $BackendPort
$resolvedFrontendPort = $null
if ($nodeAvailable -and (Test-Path $FrontendDir)) {
    $resolvedFrontendPort = Resolve-Port $FrontendPort
}
$token = New-SessionToken

$backendUrl = "http://127.0.0.1:$resolvedBackendPort"
$frontendUrl = if ($resolvedFrontendPort) { "http://127.0.0.1:$resolvedFrontendPort" } else { $null }

Write-Step "Repository: $RepoRoot"
Write-Step "Python:     $pythonVersion"
if ($nodeAvailable) { Write-Step "Node:       $nodeVersion" } else { Write-Step "Node:       unavailable (frontend disabled)" }
Write-Step "Backend:    $backendUrl"
if ($frontendUrl) { Write-Step "Frontend:   $frontendUrl" }
Write-Step "Session token: $token"

if ($DryRun) {
    Write-Step "Dry run complete. Nothing was started."
    exit 0
}

$backend = $null
$frontend = $null
$exitCode = 0
try {
    Write-Step "Starting backend..."
    $env:TFGEN_SESSION_TOKEN = $token
    # Dev launcher: expose Swagger /docs for manual API inspection.
    # Packaged/production mode should leave TFGEN_ENABLE_DOCS unset (disabled).
    $env:TFGEN_ENABLE_DOCS = "1"
    $backend = Start-Process -FilePath $python `
        -ArgumentList @("-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$resolvedBackendPort") `
        -WorkingDirectory $BackendDir -PassThru -NoNewWindow

    if (-not (Wait-Http "$backendUrl/api/health" 45)) {
        throw "Backend did not become healthy at $backendUrl/api/health."
    }
    Write-Step "Backend is healthy."

    if ($SmokeTest) {
        Write-Step "Smoke test passed."
    }
    else {
        if ($nodeAvailable -and $resolvedFrontendPort -and (Test-Path (Join-Path $FrontendDir "package.json"))) {
            Write-Step "Starting frontend..."
            $env:VITE_SESSION_TOKEN = $token
            # Use empty VITE_API_BASE so the frontend uses relative URLs (/api/...)
            # and Vite's dev-server proxy (configured in vite.config.ts) forwards
            # them to the backend. This avoids cross-origin requests that can be
            # blocked by corporate proxies or CORS preflight failures.
            $env:VITE_API_BASE = ""
            $frontend = Start-Process -FilePath "npm.cmd" `
                -ArgumentList @("run", "dev", "--", "--host", "127.0.0.1", "--port", "$resolvedFrontendPort") `
                -WorkingDirectory $FrontendDir -PassThru -NoNewWindow

            if (-not (Wait-Http $frontendUrl 60)) {
                Write-Warn "Frontend did not respond at $frontendUrl yet; check its console output."
            }
        }
        elseif (-not $nodeAvailable) {
            Write-Warn "Frontend skipped (Node 20 LTS not installed). The API is available at $backendUrl."
        }

        if (-not $NoBrowser) {
            $openUrl = if ($frontendUrl) { $frontendUrl } else { "$backendUrl/docs" }
            Write-Step "Opening $openUrl"
            Start-Process $openUrl | Out-Null
        }

        Write-Step "Ready. Press Ctrl+C to stop."
        if ($backend) { Wait-Process -Id $backend.Id }
    }
}
catch {
    Write-Host "[tfgen] ERROR: $($_.Exception.Message)" -ForegroundColor Red
    $exitCode = 1
}
finally {
    Write-Step "Shutting down..."
    Stop-Tree $frontend
    Stop-Tree $backend
    Write-Step "Stopped."
}

exit $exitCode