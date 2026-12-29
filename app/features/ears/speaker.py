"""Speaker verification: is this audio the enrolled owner? Local, sherpa-onnx."""
import os
import threading
import numpy as np
import sherpa_onnx
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

MODEL = os.path.join(P.MODEL, "spk.onnx")
PRINT = P.data("voiceprint.npy")
_ex = None
_lock = threading.Lock()   # the cut-in check, the wake check and the request check can overlap


def _extractor():
    global _ex
    if _ex is None:
        _ex = sherpa_onnx.SpeakerEmbeddingExtractor(
            sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=MODEL, num_threads=2))
    return _ex


def embed(samples_int16, rate=16000):
    with _lock:
        return _embed(samples_int16, rate)


def _embed(samples_int16, rate):
    ex = _extractor()
    s = ex.create_stream()
    s.accept_waveform(sample_rate=rate, waveform=(samples_int16.astype(np.float32) / 32768.0))
    s.input_finished()
    v = np.array(ex.compute(s), dtype=np.float32)
    return v / (np.linalg.norm(v) + 1e-9)


def enrolled():
    return os.path.exists(PRINT)


LEARNED = P.data("voiceprint-learned.npy")


def score(samples_int16):
    """How much this sounds like the owner: the better of the enrolled print and the one learned from use."""
    if not enrolled():
        return 1.0
    e = embed(samples_int16)
    best = float(np.dot(e, np.load(PRINT)))
    if os.path.exists(LEARNED):
        try:
            best = max(best, float(np.dot(e, np.load(LEARNED))))
        except Exception:
            pass
    return best


def enroll_from(samples_int16, rate=16000, min_voiced=12.0, min_consistency=0.55):
    """Make the voiceprint from a recording of the person reading aloud (only the voiced parts count). It is kept only
    if there is enough voice and its pieces agree with each other (one voice: not the TV, not two people), and it
    replaces the one learned from use. Returns {ok, seconds, consistency} or {ok: False, why}."""
    voiced = voiced_parts(samples_int16, rate)
    secs = len(voiced) / rate
    if secs < min_voiced:
        return {"ok": False, "why": f"only {secs:.0f} s of voice: read a little more", "seconds": round(secs, 1)}
    step = rate * 4
    embs = [embed(voiced[i:i + step], rate) for i in range(0, len(voiced) - rate * 2, step)]
    v = np.mean(embs, axis=0); v /= (np.linalg.norm(v) + 1e-9)
    cons = float(np.mean([np.dot(e, v) for e in embs]))
    if cons < min_consistency:
        return {"ok": False, "why": "the voice was not steady (another voice or noise in it): try again somewhere quieter",
                "seconds": round(secs, 1), "consistency": round(cons, 2)}
    np.save(PRINT, v.astype(np.float32))
    try:
        os.remove(LEARNED)                                  # what was learned from use may be someone else's
    except OSError:
        pass
    return {"ok": True, "seconds": round(secs, 1), "consistency": round(cons, 2)}


def voiced_parts(samples, rate=16000):
    """Just the 30 ms frames where someone is speaking (clearly above the recording's quiet floor)."""
    n = int(rate * 0.03)
    k = len(samples) // n
    if k < 4:
        return samples
    fr = samples[:k * n].astype(np.float32).reshape(k, n)
    rms = np.sqrt((fr ** 2).mean(axis=1))
    keep = rms > max(300.0, 0.25 * float(np.percentile(rms, 95)))
    return fr[keep].astype(np.int16).ravel() if keep.any() else samples[:0]


LEARN_MIN = 0.45          # a clip must sound this much like the voice he enrolled to be learnt from
LEARN_NEAR = 0.72         # the learnt print never moves further than this from the enrolled one


def score_enrolled(samples_int16):
    """Against the voice he enrolled only (the learnt print can be led astray; this one cannot)."""
    return float(np.dot(embed(samples_int16), np.load(PRINT))) if enrolled() else 1.0


def learn(samples_int16, rate=0.15):
    """Fold a clip that is certainly the owner into the learned print, so it adapts to how he really sounds through
    this mic in this room. Returns whether it was learnt.
    Only a clip that already sounds like the voice he enrolled, and never further from that voice than LEARN_NEAR:
    1 Dec 2026, a video woke him twice, forty seconds of its narrator were "certainly him", and the learnt print
    then scored that narrator 0.78 (the enrolled one: 0.27). A voice that is not his cannot pull the print to itself."""
    if not enrolled():
        return False
    e = embed(samples_int16)
    base = np.load(PRINT)
    if float(np.dot(e, base)) < LEARN_MIN:
        return False
    try:
        cur = np.load(LEARNED)
    except Exception:
        cur = base
    v = (1 - rate) * cur + rate * e
    v = v / (np.linalg.norm(v) + 1e-9)
    for _ in range(20):                                   # held near the enrolled voice
        if float(np.dot(v, base)) >= LEARN_NEAR:
            break
        v = 0.9 * v + 0.1 * base
        v = v / (np.linalg.norm(v) + 1e-9)
    np.save(LEARNED, v.astype(np.float32))
    return True
