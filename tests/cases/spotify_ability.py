"""25 Dec 2026: "play my Gym playlist" played a stranger's, `unlike Gym --type playlist` deleted their own under a question
that did not say so, and `play-row` closed Spotify to read its rows. Here Spotify is a small one kept in this file (its
command-line tool answered from a table that changes as the real one would): nothing is opened, played or changed."""
import datetime, json, os, subprocess, sys, tempfile

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TOOL = os.path.join(ROOT, "app", "features", "abilities", "spotify", "spotify.py")

# argv: the tool, changes to the world, steps (a command, {"say": words}, {"set": changes}, or "undo": what "undo that" would run)
DRIVE = r"""
import copy, datetime, importlib.util, json, os, subprocess, sys, time, types
import notskynet_paths as P
import appkit as K
sys.path.append(os.path.join(P.ROOT, "tests"))
import spoken
path, changes, steps = sys.argv[1], *map(json.loads, sys.argv[2:4])
sys.path.insert(0, os.path.dirname(path))
spec = importlib.util.spec_from_file_location("tool", path); tool = importlib.util.module_from_spec(spec); spec.loader.exec_module(tool)
T = lambda n, name, by="The Example Band", **k: {"uri": f"spotify:track:{n}", "name": name, "artists": [by], "artist": by, **k}
songs = {t["uri"]: t for t in [T(1, "Paper Boats"), T(2, "Paper Boats - Live"), T(3, "Lanterns"), T(4, "Harbour"), T(5, "Paper Planes", "Someone Else")]}
W = {"running": True, "playing": True, "uri": "spotify:track:3", "from": "Rainy Days", "active": "DESK", "refuse": [], "ignore": [], "closed_wait": 0,
     "devices": {"DESK": 60, "Kitchen": 30, "Robin's phone": 50}, "liked": ["spotify:track:2"], "providers": True,
     "mine": {"spotify:playlist:gym": ["Gym", True], "spotify:playlist:mix": ["Morning Mix", False], "spotify:playlist:a": ["Deep Focus", True], "spotify:playlist:b": ["Focus at Home", True]},
     "tracks": {"spotify:playlist:gym": ["spotify:track:1", "spotify:track:3", "spotify:local:x"]},
     "queue": [["spotify:track:1", "queue"], ["spotify:track:5", "queue"], ["spotify:track:4", "context"]]}
W.update(changes)
songs.update({t["uri"]: t for t in [T(*x) for x in W.get("songs_too", [])]})
did = []
class Refused(Exception): pass
def answer(a):
    if a[0] == "open":
        W["running"] = True; return {}
    if not W["running"]:
        raise Refused("Failed: Spotify desktop client is not running")
    line = " ".join(a)
    if any(line.startswith(x) for x in W["refuse"]):
        raise Refused("Failed: no")
    if any(line.startswith(x) for x in W["ignore"]):
        return {}
    name = lambda u: songs[u]["name"] if u in songs else "My own recording"
    if a[0] == "now-playing":
        return {"currently_playing": W["uri"] and {"uri": W["uri"], "description": "an advert" if ":ad:" in W["uri"] else f"{name(W['uri'])} by The Example Band", "is_playing": W["playing"], "context_description": W["from"]}}
    if a[0] == "play" or a[0] == "navigate" and "--play" in a:
        if "--device" in a: W["active"] = a[a.index("--device") + 1]
        u = a[1]; W["playing"] = True
        if u in songs: W["uri"], W["from"] = u, ""
        else: W["uri"], W["from"] = "spotify:track:4", "Liked Songs" if "collection" in u else W["mine"].get(u, [u])[0]
    elif a[0] in ("pause", "resume"): W["playing"] = a[0] == "resume"
    elif a[0] == "next": W["uri"] = W["queue"].pop(0)[0] if W["queue"] else W["uri"]
    elif line == "devices list":
        return {"devices": [{"name": n, "device_type": "smartphone" if "phone" in n else "computer" if n == "DESK" else "speaker", "volume": v, "is_active": n == W["active"], "is_self": n == "DESK"} for n, v in W["devices"].items()]}
    elif a[:2] == ["devices", "transfer"]: W["active"] = a[2]
    elif a[:2] == ["devices", "volume"]: W["devices"][a[3]] = round(int(float(a[2]) * 64) / 64 * 100)
    elif a[0] == "search":
        kind, q = a[a.index("--type") + 1], K.fold(a[1])
        if kind == "track": return {"tracks": [s for s in songs.values() if q in K.fold(s["name"]) or K.fold(s["name"]) in q]}
        return {kind + "s": [{"uri": f"spotify:{kind}:stranger", "name": a[1].title(), "author": "a stranger"}, {"uri": f"spotify:{kind}:made", "name": a[1].title(), "author": "Spotify"}]}
    elif a[0] == "lookup" and ":episode:" in a[1]: return {"entities": [{"uri": u, "metadata": [{"field": "release_date", "value": W["days"][u]}]} for u in a[1:] if ":" in u]}
    elif a[0] == "lookup": return {"entities": [{"uri": a[1], "parent": {"uri": "spotify:album:9", "name": "The Album"}, "contributors": [{"uri": "spotify:artist:9", "name": "The Example Band"}], "name": W["mine"].get(a[1], [name(a[1])])[0]}]}
    elif a[:2] == ["folder", "list"]: return {"items": [{"uri": u, "name": n, "type": "playlist"} for u, (n, _) in W["mine"].items()]}
    elif a[:2] == ["library", "contains"]: return {"contains": {u: u in W["liked"] or u in W["mine"] for u in a[2:]}}
    elif a[:2] == ["library", "add"]: W["liked"].append(a[2])
    elif a[:2] == ["library", "remove"]: W["mine"].pop(a[2], None); W["liked"] = [u for u in W["liked"] if u != a[2]]
    elif a[:2] == ["playlist", "create"]: W["mine"]["spotify:playlist:new"] = [a[2], True]; return {"uri": "spotify:playlist:new"}
    elif a[:2] == ["playlist", "get"]:
        n, own = W["mine"].get(a[2], ["Theirs", False]); ts = W["tracks"].get(a[2], [])
        d = {"uri": a[2], "name": n, "is_owned": own, "track_count": len(ts), "is_public": W.get("public", False)}
        if "--no-tracks" not in a:
            o, l = int(a[a.index("--offset") + 1]), int(a[a.index("--limit") + 1])
            d["tracks"] = [{"uri": u, "name": name(u), "artists": ["The Example Band"]} for u in ts[o:o + l]]
        return d
    elif a[:2] == ["playlist", "add"]: ts = W["tracks"].setdefault(a[2], []); ts.insert(int(a[a.index("--position") + 1]) if "--position" in a else len(ts), a[3])
    elif a[:2] == ["playlist", "remove"]: W["tracks"][a[2]].pop(int(a[a.index("--positions") + 1]))
    elif a[:2] == ["playlist", "update"] and "--private" in a: W["public"] = False
    elif a[:2] == ["playlist", "update"] and "--name" in a: W["mine"][a[2]][0] = a[a.index("--name") + 1]
    elif a[:2] == ["queue", "list"]: return {"next_tracks": [{**songs[u], **({"provider": p} if W["providers"] else {})} for u, p in W["queue"]]}
    elif a[:2] == ["queue", "add"]: n = sum(p == "queue" for _, p in W["queue"]); W["queue"].insert(n, [a[2], "queue"])
    elif a[:2] == ["queue", "move"]: W["queue"].insert(int(a[3]), W["queue"].pop(int(a[2])))
    elif a[:2] == ["queue", "remove"]: W["queue"].pop(int(a[2]))
    return {}
def run(cmd, *a, **k):
    if cmd[0] != "spotify_cli":
        did.append("POWERSHELL " + " ".join(cmd[6:])); return subprocess.CompletedProcess(cmd, 0, "FAILED not here", "")
    args = cmd[1:-2]; did.append(" ".join(args))
    try:
        return subprocess.CompletedProcess(cmd, 0, json.dumps(answer(args)), "")
    except Refused as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))
subprocess.run = run
time.sleep = lambda s: None
tool._exe = lambda: "spotify_cli"
tool.session = lambda: W.get("session") or {}
subprocess.Popen = lambda cmd, **k: did.append("LEFT RUNNING " + " ".join(cmd[2:]))
class NoRows(Exception): hint = "a11y"
def no_rows(n, want=None):
    if W.get("rows") is None: raise NoRows("the rows cannot be read")
    did.append(f"clicked row {n} for {want}"); return {"title": W["rows"][n - 1]}
sys.modules["spotify_ui"] = types.SimpleNamespace(UiError=NoRows, play_row=no_rows, looks=lambda: W.get("rows") and ["a list", W["rows"]])
out, waiting = [], None
def do(argv):
    try:
        return tool.cli.cmds[argv[0]]["fn"](tool.cli.parser().parse_args(argv))
    except K.AppError as e:
        return {"error": str(e), "seen": e.seen}
for step in steps:
    did.clear()
    if isinstance(step, dict) and "say" in step:
        os.makedirs(P.RAW, exist_ok=True)
        if K.consent.waiting():
            spoken.answer(P.STATE, P.RAW, step["say"], "yes" if K.consent.said_yes(step["say"]) else "no")
        else:
            with open(os.path.join(P.RAW, datetime.date.today().isoformat() + ".jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(spoken.line({"t": time.time(), "kind": "turn", "role": "user", "text": step["say"]})) + "\n")
        r = {}
    elif isinstance(step, dict):
        W.update(step["set"]); r = {}
    elif step == "undo":
        import undo
        e = undo.read()[-1]
        argv = P.own_tool_argv(e.get("run") or [])
        r = do(argv[2:]) if argv else {"error": "no way back", "kind": e["kind"]}
    else:
        r = do([waiting if x == "<id>" else x for x in step])
    waiting = r.get("prepared") or waiting
    out.append([r, list(did), copy.deepcopy(W)])
print(json.dumps(out))
"""


