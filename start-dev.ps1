$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$backendDir = Join-Path $root 'backend'
$frontendDir = Join-Path $root 'frontend'
$targetDir = Join-Path $root 'test-target'
$python = Join-Path $backendDir '.venv\Scripts\python.exe'
$node = (Get-Command node -ErrorAction Stop).Source
$vite = Join-Path $root 'node_modules\vite\bin\vite.js'
$pidFile = Join-Path $root '.unishield-dev-processes.json'
$logsRoot = Join-Path $root '.dev-logs'
. (Join-Path $root 'process-registry.ps1')

function Test-PortInUse([int]$Port) {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $Port)
    try {
        $listener.Start()
        return $false
    } catch [System.Net.Sockets.SocketException] { return $true }
    finally { $listener.Stop() }
}

function Select-FreePort([int[]]$Candidates) {
    foreach ($candidate in $Candidates) { if (-not (Test-PortInUse $candidate)) { return $candidate } }
    throw "No available port among: $($Candidates -join ', ')."
}

function Select-EphemeralPort {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    try { $listener.Start(); return [int]$listener.LocalEndpoint.Port }
    finally { $listener.Stop() }
}

function Normalize-CommandLine([string]$CommandLine) {
    return [regex]::Replace($CommandLine.Trim(), '\s+', ' ').Trim('"')
}

function Test-RecordedProcess($Record, $Process) {
    $sameStart = $Process.StartTime.ToUniversalTime().Ticks -eq [long]$Record.StartTicks
    $sameExecutable = [string]::Equals($Process.Path,[string]$Record.Executable,[System.StringComparison]::OrdinalIgnoreCase)
    if (-not $sameStart -or -not $sameExecutable -or -not $Record.CommandLine) { return $false }
    try {
        $identity = Get-CimInstance Win32_Process -Filter "ProcessId=$($Process.Id)" -ErrorAction Stop
        return [string]::Equals((Normalize-CommandLine $identity.CommandLine),(Normalize-CommandLine ([string]$Record.CommandLine)),[System.StringComparison]::OrdinalIgnoreCase)
    } catch {
        throw "Could not verify the command line for recorded PID $($Process.Id); refusing to treat it as a UniShield process."
    }
}

function Get-TrackedChildren([int]$ParentId) {
    $children = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$ParentId" -ErrorAction Stop | Where-Object { $_.ExecutablePath -and [System.IO.Path]::GetFileName($_.ExecutablePath) -ne 'conhost.exe' })
    foreach ($child in $children) {
        $childProcess = Get-Process -Id ([int]$child.ProcessId) -ErrorAction Stop
        $childProcess.Refresh()
        [pscustomobject]@{ Id=$child.ProcessId; ParentId=$ParentId; StartTicks=$childProcess.StartTime.ToUniversalTime().Ticks; Executable=$child.ExecutablePath; CommandLine=$child.CommandLine }
    }
}

function Get-VerifiedRecordedChildren($Record) {
    $verified = [System.Collections.Generic.List[object]]::new()
    foreach ($childRecord in @($Record.Children)) {
        if (-not $childRecord) { continue }
        $childProcess = Get-Process -Id ([int]$childRecord.Id) -ErrorAction SilentlyContinue
        if (-not $childProcess) { continue }
        try { $childIdentity = Get-CimInstance Win32_Process -Filter "ProcessId=$($childRecord.Id)" -ErrorAction Stop }
        catch { throw "Could not verify recorded child PID $($childRecord.Id); refusing to start another stack." }
        $sameChild = ([int]$childIdentity.ParentProcessId -eq [int]$Record.Id) -and ($childProcess.StartTime.ToUniversalTime().Ticks -eq [long]$childRecord.StartTicks) -and [string]::Equals($childProcess.Path,[string]$childRecord.Executable,[System.StringComparison]::OrdinalIgnoreCase) -and [string]::Equals((Normalize-CommandLine $childIdentity.CommandLine),(Normalize-CommandLine ([string]$childRecord.CommandLine)),[System.StringComparison]::OrdinalIgnoreCase)
        if (-not $sameChild) { throw "Recorded child PID $($childRecord.Id) exists but cannot be verified; refusing to start another stack." }
        $verified.Add($childRecord)
    }
    return $verified
}

