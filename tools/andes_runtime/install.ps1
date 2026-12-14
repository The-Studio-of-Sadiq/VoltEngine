# Installs the external ANDES runtime used for RMS transient stability.
# ANDES is GPL-3.0, so VoltEngine never bundles it: it runs in this separate
# Python environment and VoltEngine calls it as a separate program
# (core/src/voltengine/solvers/andes_runtime.py).
#
#   powershell -ExecutionPolicy Bypass -File tools\andes_runtime\install.ps1 [-Target <dir>] [-Python <python.exe>]
#
# Default target: %USERPROFILE%\.voltengine\andes-runtime (found automatically).
# Elsewhere: set VOLTENGINE_ANDES_PYTHON to <target>\Scripts\python.exe.
# Downloads ANDES and its dependencies from PyPI.
param(
    [string]$Target = (Join-Path $env:USERPROFILE ".voltengine\andes-runtime"),
    [string]$Python = ""
)
$ErrorActionPreference = "Stop"
$repo = Resolve-Path (Join-Path $PSScriptRoot "..\..")
if (-not $Python) {
    $venvPy = Join-Path $repo ".venv\Scripts\python.exe"
    if (Test-Path $venvPy) {
        $Python = (& $venvPy -c "import sys; print(sys._base_executable)").Trim()
    } else {
        $Python = "python"
    }
}
Write-Host "Creating ANDES runtime at $Target with $Python"
& $Python -m venv $Target
$py = Join-Path $Target "Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install "andes>=2.0,<3.0" -e (Join-Path $repo "core")
& $py -c "import andes, voltengine; print('ANDES', andes.__version__, 'ready')"
