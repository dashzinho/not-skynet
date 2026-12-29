"""The voice library for the natural voice (Chatterbox): each voice is a short recording of a real person who agreed
to it (a public-domain reader, someone he knows who said yes, or himself), in config/voices/:
  <id>.wav     10-20 seconds of clean speech, 24 kHz mono
  <id>.json    {"label": "Ruth · British woman", "source": "where it came from", "licence": "public domain"}
Settings lists them under "Other voices"; picking one switches at once (no restart).

  voices.py list
  voices.py add ID FILE --label "Ruth · British woman" --source URL --licence "public domain" [--start 12] [--seconds 15]
      FILE: any audio (wav, mp3, flac, ogg); the part from --start is cut, made mono 24 kHz, its loudness evened
  voices.py kokoro ID KOKORO_VOICE --label "George · British man" [--speed 1.0]
      the sample is read by a Kokoro voice (synthetic, Apache 2.0): no room, no hiss, so the natural voice sounds
      clean, with its own human delivery; and when it falls back to Kokoro, that is the very same voice (22 Nov 2026)
  voices.py clean [ID ...]
      the hiss and the room taken out of recorded voices (all but the Kokoro ones when no ID is given); the
      original is kept in voices/originals/ and every clean starts from it, so it can be run again or undone
  voices.py use NAME     switch to it now ("emma", "george", "default"); prints {"ok", "say"}, speak the say line
  voices.py names        the voices he has, as a line to say
  voices.py remove ID
Never a famous voice or anyone who did not agree. Prints one line of JSON."""
import json, os, re, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "core", "engine", "settings"))
import notskynet_paths as P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DIR = os.path.join(P.CONFIG, "voices")
CB_PY = os.path.join(P.CHATTERBOX, "Scripts", "python.exe")

CUT = r'''
import sys, numpy as np, librosa, soundfile as sf
src, dst, start, secs = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
y, _ = librosa.load(src, sr=24000, mono=True, offset=start, duration=secs + 4)
iv = librosa.effects.split(y, top_db=35)
y = np.concatenate([y[a:b] for a, b in iv]) if len(iv) else y          # long silences out: only voice teaches it
y = y[: int(secs * 24000)]
if len(y) < 6 * 24000:
    print("too short: " + str(round(len(y) / 24000, 1)) + " s of speech (6+ needed)"); sys.exit(1)
y = y / max(1e-6, float(np.abs(y).max())) * 0.9
sf.write(dst, y.astype(np.float32), 24000)
print(round(len(y) / 24000, 1))
'''


# varied on purpose (a question, an aside, a warm close): the model copies the sample's range as well as its sound
KOKORO_TEXT = ("Right, so I had a look at your day. It's actually pretty quiet, which is nice for a change. "
               "You've got one call at ten, and then nothing until four. Honestly? I'd take a proper lunch break. "
               "Oh, and it should stay dry until the evening, so if you fancy a walk, now's the time.")
KOKORO_SAY = r'''
import sys, wave, numpy as np
sys.path.insert(0, sys.argv[5])
import notskynet_paths as P
from kokoro_onnx import Kokoro
import os
k = Kokoro(os.path.join(P.MODEL, "kokoro-v1.0.onnx"), os.path.join(P.MODEL, "voices-v1.0.bin"))
voice, speed, dst, text = sys.argv[1], float(sys.argv[2]), sys.argv[3], sys.argv[4]
lang = "en-gb" if voice[:1] == "b" else "en-us"
parts = []
for s in [x.strip() + "." for x in text.split(". ") if x.strip()]:
    a, sr = k.create(s.rstrip(".") + ("" if s.rstrip(".")[-1:] in "?!" else "."), voice=voice, speed=speed, lang=lang)
    parts += [a, np.zeros(int(sr * 0.25), dtype=np.float32)]
y = np.concatenate(parts)
with wave.open(dst, "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
print(lang)
'''

CLEAN = r"""
import sys, numpy as np, librosa, soundfile as sf, scipy.signal as sg
src, dst = sys.argv[1], sys.argv[2]
y, sr = librosa.load(src, sr=24000, mono=True)
y = sg.sosfilt(sg.butter(4, 70, "highpass", fs=sr, output="sos"), y)          # rumble, handling, mains hum
n, hop = 1024, 256
X = librosa.stft(y, n_fft=n, hop_length=hop)
p = np.abs(X) ** 2
noise = np.percentile(p, 10, axis=1, keepdims=True)    # the hiss: each band's quietest moments, between words
# the room: a word still rings 50 ms later, decaying (Lebart's late-reverb estimate, a ~0.4 s room)
d = max(1, int(0.05 * sr / hop))
late = np.zeros_like(p)
late[:, d:] = np.exp(-2 * 6.9 * 0.05 / 0.4) * p[:, :-d]
g = np.sqrt(np.maximum(1 - (1.5 * noise + 0.6 * late) / np.maximum(p, 1e-12), 0.08 ** 2))
g = sg.medfilt2d(g, (3, 3))                             # smoothed: no warbly "musical noise"
y = librosa.istft(g * X, hop_length=hop, length=len(y))
y = y / max(1e-6, float(np.abs(y).max())) * 0.9
sf.write(dst, y.astype(np.float32), sr)
print("ok")
"""


