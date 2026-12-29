"""Dev check: records every microphone for a few seconds and reports loudness and the best wake-word score."""
import os
import sys
import time

import numpy as np
import sounddevice as sd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "features", "ears"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "core", "engine", "settings"))
import wakeengine

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 14
RATE, BLOCK = 16000, 1280

mics = [(i, d["name"]) for i, d in enumerate(sd.query_devices())
        if d["max_input_channels"] > 0 and sd.query_hostapis()[d["hostapi"]]["name"] == "MME" and "Mapper" not in d["name"]]
buffers = {i: [] for i, _ in mics}
streams = []
for i, name in mics:
    try:
        s = sd.InputStream(device=i, samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK,
                           callback=lambda data, f, t, st, i=i: buffers[i].append(data[:, 0].copy()))
        s.start()
        streams.append(s)
    except Exception as exc:
        print(f"{name}: cannot open ({exc})")
time.sleep(SECONDS)
for s in streams:
    s.stop()

default = sd.default.device[0]
for i, name in mics:
    if not buffers[i]:
        continue
    pcm = np.concatenate(buffers[i])
    peak = int(np.abs(pcm).max())
    line = f"{'* ' if i == default else '  '}{name}: peak {peak}/32767"
    for label, gain in (("as recorded", 1.0), ("boosted", min(20.0, 20000 / max(peak, 1)))):
        wake = wakeengine.make()
        boosted = np.clip(pcm.astype(np.float32) * gain, -32767, 32767).astype(np.int16)
        scores = [wake.score(boosted[k:k + BLOCK]) for k in range(0, len(boosted) - BLOCK, BLOCK)]
        hits = sum(1 for a, b in zip(scores, scores[1:]) if a < 0.5 <= b)
        line += f" | {label} (x{gain:.1f}): best score {max(scores):.2f}, detections {hits}"
    print(line)
print("(* = the microphone Assistant listens to)")
