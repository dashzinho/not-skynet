# Fast Spotify control (works on Spotify Free, no API needed).
#   spotify.ps1                          -> play Liked Songs
#   spotify.ps1 -Uri spotify:track:ID    -> play that track / album / playlist / artist
#   spotify.ps1 -Action pause|resume|next|prev
# Prints one line: PLAYING <window title>, PAUSED, or FAILED <reason>.
# Works in the background: captures the Spotify window with PrintWindow and clicks with
# posted window messages, so it does not need focus and does not move the mouse.
param(
    [string]$Uri = 'spotify:collection:tracks',
    [ValidateSet('play', 'pause', 'resume', 'next', 'prev')][string]$Action = 'play',
    [switch]$RealClick   # fallback: bring Spotify to front and click with the real mouse
)

if ($Uri -notlike 'spotify:*') { 'FAILED not a spotify: link'; exit 1 }
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public class SpWin {
    [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr h);
    [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
    [DllImport("user32.dll")] public static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] public static extern bool GetCursorPos(out PT p);
    [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint flags);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")] public static extern void mouse_event(uint f, uint x, uint y, uint d, UIntPtr e);
    [DllImport("user32.dll")] public static extern void keybd_event(byte vk, byte scan, uint flags, UIntPtr e);
    public struct RECT { public int L, T, R, B; }
    public struct PT { public int X, Y; }
}
'@
[SpWin]::SetProcessDPIAware() | Out-Null

function Get-SpotifyWindow {
    Get-Process Spotify -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle } | Select-Object -First 1
}
function Get-Title { $p = Get-SpotifyWindow; if ($p) { $p.MainWindowTitle } else { '' } }
function Test-Playing { $t = Get-Title; return ($t -and $t -notmatch '^Spotify( Free| Premium)?$') }
function Wait-Playing([int]$ms) {
    $n = [int]($ms / 200)
    foreach ($i in 1..$n) { if (Test-Playing) { return $true }; Start-Sleep -Milliseconds 200 }
    return $false
}
function Send-MediaKey([byte]$vk) {
    [SpWin]::keybd_event($vk, 0, 0, [UIntPtr]::Zero); [SpWin]::keybd_event($vk, 0, 2, [UIntPtr]::Zero)
}

# --- simple transport actions via media keys ---
if ($Action -ne 'play') {
    if (-not (Get-SpotifyWindow)) { 'FAILED Spotify is not running'; exit 1 }
    switch ($Action) {
        'next' { Send-MediaKey 0xB0 }
        'prev' { Send-MediaKey 0xB1 }
        'pause' { if (Test-Playing) { Send-MediaKey 0xB3 } }
        'resume' { if (-not (Test-Playing)) { Send-MediaKey 0xB3 } }
    }
    Start-Sleep -Milliseconds 900
    if (Test-Playing) { "PLAYING $(Get-Title)" } else { 'PAUSED' }
    exit 0
}

# --- play a URI: open its page, find the big green play button, click it ---
$wasRunning = [bool](Get-SpotifyWindow)
$prevFg = [SpWin]::GetForegroundWindow()
Start-Process $Uri

$p = $null
foreach ($i in 1..40) { $p = Get-SpotifyWindow; if ($p) { break }; Start-Sleep -Milliseconds 500 }
if (-not $p) { 'FAILED Spotify window did not appear'; exit 1 }
$h = $p.MainWindowHandle
if ([SpWin]::IsIconic($h)) { [SpWin]::ShowWindow($h, 4) | Out-Null }   # restore without activating
if (-not $wasRunning) { Start-Sleep -Seconds 3 }   # cold start: let the UI load