def drive(steps, unattended=False, app_test=False, **world):
    with tempfile.TemporaryDirectory() as home:
        os.makedirs(os.path.join(home, "config"))
        with open(os.path.join(home, "config", "schedule.json"), "w", encoding="utf-8") as f:
            json.dump([{"name": "Cart check", "at": "18:40", "prompt": "x"}], f)
        env = dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
        for k, on in (("NOTSKYNET_UNATTENDED", unattended), ("NOTSKYNET_APP_TEST", app_test)):
            env.pop(k, None)
            if on:
                env[k] = "1"
        r = subprocess.run([sys.executable, "-c", DRIVE, TOOL, json.dumps(world), json.dumps(steps)], capture_output=True, text=True, env=env, encoding="utf-8", timeout=90)
        try:
            out = json.loads(r.stdout)
        except ValueError:
            raise AssertionError((r.stderr or r.stdout)[-900:])
        with open(os.path.join(home, "config", "schedule.json"), encoding="utf-8") as f:
            return out, json.load(f)


def playing(check):
    o, _ = drive([["play", "my", "Gym", "playlist", "--type", "playlist"], ["play", "focus", "--type", "playlist"], ["play", "my", "Focus", "playlist", "--type", "playlist"],
                  ["play", "my", "Running", "playlist", "--type", "playlist"], ["play", "paper", "boats", "--device", "kitchen"],
                  ["play", "paper", "boats", "--device", "garage"], ["play"]])
    gym, focus, which, none, kitchen, garage, liked = o
    started = lambda s: [c for c in s[1] if c.startswith(("play spotify", "navigate"))]
    check("their own playlist is played by its name, never a stranger's", started(gym) == ["play spotify:playlist:gym"] and gym[0]["asked"]["theirs"] and not any(c.startswith("search") for c in gym[1]), str(gym[:2]))
    check("a mood that is in the names of several of theirs is looked up in the catalogue, and says so", focus[0]["asked"]["theirs"] is False and focus[0]["asked"]["theirs_like_it"] == ["Deep Focus", "Focus at Home"], str(focus[:2]))
    check("with \"my\" it plays none it is not sure of: it names what they have", "more than one" in which[0]["error"] and "no playlist" in none[0]["error"] and "Gym" in none[0]["seen"] and not started(which) and not started(none), str([which[0], none[0]]))
    o, _ = drive([["play", "discover weekly", "--type", "playlist"], ["play", "spotify:playlist:gym"], ["play", "spotify:playlist:gym"]])
    weekly, _, again = o
    check("a list that is started again by its link is recognised by its name: nothing is clicked", again[0]["via"] == "spotify_cli" and again[0]["asked"]["name"] == "Gym", str(again[:2]))
    check("Spotify's own playlist comes before a copy of its name", started(weekly) == ["play spotify:playlist:made"], str(weekly[1]))
    check("a song starts on the device they name, and that is read back; a device that is not there is said", started(kitchen) == ["play spotify:track:1 --device Kitchen"] and kitchen[0]["device"] == "Kitchen"
          and "no device" in garage[0]["error"] and "DESK (this PC)" in garage[0]["seen"] and not started(garage), str([kitchen[:2], garage[:2]]))
    check("the Liked Songs start through Spotify's own tool, not a click in its window", started(liked) == ["play spotify:collection:tracks"] and liked[0]["from"] == "Liked Songs" and not any("POWERSHELL" in c for c in liked[1]), str(liked[:2]))
    o, _ = drive([["play"], ["play", "gym", "--type", "playlist"]], refuse=["play spotify:collection"])
    check("refused there, it is shown and played, before any click", o[0][0]["via"] == "shown and played" and not any("POWERSHELL" in c for c in o[0][1]), str(o[0][:2]))
    o, _ = drive([["pause"], ["play", "paper", "boats"]], running=False)
    check("closed, Spotify is started to play and never to pause", "not running" in o[0][0]["error"] and "open" not in o[0][1] and o[1][1].count("open") == 1 and o[1][0]["uri"] == "spotify:track:1", str([x[:2] for x in o]))
    o, _ = drive([["play", "paper", "boats"]], ignore=["play", "navigate"])
    check("a song that did not start is an error", "could not start" in o[0][0].get("error", ""), str(o[0][:2]))
    o, _ = drive([["next"], ["previous"], ["pause"], ["pause"]])
    check("next and pause are read back, previous says when it is the same song, a second pause presses nothing",
          o[0][0]["uri"] == "spotify:track:1" and "same song" in o[1][0]["note"] and o[2][0]["playing"] is False and o[3][0]["already"] and "pause" not in o[3][1], str([x[:2] for x in o]))
    o, _ = drive([["next"]], uri="spotify:ad:1")
    check("an advert is not skipped and nothing is pressed", "advert" in o[0][0]["error"] and "next" not in o[0][1], str(o[0][:2]))
    o, _ = drive([["play-row", "2", "--list", "gym"], ["play-row", "2", "--list", "spotify:album:1"], ["play-row", "2"]])
    ui = open(os.path.join(ROOT, "app", "features", "abilities", "spotify", "spotify_ui.py"), encoding="utf-8").read()
    body = ui[ui.index("def play_row"):]
    check("a row that cannot be read never closes Spotify: a playlist's song plays by itself and says so, anything else is refused",
          o[0][0]["inside_list"] is False and o[0][0]["uri"] == "spotify:track:3" and all("cannot be read" in x[0]["error"] for x in o[1:]) and "ensure_a11y" not in body and "kill" not in body, str([x[:2] for x in o]))


