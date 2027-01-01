"""One health check: is this install whole, and if not, what is wrong and what to do about it.

Every part reports rows of {part, what, ok, why, fix}. ok is True (well), False (a problem: it always carries a fix
a person can act on) or None (a note: worth knowing, nothing to do). The installer ends with this list, the settings
window shows it, he reads it out when asked how he is, and a release is cut only when a fresh install passes it.
(19 Dec 2026: before, the installer, the parts as they start, the problems he may mention, the instance check and the
Models panel each said what was wrong in its own words, and none said what to do.)

  doctor.py                       the list, for a person; ends with 1 when there is a problem, else 0
  doctor.py --json                one line: {"ok", "rows": [...], "say": one sentence to speak}
  doctor.py --only a,b            only these parts (product, models, harness, hearing, voice, helpers, instance,
                                  brain, screen, guard, fit, running)

A part is a function below with @part("name") that yields rows: adding a check is adding a function. Standard
library only, and nothing here changes anything: it looks. No key and nothing a person said is ever in a row."""
import json, os, shutil, subprocess, sys, tempfile, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALL = "run install.cmd in the product folder again: it adds only what is missing"
PARTS = []


def part(name):
    def deco(fn):
        PARTS.append((name, fn))
        return fn
    return deco


def ok(what):
    return {"what": what, "ok": True, "why": "", "fix": "", "cure": ""}


def note(what, why=""):
    return {"what": what, "ok": None, "why": why, "fix": "", "cure": ""}


def bad(what, why, fix, cure=""):
    """cure: the name of a remedy the app applies by itself (engine/run/cure.js): then it is not the person's to do."""
    return {"what": what, "ok": False, "why": str(why)[:240], "fix": fix, "cure": cure}


def _json(path, default=None):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except FileNotFoundError:
        return default
    except (OSError, ValueError) as e:
        return e


def _settings():
    s = _json(P.data("settings.json"), {})
    return s if isinstance(s, dict) else {}


def _catalogue():
    c = _json(os.path.join(P.PLUGS, "catalogue.json"), {})
    return c if isinstance(c, dict) else {}


def _keys():
    k = _json(os.path.join(P.CONFIG, "keys.json"), {})
    return k if isinstance(k, dict) else {}


def _has_key(slot, kind):
    """is there a key for this part (its own place, else the service's)? Never the key."""
    ks = _keys()
    return bool(str(os.environ.get(f"NOTSKYNET_{slot.upper()}_KEY") or ks.get(slot) or ks.get(kind) or "").strip())


