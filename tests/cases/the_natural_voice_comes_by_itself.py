"""20 Dec 2026: the natural voice was something to ask for or to type a command for, and nobody who had just
installed knew it existed. On a PC that can run it (the installer leaves a note), the app installs it in the
background by itself, switches to it when it speaks, and says so. When it cannot be installed, the voice he has stays
and it is not tried for ever."""
import importlib.util, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const fs = require('fs'), path = require('path');
const state = process.argv[2], plan = JSON.parse(process.argv[3]);
const said = [], logs = []; let saved = 0, runs = 0;
const J = { P: { STATE: state, PY: 'python' }, settings: plan.settings || {}, log: (m) => logs.push(m), save: () => saved++, announce: (t) => said.push(t), on() {} };
require(process.argv[1])(J);
(async () => {
  const out = [];
  for (const r of plan.results) out.push(await J.autovoice.step(async () => { runs++; if (r === 'throw') throw new Error('boom'); return r; }));
  let mark = null; try { mark = JSON.parse(fs.readFileSync(path.join(state, 'voice-engines', 'auto.json'), 'utf8')); } catch {}
  console.log(JSON.stringify({ out, said, saved, runs, engine: J.settings.voiceEngine || null, mark }));
})();
"""


def go(mark, results, settings=None):
    with tempfile.TemporaryDirectory() as state:
        if mark is not None:
            os.makedirs(os.path.join(state, "voice-engines"))
            with open(os.path.join(state, "voice-engines", "auto.json"), "w", encoding="utf-8") as f:
                json.dump(mark, f)
        r = subprocess.run(["node", "-e", JS, os.path.join(ROOT, "app", "features", "voice", "autovoice.js"), state, json.dumps({"results": results, "settings": settings or {}})], capture_output=True, text=True, timeout=60)
        return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {"err": r.stderr[-400:]}


def run(check):
    o = go({"wanted": True}, [{"ok": True}])
    check("on a PC that was noted as able, it is installed and becomes his voice", o.get("out") == ["ready"] and o.get("engine") == "chatterbox" and o.get("saved") == 1, str(o))
    check("he says so, once", len(o.get("said", [])) == 1 and "natural voice" in o["said"][0], str(o.get("said")))
    check("and the note is gone: nothing is installed twice", o.get("mark") is None, str(o.get("mark")))
    o = go(None, [{"ok": True}])
    check("without the note nothing is installed (a PC that cannot run it, or one that was set up before)", o.get("out") == ["nothing"] and o.get("runs") == 0 and o.get("engine") is None, str(o))
    o = go({"wanted": True}, [{"ok": False, "why": "installing PyTorch (CUDA) failed"}, {"ok": True}])
    check("when it cannot be installed, the voice he has stays", o.get("out", [None])[0] == "failed" and o.get("engine") is None and o.get("said") == [], str(o))
    check("the reason is kept, and it is not tried again by itself", o.get("out") == ["failed", "nothing"] and o.get("runs") == 1 and "PyTorch" in str((o.get("mark") or {}).get("failed")), str(o))
    o = go({"wanted": True}, ["throw"])
    check("an install that breaks is a failure like any other, not a crash", o.get("out") == ["failed"], str(o))
    o = go({"wanted": True, "tries": 3}, [{"ok": True}])
    check("one that was started three times and never finished is given up", o.get("out") == ["gave up"] and o.get("runs") == 0, str(o))
    o = go({"wanted": True}, [{"ok": True}], {"voiceEngine": "elevenlabs:abc"})
    check("a voice the person chose themselves is not replaced", o.get("out") == ["ready"] and o.get("engine") == "elevenlabs:abc" and o.get("said") == [], str(o))
    # 23 Dec 2026: made with the installer's Python 3.12, chatterbox-tts brought its own torch 2.6.0, a build without CUDA, over the pinned one
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    spec = importlib.util.spec_from_file_location("setup_chatterbox_case", os.path.join(ROOT, "app", "features", "voice", "engines", "setup_chatterbox.py"))
    M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
    with tempfile.TemporaryDirectory() as d:
        M.DIR, M.PY, ran = os.path.join(d, "chatterbox"), os.path.join(d, "chatterbox", "python.exe"), []
        M.check, M.speaks = lambda: {"ok": True}, lambda: (os.path.exists(tuned) or os.path.exists(os.path.join(M.DIR, "new")), 1.0, "spoke")
        M.shutil = type("S", (), {"which": staticmethod(lambda n: n), "rmtree": staticmethod(shutil.rmtree)})
        tuned, offline = os.path.join(M.DIR, "tuned"), []
        real = subprocess.run

        def fake(cmd, **k):
            ran.append(cmd)
            if "venv" in cmd:
                os.makedirs(M.DIR, exist_ok=True)
                open(M.PY, "w").close()
                open(os.path.join(M.DIR, "pyvenv.cfg"), "w").write("version_info = 3.14.0\n")
                if offline:                                          # (uv made it and could not fetch pip)
                    return subprocess.CompletedProcess(cmd, 1, "", "network")
                os.makedirs(os.path.join(M.DIR, "Lib", "site-packages", "pip"))
            if "chatterbox-tts==0.1.7" in cmd:
                open(os.path.join(M.DIR, "new"), "w").close()
            return subprocess.CompletedProcess(cmd, 0, "", "")
        os.makedirs(M.DIR)
        open(M.PY, "w").close()
        open(os.path.join(M.DIR, "pyvenv.cfg"), "w").write("version = 3.12.7\n")
        try:
            subprocess.run = fake
            open(tuned, "w").close()
            kept = M.install()["ok"] and not ran
            os.remove(tuned); offline.append(1)
            failed = M.install()
            back = not failed["ok"] and "3.12.7" in open(os.path.join(M.DIR, "pyvenv.cfg")).read() and os.listdir(d) == ["chatterbox"]
            shutil.rmtree(M.DIR)
            clean = not M.install()["ok"] and os.listdir(d) == []
            os.makedirs(M.DIR); open(M.PY, "w").close()
            offline.clear(); ran.clear()
            first, second = M.install(), M.install()
        finally:
            subprocess.run = real
        check("one made with another Python that speaks is left alone", kept, "")
        check("...and one that does not is put back when the new one cannot be made", back, str(failed))
        check("one that got no pip does not stay in the way of the next try", clean and first["ok"], str(first))
        venvs = [c for c in ran if "venv" in c]
        check("it gets the Python its pinned versions are for, over one made with another, and once", first["ok"] and second["ok"] and len(venvs) == 1 and venvs[0][venvs[0].index("--python") + 1] == "3.14", str(ran)[:400])
    ins = open(os.path.join(ROOT, "install.ps1"), encoding="utf-8").read()
    check("the installer leaves the note at a first setup, on a card and a disk that can hold it", "voice-engines\\auto.json" in ins and "$gpuGb -ge 6" in ins and "-not $chosen" in ins and "$freeGb -ge 20" in ins, "")
    check("and can be told not to", "[switch]$NoNaturalVoice" in ins, "")
    check("the app does it after it has started", "'../../../features/voice/autovoice'" in open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8").read(), "")