def another_one(check):
    """What has the same name, or the same number, as the one they mean."""
    o, _ = drive([["unlike", "harbour"], ["is-saved", "harbour"]], liked=["spotify:track:6"], songs_too=[[6, "Harbour", "Another Singer"]])
    check("a song of the same name by someone else is named, not taken out", all("by Another Singer is" in x[0].get("error", "") for x in o)
          and not any("library remove" in c for x in o for c in x[1]), str([x[:2] for x in o]))
    o, _ = drive([["remove-from-playlist", "Gym", "2"], ["remove-from-playlist", "Gym", "3", "--uri", "spotify:track:7"]], songs_too=[[7, "2", "The Example Band"]],
                 tracks={"spotify:playlist:gym": ["spotify:track:1", "spotify:track:3", "spotify:track:7"]})
    check("a song called \"2\" and song number 2: nothing is removed before it is clear which", "a place in the list" in o[0][0]["error"] and len(o[0][2]["tracks"]["spotify:playlist:gym"]) == 3
          and o[1][2]["tracks"]["spotify:playlist:gym"] == ["spotify:track:1", "spotify:track:3"], str([x[:2] for x in o]))
    o, _ = drive([["play-row", "2", "--list", "gym"], ["play-row", "9", "--list", "gym"], ["play-row", "2", "--list", "spotify:album:1"]], rows=["Paper Boats", "Lanterns"])
    clicks = [[c for c in x[1] if c.startswith("clicked")] for x in o]
    check("a row is clicked only in the list they asked for", clicks == [["clicked row 2 for Lanterns"], [], []] and "no song number 9" in o[1][0]["error"] and "did not change" in o[2][0]["error"], str([x[:2] for x in o]))
    sys.path.insert(0, os.path.dirname(TOOL))
    import types
    ui = {}
    src = open(os.path.join(ROOT, "app", "features", "abilities", "spotify", "spotify_ui.py"), encoding="utf-8").read()
    turns = []
    fake = types.SimpleNamespace(SetCursorPos=lambda p: None, mouse_event=lambda *a: turns.append(a), WHEEL_DELTA=120, MOUSEEVENTF_WHEEL=0x800)
    was = {k: sys.modules.get(k) for k in ("win32api", "win32con", "win32gui")}
    try:
        sys.modules.update(dict.fromkeys(was, fake))
        exec(compile(src, "spotify_ui", "exec"), ui)
        ui.update(rows=lambda win: ("a list", [{"n": i} for i in range(3, 13)]), _front=lambda h: True, time=types.SimpleNamespace(sleep=lambda s: None))
        box = types.SimpleNamespace(left=0, right=900, top=0, bottom=700)
        try:
            ui["_scroll_to"](types.SimpleNamespace(rectangle=lambda: box), 1, 40); said = ""
        except ui["UiError"] as e:
            said = str(e)
    finally:
        sys.path.remove(os.path.dirname(TOOL))
        for k, v in was.items():
            sys.modules.pop(k, None) if v is None else sys.modules.__setitem__(k, v)
    check("a number past the end of the list stops after a few turns of the wheel", "ends at 12" in said and len(turns) <= 4, f"{said} {len(turns)}")