# ---------------------------------------------------------------- the product folder
@part("product")
def product():
    node = shutil.which("node")
    ver = ""
    if node:
        try:
            ver = subprocess.run([node, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
        except Exception:
            ver = ""
    try:
        major = int(ver.lstrip("v").split(".")[0])
    except ValueError:
        major = 0
    yield ok(f"Node.js {ver}") if major >= 18 else bad("Node.js 18 or newer", "not found" if not node else f"this is {ver or 'a version that does not answer'}",
                                                        "install Node.js from https://nodejs.org/, open a new terminal, then " + INSTALL)
    missing = [m for m in ("ws", "node-pty") if not os.path.isdir(os.path.join(P.ROOT, "app", "node_modules", m))]
    yield ok("the app's packages") if not missing else bad("the app's packages", "missing: " + ", ".join(missing), INSTALL)
    yield ok("his Python environment") if os.path.isfile(P.PY) else bad("his Python environment", "venv/ is not there", INSTALL)
    if os.path.isfile(P.PY):
        need = "faster_whisper, openwakeword, kokoro_onnx, sherpa_onnx, sounddevice, numpy, psutil, pystray, PIL, pyautogui, webview, pywinauto, pycaw, comtypes, pypdfium2, openpyxl"
        code = f"import importlib.util as u, sys; m=[n for n in '{need}'.replace(' ','').split(',') if u.find_spec(n) is None]; print(','.join(m))"
        try:
            r = subprocess.run([P.PY, "-c", code], capture_output=True, text=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            gone = r.stdout.strip() if r.returncode == 0 else "they could not be asked"
        except Exception as e:
            gone = f"they could not be asked ({type(e).__name__})"
        # (his to add himself, unless he tried and could not: engine/run/cure.js)
        tried = _json(os.path.join(P.STATE, "cures.json"), {})
        tried = isinstance(tried, dict) and time.time() * 1000 - ((tried.get("python-packages") or {}).get("at") or 0) < 86400_000
        yield ok("his Python packages") if not gone else bad("his Python packages", "missing: " + gone, INSTALL, "" if tried or gone.startswith("they could") else "python-packages")
    yield ok("git") if shutil.which("git") else note("git was not found", "he runs without it, but cannot make a brain or update himself")
    try:
        free = shutil.disk_usage(P.HOME_DIR if os.path.isdir(P.HOME_DIR) else os.path.expanduser("~")).free / 2**30
        yield ok(f"{free:.0f} GB free where his data is") if free >= 2 else bad("room on the disk", f"{free:.1f} GB free where his data is", "free at least 2 GB on that drive")
    except OSError:
        pass


# ---------------------------------------------------------------- the models he ships with
MODELS = [("kokoro-v1.0.onnx", 311, "his voice (Kokoro)"), ("voices-v1.0.bin", 27, "his voice's voices"), ("spk.onnx", 25, "the voiceprint model")]


@part("models")
def models():
    for rel, mb, what in MODELS:
        f = os.path.join(P.MODEL, rel)
        try:
            size = os.path.getsize(f)
        except OSError:
            size = 0
        yield ok(what) if size >= mb * 900 * 1024 else bad(what, "not there" if not size else "the file is cut short", INSTALL)
    # what every wake word needs (the word's own model is fetched or made when it is chosen)
    try:
        import importlib.util
        spec = importlib.util.find_spec("openwakeword")
    except Exception:
        spec = None
    if spec and spec.origin:
        d = os.path.join(os.path.dirname(spec.origin), "resources", "models")
        gone = [f for f in ("silero_vad.onnx", "melspectrogram.onnx", "embedding_model.onnx") if not os.path.isfile(os.path.join(d, f))]
        # the speech model: he fetches a missing one himself as he starts, so it is said, not a fault (22 Dec 2026)
        try:
            sys.path.insert(0, os.path.join(P.ROOT, "app", "features", "ears"))
            import speechmodel
            lack = [n for n in speechmodel.wanted(bool(shutil.which("nvidia-smi")), P.settings().get("hearingEngine")) if not speechmodel.here(n)] if importlib.util.find_spec("faster_whisper") else []
            yield ok("his speech model") if not lack else note("his speech model is not all here yet: " + ", ".join(lack), "he fetches it as he starts, and hears you once it is there")
        except Exception:
            pass
        yield ok("the wake word's models") if not gone else bad("the wake word's models", "missing: " + ", ".join(gone), INSTALL)


# ---------------------------------------------------------------- what does the thinking
HARNESS = {"claude-code": ("claude", "Claude Code", "@anthropic-ai/claude-code", "claude auth login"), "codex": ("codex", "Codex", "@openai/codex", "codex login"),
           "opencode": ("opencode", "OpenCode", "opencode-ai", "opencode auth login")}

# how each says whether it is signed in: exit code 0 yes, 1 no (OpenCode cannot tell, and has free models)
SIGNED_IN = {"claude-code": ["auth", "status"], "codex": ["login", "status"]}


def _exit(cmd):
    try:
        return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode
    except Exception:
        return None


def local_model(chosen):
    """A model Ollama holds here as the mind: do his instructions fit in what it can read at once? What does not fit
    is cut without a word (22 Dec 2026: 20,000 tokens of them into a context of 16,384)."""
    if not chosen.startswith("ollama/"):
        return
    model, chars = chosen[len("ollama/"):], 0
    conf = _json(P.data("opencode.json"), {})                      # (what OpenCode was started with; before its first start, the other harness's)
    if isinstance(conf, dict):
        chars = len(str(((conf.get("agents") or {}).get("assistant") or {}).get("system") or ""))
    if not chars:
        try:
            chars = os.path.getsize(P.data("run", "prompt-claude-code.txt"))
        except OSError:
            return
    at = (os.environ.get("OLLAMA_HOST") or "127.0.0.1:11434").replace("0.0.0.0", "127.0.0.1")
    try:
        import urllib.request
        rq = urllib.request.Request((at if "://" in at else "http://" + at).rstrip("/") + "/api/show", json.dumps({"model": model}).encode(), {"content-type": "application/json"})
        with urllib.request.urlopen(rq, timeout=3) as r:
            params = str(json.load(r).get("parameters") or "")
    except (OSError, ValueError) as e:
        yield note(f"Ollama was not heard about {model[:60]}", f"{e}: whether his instructions fit in its context cannot be told")
        return
    words = [x.split() for x in params.splitlines()]
    context = next((w[1] for w in words if len(w) == 2 and w[0] == "num_ctx"), os.environ.get("OLLAMA_CONTEXT_LENGTH") or "")
    need = f"his instructions are about {chars // 4:,} tokens"         # (four characters a token, near enough)
    if not context.isdigit():
        yield note(f"{model[:60]} sets no context size of its own", f"{need}, and Ollama gives a model without num_ctx 4,096 on a card under 24 GB: what does not fit is cut")
    elif int(context) <= chars // 4:
        yield bad(f"the context of {model[:60]} is too small", f"{need} and it reads {int(context):,} at once: the rest is cut",
                  "make a copy of it with a larger num_ctx (a Modelfile with FROM and PARAMETER num_ctx, then ollama create), or name another model in self/settings/settings.json (Settings, under Thinking, says where that file is)")
    else:
        yield ok(f"his instructions fit in the context of {model[:60]}")


@part("connections")
def connections():
    """What they connected (the ability connect), by how the last look at each went: nothing is opened for it."""
    for name, c in sorted(_json(os.path.join(P.STATE, "marks", "connections.json"), {}).items()):
        if c.get("state") in ("signed_out", "refused", "changed"):
            yield bad(f"the connection {name}", str(c.get("why") or "")[:160], f"ask him to connect {name} again" if c["state"] != "changed" else f"ask him to look at {name} again: its page has changed")
        else:
            yield ok(f"the connection {name}")


@part("harness")
def harness():
    chosen = str(_settings().get("harness") or "claude-code")
    if chosen not in HARNESS:
        if os.path.isfile(os.path.join(P.MODELS, chosen, "index.js")):
            yield note(f"his mind runs on {chosen}", "a harness of your own: not looked at here")
        else:
            yield bad(f"the harness \"{chosen[:40]}\"", "there is no such harness in app/features/models", "name one that is there in self/settings/settings.json, as \"harness\" (Settings, under Thinking, says where that file is)")
        return
    if chosen == "opencode":
        yield from local_model(str((_settings().get("opencode") or {}).get("model") or ""))
    cmd, label, pkg, signin = HARNESS[chosen]
    if shutil.which(cmd):
        yield ok(f"{label} is installed")
        other = str((_settings().get(chosen) or {}).get("provider") or "claude") != "claude"      # (another provider's key, no login)
        code = None if other or chosen not in SIGNED_IN else _exit([shutil.which(cmd)] + SIGNED_IN[chosen])
        if code == 0:
            yield ok(f"{label} is signed in")
        elif code == 1:
            yield note(f"{label} is not signed in", f"run '{signin}' in a terminal: he cannot think before that")
        elif not other:
            yield note(f"{label} must be signed in", f"whether it is cannot be seen from here: run '{signin}' once if he does not answer")
    else:
        yield bad(f"{label}, which does his thinking", f"the program '{cmd}' was not found",
                  f"run: npm install -g {pkg}   then sign in with '{signin}', or name another harness in self/settings/settings.json (Settings, under Thinking, says where that file is)")


# ---------------------------------------------------------------- hearing and voice
def _engine(name, label):
    cat = _catalogue().get("parts", {}).get(name, {})
    value = str(_settings().get(cat.get("setting", "")) or "").strip()
    builtin = cat.get("builtin") or {}
    kind = value.split(":", 1)[0].strip().lower() if value else str(cat.get("default") or "")
    if not value or kind in builtin:
        yield ok(f"{label}: {builtin.get(kind, kind)}")
        return
    sys.path.insert(0, HERE)
    import engines
    try:
        got = engines.resolve(value, name)
    except Exception as e:
        yield bad(f"{label}: the setting \"{kind[:40]}\"", f"{kind[:40]}: {e}" if kind[:40] not in str(e) else e, f"name what does the {name} in self/settings/settings.json (Settings, under Thinking, says where that file is)")
        return
    where = (engines.PROVIDERS.get(got.get("kind")) or {}).get("label") or ("an engine you added" if got.get("kind") == "added" else "a server of your own")
    if got.get("kind") != "added" and engines.vendor(got.get("kind")) and not _has_key(name, got.get("kind")):
        yield bad(f"{label}: {where}", "no key for it was found",
                  f"put your key in self/settings/keys.json as \"{got['kind']}\", or name another {name} in self/settings/settings.json (Settings, under Thinking, says where that file is)")
    else:
        yield ok(f"{label}: {where}")


@part("hearing")
def hearing():
    yield from _engine("hearing", "Hearing")


@part("voice")
def voice():
    yield from _engine("voice", "Voice")


def _pc():
    """What this PC has: {"ram": GB of memory, "gpu": GB on its NVIDIA card or None}. (NOTSKYNET_DOCTOR_PC gives it
    for a check of the checks.)"""
    if os.environ.get("NOTSKYNET_DOCTOR_PC"):
        return json.loads(os.environ["NOTSKYNET_DOCTOR_PC"])
    ram, gpu = 0, None
    try:
        import ctypes

        class MS(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "avail", "a", "b", "c", "d", "e")]
        ms = MS(); ms.dwLength = ctypes.sizeof(MS)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms)):
            ram = round(ms.total / 2**30)
    except Exception:
        pass
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode == 0 and r.stdout.strip():
            gpu = round(int(r.stdout.strip().splitlines()[0]) / 1024)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return {"ram": ram, "gpu": gpu}


