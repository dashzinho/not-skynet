# Takes Not Skynet off this PC. Double-click uninstall.cmd, or find "Not Skynet" under Windows' installed apps.
#
# It stops him, removes his shortcuts and his entry in Windows' list of apps, his natural voice and caches, and the
# program's folder. What he learnt about you (his memory and settings: self and state in Brain in your home folder) is kept
# unless you say otherwise: it is yours, and a later install finds it again. Your brain (its pages, and its
# settings and the papers it holds back) is never deleted here, whatever you say: other AIs use it too.
#   uninstall.ps1               asks one question: keep or delete what he learnt
#   uninstall.ps1 -DeleteData   deletes it too, without asking          -KeepData   keeps it, without asking
# Programs he shares with other things stay: git, Node.js, uv, and Claude Code, Codex or OpenCode.
#
# Why (20 Dec 2026): uninstalling was a paragraph in the README (quit him, delete this folder, that shortcut and
# that other folder). Only what is his is touched: a shortcut that points elsewhere and a folder that is not his
# are left alone.
param([switch]$DeleteData, [switch]$KeepData, [string]$Root = '', [switch]$Moved)
$ErrorActionPreference = 'Continue'
if (-not $Root) { $Root = Split-Path -Parent $MyInvocation.MyCommand.Path }
$Root = $Root.TrimEnd('\')
function Say($t) { Write-Host $t }
if (-not (Test-Path -LiteralPath (Join-Path $Root 'app\core\engine\settings\product.json'))) { Say "$Root does not hold Not Skynet: nothing was removed."; exit 1 }
# a script cannot delete the folder it runs from: it goes on from a copy of itself outside it
if (-not $Moved) {
    $copy = Join-Path $env:TEMP "notskynet-uninstall-$PID.ps1"
    Copy-Item -LiteralPath $MyInvocation.MyCommand.Path -Destination $copy -Force
    $a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$copy`"", '-Root', "`"$Root`"", '-Moved')
    if ($DeleteData) { $a += '-DeleteData' }; if ($KeepData) { $a += '-KeepData' }
    $p = Start-Process powershell.exe -ArgumentList $a -Wait -PassThru -NoNewWindow
    exit $p.ExitCode
}
Set-Location -LiteralPath $env:TEMP
. (Join-Path $Root 'app\core\engine\run\home.ps1')      # which folder is theirs, and where each part of it is
if (-not $inst) { Say "It cannot be told which folder is yours, so nothing was removed: get the program again, then run this."; exit 1 }
$setDir = Join-Path $inst $(if ($one) { 'self\settings' } else { 'config' })
$isInst = (Test-Path -LiteralPath $setDir) -or (Test-Path -LiteralPath (Join-Path $inst 'brain')) -or (Test-Path -LiteralPath (Join-Path $inst 'state'))
$attended = [Environment]::UserInteractive -and -not [Console]::IsInputRedirected
# the brain's folders, wherever they were put: kept, also when they are inside a folder that goes
$named = ''; try { $named = [string](Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $setDir 'settings.json') -ErrorAction Stop | ConvertFrom-Json).brain.home } catch { }
$brain = @($env:BRAIN_HOME, ($named.Trim() -replace '^~(?=[\\/])', $env:USERPROFILE.Replace('$', '$$')), $homes[0], $homes[1], $env:BRAIN_SETTINGS, (Join-Path $env:USERPROFILE '.brain') |
    Where-Object { $_ -and (Test-Path -LiteralPath $_) } | ForEach-Object { [IO.Path]::GetFullPath($_).TrimEnd('\') } |
    ForEach-Object { $up = Split-Path -Parent $_; if ('wiki', 'pages' -contains (Split-Path -Leaf $_) -and ('learning', 'settings' | Where-Object { Test-Path -LiteralPath (Join-Path $up $_) })) { Split-Path -Parent $_ } else { $_ } } | Select-Object -Unique)
Say "Removing Not Skynet ($Root)"
Say "  Terminals that are open on his screen close now, with whatever runs in them. Your brain's program goes too: its pages stay, but nothing reads for it and no AI can ask it until this is installed again."
if ($isInst -and -not $DeleteData -and -not $KeepData -and $attended) {
    Say ""
    Say "  What your assistant learnt about you (its memory and settings) is in $(if ($one) { "$inst, in self and state" } else { $inst }).$(if ($brain) { ' Your brain is not part of this question: it stays.' })"
    $DeleteData = ((Read-Host "  Delete that too? Type yes to delete it, or press Enter to keep it").Trim().ToLower() -eq 'yes')
}

# 1. stop him: the app and everything it started, recognised by this folder (as app\core\engine\run\restart.ps1 does)
try { $ep = Get-Content (Join-Path $inst 'state\endpoint.json') -Raw -ErrorAction Stop | ConvertFrom-Json; if ($ep.pid) { taskkill /F /T /PID $ep.pid 2>$null | Out-Null } } catch { }
$rx = [regex]::Escape($Root) + '(?![\w.-])'      # (not a folder beside it whose name begins the same: not-skynet-brain)
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match $rx -and $_.ProcessId -ne $PID -and $_.Name -match '^(node|python|pythonw|wscript)\.exe$' } |
    ForEach-Object { taskkill /F /T /PID $_.ProcessId 2>$null | Out-Null }
Start-Sleep 2
Say "  he is stopped"

# 2. his shortcuts (only those that start this folder's program) and his entry in Windows' list of apps
foreach ($where in 'Desktop', 'Startup') {
    foreach ($name in 'Not Skynet.lnk', 'AIssistant.lnk', 'Brain.lnk') {
        $lnk = Join-Path ([Environment]::GetFolderPath($where)) $name
        if (-not (Test-Path -LiteralPath $lnk)) { continue }
        try { $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk); if ("$($s.Arguments) $($s.WorkingDirectory)" -match $rx) { Remove-Item -LiteralPath $lnk -Force; Say "  removed the shortcut ($where)" } } catch { }
    }
}
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\NotSkynet'
try { if ((Get-ItemProperty -LiteralPath $key -ErrorAction Stop).InstallLocation -eq $Root) { Remove-Item -LiteralPath $key -Recurse -Force; Say "  removed from Windows' list of apps" } } catch { }

