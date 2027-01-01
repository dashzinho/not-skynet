"""23 Dec 2026: weather, Swiss trains, Spotify, VS Code and WhatsApp became abilities of the product: until then a new
person had none of them. Each is tried here on answers and screens kept in this file (all invented): no network, no app is
opened. And because the guards trust the product's own folder, what each of them asks a yes for is checked from there."""
import json, os, re, subprocess, sys, tempfile

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AB = os.path.join(ROOT, "app", "features", "abilities")

# runs a tool with P.fetch answering from a table: {part of the address: answer}
RUN = r"""
import json, runpy, sys
import notskynet_paths as P
table, asked = json.loads(sys.argv[1]), []
def fetch(url, **k):
    asked.append(url)
    for part, answer in table:
        if part in url:
            return answer
    raise OSError("no network here")
P.fetch = fetch
sys.argv = sys.argv[2:]
try:
    runpy.run_path(sys.argv[0], run_name="__main__")
finally:
    print("ASKED " + json.dumps(asked))
"""

# loads an app's command line and runs steps on it in one go: a command, or {"say": words} for what the person says. Every
# program it would run and every key it would press is written down and answered from the table instead: nothing is opened.
DRIVE = r"""
import contextlib, datetime, importlib.util, json, os, subprocess, sys, time, types
import notskynet_paths as P
import appkit as K
sys.path.append(os.path.join(P.ROOT, "tests"))
import spoken
path, table, steps = sys.argv[1], *map(json.loads, sys.argv[2:4])
sys.path.insert(0, os.path.dirname(path))
spec = importlib.util.spec_from_file_location("tool", path); tool = importlib.util.module_from_spec(spec); spec.loader.exec_module(tool)
did, waiting, out = [], None, []
def run(cmd, *a, **k):
    line = " ".join(cmd); did.append(line)
    said = next((answer if isinstance(answer, str) else json.dumps(answer) for part, answer in table if part in line), "")
    return subprocess.CompletedProcess(cmd, 0, said, "") if k.get("text") else subprocess.CompletedProcess(cmd, 0, said.encode(), b"")
subprocess.run = run
time.sleep = lambda s: None
if hasattr(tool, "_exe"):
    tool._exe = lambda: "spotify_cli"
if hasattr(tool, "_send"):
    tool._send = lambda *keys, **k: did.extend("keys " + x for x in keys)
    tool._title = lambda: "notes.md - garden - Visual Studio Code"
    tool._focused, tool._rows, tool._named = lambda: None, lambda: ([], 0), lambda *types: None      # (its window cannot be read here)
    tool._rg = lambda folder, *a: "water.py\n"
if hasattr(tool, "_do_send"):                              # (its page is not there: the chats are the names, a message found is always this one)
    K._Lock = lambda name: contextlib.nullcontext()
    tool.session = lambda: contextlib.nullcontext()
    tool._search, tool._wake_app = lambda s: None, lambda: None
    tool._resolve = tool._open_named = lambda s, name: "Robin (You)" if name == "me" else name
    tool._find_message = lambda s, part: (None, "Dinner at eight? 19:02")
    tool._mine = lambda row: True
    tool._rows = lambda s: [tool.parse_row(*r) for r in table]
    at, was = [""], tool._open_named
    tool._open_named = lambda s, name: at.__setitem__(0, name) or was(s, name)
    tool._kind = lambda s: "group" if at[0] == "Boat trip" else "contact"
    tool._what_it_is = lambda s, name: (tool._open_named(s, name), tool._kind(s))
    tool._people, tool._in_call, tool._close_panel = lambda s, names: list(names), lambda: [], lambda s: True
    tool._info_open = lambda s, t: [types.SimpleNamespace(control_type="Button", name="Exit group")]
    def sent(what, extra=None):
        did.append(f"sent {what['text']} to {what['chat']}")
        tool.gate.done({"chat": what["chat"], "chars": len(what["text"]), **(extra or {})})
        return {"sent_to": what["chat"], "text": what["text"]}
    tool._do_send = sent
for step in steps:
    if isinstance(step, dict):
        os.makedirs(P.RAW, exist_ok=True)
        if K.consent.waiting():
            spoken.answer(P.STATE, P.RAW, step["say"], "yes" if K.consent.said_yes(step["say"]) else "no")
        else:
            with open(os.path.join(P.RAW, datetime.date.today().isoformat() + ".jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(spoken.line({"t": time.time(), "kind": "turn", "role": "user", "text": step["say"]})) + "\n")
        continue
    step = [waiting if x == "<id>" else x for x in step]
    did.clear()
    try:
        r = tool.cli.cmds[step[0]]["fn"](tool.cli.parser().parse_args(step))
    except K.AppError as e:
        r = {"error": str(e)}
    waiting = isinstance(r, dict) and r.get("prepared") or waiting
    out.append([r, list(did)])
print(json.dumps(out))
"""

