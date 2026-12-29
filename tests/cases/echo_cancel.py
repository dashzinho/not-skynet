"""23 Nov 2026: Assistant's own voice came back through the speakers into the microphone as loudly as the person's, so
the listener transcribed the microphone twice a second while he talked and compared words to tell the two apart (1,235
such transcriptions in two days, on the graphics card his voice is made on). With echo cancellation (ears/echo.py,
WebRTC's canceller) the voice sends what it plays to the ears and it is taken out of the microphone first. Optional:
"echoCancel": true and the livekit package; otherwise the microphone is used as it is."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")

SIM = r"""
import json, os, socket, sys, time
import numpy as np
sys.path.insert(0, sys.argv[1])
import echo
out = {"wanted": echo.wanted()}
events = []
e = echo.Echo(lambda name, **kw: events.append((name, kw)))
out["ok"], out["why"] = e.ok, e.why
if e.ok:
    R = 16000; rng = np.random.default_rng(3)
    t = np.arange(R * 10) / R
    # "his voice": a moving tone with bursts, at the voice's own rate (24 kHz blocks of 480, as the daemon plays them)
    far24 = (0.4 * np.sin(2 * np.pi * (180 + 60 * np.sin(2 * np.pi * 0.7 * np.arange(24000 * 10) / 24000)) * np.arange(24000 * 10) / 24000) * (np.sin(2 * np.pi * 2.5 * np.arange(24000 * 10) / 24000) > -0.3)).astype(np.float32)
    far24 += 0.1 * rng.standard_normal(len(far24)).astype(np.float32) * (np.abs(far24) > 0)
    far16 = np.interp(np.arange(R * 10) * 1.5, np.arange(len(far24)), far24).astype(np.float32)
    ir = np.zeros(int(R * 0.2), np.float32); ir[int(R * 0.06)] = 0.7; ir[int(R * 0.09)] = 0.25; ir[int(R * 0.13)] = -0.1
    mic = np.convolve(far16, ir)[: len(far16)] + 0.002 * rng.standard_normal(len(far16)).astype(np.float32)
    near = (0.3 * np.sin(2 * np.pi * 440 * t[: R * 2]) * (np.sin(2 * np.pi * 3 * t[: R * 2]) > 0)).astype(np.float32)
    mic[R * 6:R * 8] += near                                  # someone talks over it from 6 s to 8 s
    mic16 = (np.clip(mic, -1, 1) * 32767).astype(np.int16)
    port = int(open(echo.PORT_FILE).read()); tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    res = np.zeros_like(mic16); x = np.arange(480)
    for i in range(0, len(mic16) - 1280 + 1, 1280):           # the microphone comes in 80 ms chunks; the voice plays 20 ms blocks
        j = i * 3 // 2
        for k in range(j, j + 1920, 480):
            blk = far24[k:k + 480]
            if len(blk) == 480:
                tx.sendto((np.interp(np.arange(320) * 1.5, x, blk) * 32767).astype(np.int16).tobytes(), ("127.0.0.1", port))
        time.sleep(0.002)
        res[i:i + 1280] = e.clean(mic16[i:i + 1280])
    rms = lambda a: float(np.sqrt(np.mean(a.astype(np.float64) ** 2)) + 1e-9)
    db = lambda a, b: 20 * np.log10(rms(a) / rms(b))
    out["echo_cut_db"] = round(-db(res[R * 3:R * 6], mic16[R * 3:R * 6]), 1)
    out["over_vs_echo_db"] = round(db(res[R * 6:R * 8], res[R * 3:R * 6]), 1)
    quiet = (rng.standard_normal(1280 * 20) * 300).astype(np.int16)
    time.sleep(1.2)
    same = np.concatenate([e.clean(quiet[i:i + 1280]) for i in range(0, len(quiet), 1280)])
    out["quiet_kept_db"] = round(db(same[1280 * 5:], quiet[1280 * 5:]), 1)
    out["events"] = [n for n, _ in events]; out["reported"] = [kw for n, kw in events if n == "echo"][:1]
    e.apm = None                                              # its library fails: the microphone as it is, said once
    back = e.clean(mic16[:1280]); out["after_failure"] = [bool((back == mic16[:1280]).all()), e.ok, [n for n, _ in events][-1]]
print(json.dumps(out))
"""


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    ls, tts = src("app", "features", "ears", "listener.py"), src("app", "features", "voice", "tts_daemon.py")
    check("the microphone passes through the canceller before anything else hears it, only when asked for",
          "return ECHO.clean(c) if ECHO is not None else c" in ls and "if not echo.wanted():" in ls, "")
    check("the voice sends what it plays to the ears (after volume and ducking: what really sounds)",
          'ECHO["sock"].sendto(' in tts and tts.index("duck[\"g\"] = g1") < tts.index('ECHO["sock"].sendto('), "")
    home = tempfile.mkdtemp(prefix="assistant-echo-")
    os.makedirs(os.path.join(home, "config"))
    json.dump({"echoCancel": True}, open(os.path.join(home, "config", "settings.json"), "w"))
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "PYTHONUTF8": "1"}
    work = tempfile.mkdtemp(prefix="assistant-echo-run-")              # an empty folder: nothing beside the script can be imported by mistake
    open(os.path.join(work, "sim.py"), "w", encoding="utf-8").write(SIM)
    r = subprocess.run([PY, os.path.join(work, "sim.py"), os.path.join(ROOT, "app", "features", "ears")], capture_output=True, text=True, encoding="utf-8", env=env, timeout=180, cwd=work)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the echo simulation ran", False, (r.stdout + r.stderr)[-400:])
        return
    check("it is on by setting", o["wanted"] is True, "")
    if not o["ok"]:
        check("(the livekit package is not installed here: echo cancellation stays off and says why)", "livekit" in o["why"] or "Error" in o["why"], o["why"])
        return
    check("his own voice is taken out of the microphone (20 dB or more quieter)", o["echo_cut_db"] >= 20, str(o))
    check("a voice over it still stands out from what is left of the echo", o["over_vs_echo_db"] >= 10, str(o))
    check("with nothing playing, the microphone is left as it is", abs(o["quiet_kept_db"]) <= 3, str(o))
    check("each stretch of his speech is reported for the log (how much quieter)", o["reported"] and o["reported"][0].get("quieter_db", 0) >= 5, str(o["reported"]))     # (over the whole stretch, the part where someone talks over it included)
    check("if the canceller fails, the microphone is used as it is and that is said", o["after_failure"] == [True, False, "error"], str(o["after_failure"]))