function Find-PlayButton {
    $r = New-Object SpWin+RECT
    [SpWin]::GetWindowRect($h, [ref]$r) | Out-Null
    $w = $r.R - $r.L; $ht = $r.B - $r.T
    if ($w -lt 300 -or $ht -lt 300) { return $null }
    $bmp = New-Object System.Drawing.Bitmap($w, $ht)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $hdc = $g.GetHdc()
    [SpWin]::PrintWindow($h, $hdc, 2) | Out-Null   # 2 = render full content, works when covered
    $g.ReleaseHdc($hdc); $g.Dispose()
    $step = 4
    $green = New-Object 'System.Collections.Generic.HashSet[int]'
    $cols = [int]($w / $step)
    # skip the left sidebar strip and the bottom player bar
    for ($y = 60; $y -lt ($ht - 100); $y += $step) {
        for ($x = 84; $x -lt $w; $x += $step) {
            $c = $bmp.GetPixel($x, $y)
            if ($c.G -gt 190 -and $c.R -lt 90 -and $c.B -gt 50 -and $c.B -lt 140) {
                [void]$green.Add([int]($y / $step) * $cols + [int]($x / $step))
            }
        }
    }
    $bmp.Dispose()
    # a solid green block of ~32x32 px = the round play button (icons like shuffle are too thin)
    $best = $null
    foreach ($cell in $green) {
        $cy = [math]::Floor($cell / $cols); $cx = $cell % $cols
        $n = 0
        for ($dy = 0; $dy -lt 8; $dy++) { for ($dx = 0; $dx -lt 8; $dx++) {
                if ($green.Contains(($cy + $dy) * $cols + $cx + $dx)) { $n++ }
            } }
        if ($n -ge 40) {
            if (-not $best -or $cx -lt $best.cx -or ($cx -eq $best.cx -and $cy -lt $best.cy)) {
                $best = @{ cx = $cx; cy = $cy }
            }
        }
    }
    if (-not $best) { return $null }
    # window-relative coordinates of the button centre, plus the window origin
    return @{ X = ($best.cx + 4) * $step; Y = ($best.cy + 4) * $step; L = $r.L; T = $r.T }
}

# A track uri opens its album page with that track's row highlighted (a light grey band).
# Find that band and return the spot of its little play icon at the left end of the row.
function Find-TrackRow {
    $r = New-Object SpWin+RECT
    [SpWin]::GetWindowRect($h, [ref]$r) | Out-Null
    $w = $r.R - $r.L; $ht = $r.B - $r.T
    if ($w -lt 700 -or $ht -lt 300) { return $null }
    $bmp = New-Object System.Drawing.Bitmap($w, $ht)
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $hdc = $g.GetHdc()
    [SpWin]::PrintWindow($h, $hdc, 2) | Out-Null
    $g.ReleaseHdc($hdc); $g.Dispose()
    $isGrey = {
        param($x, $y)
        $c = $bmp.GetPixel($x, $y)
        return ($c.R -ge 55 -and $c.R -le 140 -and [math]::Abs($c.R - $c.G) -lt 12 -and [math]::Abs($c.G - $c.B) -lt 12)
    }
    $isDark = { param($x, $y) $c = $bmp.GetPixel($x, $y); return ($c.R -lt 50 -and $c.G -lt 50 -and $c.B -lt 50) }
    $top = 340; $bottom = $ht - 92
    $found = $null; $start = -1
    for ($y = $top; $y -le $bottom; $y++) {
        $in = ($y -lt $bottom) -and (& $isGrey 300 $y) -and (& $isGrey 450 $y) -and (& $isGrey 600 $y)
        if ($in -and $start -lt 0) { $start = $y }
        elseif (-not $in -and $start -ge 0) {
            $len = $y - $start
            $darkAbove = ($start -gt $top) -and (& $isDark 450 ($start - 6))
            if ($len -ge 12 -and $len -le 64 -and $darkAbove) { $found = @{ S = $start; Len = $len }; break }
            $start = -1
        }
    }
    if (-not $found) { $bmp.Dispose(); return $null }
    $cy = $found.S + [math]::Min([int]($found.Len / 2), 28)
    $x = 300
    $edgeY = $found.S + 3   # just inside the top of the band, above any text
    while ($x -gt 90 -and (& $isGrey $x $edgeY)) { $x-- }
    $bmp.Dispose()
    return @{ X = $x + 26; Y = $cy; L = $r.L; T = $r.T; Row = $true }
}

