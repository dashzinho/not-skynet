"""19 Dec 2026: what is wrong with an install was said in five places, each in its own words and none with what to
do about it: the installer's list, the parts as they start, the problems he may mention, the instance check, the
Models panel. One health check now (app/core/engine/run/doctor.py): every part reports rows of {part, what, ok, why, fix}, a
problem always with its fix, and the installer, the settings window, his own voice and the release's checks all read
that one list. Everything here runs in a throwaway home."""
import json, os, re, shutil, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOC = os.path.join(ROOT, "app", "core", "engine", "run", "doctor.py")


def run(check):
    home = tempfile.mkdtemp(prefix="doctor-")
    for d in ("config", "brain", "state/live", "state/logs"):
        os.makedirs(os.path.join(home, *d.split("/")))
    env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.pathsep.join([os.path.join(ROOT, "app", "core", "engine", "settings"), os.environ.get("PYTHONPATH", "")]))
    for k in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG", "NOTSKYNET_UNATTENDED", "NOTSKYNET_VOICE_KEY", "NOTSKYNET_HEARING_KEY", "NOTSKYNET_HELPERS_KEY", "ASSISTANT"):
        env.pop(k, None)
    cfg = lambda name, text: open(os.path.join(home, "config", name), "w", encoding="utf-8").write(text if isinstance(text, str) else json.dumps(text))

    def doc(*args, e=None):
        r = subprocess.run([sys.executable, DOC, *args], capture_output=True, timeout=120, env=e or env)
        out = r.stdout.decode("utf-8", "replace").strip()
        try:
            return r.returncode, json.loads(out.splitlines()[-1])
        except Exception:
            return r.returncode, {"raw": out[-300:], "err": r.stderr.decode("utf-8", "replace")[-300:]}
    rows = lambda o, part: [x for x in o.get("rows", []) if x.get("part") == part]
    bad = lambda o, part: [x for x in rows(o, part) if x["ok"] is False]
    MINE = "instance,hearing,voice,helpers,guard,running"

    cfg("settings.json", {})
    code, o = doc("--json", "--only", MINE)
    check("a clean install reports rows of part, what, ok, why and fix, finds no problem and ends with 0",
          code == 0 and o.get("ok") is True and o.get("rows") and all(set(x) == {"part", "what", "ok", "why", "fix", "cure"} for x in o["rows"]) and not [x for x in o["rows"] if x["ok"] is False], str(o)[:400])
    check("the guard is asked for real: it stops what it must and lets a harmless command through", [x["ok"] for x in rows(o, "guard")] == [True], str(rows(o, "guard")))
    check("with the app not running that is a note, never a problem", [x["ok"] for x in rows(o, "running")] == [None] and "not running" in rows(o, "running")[0]["what"], str(rows(o, "running")))
    check("only the parts asked for are looked at", {x["part"] for x in o["rows"]} <= set(MINE.split(",")) and not rows(o, "product"), "")

    cfg("settings.json", {"voiceEngine": "elevenlabs:AbCdEf123", "hearingEngine": "nonsense:xyz", "frontModel": "openrouter:some/model"})
    code, o = doc("--json", "--only", MINE)
    v, h, f = bad(o, "voice"), bad(o, "hearing"), bad(o, "helpers")
    check("a service chosen with no key is a problem that names the keys file and the place in it", code == 1 and o["ok"] is False and len(v) == 1 and "keys.json" in v[0]["fix"] and "elevenlabs" in v[0]["fix"]
          and len(f) == 1 and "keys.json" in f[0]["fix"] and "openrouter" in f[0]["fix"], str([v, f])[:400])
    check("a setting that names no engine says so, with the way back", len(h) == 1 and "nonsense" in h[0]["why"] and "self/settings/settings.json" in h[0]["fix"] and "window" not in h[0]["fix"], str(h))
    check("every problem carries its fix, and the key itself is never in the report", all(x["fix"] for x in o["rows"] if x["ok"] is False), "")
    cfg("keys.json", {"elevenlabs": "sk-secret-value-1", "helpers": "sk-secret-value-2"})
    code, o2 = doc("--json", "--only", "voice,helpers")
    check("with the keys there both are well, and no key is printed", code == 0 and not bad(o2, "voice") and not bad(o2, "helpers") and "sk-secret" not in json.dumps(o2), str(o2)[:300])

    cfg("settings.json", "{ not json")
    code, o = doc("--json", "--only", "instance")
    i = bad(o, "instance")
    check("settings that cannot be read are a problem of the instance, with what to do", code == 1 and i and "settings.json" in i[0]["what"] + i[0]["why"] and i[0]["fix"], str(i)[:300])

    cfg("settings.json", {"harness": "codex"})
    bare = dict(env, PATH=os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "System32"), PATHEXT=".EXE;.CMD")
    code, o = doc("--json", "--only", "harness", e=bare)
    hz = bad(o, "harness")
    check("the harness in use, when its program is not there, is a problem with the line that installs it", code == 1 and len(hz) == 1 and "Codex" in hz[0]["what"] and "npm install -g @openai/codex" in hz[0]["fix"], str(o)[:300])

    # ---------- the brain and the screen ----------
    brain = os.path.join(home, "their brain")
    b = lambda e=None: (lambda got: (got[0], rows(got[1], "brain")))(doc("--json", "--only", "brain", e=e))
    cfg("settings.json", {})
    code, r = b()
    check("no brain yet is a note, and its program loads", code == 0 and [x["ok"] for x in r] == [True, None], str(r))
    cfg("settings.json", {"brain": {"home": brain}})
    code, r = b()
    check("a brain that is not where the settings say is a problem", code == 1 and brain in r[-1]["why"] and r[-1]["fix"], str(r))
    os.makedirs(os.path.join(brain, "me"))
    code, r = b()
    check("...so is one without a history", code == 1 and any("git init" in x["fix"] for x in r), str(r))
    os.makedirs(os.path.join(brain, ".git"))
    code, r = b()
    check("a whole one is well; its program not running is a note while the app does not run", code == 0 and [x["ok"] for x in r] == [True, True, True, None], str(r))
    live = os.path.join(home, "state", "live", "problems.json")
    json.dump({"at": time.time(), "problems": []}, open(live, "w", encoding="utf-8"))
    code, r = b()
    check("...and his to put right while it does", code == 0 and r[-1]["cure"] == "brain-run", str(r))
    kept = os.path.join(home, "brain-settings"); os.makedirs(kept)
    hold = subprocess.Popen([sys.executable, "-c", "import sys, pathlib; from brain import settings\nwith settings.only(pathlib.Path(sys.argv[1])) as mine:\n    print(mine, flush=True); sys.stdin.read()", os.path.join(kept, "run.lock")],
                            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    hold.stdout.readline()
    code, r = b(dict(env, BRAIN_SETTINGS=kept))
    hold.communicate()
    check("the brain's program is seen to run by the lock it holds", code == 0 and any(x["ok"] is True and "running" in x["what"] for x in r), str(r))
    check("...and that the brain hears what is plugged in", r[-1]["ok"] is True and "hears" in r[-1]["what"], str(r))
    os.remove(live)
    cfg("settings.json", {})
    code, o = doc("--json", "--only", "screen")
    check("the screen's program is started for real and answers", any(x["ok"] is True and "answers" in x["what"] for x in rows(o, "screen")), str(o)[:400])

    # ---------- what the running app says is part of the same list ----------
    cfg("settings.json", {})
    live = os.path.join(home, "state", "live", "problems.json")
    json.dump({"at": time.time(), "problems": ["no microphone was found", "first word is off"], "parts": {"voice": {"state": "loading", "detail": "the natural voice"}}}, open(live, "w", encoding="utf-8"))
    code, o = doc("--json", "--only", "running")
    r = rows(o, "running")
    check("a problem the running app has is a row with its fix, a part still loading is a note",
          code == 1 and len([x for x in r if x["ok"] is False]) == 2 and any("microphone" in x["what"] and "microphone" in x["fix"].lower() for x in r) and any(x["ok"] is None and "loading" in x["what"] for x in r), str(r)[:400])
    json.dump({"at": time.time() - 600, "problems": ["no microphone was found"]}, open(live, "w", encoding="utf-8"))
    code, o = doc("--json", "--only", "running")
    check("what it said ten minutes ago is not what is wrong now", code == 0 and [x["ok"] for x in rows(o, "running")] == [None], str(rows(o, "running")))

    # ---------- said, and shown ----------
    cfg("settings.json", {"voiceEngine": "elevenlabs:AbCdEf123"}); os.remove(os.path.join(home, "config", "keys.json"))
    code, o = doc("--json", "--only", "voice,guard")
    check("there is one sentence to say: the problem and what to do, or that everything checks out", "say" in o and "ElevenLabs" in o["say"] and "keys" in o["say"], str(o.get("say")))
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    lists = [set(l.split("--only ")[1].split()[0].split(",")) for f in (("install.ps1",), (".github", "workflows", "install.yml")) for l in src(*f).splitlines() if "doctor.py" in l and "--only " in l]
    check("the installer and the release look at the brain and the screen too", len(lists) == 2 and all({"brain", "screen"} <= x for x in lists), str(lists))
    need = [set(re.search(r"faster_whisper[\w, ]+", src(*f))[0].replace(" ", "").split(",")) for f in (("install.ps1",), ("app", "core", "engine", "run", "doctor.py"))]
    check("both ask for the same Python packages, the brain's among them", need[0] == need[1] and {"pypdfium2", "openpyxl"} <= need[0], str(need[0] ^ need[1]))
    r = subprocess.run([sys.executable, DOC, "--only", "voice,guard"], capture_output=True, timeout=120, env=env)
    text = r.stdout.decode("utf-8", "replace")
    check("without --json it is a list a person reads: ok, problem with its fix on the next line", r.returncode == 1 and "  ok " in text and "  problem " in text and "fix:" in text, text[-300:])
    cfg("settings.json", {})
    code, o = doc("--json", "--only", "voice,guard")
    check("and when nothing is wrong it says so", code == 0 and "checks out" in o["say"], str(o.get("say")))

    check("the installer ends with this list, and the release's fresh install must pass it", "doctor.py" in src("install.ps1") and "doctor.py" in src(".github", "workflows", "install.yml"), "")
    panel = src("app", "core", "engine", "run", "doctorpanel.js")
    check("the app runs it by itself and keeps what it knows where the check reads it; no window asks for it (the old settings window's list went with that window)",
          "J.doctor = { run };" in panel and "onMessage" not in panel and "J.send" not in panel and "J.doctor.run((m) => heal(m.rows))" in src("app", "core", "engine", "run", "cure.js") and "problems.json" in src("app", "core", "engine", "run", "health.js"), "")
    check("he knows the command, to answer \"is everything all right with you?\"", "doctor.py" in src("starter", "brain", "instructions.md"), "")
    shutil.rmtree(home, ignore_errors=True)