if (-not (Test-Path $python)) { throw "Backend virtual environment missing: $python. Create it and install backend/requirements-test.txt." }
if (-not (Test-Path $vite)) { throw 'Frontend dependencies are missing. Run npm install from the repository root.' }
if (Test-Path $pidFile) {
    try { $oldRecords = @(Read-ProcessRegistry $pidFile) }
    catch { throw "Could not safely read the process registry; it was left unchanged. $($_.Exception.Message)" }
    $invalidRecords = @($oldRecords | Where-Object { -not $_.RegistryValid })
    if ($invalidRecords.Count -gt 0) {
        Write-ProcessRegistry -Path $pidFile -Records $oldRecords
        throw 'The process registry contains malformed or incomplete entries. It was preserved and normalized for review; refusing to start another stack.'
    }
    $liveOwned = @()
    foreach ($record in $oldRecords) {
        try {
            $oldProcess = Get-Process -Id ([int]$record.Id) -ErrorAction Stop
            $oldProcess.Refresh()
            if (Test-RecordedProcess $record $oldProcess) { $liveOwned += $record }
            elseif ((Get-VerifiedRecordedChildren $record).Count -gt 0) { $liveOwned += $record }
            else { Write-Warning "PID $($record.Id) no longer matches the recorded UniShield process; it will not be stopped." }
        } catch {
            if (Get-Process -Id ([int]$record.Id) -ErrorAction SilentlyContinue) { throw "Could not safely classify recorded PID $($record.Id); refusing to start another stack." }
            if ((Get-VerifiedRecordedChildren $record).Count -gt 0) { $liveOwned += $record }
            else { Write-Host "Recorded PID $($record.Id) is no longer running." }
        }
    }
    if ($liveOwned.Count -gt 0) { throw 'A recorded UniShield process is still running. Stop it with .\stop-dev.ps1 before starting another stack.' }
    New-Item -ItemType Directory -Path $logsRoot -Force | Out-Null
    $staleRecord = Join-Path $logsRoot ("stale-process-record-{0}-{1}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss'),[guid]::NewGuid().ToString('N'))
    Move-Item -LiteralPath $pidFile -Destination $staleRecord
    Write-Host "Archived stale process record: $staleRecord"
}
$runLogDir = Join-Path $logsRoot ("run-{0}-{1}" -f (Get-Date -Format 'yyyyMMdd-HHmmss'),[guid]::NewGuid().ToString('N'))
$logDir = $runLogDir
$backendPort = Select-FreePort @(8000,18000,18001,18002)
$frontendPort = Select-FreePort @(5173,5174,5175,5176)
$fixtureHttpPort = Select-EphemeralPort
do { $fixtureHttpsPort = Select-EphemeralPort } while ($fixtureHttpsPort -eq $fixtureHttpPort)
$usedPorts = [System.Collections.Generic.HashSet[int]]::new()
foreach ($port in @($fixtureHttpPort,$fixtureHttpsPort)) { [void]$usedPorts.Add($port) }
$targetHttpPort = Select-EphemeralPort
while (-not $usedPorts.Add($targetHttpPort)) { $targetHttpPort = Select-EphemeralPort }
$targetHttpsPort = Select-EphemeralPort
while (-not $usedPorts.Add($targetHttpsPort)) { $targetHttpsPort = Select-EphemeralPort }
$targetControlPort = Select-EphemeralPort
while (-not $usedPorts.Add($targetControlPort)) { $targetControlPort = Select-EphemeralPort }

& $python -c 'import fastapi,httpx,pydantic,trustme,uvicorn' 2>$null
if ($LASTEXITCODE -ne 0) { throw 'Backend packages are incomplete. Run: backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-test.txt' }
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

$env:UNISHIELD_ENABLE_LOCAL_TESTS = '1'
$env:UNISHIELD_TEST_HTTP_PORT = [string]$fixtureHttpPort
$env:UNISHIELD_TEST_HTTPS_PORT = [string]$fixtureHttpsPort
$env:UNISHIELD_TEST_CERT_DIR = Join-Path $logDir 'fixture-certs'
$env:UNISHIELD_TEST_FIXTURE_TOKEN = ([guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N'))
$fixtureToken = $env:UNISHIELD_TEST_FIXTURE_TOKEN
$env:FRONTEND_ORIGIN = "http://127.0.0.1:$frontendPort"
$env:UNISHIELD_API_PORT = [string]$backendPort
$started = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
$targetCertDir = Join-Path $logDir 'test-target-certs'

function Start-TrackedProcess([string]$Name, [string]$FilePath, [string[]]$Arguments, [string]$WorkingDirectory) {
    $stdout = Join-Path $logDir "$Name.out.log"
    $stderr = Join-Path $logDir "$Name.err.log"
    $process = Start-Process -FilePath $FilePath -ArgumentList $Arguments -WorkingDirectory $WorkingDirectory -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    Add-Member -InputObject $process -NotePropertyName UniShieldCommandLine -NotePropertyValue ('"' + $FilePath + '" ' + ($Arguments -join ' ')) -Force
    Add-Member -InputObject $process -NotePropertyName UniShieldServiceName -NotePropertyValue $Name -Force
    $started.Add($process)
    return $process
}

try {
    $fixture = Start-TrackedProcess 'fixture' $python @('-m','app.local_test_server') $backendDir
    Remove-Item Env:UNISHIELD_TEST_FIXTURE_TOKEN
    $env:UNISHIELD_TARGET_HTTP_PORT = [string]$targetHttpPort
    $env:UNISHIELD_TARGET_HTTPS_PORT = [string]$targetHttpsPort
    $env:UNISHIELD_TARGET_CONTROL_PORT = [string]$targetControlPort
    $env:UNISHIELD_TARGET_CERT_DIR = $targetCertDir
    $env:UNISHIELD_TARGET_FIXTURE_TOKEN = ([guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N'))
    $targetToken = $env:UNISHIELD_TARGET_FIXTURE_TOKEN
    $testTarget = Start-TrackedProcess 'test-target' $python @('server.py') $targetDir
    $targetReadyDeadline = (Get-Date).AddSeconds(15)
    do {
        $targetReady = $false
        try {
            $targetHealth = Invoke-RestMethod -Uri "http://127.0.0.1:$targetControlPort/health" -TimeoutSec 2
            $targetReady = $targetHealth.status -eq 'ok' -and (Test-PortInUse $targetHttpPort) -and (Test-PortInUse $targetHttpsPort) -and (Test-Path (Join-Path $targetCertDir 'ca.pem'))
        } catch { Start-Sleep -Milliseconds 250 }
        if ($started | Where-Object { $_.HasExited }) { throw 'A fixture service exited during startup. Inspect .dev-logs for its error output.' }
    } until ($targetReady -or (Get-Date) -gt $targetReadyDeadline)
    if (-not $targetReady) { throw 'Dedicated test website did not become ready in 15 seconds. Inspect .dev-logs.' }

    Remove-Item Env:UNISHIELD_TARGET_FIXTURE_TOKEN
    $env:UNISHIELD_ENABLE_LOCAL_TESTS = '1'
    $env:UNISHIELD_ENABLE_TEST_TARGET = '1'
    $env:UNISHIELD_TEST_HTTP_PORT = [string]$fixtureHttpPort
    $env:UNISHIELD_TEST_HTTPS_PORT = [string]$fixtureHttpsPort
    $env:UNISHIELD_TEST_CERT_DIR = Join-Path $logDir 'fixture-certs'
    $env:UNISHIELD_TEST_FIXTURE_TOKEN = $fixtureToken
    $env:UNISHIELD_TARGET_HTTP_PORT = [string]$targetHttpPort
    $env:UNISHIELD_TARGET_HTTPS_PORT = [string]$targetHttpsPort
    $env:UNISHIELD_TARGET_CONTROL_PORT = [string]$targetControlPort
    $env:UNISHIELD_TARGET_FIXTURE_TOKEN = $targetToken
    $env:UNISHIELD_TARGET_CA_FILE = Join-Path $targetCertDir 'ca.pem'
    $backend = Start-TrackedProcess 'backend' $python @('-m','uvicorn','app.main:app','--host','127.0.0.1','--port',[string]$backendPort) $backendDir
    Remove-Item Env:UNISHIELD_TEST_FIXTURE_TOKEN,Env:UNISHIELD_TARGET_FIXTURE_TOKEN
    Remove-Item Env:UNISHIELD_ENABLE_LOCAL_TESTS,Env:UNISHIELD_ENABLE_TEST_TARGET,Env:UNISHIELD_TEST_HTTP_PORT,Env:UNISHIELD_TEST_HTTPS_PORT,Env:UNISHIELD_TEST_CERT_DIR,Env:UNISHIELD_TARGET_HTTP_PORT,Env:UNISHIELD_TARGET_HTTPS_PORT,Env:UNISHIELD_TARGET_CONTROL_PORT,Env:UNISHIELD_TARGET_CA_FILE
    $previousApiUrl = $env:VITE_API_URL
    $previousLocalTestMode = $env:VITE_UNISHIELD_LOCAL_TEST_MODE
    $previousTestTargetHttp = $env:VITE_UNISHIELD_TEST_TARGET_HTTP_URL
    $previousTestTargetHttps = $env:VITE_UNISHIELD_TEST_TARGET_HTTPS_URL
    $previousTestTargetControl = $env:VITE_UNISHIELD_TEST_TARGET_CONTROL_URL
    $env:VITE_API_URL = "http://127.0.0.1:$backendPort"
    $env:VITE_UNISHIELD_LOCAL_TEST_MODE = 'true'
    $env:VITE_UNISHIELD_TEST_TARGET_HTTP_URL = "http://127.0.0.1:$targetHttpPort/"
    $env:VITE_UNISHIELD_TEST_TARGET_HTTPS_URL = "https://127.0.0.1:$targetHttpsPort/"
    $env:VITE_UNISHIELD_TEST_TARGET_CONTROL_URL = "http://127.0.0.1:$targetControlPort/"
    $frontend = Start-TrackedProcess 'frontend' $node @($vite,'--host','127.0.0.1','--port',[string]$frontendPort,'--strictPort') $frontendDir
    if ($null -eq $previousApiUrl) { Remove-Item Env:VITE_API_URL -ErrorAction SilentlyContinue } else { $env:VITE_API_URL = $previousApiUrl }
    if ($null -eq $previousLocalTestMode) { Remove-Item Env:VITE_UNISHIELD_LOCAL_TEST_MODE -ErrorAction SilentlyContinue } else { $env:VITE_UNISHIELD_LOCAL_TEST_MODE = $previousLocalTestMode }
    if ($null -eq $previousTestTargetHttp) { Remove-Item Env:VITE_UNISHIELD_TEST_TARGET_HTTP_URL -ErrorAction SilentlyContinue } else { $env:VITE_UNISHIELD_TEST_TARGET_HTTP_URL = $previousTestTargetHttp }
    if ($null -eq $previousTestTargetHttps) { Remove-Item Env:VITE_UNISHIELD_TEST_TARGET_HTTPS_URL -ErrorAction SilentlyContinue } else { $env:VITE_UNISHIELD_TEST_TARGET_HTTPS_URL = $previousTestTargetHttps }
    if ($null -eq $previousTestTargetControl) { Remove-Item Env:VITE_UNISHIELD_TEST_TARGET_CONTROL_URL -ErrorAction SilentlyContinue } else { $env:VITE_UNISHIELD_TEST_TARGET_CONTROL_URL = $previousTestTargetControl }

    $deadline = (Get-Date).AddSeconds(20)
    do {
        $ready = $false
        try {
            $health = Invoke-RestMethod -Uri "http://127.0.0.1:$backendPort/health" -TimeoutSec 2
            $targetHealth = Invoke-RestMethod -Uri "http://127.0.0.1:$targetControlPort/health" -TimeoutSec 2
            $ready = $health.status -eq 'ok' -and $targetHealth.status -eq 'ok' -and (Test-PortInUse $fixtureHttpPort) -and (Test-PortInUse $fixtureHttpsPort) -and (Test-PortInUse $targetHttpPort) -and (Test-PortInUse $targetHttpsPort) -and (Test-PortInUse $frontendPort)
        } catch { Start-Sleep -Milliseconds 400 }
        if ($started | Where-Object { $_.HasExited }) { throw 'A development service exited during startup. Inspect .dev-logs for its error output.' }
    } until ($ready -or (Get-Date) -gt $deadline)
    if (-not $ready) { throw 'Services did not become ready in 20 seconds. Inspect .dev-logs.' }

    $records = foreach ($process in $started) {
        $process.Refresh()
        [pscustomobject]@{ Id=$process.Id; StartTicks=$process.StartTime.ToUniversalTime().Ticks; Executable=$process.Path; CommandLine=$process.UniShieldCommandLine; Children=@(Get-TrackedChildren $process.Id); LogDir=$logDir; FixtureCertDir=(Join-Path $logDir 'fixture-certs'); TargetCertDir=$targetCertDir }
    }
    Write-ProcessRegistry -Path $pidFile -Records @($records)
    Write-Host 'UniShield AI development services are ready.' -ForegroundColor Green
    Write-Host "Frontend: http://127.0.0.1:$frontendPort"
    Write-Host "Backend:  http://127.0.0.1:$backendPort  (health and /docs)"
    Write-Host "Fixture:  HTTP 127.0.0.1:$fixtureHttpPort | HTTPS 127.0.0.1:$fixtureHttpsPort"
    Write-Host "Test Lab dashboard: http://127.0.0.1:$targetControlPort/"
    Write-Host "Test Lab target: HTTP http://127.0.0.1:$targetHttpPort/ | HTTPS https://127.0.0.1:$targetHttpsPort/"
    Write-Host 'Local test mode is enabled only on this loopback backend.'
    Write-Host "Logs:     $logDir"
    Write-Host 'Stop services with: .\stop-dev.ps1'
} catch {
    foreach ($process in $started) {
        try {
            $liveProcess = Get-Process -Id $process.Id -ErrorAction SilentlyContinue
            if (-not $liveProcess) { continue }
            $liveProcess.Refresh()
            $rootRecord=[pscustomobject]@{Id=$process.Id;StartTicks=$process.StartTime.ToUniversalTime().Ticks;Executable=$process.Path;CommandLine=$process.UniShieldCommandLine}
            if (-not (Test-RecordedProcess $rootRecord $liveProcess)) { throw 'Root process identity no longer matches the process started by this script.' }

            $verifiedChildren=[System.Collections.Generic.List[System.Diagnostics.Process]]::new()
            $childrenValid=$true
            foreach ($child in @(Get-TrackedChildren $process.Id)) {
                $childProcess=Get-Process -Id ([int]$child.Id) -ErrorAction Stop
                $childProcess.Refresh()
                $childIdentity=Get-CimInstance Win32_Process -Filter "ProcessId=$($child.Id)" -ErrorAction Stop
                $sameChild=([int]$childIdentity.ParentProcessId -eq [int]$process.Id) -and ($childProcess.StartTime.ToUniversalTime().Ticks -eq [long]$child.StartTicks) -and [string]::Equals($childProcess.Path,[string]$child.Executable,[System.StringComparison]::OrdinalIgnoreCase) -and (-not [string]::IsNullOrWhiteSpace([string]$child.CommandLine)) -and [string]::Equals((Normalize-CommandLine $childIdentity.CommandLine),(Normalize-CommandLine ([string]$child.CommandLine)),[System.StringComparison]::OrdinalIgnoreCase)
                if (-not $sameChild) { $childrenValid=$false; break }
                $verifiedChildren.Add($childProcess)
            }
            if (-not $childrenValid) { throw 'A direct child process could not be fully verified; the process group was left running.' }
            foreach ($childProcess in $verifiedChildren) { Stop-Process -InputObject $childProcess -Force }
            Stop-Process -InputObject $liveProcess -Force
        } catch { Write-Warning "Could not safely clean up startup process $($process.Id); it was left for manual review. $($_.Exception.Message)" }
    }
    throw
}
