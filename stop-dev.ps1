$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$pidFile = Join-Path $root '.unishield-dev-processes.json'
$registryModule = Join-Path $root 'process-registry.ps1'
. $registryModule
if (-not (Test-Path $pidFile)) { Write-Host 'No UniShield development process record found.'; exit 0 }

try { $records = @(Read-ProcessRegistry $pidFile) }
catch { Write-Warning "Could not safely read the process registry; no process was stopped and the file was left unchanged. $($_.Exception.Message)"; exit 1 }
$invalidRecords = @($records | Where-Object { -not $_.RegistryValid })
if ($invalidRecords.Count -gt 0) {
    foreach ($record in $invalidRecords) { Write-Warning "Registry entry PID $($record.Id) is incomplete or malformed: $(@($record.RegistryIssues) -join '; ')" }
    try { Write-ProcessRegistry -Path $pidFile -Records $records }
    catch { Write-Warning 'Could not normalize the registry. The original file remains in place; no process was stopped.' }
    Write-Warning 'No process was stopped because ownership cannot be fully verified for every registry entry.'
    exit 1
}
$stopped = 0
$remaining = [System.Collections.Generic.List[object]]::new()

function Normalize-CommandLine([string]$CommandLine) {
    return [regex]::Replace($CommandLine.Trim(), '\s+', ' ').Trim('"')
}

