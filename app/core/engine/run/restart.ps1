# Restarts Assistant cleanly: stops every Assistant process (server and its whole tree, including the Claude session,
# plus the detached orb, tray, activity watcher and HUD window), then starts it again in the background.
# Usage: restart.ps1 [-Open] [-Reason restart|update]   (-Open also shows the main window)
# 15 Dec 2026: of a week's 18 starts, 11 had nothing in the log that said why. So this leaves a small note of the
# reason (state\start-reason.json: read, logged as "started after: ..." and deleted by the next start, engine/run/context.js)
# and asks the app to stop first (it writes "stopping: <reason>" and closes what its parts started), before every
# process is ended exactly as before.
param([switch]$Open, [switch]$Detached, [string]$Reason = 'restart')
$Reason = ($Reason -replace '[^a-z]', '').ToLower(); if (-not $Reason) { $Reason = 'restart' }
$root = Split-Path (Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent) -Parent   # the product (this is app/core/engine/run)
. (Join-Path $PSScriptRoot 'home.ps1')      # $inst, $one, $state, $config: which folder is theirs, and where each part of it is
if (-not $Detached) {
    # Assistant often runs this from inside his own Claude session, which is the first thing it closes. So hand the work
    # to a fresh process created through WMI: it belongs to no Assistant process tree and survives the shutdown.
    $cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$PSCommandPath`" -Detached -Reason $Reason" + $(if ($Open) { ' -Open' } else { '' })
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = $cmd }
    # Ask the app to stop, from here: only a process the app started has the key of this run (NOTSKYNET_KEY, in its
    # environment), and the key is never put on a command line or in a file, so the detached process cannot ask.
    # "in=2": two seconds from now, just before the detached process ends everything (it waits three). Without the
    # key (run by hand from his own shell), or if the app does not answer, nothing is asked and all is as before.
    try {
        if ($env:NOTSKYNET_KEY) {
            $ep0 = Get-Content "$state\endpoint.json" -Raw | ConvertFrom-Json
            Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 "http://127.0.0.1:$($ep0.port)/shutdown?t=$($ep0.token)&k=$($env:NOTSKYNET_KEY)&reason=$Reason&in=2" | Out-Null
        }
    } catch {}
    if ($r.ReturnValue -eq 0) { "Restarting Assistant in the background (pid $($r.ProcessId))."; exit 0 }
    # could not detach: fall through and restart from here
}
Start-Sleep 3   # lets the spoken reply that announced the restart finish
# why he stops, for the start that follows (a word and the time, nothing else)
try {
    New-Item -ItemType Directory -Force $state | Out-Null
    $at = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
    [IO.File]::WriteAllText("$state\start-reason.json", "{`"reason`":`"$Reason`",`"at`":$at}")
} catch {}
# 1. the server tree: listener, voice daemon, the Claude session and anything it started
try {
    $ep = Get-Content "$state\endpoint.json" -Raw | ConvertFrom-Json
    if ($ep.pid) { taskkill /F /T /PID $ep.pid 2>$null | Out-Null }
} catch {}
# 2. everything else that belongs to Assistant, matched by its script path
# (19 Dec 2026: the product's processes were recognised by the name of its folder, written here: in a folder called
# anything else, nothing but the server tree was stopped. They are recognised by the folder this file is in.)
$rx = [regex]::Escape($root)
$pat = "$rx.app.(core.(engine.run.)?)?main\.js|$rx.hud.server\.js|orb\.pyw|popup\.pyw|stage\.pyw|tray\.pyw|$rx[\\/].*(listener|tts_daemon|activity|sentinel)\.py|launch\.ps1.*-Voice|claude-headroom\.ps1.*-Voice"
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match $pat -and $_.ProcessId -ne $PID } |
    ForEach-Object { taskkill /F /T /PID $_.ProcessId 2>$null | Out-Null }
Get-Process msedge -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*ASSISTANT*' } |
    ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
Remove-Item "$state\endpoint.json" -ErrorAction SilentlyContinue
Start-Sleep 2
$args2 = @("`"$root\start.vbs`"")
if ($Open) { $args2 += '--open' }
Start-Process wscript.exe -ArgumentList $args2
