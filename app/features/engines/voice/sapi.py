"""Windows' own voice, as an engine: "voiceEngine": "sapi", or "sapi:Microsoft Zira Desktop" for one voice by name.

Nothing to download: it is the speech synthesiser every Windows has (System.Speech). It sounds like one, and every
line starts a PowerShell, so it is slow to its first word; it is here as the smallest whole engine (the contract is
app/features/engines/README.md) and for a PC where nothing else can speak. 19 Dec 2026."""
import base64
import json
import subprocess

from engines import EngineError          # app/core

RATE = 22050
# What is to be said never goes on a command line: it is read from the input, base64 of its UTF-8.
SCRIPT = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$in = [Console]::In.ReadToEnd() | ConvertFrom-Json
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
if ($in.voice) { $s.SelectVoice([string]$in.voice) }
$s.Rate = [int]$in.rate
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo([int]$in.hz, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$ms = New-Object System.IO.MemoryStream
$s.SetOutputToAudioStream($ms, $fmt)
$s.Speak([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([string]$in.text)))
$s.SetOutputToNull()
[Console]::Out.Write([Convert]::ToBase64String($ms.ToArray()))
"""


def speak(text, speed=1.0, option=""):
    ask = {"text": base64.b64encode(str(text).encode("utf-8")).decode("ascii"), "voice": str(option or ""), "hz": RATE,
           "rate": max(-10, min(10, round((float(speed) - 1.0) * 10)))}        # its own scale: -10 slowest, 10 fastest
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", SCRIPT], input=json.dumps(ask), capture_output=True, text=True,
                           timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise EngineError(f"Windows' voice did not answer ({type(e).__name__})") from None
    if r.returncode != 0:
        raise EngineError("Windows' voice could not say it (" + ((r.stderr or "").strip().splitlines() or ["no reason given"])[0][:120] + ")")
    try:
        return base64.b64decode(r.stdout.strip()), RATE
    except ValueError:
        raise EngineError("Windows' voice sent no sound") from None
