"""15 Dec 2026, a week of logs: every load of the natural voice went to the model's website first (238 "Fetching
files" lines), although its files had been on the disk since the day it was installed: slower, and no natural voice
at all when the connection is down. And one load that failed rested the natural voice for six hours. Now the worker
(voice/engines/chatterbox_worker.py) loads from the disk when the files are there, and goes online only when they are
missing or will not load; and a failed load rests ten minutes, then thirty, then two hours, then six, starting over
once a load has worked.

23 Dec 2026: Chatterbox is no longer maintained, and its setup took whatever version of it, of PyTorch and of the two
models was the newest that day. It takes the ones that are known to speak."""
import ast, json, os, queue, re, subprocess, tempfile, threading, time, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def worker_funcs():
    src = open(os.path.join(ROOT, "app", "features", "voice", "engines", "chatterbox_worker.py"), encoding="utf-8").read()
    keep = [n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name in ("have_model", "local_first", "go_offline", "pin")]
    ns = {"os": os, "sys": __import__("sys")}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "chatterbox_worker", "exec"), ns)
    return ns, src


class Out:
    """A worker's output: the lines it wrote before it ended."""
    def __init__(self, *lines):
        self.stdout = [json.dumps(l) + "\n" for l in lines]


def run(check):
    ns, src = worker_funcs()
    if "local_first" not in ns or "have_model" not in ns:
        check("the worker prefers the files it already has", False, "no local_first / have_model in chatterbox_worker.py")
    else:
        tmp = tempfile.mkdtemp(prefix="assistant-hub-")
        snap = os.path.join(tmp, "models--ResembleAI--chatterbox-turbo", "snapshots", "abc123")
        os.makedirs(snap)
        check("a model whose folder is there but empty is not there", ns["have_model"]("ResembleAI/chatterbox-turbo", tmp) is False, "")
        open(os.path.join(snap, "t3.safetensors"), "w").close()
        check("a model's files on the disk are found, another model's are not",
              ns["have_model"]("ResembleAI/chatterbox-turbo", tmp) is True and ns["have_model"]("ResembleAI/chatterbox", tmp) is False, "")

        mode, during = [], []
        def offline(on):
            mode.append(on)
        def load():
            during.append(mode[-1] if mode else False)
            return "the model"
        r = ns["local_first"](load, "x/y", have=lambda repo: True, offline=offline)
        check("the files are there: the model is loaded without asking the network, once",
              r == "the model" and during == [True] and mode == [True, False], f"{r} {during} {mode}")

        mode.clear(); during.clear()
        r = ns["local_first"](load, "x/y", have=lambda repo: False, offline=offline)
        check("the files are missing (a first run): online, as before", r == "the model" and during == [False] and True not in mode, f"{during} {mode}")

        mode.clear(); during.clear()
        def half():
            during.append(mode[-1] if mode else False)
            if during[-1]:
                raise FileNotFoundError("a file of the model is missing")
            return "the model"
        r = ns["local_first"](half, "x/y", have=lambda repo: True, offline=offline)
        check("the files are there but will not load (one is missing): it goes online for them, and loads",
              r == "the model" and during == [True, False] and mode[-1] is False, f"{r} {during} {mode}")
        try:
            ns["local_first"](lambda: 1 / 0, "x/y", have=lambda repo: False, offline=offline); raised = False
        except ZeroDivisionError:
            raised = True
        check("a load that fails online still fails out loud (the daemon rests the voice and says why)", raised, "")
        check("both models are loaded that way", src.count("local_first(") >= 3 and "ChatterboxTurboTTS.from_pretrained(device=\"cuda\")" in src
              and "REPO_ID" in src, "")

    asked = []
    lib = types.SimpleNamespace(snapshot_download=lambda **kw: asked.append(kw) or "the folder")
    ns["pin"](lib, "abc")
    got = [lib.snapshot_download(repo_id="x/y", token=None), lib.snapshot_download(repo_id="x/z", revision="main")]
    check("a model is fetched at the revision that is known to speak, whichever its library asks for",
          got == ["the folder"] * 2 and asked == [{"repo_id": "x/y", "token": None, "revision": "abc"}, {"repo_id": "x/z", "revision": "abc"}], str(asked))
    check("...both of them", len(re.findall(r'pin\(_\w+_lib, "[0-9a-f]{40}"\)', src)) == 2, "")
    setup = open(os.path.join(ROOT, "app", "features", "voice", "engines", "setup_chatterbox.py"), encoding="utf-8").read()
    check("and so are the packages it runs on", all(re.search(rf'"{p}==[\d.]+"', setup) for p in ("torch", "torchaudio", "chatterbox-tts")), "")

    # ---- the rest after a load that failed ----
    dsrc = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
    tree = ast.parse(dsrc)
    keep = [n for n in tree.body if (isinstance(n, ast.ClassDef) and n.name == "Chatterbox")
            or (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "CB_REST" for t in n.targets))]
    events = []
    dns = {"os": os, "json": json, "time": time, "queue": queue, "threading": threading, "subprocess": subprocess,
           "out": events.append, "RELOAD_WAIT": 3, "kill_tree": lambda p: None}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "tts_daemon", "exec"), dns)
    cb = dns["Chatterbox"]()
    rests = []
    for _ in range(6):
        cb.read(Out({"ready": False, "error": "OSError: the model did not load"}))
        rests.append(round(cb.down_until - time.monotonic()))
    check("a load that failed rests ten minutes, then thirty, then two hours, then six (not six hours at once)",
          rests == [600, 1800, 7200, 21600, 21600, 21600], str(rests))
    check("...each failure is still said, with its reason", sum("the model did not load" in str(e) for e in events) == 6, str(events[-1:]))
    cb.read(Out({"ready": True, "sr": 24000, "gb": 1.4}))
    cb.read(Out({"ready": False, "error": "OSError: the model did not load"}))
    check("...and once a load has worked, the next failure starts at ten minutes again", round(cb.down_until - time.monotonic()) == 600,
          str(round(cb.down_until - time.monotonic())))
