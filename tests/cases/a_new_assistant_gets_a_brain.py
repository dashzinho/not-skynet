"""23 Dec 2026: a new assistant gets a brain at his first start (python -m brain start), and his settings say where it is.
One that has notes of its own, names a brain, or is a trial beside the real one is left as it is. The brain's own program
is started outside his process tree, with nothing of this run in its environment. Everything here is in throwaway
folders."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

START = r"""
const P = require('./app/core/engine/settings/paths'), I = require('./app/core/engine/run/instance'), log = [];
const before = P.SHARED;
I.ensure(P, () => {});
const made = I.newBrain(P, (m) => log.push(m)), again = I.newBrain(P, (m) => log.push(m));
console.log(JSON.stringify({ before, made, again, log, shared: P.SHARED, knowledge: P.KNOWLEDGE, same: require('./app/core/engine/settings/paths') === P, settings: P.settingsFile() }));
"""
RUN = r"""
const P = { ...require('./app/core/engine/settings/paths'), ROOT: process.argv[1], WIKI: process.argv[1], SHARED: true, SHARED_CODE: process.argv[2], KNOWLEDGE: process.argv[3] };
require('./app/core/engine/run/instance').runBrain(P, console.log);
"""
ONE = r"""
const P = require('./app/core/engine/settings/paths'), I = require('./app/core/engine/run/instance'), fs = require('fs'), path = require('path');
I.ensure(P, () => {}); I.newBrain(P, () => {});
const kept = !!I.keepBrain(P, () => {}, () => ['mail']), owner = JSON.parse(fs.readFileSync(path.join(P.brainSettings(), 'owner'), 'utf8'));
const another = I.keepBrain({ ...P, SHARED_CODE: path.join(P.ROOT, 'elsewhere') }); delete process.env.BRAIN_HOME; const trial = I.keepBrain({ ...P, REAL: false });
console.log(JSON.stringify({ wiki: P.WIKI, code: P.SHARED_CODE, kept, owner, another, trial })); process.exit(0);
"""
REAL = r"""
const P = require('./app/core/engine/settings/paths'), I = require('./app/core/engine/run/instance');
console.log(JSON.stringify({ kept: !!I.keepBrain({ ...P, REAL: true }) })); process.exit(0);
"""
PROGRAM = """import json, os, sys
with open(os.path.join(os.environ["BRAIN_HOME"], "ran.tmp"), "w", encoding="utf-8") as f:
    json.dump({"args": sys.argv[1:], "names": sorted(os.environ), "settings": os.environ.get("BRAIN_SETTINGS")}, f)
os.replace(f.name, os.path.join(os.environ["BRAIN_HOME"], "ran.json"))
"""


def put(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def run(check):
    if os.path.isdir(os.path.join(ROOT, "data")):       # (a first start takes over what a very old install kept there)
        return
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        def env(home, brain):
            e = {k: v for k, v in os.environ.items() if not k.startswith("NOTSKYNET_") and k != "BRAIN_HOME"}
            return {**e, "NOTSKYNET_HOME": home, "BRAIN_SETTINGS": os.path.join(t, "brain-settings"), **({"BRAIN_HOME": brain} if brain else {})}

        def node(js, e, *args):
            r = subprocess.run(["node", "-e", js, *args], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env=e, timeout=120)
            try:
                return json.loads(r.stdout.strip().splitlines()[-1])
            except (ValueError, IndexError):
                return {"err": (r.stderr or r.stdout)[-400:]}
        home, brain = os.path.join(t, "new"), os.path.join(t, "a brain")
        put(os.path.join(home, "config", "settings.json"), '\ufeff{"harness": "codex", "brain": {"upkeepAt": "03:00"}}')
        o = node(START, env(home, brain))
        check("a new assistant gets a brain with its history", o.get("before") is False and o.get("made") is True and os.path.isdir(os.path.join(brain, ".git")) and os.path.isfile(os.path.join(brain, "me", "about.md")), str(o))
        check("he keeps what he learns there from this very start, and every part sees it", o.get("shared") is True and o.get("knowledge") == brain and o.get("same") is True, str(o))
        check("his other settings stay", o.get("settings") == {"harness": "codex", "brain": {"upkeepAt": "03:00", "home": brain}}, str(o))
        check("it is made once", o.get("again") is False and len(o.get("log", [])) == 1, str(o))

        who = r"""
