$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
. (Join-Path $root 'process-registry.ps1')

function Assert-True([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw "ASSERTION FAILED: $Message" }
}

$validBase = [pscustomobject]@{
    Id=12345; StartTicks=639000000000000000; Executable='C:\UniShield\python.exe'; CommandLine='python -m uvicorn app.main:app'
    LogDir='C:\UniShield\.dev-logs\run-test'; FixtureCertDir='C:\UniShield\.dev-logs\run-test\fixture-certs'; TargetCertDir='C:\UniShield\.dev-logs\run-test\test-target-certs'
}

# Missing and null children must yield a consistent array schema but remain
# invalid so neither script can infer that no child processes exist.
$missing = ConvertTo-ProcessRegistryRecord $validBase
Assert-True ($missing.Children -is [array]) 'Missing Children normalizes to an array.'
Assert-True ($missing.Children.Count -eq 0) 'Missing Children normalizes to an empty array.'
Assert-True (-not $missing.RegistryValid) 'Missing Children is marked unsafe/incomplete.'

$nullChildren = [pscustomobject]@{ Id=$validBase.Id; StartTicks=$validBase.StartTicks; Executable=$validBase.Executable; CommandLine=$validBase.CommandLine; Children=$null }
$nullRecord = ConvertTo-ProcessRegistryRecord $nullChildren
Assert-True ($nullRecord.Children -is [array]) 'Null Children normalizes to an array.'
Assert-True (-not $nullRecord.RegistryValid) 'Null Children is marked unsafe/incomplete.'

$emptyChildren = [pscustomobject]@{ Id=$validBase.Id; StartTicks=$validBase.StartTicks; Executable=$validBase.Executable; CommandLine=$validBase.CommandLine; Children=@() }
$emptyRecord = ConvertTo-ProcessRegistryRecord $emptyChildren
Assert-True ($emptyRecord.Children -is [array] -and $emptyRecord.Children.Count -eq 0) 'Empty Children stays an empty array.'
Assert-True $emptyRecord.RegistryValid 'An explicitly empty child list is valid.'

# Backward compatibility with ConvertTo-Json depth-2 records that flattened a
# child PSCustomObject into the legacy PowerShell @{} string representation.
$legacyChild = '@{Id=23456; ParentId=12345; StartTicks=639000000000000001; Executable=C:\UniShield\worker.exe; CommandLine="C:\UniShield\worker.exe" -m worker}'
$legacy = [pscustomobject]@{ Id=12345; StartTicks=639000000000000000; Executable='C:\UniShield\python.exe'; CommandLine='python -m uvicorn app.main:app'; Children=@($legacyChild) }
$legacyRecord = ConvertTo-ProcessRegistryRecord $legacy
Assert-True $legacyRecord.RegistryValid 'Recognized legacy child strings remain valid after parsing.'
Assert-True ($legacyRecord.Children.Count -eq 1 -and $legacyRecord.Children[0].Id -eq 23456) 'Legacy child identity fields are restored.'

