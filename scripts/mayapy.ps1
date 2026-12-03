# Run a script with Maya 2025 mayapy, using the project-only MAYA_APP_DIR.
# Usage: pwsh scripts/mayapy.ps1 validation/smoke.py [args...]
param([Parameter(Mandatory = $true)][string]$Script, [Parameter(ValueFromRemainingArguments = $true)]$Rest)
$root = Split-Path -Parent $PSScriptRoot
$env:MAYA_APP_DIR = Join-Path $root 'local/maya_app'
$env:MAYA_SKIP_USERSETUP_PY = '1'
$env:MAYA_NO_HOME = '1'
$env:MAYA_DISABLE_CER = '1'  # no error-report dialog for automated runs
New-Item -ItemType Directory -Force $env:MAYA_APP_DIR | Out-Null
& 'C:/Program Files/Autodesk/Maya2025/bin/mayapy.exe' (Join-Path $PSScriptRoot 'run_mayapy.py') (Join-Path $root $Script) @Rest
exit $LASTEXITCODE