function Click-Posted($pt) {
    $l = [IntPtr](($pt.Y -shl 16) -bor $pt.X)
    [SpWin]::PostMessage($h, 0x0200, [IntPtr]0, $l) | Out-Null   # WM_MOUSEMOVE
    Start-Sleep -Milliseconds 80
    [SpWin]::PostMessage($h, 0x0201, [IntPtr]1, $l) | Out-Null   # WM_LBUTTONDOWN
    Start-Sleep -Milliseconds 60
    [SpWin]::PostMessage($h, 0x0202, [IntPtr]0, $l) | Out-Null   # WM_LBUTTONUP
}

function Click-Real($pt) {
    $old = New-Object SpWin+PT
    [SpWin]::GetCursorPos([ref]$old) | Out-Null
    # tap Alt so Windows allows the focus change
    [SpWin]::keybd_event(0x12, 0, 0, [UIntPtr]::Zero); [SpWin]::keybd_event(0x12, 0, 2, [UIntPtr]::Zero)
    [SpWin]::SetForegroundWindow($h) | Out-Null
    Start-Sleep -Milliseconds 400
    if ([SpWin]::GetForegroundWindow() -ne $h) { return $false }
    [SpWin]::SetCursorPos($pt.L + $pt.X, $pt.T + $pt.Y) | Out-Null
    Start-Sleep -Milliseconds 60
    [SpWin]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); [SpWin]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
    Start-Sleep -Milliseconds 150
    [SpWin]::SetCursorPos($old.X, $old.Y) | Out-Null
    return $true
}

Start-Sleep -Milliseconds 900
$btn = $null
if ($Uri -like 'spotify:track:*') {
    # prefer the highlighted row so the exact track plays, not the whole album
    foreach ($i in 1..5) { $btn = Find-TrackRow; if ($btn) { break }; Start-Sleep -Milliseconds 400 }
}
if (-not $btn) {
    foreach ($i in 1..10) { $btn = Find-PlayButton; if ($btn) { break }; Start-Sleep -Milliseconds 500 }
}
if (-not $btn) { 'FAILED could not find the play button'; exit 1 }

$wasPlaying = Test-Playing
$titleBefore = Get-Title
$ok = $false

function Wait-TitleChange([int]$ms) {
    $n = [int]($ms / 200)
    foreach ($i in 1..$n) { if ((Test-Playing) -and (Get-Title) -ne $titleBefore) { return $true }; Start-Sleep -Milliseconds 200 }
    return $false
}

if ($btn.Row) {
    # double-click the highlighted row to play exactly that track
    if (-not $RealClick) {
        Click-Posted $btn; Start-Sleep -Milliseconds 70; Click-Posted $btn
        $ok = Wait-TitleChange 2500
    }
    if (-not $ok) {
        if (Click-Real $btn) {
            Start-Sleep -Milliseconds 70
            [SpWin]::mouse_event(2, 0, 0, 0, [UIntPtr]::Zero); [SpWin]::mouse_event(4, 0, 0, 0, [UIntPtr]::Zero)
            $ok = Wait-TitleChange 2500
            if (-not $ok) { $ok = Test-Playing }   # same song was already on
        }
        if ($prevFg -ne [IntPtr]::Zero -and $prevFg -ne $h) { [SpWin]::SetForegroundWindow($prevFg) | Out-Null }
    }
    if ($ok) { "PLAYING $(Get-Title)"; exit 0 } else { 'FAILED could not start that track'; exit 1 }
}

if (-not $RealClick) {
    Click-Posted $btn
    if ($wasPlaying) {
        # either a new song starts (title changes) or we just paused the same context
        Start-Sleep -Milliseconds 1200
        if (-not (Test-Playing)) { Click-Posted $btn; $ok = Wait-Playing 2000 }
        else { $ok = $true }
    }
    else { $ok = Wait-Playing 2500 }
}

if (-not $ok) {
    # fallback: real mouse click with Spotify in front, then give focus back
    if (Click-Real $btn) {
        $ok = Wait-Playing 2500
        if (-not $ok) { Click-Real $btn | Out-Null; $ok = Wait-Playing 2500 }
    }
    if ($prevFg -ne [IntPtr]::Zero -and $prevFg -ne $h) { [SpWin]::SetForegroundWindow($prevFg) | Out-Null }
}

if ($ok) { "PLAYING $(Get-Title)" } else { 'FAILED clicked play but nothing started'; exit 1 }
