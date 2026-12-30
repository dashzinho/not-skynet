"""25 Dec 2026: Chrome and Edge got one shared way of being driven (app/features/abilities/apps/chromium.py), and a fresh check of it
found that a test round could reach the person's real browser: only some commands looked whether it was a test.

Now every way to a browser goes through one guard: in a test, or a check of the ability, nothing is touched but a
browser on a test profile below the temp folder. And what a person says as an address never reaches the browser's
command line as a flag, a script or a hidden character, and a file of a profile or with keys is not read out.

25 Dec 2026, later: the everyday commands that were missing (the tab beside this one, a tab by its number, moving a tab, a
split view, the bookmarks bar, closing the window, quitting, home, hard reload, stop, the place before in find, bookmarking
all tabs, help and what is new, the address bar, the tab that makes sound, a page at a sentence, the address onto the
clipboard, searching one site). Checked here on stand-ins: none asks but quit, which asks once; none acts when nobody is at
the PC or when the other browser is the one in front; in a test none reaches a browser or the clipboard.

26 Dec 2026, their order to ask less: closing one tab asks nothing any more and says that `reopen` brings it back. A pinned
tab and the other tabs of a window (--others) keep the one question."""
import importlib.util, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def everyday(C, K, check, refused):
    """The everyday commands, on a stand-in for the browser: tabs, a window and keys that exist only here."""
    # what is worked out without a browser
    check("a page at a sentence: a text fragment behind the address", C._at("https://example.com/a", "the end - of it") == "https://example.com/a#:~:text=the%20end%20%2D%20of%20it", C._at("https://example.com/a", "the end - of it"))
    check("a long sentence: where it begins and where it ends", C._at("https://a.nl/x#top", "one two three four five six seven eight nine ten eleven twelve") == "https://a.nl/x#top:~:text=one%20two%20three%20four,nine%20ten%20eleven%20twelve", "")
    check("a site's own search address", C._site_search("YouTube", "bread recipe") == ("https://www.youtube.com/results?search_query=bread+recipe", "youtube.com"), str(C._site_search("YouTube", "bread recipe")))
    check("the same search on their own edition of a site", C._site_search("nl.wikipedia.org", "Porto")[0] == "https://nl.wikipedia.org/w/index.php?search=Porto" and C._site_search("amazon.de", "tea")[0] == "https://www.amazon.de/s?k=tea", "")
    check("a site that is not known gets no made-up search address", C._site_search("example.org", "x") == (None, "example.org"), "")
    check("a tab says itself that it plays sound", C._sounds("Song - YouTube - Audio playing - Memory usage - 80 MB") == ("playing", "Audio playing") and C._sounds("Talk - Audio muted")[0] == "muted" and C._sounds("News - The Audio Journal of a very long name that is no state at all") is None and C._sounds("Audio") is None, "")

    with tempfile.TemporaryDirectory() as d:
        b, app, cli = C.commands("chrome", os.path.join(d, "chrome.py"), ["page", "tabs", "tab", "close-tab", "step", "find", "bookmark", "bookmarks-bar", "close-window", "quit", "browse", "go", "show", "app-forget"])
        new = ["bookmarks-bar", "close-window", "quit"]
        check("the new commands are there, for both browsers through the one file", all(n in cli.cmds for n in new) and "hard-reload" in str(cli.cmds["step"]["args"]) and "tab-search" in str(cli.cmds["show"]["args"]), "")

        def go(*argv):
            a = cli.parser().parse_args(list(argv))
            try:
                return cli.cmds[argv[0]]["fn"](a)
            except K.AppError as e:
                return {"error": str(e)}
        acting = [("tab", "next"), ("tab", "3"), ("tab", "move", "left"), ("tab", "split"), ("step", "home"), ("step", "stop"), ("step", "hard-reload"), ("bookmark", "--all"), ("bookmarks-bar", "show"),
                  ("close-window",), ("show", "tab-search"), ("show", "task-manager"), ("show", "caret"), ("show", "address-bar"), ("show", "link-to-text"), ("page", "--copy")]
        os.environ["NOTSKYNET_APP_TEST"] = "1"
        closing = [("close-tab", "Three"), ("close-tab", "--this"), ("close-tab", "--others"), ("close-tab", "Three", "--confirm", "abc12345")]
        left = [c for c in [*acting, *closing, ("quit",), ("tabs", "--sound"), ("find", "x", "--previous"), ("browse", "example.com", "--at", "x"), ("go", "x", "--site", "youtube"), ("show", "help"), ("show", "captions")]
                if "never touches their browser" not in go(*c).get("error", "")]
        check("in a test without a test profile none of them reaches a browser", not left, str(left))
        os.environ["NOTSKYNET_UNATTENDED"] = "1"
        left = [c for c in [*acting, *closing] if "nobody is at the PC" not in go(*c).get("error", "")]
        check("nobody at the PC: every one that acts refuses, closing a tab too, in one sentence", not left, str(left))
        os.environ.pop("NOTSKYNET_UNATTENDED", None)

        # a stand-in browser: one window with three tabs; the keys it is given change it as the real one does
        class El:
            def __init__(s, tab): s.tab = tab
            CurrentHasKeyboardFocus = True

        class Tab:
            def __init__(s, name, rid): s.name, s.rid, s.element, s.control_type, s.class_name = name, rid, El(s), "TabItem", "Tab"

            def children(s):                                       # (its close button; a pinned tab has none)
                x = Tab("Close", "x" + s.rid); x.control_type, x.element.shuts = "Button", s
                return [] if "Pinned" in s.name else [x]

        class Shut:
            def __init__(s, tab): s.tab = tab

            def Invoke(s):
                i = st["tabs"].index(s.tab)
                st["tabs"].remove(s.tab); st["on"] = min(st["on"] - (i < st["on"]), len(st["tabs"]) - 1)
        st = {"tabs": [Tab("One", "1"), Tab("Two", "2"), Tab("Three - Audio playing", "3")], "on": 1, "keys": [], "bar": False, "split": False, "wins": {11: "Two - Google Chrome"}, "closed": [], "clip": [], "posted": [], "front": b}

        class Sel:
            def __init__(s, tab): s.tab = tab
            CurrentIsSelected = property(lambda s: st["tabs"].index(s.tab) == st["on"])

        def press(h, keys, more=False):
            st["keys"].append(keys)
            i = st["on"]
            if keys in ("^+{PGUP}", "^+{PGDN}"):
                j = i + (-1 if keys == "^+{PGUP}" else 1)
                st["tabs"][i], st["tabs"][j] = st["tabs"][j], st["tabs"][i]; st["on"] = j
            elif keys == "^+b":
                st["bar"] = not st["bar"]
            elif keys == "+%n":
                st["split"] = True
            elif keys == "^w":
                st["tabs"].pop(i); st["on"] = 0
        keep = {n: getattr(C, n) for n in ("_of", "_dialogs", "_key", "_close", "_rid", "_to_clipboard", "_foreground")}
        keep_pattern = K.pattern
        try:
            K.pattern = lambda el, name: Sel(el.tab) if name == "selectionitem" and isinstance(el, El) else Shut(el.shuts) if name == "invoke" and hasattr(el, "shuts") else None
            b.ids = lambda h: {t.rid for t in st["tabs"]}
            b.site = lambda h, n: ""
            C._rid = lambda n: n.rid
            C._dialogs = lambda h: set()
            C._foreground = lambda: 11
            C._key = lambda h, vk, scan: st["posted"].append(vk)
            C._close = lambda h: (st["closed"].append(h), st["wins"].pop(h, None))
            C._to_clipboard = st["clip"].append
            C._of = lambda h, *classes: True if "BookmarkBarView" in classes and st["bar"] or "MultiContentsResizeArea" in classes and st["split"] else None
            b.windows = lambda pids=None: list(st["wins"].items())
            b.procs = lambda: {}
            b.sort = lambda h, t: "open"
            b.current = lambda: st["front"]
            b.tab_items = lambda h: list(st["tabs"])
            b.go_to = lambda h, n: st.__setitem__("on", st["tabs"].index(n)) or True
            b.front = lambda h: ""
            b.press_keys = press
            b.here = lambda: (11, "Two - Google Chrome", "https://example.com/two")
            names = lambda: [t.name for t in st["tabs"]]

            got = [go("tab", w).get("tab") for w in ("next", "next", "previous", "first", "last", "2")]
            check("the tab beside this one, the first, the last, a tab by its number", got == ["Three", "One", "Three", "One", "Three", "Two"] and not st["keys"], str(got))
            check("a number past the last tab is said, not guessed", "has 3 tabs" in go("tab", "9").get("error", ""), str(go("tab", "9")))
            r = go("tab", "move", "right")
            check("moving the tab that is open, by the browser's own shortcut", r.get("moved") == "right" and names() == ["One", "Three - Audio playing", "Two"] and st["keys"] == ["^+{PGDN}"], str(r))
            r = go("tab", "move", "right")
            check("a tab that is last already is not moved, and no key is pressed", r.get("moved") is False and len(st["keys"]) == 1, str(r))
            r = go("tabs", "--sound")
            check("which tab makes sound, from the tab strip alone", [(x["tab"], x["sound"], x["place"]) for x in r.get("with_sound", [])] == [("Three", "playing", "2 of 3")], str(r))
            r = go("bookmarks-bar", "show"); again = go("bookmarks-bar", "show"); off = go("bookmarks-bar", "hide")
            check("the bookmarks bar: shown, not pressed twice, hidden", r.get("changed") and again.get("changed") is False and off.get("bookmarks_bar") == "hidden" and st["keys"].count("^+b") == 2, str((r, again, off)))
            r = go("tab", "split"); again = go("tab", "split")
            check("a split view from this tab, once", r.get("split") is True and "already" in again.get("note", "") and st["keys"].count("+%n") == 1, str((r, again)))
            b.k = dict(b.k, split="^+2"); st["split"] = False
            check("a browser that has no split view: said plainly", "no split view" in go("tab", "split").get("error", ""), "")
            go("step", "hard-reload"); go("step", "home")
            check("hard reload and home: their keys, and nothing else", st["keys"][-3:] == ["^+2", "^+r", "%{HOME}"], str(st["keys"]))
            r = go("step", "stop")
            check("stop: escape to that window alone, and it says the page was not loading", st["posted"] == [0x1B] and r.get("was_loading") is False, str(r))
            r = go("page", "--copy")
            check("the address onto the clipboard, and the answer says what it replaced", st["clip"] == ["https://example.com/two"] and "in place of" in r.get("note", ""), str(r))
            check("without --copy the clipboard is left alone", "copied" not in go("page") and len(st["clip"]) == 1, "")
            r = go("show", "link-to-text")
            check("a place that is only shown says what they do there next", r.get("shown") == "link-to-text" and "right-click" in r.get("next", ""), str(r))
            n = len(st["keys"]) + len(st["posted"])
            st["front"] = C.Browser("edge")
            left = [c for c in acting if c[0] != "page" and "the browser in front is Edge" not in go(*c).get("error", "")]      # (page takes the browser in front, whichever it is)
            st["front"] = b
            check("the other browser in front: nothing is pressed, and it says which one", not left and len(st["keys"]) + len(st["posted"]) == n and not st["closed"], str(left))
            # closing a tab (26 Dec 2026): nothing asks, `reopen` brings it back
            st["tabs"] += [Tab("Garden plan", "4"), Tab("Garden shop", "5"), Tab("Mail - Pinned", "6")]
            keys = len(st["keys"])
            r = go("close-tab", "Three")
            check("closing one named tab asks nothing, and says which one went and that reopen brings it back", r.get("closed") == "Three" and "reopen" in r.get("note", "") and "ask" not in r and "prepared" not in r and "Three - Audio playing" not in names(), str(r))
            on = st["tabs"][st["on"]].name
            r = go("close-tab", "--this")
            check("the tab that is open: the same, and no key is pressed", r.get("closed") == C._tab_name(Tab(on, "0")) and "reopen" in r.get("note", "") and "ask" not in r and on not in names() and len(st["keys"]) == keys, str(r))
            was = names()
            two = go("close-tab", "Garden")
            check("two tabs that fit: which one, and none is closed", "which one" in two.get("error", "") and names() == was, str(two))
            r = go("close-tab", "Garden shop", "--confirm", "abc12345")
            check("an id from when it still asked is taken and ignored", r.get("closed") == "Garden shop" and "ask" not in r and "Garden plan" in names(), str(r))
            was = names(); st["on"] = 0
            os.environ["NOTSKYNET_UNATTENDED"] = "1"
            away = [go("close-tab", "Garden plan"), go("close-tab", "--others"), go("quit"), go("app-forget", "Garden")]
            os.environ.pop("NOTSKYNET_UNATTENDED", None)
            check("nobody at the PC: no tab is closed and nothing is asked", all("nobody is at the PC" in x.get("error", "") for x in away) and names() == was, str(away))
            kept = C._tab_name(st["tabs"][0])
            r = go("close-tab", "--others")
            check("the other tabs of the window go with no question, but for the pinned ones", "ask" not in r and r.get("closed") == len(was) - 2 and "reopen" in r.get("undo", "") and names() == [kept, "Mail - Pinned"], str([r, names()]))
            keys = len(st["keys"])
            r = go("close-tab", "Mail")
            check("a pinned tab goes too, by the browser's own key, as it has no button", "ask" not in r and st["keys"][keys:] == ["^w"], str(r))
            st["wins"][12] = "Other - Google Chrome"
            r = go("close-window")
            check("closing the window in front asks nothing, and says how it comes back", r.get("closed_window") == "Two - Google Chrome" and st["closed"] == [11] and "reopen" in r.get("note", "") and "ask" not in r, str(r))
            r = go("quit", "--confirm", "abc12345")
            check("quitting asks nothing either, also with an old id", r.get("quit") is True and st["closed"] == [11, 12] and "reopen" in r.get("note", ""), str(r))
        finally:
            K.pattern = keep_pattern
            for n, f in keep.items():
                setattr(C, n, f)
            os.environ.pop("NOTSKYNET_UNATTENDED", None)
            os.environ.pop("NOTSKYNET_APP_TEST", None)


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    spec = importlib.util.spec_from_file_location("chromium_shared", os.path.join(ROOT, "app", "features", "abilities", "apps", "chromium.py"))
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
    K = C.K
    keep = {k: os.environ.get(k) for k in ("NOTSKYNET_APP_TEST", "NOTSKYNET_APP_CHECK", "NOTSKYNET_BROWSER_STAND_IN")}

    def refused(f, *a):
        try:
            f(*a)
        except K.AppError as e:
            return str(e)
        return ""
    try:
        for k in keep:
            os.environ.pop(k, None)
        check("asked for by the person: the guard lets it through", C._guard() is None, "")
        for flag in ("NOTSKYNET_APP_TEST", "NOTSKYNET_APP_CHECK"):
            os.environ[flag] = "1"
            check(f"{flag}: no browser is touched without a test profile", "never touches their browser" in refused(C._guard), refused(C._guard))
            os.environ["NOTSKYNET_BROWSER_STAND_IN"] = os.path.expanduser("~")
            check(f"{flag}: a folder outside the temp folder is no test profile", "never touches their browser" in refused(C._guard), refused(C._guard))
            with tempfile.TemporaryDirectory() as d:
                os.environ["NOTSKYNET_BROWSER_STAND_IN"] = d
                check(f"{flag}: a test profile below the temp folder is taken", C._guard() == os.path.normcase(os.path.realpath(d)), str(C._stand_in()))
                check(f"{flag}: but a window that is not on that profile is not", "never touches their browser" in refused(C._guard, 1), refused(C._guard, 1))
            os.environ.pop("NOTSKYNET_BROWSER_STAND_IN", None)
            os.environ.pop(flag, None)

        check("a plain name becomes an https address", C._address("example.com/a b") == "https://example.com/a%20b", C._address("example.com/a b"))
        for bad in ("--remote-debugging-port=9222", "javascript:alert(1)", "chrome://settings/passwords", "data:text/html,x", "ms-settings:privacy",
                    "example.com\n--incognito", "ana@example.com", "https://example.com/" + "a" * 2100, 'https://example.com/"--x'):
            check(f"no address: {bad[:34]!r}", bool(refused(C._address, bad)), "")
        check("a name and password in an address are not said back", C._shown("https://ana:secret@example.com/x") == "https://example.com/x", "")

        home = os.path.expanduser("~")
        from pathlib import Path
        for p in (os.path.join(home, "AppData", "Local", "Google", "Chrome", "User Data", "Default", "notes.html"), os.path.join(home, "AppData", "Roaming", "x.html"),
                  os.path.join(home, "Documents", ".env"), os.path.join(home, "Documents", "id_rsa.txt"), os.path.join(home, "Documents", "tool.py")):
            check(f"not read out: {os.path.basename(p)} in {os.path.basename(os.path.dirname(p))}", bool(refused(C._readable, Path(p).as_uri())), "")
        ok = Path(os.path.join(home, "Documents", "letter.pdf")).as_uri()
        check("a PDF of theirs may be read", C._readable(ok) == ok, "")
        check("and the web anyway", C._readable("https://example.com/") == "https://example.com/", "")
        everyday(C, K, check, refused)
    finally:
        for k, v in keep.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
