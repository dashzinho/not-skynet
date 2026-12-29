"""The Kokoro twin of a natural (Chatterbox) voice: when Kokoro has to speak instead (the graphics card is busy, the
natural voice is loading again or broken), it must sound like the same Assistant, only rougher, never like someone else.

Kokoro cannot copy a recording, but its voices are style vectors that can be blended. So: the natural voice reads a
test passage (the daemon makes it), the voiceprint model the ears use (speaker.py) measures how close each Kokoro
English voice sounds to it, then blends of the closest ones; the closest wins, and its pace is matched to the natural
voice's. Saved in config/voice-twins.json, keyed by the voice (its recording's file name, or "" for the model's own).

  twin.py SAMPLE.wav --key KEY [--text "what the sample says"]
Prints one line of JSON. About 20 seconds on the processor; the daemon runs it once per voice, between replies."""
import itertools, json, os, re, sys, wave
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "core", "engine", "settings"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "ears"))
import notskynet_paths as P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
TWINS = os.path.join(P.CONFIG, "voice-twins.json")
TWIN_VERSION = 2       # twins found by an older search are found again (2: weights refined, up to six voices)
TEST = ("I had a look, and honestly it's better than I expected. "
        "The first one is cheaper, but the second lasts twice as long. Want me to order it?")


def load_wav(path):
    with wave.open(path, "rb") as w:
        rate, n, ch, width = w.getframerate(), w.getnframes(), w.getnchannels(), w.getsampwidth()
        raw = w.readframes(n)
    a = np.frombuffer(raw, dtype=np.int16 if width == 2 else np.float32).astype(np.float32)
    if width == 2:
        a /= 32768.0
    if ch > 1:
        a = a.reshape(-1, ch).mean(axis=1)
    return a, rate


def to16k(a, rate):
    if rate == 16000:
        return a
    x = np.linspace(0, len(a) - 1, int(len(a) * 16000 / rate))
    return np.interp(x, np.arange(len(a)), a).astype(np.float32)


def voiced_seconds(a, rate):
    """Length of the speech without its pauses (for the pace)."""
    f = int(0.03 * rate)
    if len(a) < f:
        return len(a) / rate
    frames = a[: len(a) // f * f].reshape(-1, f)
    e = np.sqrt((frames ** 2).mean(axis=1))
    return float((e > max(1e-4, 0.03 * e.max())).sum()) * 0.03


def get_twins():
    try:
        return json.load(open(TWINS, encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def find(sample, sample_text, key):
    import speaker
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(P.MODEL, "kokoro-v1.0.onnx"), os.path.join(P.MODEL, "voices-v1.0.bin"))
    ref, rate = load_wav(sample)
    target = speaker.embed((to16k(ref, rate) * 32767).astype(np.int16))
    words = len(re.findall(r"\w+", sample_text))
    ref_pace = words / max(0.5, voiced_seconds(ref, rate))           # words per second of speech

    def score(style, lang):
        s, r = k.create(TEST, voice=style, speed=1.0, lang=lang)
        s = np.asarray(s, dtype=np.float32)
        return float(np.dot(target, speaker.embed((to16k(s, r) * 32767).astype(np.int16)))), s, r

    names = [v for v in k.get_voices() if v[:2] in ("af", "am", "bf", "bm")]
    styles = {v: k.get_voice_style(v) for v in names}
    lang = lambda v: "en-gb" if v[0] == "b" else "en-us"
    single = sorted(((score(styles[v], lang(v))[0], v) for v in names), reverse=True)
    best = (single[0][0], {single[0][1]: 1.0})
    top = [v for _, v in single[:4]]
    for a, b in itertools.combinations(top, 2):                       # blends of the closest ones
        for wa in (0.5, 0.7, 0.3):
            mix = styles[a] * wa + styles[b] * (1 - wa)
            sc = score(mix, lang(a if wa >= 0.5 else b))[0]
            if sc > best[0]:
                best = (sc, {a: wa, b: round(1 - wa, 2)})
    if len(top) >= 3:
        mix = sum(styles[v] for v in top[:3]) / 3
        sc = score(mix, lang(top[0]))[0]
        if sc > best[0]:
            best = (sc, {v: round(1 / 3, 3) for v in top[:3]})
    # then refine (22 Nov 2026: the twin was only ~80% the same voice): nudge each of the six closest voices' weight
    # up and down, keep any change that sounds closer, until no nudge helps (or a few rounds)
    pool = [v for _, v in single[:6]]
    w = {v: float(best[1].get(v, 0.0)) for v in pool}
    for v, x in best[1].items():
        w.setdefault(v, float(x))
    norm = lambda d: {k_: x / sum(d.values()) for k_, x in d.items() if x > 0.04}
    mix_of = lambda d: sum(styles[v] * x for v, x in d.items())
    lead = lambda d: max(d, key=d.get)
    cur = norm(w)
    for _ in range(3):
        better = False
        for v in pool:
            for step in (0.15, -0.15):
                trial = dict(cur)
                trial[v] = max(0.0, trial.get(v, 0.0) + step)
                trial = norm(trial)
                if not trial:
                    continue
                sc = score(mix_of(trial), lang(lead(trial)))[0]
                if sc > best[0] + 0.002:
                    best, cur, better = (sc, trial), trial, True
        if not better:
            break
    blend = {v: round(x, 3) for v, x in best[1].items()}
    style = sum(styles[v] * w for v, w in blend.items())
    main = max(blend, key=blend.get)
    _, s, r = score(style, lang(main))
    pace = len(re.findall(r"\w+", TEST)) / max(0.5, voiced_seconds(s, r))
    speed = round(min(1.3, max(0.8, ref_pace / pace)), 2)            # his natural pace, in Kokoro
    twin = {"v": TWIN_VERSION, "blend": blend, "lang": lang(main), "speed": speed, "similarity": round(best[0], 3),
            "closest_single": {"voice": single[0][1], "similarity": round(single[0][0], 3)}}
    twins = get_twins()
    twins[key] = twin
    os.makedirs(os.path.dirname(TWINS), exist_ok=True)
    tmp = TWINS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(twins, f, indent=1)
    os.replace(tmp, TWINS)
    return twin


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or not os.path.exists(a[0]) or "--key" not in a:
        print(__doc__); sys.exit(2)
    opt = lambda k_, d="": a[a.index(k_) + 1] if k_ in a and a.index(k_) + 1 < len(a) else d
    try:
        print(json.dumps({"ok": True, "key": opt("--key"), **find(a[0], opt("--text", TEST), opt("--key"))}))
    except Exception as e:
        print(json.dumps({"ok": False, "why": f"{type(e).__name__}: {e}"[:300]})); sys.exit(1)