def clean(ids):
    orig = os.path.join(DIR, "originals")
    os.makedirs(orig, exist_ok=True)
    done, why = [], {}
    for v in listing():
        meta = json.load(open(os.path.join(DIR, v["id"] + ".json"), encoding="utf-8"))
        if (ids and v["id"] not in ids) or (not ids and meta.get("kokoro")):
            continue
        keep = os.path.join(orig, v["id"] + ".wav")
        if not os.path.exists(keep):
            import shutil
            shutil.copy2(v["file"], keep)
        r = subprocess.run([CB_PY, "-c", CLEAN, keep, v["file"]], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode:
            why[v["id"]] = ((r.stdout or "") + (r.stderr or "")).strip()[-200:]
            continue
        meta["cleaned"] = True
        json.dump(meta, open(os.path.join(DIR, v["id"] + ".json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        done.append(v["id"])
    out({"ok": not why, "cleaned": done, "failed": why})


def out(o, code=0):
    print(json.dumps(o, ensure_ascii=False)); sys.exit(code)


def listing():
    res = []
    if os.path.isdir(DIR):
        for f in sorted(os.listdir(DIR)):
            if f.endswith(".json") and os.path.exists(os.path.join(DIR, f[:-5] + ".wav")):
                try:
                    meta = json.load(open(os.path.join(DIR, f), encoding="utf-8"))
                except ValueError:
                    continue
                res.append({"id": f[:-5], "label": meta.get("label") or f[:-5], "source": meta.get("source", ""),
                            "licence": meta.get("licence", ""), "file": os.path.join(DIR, f[:-5] + ".wav")})
    return res


def add(a):
    if len(a) < 2:
        out({"ok": False, "why": "voices.py add ID FILE --label ... --source ... --licence ..."}, 2)
    vid, src = a[0], a[1]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}", vid):
        out({"ok": False, "why": "the id is lower-case letters, digits and dashes"}, 2)
    opt = lambda k, d="": a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d
    label, source, licence = opt("--label", vid.title()), opt("--source"), opt("--licence")
    if not source or not licence:
        out({"ok": False, "why": "say where the recording comes from (--source) and under what licence (--licence)"}, 2)
    if not os.path.exists(src):
        out({"ok": False, "why": f"no such file: {src}"}, 2)
    if not os.path.exists(CB_PY):
        out({"ok": False, "why": "the natural voice is not installed (setup_chatterbox.py install)"}, 1)
    os.makedirs(DIR, exist_ok=True)
    dst = os.path.join(DIR, vid + ".wav")
    r = subprocess.run([CB_PY, "-c", CUT, src, dst, opt("--start", "0"), opt("--seconds", "15")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        out({"ok": False, "why": ((r.stdout or "") + (r.stderr or "")).strip()[-200:]}, 1)
    with open(os.path.join(DIR, vid + ".json"), "w", encoding="utf-8") as f:
        json.dump({"label": label, "source": source, "licence": licence}, f, ensure_ascii=False, indent=1)
    out({"ok": True, "id": vid, "label": label, "seconds": float(r.stdout.strip().splitlines()[-1])})


def from_kokoro(a):
    if len(a) < 2 or not re.fullmatch(r"[ab][fm]_[a-z]+", a[1]):
        out({"ok": False, "why": "voices.py kokoro ID KOKORO_VOICE (an English one: af_/am_/bf_/bm_) --label ..."}, 2)
    vid, kv = a[0], a[1]
    opt = lambda k, d="": a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d
    speed = float(opt("--speed", "1.0"))
    tmp = os.path.join(P.STATE, "voice-engines", f"kokoro-sample-{vid}.wav")
    os.makedirs(os.path.dirname(tmp), exist_ok=True)
    r = subprocess.run([P.PY, "-c", KOKORO_SAY, kv, str(speed), tmp, KOKORO_TEXT, os.path.dirname(os.path.abspath(P.__file__))],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        out({"ok": False, "why": ((r.stdout or "") + (r.stderr or "")).strip()[-300:]}, 1)
    lang = r.stdout.strip().splitlines()[-1]
    sys.argv = [sys.argv[0], "add", vid, tmp, "--label", opt("--label", kv), "--source", f"Kokoro voice {kv} (synthetic)",
                "--licence", "Apache 2.0 (Kokoro, synthetic voice)", "--seconds", "20"]
    try:
        add(sys.argv[2:])
    except SystemExit as e:
        if e.code:
            raise
        meta = os.path.join(DIR, vid + ".json")      # its Kokoro self: the fallback is this very voice, no twin search
        m = json.load(open(meta, encoding="utf-8"))
        m["kokoro"] = {"voice": kv, "lang": lang, "speed": speed}
        json.dump(m, open(meta, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        raise
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] in ("use", "names"):
        r = P.call_app("/voice-pick", body={"name": " ".join(a[1:])} if a[0] == "use" else {}, as_json=True)
        out(r or {"ok": False, "say": "I can't change my voice right now: my voice isn't running."}, 0 if r and r.get("ok") else 1)
    if not a or a[0] not in ("list", "add", "remove", "kokoro", "clean"):
        print(__doc__); sys.exit(2)
    if a[0] == "list":
        out({"ok": True, "voices": listing()})
    if a[0] == "add":
        add(a[1:])
    if a[0] == "clean":
        clean(a[1:])
    if a[0] == "kokoro":
        from_kokoro(a[1:])
    vid = a[1] if len(a) > 1 else ""
    gone = [f for f in (vid + ".wav", vid + ".json") if vid and os.path.exists(os.path.join(DIR, f))]
    for f in gone:
        os.remove(os.path.join(DIR, f))
    out({"ok": bool(gone), "removed": vid if gone else None})
