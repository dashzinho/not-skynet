"""Speaks text from stdin with the local Kokoro neural voice. Usage: tts.py [voice] [speed] [volume]"""
import io
import os
import queue
import re
import sys
import threading
import time
import wave
import winsound
from pathlib import Path

import numpy as np
from kokoro_onnx import Kokoro
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

here = Path(__file__).parent.parent.parent
voice = sys.argv[1] if len(sys.argv) > 1 else "bm_george"
speed = float(sys.argv[2]) if len(sys.argv) > 2 else 1.05
volume = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
lang = {"b": "en-gb", "p": "pt-br"}.get(voice[0], "en-us")

text = sys.stdin.buffer.read().decode("utf-8", "replace").strip()
if not text:
    sys.exit(0)

# Sentence-sized chunks so the first words play while the rest is still being generated
chunks = [c.strip() for c in re.split(r"(?<=[.!?])\s+", text) if c.strip()]
kokoro = Kokoro(os.path.join(P.MODEL, "kokoro-v1.0.onnx"), os.path.join(P.MODEL, "voices-v1.0.bin"))
ready = queue.Queue()


def synth():
    for chunk in chunks:
        try:
            samples, rate = kokoro.create(chunk, voice=voice, speed=speed, lang=lang)
        except Exception:
            continue
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((np.clip(samples * volume, -1, 1) * 32767).astype(np.int16).tobytes())
        ready.put((buf.getvalue(), np.clip(samples * volume, -1, 1), rate))
    ready.put(None)


threading.Thread(target=synth, daemon=True).start()
LEVEL = Path(P.data("level.txt"))


def publish(samples, rate, stop):
    step = int(rate * 0.05)
    t0 = time.monotonic()
    while not stop.is_set():
        i = int((time.monotonic() - t0) * rate)
        if i >= len(samples):
            break
        seg = samples[i:i + step]
        v = min(1.0, float(np.sqrt(np.mean(seg ** 2))) * 6) if len(seg) else 0.0
        try:
            LEVEL.write_text(f"{v:.3f}")
        except OSError:
            pass
        time.sleep(0.05)


while (item := ready.get()) is not None:
    clip, samples, rate = item
    stop = threading.Event()
    threading.Thread(target=publish, args=(samples, rate, stop), daemon=True).start()
    winsound.PlaySound(clip, winsound.SND_MEMORY)
    stop.set()
try:
    LEVEL.write_text("0")
except OSError:
    pass