$tempPath = Join-Path ([System.IO.Path]::GetTempPath()) ("unishield-registry-test-{0}.json" -f [guid]::NewGuid().ToString('N'))
try {
    # Shared writer/reader are used by start-dev.ps1 and stop-dev.ps1.
    Write-ProcessRegistry -Path $tempPath -Records @($emptyRecord,$legacyRecord,$missing,$nullRecord)
    $json = Get-Content -LiteralPath $tempPath -Raw
    Assert-True ($json.TrimStart().StartsWith('[')) 'Registry is always serialized as a top-level array.'
    $roundTrip = @(Read-ProcessRegistry $tempPath)
    Assert-True ($roundTrip.Count -eq 4) 'Writer/reader preserve every registry record.'
    foreach ($record in $roundTrip) { Assert-True ($record.Children -is [array]) 'Every round-tripped record has Children as an array.' }
    Assert-True ($roundTrip[0].RegistryValid) 'An empty-child record stays valid after round-trip.'
    Assert-True (-not $roundTrip[2].RegistryValid -and -not $roundTrip[3].RegistryValid) 'Incomplete entries remain marked invalid after round-trip.'
    Assert-True ($roundTrip[2].OriginalRecord -ne $null -and $roundTrip[3].OriginalRecord -ne $null) 'Original malformed records remain available for review.'

    Write-ProcessRegistry -Path $tempPath -Records @($emptyRecord)
    $singleWrite = Get-Content -LiteralPath $tempPath -Raw
    Assert-True ($singleWrite.TrimStart().StartsWith('[')) 'A one-record registry is still serialized as an array.'
    $singleWritten = @(Read-ProcessRegistry $tempPath)
    Assert-True ($singleWritten.Count -eq 1 -and $singleWritten[0].Children -is [array]) 'A one-record writer/reader round-trip preserves Children array schema.'

    # Single-object legacy roots are accepted, then normalized to the common schema.
    $singleJson = ConvertTo-Json -InputObject $emptyChildren -Depth 6
    Set-Content -LiteralPath $tempPath -Value $singleJson -Encoding utf8
    $single = @(Read-ProcessRegistry $tempPath)
    Assert-True ($single.Count -eq 1 -and $single[0].RegistryValid -and $single[0].Children -is [array]) 'Single-object legacy registry loads safely.'

    Set-Content -LiteralPath $tempPath -Value '{ malformed json' -Encoding utf8
    $malformedRejected = $false
    try { Read-ProcessRegistry $tempPath | Out-Null } catch { $malformedRejected = $true }
    Assert-True $malformedRejected 'Malformed JSON is rejected rather than interpreted as an empty registry.'
} finally {
    if (Test-Path -LiteralPath $tempPath) { Remove-Item -LiteralPath $tempPath -Force }
}

