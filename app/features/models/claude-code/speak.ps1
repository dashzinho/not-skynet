# Stop hook: reads Claude's final message aloud. Only active in sessions started in voice mode (ASSISTANT=1).
$dir = if ($env:NOTSKYNET_ROOT) { $env:NOTSKYNET_ROOT } else { Split-Path (Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent) -Parent }   # the product (this is appmindaude-code)
. (Join-Path $PSScriptRoot '..\..\..\core\engine\run\home.ps1')      # $inst, $one, $state, $config: which folder is theirs, and where each part of it is
function Log($m) { Add-Content "$state\hook.log" "$(Get-Date -Format s) [$PID] $m" }
if ($env:ASSISTANT -ne '1') { exit 0 }
if (Test-Path "$state\muted") { exit 0 }

[Console]::InputEncoding = [System.Text.Encoding]::UTF8
$raw = [Console]::In.ReadToEnd()
try { $msg = ($raw | ConvertFrom-Json).last_assistant_message } catch { Log "bad hook input"; exit 0 }
if (-not $msg) { Log "no message in hook input"; exit 0 }

# Only the opening paragraph is spoken; everything after the first blank line stays on screen
$first = ($msg.Trim() -split '(
?
){2,}')[0]
$hasMore = ($msg.Trim().Length -gt $first.Length + 5)
# Strip things that sound terrible when read aloud
$t = [regex]::Replace($first, '(?s)```.*?```', ' ')            # code blocks
$t = [regex]::Replace($t, '(?m)^\s*\|.*$', ' ')              # tables
$t = [regex]::Replace($t, '\[([^\]]+)\]\([^)]+\)', '$1')     # links -> label
$t = [regex]::Replace($t, 'https?://\S+', ' ')               # bare URLs
$t = [regex]::Replace($t, '(?m)^\s*(#+|[-*]|\d+\.)\s+', '')  # headers, bullets
$t = [regex]::Replace($t, '[`*_~>]', '')                     # leftover markdown
$t = [regex]::Replace($t, '\s+', ' ').Trim()
if (-not $t) { exit 0 }

# Reply length and speech rate come from the HUD's settings when present
$max = 320; $speed = 1.05; $volume = 1.0
try {
    $cfg = Get-Content "$config\settings.json" -Raw -ErrorAction Stop | ConvertFrom-Json
    if ($cfg.maxChars) { $max = [int]$cfg.maxChars }
    if ($cfg.speed) { $speed = [double]$cfg.speed }
    if ($null -ne $cfg.volume) { $volume = [double]$cfg.volume }
} catch {}
$speed = $speed.ToString([Globalization.CultureInfo]::InvariantCulture)
$volume = $volume.ToString([Globalization.CultureInfo]::InvariantCulture)
if ($volume -eq '0') { exit 0 }

# Keep it short: cut at a sentence end near the limit
$trimmed = $false
if ($t.Length -gt $max) {
    $trimmed = $true
    $cut = $t.Substring(0, $max)
    $end = $cut.LastIndexOfAny([char[]]'.!?')
    if ($end -gt 40) { $cut = $cut.Substring(0, $end + 1) }
    else { $sp = $cut.LastIndexOf(' '); if ($sp -gt 0) { $cut = $cut.Substring(0, $sp).TrimEnd(',;:- ') + '.' } }
    $t = $cut
}
# Only mention the display when a page really was put there for this request (newer than the request itself)
$since = 0
try { $since = [int64](Get-Content "$state\submit.flag" -TotalCount 1) } catch {}
$page = Get-ChildItem "$state\display\*.htm*" -ErrorAction SilentlyContinue | Where-Object { ([DateTimeOffset]$_.LastWriteTimeUtc).ToUnixTimeMilliseconds() -gt $since } | Select-Object -First 1
# (no "the rest is on the display" tag: the page opening on its own says that)

# Stop any reply still being spoken
# Preferred path: the persistent voice inside the Assistant server (starts at once, queues after any progress line)
$tmp0 = "$state\say_pending.txt"
[System.IO.File]::WriteAllText($tmp0, $t, (New-Object System.Text.UTF8Encoding($false)))
$cp = Start-Process -FilePath "$dir\venv\Scripts\python.exe" -ArgumentList "`"$dir\app\features\voice\say_client.py`"", "say", "--hook" -RedirectStandardInput $tmp0 -WindowStyle Hidden -Wait -PassThru
if ($cp.ExitCode -eq 0) { Log "spoken via server, $($t.Length) chars"; exit 0 }
# Fallback: old one-shot speaker
& "$PSScriptRoot\stop.ps1"

# Local neural voice (Kokoro). voice.txt can hold another voice name, e.g. bm_lewis, bf_emma, am_michael
$voice = 'bm_george'
if (Test-Path "$config\voice.txt") { $voice = (Get-Content "$config\voice.txt" -TotalCount 1).Trim() }
# let a spoken progress line finish first (up to 8 s)
if (Test-Path "$state\speak.pid") { $old = Get-Content "$state\speak.pid" -TotalCount 1; $w = 0; while ($old -and (Get-Process -Id $old -ErrorAction SilentlyContinue) -and $w -lt 80) { Start-Sleep -Milliseconds 100; $w++ } }
$tmp = "$state\say.txt"
[System.IO.File]::WriteAllText($tmp, $t, (New-Object System.Text.UTF8Encoding($false)))

# Launch the speaker detached so this hook returns at once; its PID lets the next prompt cut it off
$p = Start-Process -FilePath "$dir\venv\Scripts\pythonw.exe" -ArgumentList "`"$dir\app\features\voice\tts.py`"", $voice, $speed, $volume `
    -RedirectStandardInput $tmp -WindowStyle Hidden -PassThru
Set-Content -Path "$state\speak.pid" -Value $p.Id -Encoding ascii
Log "speaking $($t.Length) chars, pid $($p.Id)"
exit 0
