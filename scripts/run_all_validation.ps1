# Run every mayapy validation script (not gui*.py, which need interactive Maya) and write a summary.
# Usage: pwsh scripts/run_all_validation.ps1
# Output: reports/validation/all-validation.txt (one line per script: status, seconds, last output line)
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
$out = Join-Path $root 'reports/validation/all-validation.txt'
$scripts = Get-ChildItem validation -Filter '*.py' | Where-Object { $_.Name -notlike 'gui*' -and $_.Name -ne 'install-smoke.py' } | Sort-Object Name
$lines = @()
foreach ($s in $scripts) {
    $start = Get-Date
    $log = pwsh -NoProfile scripts/mayapy.ps1 "validation/$($s.Name)" 2>&1 | Out-String
    $code = $LASTEXITCODE
    $last = ($log -split "`r?`n" | Where-Object { $_.Trim() } | Select-Object -Last 1)
    $status = if ($code -eq 0 -and $last -notmatch 'Traceback|FAILED|"status": "failed"|^\w*Error:') { 'ok' } else { 'FAIL' }
    $lines += '{0,-4} {1,5:n0}s {2}  {3}' -f $status, ((Get-Date) - $start).TotalSeconds, $s.Name, $last
    $lines | Set-Content $out -Encoding utf8
}
$fail = ($lines | Where-Object { $_ -like 'FAIL*' }).Count
"$($scripts.Count) scripts, $fail failed" | Add-Content $out -Encoding utf8
