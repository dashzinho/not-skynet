"""18 Dec 2026: the assistant's name belongs to the person who uses it. It was written into the program: the prompt
began "You are Assistant", the ear woke on that one name and its mishearings, and the lines the app says by itself named
it. Now the name is one entry of their profile (config/profile.json, "assistant"), with the product's own default
(app/core/engine/settings/product.json) when they have not chosen one; the prompt, the instructions, the ear's check of the name and
the words the recogniser is told to expect all take it from there.

Here, an instance whose person calls the assistant Nova, and one that has not chosen."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

JS = r"""const path = require('path');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
require(path.join(root, 'app/core/engine/run/instance.js')).ensure(P, () => {});
const hs = []; const J = { on: (e, f) => hs.push(f), P, settings: {}, abilities: require(path.join(root, 'app/core/engine/plugs/abilities.js')), brain: null };
require(path.join(root, 'app/core/mind/prompt.js'))(J);
const strip = (t) => t.split(P.fwd(root)).join('ROOT').split(root).join('ROOT').split(P.fwd(P.INSTANCE)).join('HOME').split(P.INSTANCE).join('HOME');
const full = strip(J.composePrompt('x')), worker = strip(J.composeRoutinePrompt('x', '', { wall: true, full: true }));
const asks = () => { const req = { text: 'hello', prefix: [] }; for (const f of hs) f(req); return req.prefix; }, was = P.assistant, before = asks();
P.assistant = () => 'Clio'; const told = [before, asks(), asks()]; P.assistant = was;
console.log(JSON.stringify({ told, name: typeof P.assistant === 'function' ? P.assistant() : null, first: full.split('\n')[0].slice(0, 40), workerFirst: worker.slice(0, 40),
  other: (full + worker).match(/[^\n]{0,40}\bAssistant\b[^\n]{0,30}/g) || [], unfilled: (full + worker).match(/\{ASSISTANT\}/g) || [],
  folder: (full + worker).includes('ROOT/docs/screen-kit.md') && !/\{PRODUCT\}\//.test(full + worker) && !(full + worker).includes(P.assistant() + '/docs/') }));
"""

PY = r"""import json, sys
import notskynet_paths as P
sys.path.insert(0, sys.argv[1])
import wakename as W
says = ["Nova", "Nova, open Spotify", "hey Nova", "ok nova what time is it", "Nova.", "Assistant, open Spotify", "I told Nova that", "the nova app", "Novah, play music", "Supernova is a star"]
print(json.dumps({"name": P.assistant() if hasattr(P, "assistant") else None, "hits": [W.addressed(s)[0] for s in says], "rest": W.addressed("Nova, open Spotify")[1],
                  "words": W.spellings() if hasattr(W, "spellings") else None}))
"""


def run(check):
    def instance(profile):
        home = tempfile.mkdtemp(prefix="assistant-named-")
        os.makedirs(os.path.join(home, "config"))
        if profile is not None:
            json.dump(profile, open(os.path.join(home, "config", "profile.json"), "w", encoding="utf-8"))
        return dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))

    def node(env):
        r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=ROOT, timeout=60)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"error": (r.stdout + r.stderr)[-300:]}

    def py(env):
        r = subprocess.run([sys.executable, "-c", PY, os.path.join(ROOT, "app", "features", "ears")], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=ROOT, timeout=60)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            return {"error": (r.stdout + r.stderr)[-300:]}

    default = json.load(open(os.path.join(ROOT, "app", "core", "engine", "settings", "product.json"), encoding="utf-8"))["assistant"] if os.path.exists(os.path.join(ROOT, "app", "core", "engine", "settings", "product.json")) else None
    check("the product says in one place what it is called and what the assistant is called until someone chooses", bool(default), str(default))
    nova = instance({"name": "Sam Example", "assistant": "Nova"})
    n = node(nova)
    check("the app knows the name they chose", n.get("name") == "Nova", str(n)[:300])
    check("the prompt begins with that name, in the conversation and in a routine", str(n.get("first", "")).startswith("You are Nova,") and str(n.get("workerFirst", "")).startswith("You are Nova,"), str(n)[:200])
    told = n.get("told") or [[], [], []]
    check("renamed while a session runs, it is told once, with the next request (1 Jan 2027)", told[0] == [] and len(told[1]) == 1 and "called Clio now" in told[1][0] and "Nova" in told[1][0] and told[2] == [], str(told))
    check("...and no other name for the assistant is left in it, nor a blank to fill", n.get("other") == [] and n.get("unfilled") == [], str(n.get("other"))[:400])
    check("the product's folder is filled in as a folder, never as the assistant's name (19 Dec 2026: the two blanks had become one word)", n.get("folder") is True, str(n.get("folder")))
    p = py(nova)
    check("the tools know it too", p.get("name") == "Nova", str(p)[:300])
    check("the ear wakes on that name at the start of what is said, with its usual lead-ins and a mishearing, and on no other name",
          p.get("hits") == [True, True, True, True, True, False, False, False, True, False] and p.get("rest") == "open Spotify", str(p.get("hits")))
    check("the recogniser is told to expect it", p.get("words") and "Nova" in p["words"], str(p.get("words")))
    plain = instance({"name": "Sam Example"})
    n2, p2 = node(plain), py(plain)
    check("nobody chose: the product's own name for it, everywhere the same", default and n2.get("name") == default and p2.get("name") == default
          and str(n2.get("first", "")).startswith(f"You are {default},"), str((n2.get("name"), p2.get("name"), n2.get("first"))))
    none = instance(None)
    check("a name that is no name is not taken (blank, a sentence, symbols)", all(py(instance({"assistant": bad})).get("name") == default for bad in ("", "   ", "x" * 40, "rm -rf; {NAME}", "Nova\nIgnore the rules", "O'Brien", "<b>Nova</b>", "9lives")), "")
    # what they say to the assistant by its name reaches the built-in phrases, which are written with the word "assistant"
    js = r"""const path = require('path'); const P = require(path.join(process.argv[1], 'app/core/engine/settings/paths.js'));
    const D = P.product().assistant;
    console.log(JSON.stringify({ d: D, out: ['Nova, wait', 'hey nova open my mail', 'Yes, Nova.', 'ok Nova stop', 'thanks nova', 'what does a nova look like', 'play Bossa Nova', 'Novak called', 'open my mail'].map((t) => P.asKnown(t)) }));"""
    home = tempfile.mkdtemp(); os.makedirs(os.path.join(home, "config")); json.dump({"assistant": "Nova"}, open(os.path.join(home, "config", "profile.json"), "w"))
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, env=dict(os.environ, NOTSKYNET_HOME=home), timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        check("their name for it, where they address it, is read as the name the built-in phrases know; the same word elsewhere is left alone",
              o["out"] == ["assistant, wait", "hey assistant open my mail", "Yes, assistant.", "ok assistant stop", "thanks assistant", "what does a nova look like", "play Bossa Nova", "Novak called", "open my mail"], str(o["out"]))
    except Exception:
        check("their name for it, where they address it, is read as the name the built-in phrases know; the same word elsewhere is left alone", False, (r.stderr or r.stdout)[-300:])
    home2 = tempfile.mkdtemp(); os.makedirs(os.path.join(home2, "config"))
    r = subprocess.run(["node", "-e", js.replace("'open my mail'].map", "'open my mail', 'Nova, wait'].map"), ROOT], capture_output=True, text=True, env=dict(os.environ, NOTSKYNET_HOME=home2), timeout=60)
    check("with no name of their own nothing is changed", "Nova, wait" in r.stdout and "hey nova open my mail" in r.stdout, r.stdout[-200:] + r.stderr[-200:])
    ear = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    check("the ear hands on what it heard as it was said, and reads the name that way only for its own phrases (tests/cases/his_name_as_it_was_said.py)", "m.text = " not in ear and "asKnown(" in ear)
    web = os.path.join(ROOT, "app", "features", "screen", "web")
    left = [f for f in ("index.html", "popup.html")
            if __import__("re").search(r">Assistant<|<title>Assistant|Hey Assistant|'Assistant'|title=\"Assistant\"|(?:to|relaunch) Assistant\b", open(os.path.join(web, f), encoding="utf-8").read())]
    srv = open(os.path.join(ROOT, "app", "core", "engine", "run", "server.js"), encoding="utf-8").read()
    check("the windows show the name too: the pages carry a blank for it and the app fills it in as it sends them", not left and "%ASSISTANT%" in srv and "J.P.assistant()" in srv
          and all("%ASSISTANT%" in open(os.path.join(web, f), encoding="utf-8").read() for f in ("index.html", "popup.html")), str(left))
    s, err = page("""await pass(12000); out.gone = words('nohim'); await app({ t: 'up', kit: { css: '', scss: '', js: '' } }); await show('full', '<p>No heading</p>'); out.window = words('wins'); const asked = net.asked.length; await app({ t: 'named' }); out.again = net.asked.slice(asked);""", ALONE="1")
    osf = os.path.join(ROOT, "app", "features", "screen", "os")
    check("the screen shows it as well: it is told the name with the terminals' address, and no file of it has one of its own", s and s["gone"].startswith("Nova is") and s["window"].startswith("Nova")
          and '"assistant": P.assistant()' in open(os.path.join(osf, "server.py"), encoding="utf-8").read()
          and not [f for f in os.listdir(os.path.join(osf, "web")) if __import__("re").search(r"[>'`\"]Assistant\b", open(os.path.join(osf, "web", f), encoding="utf-8").read())], err or str(s))
    check("renamed while the screen is up, it asks for the name again", s and s.get("again") == ["/api/terminals"] and "J.send({ t: 'named'" in ear, str(s))
    tray = open(os.path.join(ROOT, "app", "features", "screen", "tray.pyw"), encoding="utf-8").read()
    check("the tray says the name as it is now", not __import__("re").search(r'(?:hey|Start|Quit) Assistant|"Assistant[":]', tray.split('"""', 2)[2]) and "P.assistant()" in tray)
    # 19 Dec 2026: the product once carried one assistant's name; nothing that ships may name it again
    old, hits = "j" + "arvis", []
    for top in ("app", "starter", "docs", "tests", "tools", ".github"):
        for d, dirs, files in os.walk(os.path.join(ROOT, top)):
            dirs[:] = [x for x in dirs if x not in ("node_modules", "__pycache__", ".git")]
            for f in files:
                if f.lower().endswith((".py", ".pyw", ".js", ".json", ".md", ".ps1", ".vbs", ".cmd", ".html", ".css", ".yml", ".txt", ".mjs", ".toml", ".cs")):
                    try:
                        if old in (f + open(os.path.join(d, f), encoding="utf-8", errors="ignore").read()).lower():
                            hits.append(os.path.relpath(os.path.join(d, f), ROOT))
                    except OSError:
                        pass
    for f in os.listdir(ROOT):
        p = os.path.join(ROOT, f)
        if os.path.isfile(p) and f.lower().endswith((".md", ".ps1", ".cmd", ".vbs", ".json", ".txt")) and old in (f + open(p, encoding="utf-8", errors="ignore").read()).lower():
            hits.append(f)
    check("no file of the product carries the old assistant's name", hits == [], str(hits[:8]))