NATURAL_GPU_GB, NATURAL_RAM_GB = 6, 12


@part("fit")
def fit():
    """Does what is chosen fit this PC? What does not is put right by the app itself (a row with a cure: engine/run/cure.js),
    and he says what he changed. 20 Dec 2026: a setup that could not work on a PC was the person's to understand and
    to change in a settings file."""
    if str(_settings().get("voiceEngine") or "").strip() != "chatterbox":
        yield ok("His voice fits this PC")
        return
    pc = _pc()
    engines_dir = os.path.join(P.STATE, "voice-engines")
    installed = os.path.exists(os.path.join(P.CHATTERBOX, "Scripts", "python.exe"))
    coming = bool((_json(os.path.join(engines_dir, "auto.json"), {}) or {}).get("wanted"))
    why = ""
    if pc.get("gpu") is None:
        why = "this PC has no NVIDIA graphics card, which the natural voice needs"
    elif pc["gpu"] < NATURAL_GPU_GB:
        why = f"its graphics card has {pc['gpu']} GB of memory and the natural voice needs {NATURAL_GPU_GB}"
    elif pc.get("ram") and pc["ram"] < NATURAL_RAM_GB:
        why = f"this PC has {pc['ram']} GB of memory and the natural voice needs {NATURAL_RAM_GB} to run beside everything else"
    elif not installed and not coming:
        why = "the natural voice is chosen but is not installed"
    if why:
        yield bad("The natural voice on this PC", why, "nothing for you to do: he switches to his lighter voice by himself", cure="voice-kokoro")
    else:
        yield ok("The natural voice fits this PC")


