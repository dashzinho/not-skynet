"""25 Dec 2026: the reworked Settings is a window on the brain screen, and that screen talks to the app through one
narrow way (app/features/screen/os/bridge.js: a fixed list of what the page may say). Two names are added to it and no others:
"settingsopen" and "setting". The app answers the stage alone, with the trimmed state (engine/settings/settingsdesk.js), and
tells it again when a setting changes by voice, the tray or the file. The old windows' messages (a model, a key, the
harness, full local) are still not let up from the page, and the brain's own server takes two POSTs only: its question to them, and where the pages lie on the globe."""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    bridge, desk, srv, main, osrv = rd("app", "features", "screen", "os", "bridge.js"), rd("app", "core", "engine", "settings", "settingsdesk.js"), rd("app", "core", "engine", "run", "server.js"), rd("app", "core", "engine", "run", "main.js"), rd("app", "features", "screen", "os", "server.py")
    up = re.search(r"const UP = new Set\(\[(.*?)\]\);", bridge)
    names = sorted(re.findall(r"'([a-z]+)'", up.group(1))) if up else []
    before = ["explore", "screendone", "screenlines", "screenstate", "stageask", "stageclick", "stageclose", "stageerror", "stagemisfit", "stagepainted", "stagevitals"]
    check("the page may say two things more, what they typed (features/socket.js), and that the window they write in is open or answers in writing only (features/writing), and no others", names == sorted(before + ["settingsopen", "setting", "typed", "talkopen", "talkquiet"]), str(names))
    check("the desk is one of the app's parts", "'../settings/settingsdesk'," in main and "J.onMessage('settingsopen', fromStage(" in desk and "J.onMessage('setting', fromStage(" in desk)
    check("the desk answers the stage by name, never every window", "J.sendTo('stage', { t: 'settings'" in desk and "J.send(" not in desk)
    check("every window but the stage is still left out of what goes to all, and the stage of that", "c.role !== 'stage') c.send(" in srv)
    posts = re.findall(r'self\.path [!=]= "(/[^"]+)"', osrv.split("def do_POST", 1)[1].split("\n    def ", 1)[0])
    check("the brain's own server takes two POSTs, the question it asks them and where its pages lie", sorted(posts) == ["/api/ask", "/api/places"] and osrv.count("def do_POST") == 1 and "settings" not in osrv.split("def do_POST", 1)[1].split("\n    def ", 1)[0].lower(), str(posts))

    r = subprocess.run(["node", os.path.join(ROOT, "tests", "cases", "settings_link.js")], capture_output=True, text=True, encoding="utf-8", timeout=120, cwd=ROOT)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the way runs", False, (r.stderr or r.stdout)[-400:]); return
    check("the bridge reaches the app as the stage, and nothing about settings is sent before the window asks", o["up"] is True and o["quietBefore"] == 0, str((o["up"], o["quietBefore"])))
    check("asked, the app sends the trimmed state: names, the choices, hand-only things as words", o["open"] == {"keys": ["t", "v"], "name": "Mira", "city": "Larkhaven", "developer": {"on": True, "weak": True}, "colleague": True}, str(o["open"]))
    check("no path of theirs goes to the page", "Users" not in o["text"] and "not-skynet-brain" not in o["text"] and "\\\\" not in o["text"], o["text"][:200])
    no = lambda x: x and x["ok"] is False and len(x["why"]) > 3 and x["view"]
    check("a safety key, the brain, what it thinks with, a number over its limit, a key nobody listed: each refused with a reason", all(no(x) for x in o["refused"].values()), str(o["refused"]))
    check("and the file is as it was", o["diskAfterRefused"].get("developer") is True and o["diskAfterRefused"].get("takeBack") is True and o["diskAfterRefused"].get("harness") == "claude-code"
          and o["diskAfterRefused"].get("brain") == {"home": "C:\\Users\\you\\not-skynet-brain\\wiki"} and "workers" not in o["diskAfterRefused"] and o["diskAfterRefused"].get("silence") == 2, str(o["diskAfterRefused"]))
    yes = lambda x, k: x == {"key": k, "ok": True, "why": "", "view": True}
    check("a listed key lands: in the file, and the page is told with the key and a yes", yes(o["lands"]["colleague"], "colleague") and yes(o["lands"]["silence"], "silence")
          and o["diskAfterLands"]["colleague"] is False and o["diskAfterLands"]["silence"] == 4, str((o["lands"], o["diskAfterLands"])))
    check("what was hand-only is untouched by all of it", o["diskAfterLands"]["developer"] is True and o["diskAfterLands"]["takeBack"] is True and o["diskAfterLands"]["harness"] == "claude-code"
          and o["diskAfterLands"]["brain"] == {"home": "C:\\Users\\you\\not-skynet-brain\\wiki"}, str(o["diskAfterLands"]))
    check("the old windows' messages are not let up from the page: a model, a key, the harness, full local, a name, typing", o["notLetUp"] == {"old": [], "turnModel": 1, "answers": 0}, str(o["notLetUp"]))
    check("another window of the app is not answered and its press is not taken", o["others"] == {"main": 0, "settings": 0, "popup": 0, "colleague": False}, str(o["others"]))
    check("changed by voice: the stage is told again, with no key of a press", o["byVoice"] == {"popups": False, "key": False}, str(o["byVoice"]))
    check("muted from the tray (a file): told again", o["byTray"] == {"speaks": False}, str(o["byTray"]))
    check("quiet, by voice or the small light's menu: told again", o["quiet"] == "until", str(o["quiet"]))
    check("the profile changed by their own hand: told again", o["byHand"] == "Tarnwick", str(o["byHand"]))
    check("a save of something that is not shown sends nothing", o["nothingShownNothingSent"] == 0, str(o["nothingShownNothingSent"]))
    check("with the screen gone nothing is sent", o["afterClose"] == 0, str(o["afterClose"]))