def volume_and_queue(check):
    o, _ = drive([["volume", "up"], ["volume", "-20"], ["volume", "mute"], ["volume", "unmute"], ["volume"], ["volume", "15", "--device", "phone"], "undo", ["volume", "140"], ["volume", "loud"]])
    v = [x[0].get("volume") for x in o]
    check("volume up, down, mute and back, on the device that plays or the one named, as it reads afterwards",
          abs(v[0] - 70) <= 2 and abs(v[1] - 50) <= 3 and v[2] == 0 and abs(v[3] - v[1]) <= 2 and v[4] == v[3] and abs(v[5] - 15) <= 2 and o[5][0]["device"] == "Robin's phone" and abs(o[6][0]["volume"] - 50) <= 2, str(v))
    check("a level that is none is refused", all("error" in x[0] and not any("devices volume" in c for c in x[1]) for x in o[-2:]), str(o[-2:]))
    o, _ = drive([["volume", "20"]], ignore=["devices volume"])
    check("a volume the device did not take is an error, not \"done\"", "is 60, not 20" in o[0][0].get("error", ""), str(o[0][0]))
    o, _ = drive([["queue"], ["queue-clear"], ["queue-clear"], {"set": {}}, ["queue-clear", "--first", "1"]])
    check("clearing the queue takes out what was put in it and leaves the rest of the album", o[0][0]["in_queue"] == 2 and o[1][0]["cleared"] == 2 and o[1][2]["queue"] == [["spotify:track:4", "context"]]
          and o[2][0]["cleared"] == 0 and o[4][2]["queue"] == [], str([x[0] for x in o]))
    o, _ = drive([["queue-clear"], "undo"])
    check("and \"undo that\" queues them again in their order", o[1][2]["queue"][:2] == [["spotify:track:1", "queue"], ["spotify:track:5", "queue"]], str(o[1]))
    o, _ = drive([["queue-clear"]], providers=False)
    check("where Spotify does not say what was queued, nothing is removed", "nothing removed" in o[0][0]["error"] and len(o[0][2]["queue"]) == 3, str(o[0][0]))