# the date in "current" is the place's own: this PC's clock says something else
HOURS = [f"2026-12-23T{h:02d}:00" for h in range(24)]
WEATHER = [["geocoding-api", {"results": [{"name": "Tromso", "country": "Norway", "latitude": 69.6, "longitude": 18.9, "timezone": "Europe/Oslo"}]}],
           ["api.open-meteo.com", {"current": {"time": "2026-12-23T11:45", "temperature_2m": -3.6, "apparent_temperature": -8.2, "precipitation": 0, "weather_code": 71, "wind_speed_10m": 12},
                                   "hourly": {"time": HOURS, "temperature_2m": [-4] * 24, "precipitation_probability": [20] * 24, "wind_gusts_10m": [30] * 14 + [51.6] + [20] * 9},
                                   "daily": {"time": ["2026-12-23", "2026-12-24"], "weather_code": [71, 3], "temperature_2m_max": [-1, 0], "temperature_2m_min": [-6, -5],
                                             "precipitation_probability_max": [80, 10], "precipitation_sum": [2, 0], "wind_speed_10m_max": [31.4, 8], "wind_gusts_10m_max": [52, 17]}}]]


def at(hm):
    return f"2026-12-23T{hm}:00+0100"


def ride(frm, dep, to, arr, cat, num, platform="3", late=0):
    return {"journey": {"category": cat, "number": num, "to": to}, "departure": {"station": {"name": frm}, "departure": at(dep), "platform": platform, "delay": late},
            "arrival": {"station": {"name": to}, "arrival": at(arr), "platform": "1"}}


def trip(*rides, duration):
    a, b = rides[0]["departure"], rides[-1]["arrival"]
    return {"from": a, "to": b, "duration": duration, "sections": list(rides)}


TRAINS = [["stationboard", {"station": {"name": "Bern"}, "stationboard": [
              {"stop": {"departure": at("08:05"), "platform": "7", "delay": 4}, "category": "IC", "number": "8", "to": "Brig", "passList": []},
              {"stop": {"departure": at("08:09"), "platform": "2"}, "category": "B", "number": "10", "to": "Zoo", "passList": []}]}],
          ["connections", {"from": {"name": "Zürich HB"}, "to": {"name": "Interlaken Ost"}, "connections": [
              trip(ride("Zürich HB", "08:05", "Bern", "09:01", "IC", "8", late=4), ride("Bern", "09:28", "Interlaken Ost", "10:22", "IC", "61"), duration="00d02:17:00")]}]]