# Run stop-dev against a temporary malformed registry. Invalid records must be
# preserved/normalized, and the script must return before process lookup/stop.
$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("unishield-stop-safety-{0}" -f [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tempRoot | Out-Null
try {
    Copy-Item -LiteralPath (Join-Path $root 'stop-dev.ps1') -Destination $tempRoot
    Copy-Item -LiteralPath (Join-Path $root 'process-registry.ps1') -Destination $tempRoot
    $testPidFile = Join-Path $tempRoot '.unishield-dev-processes.json'
    $badRoot = [pscustomobject]@{ Id=-1; StartTicks=0; Executable=''; CommandLine=''; Children=$null }
    Set-Content -LiteralPath $testPidFile -Value (ConvertTo-Json -InputObject $badRoot -Depth 6) -Encoding utf8
    $shellPath = (Get-Process -Id $PID).Path
    $outputPath = Join-Path $tempRoot 'stop.out.log'
    $errorPath = Join-Path $tempRoot 'stop.err.log'
    $childShell = Start-Process -FilePath $shellPath -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"{0}"' -f (Join-Path $tempRoot 'stop-dev.ps1'))) -PassThru -Wait -WindowStyle Hidden -RedirectStandardOutput $outputPath -RedirectStandardError $errorPath
    Assert-True ($childShell.ExitCode -eq 1) 'stop-dev refuses an incomplete registry.'
    Assert-True (Test-Path -LiteralPath $testPidFile) 'stop-dev preserves the incomplete registry.'
    $after = @(Read-ProcessRegistry $testPidFile)
    Assert-True ($after.Count -eq 1 -and -not $after[0].RegistryValid -and $after[0].Children -is [array]) 'stop-dev normalizes but retains malformed registry data.'

    # Malformed JSON must leave the registry byte-for-byte intact and perform
    # no process lookup/stop.
    $malformedJson = '{ malformed json'
    Set-Content -LiteralPath $testPidFile -Value $malformedJson -NoNewline -Encoding utf8
    $badJsonShell = Start-Process -FilePath $shellPath -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"{0}"' -f (Join-Path $tempRoot 'stop-dev.ps1'))) -PassThru -Wait -WindowStyle Hidden -RedirectStandardOutput $outputPath -RedirectStandardError $errorPath
    Assert-True ($badJsonShell.ExitCode -eq 1) 'stop-dev refuses malformed JSON.'
    Assert-True ((Get-Content -LiteralPath $testPidFile -Raw).Contains($malformedJson)) 'stop-dev preserves malformed JSON unchanged.'

    # A complete but stale record is archived only after its root and all
    # recorded children are confirmed absent. This uses a generated PID not in use.
    do { $stalePid=Get-Random -Minimum 200000000 -Maximum 2100000000 } while (Get-Process -Id $stalePid -ErrorAction SilentlyContinue)
    $staleRecord = ConvertTo-ProcessRegistryRecord ([pscustomobject]@{Id=$stalePid;StartTicks=639000000000000000;Executable='C:\UniShield\python.exe';CommandLine='python -m stale-test';Children=@()})
    Write-ProcessRegistry -Path $testPidFile -Records @($staleRecord)
    $staleShell = Start-Process -FilePath $shellPath -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"{0}"' -f (Join-Path $tempRoot 'stop-dev.ps1'))) -PassThru -Wait -WindowStyle Hidden -RedirectStandardOutput $outputPath -RedirectStandardError $errorPath
    Assert-True ($staleShell.ExitCode -eq 0) 'stop-dev safely handles a fully stale process record.'
    Assert-True (-not (Test-Path -LiteralPath $testPidFile)) 'Stale active registry is moved out of the active path.'
    Assert-True ((Get-ChildItem -LiteralPath (Join-Path $tempRoot '.dev-logs') -Filter 'stopped-process-record-*.json').Count -eq 1) 'Stale process record is archived rather than deleted.'

    # start-dev also consumes the shared normalizer and refuses incomplete
    # ownership data before it can create or launch any service.
    Copy-Item -LiteralPath (Join-Path $root 'start-dev.ps1') -Destination $tempRoot
    $missingChildren = [pscustomobject]@{Id=-1;StartTicks=0;Executable='';CommandLine=''}
    Set-Content -LiteralPath $testPidFile -Value (ConvertTo-Json -InputObject $missingChildren -Depth 6) -Encoding utf8
    $runsBefore = @(Get-ChildItem -LiteralPath (Join-Path $tempRoot '.dev-logs') -Directory -Filter 'run-*' -ErrorAction SilentlyContinue).Count
    $startShell = Start-Process -FilePath $shellPath -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File',('"{0}"' -f (Join-Path $tempRoot 'start-dev.ps1'))) -PassThru -Wait -WindowStyle Hidden -RedirectStandardOutput $outputPath -RedirectStandardError $errorPath
    Assert-True ($startShell.ExitCode -ne 0) 'start-dev refuses incomplete process registry data.'
    Assert-True (Test-Path -LiteralPath $testPidFile) 'start-dev retains the incomplete registry for review.'
    $runsAfter = @(Get-ChildItem -LiteralPath (Join-Path $tempRoot '.dev-logs') -Directory -Filter 'run-*' -ErrorAction SilentlyContinue).Count
    Assert-True ($runsAfter -eq $runsBefore) 'start-dev does not create a run directory for invalid ownership data.'
} finally {
    $tempBase = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath()).TrimEnd('\') + '\'
    $resolvedTempRoot = [System.IO.Path]::GetFullPath($tempRoot)
    if (Test-Path -LiteralPath $tempRoot) {
        if (-not $resolvedTempRoot.StartsWith($tempBase,[System.StringComparison]::OrdinalIgnoreCase) -or [System.IO.Path]::GetFileName($resolvedTempRoot) -notlike 'unishield-stop-safety-*') { throw "Refusing cleanup outside the dedicated test temp directory: $resolvedTempRoot" }
        Remove-Item -LiteralPath $resolvedTempRoot -Recurse -Force
    }
}

Write-Host 'Process registry tests passed: missing/null/empty Children, legacy child strings, single-object roots, malformed JSON, round-trip schema, and safe stop refusal.' -ForegroundColor Green
