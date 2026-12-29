"""Replays real recordings through Assistant's hearing, so a change to the listener cannot quietly bring an old problem back.

The listener keeps clips of hard moments in data/clips (on this PC only): requests rejected as "not him", wake-ups
that heard nothing, loops, cut-ins, and ordinary accepted requests as the baseline. A clip is a test once it has a
label (<id>.label.json):
  {"speaker": "accept" | "reject", "text": "what he really said", "empty": true}
- speaker: whether the voiceprint check must accept or reject it (as after a wake word).
- text: the transcript must match it closely (word overlap >= --min, default 0.6).
- empty: nothing should be heard (noise, the TV).
Accepted requests are labelled automatically, rejected ones he repeated straight after are labelled as him by the
server, and the nightly self-review labels others from his corrections.

Usage: venv\\Scripts\\python.exe tests\\replay.py [--cpu] [--limit 80] [--min 0.6] [--kind rejected]
Writes data/replay-latest.json (per clip results) and prints a summary. Exit code 1 if any labelled clip fails.
Compare two runs (before and after a change) with --compare old.json: only new failures count."""
import glob, json, os, re, sys, time, wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app", "features", "ears")); sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
import notskynet_paths as JP  # noqa: E402
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
# Run from a worktree (the nightly fix branch), the models, voiceprint and clips still come from the real install
MAIN = os.environ.get("NOTSKYNET_MAIN") or ROOT
CLIPS = os.environ.get("NOTSKYNET_CLIPS") or JP.data("clips")
args = sys.argv[1:]


def opt(name, default):
    if name in args:
        i = args.index(name)
        return args[i + 1] if i + 1 < len(args) else default
    return default


LIMIT, MIN, KIND, COMPARE = int(opt("--limit", 80)), float(opt("--min", 0.6)), opt("--kind", None), opt("--compare", None)
OUT = opt("--out", JP.data("replay-latest.json"))


def words(t):
    return [w for w in re.findall(r"[a-z0-9']+", str(t).lower()) if w not in {"a", "the", "uh", "um"}]


def overlap(a, b):
    A, B = words(a), words(b)
    if not A and not B:
        return 1.0
    if not A or not B:
        return 0.0
    sa, sb = set(A), set(B)
    return len(sa & sb) / max(len(sa), len(sb))


def load_wav(p):
    import numpy as np
    with wave.open(p, "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)


def main():
    labels = sorted(glob.glob(os.path.join(CLIPS, "*.label.json")), key=os.path.getmtime, reverse=True)
    cases = []
    for lp in labels:
        cid = os.path.basename(lp)[:-len(".label.json")]
        if KIND and not cid.endswith("-" + KIND):
            continue
        wav = os.path.join(CLIPS, cid + ".wav")
        if os.path.exists(wav):
            try:
                cases.append((cid, wav, json.load(open(lp, encoding="utf-8"))))
            except ValueError:
                pass
    cases = cases[:LIMIT]
    if not cases:
        print("No labelled clips yet (the clips fill up as Assistant is used).")
        return 0
    import listener as L
    import speaker as S
    S.MODEL, S.PRINT, S.LEARNED = (os.path.join(JP.MODEL, "spk.onnx"), JP.data("voiceprint.npy"), JP.data("voiceprint-learned.npy"))
    S.learn = lambda *a, **k: None               # replaying must not change the voiceprint either
    L.emit = lambda *a, **k: None
    L.save_clip = lambda *a, **k: None          # replaying must not record new clips
    L.use("cpu" if "--cpu" in args else ("gpu" if L.gpu_busy() is not None else "cpu"))
    results, fails = {}, []
    t0 = time.time()
    for cid, wav, lab in cases:
        x = load_wav(wav)
        r = {"kind": cid.rsplit("-", 1)[-1]}
        try:
            text = L.transcribe(x)
        except Exception as exc:
            text, r["error"] = "", str(exc)[:120]
        r["heard"] = text
        problems = []
        if lab.get("empty"):
            if L.words_of(text):
                problems.append(f'should hear nothing, heard "{text[:80]}"')
        elif lab.get("text"):
            r["match"] = round(overlap(text, lab["text"]), 2)
            if r["match"] < MIN:
                problems.append(f'heard "{text[:80]}", expected "{lab["text"][:80]}" ({r["match"]:.2f})')
        if lab.get("speaker") in ("accept", "reject"):
            # judged the way it was judged: an answer in a conversation is a follow-up, not a wake-up (until 3 Dec
            # 2026 every clip was replayed as after the weakest possible wake word, so his own "Yes." and "Status."
            # "failed"), and a wake word is as clear and as much his as it was then, where the clip says
            info = {}
            try:
                info = json.load(open(wav[:-4] + ".json", encoding="utf-8"))
            except (OSError, ValueError):
                pass
            trig = info.get("trigger") if info.get("trigger") in ("wake", "followup", "barge", "key") else "wake"
            if trig == "barge":
                trig = "followup"                          # (cutting in is judged while he speaks: not replayable)
            L.WAKE.update(score=float(info.get("wake", 1.0)), at=0.0)
            L.LAST_WAKE_VOICE = (1.0, float(info.get("wake_voice", 0.0)))
            if trig == "wake" and "wake" not in info and lab["speaker"] == "accept":
                trig = "followup"                          # (an older clip: how clear its wake word was is not known)
            ok = L.speaker_ok(x, trig)
            r["as"] = trig
            r["speaker"] = "accept" if ok else "reject"
            if r["speaker"] != lab["speaker"]:
                problems.append(f'voiceprint said {r["speaker"]}, should {lab["speaker"]}')
        r["ok"] = not problems
        if problems:
            r["problems"] = problems
            fails.append((cid, problems))
        results[cid] = r
    out = {"at": time.strftime("%Y-%m-%d %H:%M"), "n": len(cases), "failed": len(fails), "seconds": round(time.time() - t0), "results": results}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1)
    new = fails
    if COMPARE and os.path.exists(COMPARE):
        old = json.load(open(COMPARE, encoding="utf-8")).get("results", {})
        new = [(c, p) for c, p in fails if old.get(c, {}).get("ok", True)]
        fixed = [c for c, r in old.items() if not r.get("ok", True) and results.get(c, {}).get("ok")]
        print(f"{len(cases)} clips: {len(fails)} failing, {len(new)} newly failing, {len(fixed)} newly passing.")
    else:
        print(f"{len(cases)} clips: {len(cases) - len(fails)} passed, {len(fails)} failed ({out['seconds']} s).")
    for c, p in new[:30]:
        print("FAIL", c, "; ".join(p))
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
