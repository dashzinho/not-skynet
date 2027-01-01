"""23 Dec 2026: "what do you keep an eye on for me?" counted the checks of abilities that were switched off, and the
message watch would have looked into a chat app whose ability ships off. Four Python parts each read the ability
folders by themselves, and only the app's own list (engine/plugs/abilities.js) knew what is on. Now there is one list in each
language, held to the same answer here; and what an ability `needs` (an app, a country) is looked at, not only written."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const A = require('./app/core/engine/plugs/abilities');
console.log(JSON.stringify({ list: A.list().map((a) => [a.name, a.own, a.on, a.missing]), block: A.promptBlock() }));
"""
PY = r"""
import json, sys, notskynet_paths as P
sys.path.insert(0, P.PRESENCE)
import lookouts, msgwatch, handwork, habits
print(json.dumps({"list": [[a["name"], a["own"], a["on"], a["missing"]] for a in P.abilities()],
                  "lookouts": [c[0] for c in lookouts.ability_checks()], "msgwatch": [w["name"] for w in msgwatch.watchers()],
                  "handwork": [n for n, _ in handwork.covered()], "habits": [n for n, _ in habits.covered_by()]}))
"""


# one process, as the app is: what it is asked before and after an app is installed, and a minute later
LATER = r"""
const fs = require('fs'), path = require('path'), A = require('./app/core/engine/plugs/abilities'), now = Date.now, on = () => A.get('spotify').on;
const out = [on()];
fs.mkdirSync(path.join(process.env.LOCALAPPDATA, 'Packages', 'SpotifyAB.SpotifyMusic_ab12cd34'), { recursive: true });
Date.now = () => now() + 61e3; out.push(on());
console.log(JSON.stringify(out));
"""


def run(check):
    with tempfile.TemporaryDirectory() as tmp:
        home, pc = os.path.join(tmp, "home"), os.path.join(tmp, "pc")
        env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "APPDATA": os.path.join(pc, "roaming"),
               "PROGRAMDATA": os.path.join(pc, "all"), "LOCALAPPDATA": os.path.join(pc, "local"), "PYTHONIOENCODING": "utf-8"}

        def put(path, value):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(value if isinstance(value, str) else json.dumps(value))

        def ability(name, **more):
            d = os.path.join(home, "brain", "abilities", name)
            put(os.path.join(d, f"{name}.py"), "print('x')")
            put(os.path.join(d, "ability.json"), {"name": name, "description": name, "tools": [f"{name}.py"], "usage": [f"- {name}: PY {{DIR}}/{name}.py"],
                                                  "nudges": [{"name": name, "run": [f"{name}.py"]}], "watch": {"run": [f"{name}.py"]}, **more})

        def ask():
            js = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env=env)
            py = subprocess.run([sys.executable, "-c", PY], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env=env)
            try:
                return json.loads(js.stdout), json.loads(py.stdout)
            except ValueError:
                return None, (js.stderr + py.stderr)[-600:]

        ability("garden")
        ability("pond", default=False)
        ability("shed")
        ability("boat", default=False)
        ability("radio", needs=[{"app": "Radio Player"}])
        ability("notes", needs=[{"app": "Note Taker"}])
        ability("lakes", needs=[{"country": "CH"}])
        ability("old", needs=["Spotify"])                         # words with no meaning to the app: as if not written
        ability("odd", needs=5)
        put(os.path.join(home, "config", "settings.json"), {"abilities": {"shed": False, "boat": True}})
        put(os.path.join(home, "config", "profile.json"), {"name": "Robin"})
        put(os.path.join(pc, "roaming", "Microsoft", "Windows", "Start Menu", "Programs", "Radio", "Radio Player.lnk"), "")
        put(os.path.join(pc, "roaming", "Microsoft", "Windows", "Start Menu", "Programs", "Spotify.lnk"), "")
        o, p = ask()
        check("both lists of abilities ran", bool(o), str(p))
        if not o:
            return
        on = {n for n, own, is_on, _ in o["list"] if own and is_on}
        check("on by default, unless its manifest or the settings say otherwise, or what it needs is not here", on == {"garden", "boat", "radio", "old", "odd"}, str(o["list"]))
        check("why one is not on is said", {n: m for n, own, _, m in o["list"] if own and m} == {"notes": ["Note Taker is not on this PC"],
              "lakes": ["only for people in CH (country in self/settings/profile.json)"]}, str(o["list"]))
        check("Spotify is off where it is not the one from the Microsoft Store: the tool it is driven with comes with that one only",
              [a[2:] for a in o["list"] if a[0] == "spotify"] == [[False, ["Spotify from the Microsoft Store is not on this PC"]]], str([a for a in o["list"] if a[0] == "spotify"]))
        check("the Python parts see the same list as the app", o["list"] == p["list"], f"{o['list']}\n{p['list']}")
        want = sorted(on)
        own = {"changes where you are connected", "the connect check"}          # (the one check that comes with the product)
        check("what is switched off is not in the instructions", all((f"- {n}: PY" in o["block"]) == (n in on) for n in
              ("garden", "pond", "shed", "boat", "radio", "notes", "lakes", "old", "odd")), o["block"][-400:])
        for part in ("lookouts", "msgwatch"):
            check(f"nor asked for by {part}.py", sorted(set(p[part]) - own) == want, str(p[part]))
        for part, names in (("handwork", [f"the {n} check" for n in want] + [f"the {n} message watch" for n in want]), ("habits", [f"the {n} check" for n in want])):
            check(f"nor counted as looked after by {part}.py", sorted(set(p[part]) - own) == sorted(names), str(p[part]))
        put(os.path.join(home, "config", "profile.json"), {"name": "Robin", "country": "ch"})
        os.makedirs(os.path.join(pc, "local", "Packages", "12345Maker.NoteTaker_ab12cd34"))
        put(os.path.join(home, "config", "settings.json"), {"abilities": {"shed": False, "boat": True, "pond": True}})
        o, p = ask()
        check("an app from the Store and the country in the profile meet what an ability needs", o and {n for n, own, is_on, _ in o["list"] if own and is_on} == on | {"notes", "lakes", "pond"}
              and o["list"] == p["list"], str((o or {}).get("list")))
        r = subprocess.run(["node", "-e", LATER], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", env=env)
        check("an app installed while he runs is found without a restart", r.stdout.strip() == "[false,true]", r.stdout + r.stderr[-300:])