def sleep_timer(check):
    o, sched = drive([["sleep"], ["sleep", "30"], ["sleep", "1h30"], ["sleep"], ["sleep", "soon"]])
    e = [x for x in sched if x["name"] != "Cart check"]
    at = datetime.datetime.strptime(f"{e[0]['on']} {e[0]['at']}", "%Y-%m-%d %H:%M")
    left = (at - datetime.datetime.now()).total_seconds() / 60
    check("the sleep timer is one entry on the app's own schedule, a new one replaces it, and nothing else there is touched",
          o[0][0]["set"] is False and len(e) == 1 and e[0]["run"] == ["{ABILITY:spotify}/spotify.py", "sleep", "--stop"] and 88 <= left <= 91 and o[3][0]["set"] and o[2][0]["replaces"] and len(sched) == 2 and "error" in o[4][0], str([x[0] for x in o] + sched))
    o, sched = drive([["sleep", "20"], ["sleep", "--stop"], ["sleep"]])
    check("at its time it pauses and takes itself off", o[1][0]["stopped"] and o[1][2]["playing"] is False and o[2][0]["set"] is False and len(sched) == 1, str([x[0] for x in o]))
    o, sched = drive([["sleep", "20"], "undo", ["sleep", "--stop"]], running=False)
    check("it is taken off by \"undo that\", and Spotify closed meanwhile is nothing to report", o[1][0]["cancelled"] and o[2][0]["stopped"] and "open" not in o[2][1] and len(sched) == 1, str([x[0] for x in o]))
    o, _ = drive([["sleep", "--stop"]], ignore=["pause"])
    check("music that did not stop is said", "did not pause" in o[0][0].get("error", ""), str(o[0][0]))


