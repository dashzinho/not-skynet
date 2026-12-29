"""Has he finished speaking? A small model that listens to how the last seconds sounded (Smart Turn v3.2 of
pipecat-ai, BSD 2-clause: about 8 MB, on the processor, 23 languages), beside the rules that go by his words.

    prob(samples)   0..1: how sure it is that the speaker is done, from up to the last 8 s at 16 kHz (float32, -1..1)

Off unless the setting "turnModel" is on and the model file is there (downloads/voice-engines/smart-turn/). It never
ends a request by itself: listener.py asks it at a pause and only shortens or lengthens the wait within the limits
the rules already have. Nothing is kept or sent: sound in, one number out. (16 Dec 2026)"""
import os

import numpy as np

RATE, SECONDS = 16000, 8
_S = {"session": None, "fx": None, "tried": False}


def path():
    import notskynet_paths as P
    return os.path.join(P.SMART_TURN, "smart-turn-v3.2-cpu.onnx")


def ready(file=None):
    """True once the model is loaded. Never raises: with no file or no runtime there is simply no opinion."""
    if _S["session"] is not None:
        return True
    if _S["tried"]:
        return False
    _S["tried"] = True
    try:
        import onnxruntime as ort
        from faster_whisper.feature_extractor import FeatureExtractor
        f = file or path()
        if not os.path.exists(f):
            return False
        so = ort.SessionOptions()
        so.inter_op_num_threads, so.intra_op_num_threads = 1, 2
        _S["session"] = ort.InferenceSession(f, sess_options=so, providers=["CPUExecutionProvider"])
        _S["fx"] = FeatureExtractor(feature_size=80, chunk_length=SECONDS)
        return True
    except Exception:
        return False


def features(samples):
    """The last 8 s as Whisper hears them: zeros in front of a shorter one, level evened out, 80 x 800."""
    a = np.asarray(samples, dtype=np.float32).reshape(-1)[-RATE * SECONDS:]
    if len(a) < RATE * SECONDS:
        a = np.pad(a, (RATE * SECONDS - len(a), 0))
    a = (a - a.mean()) / np.sqrt(a.var() + 1e-7)
    m = np.asarray(_S["fx"](a, padding=0, chunk_length=SECONDS), dtype=np.float32)[:, :800]
    if m.shape[1] < 800:
        m = np.pad(m, ((0, 0), (0, 800 - m.shape[1])))
    return m[None]


def prob(samples):
    """None when there is no model."""
    if not ready():
        return None
    try:
        return float(np.ravel(_S["session"].run(None, {"input_features": features(samples)})[0])[0])
    except Exception:
        return None