const { readerFor } = require('./app/core/engine/run/instance'), oc = (model, more) => readerFor({ harness: 'opencode', opencode: { model }, ...more });
console.log(JSON.stringify([readerFor({}), readerFor({ harness: 'codex' }), oc('ollama/gemma:12b'), oc('ollama/big-cloud'), oc('opencode/free'), oc('local/m', { local: { url: 'http://127.0.0.1:1/v1' } }), oc('local/m')]));
"""
        o = node(who, env(home, brain))
        check("the AI he thinks with reads for the brain, and none that he did not choose", o == [{"worker": "claude", "model": "sonnet"}, {"worker": "codex", "model": ""}, {"worker": "ollama", "model": "gemma:12b"}, None, None, {"worker": "local", "model": "m", "url": "http://127.0.0.1:1/v1"}, None], str(o))
        here = r"""
const P = require('./app/core/engine/settings/paths'), { readsHere } = require('./app/core/engine/run/instance'), at = () => JSON.parse(require('fs').readFileSync(require('path').join(process.env.BRAIN_SETTINGS, 'settings.json'), 'utf8'));
const before = at(); readsHere(P, { worker: 'ollama', model: 'm' }); const on = at(); readsHere(P, null); console.log(JSON.stringify({ before, on, off: at() }));
"""
        o = node(here, env(home, brain))
        check("while all stays on this PC the brain's reader does too, and then it is as it was", o.get("on", {}).get("meanwhile") == {"worker": "ollama", "model": "m"} and o["on"].get("worker") == "codex" and o.get("off") == o.get("before"), str(o))

        home, none = os.path.join(t, "noted"), os.path.join(t, "none")
        put(os.path.join(home, "brain", "journal", "2026-11-18.md"), "# A day\n")
        o = node(START, env(home, none))
        check("one with notes of its own is left as it is", o.get("made") is False and "brain" not in o.get("settings", {"brain": 1}) and not os.path.exists(none), str(o))
        home = os.path.join(t, "profiled")
        put(os.path.join(home, "brain", "profile.md"), "# Profile\n- Lives in Oslo.\n")
        o = node(START, env(home, none))
        check("...also when all it has is a profile", o.get("made") is False and not os.path.exists(none), str(o))
        home = os.path.join(t, "named")
        put(os.path.join(home, "config", "settings.json"), json.dumps({"brain": {"home": os.path.join(t, "elsewhere"), "code": os.path.join(t, "code")}}))
        o = node(START, env(home, none))
        check("...or names a brain already, there or not", o.get("made") is False and not os.path.exists(none), str(o))
        home = os.path.join(t, "broken")
        put(os.path.join(home, "config", "settings.json"), "{ not json")
        o = node(START, env(home, none))
        check("...or has settings that cannot be read", o.get("made") is False and open(os.path.join(home, "config", "settings.json"), encoding="utf-8").read() == "{ not json", str(o))
        e = env(os.path.join(t, "trial"), "")
        e["USERPROFILE"] = os.path.join(t, "someone")
        o = node(START, e)
        check("a trial beside the real one never takes the person's brain by itself", o.get("made") is False and not os.path.exists(os.path.join(t, "someone", "Brain")), str(o))
        full = os.path.join(t, "full")
        put(os.path.join(full, "letter.txt"), "mine")
        o = node(START, env(os.path.join(t, "unlucky"), full))
        check("a folder with other things in it is not made a brain: he goes on without, and says why", o.get("made") is False and o.get("shared") is False and "other things" in " ".join(o.get("log", [])) and os.listdir(full) == ["letter.txt"], str(o))

        wall = "import sys; sys.path.insert(0, 'app/core/engine/guard'); import guard_wall as W, os; s = os.environ['BRAIN_SETTINGS']; print(W.closed_write(s + '/settings.json'), W.standing(s + '/feeds.json'), bool(W.writes_memory('echo x > \"' + s + '/settings.json\"')), W.closed_write(s + '-other/x'))"
        r = subprocess.run([sys.executable, "-c", wall], capture_output=True, text=True, cwd=ROOT, env={**env(os.path.join(t, "new"), brain), "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}, timeout=60)
        check("the brain's settings are behind the wall like its pages", r.stdout.split() == ["True", "True", "True", "False"], r.stdout + r.stderr[-300:])

        # its program is the product's own, wherever the pages are: also where an older version laid a copy beside them
        own, home2 = os.path.join(t, "Brain", "pages"), os.path.join(t, "one place")
        engine = os.path.join(t, "Brain", "engine")
        put(os.path.join(engine, "brain", "__main__.py"), ""), put(os.path.join(engine, "brain", "search.py"), "")
        e = {**env(home2, own), "BRAIN_SETTINGS": os.path.join(t, "Brain", "settings"), "APPDATA": os.path.join(t, "appdata")}
        o = node(ONE, e)
        check("the brain's program is the product's own, with an older copy beside the pages too", o.get("code") == o.get("wiki"), str(o))
        check("...and he says each minute that it is his: who he is, and what they switched off", o.get("kept") is True and o.get("owner", {}).get("off") == ["mail"] and isinstance(o["owner"].get("pid"), int), str(o))
        check("...but not of a library that is elsewhere, nor of the person's own brain in a trial", o.get("another") is None and o.get("trial") is None, str(o))
        link = os.path.join(e["APPDATA"], "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "Brain.lnk")
        put(link, "x")
        o = node(REAL, {**e, "BRAIN_HOME": "", "BRAIN_SETTINGS": os.path.join(t, "Brain", "settings")})
        check("what started it at every sign-in is taken away", o.get("kept") is True and not os.path.exists(link), str(o))
        wall = ("import sys; sys.path.insert(0, 'app/core/engine/guard'); import guard_wall as W, guard_trust as T, notskynet_paths as P, os; e = os.environ['ENGINE']; "
                "print(P.SHARED_CODE_SET == P.WIKI, *(W.closed_write(f) and W.standing(f) for f in (e + '/brain/write.py', e + '/venv/pyvenv.cfg', P.WIKI + '/brain/write.py')), bool(T.lasting('echo x > \"' + e + '/brain/write.py\"')))")
        r = subprocess.run([sys.executable, "-c", wall], capture_output=True, text=True, cwd=ROOT, env={**e, "ENGINE": engine, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}, timeout=60)
        check("...and it is behind the wall, as is the older copy while it is there", r.stdout.split() == ["True"] * 5, r.stdout + r.stderr[-300:])

        # its program: a stand-in here, which writes down how it was started and ends
        prog, pages = os.path.join(t, "a product"), os.path.join(t, "pages \u00e9")
        put(os.path.join(prog, "brain", "__main__.py"), PROGRAM)
        put(os.path.join(prog, "brain", "__init__.py"), "")       # (else the product's own package would win)
        os.makedirs(pages)
        e = {**env(home, pages), "NOTSKYNET_KEY": "secret", "ASSISTANT": "1"}
        subprocess.run(["node", "-e", RUN, prog, os.path.join(t, "another library"), pages], cwd=ROOT, env=e, capture_output=True, timeout=60)
        time.sleep(1)
        check("a brain with a library of its own is not run from here", not os.path.exists(os.path.join(pages, "ran.json")), "")
        r = subprocess.run(["node", "-e", RUN, prog, prog, pages], cwd=ROOT, env=e, capture_output=True, text=True, timeout=60)
        f, late = os.path.join(pages, "ran.json"), time.time() + 30
        while not os.path.exists(f) and time.time() < late:
            time.sleep(0.2)
        got = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
        check("its program is started, for this brain and these settings", got.get("args") == ["run"] and got.get("settings") == e["BRAIN_SETTINGS"], str(got)[:300] + r.stdout[-300:])
        check("...with nothing of his run, above all not its key", got and "PATH" in [n.upper() for n in got["names"]] and not [n for n in got["names"] if n.startswith("NOTSKYNET_") and n != "NOTSKYNET_HOME" or n in ("ASSISTANT", "PYTHONPATH")], str(got.get("names"))[:300])
