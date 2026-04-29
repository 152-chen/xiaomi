$ErrorActionPreference = 'Stop'
$n = Get-Command node -ErrorAction SilentlyContinue
if (-not $n) { $n = Get-Command node.exe -ErrorAction SilentlyContinue }
$exe = if ([string]::IsNullOrWhiteSpace($n.Source)) { $n.Name } else { $n.Source }
Write-Host "nodeExecutable: $exe"
$out = [System.IO.Path]::GetTempFileName()
$err = [System.IO.Path]::GetTempFileName()
Write-Host "outFile: $out errFile: $err"
$proc = Start-Process -FilePath $exe -ArgumentList @('-v') -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
if (-not $proc.WaitForExit(5000)) { Write-Host 'Timeout, killing'; $proc.Kill() }
Write-Host "ExitCode: $($proc.ExitCode)"
Write-Host '--- STDOUT ---'
Get-Content $out -Raw
Write-Host '--- STDERR ---'
Get-Content $err -Raw
Remove-Item $out,$err -Force
