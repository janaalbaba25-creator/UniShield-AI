function Get-RegistryField($InputObject, [string[]]$Names) {
    foreach ($name in $Names) {
        if ($InputObject -is [System.Collections.IDictionary]) {
            foreach ($key in $InputObject.Keys) {
                if ([string]::Equals([string]$key,$name,[System.StringComparison]::OrdinalIgnoreCase)) {
                    return @{ Found=$true; Value=$InputObject[$key] }
                }
            }
        } elseif ($null -ne $InputObject) {
            $property = $InputObject.PSObject.Properties[$name]
            if ($null -ne $property) { return @{ Found=$true; Value=$property.Value } }
        }
    }
    return @{ Found=$false; Value=$null }
}

function ConvertTo-RegistryChild($InputChild, [int]$DefaultParentId) {
    $valid = $true
    $issues = [System.Collections.Generic.List[string]]::new()
    if ($InputChild -is [string]) {
        $pattern = '^@\{Id=(?<id>\d+); ParentId=(?<parent>\d+); StartTicks=(?<ticks>\d+); Executable=(?<exe>.*?); CommandLine=(?<cmd>.*)\}$'
        if ($InputChild -match $pattern) {
            $source = [pscustomobject]@{ Id=[long]$Matches.id; ParentId=[long]$Matches.parent; StartTicks=[long]$Matches.ticks; Executable=$Matches.exe; CommandLine=$Matches.cmd }
        } else {
            $source = $null
            $valid = $false
            $issues.Add('Legacy child string did not match the recognized PowerShell object format.')
        }
    } else { $source = $InputChild }

    $id=Get-RegistryField $source @('Id','ProcessId','Pid')
    $parent=Get-RegistryField $source @('ParentId','ParentProcessId')
    $ticks=Get-RegistryField $source @('StartTicks','StartTimeTicks')
    $exe=Get-RegistryField $source @('Executable','ExecutablePath','Path')
    $cmd=Get-RegistryField $source @('CommandLine','CmdLine')
    if (-not $id.Found -or [long]$id.Value -le 0) { $valid=$false; $issues.Add('Child PID is missing or invalid.') }
    if (-not $parent.Found -or [long]$parent.Value -ne $DefaultParentId) { $valid=$false; $issues.Add('Child parent PID is missing or does not match its process record.') }
    if (-not $ticks.Found -or [long]$ticks.Value -le 0) { $valid=$false; $issues.Add('Child process start time is missing or invalid.') }
    if (-not $exe.Found -or [string]::IsNullOrWhiteSpace([string]$exe.Value)) { $valid=$false; $issues.Add('Child executable path is missing.') }
    if (-not $cmd.Found -or [string]::IsNullOrWhiteSpace([string]$cmd.Value)) { $valid=$false; $issues.Add('Child command line is missing.') }
    $child=[pscustomobject]@{
        Id=if($id.Found){[long]$id.Value}else{0L}
        ParentId=if($parent.Found){[long]$parent.Value}else{$DefaultParentId}
        StartTicks=if($ticks.Found){[long]$ticks.Value}else{0L}
        Executable=if($exe.Found){[string]$exe.Value}else{''}
        CommandLine=if($cmd.Found){[string]$cmd.Value}else{''}
    }
    return [pscustomobject]@{ Record=$child; Valid=$valid; Issues=[string[]]$issues.ToArray() }
}

