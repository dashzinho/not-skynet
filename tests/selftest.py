"""Assistant self-test: every behaviour that was fixed or built gets a check here, so a change (by hand or by Assistant's
own nightly self-review) cannot quietly break it. About five minutes, no microphone, no speakers, no session.
Usage: venv\\Scripts\\python.exe tests\\selftest.py      Exit code 0 = all passed. Prints one line per failure."""
import glob, json, os, re, subprocess, sys, tempfile, time, warnings

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The tests never touch a real Assistant: they always run in a throwaway home (NOTSKYNET_SELFTEST_HOME gives one on purpose).
# Not NOTSKYNET_HOME: every process Assistant starts carries his real home in it, so the self-test he ran himself (his
# nightly review, each change he merged) ran against the real instance (30 Nov 2026: a guard test left "needs your
# yes" on his stage). His other variables are taken out with it.
# (a test that only READS his own learnt tools, to check them, finds them under NOTSKYNET_READONLY_HOME)
os.environ.setdefault("NOTSKYNET_READONLY_HOME", os.environ.get("NOTSKYNET_HOME") or next(
    (h for h, mark in ((os.path.join(os.path.expanduser("~"), "not-skynet-brain"), "self"), (os.path.join(os.path.expanduser("~"), "Brain"), "self"), (os.path.join(os.path.expanduser("~"), ".notskynet"), "config")) if os.path.isdir(os.path.join(h, mark))),
    os.path.join(os.path.expanduser("~"), "Brain")))
