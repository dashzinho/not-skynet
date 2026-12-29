"""26 Dec 2026: the space has a front and a back: "send that to the back" leaves a still picture of a docked app far off
in it, "bring it to the front" gives the real window its place again. Here: what dock.py writes for the space, that a
picture of somebody's app is never one of a private window and never lies on the disk longer than the app is at the
back, and that an app that hangs holds nothing up. No real window is touched: the desktop is made up."""
import contextlib, io, json, os, shutil, sys, tempfile, threading, time, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OLD = [300, 200, 1500, 1000]


def run(check):
    for d in (os.path.dirname(os.path.abspath(__file__)), os.path.join(ROOT, "app", "features", "abilities", "pc")):
        if d not in sys.path:
            sys.path.insert(0, d)
    from docked_apps_belong import STAGE, Desk, Dwm, Win, module
    from PIL import Image
    import pointed  # noqa: F401  (now: it sets up the output, which is a made-up one below)
    D, home = module("dock_at_the_back", "app", "features", "abilities", "pc", "dock.py"), tempfile.mkdtemp(prefix="assistant-depth-")
    pictures = os.path.join(home, "depth")
    check("both ways to ask for a picture's place lead to one file", D.P.data("depth/5.jpg").replace("\\", "/") == D.P.data("depth", "5.jpg").replace("\\", "/"), D.P.data("depth/5.jpg"))
    D.FILE, D.MARKS, D.OFF_STAMP = (os.path.join(home, f) for f in ("docked.json", "marks.json", "docked.off"))
    D.P = type("P", (), {"data": staticmethod(lambda *a: os.path.join(home, *a)), "BRAIN": home})
    D.shell_mark, D.age, D.shortcut.names = lambda h, on: None, lambda pid: 5, set()
    old_undo, noted = sys.modules.get("undo"), []
    sys.modules["undo"] = types.SimpleNamespace(note=lambda kind, what, **k: noted.append((kind, what, k.get("run", [])[1:])))
    old_chromium, surely = sys.modules.get("chromium"), [21]       # (which windows its rule says are open; the rule itself: below)
    sys.modules["chromium"] = types.SimpleNamespace(surely_open=lambda proc, h, title: h in surely or (time.sleep(2) if h == 36 else False))
    late, clock, hold, seen = [0], time.time, threading.Event(), []
    D.time = type("T", (), {"time": staticmethod(lambda: clock() + late[0]), "sleep": staticmethod(lambda s: None), "strftime": staticmethod(time.strftime)})
    had = sys.modules.get("appkit")
    sys.modules["appkit"] = kit = types.ModuleType("appkit")

    def shoot(h):
        seen.append(h)
        w = d.w[h]
        return Image.new("RGB", (w.rc[2] - w.rc[0], w.rc[3] - w.rc[1]), (90, 120, 200))
    kit.window_image = shoot

    class Space(Desk):
        def ShowWindowAsync(s, h, k):
            """Notes what the space could read as the window goes."""
            h = s.n(h); asked.append((h, k, {e["hwnd"]: e for e in json.load(open(D.FILE))}[h].get("back"), pics()))
            if h in s.hung:
                s.hung[h].append(lambda: setattr(s.w[h], "show", 2))
            else:
                s.w[h].show = 2
            return 1

    def desk(*apps):
        nonlocal d
        d = Space(); D.u32, D.dwm = d, Dwm(d)
        D.proc_name = lambda pid: next((w.proc for w in d.w.values() if w.pid == pid), "")
        shutil.rmtree(pictures, ignore_errors=True)
        for f in (D.FILE, D.MARKS):
            if os.path.exists(f):
                os.remove(f)
        with open(os.path.join(home, "canvas.json"), "w") as f:
            json.dump([.2, .02, .98, .98], f)
        for h, name, proc, *more in apps:
            d.add(h, Win(name, proc, OLD, h, **(more[0] if more else {})))
        late[0] = 0; asked.clear(); seen.clear()
        return d

    def say(*a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = D.main(list(a))
        return code, out.getvalue().strip()
    d, asked = None, []
    entry = lambda h: next((e for e in D.entries() if e["hwnd"] == h), {})
    pics = lambda: sorted(os.listdir(pictures)) if os.path.isdir(pictures) else []
    marked = lambda h: {"away", "back", "from"} & set(entry(h))
    song, page, text, sums = (20, "Song", "spotify.exe"), (21, "A page - Google Chrome", "chrome.exe"), (22, "a - Notepad", "notepad.exe"), (23, "Sums", "excel.exe")
    try:
        # ---- there and back ----
        desk((*song, {"frame": 7}), page); say("put", "spotify", "chrome"); lay = D.seen_rect(20); d.front = 21
        code, line = say("back", "spotify"); e = entry(20)
        check("sent to the back: minimised, still docked, and one sentence says so", (code, line) == (0, "Spotify is at the back.") and d.w[20].show == 2 and e.get("away") is True and [x["name"] for x in D.load()] == ["Spotify", "Chrome"], line)
        check("...without giving another window the keyboard", asked[0][1] == 7 and d.front == 21, str(asked))
        check("...its state and picture were there before the window went", asked[0][2] == e["back"] and asked[0][3] == ["20.jpg"] and abs(e["back"] - clock()) < 5, str(asked))
        sx0, sy0, sx1, sy1 = d.w[STAGE].rc
        check("...and where it lay, in parts of the screen", all(abs(p - q) < .001 for p, q in zip(e["from"], [(lay[0] - sx0) / (sx1 - sx0), (lay[1] - sy0) / (sy1 - sy0), (lay[2] - sx0) / (sx1 - sx0), (lay[3] - sy0) / (sy1 - sy0)])), str(e["from"]))
        check("the other takes the room", D.rect(21) == list(D.canvas()), str(D.rect(21)))
        check("it is on no list of what one sees, and the list says where it is", [x["name"] for x in D.docked_now()] == ["Chrome"] and say("list")[1] == "On my screen: Chrome. At the back: Spotify.", say("list")[1])
        late[0] = 30; say("raise"); say("fit"); D.tend({})
        check("nothing calls it back by itself, and its picture stays", d.w[20].show == 2 and marked(20) == {"away", "back", "from"} and pics() == ["20.jpg"], str(pics()))
        code, line = say("front")
        check("to the front: the real window in its place, the other beside it, state and picture gone", (code, line) == (0, "Spotify is at the front.") and d.w[20].show == 1 and D.seen_rect(20) == lay and D.on_stage(21) and not marked(20) and not pics(), line + str(D.seen_rect(20)))
        d.top(20); code, line = say("back")
        check("no name: the one they see on top", line == "Spotify is at the back." and not marked(21), line)
        late[0] = 31; say("back"); late[0] = 32
        check("...and to the front the one sent back last", say("front")[1] == "Chrome is at the front." and marked(20) and pics() == ["20.jpg"], str(pics()))
        check("what is not docked, or nothing there: said, with 1", say("back", "excel")[0] == 1 and say("front", "chrome")[0] == 0 and say("front")[0] == 0 and say("front") == (1, "Nothing of yours is at the back."), "")

        # ---- every other way it leaves the back ----
        for how in ("by hand", "put", "only", "off", "close", "gone"):
            desk(song, page); say("put", "spotify", "chrome"); say("back", "spotify"); late[0] = 5; there = pics()
            if how == "by hand":
                d.w[20].show = 1; due = D.tend({})
            elif how == "gone":
                d.PostMessageW(20, 0x10, 0, 0); D.tend({}); due = True
            else:
                due = say(how, "spotify")[0] == 0
            on = 20 in d.w and D.on_stage(20)
            check(f"{how}: state and picture go", there == ["20.jpg"] and due and not marked(20) and not pics() and on == (how in ("by hand", "put", "only")), str((entry(20), pics(), on)))
        desk(song); say("put", "spotify"); os.makedirs(pictures); open(os.path.join(pictures, "77.jpg"), "w").close(); open(os.path.join(pictures, "20.jpg.tmp"), "w").close(); say("list")
        check("what a killed run left is swept by the next one", pics() == [], str(pics()))

        # ---- the picture ----
        desk(song); d.w[STAGE].rc = [-1920, 0, 0, 1080]; say("put", "spotify"); say("back")
        with Image.open(os.path.join(pictures, "20.jpg")) as im:
            check("the picture is a small JPEG of what one sees of the window", im.format == "JPEG" and im.width == 960 and abs(im.width / im.height - 1497 / 1037) < .02, str(im.size))
        for h, title, proc, name in ((30, "A bank - Google Chrome (Incognito)", "chrome.exe", "chrome"), (31, "Everything", "keepass.exe", "keepass"), (32, "Bitwarden", D.STORE, "bitwarden"), (33, "Notes", "", "notes")):
            desk((h, title, proc)); put = say("put", name); code, line = say("back", name)
            check(f"no picture of a private window, a password manager or an unknown program ({title}); it goes to the back all the same", put[0] == code == 0 and marked(h) and not seen and not pics(), str(put) + line + str(seen))
        # (26 Dec 2026: Chrome says nothing of it in its title, and other browsers say it in the person's language)
        for h, title, proc, name, cls in ((34, "A page - Google Chrome", "chrome.exe", "chrome", ""), (35, "Eine Seite - Privater Modus", "firefox.exe", "firefox", ""), (36, "A page - Google Chrome", "chrome.exe", "chrome", ""), (37, "Une page", "otherfox.exe", "otherfox", "MozillaWindowClass"), (38, "A page - Opera", "opera.exe", "opera", "")):
            desk((h, title, proc)); d.w[h].cls = cls or d.w[h].cls; say("put", name); t = clock(); code, line = say("back", name)
            check(f"no picture of a browser that is not surely open, nor a wait for it ({proc}, {h})", code == 0 and marked(h) and not seen and not pics() and clock() - t < 1.5, line + str(seen))
        kit.window_image = lambda h: None; desk(song); say("put", "spotify")
        check("no picture when Windows gives none", say("back")[0] == 0 and marked(20) and not pics(), "")
        kit.window_image = lambda h: hold.wait(20) and None; desk(song); say("put", "spotify"); t = clock(); code, line = say("back")
        check("one that hangs while its picture is taken is not waited for", clock() - t < 3 and code == 0 and d.w[20].show == 2 and marked(20) and not pics(), f"{clock() - t:.1f} s")
        hold.set(); kit.window_image = shoot
        desk(song, page); say("put", "spotify", "chrome"); d.hung[20] = []; code, line = say("back", "spotify"); late[0] = 30; D.tend({}); say("fit")
        check("one that hangs is asked and not waited for, that is said, and it is not pulled forward meanwhile", code == 0 and "does not answer" in line and marked(20) and not seen, line)
        d.wake(20); D.tend({})
        check("...and goes when it wakes", d.w[20].show == 2 and marked(20), "")

        # ---- more than there is room for ----
        desk(song, page, text, sums); say("put", "spotify", "chrome", "notepad"); say("back", "spotify"); code, line = say("put", "excel")
        check("at the back it takes no room: three more fit at the front", code == 0 and len(D.load()) == 4 and len(D.docked_now()) == 3 and marked(20), line)
        code, line = say("front", "spotify"); far = [x["name"] for x in D.load() if x.get("back")]
        check("no room for a fourth: the oldest goes to the back for it, stays docked, and that is said", code == 0 and len(far) == 1 and "Spotify is at the front." in line and f"so {far[0]} went to the back" in line and len(D.docked_now()) == 3, line)
        h = next(x["hwnd"] for x in D.load() if x.get("back")); late[0] = 5; d.w[h].show = 1; d.top(h); D.tend({}); say("fit")
        check("...also when they call one up themselves: that one stays", D.on_stage(h) and not marked(h) and len(D.docked_now()) == 3 and len(D.load()) == 4, str([x["name"] for x in D.docked_now()]))
        code, line = say("back", "all")
        check("all to the back", code == 0 and not D.docked_now() and len(pics()) == 4 and line.endswith("are at the back."), line)
        code, line = say("front", "all")
        check("all to the front: three, and which had no room", code == 0 and len(D.docked_now()) == 3 and len(pics()) == 1 and "There isn't room for" in line, line)
        code, line = say("front", "all")
        check("...and nobody at the front makes room for all", code == 1 and len(D.docked_now()) == 3 and "There isn't room for" in line, line)
        code, line = say("off")
        check("undock everything: also what is at the back", code == 0 and D.entries() == [] and not pics() and all(d.w[h].rc == OLD for h in (20, 21, 22, 23)), line)
        desk((*song, {"least": 900}), (*page, {"least": 900})); say("put", "spotify"); say("back"); say("put", "chrome"); code, line = say("front", "spotify")
        check("too wide to stand side by side: the other goes to the back, it is not undocked", code == 0 and marked(21) and D.on_stage(20) and "Chrome went to the back" in line, line)
        line = say("front", "all")[1]
        check("...but not for all: who is at the front stays", D.on_stage(20) and marked(21) and line == "There isn't room for Chrome as well.", line)
        late[0] = 5; d.w[21].show = 1; d.top(21); d.front = 21; due = D.tend({}); say("fit")
        check("...and one they call up themselves is not laid under the other", due and D.docked_now()[0]["hwnd"] == 21 and D.on_top(entry(21)), str(D.docked_now()))
        desk(song, page, text, sums); say("put", "spotify", "chrome", "notepad"); d.w[20].show = 2; D.tend({}); say("back", "chrome"); say("put", "excel"); say("front", "chrome")
        late[0] = 5; d.w[20].show = 1; d.top(20); D.tend({}); say("fit")
        check("one they had minimised and call up beside three stays too", D.on_stage(20) and not marked(20) and len(D.docked_now()) == 3 and len(D.load()) == 4, str([x["name"] for x in D.docked_now()]))

        # ---- undo, the other way in one go, and a window by its number ----
        desk(song, page, text, sums); say("put", "spotify", "chrome", "notepad"); noted.clear(); say("back", "spotify"); say("back", "spotify"); say("put", "excel"); noted[1:] = []; say("front", "spotify")
        gone = next(x["hwnd"] for x in D.load() if x.get("back"))
        check("each is noted for undo with its way back, and what made room comes back with it", [x[2] for x in noted if x[0] == "command"] == [["front", "#20"], ["front", f"#{gone}", "--back", "#20"]], str(noted))
        say(*noted[-1][2])
        check("...and that does it", marked(20) and not marked(gone) and len(D.docked_now()) == 3, str([x["name"] for x in D.docked_now()]))
        desk(song, page); say("put", "spotify", "chrome"); say("back", "spotify"); code, line = say("front", "spotify", "--back", "chrome")
        check("the two change places", code == 0 and marked(21) and not marked(20) and line == "Chrome is at the back.\nSpotify is at the front.", line)
        desk(song, page); say("put", "spotify"); code, line = say("put", "chrome", "--back")
        check("this one to the back, another one docked", code == 0 and marked(20) and D.on_stage(21) and line == "Spotify is at the back.\nChrome is on my screen.", line)

        # ---- found by trying to break it ----
        desk(song, page); say("put", "spotify", "chrome"); say("back", "spotify"); real = D.start, D.subprocess
        D.start, D.subprocess = lambda app: True, types.SimpleNamespace(Popen=lambda *a, **k: None, DEVNULL=None, SubprocessError=OSError)
        line = say("put", "excel")[1]; D.start, D.subprocess = real
        check("while another app opens, the one at the back is not said to be on the screen", line.startswith("Chrome is on my screen. Opening Excel"), line)
        desk(song, page); say("put", "spotify", "chrome"); d.ShowWindowAsync = lambda h, k: 1; nap = D.time.sleep
        D.time.sleep = staticmethod(lambda s: late.__setitem__(0, late[0] + .05)); line = say("back", "spotify")[1]; D.time.sleep = nap
        late[0] += 3; due = D.tend({}); say("fit"); held = marked(20) == {"away", "back", "from"} and pics() == ["20.jpg"]; d.w[20].show = 2; D.tend({}); d.w[20].show = 1; again = D.tend({})
        check("busy for some seconds, not hanging yet for Windows: it still goes; called up right after, that is seen at once", held and not due and "does not answer" in line and again and not marked(20), line + str(entry(20)))
        desk((30, "A long page " * 40 + "- Google Chrome (Incognito)", "chrome.exe")); say("put", "chrome"); say("back")
        check("no picture of a private window with a very long title", marked(30) and not seen and not pics(), str(pics()))
        desk(song); say("put", "spotify"); say("back")
        with open(os.path.join(pictures, "20.jpg"), "rb"):
            say("off")
        D.tend({})
        check("a picture that was being read as its app left goes with the next look", D.entries() == [] and not pics(), str(pics()))
        desk(song, page, text); say("put", "spotify", "chrome", "notepad")
        with contextlib.redirect_stdout(io.StringIO()):
            ts = [threading.Thread(target=D.main, args=(list(a),)) for a in (("back", "spotify"), ("list",), ("back", "chrome"), ("fit",), ("back", "notepad"))]
            [t.start() for t in ts]; [t.join() for t in ts]
        check("several runs at once: none loses what another wrote", all(marked(h) == {"away", "back", "from"} for h in (20, 21, 22)) and len(pics()) == 3, str(D.entries()))
        desk(song, page); say("put", "spotify", "chrome"); late[0] = 5; D.tend({}); say("back", "spotify"); d.w[STAGE].rc = [0, 0, 2560, 1440]; late[0] = 10; D.tend({}); say("fit")
        d.w[20].show = 1; due = D.tend({}); say("fit")
        check("the screen went to another monitor meanwhile: it comes back on that one, and its old place is not forgotten", due and D.on_stage(20) and entry(20)["was"]["rc"] == OLD and not marked(20), str(entry(20)))
        d.w[STAGE].visible = False
        check("no screen, no space", say("back")[0] == say("front")[0] == 1, "")
    finally:
        hold.set(); sys.modules.pop("appkit", None); sys.modules.pop("undo", None); sys.modules.pop("chromium", None)
        sys.modules.update({k: v for k, v in (("undo", old_undo), ("chromium", old_chromium)) if v})
        if had:
            sys.modules["appkit"] = had
        shutil.rmtree(home, ignore_errors=True)