function ConvertTo-ProcessRegistryRecord($InputRecord) {
    $valid=$true
    $issues=[System.Collections.Generic.List[string]]::new()
    $id=Get-RegistryField $InputRecord @('Id','ProcessId','Pid')
    $ticks=Get-RegistryField $InputRecord @('StartTicks','StartTimeTicks')
    $exe=Get-RegistryField $InputRecord @('Executable','ExecutablePath','Path')
    $cmd=Get-RegistryField $InputRecord @('CommandLine','CmdLine')
    $childrenField=Get-RegistryField $InputRecord @('Children')
    $priorValid=Get-RegistryField $InputRecord @('RegistryValid')
    $priorIssues=Get-RegistryField $InputRecord @('RegistryIssues')
    $priorOriginal=Get-RegistryField $InputRecord @('OriginalRecord')

    if (-not $id.Found -or [long]$id.Value -le 0) { $valid=$false; $issues.Add('Process PID is missing or invalid.') }
    if (-not $ticks.Found -or [long]$ticks.Value -le 0) { $valid=$false; $issues.Add('Process start time is missing or invalid.') }
    if (-not $exe.Found -or [string]::IsNullOrWhiteSpace([string]$exe.Value)) { $valid=$false; $issues.Add('Process executable path is missing.') }
    if (-not $cmd.Found -or [string]::IsNullOrWhiteSpace([string]$cmd.Value)) { $valid=$false; $issues.Add('Process command line is missing.') }

    $children=[System.Collections.Generic.List[object]]::new()
    if (-not $childrenField.Found) { $valid=$false; $issues.Add('Children property is missing.') }
    elseif ($null -eq $childrenField.Value) { $valid=$false; $issues.Add('Children property is null.') }
    else {
        foreach ($inputChild in @($childrenField.Value)) {
            $childResult=ConvertTo-RegistryChild $inputChild $(if($id.Found){[int]$id.Value}else{0})
            $children.Add($childResult.Record)
            if (-not $childResult.Valid) { $valid=$false; foreach($issue in $childResult.Issues){$issues.Add($issue)} }
        }
    }
    if ($priorValid.Found -and $priorValid.Value -eq $false) {
        $valid=$false
        if ($priorIssues.Found) { foreach($issue in @($priorIssues.Value)){if($issue){$issues.Add([string]$issue)}} }
        if ($issues.Count -eq 0) { $issues.Add('Registry entry was previously marked invalid.') }
    }

    $log=Get-RegistryField $InputRecord @('LogDir')
    $fixture=Get-RegistryField $InputRecord @('FixtureCertDir')
    $target=Get-RegistryField $InputRecord @('TargetCertDir')
    return [pscustomobject]@{
        Id=if($id.Found){[long]$id.Value}else{0L}
        StartTicks=if($ticks.Found){[long]$ticks.Value}else{0L}
        Executable=if($exe.Found){[string]$exe.Value}else{''}
        CommandLine=if($cmd.Found){[string]$cmd.Value}else{''}
        Children=[object[]]$children.ToArray()
        LogDir=if($log.Found){[string]$log.Value}else{''}
        FixtureCertDir=if($fixture.Found){[string]$fixture.Value}else{''}
        TargetCertDir=if($target.Found){[string]$target.Value}else{''}
        RegistryValid=[bool]$valid
        RegistryIssues=[string[]]$issues.ToArray()
        OriginalRecord=if($priorOriginal.Found){$priorOriginal.Value}elseif(-not $valid){$InputRecord}else{$null}
    }
}

function Read-ProcessRegistry([string]$Path) {
    $raw=Get-Content -LiteralPath $Path -Raw -ErrorAction Stop
    if ([string]::IsNullOrWhiteSpace($raw)) { throw 'Process registry is empty; refusing to infer ownership.' }
    if ($raw.Trim() -eq '[]') { return }
    $parsed=$raw | ConvertFrom-Json -ErrorAction Stop
    if ($null -eq $parsed) { return (ConvertTo-ProcessRegistryRecord $null) }
    foreach ($entry in @($parsed)) { ConvertTo-ProcessRegistryRecord $entry }
}

function Write-ProcessRegistry([string]$Path, [object[]]$Records) {
    $normalized=[System.Collections.Generic.List[object]]::new()
    foreach ($record in @($Records)) { $normalized.Add((ConvertTo-ProcessRegistryRecord $record)) }
    $json=ConvertTo-Json -InputObject ([object[]]$normalized.ToArray()) -Depth 8
    $directory=Split-Path -Parent $Path
    $temporary=Join-Path $directory ('.process-registry-{0}.tmp' -f [guid]::NewGuid().ToString('N'))
    try {
        Set-Content -LiteralPath $temporary -Value $json -Encoding utf8
        Move-Item -LiteralPath $temporary -Destination $Path -Force
    } catch {
        if (Test-Path -LiteralPath $temporary) { Remove-Item -LiteralPath $temporary -Force }
        throw
    }
}