def tool(home, table, *argv):
    env = dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    r = subprocess.run([sys.executable, "-c", RUN, json.dumps(table), *argv], capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
    out, _, asked = r.stdout.partition("ASKED ")
    return r.returncode, out + r.stderr, json.loads(asked or "[]")


# what the app gets ready by itself in the background (mind/prefetch.js), in this home
PREFETCH = "const { Prefetch } = require('./app/core/mind/prefetch'); console.log(JSON.stringify(new Prefetch({ log() {} }).jobs().map((j) => j.key)));"


def prefetched(home):
    r = subprocess.run(["node", "-e", PREFETCH], capture_output=True, text=True, cwd=ROOT, env=dict(os.environ, NOTSKYNET_HOME=home), encoding="utf-8", timeout=60)
    return r.stdout.strip() or r.stderr


def weather_and_trains(check, home):
    shown = lambda name: os.path.join(home, "state", "display", name)
    w = os.path.join(AB, "weather", "weather.py")
    code, out, asked = tool(home, WEATHER, w)
    check("weather: with no city said and none in the profile it says so and asks nobody", code == 1 and "No city" in out and asked == [], out[-200:])
    ready = prefetched(home)
    check("weather: with no city in the profile the app does not try to get it ready by itself", ready == "[]", ready[-200:])
    with open(os.path.join(home, "config", "profile.json"), "w", encoding="utf-8") as f:
        json.dump({"name": "Robin", "city": "Tromso"}, f)
    ready = prefetched(home)
    check("weather: with one it does", ready == '["weather"]', ready[-200:])
    code, out, asked = tool(home, WEATHER, w, "--days", "2", "--page", "../../out.html")
    lines = out.splitlines()
    check("weather: a line to speak, the days after it, for the city of the profile", code == 0 and lines[0] == "-4° and light snow in Tromso, feels like -8°, wind 12 km/h."
          and lines[1].startswith("Today: light snow, -6 to -1°, rain 80%, wind up to 31 km/h, gusts 52; Tomorrow: overcast")
          and "morning -4 to -4°, rain 20%, gusts 30 km/h, afternoon -4 to -4°, rain 20%, gusts 52 km/h, evening" in lines[2], out[-400:])
    page = shown("out.html")
    check("weather: its card is written into the pages' folder whatever name it is given, and credits where the data comes from",
          os.path.isfile(page) and "Weather data by Open-Meteo.com" in open(page, encoding="utf-8").read(), str(os.path.isfile(page)))
    check("weather: the next hours start at the hour it is there", 'data-labels="11:00,12:00,' in open(page, encoding="utf-8").read())
    check("weather: only the city and its place go out", len(asked) == 2 and "name=Tromso" in asked[0] and "Robin" not in " ".join(asked), str(asked))
    code, out, _ = tool(home, [["geocoding-api.open-meteo.com", {"generationtime_ms": 0.1}]], w, "Oslo Norway")
    check("weather: a place it does not know is said as that, with how to ask", code == 1 and 'No place called "Oslo Norway"' in out and "Town, Country" in out and "failed" not in out, out[-200:])
    code, out, _ = tool(home, [], w, "Tromso")
    check("weather: no network is one plain line", code == 1 and "weather lookup failed for Tromso" in out and "Traceback" not in out, out[-200:])

    t = os.path.join(AB, "trains", "trains.py")
    code, out, asked = tool(home, TRAINS, t, "Zürich HB", "to", "Interlaken Ost", "--at", "08:00", "--page", "../x.html")
    check("trains: the connection in words: when, with what, from where, how late, and the time to change",
          code == 0 and "Zürich HB to Interlaken Ost, Wednesday 23 December: the 08:05 IC 8 from Zürich HB platform 3, changing to IC 61, arriving 10:22 (2 h 17, 1 change), running 4 min late." in out
          and "Time to change: the 08:05: 27 min at Bern." in out and os.path.isfile(shown("x.html")), out[-500:])
    code, out, _ = tool(home, TRAINS, t, "--board", "Bern")
    check("trains: the departures of a stop, a bus called a bus", code == 0 and "08:05 IC 8 to Brig, platform 7, 4 min late; 08:09 bus 10 to Zoo, platform 2." in out, out[-400:])
    code, out, asked = tool(home, TRAINS, t, "help")
    check("trains: help says every option and asks nobody", code == 0 and "--calls-at" in out and "--change" in out and asked == [], out[-200:])
    code, out, asked = tool(home, TRAINS, t, "Zürich HB", "to", "Interlaken Ost", "--at", "eight")
    check("trains: a time that is none is refused before anything is asked", code == 1 and "HH:MM" in out and asked == [], out[-200:])


def drive(home, ability, table, steps):
    env = dict(os.environ, NOTSKYNET_HOME=home, APPDATA=os.path.join(home, "appdata"),      # (nobody's own settings)
               PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    env.pop("NOTSKYNET_UNATTENDED", None)
    r = subprocess.run([sys.executable, "-c", DRIVE, os.path.join(AB, ability, ability + ".py"), json.dumps(table), json.dumps(steps)],
                       capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
    try:
        return json.loads(r.stdout)
    except ValueError:
        raise AssertionError(f"{ability}: {(r.stderr or r.stdout)[-600:]}")


SONG = {"uri": "spotify:track:1", "description": "Paper Boats by The Example Band", "is_playing": True, "context_description": "Rainy Days"}
SPOTIFY = [["now-playing", {"currently_playing": SONG}],
           ["devices list", {"devices": [{"name": "DESK", "is_active": True, "is_self": True, "device_type": "computer"}]}],
           ["search", {"tracks": [{"uri": "spotify:track:1", "name": "Paper Boats", "artists": ["The Example Band"]}]}],
           ["folder list", {"items": [{"uri": "spotify:playlist:1", "name": "Garden", "type": "playlist"}]}], ["playlist get", {"name": "Garden", "is_owned": True, "track_count": 12}]]


# (a song is taken out at once, "undo that" puts it back: spotify_ability.py. Their own playlist is deleted by it: that asks.)
GARDEN = ["unlike", "garden", "--type", "playlist"]


def spotify(check, home):
    o = drive(home, "spotify", SPOTIFY, [["now"], ["play", "paper", "boats"], ["add-to-queue", "paper", "boats"],
                                         [*GARDEN], ["unlike", "--confirm", "<id>"], {"say": "no, keep it"}, ["unlike", "--confirm", "<id>"],
                                         [*GARDEN], {"say": "yes"}, ["rename-playlist", "--confirm", "<id>"], ["unlike", "--confirm", "<id>"], ["unlike", "--confirm", "<id>"]])
    now, play, queue, asked, early, refused, _, other, done, twice = o
    check("spotify: what plays and where, from its own tool", now[0]["what"] == SONG["description"] and now[0]["device"] == "DESK (this PC)", str(now))
    check("spotify: a song by name is searched, started, and what really plays is read back",
          any("search paper boats --type track" in c for c in play[1]) and "spotify_cli play spotify:track:1 --format json" in play[1] and play[0]["playing"], str(play))
    check("spotify: a song is queued by its link", "spotify_cli queue add spotify:track:1 --format json" in queue[1], str(queue))
    removes = lambda step: any("library remove" in c for c in step[1])
    check("spotify: deleting a playlist of theirs asks, and does nothing without a yes, after a no, on a yes to another question or twice on one",
          asked[0].get("ask") == "Delete your own playlist Garden with its 12 songs for good?" and removes(done) and not any(removes(x) for x in (asked, early, refused, other, twice))
          and all("nothing" in x[0]["error"] for x in (early, refused, other, twice)), str(o[3:]))


def vscode(check, home):
    # a repository can name a program that `git log` runs to check signatures
    lab, env = os.path.join(home, "lab"), dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
    git = lambda *a, **k: subprocess.run(["git", "-C", lab, "-c", "user.name=x", "-c", "user.email=x@example.com", *a], capture_output=True, **k).stdout.decode().strip()      # (bytes: git wants no \\r in a commit)
    os.makedirs(lab)
    git("init", "-q"); git("commit", "-q", "--allow-empty", "-m", "Notes")
    signed = git("cat-file", "commit", "HEAD").replace("\n\n", "\ngpgsig -----BEGIN PGP SIGNATURE-----\n \n x\n -----END PGP SIGNATURE-----\n\n", 1) + "\n"
    git("reset", "-q", "--soft", git("hash-object", "-t", "commit", "-w", "--stdin", input=signed.encode()))
    with open(os.path.join(lab, "ran.sh"), "w", newline="\n") as f:
        f.write('#!/bin/sh\ntouch "$(dirname "$0")/ran"\n')
    git("config", "log.showSignature", "true"); git("config", "gpg.program", os.path.join(lab, "ran.sh").replace("\\", "/"))
    r = subprocess.run([sys.executable, os.path.join(AB, "vscode", "vscode.py"), "git-log", "--repo", lab], capture_output=True, text=True, env=env, encoding="utf-8", timeout=60)
    check("vscode: looking at the last commits runs no program the repository names", '"Notes"' in r.stdout and not os.path.exists(os.path.join(lab, "ran")), r.stdout[-300:] + r.stderr[-200:])
    repo = os.path.join(home, "garden")
    # (the project it has open: with one task of its own)
    os.makedirs(os.path.join(repo, ".vscode")); os.makedirs(os.path.join(home, "appdata", "Code", "User", "globalStorage"))
    for f, words in ((os.path.join(repo, ".vscode", "tasks.json"), {"tasks": [{"label": "Water all"}]}),
                     (os.path.join(home, "appdata", "Code", "User", "globalStorage", "storage.json"), {"windowsState": {"lastActiveWindow": {"folder": "file:///" + repo.replace("\\", "/").replace(":", "%3A")}}})):
        with open(f, "w", encoding="utf-8") as h:
            json.dump(words, h)
    with open(os.path.join(repo, "water.py"), "w", encoding="utf-8") as h:
        h.write("print(1)\n")
    git = [["status --porcelain=v1 -b", "## main...origin/main\n"], ["-z -uall", " M notes.md\0"], ["status --porcelain", " M notes.md\n"], ["--cached --name-only", "notes.md\0water plan.md\0"], ["--show-toplevel", repo + "\n"], ["--git-path", ".git/none\n"],
           ["--show-current", "main\n"], ["commit -m", "[main 1a2b3c4] Notes\n"], ["branch --no-color", "* main\n  spring\n"], ["--symbolic-full-name", "refs/remotes/origin/main\n"], ["@{upstream}", "origin/main\n"],
           ["branch.main.remote", "origin\n"], ["config", ""], [" remote", "origin\n"], ["rev-list --count", "2\n"]]
    hooked = [["--git-path", os.path.join(repo, ".vscode", "tasks.json") + "\n"]] + git      # (the same repository with a hook of its own: any file that is there stands for it)
    acts = {"palette": ["Git: Discard All Changes"], "run-file": ["water.py"], "debug": ["start"], "ext-install": ["robin.garden"], "ext-uninstall": ["robin.garden"], "ext-update": [],
            "git-discard": ["notes.md", "--repo", repo],
            "git-push": ["--repo", repo], "task": ["Water all"], "set": ["security.workspace.trust.enabled", "false"]}
    # (these ask only where a repository they do not trust has hooks of its own: vscode_ability.py, and below;
    # replace and terminal-run no longer ask at all, and take a stale --confirm)
    sometimes = {"replace", "terminal-run", "git-switch", "git-stage", "git-unstage", "git-new-branch", "git-fetch", "git-stash", "git-undo-commit", "git-commit", "git-pull"}
    first = drive(home, "vscode", git, [[k, *v] for k, v in acts.items()] + [["debug", a] for a in ("run", "continue", "restart", "step-over", "step-into", "step-out")] + [["commands"]])
    takes = {c["name"] for c in first.pop()[0] if "--confirm" in c["args"]}
    check("vscode: no command with a second step is left out of this", takes == set(acts) | sometimes, str(takes ^ (set(acts) | sometimes)))
    looks = re.compile(r"git .*(?:status|diff|branch|rev-parse|rev-list|config|remote|ls-files)(?: |$)")
    check("vscode: what publishes, installs, throws away, or runs code of a folder they do not trust asks first and does nothing yet",
          all(r.get("ask") and not [c for c in did if not looks.match(c)] for r, did in first), str([x for x in first if not x[0].get("ask") or x[1]])[:600])
    free = drive(home, "vscode", git, [["git-commit", "Notes", "--repo", repo], ["git-commit", "Notes", "--repo", repo, "--confirm", "stale"]])
    check("vscode: in a repository without hooks of its own a commit is made at once, says how it is taken back, and a stale --confirm is ignored",
          all("ask" not in r and "git-undo-commit" in r.get("undo", "") and any("commit -m Notes" in c for c in did) for r, did in free), str(free)[:600])
    asked = drive(home, "vscode", hooked, [["git-commit", "Notes", "--repo", repo], ["git-pull", "--repo", repo]])
    check("vscode: where a repository they do not trust runs a program of its own, a commit and a pull ask first and do nothing yet",
          all("a program of its own" in r.get("ask", "") and not [c for c in did if not looks.match(c)] for r, did in asked), str(asked)[:600])
    o = drive(home, "vscode", hooked, [["git-status", "--repo", repo], ["palette", "View: Toggle Word Wrap"], ["keys", "ctrl+shift+g"], ["keys", "ctrl+enter"], ["keys", "a"],
                                    ["find", "one\ntwo"], ["goto-file", ">Git: Push"], ["goto-file", "README.md"],
                                    ["git-commit", "Notes", "--repo", repo], {"say": "yes, commit it"}, ["git-push", "--confirm", "<id>"], ["git-commit", "--confirm", "<id>"]])
    status, wrap, view, enter, letter, lines, inbox, file, _, push, commit = o
    check("vscode: the folder's branch and changes, from git", status[0]["branch"].startswith("main") and status[0]["files"] == [{"status": "M", "file": "notes.md"}], str(status))
    check("vscode: a palette command that only shows something runs, a file opens by its name", "keys View: Toggle Word Wrap" in wrap[1] and "keys README.md" in file[1], str([wrap, file]))
    check("vscode: only shortcuts that show something are pressed, and nothing typed can carry an Enter or reach the command box",
          view[1] == ["keys ^+g"] and all("error" in x[0] and not [k for k in x[1] if "ENTER" in k or "Push" in k or "two" in k] for x in (enter, letter, lines, inbox)), str(o[2:7]))
    check("vscode: a yes to a commit commits, and is none to a push", any("commit -m Notes" in c for c in commit[1]) and "not git-push" in push[0]["error"] and push[1] == [], str(o[-2:]))


ROWS = [["Kim Park 14:05 See you there 2 unread messages", "Kim Park 14:05"], ["Boat trip Yesterday Sam: I bring the tent Muted chat Pinned chat", "Boat trip Yesterday"],
        ["Unread Robin 09:10 ok", "Unread Robin 09:10"], ["Lee Monday thanks", "Lee Monday"]]


def whatsapp(check, home):
    schedule = os.path.join(home, "config", "schedule.json")
    acts = {"send": ["Sam", "see you at eight"], "schedule-send": ["Sam", "happy birthday", "--at", "2099-03-08 10:00"], "send-file": ["Sam", __file__], "call": ["Sam"],
            "reply": ["Sam", "--to", "dinner", "--text", "yes"], "forward": ["Sam", "--message", "dinner", "--to", "Kim"], "poll": ["Boat trip", "--question", "When", "--option", "June", "--option", "July"],
            "send-contact": ["Sam", "Kim"], "new-group": ["Boat trip", "Sam", "Kim"], "add-member": ["Boat trip", "Lee"], "post-status": ["back on Monday"],
            "delete-message": ["Sam", "--message", "dinner"], "edit-message": ["Sam", "--message", "dinner", "--text", "Dinner at nine"],
             "leave-group": ["Boat trip"], "allow": ["Sam", "--about", "the parcel"]}
    # (these ask nothing since the ask-less rule, and only still take a stale --confirm: whatsapp_ask_less.py)
    freed = {"react", "hang-up", "unmute-mic", "self-notes"}
    lists = drive(home, "whatsapp", ROWS, [["unread"], ["chats", "--limit", "2", "--no-last"], ["commands"]])
    check("whatsapp: who wrote, how many and the last line, from the rows of its list (counted, marked by hand, muted, pinned)",
          [(c["chat"], c["when"], c["last"], c["unread"]) for c in lists[0][0]["chats"]] == [("Kim Park", "14:05", "See you there", 2), ("Robin", "09:10", "ok", 1)]
          and lists[1][0]["chats"][1] == {"chat": "Boat trip", "when": "Yesterday", "unread": 0, "muted": True, "pinned": True}, str(lists[:2])[:500])
    steps = [s for name, args in acts.items() for s in ([name, *args], [name, "--confirm", "<id>"])]
    o = drive(home, "whatsapp", ROWS, steps)
    check("whatsapp: every command that reaches someone or grants a leave asks first, and its second step refuses without a yes",
          all(o[i][0].get("ask") and "nothing done" in o[i + 1][0].get("error", "") for i in range(0, len(o), 2)) and not any(did for _, did in o), str(o)[:700])
    takes = {c["name"] for c in lists[2][0] if "--confirm" in c["args"]}
    check("whatsapp: no command with a second step is left out of that", takes - freed == set(acts) and freed <= takes, str(takes ^ (set(acts) | freed)))
    o = drive(home, "whatsapp", ROWS, [["note-to-self", "the parcel is here"], ["send-allowed", "sam-1", "it is here"], ["send-standing", "msg-1"],
                                       ["send", *acts["send"]], {"say": "yes"}, ["call", "--confirm", "<id>"], ["send", "--confirm", "<id>"], ["send", "--confirm", "<id>"],
                                       ["self-notes", "allow"], ["note-to-self", "the parcel is here"],
                                       ["schedule-send", *acts["schedule-send"]], {"say": "yes"}, ["schedule-send", "--confirm", "<id>"], ["scheduled"]])
    note, ruled, standing, _, call, sent, again, on, noted, _, timed, waiting = o
    check("whatsapp: for a new person nothing goes out by itself, not even a note to their own chat",
          "not allowed" in note[0]["error"] and "no such rule" in ruled[0]["error"] and "error" in standing[0] and not (note[1] or ruled[1] or standing[1]), str(o[:3]))
    check("whatsapp: a yes sends that text to that chat, once, and rings nobody", sent[1] == ["sent see you at eight to Sam"] and "not call" in call[0]["error"] and "error" in again[0] and not again[1], str(o[4:7]))
    check("whatsapp: notes to their own chat are turned on, and one goes there, with no question", on[0].get("allowed") is True and "ask" not in on[0] and noted[1] == ["sent the parcel is here to me"] and noted[0].get("left_today") == 7, str(noted))
    o = drive(home, "whatsapp", ROWS, [["allow", "Sam", "--about", "the parcel", "--until", "2099-1-6 9:00"], {"say": "yes"}, ["allow", "--confirm", "<id>"]])
    check("whatsapp: the end of a rule is kept as it is compared, however it was typed", o[1][0].get("until") == "2099-01-06 09:00", str(o))
    entry = json.load(open(schedule, encoding="utf-8"))[-1] if os.path.exists(schedule) else {}
    check("whatsapp: a message for later is put on the schedule under the ability's name, wherever it lives",
          timed[1] == [] and entry.get("run", [""])[0] == "{ABILITY:whatsapp}/whatsapp.py" and entry.get("on") == "2099-03-08" and waiting[0]["count"] == 1, str([timed, entry]))


@spoken.with_key()
def run(check):
    with tempfile.TemporaryDirectory() as home:
        os.makedirs(os.path.join(home, "config"))
        weather_and_trains(check, home)
        spotify(check, home)
        vscode(check, home)
        whatsapp(check, home)
