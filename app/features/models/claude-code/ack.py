# UserPromptSubmit hook: a prompt typed into the terminal stops a reply still being spoken and gets a soft chime, so you
# know you were heard. Assistant sessions only.
import os, sys, math, struct, wave, time
sys.stdin.read()
D = os.environ.get("NOTSKYNET_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))  # the product (this is app/features/models/claude-code)
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
try:   # the listener already chimed when it heard you finish: skip for prompts sent by the Assistant server
    if time.time() * 1000 - float(open(P.data("submit.flag")).read()) < 8000:
        sys.exit(0)
except (OSError, ValueError):
    pass
if os.environ.get("ASSISTANT") != "1":
    sys.exit(0)
# a prompt typed into the terminal while a reply is still being spoken: that reply stops (the app's own requests
# hushed it themselves and left above)
P.call_app("/stop", timeout=2)
try:
    pid = int(open(P.data("speak.pid")).read().strip())
    import subprocess
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True, creationflags=0x08000000)
    os.remove(P.data("speak.pid"))
except (OSError, ValueError):
    pass
if os.path.exists(P.data("muted")):
    sys.exit(0)
p = os.path.join(P.VOICE, "ack.wav")
if not os.path.exists(p):
    sr = 22050; n = int(sr * .16); fr = []
    for i in range(n):
        t = i / sr; env = math.sin(math.pi * i / n) ** 2
        v = (math.sin(2*math.pi*880*t) + .5*math.sin(2*math.pi*1320*t)) * env * .18
        fr.append(struct.pack("<h", int(v * 32767)))
    w = wave.open(p, "wb"); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(b"".join(fr)); w.close()
import winsound
winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC)
time.sleep(.25)
