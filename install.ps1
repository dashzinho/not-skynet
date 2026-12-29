# Installs Not Skynet on this PC in one go (README, "Install"; the same steps by hand are in docs\DETAILS.md).
#
#   powershell -ExecutionPolicy Bypass -File install.ps1            install (safe to run again: it only adds what is missing)
#   powershell -ExecutionPolicy Bypass -File install.ps1 -Check     only say what is there and what is missing
#   ... -NoShortcut   no desktop shortcut        ... -NoStart   do not start Not Skynet at the end
#   ... -Startup      also start Not Skynet when you sign in to Windows (-NoStartup takes that away again)
#   ... -BrainOnly    only the brain, without the assistant (about 100 MB); asked at a first setup when not given. It starts
#                     when you sign in to Windows, and -NoStartup takes that away; -NoStart does not start it now
#   ... -Name Nova    what to call your assistant (its wake word becomes "Hey Nova"); asked when not given
#   ... -Harness codex   what he thinks with when none is installed: claude-code, codex or opencode; asked when not given
#   ... -NoNaturalVoice   leave out his natural voice (11 GB more, NVIDIA cards only; asked when not given)
# (install.cmd does the same on a double-click; get.ps1 fetches the code first and then runs this.)
#
# What it does, and it needs nothing installed beforehand (19 Dec 2026; until then Python, Node.js and a harness were
# the person's to install first): fetches what this PC lacks of uv, Node.js, git (with winget) and a harness (with
# npm); has uv make the assistant's own Python environment (venv\) from the versions he was tested with (uv.lock), Python
# itself included; downloads the voice and voiceprint models into downloads\ (about 365 MB, from the projects that publish
# them) while that happens; installs the app's packages; fetches the speech model; looks at this PC (graphics card,
# memory) and says which voice and hearing it will use; makes a desktop shortcut. Its questions come first, so it can be left alone afterwards.
# Inside this folder: venv\, downloads\, app\node_modules. Outside it: the programs named above if they were missing, the
# shortcut, the speech model in your user profile, and (once started) what is yours: ~\not-skynet-brain, with
# your brain and what he learns of you. Nothing personal is asked: the assistant gets to know you himself, the first time you talk.
param([switch]$BrainOnly, [switch]$Check, [switch]$NoShortcut, [switch]$NoStart, [switch]$Startup, [switch]$NoStartup, [string]$Name = '', [string]$Harness = '', [switch]$NoNaturalVoice)
$began = Get-Date
$ErrorActionPreference = 'Continue'     # (a program writing a warning is not a failure: every step checks its own result)
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root
if ((Get-Location).ProviderPath -ne $root) { Write-Host "Could not enter $root. Move Not Skynet to a folder without [ or ] in its path." -ForegroundColor Red; exit 1 }
$problems = @()
function Say($t) { Write-Host $t }
function Ok($t) { Write-Host "  ok       $t" -ForegroundColor Green }
function Todo($t) { Write-Host "  missing  $t" -ForegroundColor Yellow }
function Bad($t) { Write-Host "  problem  $t" -ForegroundColor Red; $script:problems += $t }
# How far the long part is, over all of it: one line when it has moved, which setup\Setup.cs shows as its bar. It never
# goes back (what there is to fetch is only known as the packages name themselves).
$script:far = 0
function Progress($pct, $t) {
    $pct = [math]::Min(99, [math]::Floor($pct))
    if ($pct -ge $script:far + 2) { $script:far = $pct; Write-Host ("  [{0,3}%] {1}" -f $pct, $t) }
}
# Everything written here is kept: a setup that failed on someone else's PC left nothing to look at (22 Dec 2026).
$logFile = Join-Path $env:TEMP 'NotSkynetInstall.log'
if (-not $Check) { try { Start-Transcript -LiteralPath $logFile -Force | Out-Null } catch { } }
# (only what this script itself gives up on: any other error is written and the step after it goes on, as ever)
trap { Write-Host ''; Write-Host "$_" -ForegroundColor Red; if (-not $_.Exception.WasThrownFromThrowStatement) { continue }; Write-Host "Setup stopped there. Run it again and it carries on. All it said is in $logFile" -ForegroundColor Red; exit 1 }
if ($env:NOTSKYNET_INSTALL_NOSTART -eq '1') { $NoStart = $true }      # (through get.ps1 or the setup program, which pass no options on)
# what he builds on: fetched further down when missing (uv brings Python itself; nothing here needs one installed)
function Has($c) { return [bool](Get-Command $c -ErrorAction SilentlyContinue) }
function RefreshPath { $env:Path = (@([Environment]::GetEnvironmentVariable('Path', 'Machine'), [Environment]::GetEnvironmentVariable('Path', 'User'), (Join-Path $env:USERPROFILE '.local\bin'), (Join-Path $env:APPDATA 'npm')) | Where-Object { $_ }) -join ';' }
# a program this PC lacks, with winget (quietly, accepting its source's terms as its own installer would ask)
function Fetch($id, $what) {
    Say "  installing $what ..."
    # (--no-upgrade: a program that is here already is left exactly as it is)
    $out = & winget install --id $id -e --source winget --no-upgrade --silent --accept-source-agreements --accept-package-agreements --disable-interactivity 2>&1
    $script:fetched = "winget: exit code $LASTEXITCODE, $("$(@($out | Where-Object { "$_" -match '\w{3}' }) | Select-Object -Last 1)".Trim())"     # (why, for when it is not there afterwards)
    RefreshPath
}
$fetched = ''
function Quiet($exe, $code) { cmd /c "`"$exe`" -c `"$code`" >nul 2>nul"; return $LASTEXITCODE -eq 0 }
function GetUv {
    if (Has winget) { Fetch 'astral-sh.uv' 'uv' }
    if (-not (Has uv)) { Say "  installing uv (from astral.sh) ..."; & powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex" 2>$null | Out-Null; RefreshPath }
    if (-not (Has uv)) { Say ''; Say 'uv could not be installed. Install it (https://docs.astral.sh/uv/getting-started/installation/), open a new terminal and run this again.'; exit 1 }
}
function Version($exe, $arg) { try { return (& $exe $arg 2>$null | Select-Object -First 1) } catch { return $null } }

Say "Not Skynet setup ($root)"
Say ""
# Two halves in one: the brain, which works alone and with any AI, and the assistant, who lives with it. (Not asked of
# somebody who has him already, nor with nobody there to answer: then it is both.)
if ($env:NOTSKYNET_INSTALL_PARTS -eq 'brain') { $BrainOnly = $true }
elseif (-not $BrainOnly -and -not $Check -and -not $env:NOTSKYNET_INSTALL_PARTS -and $env:NOTSKYNET_SETUP -ne '1' -and -not (Test-Path -LiteralPath (Join-Path $root 'app\node_modules')) -and
        (([Environment]::UserInteractive -and -not [Console]::IsInputRedirected) -or $env:NOTSKYNET_INSTALL_ASK -eq '1')) {
    Say "What do you want?"
    Say "    1  The brain and the assistant: voice, screen and abilities (3 to 6 GB, 10 to 20 minutes)"
    Say "    2  Only the brain: a memory of your own that your AIs share (about 100 MB, a minute)"
    if ((Read-Host "  1 or 2 (Enter for 1)").Trim() -eq '2') { $BrainOnly = $true }
    Say ""
}
# A brain without an assistant is brought to today's names here: ~\Brain is ~\not-skynet-brain, pages is wiki, settings is learning.
# (With one, he does it at his start: app\core\engine\run\moved.js, by the same steps.) What cannot be done now is left for the next time.
function BringBrain($seconds = 20) {
    $was, $new = 'Brain', 'not-skynet-brain' | ForEach-Object { Join-Path $env:USERPROFILE $_ }
    $at = $was, $new | Where-Object { (Test-Path -LiteralPath "$_\pages\me") -or ((Test-Path -LiteralPath "$_\wiki\me") -and (Test-Path -LiteralPath "$_\settings") -and -not (Test-Path -LiteralPath "$_\learning")) } | Select-Object -First 1
    if (-not $at -or $env:BRAIN_HOME -or $env:BRAIN_SETTINGS -or ('Brain\self\settings', 'not-skynet-brain\self\settings', '.notskynet\config', '.aissistant\config' | Where-Object { Test-Path -LiteralPath (Join-Path $env:USERPROFILE "$_\instance.json") })) { return }
    if ($at -eq $was -and (Test-Path -LiteralPath $new)) { Say "  Your brain stays in $was, there is a folder $new already."; return }
    $sets = "$at\learning", "$at\settings" | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    $late = (Get-Date).AddSeconds($seconds); $free = -not ($sets -and (Test-Path -LiteralPath "$sets\run.lock"))
    if (-not $free) { [IO.File]::WriteAllText("$sets\stop", '') }
    # (a file or a folder that a program holds cannot be renamed, not even to its own name)
    while (-not $free) {
        try { [IO.File]::Move("$sets\run.lock", "$sets\run.lock"); $free = $true } catch { if ((Get-Date) -ge $late) { break }; Start-Sleep -Milliseconds 300 }
    }
    if ($sets) { Remove-Item -LiteralPath "$sets\stop" -Force -ErrorAction SilentlyContinue }
    if (-not $free) { Say '  Your brain is reading just now, so its folder keeps its name. Run this again later.'; return }
    $late = (Get-Date).AddSeconds([Math]::Min($seconds, 5)); $todo = @(if ($at -eq $was) { , @($was, $new) }) + @(, @("$new\pages", "$new\wiki")) + @(, @("$new\settings", "$new\learning"))
    foreach ($step in $todo) {
        # (a folder of the new name that is not the real one goes aside, whole: moved.js, aside)
        $key = @{ pages = 'me'; settings = 'settings.json' }[(Split-Path -Leaf $step[0])]
        if ($key -and (Test-Path -LiteralPath (Join-Path $step[0] $key)) -and (Test-Path -LiteralPath $step[1]) -and -not (Test-Path -LiteralPath (Join-Path $step[1] $key))) { try { [IO.Directory]::Move($step[1], "$($step[1])-before-$(Get-Date -Format yyyyMMddHHmmss)") } catch {} }
        if (-not (Test-Path -LiteralPath $step[0]) -or (Test-Path -LiteralPath $step[1])) { continue }
        while ($true) { try { [IO.Directory]::Move($step[0], $step[1]); break } catch { if ((Get-Date) -ge $late) { Say "  $($step[0]) keeps its name for now: a program holds something in it. Run this again later."; return }; Start-Sleep -Milliseconds 300 } }
        # (an AI that is open now would ask the old program, which finds no pages any more)
        if ($step[0] -eq $was) { Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $p = $_; $p.CommandLine -match ' -m brain mcp( |$)' -and ($was, $new | Where-Object { "$($p.ExecutablePath)".StartsWith("$_\engine\", 'OrdinalIgnoreCase') -or "$($p.CommandLine)".TrimStart('"').StartsWith("$_\engine\", 'OrdinalIgnoreCase') }) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue } }
    }
    Say "  Your brain is in $new now."
}
# The brain alone runs from this folder too, in the same venv\: a later setup of the assistant only adds to it.
function OnlyBrain {
    trap { Write-Host "$_" -ForegroundColor Red; continue }      # (its own: the one above would go on after all of this, with the whole assistant)
    $py = Join-Path $root 'venv\Scripts\python.exe'
    $made = (Test-Path -LiteralPath $py) -and (Quiet $py 'import brain.__main__, pypdfium2, openpyxl')
    if ($made) { Ok 'its Python' } else { Todo 'its Python (about 100 MB)' }
    if (Has git) { Ok 'git' } else { Todo 'git' }
    if ($Check) { if ($made -and (Has git)) { exit 0 } else { exit 2 } }
    if (-not (Has git) -and (Has winget)) { Fetch 'Git.Git' 'git' }
    if (-not (Has git)) { Say "git could not be installed ($fetched). Install it from https://git-scm.com, open a new terminal and run this again."; exit 1 }
    if (-not $made) {
        if (-not (Has uv)) { GetUv }
        Say '  making its Python ...'
        if (-not (Test-Path -LiteralPath $py)) { & uv venv --quiet --python 3.12 (Join-Path $root 'venv') }
        # what reads a PDF and an Excel file, in the versions he was tested with too; the rest needs nothing but Python and git
        $lock = Get-Content -Raw -LiteralPath (Join-Path $root 'uv.lock')
        $pkgs = @('pypdfium2', 'openpyxl', 'et-xmlfile' | ForEach-Object { "$_==" + [regex]::Match($lock, "name = `"$_`"\r?\nversion = `"([^`"]+)`"").Groups[1].Value })
        & uv pip install --quiet --python $py @pkgs
        # (`python -m brain` from any folder)
        if (Test-Path -LiteralPath $py) { & $py (Join-Path $root 'app\core\engine\settings\notskynet_paths.py') | Out-Null }
        if (-not (Quiet $py 'import brain.__main__, pypdfium2, openpyxl')) { Say 'Its Python could not be made. What uv said is above.'; exit 1 }
    }
    $env:PYTHONUTF8 = '1'
    BringBrain
    & $py -m brain start
    if ($LASTEXITCODE -ne 0) { exit 1 }
    & $py -m brain replug --as app
    # (the program an older version laid beside the pages: gone when no AI goes by it any more; what is held goes the next time)
    $old = Join-Path $env:USERPROFILE 'not-skynet-brain\engine'
    if ($LASTEXITCODE -eq 0 -and ((Test-Path -LiteralPath "$old\brain") -or (Test-Path -LiteralPath "$old\venv"))) { try { [IO.Directory]::Delete($old, $true) } catch {} }
    # its program: now, and at every sign-in
    $run = Join-Path $root 'venv\Scripts\pythonw.exe'
    $lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Brain.lnk'
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    if ($NoStartup) { if ((Test-Path -LiteralPath $lnk) -and ($s.TargetPath -eq $run -or $s.TargetPath -match '\\(engine|app\\wiki\\brain)\\venv\\Scripts\\pythonw\.exe$')) { Remove-Item -LiteralPath $lnk; Say '  it no longer starts by itself' } }
    else {
        $s.TargetPath = $run; $s.Arguments = '-m brain run'; $s.WorkingDirectory = $root; $s.Description = 'Reads what you say to your AIs, once a day'; $s.Save()
        Say '  it starts by itself when you sign in to Windows'
        if ($env:BRAIN_HOME -and -not [Environment]::GetEnvironmentVariable('BRAIN_HOME', 'User')) { Say "  Your pages are in $env:BRAIN_HOME: set BRAIN_HOME in Windows for your account, or it looks in the usual place then." }
    }
    if (-not $NoStart) {
        # (one that runs goes on with the code it began with: it is told to stop first, and waited for a little)
        & $py -c "import sys, time; from brain import health, settings; stop = settings.folder() / 'stop'; on = health.running(); on and stop.write_text(''); late = time.time() + 20`nwhile on and time.time() < late: time.sleep(1); on = health.running()`non and stop.unlink(missing_ok=True); sys.exit(int(on))"
        if ($LASTEXITCODE -eq 0) { Start-Process -FilePath $run -ArgumentList '-m', 'brain', 'run' -WorkingDirectory $root; Say '  it runs' }
        else { Say '  it is reading just now, so the one from before goes on. Run this again later to have the new one.' }
    }
    Say ''
    Say "It runs from this folder ($root): keep it where it is."
    Say 'Next, connect the AI you use, so that the brain learns from it and it can look things up there:'
    Say "  & `"$py`" -m brain plug claude-code"
    Say "Codex, OpenCode and others, and which AI reads for it: $(Join-Path $root 'app\core\memory\brain\README.md')"
    exit 0
}
if ($BrainOnly) { OnlyBrain; exit 1 }
Say "1. What this PC has"
# (where npm and uv put what they install: on the search path of every new terminal, but not yet of the one that
# installed Node.js or uv a moment ago)
$env:Path = (@($env:Path, (Join-Path $env:APPDATA 'npm'), (Join-Path $env:USERPROFILE '.local\bin')) | Where-Object { $_ }) -join ';'
$needUv = -not (Has uv)
if ($needUv) { Say "  note     uv was not found: it is fetched if his Python environment has to be made (it brings Python itself)" } else { Ok "uv" }
$nv = Version 'node' '--version'
$needNode = -not ($nv -match 'v(\d+)\.' -and [int]$Matches[1] -ge 18)
if ($needNode) { Todo "Node.js 18 or newer" } else { Ok "Node.js $nv" }
# git: he was cloned with it, and "update yourself" needs it
$needGit = -not (Has git)
if ($needGit) { Todo "git (he runs without it, but cannot make you a brain or update himself)" } else { Ok "git" }
# a harness: what does the thinking
$harnesses = @(
    @{ id = 'claude-code'; cmd = 'claude'; label = 'Claude Code'; pkg = '@anthropic-ai/claude-code'; signin = 'claude auth login'; status = 'claude auth status'; needs = 'a paid Claude plan, Pro or Max: a free account does not work' },
    @{ id = 'codex'; cmd = 'codex'; label = 'Codex'; pkg = '@openai/codex'; signin = 'codex login'; status = 'codex login status'; needs = 'a ChatGPT plan' },
    @{ id = 'opencode'; cmd = 'opencode'; label = 'OpenCode'; pkg = 'opencode-ai'; signin = 'opencode auth login'; needs = 'free models, or a provider of your own' }
)
$have = @($harnesses | Where-Object { Has $_.cmd })
$needHarness = $have.Count -eq 0
if ($needHarness) { Todo "a harness (what does his thinking): Claude Code, Codex or OpenCode" }
else { foreach ($h in $have) { Ok "$($h.label) ($((Get-Command $h.cmd).Source)); it must be signed in: run '$($h.signin)' once if you never have" } }
if ($Harness -and -not ($harnesses | Where-Object { $_.id -eq $Harness })) { Bad "-Harness must be claude-code, codex or opencode." }
if ($needNode -and -not (Has winget)) { Bad "Node.js 18 or newer was not found, and neither was winget to fetch it with. Install Node.js from https://nodejs.org/, open a new terminal and run this again." }
# a browser for his windows (the screen, pop-ups)
$browser = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Google\Chrome\Application\chrome.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
if ($browser) { Ok "a browser for his windows" } else { Bad "Microsoft Edge or Google Chrome is needed for his windows." }
# the graphics card and the memory decide which voice and hearing he uses (he adapts by himself afterwards)
$gpu = $null; $gpuGb = 0
# (an error line from nvidia-smi is not a card: its exit code and a real number of megabytes decide)
try { $out = & nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits 2>$null; $code = $LASTEXITCODE; $g = $out | Select-Object -First 1; $mb = 0; if ($code -eq 0 -and $g -and [int]::TryParse((($g -split ',')[-1]).Trim(), [ref]$mb) -and $mb -gt 0) { $gpu = ($g -split ',')[0].Trim(); $gpuGb = [math]::Round($mb / 1024, 1) } } catch {}
$ramGb = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)
if ($gpu) { Ok "graphics card: $gpu, $gpuGb GB" } else { Ok "no NVIDIA graphics card: everything runs on the processor" }
Ok "memory: $ramGb GB"
$roomGb = 99; try { $roomGb = [math]::Floor((Get-Item -LiteralPath $root).PSDrive.Free / 1GB) } catch { }
if ($ramGb -lt 7) { Bad "Not Skynet needs about 8 GB of memory; this PC has $ramGb GB." }     # (an 8 GB PC reports a little less)

Say ""
Say "2. What the assistant has here"
$venvPy = Join-Path $root 'venv\Scripts\python.exe'
$modelDir = if (Test-Path -LiteralPath (Join-Path $root 'model')) { 'model' } else { 'downloads\model' }     # (the first: where it lay until 29 Dec 2026; he moves it when he starts)
$models = @(
    @{ file = "$modelDir\kokoro-v1.0.onnx"; mb = 311; url = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx'; what = 'his voice (Kokoro)' },
    @{ file = "$modelDir\voices-v1.0.bin"; mb = 27; url = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin'; what = "his voice's voices" },
    @{ file = "$modelDir\spk.onnx"; mb = 25; url = 'https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/wespeaker_en_voxceleb_resnet34.onnx'; what = 'the voiceprint model (so only you can interrupt him)' }
)
$needVenv = -not (Test-Path -LiteralPath $venvPy)
if ($needVenv) { Todo "his Python environment (venv\)" } else { Ok "his Python environment" }
$needPkgs = $true
if (-not $needVenv) { $needPkgs = -not (Quiet $venvPy 'import faster_whisper, openwakeword, kokoro_onnx, sherpa_onnx, sounddevice, numpy, psutil, pystray, PIL, pyautogui, webview, pywinauto, pycaw, comtypes, pypdfium2, openpyxl') }
if ($needPkgs) { Todo "his Python packages" } else { Ok "his Python packages" }
$needCuda = $false
if ($gpu -and -not $needVenv) { $needCuda = -not (Quiet $venvPy 'import nvidia.cublas, nvidia.cudnn') } elseif ($gpu) { $needCuda = $true }
if ($gpu) { if ($needCuda) { Todo "speech recognition on the graphics card (two NVIDIA libraries)" } else { Ok "speech recognition on the graphics card" } }
$needModels = @($models | Where-Object { -not (Test-Path -LiteralPath (Join-Path $root $_.file)) -or (Get-Item -LiteralPath (Join-Path $root $_.file)).Length -lt ($_.mb * 900KB) })
foreach ($m in $models) { if ($needModels -contains $m) { Todo "$($m.what): $($m.mb) MB" } else { Ok $m.what } }
$needNpm = -not (Test-Path -LiteralPath (Join-Path $root 'app\node_modules\node-pty'))
$wakeDir = Join-Path $root 'venv\Lib\site-packages\openwakeword\resources\models'
# a venv that borrows its packages (a change's worktree) keeps openwakeword elsewhere: ask its Python where it is
if (-not $needPkgs -and -not $needVenv) {
  $owDir = (& $venvPy -c "import os, openwakeword; print(os.path.dirname(openwakeword.__file__))" 2>$null | Select-Object -Last 1)
  if ($owDir -and (Test-Path -LiteralPath $owDir)) { $wakeDir = Join-Path $owDir 'resources\models' }
}
$needWake = -not ((Test-Path -LiteralPath (Join-Path $wakeDir 'hey_mycroft_v0.1.onnx')) -and (Test-Path -LiteralPath (Join-Path $wakeDir 'silero_vad.onnx')))
if ($needWake) { Todo 'the wake word and voice-activity models, a few MB' } else { Ok 'the wake word models' }
if ($needNpm) { Todo "the app's packages (app\node_modules)" } else { Ok "the app's packages" }
# what turns speech into words (app\features\ears\speechmodel.py): in the user's profile, so it can be here before his Python is
$speechTool = Join-Path $root 'app\features\ears\speechmodel.py'
# (the @( ) is around the whole if: a list of one that an if hands back is text, which @speechArgs passes letter by letter)
$speechArgs = @(if ($gpu) { '--card' })
$needSpeech = $true
if (-not $needPkgs -and -not $needVenv) { & $venvPy $speechTool @speechArgs --check 2>$null | Out-Null; $needSpeech = $LASTEXITCODE -ne 0 }
if ($needSpeech) { Todo "his speech model, $(if ($gpu) { '2 GB' } else { '0.5 GB' })" } else { Ok 'his speech model' }
$needGb = if ($gpu) { 6 } else { 3 }
if (($needVenv -or $needNpm) -and $roomGb -lt $needGb + 1) { Bad "Setup needs about $needGb GB of disk; $roomGb GB are free where Not Skynet is." }

Say ""
Say "3. How he will run on this PC"
if ($gpu -and $gpuGb -ge 6) { Say "  Hearing on the graphics card (the big, accurate model). Voice: Kokoro at first; at a first setup his natural voice (Chatterbox, about 11 GB of disk) can be added in the background, and he says when it is ready (you are asked; -NoNaturalVoice leaves it out). By hand: venv\Scripts\python.exe app\features\voice\engines\setup_chatterbox.py install" }
elseif ($gpu) { Say "  Hearing on the graphics card, voice Kokoro. The natural voice needs about 6 GB of graphics memory; this card has $gpuGb GB." }
else { Say "  Hearing and voice on the processor (the small speech model and Kokoro). It works; an NVIDIA graphics card makes hearing faster and more accurate." }
if ($ramGb -lt 16) { Say "  With $ramGb GB of memory he lets go of his models whenever he is not being used." }

if ($problems.Count) { Say ""; Say "Fix the problems above first; nothing was changed."; exit 1 }
$needEnv = $needVenv -or $needPkgs -or ($gpu -and $needCuda)
$missing = $needNode -or $needHarness -or $needVenv -or $needPkgs -or ($gpu -and $needCuda) -or $needModels.Count -or $needNpm -or $needWake -or $needSpeech
if ($Check) { Say ""; Say "Check only: nothing was changed."; if ($missing) { exit 2 } else { exit 0 } }     # 0: complete, 2: something to install, 1: a problem
if ($needModels.Count -and -not (Has curl.exe)) { Say ''; Say 'curl.exe was not found (Windows 10 from 2018 on has it): update Windows, or put the model files in downloads\model\ by hand (docs\DETAILS.md, Installing by hand, step 3).'; exit 1 }

# ---- the questions, all of them, before anything is fetched: after this it can be left alone ----
# What the assistant is called, and the wake word that goes with the name (app\features\ears\wakesetup.py). Asked once, at a
# first setup with someone at the keyboard; never when this runs unattended, and not again once a name is chosen.
. (Join-Path $root 'app\core\engine\run\home.ps1')      # which folder is theirs, and where each part of it is
$homeDir = $inst; $setDir = Join-Path $inst $(if ($one) { 'self\settings' } else { 'config' })
$chosen = $false
try { $chosen = [bool]((Get-Content -Raw -LiteralPath (Join-Path $setDir 'profile.json') -ErrorAction Stop | ConvertFrom-Json).assistant) } catch { }
$attended = ([Environment]::UserInteractive -and -not [Console]::IsInputRedirected) -or $env:NOTSKYNET_INSTALL_ASK -eq '1'     # (the second: for trying the questions with answers piped in)
# (20 Dec 2026: his name was asked here, in a terminal, before the person had heard a word from him. He asks for it
# himself at their first meeting (the first-awakening skill); -Name still gives one from this line.)
# What it takes, said before anything is fetched. (22 Dec 2026: that a free Claude account will not do was learnt at the
# sign-in, twenty minutes later.)
if ($missing) {
    Say ""
    Say "  What this takes: about $needGb GB of disk on a PC that has nothing of it yet, and 10 to 20 minutes, mostly waiting."
    if ($needHarness) { Say "  He thinks with a service of yours: Claude (a paid plan, Pro or Max; a free account does not work), Codex (a ChatGPT plan), or OpenCode (has free models)." }
}
if ($needHarness -and -not $Harness) {
    $Harness = 'claude-code'
    # (20 Dec 2026: the setup program asks this in its own window, and hands the answer over here)
    if ($env:NOTSKYNET_INSTALL_HARNESS -and ($harnesses | Where-Object { $_.id -eq $env:NOTSKYNET_INSTALL_HARNESS })) { $Harness = $env:NOTSKYNET_INSTALL_HARNESS }
    elseif ($attended) {
        Say ""
        Say "  What should he think with?"
        $n = 0; foreach ($h in $harnesses) { $n++; Say "    $n  $($h.label) ($($h.needs))" }
        $a = (Read-Host "  1, 2 or 3 (Enter for 1)").Trim()
        if ($a -match '^[123]$') { $Harness = $harnesses[[int]$a - 1].id }
    }
}
# His natural voice: 11 GB is asked about, not only announced. (22 Dec 2026. With nobody to ask it is added, as before.)
$voiceFreeGb = 0; try { $voiceFreeGb = [math]::Floor((Get-Item -LiteralPath $(if (Test-Path -LiteralPath $homeDir) { $homeDir } else { $env:USERPROFILE })).PSDrive.Free / 1GB) } catch { }
if ($env:NOTSKYNET_INSTALL_VOICE -eq '0') { $NoNaturalVoice = $true }     # (the setup program's own question)
elseif ($attended -and $env:NOTSKYNET_INSTALL_VOICE -ne '1' -and -not $NoNaturalVoice -and -not $chosen -and $gpu -and $gpuGb -ge 6 -and $ramGb -ge 12 -and $voiceFreeGb -ge 20) {
    Say ""
    if ((Read-Host "  Your graphics card can give him a much more natural voice: 11 GB more, fetched in the background later. Add it? (Enter for yes, n for no)").Trim() -match '^n') { $NoNaturalVoice = $true }
}

Say ""
Say "4. Installing what is missing"
if ($needGit -and (Has winget)) { Fetch 'Git.Git' 'git' }
if ($needGit -and -not (Has git)) { Say "  (git was not installed ($fetched): he runs without it, but cannot make you a brain or update himself)" }
if ($needNode) { Fetch 'OpenJS.NodeJS.LTS' 'Node.js' }
Progress 4 'the tools he needs'
if (-not (Has npm)) { Say ''; if ($needNode) { Say "Node.js could not be installed ($fetched)." }; Say 'npm was not found (it comes with Node.js): install Node.js from https://nodejs.org/, open a new terminal and run this again.'; exit 1 }
if ($needUv -and $needEnv) {
    GetUv
}
# The slow parts at once: the models download and the app's packages install while uv makes the Python environment.
New-Item -ItemType Directory -Force -Path (Join-Path $root $modelDir) | Out-Null
$downloads = @()
foreach ($m in $needModels) {
    $dest = Join-Path $root $m.file
    Say "  downloading $($m.what), $($m.mb) MB ..."
    $downloads += @{ m = $m; dest = $dest; tmp = "$dest.part"; p = (Start-Process curl.exe -ArgumentList @('-L', '--fail', '--silent', '--show-error', '-o', "`"$dest.part`"", $m.url) -WindowStyle Hidden -PassThru) }
}
# His packages, as uv names them on its way ("Downloading numpy (12.0MiB)", " Downloaded numpy"), and the files above.
$uvLog = Join-Path $env:TEMP 'NotSkynetInstall-uv.log'
function Fetched {
    $got = 0.0; $all = 0.0; $size = @{}
    foreach ($d in $downloads) { $all += $d.m.mb; $f = if (Test-Path -LiteralPath $d.tmp) { $d.tmp } else { $d.dest }; if (Test-Path -LiteralPath $f) { $got += (Get-Item -LiteralPath $f).Length / 1MB } }
    if (Test-Path -LiteralPath $uvLog) {
        foreach ($l in @(Get-Content -LiteralPath $uvLog -ErrorAction SilentlyContinue)) {
            if ($l -match '^\s*Downloading (\S+) \(([\d.]+)([KMG])iB\)') { $mb = [double]::Parse($Matches[2], [Globalization.CultureInfo]::InvariantCulture) * @{ K = 1 / 1024; M = 1; G = 1024 }[$Matches[3]]; $size[$Matches[1]] = $mb; $all += $mb }
            elseif ($l -match '^\s*Downloaded (\S+)' -and $size.ContainsKey($Matches[1])) { $got += $size[$Matches[1]] }
        }
    }
    if ($all -gt 0) { Progress (5 + 50 * [math]::Min(1.0, $got / $all)) "his voice and his Python packages: $([int]$got) of $([int]$all) MB" }
}
# uv, waited for with a sign of life; what it wrote is shown when it fails
function RunUv {
    $list = @($args | ForEach-Object { $_ } | ForEach-Object { if ("$_" -match '\s') { "`"$_`"" } else { "$_" } })
    $p = Start-Process (Get-Command uv -CommandType Application | Select-Object -First 1).Source -ArgumentList $list -WorkingDirectory $root -NoNewWindow -PassThru -RedirectStandardError $uvLog -RedirectStandardOutput "$uvLog.out"
    $null = $p.Handle                                      # (without it Windows PowerShell forgets the exit code)
    while (-not $p.WaitForExit(1500)) { Fetched }
    $script:uvCode = $p.ExitCode
    if ($p.ExitCode -ne 0) { Get-Content -LiteralPath $uvLog -Tail 6 -ErrorAction SilentlyContinue | ForEach-Object { Say "    $_" } }
}
$npmJob = $null
if ($needNpm) {
    Say "  installing the app's packages ..."
    # (npm ci: exactly what package-lock.json names, and the file itself is left as it came)
    $npmJob = Start-Process cmd.exe -ArgumentList '/c', 'npm ci --no-fund --no-audit --loglevel=error' -WorkingDirectory (Join-Path $root 'app') -WindowStyle Hidden -PassThru
}
if ($needEnv) {
    Say "  making his Python environment (venv\) ..."
    $env:UV_PROJECT_ENVIRONMENT = 'venv'
    # the versions he was last tested with (uv.lock). A new environment gets the Python he is tested on; one that is
    # already there keeps its own, and whatever else was put into it.
    # (22 Dec 2026: --inexact reached uv one letter at a time, so mending an install always ended in the newest versions)
    $how = @(if ($needVenv) { '--python', '3.12' } else { '--inexact' })
    $card = @(if ($gpu) { '--group', 'gpu' })
    RunUv sync --frozen @how @card
    if ($uvCode -ne 0 -and $gpu) {
        Say "  (the NVIDIA libraries for speech recognition did not install: he will hear on the processor instead, and can be given the card later)"
        RunUv sync --frozen @how
    }
    if ($uvCode -ne 0) {
        # the tested versions do not all exist for this PC: the newest that fit (pyproject.toml), into the same place
        Say "  (the tested versions do not all fit this PC: taking the newest instead)"
        if (-not (Test-Path -LiteralPath $venvPy)) { RunUv venv venv --python 3.12 }
        RunUv pip install --python $venvPy -r pyproject.toml
        if ($uvCode -ne 0) { throw "uv could not install his Python packages (see the lines above)" }
    }
}
foreach ($d in $downloads) {
    while (-not $d.p.WaitForExit(1500)) { Fetched }
    if ($d.p.ExitCode -ne 0 -or -not (Test-Path $d.tmp) -or (Get-Item $d.tmp).Length -lt ($d.m.mb * 900KB)) { Remove-Item $d.tmp -ErrorAction SilentlyContinue; throw "could not download $($d.m.file) from $($d.m.url)" }
    Move-Item -Force $d.tmp $d.dest
}
if ($needWake) {
    Say "  downloading the wake word models ..."
    cmd /c "`"$venvPy`" -c `"import openwakeword.utils as u; u.download_models(['hey_mycroft_v0.1'])`" >nul 2>nul"
    if ($LASTEXITCODE -ne 0) { Say "  (that failed: he fetches them himself the first time he starts)" }
}
Progress 55 'his Python packages'
# What turns speech into words: fetched here, where it can be watched. (22 Dec 2026: it came by itself at the first start,
# after "Done": he was deaf for minutes with nothing on the screen to say why.)
if ($needSpeech) {
    Say "  downloading his speech model ($(if ($gpu) { '2 GB' } else { '0.5 GB' })) ..."
    $before = 0; $last = ''; $whole = if ($gpu) { 2110 } else { 490 }
    & $venvPy $speechTool @speechArgs 2>$null | ForEach-Object {
        if ("$_" -match '^(\d+) / (\d+) / (.+)$') {
            if ($last -and $last -ne $Matches[3]) { $before += $lastAll }
            $last = $Matches[3]; $lastAll = [int]$Matches[2]; $now = $before + [int]$Matches[1]
            Progress (55 + 37 * [math]::Min(1.0, $now / $whole)) "his speech model: $now of about $whole MB"
        } else { Say "  $_" }
    }
    $needSpeech = $LASTEXITCODE -ne 0
    if ($needSpeech) { Say "  (that failed: he fetches it himself when he starts, and hears you once it is there)" }
}
Progress 92 'the last pieces'
Say "  letting his Python parts find each other ..."
& $venvPy (Join-Path $root 'app\core\engine\settings\notskynet_paths.py') | Out-Null
$wakeSetup = Join-Path $root 'app\features\ears\wakesetup.py'
if ($Name) { & $venvPy $wakeSetup --name $Name } else { & $venvPy $wakeSetup }
if ($LASTEXITCODE -eq 1) { Say "  (that is not a name: the assistant keeps its current one. Change it later with: venv\Scripts\python.exe app\features\ears\wakesetup.py --name <name>)" }
$assistant = (& $venvPy -c "import notskynet_paths as P; print(P.assistant())" 2>$null | Select-Object -Last 1)
if (-not $assistant) { $assistant = 'the assistant' }
if ($npmJob) { $npmJob.WaitForExit(); if ($npmJob.ExitCode -ne 0) { throw "npm could not install the app's packages (run 'npm ci' in app\ to see why)" } }
# what does his thinking, when this PC had none
$got = $null
if ($needHarness) {
    $got = $harnesses | Where-Object { $_.id -eq $Harness } | Select-Object -First 1
    Say "  installing $($got.label) ..."
    Progress 95 $got.label
    cmd /c "npm install -g --no-fund --no-audit --loglevel=error $($got.pkg) >nul"
    RefreshPath
    if (-not (Has $got.cmd)) { Say "  (that failed. Install it yourself with: npm install -g $($got.pkg))"; $got = $null }
    # ...and a new assistant starts on it (one that has settings already keeps them: he moves to a harness he finds by himself)
    $setFile = Join-Path $setDir 'settings.json'
    if ($got -and -not (Test-Path -LiteralPath $setFile)) {
        New-Item -ItemType Directory -Force -Path (Split-Path $setFile) | Out-Null
        [IO.File]::WriteAllText($setFile, "{`n  `"harness`": `"$($got.id)`"`n}`n")
    }
}
if (-not $NoShortcut) {
    $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Not Skynet.lnk'
    # (the shortcut under the product's earlier name goes: two icons for one program otherwise)
    $was = Join-Path ([Environment]::GetFolderPath('Desktop')) 'AIssistant.lnk'; if (Test-Path -LiteralPath $was) { Remove-Item -LiteralPath $was -Force }
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
    $s.TargetPath = Join-Path $env:WINDIR 'System32\wscript.exe'; $s.Arguments = "`"$(Join-Path $root 'start.vbs')`""
    $s.WorkingDirectory = $root; $ico = Join-Path $root 'app\features\screen\shortcut.ico'; if (Test-Path $ico) { $s.IconLocation = $ico }
    $s.Save()
    Say "  a shortcut is on your desktop"
}
$startLnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Not Skynet.lnk'
$wasStart = Join-Path ([Environment]::GetFolderPath('Startup')) 'AIssistant.lnk'
if (Test-Path -LiteralPath $wasStart) { if (-not (Test-Path -LiteralPath $startLnk)) { Move-Item -LiteralPath $wasStart -Destination $startLnk -Force } else { Remove-Item -LiteralPath $wasStart -Force } }
if ($NoStartup) { if (Test-Path -LiteralPath $startLnk) { Remove-Item -LiteralPath $startLnk -Force; Say "  he no longer starts with Windows" } }
elseif ($Startup) {
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($startLnk)
    $s.TargetPath = Join-Path $env:WINDIR 'System32\wscript.exe'; $s.Arguments = "`"$(Join-Path $root 'start.vbs')`""
    $s.WorkingDirectory = $root; $ico = Join-Path $root 'app\features\screen\shortcut.ico'; if (Test-Path $ico) { $s.IconLocation = $ico }
    $s.Save()
    Say "  he starts when you sign in to Windows (install.ps1 -NoStartup to undo)"
}
# In Windows' list of installed apps, so he is removed where every program is (uninstall.ps1). Not for a setup
# with a home of its own (NOTSKYNET_HOME: a trial beside the real one must not take the real one's entry).
if (-not $env:NOTSKYNET_HOME) {
    try {
        $key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\NotSkynet'
        New-Item -Path $key -Force | Out-Null
        $ver = ''; try { $ver = (Get-Content -LiteralPath (Join-Path $root 'VERSION') -TotalCount 1).Trim() } catch { }
        $vals = @{ DisplayName = 'Not Skynet'; DisplayVersion = $ver; Publisher = 'Not Skynet'; InstallLocation = $root; DisplayIcon = (Join-Path $root 'app\features\screen\shortcut.ico')
            UninstallString = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $root 'uninstall.ps1')`"" }
        foreach ($k in $vals.Keys) { Set-ItemProperty -LiteralPath $key -Name $k -Value $vals[$k] }
        Set-ItemProperty -LiteralPath $key -Name NoModify -Value 1 -Type DWord; Set-ItemProperty -LiteralPath $key -Name NoRepair -Value 1 -Type DWord
    } catch { }
}
# His natural voice, by itself: on a card and a disk that can hold it, at a first setup, the app installs it in the
# background after it has started (app\features\voice\autovoice.js reads this note) and switches to it when it speaks.
if (-not $NoNaturalVoice -and -not $chosen -and $gpu -and $gpuGb -ge 6 -and $ramGb -ge 12) {
    $freeGb = $voiceFreeGb
    $cbDir = Join-Path $homeDir 'state\voice-engines'
    if ($freeGb -ge 20 -and -not (Test-Path -LiteralPath (Join-Path $cbDir 'chatterbox\Scripts\python.exe')) -and -not (Test-Path -LiteralPath (Join-Path $root 'downloads\voice-engines\chatterbox\Scripts\python.exe'))) {
        New-Item -ItemType Directory -Force -Path $cbDir | Out-Null
        [IO.File]::WriteAllText((Join-Path $homeDir 'state\voice-engines\auto.json'), "{`"wanted`": true}`n")
        Say "  his natural voice (about 11 GB) is added in the background once he runs: he tells you when it is ready"
    } elseif ($freeGb -lt 20) { Say "  (his natural voice needs about 11 GB of disk and is left out: $freeGb GB are free)" }
}
Say ""
Say "The health check (any time: venv\Scripts\python.exe app\core\engine\run\doctor.py)"
& $venvPy (Join-Path $root 'app\core\engine\run\doctor.py') --only product,models,harness,hearing,voice,helpers,instance,brain,screen,guard
Say ""
Say "Done in $([int]((Get-Date) - $began).TotalSeconds) seconds. Start him with the desktop shortcut or start.vbs. Say 'Hey $assistant' whenever you want him: the first time he introduces himself and asks what he needs to know."
if ($needSpeech) { Say "The very first start takes a few minutes: he downloads his speech model. His screen and tray icon appear at once; he hears you once that is done." }
Say "If he does not hear his name, press Ctrl+Alt+J: he listens at once. If he stays silent, see 'When something is wrong' in docs\HELP.md."
# (20 Dec 2026: with the setup program a person is there though no terminal is: the sign-in window opens for them too)
$present = $attended -or $env:NOTSKYNET_SETUP -eq '1'
# ---- signing in ----
# (22 Dec 2026: the window opened and he started in the same moment, so his first words failed before anyone had signed
# in; the window was a whole Claude Code session in the product's folder; and a harness that was here already but not
# signed in was only mentioned in a list. Now: only the sign-in, in the person's own folder, waited for.)
# $true or $false, or $null when it cannot be told
function SignedIn($h) {
    if (-not $h.status) { return $null }
    $p = Start-Process cmd.exe -ArgumentList '/c', "$($h.status) >nul 2>nul <nul" -WindowStyle Hidden -PassThru
    $null = $p.Handle                                      # (without it Windows PowerShell forgets the exit code)
    if (-not $p.WaitForExit(20000)) { cmd /c "taskkill /F /T /PID $($p.Id) >nul 2>nul"; return $null }
    if ($p.ExitCode -eq 0) { return $true } elseif ($p.ExitCode -eq 1) { return $false } else { return $null }
}
$set = $null; try { $set = Get-Content -Raw -LiteralPath (Join-Path $setDir 'settings.json') -ErrorAction Stop | ConvertFrom-Json } catch { }
$mind = $got
if (-not $mind) { $mind = @(@($have | Where-Object { $set -and $_.id -eq $set.harness }) + @($have | Where-Object { $_.id -eq 'claude-code' }) + $have) | Select-Object -First 1 }
# (Claude Code on another provider has that provider's key, and no login)
$ownKey = $mind -and $mind.id -eq 'claude-code' -and $set -and $set.'claude-code' -and $set.'claude-code'.provider -and $set.'claude-code'.provider -ne 'claude'
if ($mind -and -not $ownKey) {
    $in = SignedIn $mind
    if ($in -eq $false -or ($got -and $in -ne $true)) {
        if ($present -and -not $NoStart) {
            Say "One thing is yours: sign in to $($mind.label) ($($mind.needs)). A window for that is opening now."
            $w = Start-Process cmd.exe -ArgumentList '/c', "$($mind.signin) || pause" -WorkingDirectory $env:USERPROFILE -PassThru
            if ($mind.status) {
                Say "  waiting for you to sign in (he starts by himself after ten minutes if you leave it for later) ..."
                $null = $w.WaitForExit(600000)
                if ((SignedIn $mind) -eq $true) { Say "Signed in to $($mind.label)." }
                else { Say "Not signed in yet: run '$($mind.signin)' in a terminal when you are ready. He waits for it, and introduces himself then." }
            }
        } else { Say "One thing is yours: sign in to $($mind.label) ($($mind.needs)). Run '$($mind.signin)' in a terminal; he answers once that is done." }
    }
}
# ---- signed in ----
if (-not $NoStart) { Start-Process (Join-Path $env:WINDIR 'System32\wscript.exe') -ArgumentList "`"$(Join-Path $root 'start.vbs')`"" }
