<#
.SYNOPSIS
Generate VoltEngine validation reference JSONs using local PSS(R)E 36.7.

.DESCRIPTION
Runs build_references.py (repo .venv Python 3.12) to export RAW cases into a
temporary directory, invokes psse_run.py (PSS(R)E Python 3.14) for LF and IECS,
and assembles derived-number reference JSONs into
core/src/voltengine/validation/references/.
#>
param(
    [string]$PssePython = "C:\Python314\python.exe",
    [string]$PsseRoot = "C:\Program Files\PTI\PSSE36\36.7",
    [string]$OutDir = "",
    [string[]]$Only = @()
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$VenvPython = Join-Path $RepoRoot ".venv\Scripts\python.exe"
$BuildPy = Join-Path $PSScriptRoot "build_references.py"
$PsseRunPy = Join-Path $PSScriptRoot "psse_run.py"

if (-not (Test-Path $VenvPython)) {
    throw "Project venv Python not found at $VenvPython"
}
if (-not (Test-Path $PssePython)) {
    throw "PSS(R)E Python not found at $PssePython"
}
if (-not (Test-Path $PsseRoot)) {
    throw "PSS(R)E root not found at $PsseRoot"
}

$WorkDir = Join-Path $env:TEMP ("voltengine-psse-refs-" + [System.Guid]::NewGuid().ToString("N").Substring(0, 8))
$OrigPath = $env:PATH
$PsseBins = @(
    (Join-Path $PsseRoot "PSSBIN"),
    (Join-Path $PsseRoot "PSSLIB"),
    (Join-Path $PsseRoot "PSSBIN32"),
    (Join-Path $PsseRoot "PSSPY314")
) | Where-Object { Test-Path $_ }
$env:PATH = (($PsseBins -join ";") + ";" + $OrigPath)

try {
    $PrepArgs = @($BuildPy, "prepare", "--workdir", $WorkDir)
    if ($Only.Count -gt 0) { $PrepArgs += @("--only") + $Only }
    & $VenvPython @PrepArgs
    if ($LASTEXITCODE -ne 0) { throw "build_references.py prepare failed" }

    $Manifest = Get-Content (Join-Path $WorkDir "manifest.json") -Raw | ConvertFrom-Json
    foreach ($Task in $Manifest) {
        $CaseId = $Task.case_id
        $LogFile = Join-Path $WorkDir "$CaseId.psse.log"
        $InputFile = $Task.input_path
        # Copy .sav to workdir if needed so PSS(R)E never writes/locks files under Program Files
        if (-not $Task.use_raw_in) {
            $LocalCopy = Join-Path $WorkDir (Split-Path $InputFile -Leaf)
            if (-not (Test-Path $LocalCopy)) {
                Copy-Item -Path $InputFile -Destination $LocalCopy -Force
            }
            $InputFile = $LocalCopy
        }

        $RunArgs = @($PsseRunPy, $InputFile, $Task.lf_json)
        if ($Task.use_raw_in) {
            $RunArgs += "--raw-in"
        }
        if ($Task.no_flat) {
            $RunArgs += "--no-flat"
        }
        if ($Task.seq_path) {
            $RunArgs += @("--seq", $Task.seq_path)
        }
        if ($Task.iecs_json) {
            $RunArgs += @("--iecs", $Task.iecs_json)
            if ($Task.fault) {
                $RunArgs += @("--fault", [string]$Task.fault)
            }
            if ($null -ne $Task.iecs_options -and $null -ne $Task.iecs_options.tpunty) {
                $RunArgs += @("--tpunty", [string]$Task.iecs_options.tpunty)
            }
        }
        if ($Task.ansi_json) {
            $RunArgs += @("--ansi", $Task.ansi_json)
            if ($null -ne $Task.ansi_options) {
                if ($null -ne $Task.ansi_options.cpt) {
                    $RunArgs += @("--ansi-cpt", [string]$Task.ansi_options.cpt)
                }
                if ($Task.ansi_options.decrement) {
                    $RunArgs += @("--ansi-decrement", [string]$Task.ansi_options.decrement)
                }
                if ($Task.ansi_options.basis) {
                    $RunArgs += @("--ansi-basis", [string]$Task.ansi_options.basis)
                }
                if ($Task.ansi_options.reactance) {
                    $RunArgs += @("--ansi-reactance", [string]$Task.ansi_options.reactance)
                }
            }
        }

        Write-Host "Running PSS(R)E for $CaseId..."
        $PrevEAP = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        & $PssePython @RunArgs > $LogFile 2>&1
        $PsseExit = $LASTEXITCODE
        $ErrorActionPreference = $PrevEAP
        if ($PsseExit -ne 0) {
            Get-Content $LogFile | Write-Host
            throw "psse_run.py failed for $CaseId (exit $PsseExit)"
        }
    }

    $AsmArgs = @($BuildPy, "assemble", "--workdir", $WorkDir)
    if ($OutDir) {
        $AsmArgs += @("--out", $OutDir)
    }
    & $VenvPython @AsmArgs
    if ($LASTEXITCODE -ne 0) { throw "build_references.py assemble failed" }
}
finally {
    $env:PATH = $OrigPath
    if (Test-Path $WorkDir) {
        Remove-Item -Path $WorkDir -Recurse -Force -ErrorAction SilentlyContinue
    }
}