# So is how the process that started it runs (4 Dec 2026: the nightly review runs unattended, NOTSKYNET_UNATTENDED=1,
# and the guard checks saw it and failed): a check that wants a run mode sets it itself.
# (and the marks of a worker, of a run for a change to himself, and the app's key: with the key inherited, a "yes"
# a check writes into its own throwaway record is unsigned and is nobody's word; 11 Dec 2026)
for _k in ("NOTSKYNET_HOME", "NOTSKYNET_STATE", "NOTSKYNET_CONFIG", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB", "BRAIN_HOME", "BRAIN_SETTINGS"):
    os.environ.pop(_k, None)
# (29 Dec 2026: 55,000 folders of these tests, about 7 GB, lay in the temporary folder of one PC. So a run has a temporary folder of
# its own, which goes with it, also what git keeps read-only.)
def _gone(folder):
    import shutil, stat

    def once_more(do, path, _):
        try:
            os.chmod(path, stat.S_IWRITE)
            do(path)
        except OSError:
            pass
    shutil.rmtree(folder, onexc=once_more)


for _old in glob.glob(os.path.join(tempfile.gettempdir(), "assistant-t-*")):     # (of a run that was stopped)
    try:
        if time.time() - os.path.getmtime(_old) > 86400:
            _gone(_old)
    except FileNotFoundError:       # (a run beside this one has just taken its own with it)
        pass
_TMP = tempfile.mkdtemp(prefix="assistant-t-")
__import__("atexit").register(_gone, _TMP)
os.environ["TEMP"] = os.environ["TMP"] = os.environ["TMPDIR"] = _TMP
tempfile.tempdir = None
if os.environ.get("NOTSKYNET_SELFTEST_HOME"):
    os.environ["NOTSKYNET_HOME"] = os.environ["NOTSKYNET_SELFTEST_HOME"]
else:
    os.environ["NOTSKYNET_HOME"] = tempfile.mkdtemp(prefix="assistant-selftest-")
    import atexit, shutil
    atexit.register(shutil.rmtree, os.environ["NOTSKYNET_HOME"], True)
# (23 Dec 2026: nor the person's own brain. Its pages and its settings are outside the instance, in ~/Brain and ~/.brain,
# and every update runs these tests on the PC of the person whose pages they are.)
os.environ["BRAIN_HOME"] = os.path.join(os.environ["NOTSKYNET_HOME"], "a-brain")
os.environ["BRAIN_SETTINGS"] = os.path.join(os.environ["NOTSKYNET_HOME"], "a-brain-settings")
# every Python part imports notskynet_paths from app/core: make sure the venv finds it (a fresh clone has no notskynet.pth yet)
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
if "--only" not in sys.argv:      # (a worker of a parallel run, below: the run that started it has done this)
    __import__("notskynet_paths").install()
sys.path.insert(0, os.path.join(ROOT, "app", "features", "ears")); sys.path.insert(0, os.path.join(ROOT, "app", "features", "voice")); sys.path.insert(0, os.path.join(ROOT, "app", "features", "screen"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
PY = sys.executable
fails, passed = [], 0


def check(name, ok, detail=""):
    global passed
    if ok:
        passed += 1
    else:
        fails.append(f"{name}: {detail}")


# ---- the cases (tests/cases/*.py, each with run(check)): how one is run; when, is at the end of this file ----
import importlib.util, threading, queue
CASES = sorted(glob.glob(os.path.join(ROOT, "tests", "cases", "*.py")))


def run_case(f):
    """One case, in this process. -> the seconds it took."""
    _t0, _env, _paths = time.perf_counter(), dict(os.environ), __import__("notskynet_paths")
    _where = dict(vars(_paths))
    try:
        spec = importlib.util.spec_from_file_location("case_" + os.path.basename(f)[:-3], f)
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        mod.run(lambda name, ok, detail="": check(os.path.basename(f)[:-3] + ": " + name, ok, detail))
    except Exception as e:
        check("case " + os.path.basename(f), False, repr(e)[-300:])
    finally:            # (a case may move to a folder of its own: the next one starts from ours)
        for k in set(os.environ) - set(_env):
            del os.environ[k]
        os.environ.update(_env)
        sys.modules["notskynet_paths"] = _paths     # (nor may that module go on naming the case's folder)
        vars(_paths).update(_where)
    return time.perf_counter() - _t0


if "--only" in sys.argv:
    # a worker: this one case, and what came of it as one line
    _secs = sum(run_case(f) for f in sys.argv[sys.argv.index("--only") + 1:])
    print("RESULT " + json.dumps({"passed": passed, "fails": fails, "secs": _secs}), flush=True)
    sys.exit(0)


def in_its_own_process(f):
    """One case in a process of its own. -> (seconds, checks passed, [failures])"""
    name, t0 = os.path.basename(f)[:-3], time.perf_counter()
    try:
        r = subprocess.run([PY, os.path.abspath(__file__), "--only", f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1200)
        line = next((l for l in reversed((r.stdout or "").splitlines()) if l.startswith("RESULT ")), "")
        o = json.loads(line[7:])
        return float(o["secs"]), int(o["passed"]), [str(x) for x in o["fails"]]
    except Exception as e:
        tail = "" if isinstance(e, subprocess.TimeoutExpired) else ((r.stderr or r.stdout or "").strip()[-300:] if "r" in dir() else "")
        return time.perf_counter() - t0, 0, [f"case {name}.py: it gave no result ({type(e).__name__}) {tail}"]


def _jobs():
    v = sys.argv[sys.argv.index("--jobs") + 1] if "--jobs" in sys.argv[:-1] else os.environ.get("NOTSKYNET_SELFTEST_JOBS", "")
    if os.environ.get("NOTSKYNET_SELFTEST_HOME"):
        return 1
    try:
        return max(1, min(8, int(v)))
    except ValueError:
        return max(1, min(4, (os.cpu_count() or 2) // 2))


JOBS = _jobs()
_results, _workers, _todo = {}, [], queue.Queue()
if JOBS > 1:
    for f in CASES:
        _todo.put(f)

    def _work():
        while True:
            try:
                f = _todo.get_nowait()
            except queue.Empty:
                return
            _results[f] = in_its_own_process(f)
            print(f"{_results[f][0]:7.1f}s  {os.path.basename(f)[:-3]}{'' if not _results[f][2] else '  (failed beside the others: run again alone at the end)'}", flush=True)

    _workers = [threading.Thread(target=_work, daemon=True) for _ in range(JOBS)]
    for _t in _workers:
        _t.start()

# ---- every file still parses ----
for f in [p for p in glob.glob(os.path.join(ROOT, "app", "**", "*.py*"), recursive=True) if "node_modules" not in p and "__pycache__" not in p]:
    # Compiled where it stands, from the file's bytes (so a coding line counts, as it does for py_compile). (15 Dec
    # 2026: this started one Python per file, about 150 of them, for what the same interpreter says here; the check
    # of warnings further down is not this one: it does not look at the .pyw files, and this one must.)
    try:
        with open(f, "rb") as _fh, warnings.catch_warnings():
            warnings.simplefilter("ignore", SyntaxWarning)
            compile(_fh.read(), f, "exec")
        _err = ""
    except (SyntaxError, ValueError, OSError) as e:
        _err = f"{type(e).__name__}: {e}"
    check("compile " + os.path.basename(f), not _err, _err[-200:])
for f in [p for p in glob.glob(os.path.join(ROOT, "app", "**", "*.js"), recursive=True) if "node_modules" not in p]:
    r = subprocess.run(["node", "--check", f], capture_output=True, text=True)
    check("node --check " + os.path.basename(f), r.returncode == 0, r.stderr[-200:])

# ---- nothing reads a name that is never defined, and no file compiles with a warning (tests/lint.py) ----
sys.path.insert(0, os.path.join(ROOT, "tests"))
import lint
_undef = [f"{os.path.relpath(f, ROOT)}:{ln}: {name}" for f in lint.files() for ln, name in lint.undefined(f)]
check("every name a Python file reads is defined in it", not _undef, "; ".join(_undef[:8]))
_warned = []
for f in lint.files():
    with open(f, encoding="utf-8-sig") as _fh, warnings.catch_warnings():
        warnings.simplefilter("error", SyntaxWarning)
        try:
            compile(_fh.read(), f, "exec")
        except (SyntaxWarning, SyntaxError) as e:
            _warned.append(f"{os.path.relpath(f, ROOT)}:{getattr(e, 'lineno', '')}")
check("no Python file compiles with a warning (an escape that will stop working)", not _warned, "; ".join(_warned[:8]))
# ---- the version is one number, and the changelog's newest entry is that version ----
_ver = open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip()
_log = re.search(r"^## (\d+\.\d+\.\d+)", open(os.path.join(ROOT, "docs", "CHANGELOG.md"), encoding="utf-8").read(), re.M)
check("VERSION is a version number and the changelog's newest entry is that version", bool(re.fullmatch(r"\d+\.\d+\.\d+", _ver)) and bool(_log) and _log.group(1) == _ver, _ver)

# ---- safety guard: safe housekeeping passes, risky actions still ask ----
env = dict(os.environ, ASSISTANT="1")
jd = ROOT.replace("\\", "/")
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings")); import notskynet_paths as JP  # noqa: E402
sd, cd = JP.STATE.replace("\\", "/"), JP.CONFIG.replace("\\", "/")
for cmd, want in [
    ("python - <<'E'\nprint('this mentions rm and Stop-Process')\nE", "allow"),
    ('git add -A && git commit -q -m "remove the rm helper"', "allow"),
    (f"rm -f {jd}/app/tmp.txt", "block"), (f"rm -f {sd}/tmp.txt", "allow"), (f"rm -f {cd}/settings.json", "block"),
    ("venv/Scripts/python.exe -m pip install x", "allow"),
    ("rm -rf C:/Users/Public/Documents/old", "block"), ("git push", "block"), ("Remove-Item C:/x -Recurse", "block"),
    ("Stop-Process -Name chrome", "block"), ("pip install requests", "block"),
]:
    r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}}),
                       capture_output=True, text=True, env=env, cwd=ROOT)
    got = "block" if "deny" in r.stdout else "allow"
    check("guard " + cmd.split("\n")[0][:40], got == want, f"got {got}")
# the guard logs to actions.log: remove what this test wrote
try:
    p = JP.data("actions.log")
    mine = lambda l: not ("this mentions rm" not in l and "remove the rm helper" not in l and "/tmp.txt" not in l and "settings.json" not in l
            and "pip install x" not in l and "Public/Documents/old" not in l and "Remove-Item C:/x" not in l and "-Name chrome" not in l
            and "pip install requests" not in l and not re.search(r"BLOCKED: git push'$", l.strip()))
    lines, keep = open(p, encoding="utf-8").readlines(), []
    for i, l in enumerate(lines):          # (a "why" line belongs to the refusal above it: it goes with it)
        if mine(l) or (re.match(r"\S+ \S+  why  ", l) and i and mine(lines[i - 1])):
            continue
        keep.append(l)
    open(p, "w", encoding="utf-8").writelines(keep)
except OSError:
    pass

# ---- listener logic ----
import listener as L
L.emit = lambda *a, **k: None
for t, lo, hi in [("What time is it?", 0.5, 1.0), ("Can you set up a skill like when I arrive at my computer?", 1.1, 1.3),   # (14 Dec 2026: was 1.8-2.8; a complete sentence of 8-20 words ends after 1.2 s)
                  ("Can you check the", 2.9, 3.1), ("Play some music.", 0.5, 1.0)]:
    v = L.turn_limit(t, 1.5)
    check("turn_limit " + t, lo <= v <= hi, f"{v:.2f}s")
for t, want_empty in [("I don't know, I don't know, I don't know, I don't know.", True), ("Yes, yes, yes, yes, yes, yes.", True),
                      ("No, no, no, I meant I asked you about my Galaxus basket.", False), ("Wait wait wait, stop.", False),
                      ("Can you check my tomatoes, like in the morning, and like in the evening, and like in the rain?", False)]:
    out = L.clean(t)
    check("loop filter " + t[:30], (out == "") == want_empty, repr(out[:60]))
check("loop tail is cut", L.clean("Go through the charts in TradingView, to use it to use it to use it to use it to").endswith("to use it."))
check("guess_lang fr", L.guess_lang("Merci, ça me fait plaisir, tu peux me demander à peu près n'importe quoi.") == "fr")
check("guess_lang en", L.guess_lang("Nvidia is down two percent today.") == "en")
b = L.BargeWatcher()
b.saying("The match kicks off at eight tonight and Benfica are favourites, around two to one.")
check("barge: his own words", b.verdict("The match kicks off at eight PM and Benfica are favourites.")[0] is None)
check("barge: you cut in", b.verdict("No, I meant tomorrow's match.")[0] in ("barge", "barge!"))
check("barge: stop", b.verdict("Stop.")[0] == "stop")
check("barge: hallucination", b.verdict("Thank you.")[0] is None)
b.saying("Merci, ça me fait plaisir. Et ce n'est que le début.")
k = b.verdict("I give Saint-Alecain de quatre")[0]      # feed() drops weak "barge" evidence when he is not speaking English
check("barge: French weak evidence ignored", b.lang == "fr" and k in (None, "barge"), f"{k} lang={b.lang}")
# 21 Nov 2026: through speakers his own voice scores as high as yours on the voiceprint (0.6-0.7), so a voice match
# alone never cuts him off; it only lowers the bar for words he is not saying, and a cut-in that is all his words is dropped
b2 = L.BargeWatcher(); b2.echo = []
b2.saying("Got it, short version: the walk is about two hundred sixty steps longer today, mostly bridges and stairs.")
check("barge: his echo misheard is not you, even sounding like you", b2.verdict("God at short verse...", voiced=True)[0] is None)
check("barge: sounding like you plus one new word cuts in", b2.verdict("Skip it.", voiced=True)[0] == "barge!")
check("barge: the same words without your voice wait for more", b2.verdict("Skip it.")[0] is None)
check("barge: a cut-in that is all his own words is dropped", b2.all_his("Got its short version.") and not b2.all_his("Skip the bridges."))
b2.vhits = 1
check("barge: the voiceprint alone never cuts him off", b2.voice_hit(0.9) is False and b2.voiced_until > 0)
check("barge: default echo level is cautious", b2.echo_base() >= 0.5)
import numpy as np
x = np.zeros(48000, np.int16); x[16000:28800] = (np.sin(np.arange(12800) / 9) * 6000).astype(np.int16)
check("voiced_only", 0.7 < len(L.voiced_only(x)) / 16000 < 0.95, f"{len(L.voiced_only(x)) / 16000:.2f}s")

# ---- voice: hums are sounds, millimetres stay ----
src = open(os.path.join(ROOT, "app", "features", "voice", "tts_daemon.py"), encoding="utf-8").read()
ns = {"re": re}
exec(src[src.index("_HUMS = ["):src.index("def synth(")], ns)
check("hm is a sound", ns["speakable"]("Hm, let me check.").startswith("Hmmm"))
check("mm stays millimetres", ns["speakable"]("That's 5 mm wide.") == "That's 5 mm wide.")

# ---- server side, in node: voice commands, statuses, glance cards ----
js = r"""
const L=require('./app/core/engine/run/local'), G=require('./app/features/screen/glance'); const out={};
const I=(t)=>{const r=L.localIntent(t); return r?(r.display?'display:'+r.display:(r.run||[]).slice(1).join(' ')):'claude';};
out.intents={'spotify louder':I('spotify louder'),'increase the spotify sound':I('increase the spotify sound'),'mute discord':I('mute discord'),
 'show me':I('show me'),'close it':I('close it'),'next page':I('next page'),'what is the time':L.localIntent('what time is it')?'local':'claude',
 'open spotify':I('open spotify').includes('open')?'open':'?','what is the weather in Rome':I('what is the weather in Rome')};
out.status=[L.statusOf('WebSearch',{query:'nvidia'}),L.statusOf('mcp__claude_ai_Gmail__search_threads',{})];
const short='<h1>Weather</h1><p class="muted">now</p><div class="stats"><div class="stat" data-label="Now" data-value="11°"></div></div>';
const c=G.extract(short); out.card=[c.title,c.stats.length,G.isLong(short,c)];
console.log(JSON.stringify(out));"""
r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
try:
    o = json.loads(r.stdout)
    want = {"spotify louder": "appvolume spotify up", "increase the spotify sound": "appvolume spotify up", "mute discord": "appvolume discord mute",
            "show me": "display:show", "close it": "display:hide", "next page": "display:next", "what is the time": "local", "open spotify": "open",
            "what is the weather in Rome": "claude"}
    for k, v in want.items():
        check("intent " + k, o["intents"][k] == v, o["intents"][k])
    check("status web search", o["status"][0].startswith("Searching the web"), o["status"][0])
    check("status gmail", o["status"][1] == "Going through your email", o["status"][1])
    check("short page is a card", o["card"][0] == "Weather" and o["card"][1] == 1 and o["card"][2] is False, str(o["card"]))
except Exception as e:
    check("node checks ran", False, (r.stderr or str(e))[-300:])

# ---- drawing: card and orb render ----
import card as C
img, box = C.render({"title": "T", "stats": [{"label": "A", "value": "1"}], "spark": {"values": [1, 3, 2]}}, {"you": "hi", "said": "ok"}, 1.0)
a = np.asarray(img)[..., 3]
check("card glass is solid", a[box[1] + 5:box[3] - 5, box[0] + 5:box[2] - 5].min() > 240)
check("...to its very edge: over a white page its border is no white line", a[(box[1] + box[3]) // 2, box[0]:box[2]].min() > 200, str(a[(box[1] + box[3]) // 2, box[0]:box[2]].min()))
from orb_render import OrbRenderer
r = OrbRenderer(200)
for st in ("idle", "listening", "thinking", "speaking", "muted", "down"):
    for size in (1.0, 0.5):
        buf, _ = r.render(1.0, st, 0.4, [0.5] * 8, size, {"kind": "wake", "age": 0.2}, True)
        check(f"orb {st} at {size}: it is there, never brighter than it is solid, and its middle can be seen on a white page", buf.shape == (200, 200, 4) and (buf[..., :3].max(2) <= buf[..., 3]).all() and buf[100, 70 if size == 1 else 85, 3] > 200)
# tool icons orbit the orb while he works: every kind draws, and only while thinking
import orb_render as OR
plain, _ = OrbRenderer(200).render(2.0, "thinking", 0.0, [], 1.0, None, False, None)
with_icons, _ = OrbRenderer(200).render(2.0, "thinking", 0.0, [], 1.0, None, False, [{"k": k, "age": 1} for k in ("mail", "chart", "web")])
check("orb tool icons drawn", int(np.abs(with_icons.astype(int) - plain.astype(int)).sum()) > 2000)
check("orb icons: every kind", all(OR.icon_patch(k, 9, (111, 220, 255))[..., 3].max() > 0.5 for k in OR.ICONS), "")
idle_i, _ = OrbRenderer(200).render(2.0, "idle", 0.0, [], 1.0, None, False, [{"k": "mail", "age": 1}])
idle_p, _ = OrbRenderer(200).render(2.0, "idle", 0.0, [], 1.0, None, False, None)
check("orb icons only while thinking", np.array_equal(idle_i, idle_p))
# the glance card: one headline first, the rest on "more", older cards stacked behind
focus = {"title": "NVDA", "stats": [{"label": "Price", "value": "$142", "delta": "+2%"}, {"label": "Vol", "value": "212M"}, {"label": "Cap", "value": "3.4T"}], "focus": 0}
f_img, f_box = C.render(focus, None, 1.0)
e_img, e_box = C.render(dict(focus, expanded=True), None, 1.0)
s_img, s_box = C.render(dict(focus, stack=[{"title": "Weather", "value": "12°"}]), None, 1.0)
check("card: focus is compact, more shows all", f_box[3] - f_box[1] < e_box[3] - e_box[1], f"{f_box} {e_box}")
check("card: older card stacked above", s_box[1] > f_box[1] and s_img.size[1] > f_img.size[1])
r_img, _ = C.render({"title": "Wake-ups", "ring": {"value": 40, "max": 68, "f": .59}}, None, 1.0)
check("card: ring draws", r_img is not None)
fl_img, _ = C.render(dict(focus, flash={"Price": "up"}, flashAge=0.2), None, 1.0)
check("card: changed value flashes", not np.array_equal(np.asarray(fl_img), np.asarray(f_img)))

# ---- self-healing, learning and instant commands (node) ----
js2 = r"""
const H=require('./app/core/engine/run/heal'), HR=require('./app/features/models/headroom'), L=require('./app/core/engine/run/local'), fs=require('fs'), os=require('os'), path=require('path');
const out={};
const P=(o)=>HR.action(Object.assign({up:false,downFor:0,upFor:0,triedRestartAgo:null,direct:false,idle:true},o));
out.proxy=[P({downFor:40e3}),P({downFor:40e3,triedRestartAgo:30e3}),P({downFor:40e3,triedRestartAgo:160e3}),P({downFor:40e3,idle:false}),
  P({up:true,upFor:200e3,direct:true}),P({up:true,upFor:30e3,direct:true}),P({downFor:10e3})];
const f=path.join(os.tmpdir(),'heal-test.jsonl'); try{fs.unlinkSync(f);}catch{}
let t=1e12, said=[]; const h=new H.Healer({file:f,log:()=>{},say:(x)=>{said.push(x);return true;},now:()=>t});
h.incident('voice','x','restarted it'); t+=1000; h.incident('voice','x','restarted it'); t+=1000; h.incident('voice','x','restarted it'); t+=1000; h.incident('voice','x','restarted it');
h.incident('mic','changed','switched',{tell:'Switched to the headset.'});
out.heal=[said.length, said[0]||'', said[1]||'', fs.readFileSync(f,'utf8').trim().split('\n').length];
out.learn=[L.learnWords('I said Galaxus, not galaxies','check my galaxies basket'),L.learnWords('I said the weather','what is the weather'),L.learnWords('No, I meant Benfica','when do been fica play')];
out.spoken=L.spokenOutput('Nvidia is at 140 dollars, up 2%.\nDisplay page written: quotes.html');
console.log(JSON.stringify(out));"""
r = subprocess.run(["node", "-e", js2], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
try:
    o = json.loads(r.stdout)
    check("proxy: restart when down", o["proxy"][0] == "restart", o["proxy"][0])
    check("proxy: wait after restart", o["proxy"][1] == "", o["proxy"][1])
    check("proxy: direct if still down", o["proxy"][2] == "direct", o["proxy"][2])
    check("proxy: never while busy", o["proxy"][3] == "", o["proxy"][3])
    check("proxy: back when healthy", o["proxy"][4] == "back" and o["proxy"][5] == "", str(o["proxy"][4:6]))
    check("proxy: short blips ignored", o["proxy"][6] == "", o["proxy"][6])
    check("heal: says it once after 3 failures", o["heal"][0] == 2 and "3 times" in o["heal"][1], str(o["heal"]))
    check("heal: tells a change at once", o["heal"][2] == "Switched to the headset.", o["heal"][2])
    check("heal: every repair logged", o["heal"][3] == 5, str(o["heal"][3]))
    check("learn: corrected word", o["learn"][0]["words"] == ["Galaxus"] and o["learn"][0]["pairs"] == [["galaxies", "Galaxus"]], str(o["learn"][0]))
    check("learn: nothing from ordinary words", o["learn"][1]["words"] == [], str(o["learn"][1]))
    check("learn: Benfica", o["learn"][2]["words"] == ["Benfica"], str(o["learn"][2]))
    check("tool output spoken", o["spoken"] == "Nvidia is at 140 dollars, up 2%.", o["spoken"])
except Exception as e:
    check("node checks 2 ran", False, (r.stderr or str(e))[-300:])

# instant commands from config/shortcuts.json (in a scratch instance)
with tempfile.TemporaryDirectory() as d:
    os.makedirs(os.path.join(d, "config"))
    json.dump([{"name": "Markets", "phrases": ["how are the markets"], "tool": "news.py", "args": ["^GSPC", "1d"]},
               {"name": "Stock", "pattern": "^how(?:'s| is) (\\w+) doing$", "tool": "news.py", "args": ["$1"]},
               {"name": "Bad", "phrases": ["format my disk"], "tool": "../evil.py", "args": []},
               {"name": "Bad args", "phrases": ["inject"], "tool": "news.py", "args": ["a;rm -rf"]}], open(os.path.join(d, "config", "shortcuts.json"), "w"))
    js3 = "const L=require('./app/core/engine/run/local');const I=(t)=>{const r=L.localIntent(t);return r&&r.shortcut?r.run.slice(1).join(' '):null;};" \
          "console.log(JSON.stringify([I('how are the markets'),I('Assistant, how is nvda doing?'),I('format my disk'),I('inject'),I('how is it going')]))"
    r = subprocess.run(["node", "-e", js3], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env=dict(os.environ, NOTSKYNET_HOME=d))
    try:
        o = json.loads(r.stdout)
        check("shortcut phrase", o[0] == "^GSPC 1d", str(o[0]))
        check("shortcut pattern", o[1] == "nvda", str(o[1]))
        check("shortcut: only Assistant's own tools", o[2] is None and o[3] is None, str(o[2:4]))
    except Exception as e:
        check("shortcut checks ran", False, (r.stderr or str(e))[-300:])

# ---- the listener's new helpers ----
with tempfile.TemporaryDirectory() as d:
    hw = os.path.join(d, "hotwords.txt")
    L.HOTWORDS_FILE = hw
    check("hotwords without file", L.hotwords() == L.BASE_HOTWORDS)
    open(hw, "w").write("Galaxus\nBenfica\nGalaxus\n")
    check("hotwords re-read", L.hotwords().endswith("Galaxus Benfica"), L.hotwords()[-30:])
    L.CLIPS = d
    for i in range(5):
        for k in ("ok", "rejected"):
            base = os.path.join(d, f"2026010{i}-000000-{k}")
            open(base + ".wav", "w").close(); open(base + ".json", "w").close()
            os.utime(base + ".wav", (i, i))
    L.prune_clips(keep_ok=2, keep_other=3)
    left = sorted(os.listdir(d))
    check("clips pruned per kind", sum(f.endswith("-ok.wav") for f in left) == 2 and sum(f.endswith("-rejected.wav") for f in left) == 3, str(left))
    check("clip sidecars pruned too", not os.path.exists(os.path.join(d, "20260100-000000-ok.json")))

# ---- fixguard and the self-report ----
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
import fixguard as FG
base = {"wake miss %": 5, "rejected %": 4, "false cut-ins /100": 1, "Claude errors /100": 0, "corrections /100": 2, "requests": 40}
check("fixguard: same is fine", FG.worse(base, dict(base)) == [])
check("fixguard: much worse is caught", FG.worse(base, dict(base, **{"wake miss %": 20})) == ["wake miss % 5 -> 20"], str(FG.worse(base, dict(base, **{"wake miss %": 20}))))
check("fixguard: small rise ignored", FG.worse(base, dict(base, **{"wake miss %": 9})) == [])
check("fixguard: too little use", FG.worse(base, dict(base, requests=3, **{"wake miss %": 60})) == [])
import selfreport as HL, datetime as _dt
a = HL.analyse(_dt.datetime.now() - _dt.timedelta(days=2))
check("health analyse", all(k in a["rates"] for k in FG.WORSE if k not in FG.OF), str(list(a["rates"])))
sys.path.insert(0, os.path.join(ROOT, "tests"))
import replay as RP
check("replay overlap", RP.overlap("Check my Galaxus basket.", "check my galaxus basket") == 1.0 and RP.overlap("hello", "") == 0.0)

# ---- speed: the prefetch cache ----
js4 = r"""
const P=require('./app/core/mind/prefetch'), L=require('./app/core/engine/run/local'), fs=require('fs'), os=require('os'), path=require('path');
const out={};
out.cachedIntent=['what is the weather','Assistant, is it going to rain today?','how are the markets doing','what is the weather in Rome'].map((t)=>{const r=L.localIntent(t);return r&&r.cached||null;});
out.spoken=[P.spokenFrom('weather','12° and overcast in Oslo, feels like 8°.\nToday: showers, 9 to 12°, rain 100%; Tomorrow: fog.\nDisplay page written: weather-oslo.html'),
  P.spokenFrom('markets','S&P 500 7,324 (-0.23%).\nDisplay page written: q.html'), P.pageOf('x\nDisplay page written: weather-oslo.html')];
const d=fs.mkdtempSync(path.join(os.tmpdir(),'pf-')); fs.mkdirSync(path.join(d,'tools')); fs.mkdirSync(path.join(d,'state'));
fs.writeFileSync(path.join(d,'tools','weather.py'),''); fs.writeFileSync(path.join(d,'tools','quotes.py'),'');
let now=new Date('2026-11-19T10:00:00').getTime();
require('./app/core/engine/settings/paths').profile=()=>({city:'Oslo'});
const pf=new P.Prefetch({assistant:d,py:'x',log:()=>{},now:()=>now,tool:(f)=>fs.existsSync(path.join(d,'tools',f))?path.join(d,'tools',f):null,data:(n,...r)=>path.join(d,n==='prefetch.json'?'config':'state',n,...r)});
out.due=[pf.due(pf.job('weather')), pf.due(pf.job('markets'), new Date('2026-11-21T10:00:00')), pf.due(pf.job('weather'), new Date('2026-11-19T03:00:00'))];
fs.mkdirSync(path.join(d,'state','cache'),{recursive:true}); fs.writeFileSync(path.join(d,'state','cache','weather.json'),JSON.stringify({at:now-20*60e3,say:'x'}));
out.fresh=[!!pf.fresh('weather'), pf.due(pf.job('weather'))]; now+=30*60e3; out.fresh.push(!!pf.fresh('weather'), pf.due(pf.job('weather')));
fs.mkdirSync(path.join(d,'config'),{recursive:true}); fs.writeFileSync(path.join(d,'config','prefetch.json'),JSON.stringify([{key:'evil',tool:'../x.py'},{key:'ok',tool:'quotes.py',args:['a;b']},{key:'w',tool:'weather.py',args:[]}]));
out.jobs=pf.jobs().map((j)=>j.key);
console.log(JSON.stringify(out));"""
r = subprocess.run(["node", "-e", js4], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
try:
    o = json.loads(r.stdout)
    check("cached weather and markets", o["cachedIntent"] == ["weather", "weather", "markets", None], str(o["cachedIntent"]))
    check("weather spoken line", o["spoken"][0] == "12° and overcast in Oslo, feels like 8°. Today: showers, 9 to 12°, rain 100%.", o["spoken"][0])
    check("markets spoken line", o["spoken"][1] == "S&P 500 7,324 (-0.23%).", o["spoken"][1])
    check("prefetch page name", o["spoken"][2] == "weather-oslo.html", o["spoken"][2])
    check("prefetch: due by day and hour", o["due"] == [True, False, False], str(o["due"]))
    check("prefetch: fresh, then stale and due", o["fresh"] == [True, False, False, True], str(o["fresh"]))
    check("prefetch: only Assistant's own tools", o["jobs"] == ["w"], str(o["jobs"]))
except Exception as e:
    check("speed checks ran", False, (r.stderr or str(e))[-300:])

# ---- visuals on the server side: tool icons, the focus card, flashes ----
js5 = r"""
const L=require('./app/core/engine/run/local'), G=require('./app/features/screen/glance'); const out={};
out.kinds=[L.toolKind('WebSearch',{}),L.toolKind('mcp__claude_ai_Gmail__search_threads',{}),L.toolKind('mcp__tradingview__quote_get',{}),
  L.toolKind('Bash',{command:'venv/Scripts/python.exe tools/cartwatch.py record'}),L.toolKind('Bash',{command:'git status'}),
  L.toolKind('Write',{file_path:'C:/x/.notskynet/state/display/a.html'}),L.toolKind('Read',{file_path:'a.py'}),L.toolKind('Agent',{}),L.toolKind('ToolSearch',{})];
const c=G.extract('<h1>T</h1><div class="stats"><div class="stat" data-label="A" data-value="1"></div><div class="stat" data-focus data-label="B" data-value="5" data-max="10"></div></div><div class="chart" data-type="radial" data-labels="x,y" data-values="3,1"></div>');
out.card=[c.focus,c.stats[1].ring,c.ring&&c.ring.parts.length,c.ring&&c.ring.parts[0].l];
out.flash=G.flashes({stats:[{label:'A',value:'1'},{label:'B',value:'$5'},{label:'C',value:'x'}]},{stats:[{label:'A',value:'2'},{label:'B',value:'$4',good:'down'},{label:'C',value:'y'}]});
out.more=['more','show more','details','expand it','tell me more'].map((t)=>{const r=L.localIntent(t);return r&&r.display||null;});
console.log(JSON.stringify(out));"""
r = subprocess.run(["node", "-e", js5], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
try:
    o = json.loads(r.stdout)
    check("tool icons by tool", o["kinds"] == ["web", "mail", "chart", "cart", "code", "chart", "files", "agent", None], str(o["kinds"]))
    check("card headline and rings", o["card"] == [1, 0.5, 2, "x"], str(o["card"]))
    check("card flashes up/down", o["flash"] == {"A": "up", "B": "up"}, str(o["flash"]))
    check("'more' expands the card", o["more"] == ["more", "more", "more", "more", None], str(o["more"]))
except Exception as e:
    check("visual checks ran", False, (r.stderr or str(e))[-300:])

# ---- extra cases written for specific bugs (the nightly self-review adds them): tests/cases/*.py, each with run(check) ----
# Each case says how long it took as it ends, and the three slowest are named before the summary. (15 Dec 2026: six
# minutes, and nothing said where they went.) The summary stays the line it was, and after these: app/core/evolve/change.py
# takes the last line that says "N passed", app/core/evolve/fixguard.py the last line of all when nothing failed.
# Side by side (19 Dec 2026: 234 cases one after the other took twelve minutes, and every change waits for them twice).
# Each case runs in a process of its own (this file with --only), each with its own throwaway home, a few at a time;
# they start as this file starts, beside the checks above. A case that fails beside the others is run again alone
# once they are all done, and only that verdict counts: a check that measures time may lose it to its neighbours,
# and that is not what it is there to find. Which cases needed their second run is said. --jobs 1 (or
# NOTSKYNET_SELFTEST_JOBS=1) runs them one after the other in this process, as before; so does a home given on
# purpose (NOTSKYNET_SELFTEST_HOME), which they would otherwise share.
_took = []
_took_lock = threading.Lock()
if JOBS > 1:
    for _t in _workers:
        _t.join()
    _again = [f for f in CASES if _results[f][2]]
    for f in _again:                                   # alone, one at a time
        _first = _results[f][2]
        _results[f] = in_its_own_process(f)
        print(f"{_results[f][0]:7.1f}s  {os.path.basename(f)[:-3]}  (again, alone: {'passed' if not _results[f][2] else 'failed'}; beside the others: {_first[0][:120]})", flush=True)
    for f in CASES:
        _secs, _n, _f = _results[f]
        passed += _n; fails.extend(_f); _took.append((_secs, os.path.basename(f)[:-3]))
    if _again:
        print("run again alone: " + ", ".join(os.path.basename(f)[:-3] for f in _again))
else:
    for f in CASES:
        _name = os.path.basename(f)[:-3]
        _took.append((run_case(f), _name))
        print(f"{_took[-1][0]:7.1f}s  {_name}", flush=True)
_took.sort(reverse=True)
print("slowest: " + ", ".join(f"{n} {s:.1f}s" for s, n in _took[:3]))

print(f"{passed} passed, {len(fails)} failed")
for f in fails:
    print("FAIL", f)
sys.exit(1 if fails else 0)
