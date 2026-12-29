# Silences a reply that is still being spoken. Runs when you send a new prompt. Must print nothing.
# Preferred: ask the Assistant server to stop its voice
# Prompts sent by the Assistant server already hushed the voice themselves (and flag themselves), so skip the slow part
$root = if ($env:NOTSKYNET_ROOT) { $env:NOTSKYNET_ROOT } else { Split-Path (Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent) -Parent }   # the product (this is appmindaude-code)
. (Join-Path $PSScriptRoot '..\..\..\core\engine\run\home.ps1')      # $inst, $one, $state, $config: which folder is theirs, and where each part of it is
$flag = "$state\submit.flag"
if (Test-Path $flag) {
    try { $age = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds() - [int64](Get-Content $flag -TotalCount 1) } catch { $age = 999999 }
    if ($age -lt 8000) { exit 0 }
}
$cp = Start-Process -FilePath "$root\venv\Scripts\python.exe" -ArgumentList "`"$root\app\features\voice\say_client.py`"", "stop" -WindowStyle Hidden -Wait -PassThru
$pidFile = "$state\speak.pid"
if (Test-Path $pidFile) {
    $id = Get-Content $pidFile -TotalCount 1
    $p = Get-Process -Id $id -ErrorAction SilentlyContinue
    if ($p -and $p.ProcessName -like 'python*') { taskkill /F /T /PID $id 2>$null | Out-Null }
    Remove-Item $pidFile -ErrorAction SilentlyContinue
}
exit 0
