"""19 Dec 2026: what fills each part (hearing, voice, the small helpers) could be anything the table of providers
knows, and the old settings window had a Models panel that chose each with a click and took a pasted key.
25 Dec 2026: that window is gone. Settings on the brain's screen shows where the words go and changes none of it: a
part is named in the person's settings file and a key is put in their keys file, by their own hand. What the app
itself still does (app/core/engine/plugs/models.js): say whether a key was found, never the key, and put several parts back at
once (full local), with hearing's change taking the listener round and a helper's letting go of its session."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    r = subprocess.run(["node", os.path.join(ROOT, "tests", "cases", "models_parts.js")], capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=ROOT)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the parts' side runs", False, (r.stdout + r.stderr)[-400:])
        return
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    cat = json.loads(src("app", "core", "engine", "plugs", "catalogue.json"))
    check("the app's side offers two things and takes no message from a window: no part is chosen and no key is given through one", o["offers"] == ["put", "state"] and o["messages"] == [], str((o["offers"], o["messages"])))
    check("one row for every part of the table, in its order: its name and whether a key was found, nothing else", o["parts"] == list(cat["parts"]) and o["rows"] == ["key,part"], str((o["parts"], o["rows"])))
    check("the row says whether a key was found: missing, found, or none needed", o["keyMissing"] is False and o["keyFound"] is True and o["noKeyNeeded"] is None, f"{o['keyMissing']} {o['keyFound']} {o['noKeyNeeded']}")
    check("the key itself reaches no window, no state and no log", o["leak"] is False, "")
    check("parts put back at once land under their own settings, and an empty one is taken out of the file", o["put"] == {"pilotModel": "claude:sonnet", "hearingEngine": "whisper:medium", "voiceEngine": "sapi", "lane": False, "look": False} and o["saves"] == 1, str((o["put"], o["saves"])))
    check("hearing's change takes the listener round, as a repair of its own and not as a fault", o["killed"] == 1 and o["healing"] is True, f"{o['killed']} {o['healing']}")
    check("a helper's change is announced, hearing's and the voice's are not (the voice reads its engine for every line), and one that did not change is not", o["events"] == ["pilot", "lane"], str(o["events"]))
    check("a helper keeps its session when its part was not what changed, and lets go of it when it was", o["keptWhenSame"] and o["droppedWhenChanged"], "")
    models, desk, page, main = src("app", "core", "engine", "plugs", "models.js"), src("app", "core", "engine", "settings", "settingsdesk.js"), src("app", "features", "screen", "os", "web", "settings.js"), src("app", "core", "engine", "run", "main.js")
    check("the keys file is read here and never written: not by this part, not by the desk of Settings, not by its page", o["keysUntouched"] is True and "writeFile" not in models and "renameSync" not in models
          and "keys.json" not in desk and "keys.json" not in page, "")
    check("Settings is shown found or not, from this part, only where something is outside this PC", "J.models.state().map((p) => [p.part, p.key])" in desk and "'Key found' : 'No key'" in page, "")
    check("the app loads this part, and a window that connects is no longer sent the parts or the settings", "'../plugs/models'," in main and "J.models.state()" not in main and "settings: J.settings" not in main, "")
