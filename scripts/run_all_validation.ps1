# Run every mayapy validation script. Skipped: gui*/gesture*/ui0* (need interactive Maya),
# *-audit.py (offline source audits) and install-smoke.py (needs an install test directory). and write a summary.
# Usage: pwsh scripts/run_all_validation.ps1
# Output: reports/validation/all-validation.txt (one line per script: status, seconds, last output line)
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$out = Join-Path $root 'reports/validation/all-validation.txt'
$scripts = Get-ChildItem validation -Filter '*.py' | Where-Object { $_.Name -notmatch '^(gui|gesture|ui\d)|-audit\.py$' -and $_.Name -ne 'install-smoke.py' } | Sort-Object Name
$lines = @()
foreach ($s in $scripts) {
    $start = Get-Date
    $log = pwsh -NoProfile scripts/mayapy.ps1 "validation/$($s.Name)" 2>&1 | Out-String
    $code = $LASTEXITCODE
    $last = ($log -split "`r?`n" | Where-Object { $_.Trim() } | Select-Object -Last 1)
    $status = if ($code -eq 0 -and $last -cnotmatch 'Traceback|FAILED|"status": "failed"|^\w*Error:') { 'ok' } else { 'FAIL' }
    $lines += '{0,-4} {1,5:n0}s {2}  {3}' -f $status, ((Get-Date) - $start).TotalSeconds, $s.Name, $last
    $lines | Set-Content $out -Encoding utf8
}
$fail = ($lines | Where-Object { $_ -like 'FAIL*' }).Count
"$($scripts.Count) scripts, $fail failed" | Add-Content $out -Encoding utf8