# 3. folders. rd, not Remove-Item: a link inside to another folder is removed as a link, never followed.
# his part lies in one folder with your brain: these two go by name, and nothing else there is ever touched
$his = @(if ($one) { 'self', 'state' | ForEach-Object { [IO.Path]::GetFullPath((Join-Path $inst $_)) } })
function Drop($dir, $what) {
    if (-not (Test-Path -LiteralPath $dir)) { return }
    $dir = [IO.Path]::GetFullPath($dir).TrimEnd('\')
    if ($brain -contains $dir) { return }
    if (($brain | Where-Object { $dir.StartsWith("$_\", 'OrdinalIgnoreCase') }) -and -not ($his | Where-Object { $dir -eq $_ -or $dir.StartsWith("$_\", 'OrdinalIgnoreCase') })) { Say "  left $what ($dir): it is inside your brain's folder"; $script:left = $true; return }
    if ($brain | Where-Object { $_.StartsWith("$dir\", 'OrdinalIgnoreCase') }) {
        # your brain is in there: everything beside it goes (a link to where it is stays as it is)
        if ((Get-Item -LiteralPath $dir -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { return }
        foreach ($f in @(Get-ChildItem -LiteralPath $dir -Force)) { if ($f.PSIsContainer) { Drop $f.FullName "$what, $($f.Name)" } else { Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue } }
        return
    }
    cmd /c rd /s /q "`"$dir`"" 2>$null
    if (Test-Path -LiteralPath $dir) { Start-Sleep 2; cmd /c rd /s /q "`"$dir`"" 2>$null }
    if (Test-Path -LiteralPath $dir) { Say "  could not remove all of $what ($dir): something still uses a file in it. Delete the folder yourself after a restart of Windows."; $script:left = $true }
    else { Say "  removed $what" }
}
$left = $false
if ($isInst) {
    # what can be made again and is large goes either way: the natural voice (about 11 GB), caches, what he was working in
    foreach ($d in 'state\voice-engines', 'state\cache', 'state\voice-cache', 'state\tmp', 'state\work') { Drop (Join-Path $inst $d) "his $($d -replace '^state\\', '')" }
    if ($DeleteData) { if ($one) { foreach ($d in $his) { Drop $d "what he learnt about you, $(Split-Path -Leaf $d)" } } else { Drop $inst 'what he learnt about you' } }
    else { Say "  kept what he learnt about you ($(if ($one) { $his -join ' and ' } else { $inst })): delete $(if ($one) { 'those two folders' } else { 'that folder' }) whenever you want it gone" }
}
Drop $Root 'the program'
if ($brain) { Say "  kept your brain ($($brain -join ', ')): its pages, its settings and the papers it holds back. Delete those folders yourself if you want them gone."; Say "  An AI you connected to it still has it in its settings; to take it out of Claude Code: claude mcp remove --scope user brain" }
$hub = Join-Path $env:USERPROFILE '.cache\huggingface\hub'
if (Test-Path -LiteralPath $hub) { Say "  The speech models he downloaded are in $hub. Other programs may use that folder too, so it is left: delete it if nothing else does." }
Say ""
Say "$(if ($left) { 'Not Skynet is removed, except for what is named above.' } else { 'Not Skynet is removed.' }) git, Node.js, uv and the harness (Claude Code, Codex or OpenCode) stay: remove them under Windows' installed apps if nothing else needs them."
if ($attended) { Read-Host "Press Enter to close" | Out-Null }
Remove-Item -LiteralPath $MyInvocation.MyCommand.Path -Force -ErrorAction SilentlyContinue
exit $(if ($left) { 2 } else { 0 })
