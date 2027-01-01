"""Following a match took a long command line and a tool of one's own; now an ability can bring kinds of watch, one of them
is a football match, and `watch.py new` begins another. A look that failed is never told, nor makes the old line news again,
two changes in a row are both told, and no argument becomes a command. No network: teams and answers are made up."""
import contextlib, importlib.util, io, json, os, shutil, sys, time
import notskynet_paths as P

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load(name, *path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, *path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def said(f, *a):
    """(exit code, what it printed)"""
    b = io.StringIO()
    b.reconfigure = lambda **k: None
    with contextlib.redirect_stdout(b):
        code = f(*a)
    return code, b.getvalue().strip()


def run(check):
    W, M = load("watch_kinds", "app", "features", "presence", "watch.py"), load("match_tool", "app", "features", "abilities", "match", "match.py")
    T = load("temperature_tool", "app", "features", "abilities", "weather", "temperature.py")
    keep, now = P.fetch, [12.0]
    P.fetch = lambda u, **k: {"results": [{"name": "Bergen", "latitude": 60.4, "longitude": 5.3}]} if "geocoding" in u else {"current": {"temperature_2m": now[0]}}
    try:
        warm = T.look(["Bergen", "below", "5"]); now[0] = 4.2; cold = T.look(["Bergen", "below", "5"])
        try:
            wrong = T.look(["Bergen", "5"])
        except ValueError as e:
            wrong = str(e)
    finally:
        P.fetch = keep
    check("\"tell me when it gets below five degrees\" is a kind of watch: nothing until it is so, then one line", warm == "" and cold == "It's below 5 degrees in Bergen now." and "it takes" in wrong and "temperature" in W.kinds(), str([warm, cold, wrong, sorted(W.kinds())]))
    own = P.data("abilities")
    made = [os.path.join(own, d) for d in ("ferry", "broken", "odd", "bakery")]
    fetch, run_cmd, allowed = P.fetch, W.run_cmd, W.allowed
    os.environ["PYTHONPATH"] = os.pathsep.join(x for x in (P.SETUP, P.APPS, os.environ.get("PYTHONPATH")) if x)
    try:
        W.save([])
        match(check, W, M)
        W.run_cmd, W.allowed, P.fetch = run_cmd, allowed, fetch
        W.save([])
        kinds(check, W, own)
    finally:
        P.fetch = fetch
        for d in made:
            shutil.rmtree(d, ignore_errors=True)
        shutil.rmtree(P.data("match"), ignore_errors=True)
        W.save([])


def tick(W):
    W.save([{**w, "last": 0} for w in W.load()])
    return [json.loads(x) for x in said(W.tick)[1].splitlines() if x.strip()]


def match(check, W, M):
    feed = {"state": "pre", "h": 0, "a": 0, "at": time.time() + 300, "status": "", "down": None, "asked": 0, "won": None}

    def answer(url, **k):
        feed["asked"] += 1
        if feed["down"]:
            if feed["down"] == "gone":
                return {"events": []}
            if feed["down"] == "junk":
                return ["<html>"]
            raise OSError("offline")
        day = time.strftime("%Y%m%d", time.localtime(feed["at"]))
        side = lambda n, who, i: {"homeAway": who, "team": {"displayName": n}, "score": str(feed["ha"[i]]), "winner": feed["won"] == i}
        return {"events": [] if day not in url else [{"bad": 1}, {"date": time.strftime("%Y-%m-%dT%H:%MZ", time.gmtime(feed["at"])), "status": {"type": {"state": feed["state"], "shortDetail": feed["status"]}},
                "competitions": [{"competitors": [side("Harbour Town", "home", 0), side("Atlético Mill & Bridge", "away", 1)]}]}]}
    P.fetch = answer
    W.allowed = lambda c: (True, "")

    def tool(cmd):                                           # the watch's command line, run in this process
        import shlex
        code, out = said(M.main, shlex.split(cmd)[2:])
        return code, out
    W.run_cmd = tool

    def fresh(**f):
        shutil.rmtree(P.data("match"), ignore_errors=True); W.save([]); feed.update({"state": "pre", "h": 0, "a": 0, "at": time.time() + 300, "status": "", "down": None, "won": None, **f})
    add = lambda *a: said(W.add, ["the match", "match", *a])
    says = lambda: [x.get("say") or x for x in tick(W)]
    TEAMS = ("tst.1", "Harbour", "Atletico Mill & Bridge")

    fresh(); code, out = add(*TEAMS); w = (W.load() or [{}])[0]
    check("a match is watched with its league and its two teams: repeated, each line said, until full time",
          code == 0 and "full time" in out and w.get("kind") == "command" and w["args"][1] == "changes" and w["repeat"] and w["done"] == "full time" and w["say"] == "{out}" and w["every"] == 30, out + str(w))
    check("...and listed in words, not as a command line", "match tst.1 Harbour" in said(W.main, ["list"])[1], said(W.main, ["list"])[1])
    heard = [says()]
    for change in ({"state": "in"}, {}, {"h": 1}, {"h": 1, "a": 1}, {"h": 3}, {}):
        feed.update(change); heard.append(says())
    check("kick-off, then every goal, also in looks right after one another; two goals between looks are one line with the latest score",
          heard == [[], ["Kick-off: Harbour against Atletico Mill & Bridge."], [], ["Goal for Harbour: Harbour 1, Atletico Mill & Bridge 0."], ["Goal for Atletico Mill & Bridge: Harbour 1, Atletico Mill & Bridge 1."],
                    ["Goals for Harbour: Harbour 3, Atletico Mill & Bridge 1."], []], str(heard))
    down = []
    for d in ("offline", "gone", "junk", "offline"):
        feed["down"] = d; down += says()
    feed["down"] = None
    check("a feed that is down, empty or unreadable is not news, and neither is the first good look after it", down + says() == [] and len(W.load()) == 1, str(down))
    feed["h"] = 2; one = says(); feed["h"] = 3; back = says(); feed["h"] = 2; two = [says(), says()]
    check("a score that goes down is told only when it is read twice running", one == [] and back == [] and two == [[], ["Score corrected: Harbour 2, Atletico Mill & Bridge 1."]], str((one, back, two)))
    feed.update(down="offline"); says(); feed.update(down=None, state="post", a=2, status="FT-Pens", won=1); end = says()
    check("the source was down until the end: the end is told once, with who won on penalties, and the watch is over",
          end == ["Full time: Harbour 2, Atletico Mill & Bridge 2. Atletico Mill & Bridge won on penalties."] and W.load() == [], str(end))
    n = feed["asked"]; code, out = add(*TEAMS)
    check("a match that is over already is not watched, and the score is in the answer", code == 1 and "over already" in out and "Harbour 2" in out and W.load() == [] and feed["asked"] == n, out)

    fresh(state="post", h=1, status="FT"); code, out = add(*TEAMS)
    check("...also when nobody watched it", code == 1 and "Full time: Harbour 1" in out and W.load() == [], out)
    fresh(state="in", h=1); add("tst.1", "Mill & Bridge", "Harbour"); feed["a"] = 1; got = says()
    check("the sides may be named the other way round, and the match may be under way", got == ["Goal for Mill & Bridge: Mill & Bridge 1, Harbour 1."], str(got))
    fresh(at=time.time() + 7000); add(*TEAMS); n = feed["asked"]; says(); says()
    check("nothing is fetched while the kick-off is far off", feed["asked"] == n, "")
    fresh(); add(*TEAMS); feed.update(state="post", status="Postponed"); got = says()
    check("a match that is called off ends the watch too", got == ["Harbour against Atletico Mill & Bridge: postponed, so no full time."] and W.load() == [], str(got))
    fresh(); no = [add("tst.1", "Harbour", "Nobody"), add("tst.1", "Harbour"), add("tst.1", "Harbour", "Mill", "tomorrow")]
    feed["down"] = "offline"; no.append(add(*TEAMS)); feed.update(down=None, at=time.time() + 5 * 86400)
    no.append(add(*TEAMS, time.strftime("%Y%m%d", time.localtime(feed["at"]))))
    check("a match that is not there, cannot be read or is days off is not watched, with the reason",
          [c for c, _ in no] == [1] * 5 and "only Harbour Town v" in no[0][1] and "LEAGUE HOME AWAY" in no[1][1] and "LEAGUE" in no[2][1] and "could not be read" in no[3][1] and "too far off" in no[4][1] and W.load() == [], str(no))
    # over midnight: the day it was found on is kept
    fresh(state="in"); add(*TEAMS); real = M.dt
    class Later(real.date):
        today = classmethod(lambda c: real.date.fromtimestamp(time.time() + 3 * 86400))
    M.dt = type("dt", (), {"date": Later, "timedelta": real.timedelta, "datetime": real.datetime}); feed["h"] = 1; got = says(); M.dt = real
    check("it is followed past midnight", got == ["Goal for Harbour: Harbour 1, Atletico Mill & Bridge 0."], str(got))


def kinds(check, W, own):
    code, out = said(W.main, ["new", "ferry"])
    folder = os.path.join(own, "ferry"); about, tool = os.path.join(folder, "ability.json"), os.path.join(folder, "ferry-look.py")
    check("a new kind is begun in one step, in their own folder, and says what to fill in", code == 0 and os.path.isfile(tool) and "look()" in out and "usage" in out, out)
    from importlib import import_module
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "run"))
    faults = import_module("instancecheck").check_ability(folder)
    check("...and is a whole ability", faults == [], str(faults))
    code, out = said(W.main, ["add", "the ferry", "ferry", "north"])
    check("...that is not watched before it is filled in", code == 1 and "not written yet" in out and W.load() == [], out)
    before = open(tool, encoding="utf-8").read()
    again = [said(W.main, ["new", k])[0] for k in ("ferry", "match", "weather", "download", "../x", "Two words", "")]
    os.remove(about); again.append(said(W.main, ["new", "ferry"])[0])
    check("it never writes over what is there, nor over a shipped ability or kind", again == [1] * 8 and open(tool, encoding="utf-8").read() == before and not os.path.exists(about), str(again))

    # filled in: it reads a file, and lists its arguments
    feed = os.path.join(folder, "feed.txt").replace("\\", "/")
    put = lambda s: open(feed, "w", encoding="utf-8").write(s)
    at = before.index("    raise "); stop = before.index("\n\nif __name__")
    open(tool, "w", encoding="utf-8").write(before[:at] + f'    said = open("{feed}", encoding="utf-8").read()\n    if said == "down":\n        raise OSError("no answer")\n    return said and f"{{len(args)}} {{\'/\'.join(args)}}: {{said}}"\n' + before[stop:])
    declare = lambda d, **m: (os.makedirs(os.path.join(own, d), exist_ok=True), open(os.path.join(own, d, "ability.json"), "w", encoding="utf-8").write(m.get("raw") or json.dumps({"name": d, **m})))
    good = {"kind": "ferry", "usage": "PIER", "run": ["ferry-look.py"], "done": "moored", "every": 60, "what": "where the ferry is"}
    declare("ferry", watches=[good])
    # beside it: a file that is no JSON, and declarations that make no sense or take a name that is taken
    declare("broken", raw='{"name": "broken", "watches": [')
    declare("odd", watches=[None, 3, {"kind": ["x"], "run": ["a.py"]}, {"kind": "no-tool", "run": ["gone.py"]}, {"kind": "no-run"}, {**good, "kind": "command", "run": ["odd.py"]}, {**good, "kind": "match", "run": ["odd.py"]}])
    declare("bakery", watches="bread")
    open(os.path.join(own, "odd", "odd.py"), "w").write("print('odd')\n")
    k = W.kinds()
    check("a broken ability is passed over; a kind of their own wins over a shipped one, a built-in kind stays", set(k) == {"match", "ferry", "temperature"} and k["match"]["ability"] == "odd", str(k))
    text = said(W.main, [])[1]
    check("with no arguments the kinds abilities bring are listed after the others", text.index("command \"CMD\"") < text.index("ferry PIER") and "where the ferry is" in text, text[-500:])

    put(""); code, out = said(W.main, ["add", "the ferry", "ferry", "north", "--say", "Ferry: {out}"])
    check("nothing to say yet is a fine beginning", code == 0 and len(W.load()) == 1 and "until" in out, out)
    heard = []
    for s in ("", "sailing", "down", "", "sailing", "late", "moored", "x"):
        put(s); heard.append([x["say"] for x in tick(W)])
    check("the first line is told, a look that failed or printed nothing is not, nor the same line after it; it ends at its last word",
          heard == [[], ["Ferry: 1 north: sailing"], [], [], [], ["Ferry: 1 north: late"], ["Ferry: 1 north: moored"], []] and W.load() == [], str(heard))

    # an argument stays one argument, whatever is in it
    mark = os.path.join(folder, "mark.txt").replace("\\", "/")
    put("sailing"); harmless = ["Queen's & Co", f"a & echo x > {mark}", "a | b", "a; b", "(c) <d>", "^e!", "Zürich"]
    code, out = said(W.main, ["add", "the ferry", "ferry", *harmless]); w = (W.load() or [{}])[0]
    check("signs of the command line inside an argument are only text", code == 0 and w["memo"]["out"] == f"{len(harmless)} {'/'.join(harmless)}: sailing" and not os.path.exists(mark), out + str(w))
    W.save([])
    bad = [f'x" & echo x > {mark} & "', "$(echo x)", "`echo x`", "%PATH%", "a\nb", "a\\"]
    got = [said(W.main, ["add", "the ferry", "ferry", b]) for b in bad]
    check("...and one that would still mean something there is refused", all(c == 1 and "Write it without" in o for c, o in got) and W.load() == [] and not os.path.exists(mark), str(got))
    # what a tool may do is still read by the guard
    open(tool, "w", encoding="utf-8").write("import shutil, os\nshutil.rmtree(os.path.expanduser('~/Documents/made-up'))\n")
    W.run_cmd = lambda c: (0, "never run")                   # (whatever the guard says here, it is not run)
    code, out = said(W.main, ["add", "the ferry", "ferry", "x"])
    check("a tool that does more than read is not watched", code == 1 and "may only read" in out and W.load() == [], out)
    spaced = os.path.join(folder, "a folder"); os.makedirs(spaced); shutil.copy(tool, spaced)
    line = W.quoted([P.fwd(sys.executable), P.fwd(os.path.join(spaced, "ferry-look.py")), "x"])
    check("...also when there is a space in its path", W.allowed(line)[0] is False, line)