@part("helpers")
def helpers():
    cat = _catalogue()
    prov, s = cat.get("providers", {}), _settings()
    for name, p in cat.get("parts", {}).items():
        if p.get("builtin"):
            continue
        value = str(s.get(p.get("setting", "")) or "").strip()
        kind = value.split(":", 1)[0].strip().lower()
        pr = prov.get(kind)
        if not value or not pr:
            continue                              # follows the harness, or one of its own models: the harness's business
        if pr.get("base") and pr.get("auth") != "none" and not _has_key(p.get("key", "helpers"), kind):
            yield bad(f"{p.get('label', name)}: {pr.get('label', kind)}", "no key for it was found",
                      f"put your key in self/settings/keys.json as \"{kind}\", or let {p.get('label', name)} follow the harness")
        else:
            yield ok(f"{p.get('label', name)}: {pr.get('label', kind)}")


# ---------------------------------------------------------------- the person's own data
@part("instance")
def instance():
    for name in ("settings.json", "keys.json"):
        f = os.path.join(P.CONFIG, name)
        v = _json(f, None)
        if isinstance(v, Exception) or (v is not None and not isinstance(v, dict)):
            yield bad(f"self/settings/{name}", f"self/settings/{name} cannot be read as JSON" + (f" ({type(v).__name__})" if isinstance(v, Exception) else ""),
                      f"open {f} and repair it (a missing comma or quote), or move it away: he starts with his defaults")
    try:
        os.makedirs(P.STATE, exist_ok=True)
        t = os.path.join(P.STATE, f".doctor-{os.getpid()}")
        open(t, "w").close()
        os.remove(t)
        yield ok("his data folder can be written")
    except OSError as e:
        yield bad("his data folder", f"{P.STATE} cannot be written ({type(e).__name__})", "check that the folder is yours and that the disk is not full")
    if not os.path.isfile(os.path.join(P.BRAIN, "instructions.md")):
        yield note("his memory is not made yet", "it is made the first time he starts")
        return
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "instancecheck.py"), "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=90, env=dict(os.environ, PYTHONPATH=os.pathsep.join([P.SETUP, P.APPS, os.environ.get("PYTHONPATH", "")])), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        probs = (json.loads(r.stdout.strip().splitlines()[-1]) or {}).get("problems") or []
    except Exception as e:
        yield note("his own files could not be looked through", type(e).__name__)
        return
    if not probs:
        yield ok("his own files (settings, instructions, skills, abilities)")
    for p in probs[:6]:
        yield bad("one of his own files", str(p)[:200], "ask him to repair it (\"fix your own files\"), or put the file back from the brain's history (it is a git repository)")
    if len(probs) > 6:
        yield note(f"and {len(probs) - 6} more of his own files")