foreach ($record in $records) {
    try {
        $process = Get-Process -Id ([int]$record.Id) -ErrorAction Stop
        $process.Refresh()
        $sameStart = $process.StartTime.ToUniversalTime().Ticks -eq [long]$record.StartTicks
        $sameExecutable = [string]::Equals($process.Path,[string]$record.Executable,[System.StringComparison]::OrdinalIgnoreCase)
        $identity = Get-CimInstance Win32_Process -Filter "ProcessId=$($process.Id)" -ErrorAction Stop
        $sameCommandLine = $record.CommandLine -and [string]::Equals((Normalize-CommandLine $identity.CommandLine),(Normalize-CommandLine ([string]$record.CommandLine)),[System.StringComparison]::OrdinalIgnoreCase)
        if ($sameStart -and $sameExecutable -and $sameCommandLine) {
            $verifiedChildren = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
            $childrenValid = $true
            foreach ($childRecord in @($record.Children)) {
                if (-not $childRecord -or $childRecord -is [string] -or -not $childRecord.Id -or -not $childRecord.StartTicks -or -not $childRecord.Executable -or -not $childRecord.CommandLine) { $childrenValid = $false; break }
                try {
                    $childProcess = Get-Process -Id ([int]$childRecord.Id) -ErrorAction Stop
                    $childProcess.Refresh()
                    $childIdentity = Get-CimInstance Win32_Process -Filter "ProcessId=$($childProcess.Id)" -ErrorAction Stop
                    $childValid = ([int]$childIdentity.ParentProcessId -eq [int]$process.Id) -and ($childProcess.StartTime.ToUniversalTime().Ticks -eq [long]$childRecord.StartTicks) -and [string]::Equals($childProcess.Path,[string]$childRecord.Executable,[System.StringComparison]::OrdinalIgnoreCase) -and [string]::Equals((Normalize-CommandLine $childIdentity.CommandLine),(Normalize-CommandLine ([string]$childRecord.CommandLine)),[System.StringComparison]::OrdinalIgnoreCase)
                    if (-not $childValid) { $childrenValid = $false; break }
                    $verifiedChildren.Add($childProcess)
                } catch {
                    if (Get-Process -Id ([int]$childRecord.Id) -ErrorAction SilentlyContinue) { $childrenValid = $false; break }
                }
            }
            if ($childrenValid) {
                foreach ($childProcess in $verifiedChildren) { Stop-Process -Id $childProcess.Id -Force }
                Stop-Process -Id $process.Id -Force
                $stopped++
            } else {
                Write-Warning "Skipped PID $($record.Id): a recorded child process could not be verified."
                $remaining.Add($record)
            }
        } else { Write-Warning "Skipped PID $($record.Id): it no longer matches the process started by UniShield."; $remaining.Add($record) }
    } catch {
        if (Get-Process -Id ([int]$record.Id) -ErrorAction SilentlyContinue) {
            Write-Warning "Could not validate PID $($record.Id); retained its record and did not stop it."
            $remaining.Add($record)
        } else {
            $orphanChildren = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
            $childrenValid = $true
            foreach ($childRecord in @($record.Children)) {
                if (-not $childRecord -or $childRecord -is [string] -or -not $childRecord.Id -or -not $childRecord.StartTicks -or -not $childRecord.Executable -or -not $childRecord.CommandLine) { $childrenValid = $false; break }
                $childProcess = Get-Process -Id ([int]$childRecord.Id) -ErrorAction SilentlyContinue
                if (-not $childProcess) { continue }
                try {
                    $childIdentity = Get-CimInstance Win32_Process -Filter "ProcessId=$($childRecord.Id)" -ErrorAction Stop
                    $childProcess.Refresh()
                    $childValid = ([int]$childIdentity.ParentProcessId -eq [int]$record.Id) -and ($childProcess.StartTime.ToUniversalTime().Ticks -eq [long]$childRecord.StartTicks) -and [string]::Equals($childProcess.Path,[string]$childRecord.Executable,[System.StringComparison]::OrdinalIgnoreCase) -and [string]::Equals((Normalize-CommandLine $childIdentity.CommandLine),(Normalize-CommandLine ([string]$childRecord.CommandLine)),[System.StringComparison]::OrdinalIgnoreCase)
                    if (-not $childValid) { $childrenValid = $false; break }
                    $orphanChildren.Add($childProcess)
                } catch { $childrenValid = $false; break }
            }
            if ($childrenValid) {
                foreach ($childProcess in $orphanChildren) { Stop-Process -Id $childProcess.Id -Force }
                Write-Host "Process $($record.Id) is already stopped; verified UniShield child processes were stopped."
            } else {
                Write-Warning "Could not safely verify remaining children of PID $($record.Id); retained its record and left them running."
                $remaining.Add($record)
            }
        }
    }
}
if ($remaining.Count -gt 0) {
    $remainingIds=[System.Collections.Generic.HashSet[long]]::new()
    foreach ($record in $remaining) { [void]$remainingIds.Add([long]$record.Id) }
    $completed=@($records | Where-Object { -not $remainingIds.Contains([long]$_.Id) })
    if ($completed.Count -gt 0) {
        $logsDir=Join-Path $root '.dev-logs'
        New-Item -ItemType Directory -Path $logsDir -Force | Out-Null
        $completedArchive=Join-Path $logsDir ("stopped-process-record-{0}-{1}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss'),[guid]::NewGuid().ToString('N'))
        Write-ProcessRegistry -Path $completedArchive -Records $completed
    }
    Write-ProcessRegistry -Path $pidFile -Records $remaining.ToArray()
    Write-Warning 'Some processes were not validated. Their records were retained for review.'
    Write-Host "Stopped $stopped UniShield development process(es)."
    exit 1
}
$logsDir = Join-Path $root '.dev-logs'
New-Item -ItemType Directory -Path $logsDir -Force | Out-Null
$archive = Join-Path $logsDir ("stopped-process-record-{0}-{1}.json" -f (Get-Date -Format 'yyyyMMdd-HHmmss'),[guid]::NewGuid().ToString('N'))
Move-Item -LiteralPath $pidFile -Destination $archive
Write-Host "Verified process registry archived: $archive"
$logsRoot = [System.IO.Path]::GetFullPath($logsDir).TrimEnd('\') + '\'
foreach ($record in $records) {
    $certDirs = @()
    if ($record.FixtureCertDir) { $certDirs += [string]$record.FixtureCertDir }
    elseif ($record.Id -eq $records[0].Id) { $certDirs += (Join-Path $root '.dev-logs\fixture-certs') }
    if ($record.TargetCertDir) { $certDirs += [string]$record.TargetCertDir }
    foreach ($recordCertDir in $certDirs) {
        $certDir = [System.IO.Path]::GetFullPath($recordCertDir)
        $certName = [System.IO.Path]::GetFileName($certDir)
        if (-not $certDir.StartsWith($logsRoot,[System.StringComparison]::OrdinalIgnoreCase) -or $certName -notin @('fixture-certs','test-target-certs')) {
            Write-Warning "Skipped certificate cleanup outside the recorded UniShield log directory: $certDir"
            continue
        }
        foreach ($name in @('cert.pem','key.pem','ca.pem')) {
            $certPath = Join-Path $certDir $name
            if (Test-Path -LiteralPath $certPath) { Remove-Item -LiteralPath $certPath -Force }
        }
        if (Test-Path -LiteralPath $certDir) {
            if (-not (Get-ChildItem -LiteralPath $certDir -Force)) { Remove-Item -LiteralPath $certDir -Force }
        }
    }
}
Write-Host "Stopped $stopped UniShield development process(es)."