def theirs(check):
    o, _ = drive([["unlike", "paper", "boats"], "undo", ["unlike", "harbour"], ["is-saved", "paper", "boats"], ["like"], ["like"]])
    check("unliking takes out the version they have, at once, and \"undo that\" puts it back", o[0][0]["removed"] == "Paper Boats - Live" and o[0][2]["liked"] == [] and o[1][2]["liked"] == ["spotify:track:2"], str([x[0] for x in o]))
    check("a song they do not have is not \"removed\"", "nothing removed" in o[2][0]["error"] and not any("library remove" in c for c in o[2][1]) and o[3][0]["saved"] is True, str(o[2][:2]))
    check("a like is read back, and not done twice", o[4][0]["liked"]["uri"] == "spotify:track:3" and o[5][0]["already"], str([x[0] for x in o[4:]]))
    o, _ = drive([["like"], ["unlike", "paper boats"]], ignore=["library add", "library remove"])
    check("Spotify took it and did nothing: an error, not \"done\"", all("did not happen" in x[0].get("error", "") for x in o), str([x[0] for x in o]))
    o, _ = drive([["unlike", "Gym", "--type", "playlist"], ["unlike", "--confirm", "<id>"], {"say": "yes"}, ["unlike", "--confirm", "<id>"], ["unlike", "morning mix", "--type", "playlist"], ["unlike", "Running", "--type", "playlist"]])
    gone = lambda x: [c for c in x[1] if "library remove" in c]
    check("their own playlist: the question says it is deleted, with how much is in it, and only their yes does it",
          o[0][0]["ask"] == "Delete your own playlist Gym with its 3 songs for good?" and not gone(o[0]) and "nothing" in o[1][0]["error"] and not gone(o[1]) and gone(o[3]) == ["library remove spotify:playlist:gym"] and o[3][0]["removed"] == "Gym", str([x[:2] for x in o]))
    check("someone else's is let go at once, and one they do not have is not looked for among strangers'", gone(o[4]) == ["library remove spotify:playlist:mix"] and "ask" not in o[4][0] and "no playlist" in o[5][0]["error"] and not gone(o[5]), str([x[:2] for x in o[4:]]))
    o, _ = drive([["remove-from-playlist", "Gym", "1"], "undo", ["remove-from-playlist", "Gym"], ["remove-from-playlist", "Gym", "harbour"], ["remove-from-playlist", "Gym", "2"], "undo"])
    was = ["spotify:track:1", "spotify:track:3", "spotify:local:x"]
    inside = [x[2]["tracks"]["spotify:playlist:gym"] for x in o]
    check("a song is taken out by number or as what plays now, and goes back to its place", o[0][0]["removed"].startswith("Paper Boats") and inside[0] == was[1:] and inside[1] == was and o[2][0]["removed"].startswith("Lanterns") and "no such song" in o[3][0]["error"], str([x[0] for x in o]))
    check("a file of their own goes at once too, and the answer says how it comes back", "ask" not in o[4][0] and "Spotify itself" in o[4][0].get("back", "") and "spotify:local:x" not in inside[4] and inside[5] == inside[4], str([o[4][0], o[5][0]]))
    o, _ = drive([["rename-playlist", "Gym", "--name", "Iron"], "undo", ["rename-playlist", "Gym", "--public"], ["rename-playlist", "Gym", "--private"], "undo", ["add-to-playlist", "Gym", "harbour"], ["add-to-playlist", "Gym", "harbour"], "undo", ["create-playlist", "Boats"]])
    check("renaming is done and undone at once; only making it public asks", o[0][0]["updated"] == "Iron" and o[1][2]["mine"]["spotify:playlist:gym"][0] == "Gym" and "others can see it" in o[2][0]["ask"] and not any("update" in c for c in o[2][1])
          and "ask" not in o[3][0] and o[4][0]["kind"] == "final", str([x[0] for x in o[:5]]))
    check("a song added is found there, not added twice, and can be taken out again; a new playlist is found among theirs", o[5][0]["n"] == 4 and "already_there" in o[6][0] and o[7][2]["tracks"]["spotify:playlist:gym"] == was and o[8][0]["uri"] == "spotify:playlist:new", str([x[0] for x in o[5:]]))
    many = [f"spotify:track:x{i}" for i in range(250)] + ["spotify:track:3"]
    o, _ = drive([["add-to-playlist", "Gym"]], tracks={"spotify:playlist:gym": many})
    check("a song beyond the first hundred is seen", "already_there" in o[0][0], str(o[0][0]))
    takes = [["unlike", "paper boats"], ["remove-from-playlist", "Gym", "1"], ["rename-playlist", "Gym", "--name", "Iron"], ["queue-clear"]]
    for who in ({"unattended": True}, {"app_test": True}):
        o, _ = drive(takes, **who)
        check(f"nothing of theirs is taken away without a question when nobody is there ({next(iter(who))})", all("nothing done" in x[0].get("error", "") for x in o) and not any(c.startswith(("library remove", "playlist remove", "playlist update", "queue remove")) for x in o for c in x[1]), str([x[0] for x in o]))
    o, _ = drive([["seek", "90s"], ["seek", "1:30"], ["seek", "soon"], ["shuffle", "on"]])
    check("a place in the song is read as they say it, and what cannot be read back says so", o[0][0]["at"] == o[1][0]["at"] == "1:30" and "seek 90000" in o[0][1] and "not a place" in o[2][0]["error"] and o[3][0]["confirmed"] is False, str([x[0] for x in o]))