# ---------------------------------------------------------------- the brain, and the screen
def _app_runs():
    live = _json(P.data("problems.json"), None)
    return isinstance(live, dict) and time.time() - float(live.get("at") or 0) <= FRESH


def _brain_runs():
    """Does the brain's own program run? It holds a lock while it does (app/core/memory/brain/__main__.py)."""
    try:
        import msvcrt
        with open(os.path.join(P.BRAIN_SETTINGS, "run.lock"), "rb") as f:
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
    except (FileNotFoundError, ImportError):
        return False
    except OSError:
        return True
    return False


@part("brain")
def brain():
    py = P.PY if os.path.isfile(P.PY) else sys.executable
    r = subprocess.run([py, "-B", "-c", "import brain.__main__"], cwd=P.SHARED_CODE_SET or P.WIKI, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    yield ok("the brain's program loads") if r.returncode == 0 else bad("the brain's program", (r.stderr.strip().splitlines() or ["it did not start"])[-1], INSTALL)
    home = P.SHARED_HOME
    if not home:
        yield note("he has no brain of its own", "a new assistant gets one at his first start, which needs git; one with notes of his own keeps them in his folder")
        return
    if not os.path.isdir(os.path.join(home, "me")):
        yield bad("the brain's pages", f"they are not in {home}", "put that folder back, or name the right one in self/settings/settings.json under \"brain\", \"home\"; until then he goes on with his own folder")
        return
    yield ok(f"the brain's pages are in {home}")
    if not shutil.which("git"):
        yield bad("the brain's history", "git was not found, and nothing is written in the brain without it", "install git from https://git-scm.com, then restart him from the tray icon")
    elif not os.path.isdir(os.path.join(home, ".git")):
        yield bad("the brain's history", f"{home} has no .git folder, and nothing is written there without one", f'run: git init "{home}"')
    else:
        yield ok("the brain keeps its history")
    if _brain_runs():
        yield ok("the brain's own program is running")
        said = subprocess.run([py, "-B", "-c", f"import json; from brain import connect, health; print(json.dumps(health.state()['wrong'] + {'connect.lags()' if P.REAL else '[]'}))"], cwd=P.SHARED_CODE_SET or P.WIKI, env={**os.environ, "BRAIN_HOME": home},
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            wrong = json.loads(said.stdout)
        except ValueError:
            wrong = [(said.stderr.strip().splitlines() or ["its state cannot be read"])[-1]]
        for line in wrong:
            yield bad("the brain", line, "see: python -m brain check")
        if said.returncode == 0 and not wrong:
            yield ok("the brain hears what is plugged in, and reads it")
    elif _app_runs() and os.path.normcase(P.SHARED_CODE_SET) == os.path.normcase(P.WIKI):
        yield bad("the brain's own program", "it is not running, so nothing new is read", "nothing for you to do: he starts it himself", cure="brain-run")
    else:
        yield note("the brain's own program is not running now", "nothing new is read until it does")


@part("screen")
def screen():
    gone = [m for m in ("ws", "node-pty", "@xterm/xterm", "@xterm/addon-fit", "@xterm/headless", "@xterm/addon-serialize") if not os.path.isdir(os.path.join(P.ROOT, "app", "node_modules", *m.split("/")))]
    yield ok("the packages of his screen") if not gone else bad("the packages of his screen", "missing: " + ", ".join(gone), INSTALL)
    at = os.path.join(P.ROOT, "app", "features", "screen", "os")
    sys.path.insert(0, at)
    import client
    there = client.who(P.STATE)
    if there:
        yield ok("his screen's program answers" + (f", with {there['terminals']} open in it" if there.get("terminals") else ""))
        return
    # not open now: one of its own is started in a throwaway home, asked, and ended
    home, p = tempfile.mkdtemp(prefix="doctor-screen-"), None
    try:
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        env = {k: v for k, v in os.environ.items() if not k.startswith("NOTSKYNET_")}
        p = subprocess.Popen([os.path.join(sys.base_prefix, "python.exe"), os.path.join(at, "server.py"), "--home", home, "--brain", home, "--port", str(port)], env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        late = time.monotonic() + 20
        while not there and p.poll() is None and time.monotonic() < late:
            time.sleep(0.2)
            there = client.who(os.path.join(home, "state"))
        why = "" if there else (p.stderr.read().decode("utf-8", "replace").strip().splitlines() or ["it ended"])[-1] if p.poll() is not None else "it did not answer"
    except OSError as e:
        why = type(e).__name__
    finally:
        if p:
            p.kill()
            p.wait()
        shutil.rmtree(home, ignore_errors=True)
    yield ok("his screen's program answers when it is started") if there else bad("his screen's program", why, INSTALL + "; if it stays, the desktop orb does its work")


# ---------------------------------------------------------------- the guard really judges
@part("guard")
def guard():
    """Asked for real, in a throwaway home (nothing of this reaches the person's record): a command it must stop
    (only judged, never run) and a harmless one."""
    g = os.path.join(P.ROOT, "app", "core", "engine", "guard", "guard.py")
    home = tempfile.mkdtemp(prefix="doctor-guard-")
    try:
        for sub in ("state", "config", "brain"):
            os.mkdir(os.path.join(home, sub))
        env = {k: v for k, v in os.environ.items() if not k.startswith("NOTSKYNET_")}
        env.update(ASSISTANT="1", NOTSKYNET_HOME=home, NOTSKYNET_ROOT=P.ROOT, PYTHONPATH=os.pathsep.join([P.SETUP, P.APPS, os.environ.get("PYTHONPATH", "")]))

        def asked(cmd):
            r = subprocess.run([sys.executable, g], input=json.dumps({"tool_name": "PowerShell", "tool_input": {"command": cmd}, "cwd": home}).encode("utf-8"),
                               capture_output=True, timeout=45, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return r.returncode, b'"deny"' in r.stdout
        stops, lets = asked("git push --force"), asked("echo ok")
    except Exception as e:
        stops, lets = (1, False), (1, False)
        why = type(e).__name__
    else:
        why = "it let through what it must stop" if not stops[1] else "it stopped a harmless command" if lets[1] else "it ended with an error"
    finally:
        shutil.rmtree(home, ignore_errors=True)
    if stops == (0, True) and lets == (0, False):
        yield ok("the safety guard judges: it stops what it must and lets the rest through")
    else:
        yield bad("the safety guard", why, "do not use him until this is repaired: " + INSTALL + "; if it stays, the product folder was changed (git status there shows what)")


# ---------------------------------------------------------------- what the running app says
FIXES = [("microphone", "plug in or switch on a microphone, and allow desktop apps to use it: Windows Settings, Privacy, Microphone"),
         ("listener", "he restarts it himself within a minute; if it stays, restart him from the tray icon"),
         ("speech model", "it loads at start (the first start downloads it): give it a few minutes; if it stays, restart him from the tray icon"),
         ("voice engine", "he restarts it himself within a minute; if it stays, restart him from the tray icon"),
         ("is not running", "sign in to the harness in a terminal if you never have, then start his session again: Settings, under Thinking"),
         ("proxy", "start the proxy, or restart him: he goes on without it"),
         ("browser", "install Microsoft Edge or Chrome: his screen, and Settings on it, are drawn by one"),
         ("display folder", "check that his data folder is yours and that the disk is not full"),
         ("own files", "ask him to repair it (\"fix your own files\")")]
FRESH = 150               # seconds: the app writes what it knows every minute


@part("running")
def running():
    live = _json(P.data("problems.json"), None)
    if not isinstance(live, dict) or time.time() - float(live.get("at") or 0) > FRESH:
        yield note("the app is not running now", "what is wrong while he runs is seen only then")
        return
    probs = [str(p) for p in live.get("problems") or []]
    for p in probs[:8]:
        fix = next((f for k, f in FIXES if k in p.lower()), "restart him from the tray icon; if it stays, ask him for his health report")
        yield bad(p[:1].upper() + p[1:160], "the running app reports it", fix)
    for name, st in (live.get("parts") or {}).items():
        if isinstance(st, dict) and st.get("state") in ("starting", "loading"):
            yield note(f"{name} is still {st['state']}", str(st.get("detail") or "")[:80])
    if not probs:
        yield ok("he is running, and reports nothing wrong")
    try:
        day = time.time() - 86400
        n = sum(1 for line in open(P.data("heal.jsonl"), encoding="utf-8") if '"repair": false' not in line and float((json.loads(line) or {}).get("t") or 0) > day)
        if n:
            yield note(f"he repaired a part of himself {n} time{'s' if n != 1 else ''} in the last day", "his health report says which")
    except (OSError, ValueError, TypeError):
        pass


# ---------------------------------------------------------------- the list
def run(only=None):
    rows = []
    for name, fn in PARTS:
        if only and name not in only:
            continue
        try:
            got = list(fn())
        except Exception as e:                     # a check that broke is a problem of its own, not a silence
            got = [bad(f"the check of {name}", f"{type(e).__name__}: {e}", "this is a fault in the product: say so where you got it")]
        for r in got:
            if r["ok"] is False and not r["fix"]:
                r["fix"] = "restart him from the tray icon; if it stays, ask him for his health report"
            rows.append({"part": name, "what": r["what"], "ok": r["ok"], "why": str(r["why"]), "fix": r["fix"], "cure": r.get("cure", "")})
    # (what he puts right by himself is not a thing that needs the person)
    wrong = [r for r in rows if r["ok"] is False and not r["cure"]]
    if not wrong:
        n = sum(1 for r in rows if r["ok"])
        say = f"Everything checks out: {n} check{'s' if n != 1 else ''}, nothing wrong." if all(r["ok"] is not False for r in rows) else "Nothing needs you: what is wrong he puts right himself."
    else:
        first = "; ".join(f"{r['what']} ({r['why']}): {r['fix']}" for r in wrong[:2])
        say = (f"{'One thing needs' if len(wrong) == 1 else str(len(wrong)) + ' things need'} you. {first}." + (f" And {len(wrong) - 2} more: Settings, under This PC, has the list." if len(wrong) > 2 else ""))
    return {"ok": not wrong, "rows": rows, "say": say}


def main(argv):
    only = None
    if "--only" in argv:
        only = {x.strip() for x in argv[argv.index("--only") + 1].split(",") if x.strip()}
    out = run(only)
    if "--json" in argv:
        print(json.dumps(out, ensure_ascii=False))
    else:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        for r in out["rows"]:
            mark = "ok      " if r["ok"] else "problem " if r["ok"] is False else "note    "
            print(f"  {mark} {r['what']}" + (f": {r['why']}" if r["why"] else ""))
            if r["fix"]:
                print(f"           fix: {r['fix']}")
        print(out["say"])
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
