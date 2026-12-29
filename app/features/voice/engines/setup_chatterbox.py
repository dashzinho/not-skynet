"""Sets up the more natural English voice (Chatterbox Turbo, Resemble AI, MIT licence) in its own Python, so nothing
Assistant already uses changes. Needs an NVIDIA GPU (about 2 GB of its memory, 5 while another language is spoken) and about 11 GB of disk (PyTorch and the
model). Kokoro stays for other languages and whenever Chatterbox is not ready.

  setup_chatterbox.py check     what is there and whether this PC can run it
  setup_chatterbox.py install   makes downloads/voice-engines/chatterbox, installs PyTorch (CUDA) and Chatterbox, downloads
                                the model and checks it speaks (takes a while: run it in the background)
Then turn it on with "voiceEngine": "chatterbox" in self/settings/settings.json (and restart). Prints one line of JSON."""
import json, os, re, shutil, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "core", "engine", "settings"))
import notskynet_paths as P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
DIR = P.CHATTERBOX
PY = os.path.join(DIR, "Scripts", "python.exe")
WORKER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chatterbox_worker.py")
PYTHON = "3.14"          # (below it chatterbox-tts wants exactly torch 2.6.0, and pip put that build, without CUDA, over the one below)
NEXT = 'set "voiceEngine": "chatterbox" in self/settings/settings.json and restart, after asking'
TORCH_INDEX = "https://download.pytorch.org/whl/cu130"     # CUDA build of PyTorch (recent GPUs need CUDA 12.8+)


def gpu():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], capture_output=True, text=True, timeout=20)
        return r.stdout.strip().splitlines()[0] if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def speaks():
    """Starts the worker and has it say one line: (ok, seconds to load, detail)."""
    t = time.time()
    try:
        p = subprocess.Popen([PY, "-u", WORKER], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        first = json.loads(p.stdout.readline() or "{}")
        if not first.get("ready"):
            p.kill()
            return False, 0, first.get("error") or "it did not start"
        f = os.path.join(os.path.dirname(DIR), "check.npy")
        p.stdin.write(json.dumps({"id": 1, "text": "Hello, this is my new voice.", "out": f}) + "\n"); p.stdin.flush()
        r = json.loads(p.stdout.readline() or "{}")
        p.kill()
        try:
            os.remove(f)
        except OSError:
            pass
        return bool(r.get("ok")), round(time.time() - t, 1), r.get("error") or "spoke"
    except (OSError, ValueError) as e:
        return False, 0, str(e)[:200]


def check():
    g = gpu()
    r = {"ok": True, "gpu": g, "installed": os.path.exists(PY), "free_gb": round(shutil.disk_usage(P.STATE).free / 1e9)}
    if not g:
        r.update(ok=False, why="no NVIDIA GPU found: Chatterbox would be too slow here, Kokoro stays")
    elif r["free_gb"] < 8:
        r.update(ok=False, why="less than 8 GB of free disk")
    return r


def has_python():
    """its own Python is there with pip, and the version the pins below are for"""
    try:
        with open(os.path.join(DIR, "pyvenv.cfg"), encoding="utf-8") as f:
            return os.path.exists(PY) and os.path.isdir(os.path.join(DIR, "Lib", "site-packages", "pip")) and bool(re.search(rf"(?m)^version(?:_info)?\s*=\s*{re.escape(PYTHON)}\b", f.read()))
    except OSError:
        return False


def install():
    r = check()
    if not r["ok"]:
        return r
    old = DIR + ".old"            # (one made with another Python is kept until the new one speaks: it is many GB, and may be a voice that works)
    if not has_python() and speaks()[0]:
        return {"ok": True, "steps": ["the one that is there speaks: left as it is"], "next": NEXT}
    r = make(old)
    if r["ok"]:
        shutil.rmtree(old, ignore_errors=True)
    elif os.path.isdir(old):
        shutil.rmtree(DIR, ignore_errors=True)
        try:
            os.rename(old, DIR)
        except OSError as e:
            r["why"] += f" (and the one before it is still in {old}: {e})"
    return r


def make(old):
    steps = []
    if not has_python():
        uv = shutil.which("uv")
        if not uv:
            return {"ok": False, "why": f"uv is needed to give the voice a Python {PYTHON} of its own (the installer brings it)", "steps": steps}
        os.makedirs(os.path.dirname(DIR), exist_ok=True)
        if os.path.isdir(DIR) and not os.path.isdir(old):
            try:
                os.rename(DIR, old)
            except OSError as e:
                return {"ok": False, "why": f"the one that is there is in use: {e}", "steps": steps}
        p = subprocess.run([uv, "venv", "--no-config", "--clear", "--seed", "--python", PYTHON, DIR], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode:
            shutil.rmtree(DIR, ignore_errors=True)
            return {"ok": False, "why": f"making its own Python failed: {(p.stderr or p.stdout)[-200:]}", "steps": steps}
        steps.append("own Python made")
    pip = [PY, "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    # (the versions that are known to speak together, as the models are in the worker: pin)
    for args, what in ((["--upgrade", "pip"], "pip"), (["torch==2.14.1", "torchaudio==2.11.0", "--index-url", TORCH_INDEX], "PyTorch (CUDA)"),
                       (["chatterbox-tts==0.1.7"], "Chatterbox")):
        p = subprocess.run(pip + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode:
            return {"ok": False, "why": f"installing {what} failed: {(p.stderr or p.stdout)[-200:]}", "steps": steps}
        steps.append(f"{what} installed")
    ok, secs, detail = speaks()
    if not ok:
        return {"ok": False, "why": f"installed, but it does not speak: {detail}", "steps": steps}
    return {"ok": True, "steps": steps + [f"it speaks (ready in {secs} s)"],
            "next": NEXT}


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("check", "install"):
        print(__doc__); sys.exit(2)
    r = check() if a[0] == "check" else install()
    print(json.dumps(r, ensure_ascii=False))
    sys.exit(0 if r.get("ok") else 1)