def second_look(check):
    """25 Dec 2026, a second look at every command: what it took for done, or took in the place of what they said."""
    o, _ = drive([["unlike", "--type", "album"], ["is-saved", "--type", "artist"], ["unlike", "--type", "show"], ["save"]], liked=["spotify:track:3", "spotify:album:9"])
    check("\"this album\" and \"this artist\" are those of the song that plays, never the song itself", o[0][0]["removed"] == "The Album" and o[0][2]["liked"] == ["spotify:track:3"] and o[1][0]["item"]["uri"] == "spotify:artist:9"
          and "does not say its show" in o[2][0]["error"] and "spotify:album:9" in o[3][2]["liked"], str([x[0] for x in o]))
    o, _ = drive([["next"], ["pause"]], ignore=["next", "pause"])
    check("what Spotify took and did not do is not tried again with a key, which could skip two songs", all("nothing changed" in x[0]["error"] and not any("POWERSHELL" in c for c in x[1]) for x in o), str([x[:2] for x in o]))
    o, _ = drive([["next"]], refuse=["next"], active="Kitchen")
    check("and no key is pressed on this PC for music on a speaker", "Kitchen" in str(o[0][0]) + str(o[0][2]["active"]) and not any("POWERSHELL" in c for c in o[0][1]), str(o[0][:2]))
    o, _ = drive([["play", "my", "Discover", "Weekly", "playlist", "--type", "playlist"], ["play", "--type", "artist"]])
    check("\"my Discover Weekly playlist\" is the one Spotify makes for them; --type artist without a name plays nothing", o[0][0]["asked"]["uri"] == "spotify:playlist:made" and "say which artist" in o[1][0]["error"] and o[1][1] == [c for c in o[1][1] if not c.startswith(("play", "navigate"))], str([x[:2] for x in o]))
    o, _ = drive([["play", "paper", "boats", "--device", "phone"]], uri="spotify:track:2", active="Robin's phone", ignore=["play", "navigate"])
    check("a song of the same name that was on already is not taken for the one they asked for", "could not start" in o[0][0].get("error", ""), str(o[0][:2]))
    o, _ = drive([["add-to-queue", "harbour"], {"set": {"queue": [["spotify:track:1", "queue"], ["spotify:track:5", "context"], ["spotify:track:4", "context"]]}}, ["add-to-queue", "harbour", "--next"], ["queue-move", "3", "1"], ["queue-move", "9"]], ignore=[])
    check("a song goes to the front of the queue, and can be moved in it", o[2][0]["plays_next"] and o[2][2]["queue"][0][0] == "spotify:track:4" and o[3][0]["position"] == 1 and o[3][2]["queue"][0][0] == "spotify:track:5" and "error" in o[4][0], str([x[0] for x in o]))
    o, _ = drive([["add-to-queue", "harbour"]], ignore=["queue add"])
    check("the same song further on in the album is not the one they queued", "does not show" in o[0][0].get("warning", ""), str(o[0][0]))
    o, _ = drive([["create-playlist", "Boats"]], public=True)
    check("a new playlist is private, as they were told, also where the account makes them public", o[0][0]["private"] is True and any("--private" in c for c in o[0][1]), str(o[0][:2]))
    o, _ = drive([["now"], ["shuffle", "on"], ["shuffle", "off"], ["repeat", "track"]], session={"title": "Lanterns", "at": 65, "of": 200, "shuffle": True, "repeat": "Track"})
    check("how far the song is, and shuffle and repeat, are read from Windows for music on this PC", (o[0][0]["at"], o[0][0]["of"], o[0][0]["left"]) == ("1:05", "3:20", "2:15") and "confirmed" not in o[1][0] and o[2][0]["confirmed"] is False and "confirmed" not in o[3][0], str([x[0] for x in o]))
    o, _ = drive([["now"]], session={"title": "Another", "at": 65, "of": 200}, active="Kitchen")
    check("and never of another song or another device", "at" not in o[0][0], str(o[0][0]))
    days = {f"spotify:episode:{i}": f"2026-12-{i:02d}" for i in range(1, 31)}
    new, old = sorted(days, key=days.get, reverse=True), sorted(days, key=days.get)
    for name, order in (("newest first", new), ("oldest first", old)):
        o, _ = drive([["episodes", "a", "show"], ["episodes", "a", "show", "--play"], ["episodes", "a", "show", "--play", "--n", "2"]], days=days, tracks={"spotify:show:stranger": order}, songs_too=[])
        check(f"the newest episode of a podcast that is listed {name}", [e["day"] for e in o[0][0]["episodes"]] == ["2026-12-30", "2026-12-29", "2026-12-28", "2026-12-27", "2026-12-26"]
              and o[1][1].count("play spotify:episode:30") == 1 and "play spotify:episode:29" in o[2][1], str([x[:2] for x in o]))
    o, sched = drive([["sleep", "30"], ["sleep", "--song"], ["sleep"], ["sleep", "--cancel"], ["sleep"], ["sleep", "--song"], {"set": {"uri": "spotify:track:4"}}, ["sleep", "--after", "spotify:track:3"], ["sleep"]], session={"title": "Lanterns", "at": 65, "of": 200})
    check("\"stop after this song\" takes the place of the timer, can be taken off, and pauses when the next song begins", o[1][0]["left"] == "2:15" and o[1][0]["replaces"] and any(c.startswith("LEFT RUNNING sleep --after") for c in o[1][1])
          and len(sched) == 1 and o[2][0]["stops_after"].startswith("Lanterns") and o[3][0]["cancelled"] and o[4][0]["set"] is False and o[7][2]["playing"] is False and o[8][0]["set"] is False, str([x[:2] for x in o]))
    o, _ = drive([["sleep", "22:30"], ["sleep", "10"], "undo", ["sleep"]])
    check("\"undo that\" after a second timer brings the first one back", o[3][0]["stops_at"] == "22:30", str([x[0] for x in o]))
    o, _ = drive([["open", "Gym"], ["open", "liked", "songs"], ["open", "the", "example", "band", "--type", "artist"], ["songs", "the", "album"]], tracks={"spotify:album:stranger": ["spotify:track:1"]})
    check("a page is opened by its name, without playing; an album's songs are read", ["navigate spotify:playlist:gym"] == [c for c in o[0][1] if c.startswith("nav")] and "navigate spotify:collection:tracks" in o[1][1] and any(c.startswith("navigate spotify:artist") for c in o[2][1])
          and not any("--play" in c for x in o for c in x[1]) and o[3][0]["songs"][0]["title"] == "Paper Boats", str([x[:2] for x in o]))
    sys.path.insert(0, os.path.dirname(TOOL))
    try:
        import spotify_ui as ui
    finally:
        sys.path.remove(os.path.dirname(TOOL))
    check("a title with \" by \" in it is read whole", ui._title_and_artist("Stand by Me by Ben E. King Stand by Me Album") == ("Stand by Me", "Ben E. King") and ui._title_and_artist("Lanterns by The Example Band Lanterns The Example Band") == ("Lanterns", "The Example Band"),
          str(ui._title_and_artist("Stand by Me by Ben E. King Stand by Me Album")))
    did, was = [], (ui.main_window, ui.readable, ui._switched_on, ui.psutil.process_iter)
    try:
        ui.main_window, ui._switched_on, ui.psutil.process_iter = lambda: None, lambda: True, lambda *a: did.append("closed Spotify") or []
        def unreadable(wait=0): raise ui.UiError("no rows")
        ui.readable = unreadable
        try:
            ui.ensure_a11y(lambda: did.append("showed a page")); said = ""
        except ui.UiError as e:
            said = str(e)
    finally:
        ui.main_window, ui.readable, ui._switched_on, ui.psutil.process_iter = was
    check("Spotify that runs with readable rows already is never closed for a page without any", "not started again" in said and did == ["showed a page"], f"{said} {did}")


@spoken.with_key()
def run(check):
    second_look(check)
    playing(check)
    another_one(check)
    volume_and_queue(check)
    sleep_timer(check)
    theirs(check)
