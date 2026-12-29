"""What is in a window, by name, and pressing it without the mouse.

    elements.py list [--window front|"part of its title"] [--kind button,link,edit,menu,tab,check,item,slider] [--max 80]
        one short line for each thing that can be pressed: its number, kind, name and state. The useful ones first
        (switched on, on the screen, named), capped, with a line saying how many were left out. It never takes
        long: after a second and a half it prints what it has and says "(cut short ...)".
    elements.py press N                     the thing with that number in the last list (of the same window)
    elements.py press "name" [--window ...] [--kind ...] [--dry]
        the thing with exactly that name, else the same name whatever its capitals, else the only one that starts
        that way. Two that fit: neither is pressed, they are listed, and `press N` then says which.
        (--name: the name is a number, as on a calculator; --dry: say what would be done and do nothing.)
    elements.py do "press 'File'; press 'Save as'; type 'notes.txt'; key enter" [--window ...] [--dry]
        up to six steps in one call (batch.py): press "name"|#N, type "text", key COMBO, wait SECONDS, expect "name",
        focus "name", slide "name" = NUMBER (a slider, set through the app: its line in the list shows where it is and
        from where to where it goes). It stops at the first step that fails, and ends when another window comes up; then one line
        for each step and the list of the window now in front, so no separate look is needed. In a window that tells
        nothing of itself (look.py): click X,Y 'what is there', double, right, drag X,Y>X,Y '...', scroll down 3
        (--look: a new picture with the answer). In a window that stays behind theirs (--back): press, and
        put 'field' = 'text', without the mouse or the keyboard.
    elements.py front "App" [--wait 6]      that app's window put in front (the docked one first), then its list. The steps type,
        key, scroll and click of `do ... --window "App"` do this by themselves.
    elements.py look [X,Y] [--window ...]   a picture of that one window, or of the part around a point of the last one
        (where another window lies over it the picture is grey: nothing of that other window is shown)
    elements.py show "'File' = 'open this'" boxes over the window to show them where something is; nothing is pressed

With no --window it is the window in front; when that is Assistant's own screen, the app docked on it (the topmost);
the steps type and key then need the app named.
Pressed through the app itself (UI Automation: Invoke, Toggle, Select, Expand; a text field gets the cursor), so the
mouse does not move and nothing can land beside the button. Only a thing with no such way is clicked with the mouse,
at its middle, by screen.py's own click (the ring first; nothing when they took the mouse back; never when something
else lies on top of it). One line says what was done, or exactly why not.

Never read, never pressed: a private window (pointed.py's rule: a private browser window, a password manager), where
the answer is "private window, not read"; a password field, which is named as one and nothing more. No text of any
field is printed, and what is kept of a list (state/elements.json) holds no name, only a fingerprint of each line.
It does not type: after `press` on a field, text goes in with typetext.py, under its rules (a `type` step of `do` is
that same typing).
A thing that sends, pays, deletes, installs ... (engine/guard/screenrisk.py: the words, in five languages) is pressed only
with their spoken yes: the guard holds the command and asks, and this tool looks at that same record again before it
presses. By a number, by the beginning of its name, or with a yes already used, such a thing is not pressed.
Taking an item out of a shopping cart needs no yes: name the cart's window (--window "Shopping Cart"), so that the
guard can tell; the window's real title is looked at before it is pressed.
Exit codes: 0 done, 1 not found or not clear, 2 refused, 3 stopped (Escape twice, or the mouse taken back).

15 Dec 2026: to press a button he took a picture of the screen, read it and clicked where he guessed the button was."""
import collections, hashlib, json, os, re, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import pointed as T                           # noqa: E402  (is_private, is_password, uia: one rule for what is not read)
import undo                                   # noqa: E402
try:
    import screenrisk as R                    # noqa: E402  (app/core: what is pressed only with their spoken yes)
except ImportError:                           # (an interpreter that was not told where app/core is: it is two folders up)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "core", "engine", "guard"))
    import screenrisk as R                    # noqa: E402
import steplog                                # noqa: E402  (the clocks of each step: numbers only)

FILE = P.data("elements.json")                # the last list: which window, and a fingerprint of each numbered line
FRESH = 120                                   # s: a list older than this is not pressed from
BUDGET, MAX_NODES, MAX_DEPTH, MAX_KIDS = 1.5, 2500, 40, 500
# UI Automation's control types -> the kind said in a line
KIND = {50000: "button", 50031: "button", 50002: "check", 50013: "radio", 50003: "combo", 50004: "edit", 50016: "edit", 50005: "link",
        50011: "menu", 50019: "tab", 50007: "item", 50024: "item", 50025: "item", 50015: "slider"}
FILTER = {"button": {"button"}, "link": {"link"}, "edit": {"edit", "combo"}, "menu": {"menu"}, "tab": {"tab"}, "check": {"check", "radio"}, "item": {"item"}, "slider": {"slider"}}
LEAF = {"button", "check", "radio", "link", "edit", "combo", "slider"}          # nothing inside these is worth a line
WAY = {"invoke": "through the app, without the mouse", "toggle": "through the app, without the mouse", "select": "through the app, without the mouse",
       "expand": "through the app, without the mouse", "focus": "the cursor goes into it, without the mouse", "click": "with one mouse click at its middle: it has no other way"}


class Unsure(Exception):
    """The app did not confirm the press: it may or may not have been done."""


# ---------------- the list (pure: works on plain dicts, so the tests need no window) ----------------
def clean(name):
    """A name on one line (a menu's "Save\\tCtrl+S" is "Save")."""
    return re.sub(r"\s+", " ", str(name or "").split("\t")[0]).strip()


def words(node, kind):
    w = []
    if node.get("password"):
        w.append("password field")
    if not node.get("enabled", True):
        w.append("disabled")
    if kind in ("check", "radio") or "toggle" in (node.get("pats") or ()):
        if node.get("toggle") in (0, 1, 2):
            w.append(("unchecked", "checked", "mixed")[node["toggle"]])
    if node.get("expand") in (0, 1, 2):
        w.append("closed" if node["expand"] == 0 else "open")
    if node.get("selected"):
        w.append("selected")
    if node.get("focused") and kind in ("edit", "combo"):
        w.append("focused")
    if hidden(node):
        w.append("off-screen")
    return " ".join(w)


def hidden(node):
    r = node.get("rect") or (0, 0, 0, 0)
    return bool(node.get("offscreen")) or r[2] <= r[0] or r[3] <= r[1]


def collect(root, children, clock=time.monotonic, budget=BUDGET, max_nodes=MAX_NODES, max_depth=MAX_DEPTH, says=None):
    """Every thing in the window that can be pressed, nearest the top of the tree first, and whether the look was cut
    short (time, or too many). children(node, expired) gives a node's children and stops when expired() says so."""
    t0, items, seen, cut = clock(), [], 0, False
    expired = lambda: clock() - t0 > budget
    # (16 Dec 2026: what stands in an open menu is on top of the window, and a thing of the same name
    # behind it may be covered. A menu that is open is a Menu of the tree, 50009; a menu bar, 50010, is not one.)
    queue = collections.deque([(root, 0, "", [clean(root.get("name"))] if root.get("dialog") else None, False, False)])     # (dlg: the words of the dialog it stands in; the last: in an open menu)
    while queue and not cut:
        node, depth, inside, dlg, page, top = queue.popleft()
        if expired():
            cut = True
            break
        kids = children(node, expired)
        cut = expired()
        for k in kids:
            seen += 1
            if seen > max_nodes:
                cut = True
                break
            kind, name = KIND.get(k.get("type")), clean(k.get("name"))
            box = [name] if k.get("dialog") else dlg
            if box is not None and k.get("type") == 50020 and name and len(box) < 12:
                box.append(name[:200])
            # (an icon with no name: its tooltip is what a person would call it)
            tip = clean(k.get("help"))
            if kind and not name and 2 <= len(tip) <= 60:
                name = tip
            told = says is not None and len(says) < 3 and not kind and heading(k, name)
            if told and name not in says:
                says.append(name)
            if kind:
                items.append({"kind": kind, "name": name, "enabled": bool(k.get("enabled", True)), "offscreen": hidden(k), "password": bool(k.get("password")),
                              "rect": tuple(int(v) for v in (k.get("rect") or (0, 0, 0, 0))), "aid": str(k.get("aid") or ""), "state": words(k, kind),
                              "pats": set(k.get("pats") or ()), "in": inside, "tip": tip, "dialog": box, "page": page, "top": top, "value": k.get("value") if (Real.values or kind == "slider") and not k.get("password") else None, "key": str(k.get("key") or ""), "ref": k})
            if depth + 1 < max_depth and not k.get("password") and kind not in LEAF:
                queue.append((k, depth + 1, name or inside, box, page or k.get("type") == 50030, top or k.get("type") == 50009))
    return items, cut


def heading(node, name):
    """Whether a text of the window is a heading of it: what tells the state it is in. 15 Dec 2026: Calculator was in
    Scientific mode, said so only in its heading, and the pilot, shown buttons alone, pressed "Scientific notation"."""
    return bool(node.get("type") == 50020 and 3 <= len(name) <= 60 and not hidden(node) and not node.get("password")
                and (node.get("level") in range(80051, 80060) or re.search(r"header|heading|title", str(node.get("aid") or ""), re.I)))


def rank(it):
    return 3 if not it["name"] else 2 if not it["enabled"] else 1 if it["offscreen"] else 0


def listing(items, kinds=None, most=80):
    """(the lines to show, how many were left out): what can be used now first, then in reading order."""
    pool = [it for it in items if not kinds or it["kind"] in kinds]
    # (a dialog, then what is in the page, before the browser's own buttons and bookmarks: 15 Dec 2026, of forty lines
    # of a page thirty were Chrome's, and the pilot lost sight of what it had just pressed)
    pool.sort(key=lambda it: (rank(it), 0 if it.get("top") else 1 if it.get("dialog") else 2 if it.get("page") else 3, it["rect"][1] // 10, it["rect"][0]))
    return pool[:most], max(0, len(pool) - most)


def line(n, it, where=False):
    return (f"{n} {it['kind']} " + (f"\"{it['name'][:60]}\"" if it["name"] else "(no name)") + (f" {it['state']}" if it["state"] else "") + (" in open menu" if it.get("top") else "")
            + (f" in {it['in'][:40]}" if where and it["in"] else "")
            + (" = " + json.dumps(it["value"][:60], ensure_ascii=False) if it.get("value") is not None and (Real.values or it["kind"] == "slider") else ""))


def nice(app):
    name = (app or "the app").replace(".exe", "")
    return name[:1].upper() + name[1:]


def render(app, title, shown, left, cut, whole=0, says=()):
    """The list as it is printed. whole: how many things the window told of, of any kind."""
    out = [f"{nice(app)} - {title[:60]}" + (f" ({len(shown)} of {len(shown) + left})" if left else "")]
    out += [line(i + 1, it) for i, it in enumerate(shown)]
    if says and shown:
        out.append("Its headings: " + "; ".join(json.dumps(s, ensure_ascii=False) for s in says))
    if not shown:
        out.append(f"None of the {whole} things in it is of that kind." if whole else
                   "Nothing listed: this window does not tell what is in it. Look at it instead: screen.py shot active, then click.")
    if left:
        out.append(f"({left} more left out: narrow it with --kind, or raise --max)")
    if cut:
        out.append("(cut short: the list is not complete. For what is missing look at the screen: screen.py shot active)")
    return "\n".join(out)


# 25 Dec 2026: "Source Control" was "nothing named" in VS Code, whose button is called "Source Control (Ctrl+Shift+G)"
SHORTCUT = re.compile(r"(?i)\s*\((?:(?:ctrl|control|strg|shift|umschalt|maj|alt|win|cmd)\s?\+[^()]{1,30}|f\d{1,2})\)(?:\s+-\s.*)?$")


def plain(name):
    """A name without the shortcut that stands in brackets at its end."""
    return SHORTCUT.sub("", name)


def find(pool, want):
    """("one", item) | ("many", items) | ("none", []): the exact name, else the same whatever its capitals, else
    without its shortcut in brackets, else the names that start that way. A switched-off twin of a thing that can be
    pressed is no rival."""
    want, low = clean(want), clean(want).lower()
    named = [it for it in pool if it["name"]]
    for whole, fits in ((True, lambda n: n == want), (True, lambda n: n.lower() == low), (True, lambda n: plain(n).lower() == low), (False, lambda n: n.lower().startswith(low))):
        hits = [it for it in named if fits(it["name"])]
        if hits:
            live = [it for it in hits if it["enabled"]] or hits
            tops = [it for it in live if it.get("top")]
            if whole and len(tops) == 1:                           # (the one in the open menu, not its namesake behind the menu)
                return "one", tops[0]
            seen = [it for it in live if not it.get("offscreen")]
            if whole and len(seen) == 1:                           # (the one they can see, not its twin scrolled out of sight)
                live = seen
            return ("one", live[0]) if len(live) == 1 else ("many", live)
    return "none", []


def sig(it):
    return hashlib.sha256(f"{it['kind']}\x1f{it['name']}\x1f{it['aid']}".encode("utf-8")).hexdigest()[:20]


def by_number(rec, items):
    """The thing a numbered line stood for, only if it is still there as it was: the one thing with that fingerprint
    when it was the only one then too, else the one that is at the same place (two rows each with a "Delete": when
    one row went, the other's button must not be taken for it). None: list again."""
    same = [it for it in items if sig(it) == rec.get("sig")]
    if len(same) == 1 and rec.get("twins", 1) == 1 and (same[0]["name"] or list(same[0]["rect"]) == list(rec.get("rect") or [])):
        return same[0]
    at = [it for it in same if list(it["rect"]) == list(rec.get("rect") or [])]
    return at[0] if len(at) == 1 else None


def plan(it):
    """How this thing is pressed: "password" and "disabled" are refusals; "click" is the mouse, the last resort."""
    if it["password"]:
        return "password"
    if not it["enabled"]:
        return "disabled"
    if it["kind"] in ("edit", "slider"):                 # (a click at a slider's middle sets it to its middle: never pressed)
        return "focus"
    for how in (("select", "invoke", "toggle", "expand") if it["kind"] in ("item", "tab", "radio") else ("invoke", "toggle", "expand", "select")):
        if how in it["pats"]:
            return how
    return "focus" if it["kind"] == "combo" else "click"


def said(it, how, app):
    what = f"{it['kind']} \"{it['name']}\"" if it["name"] else f"{it['kind']} (no name)"
    if how == "toggle":
        was = it["ref"].get("toggle")
        return f"switched {what} in {nice(app)}" + (f" (it was {('unchecked', 'checked', 'mixed')[was]})" if was in (0, 1, 2) else "")
    if how == "expand":
        return f"{'closed' if it['ref'].get('expand') == 1 else 'opened'} {what} in {nice(app)}"
    if how == "focus" and it["kind"] == "slider":
        return f"put the keyboard on {what} in {nice(app)}: it is set with elements.py do \"slide '{it['name'][:40]}' = NUMBER\""
    if how == "focus":
        return f"put the cursor in {what} in {nice(app)}: text goes in with typetext.py type \"...\""
    if how == "click":
        return f"clicked {what} in {nice(app)} (with the mouse: it has no other way to be pressed)"
    return f"{'selected' if how == 'select' else 'pressed'} {what} in {nice(app)}"


def save(hwnd, shown, items):
    """The numbers of this list: for each, a fingerprint, its place, and how many things in the window share the fingerprint."""
    count = collections.Counter(sig(it) for it in items)
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        with open(FILE, "w", encoding="utf-8") as f:
            json.dump({"at": time.time(), "hwnd": int(hwnd or 0), "items": [{"n": i + 1, "sig": sig(it), "rect": list(it["rect"]), "twins": count[sig(it)]} for i, it in enumerate(shown)]}, f)
    except OSError:
        pass


def load():
    """The last list, while it is fresh."""
    try:
        with open(FILE, encoding="utf-8") as f:
            st = json.load(f)
        return st if isinstance(st, dict) and 0 <= time.time() - st.get("at", 0) <= FRESH else None
    except (OSError, ValueError):
        return None


# ---------------- Windows (UI Automation, through pointed.py's connection) ----------------
PROPS = (30173,) + tuple((30008, 30013, 30174, 30003, 30005, 30010, 30022, 30019, 30001, 30011, 30031, 30041, 30036, 30028, 30086, 30070, 30079, 30007))
AVAILABLE = {"invoke": 30031, "toggle": 30041, "select": 30036, "expand": 30028}
PATTERN = {"invoke": (10000, "IUIAutomationInvokePattern"), "toggle": (10015, "IUIAutomationTogglePattern"),
           "select": (10010, "IUIAutomationSelectionItemPattern"), "expand": (10005, "IUIAutomationExpandCollapsePattern")}


class Real:
    """What main() asks of Windows. The tests put a made-up window in its place."""
    clock = staticmethod(time.monotonic)
    say = ""
    on_late = None                                   # a batch says its own lines when the app does not answer (batch.py)

    def __init__(self):
        import ctypes
        self.u32 = ctypes.WinDLL("user32")
        try:                                             # real pixels, so a place read here is the place a click lands
            self.u32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            try:
                self.u32.SetProcessDPIAware()
            except Exception:
                pass
        self.a = self.U = self.walker = self.cr = None

    on_stage = False                                 # the window last asked for is docked on his own screen, and that is in front

    def window(self, part):
        """(hwnd, app, title, '') of the window in front or the one whose title holds `part`; or (None, '', '', why)."""
        import ctypes
        from ctypes import wintypes
        u = self.u32
        u.GetForegroundWindow.restype = wintypes.HWND
        front, self.on_stage = u.GetForegroundWindow(), False
        if not part or part.lower() == "front":
            if not front:
                return None, "", "", "No window is in front."
            app, title = T.proc_of(front), T.title_of(front)
            on = T.docked() if title == T.STAGE else []
            if on:                                       # (25 Dec 2026: he said that his own screen is in front, and an app of theirs was on it)
                front, self.on_stage = on[0]["hwnd"], True
                app, title = T.proc_of(front), T.title_of(front)
            if title == T.STAGE:
                return None, "", "", "Your own screen is in front, not one of their apps: name their window with --window \"part of its title\"."
            return int(front), app, title, ""
        hits, low = [], part.lower()

        def each(h, _):
            if u.IsWindowVisible(wintypes.HWND(h)) and not self.parked(h):
                title = T.title_of(h)
                if title and title != T.STAGE and (low in title.lower() or low == T.proc_of(h).replace(".exe", "")):
                    hits.append((int(h), T.proc_of(h), title))
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(each), 0)
        hits = self.framed(hits)
        # 25 Dec 2026: "Chrome" was "2 windows fit" with one of them docked, and "Claude" with a page about Claude open.
        # The one with exactly that title; else the app of that name, the docked window of it first; else the window in
        # front, then the docked one, of those whose title holds the words.
        on, mine = {int(d["hwnd"]) for d in T.docked()}, {int(front or 0)}
        whole, its = [h for h in hits if h[2].lower() == low], self.app_named(part)
        own = [] if whole else [h for h in hits if its(h)] or [h for h in self.of_app(part) if its(h)][:1]
        for some, first in ((whole, (mine, on)), (own, (on, mine)), (hits, (mine, on))):
            if some:
                hits = some
                break
        for one in (hits, *([h for h in hits if h[0] in f] for f in first)):
            if len(one) == 1:
                return one[0] + ("",)
        if not hits:
            hits = self.of_app(part)[:1]                 # ("browser", "file explorer": an app by what it is called)
            if hits:
                return hits[0] + ("",)
            return None, "", "", f"No window with \"{part}\" in its title."
        names = "; ".join("a private window" if T.is_private(a, t) else f"{nice(a)} - {t[:50]}" for _, a, t in hits[:5])
        return None, "", "", f"{len(hits)} windows fit \"{part}\" ({names}): say more of the title. Nothing was pressed."

    def parked(self, h):
        """Wholly outside every screen: a browser he drives out of sight (chrome.py --hidden). Not a minimised one."""
        import ctypes
        from ctypes import wintypes
        u, r, H = self.u32, wintypes.RECT(), wintypes.HWND(h)
        if u.IsIconic(H) or not u.GetWindowRect(H, ctypes.byref(r)):
            return False
        x, y, wide, high = (u.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        return r.right <= x or r.left >= x + wide or r.bottom <= y or r.top >= y + high

    def app_named(self, name):
        """The question whether a window (hwnd, app, title) is one of the app of that name: by its program, or docked
        under that name."""
        low, on = clean(name).lower(), set()
        procs = set(APPS.get(low, (low.replace(" ", ""),)))
        try:
            import dock
            key = dock.key_of(low)                       # (the names people say for an app are kept there)
            procs.add(key)
            on = {int(d["hwnd"]) for d in T.docked() if dock.key_of(d["name"]) == key}
        except Exception:
            pass
        return lambda hit: hit[0] in on or re.sub(r"\.(?:exe|root)", "", hit[1].lower()) in procs

    def of_app(self, name):
        """The windows of an app, a docked one first, then the one used last: [(hwnd, app, title)]. By its program's
        name or by a title that is the name or ends in it ("Untitled - Notepad"), never by a word somewhere in a title: a page about
        Notepad is not Notepad. Private windows and Assistant's own are left out."""
        from ctypes import wintypes
        import ctypes
        u, low, hits, its = self.u32, clean(name).lower(), [], self.app_named(name)

        def each(h, _):
            if u.IsWindowVisible(wintypes.HWND(h)) and not self.parked(h):
                title = T.title_of(h)
                if title and title not in (T.STAGE, "Program Manager"):
                    app, t = T.proc_of(h), title.lower()
                    if (its((int(h), app, title)) or t == low or t.endswith(" - " + low)) and not T.is_private(app, title):
                        hits.append((int(h), app, title))
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(each), 0)
        on = {int(d["hwnd"]) for d in T.docked()}
        return sorted(self.framed(hits), key=lambda x: x[0] not in on)

    def framed(self, hits):
        """A store app (Settings, Calculator) is two windows with one title: the frame they see and move, and the
        app's own inside it, which cannot come to the front by itself. The frame is the one. (16 Dec 2026: "Settings"
        was "2 windows fit", and by its app name the inner one, which Windows would not bring forward.)"""
        import ctypes
        def cls(h):
            b = ctypes.create_unicode_buffer(80)
            try:
                self.u32.GetClassNameW(ctypes.c_void_p(h), b, 80)
            except Exception:
                return ""
            return b.value
        frames = {t for h, a, t in hits if cls(h) == "ApplicationFrameWindow"}
        return [x for x in hits if not (x[2] in frames and cls(x[0]) == "Windows.UI.Core.CoreWindow")]

    def bring(self, hwnd):
        """Puts a window in front, and says whether it is. Windows lets only the app in front give its place away, so
        for that moment this program stands in for it. No key is pressed for it and the mouse is left alone."""
        import ctypes
        from ctypes import wintypes
        u, k, h = self.u32, ctypes.windll.kernel32, wintypes.HWND(hwnd)
        if u.IsIconic(h):
            u.ShowWindow(h, 9)
        self.way = "there"
        if self.front() == int(hwnd):
            return True
        # three ways, as Windows refuses a program started in the background the first at times: 15 Dec 2026, in the
        # running app (never from a console), Notepad came up by neither "tied" nor "switch", and by "focus" each time
        for self.way in ("tied", "focus", "switch"):
            if self.way == "switch":
                u.SwitchToThisWindow(h, True)
            elif self.way == "focus":
                try:
                    T.uia()[0].ElementFromHandle(int(hwnd)).SetFocus()
                except Exception:
                    pass
            if self.way != "tied":
                if self._up(hwnd):
                    return True
                continue
            mine, theirs = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(wintypes.HWND(self.front() or 0), None)
            tied = bool(theirs and theirs != mine and u.AttachThreadInput(mine, theirs, True))
            try:
                u.BringWindowToTop(h)
                u.SetForegroundWindow(h)
            finally:
                if tied:
                    u.AttachThreadInput(mine, theirs, False)
            if self._up(hwnd):
                return True
        return False

    def _up(self, hwnd):
        for _ in range(5):
            if self.front() == int(hwnd):
                return True
            self.sleep(0.03)
        return self.front() == int(hwnd)

    quiet = False                                    # in the background: pressed without the window coming to the front
    values = False                                   # whether what stands in the fields is told (--values: the screen pilot only)

    def root(self, hwnd):
        a, U = T.uia()
        if a is None:
            raise RuntimeError("no UI Automation")
        self.a, self.U, self.walker = a, U, a.ControlViewWalker
        try:                                             # everything a line needs comes with the element, in one trip
            self.cr = a.CreateCacheRequest()
            for p in PROPS:
                self.cr.AddProperty(p)
        except Exception:
            self.cr = None
        el, box = a.ElementFromHandle(hwnd), False
        try:
            import ctypes
            cls = ctypes.create_unicode_buffer(64)
            self.u32.GetClassNameW(ctypes.c_void_p(int(hwnd)), cls, 64)
            box = cls.value == "#32770" or el.GetCurrentPropertyValue(30174) is True
        except Exception:
            pass
        return {"type": 50032, "name": T.title_of(hwnd) if box else "", "dialog": box, "el": el}

    def _step(self, el, first):
        if self.cr is not None:
            try:
                return (self.walker.GetFirstChildElementBuildCache if first else self.walker.GetNextSiblingElementBuildCache)(el, self.cr)
            except Exception:
                self.cr = None                           # this window will not answer that way: one property at a time
        return (self.walker.GetFirstChildElement if first else self.walker.GetNextSiblingElement)(el)

    def _node(self, el):
        cached = self.cr is not None

        def get(pid, default=None):
            try:
                v = el.GetCachedPropertyValue(pid) if cached else el.GetCurrentPropertyValue(pid)
                return default if v is None else v
            except Exception:
                return default
        try:
            r = el.CachedBoundingRectangle if cached else el.CurrentBoundingRectangle
            rect = (int(r.left), int(r.top), int(r.right), int(r.bottom))
        except Exception:
            rect = (0, 0, 0, 0)
        ctype = get(30003, 0)
        pats = {name for name, pid in AVAILABLE.items() if get(pid, False) is True}
        n = {"type": ctype if isinstance(ctype, int) else 0, "name": get(30005, "") or "", "enabled": get(30010, True) is not False, "offscreen": get(30022, False) is True,
             "password": get(30019, False) is True or (ctype == 50004 and T.is_password(el)), "rect": rect, "aid": get(30011, "") or "", "pats": pats, "el": el,
             "key": get(30007, "") or "", "level": get(30173, 0) if ctype == 50020 else 0, "help": get(30013, "") or "", "dialog": get(30174, False) is True, "focused": get(30008, False) is True}
        if self.values and ctype in (50003, 50004) and not n["password"]:       # (never asked of a password field)
            try:
                n["value"] = clean(str(el.GetCurrentPropertyValue(30045) or "").replace("\t", " "))[:200]
            except Exception:
                pass                # (the letter that presses it with Alt, where the app tells: batch.py)
        if ctype == 50015:                               # a slider: where it is, and from where to where it goes
            try:
                v, lo, hi = (float(el.GetCurrentPropertyValue(i)) for i in (30047, 30049, 30050))
                n["value"] = f"{v:g} ({lo:g} to {hi:g})"
            except Exception:
                pass
        for key, pid, need in (("toggle", 30086, "toggle"), ("expand", 30070, "expand"), ("selected", 30079, "select")):
            if need in pats:
                v = get(pid)
                n[key] = (v is True) if key == "selected" else (v if isinstance(v, int) and not isinstance(v, bool) else None)
        return n

    def children(self, node, expired):
        out = []
        try:
            el = self._step(node["el"], True)
            while el and len(out) < MAX_KIDS:
                out.append(self._node(el))
                if expired():
                    break
                el = self._step(el, False)
        except Exception:
            pass                                         # (a thing that went away while it was read)
        return out

    def stopped(self):
        import hands
        return hands.ESC if hands.escaped(hands.stop_at(), time.time()) else ""

    # ---- what a batch asks besides (batch.py) ----
    def front(self):
        from ctypes import wintypes
        self.u32.GetForegroundWindow.restype = wintypes.HWND
        return int(self.u32.GetForegroundWindow() or 0)

    def tops(self):
        """The windows a person would call windows: on the screen, at the top, with a title, or a dialog. Not a menu
        that dropped, a tooltip or a list of suggestions: those have no title, and come and go with a press."""
        import ctypes
        from ctypes import wintypes
        u, out = self.u32, set()

        def each(h, _):
            if u.IsWindowVisible(wintypes.HWND(h)):
                cls = ctypes.create_unicode_buffer(64)
                u.GetClassNameW(wintypes.HWND(h), cls, 64)
                if cls.value == "#32770" or T.title_of(h):
                    out.add(int(h))
            return True
        u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(each), 0)
        return frozenset(out)

    def check(self):
        """'' or the line of a stop: are the mouse and the keyboard still his (hands.py)?"""
        import hands
        try:
            hands.check()
            return ""
        except hands.Stopped as e:
            return str(e)

    def done(self):
        import hands
        hands.done()

    def put(self, it, text):
        """(code, line): the whole content of a field, handed to the app itself: no cursor, no key, no window in front."""
        try:
            el = it["ref"]["el"]
            raw, quiet = el.GetCurrentPattern(10002), el.GetCurrentPattern(10018)
            p = raw.QueryInterface(self.U.IUIAutomationValuePattern) if raw else None
            if not p or p.CurrentIsReadOnly or not quiet:
                return 1, "that field cannot be filled without the keyboard"
            # (as with a press: the plain way brings Chrome to the front, this one does not)
            quiet.QueryInterface(self.U.IUIAutomationLegacyIAccessiblePattern).SetValue(text)
            t0, got = self.clock(), None
            while got != clean(text) and self.clock() - t0 < 0.6:      # (a page takes a moment to say what it holds now)
                self.sleep(0.03)
                got = clean(p.CurrentValue or "")
        except Exception:
            return 1, "that field cannot be filled without the keyboard"
        try:
            undo.note("final", f"filling \"{it['name'][:60]}\"", why="it was put in without the keyboard, so there is nothing to type back")
        except Exception:
            pass
        return (0, f"filled {it['kind']} \"{it['name'][:60]}\" ({len(text)} characters)") if got == clean(text) else (1, "the field did not take the text")

    def slide(self, it, to):
        """(code, line): a slider set to a number through the app itself: no mouse, no key. 16 Dec 2026: the only way
        was one click on its track, which lands near the number and was reported as "about 70"."""
        name = it["name"][:60]
        try:
            raw = it["ref"]["el"].GetCurrentPattern(10003)
            p = raw.QueryInterface(self.U.IUIAutomationRangeValuePattern) if raw else None
        except Exception:
            p = None
        if not p:
            return 1, f"slider \"{name}\" cannot be set by a number here: drag it in a picture instead"
        try:
            lo, hi = float(p.CurrentMinimum), float(p.CurrentMaximum)
            if p.CurrentIsReadOnly:
                return 2, f"slider \"{name}\" cannot be changed"
            if not lo <= to <= hi:
                return 1, f"slider \"{name}\" goes from {lo:g} to {hi:g}: {to:g} is outside"
            p.SetValue(to)
            near = max(abs(hi - lo) / 1000, 1e-9)
            t0, got = self.clock(), None
            while self.clock() - t0 < 0.8:
                got = float(p.CurrentValue)
                if abs(got - to) <= near:
                    break
                self.sleep(0.04)
            step = abs(float(p.CurrentSmallChange or 0))
        except Exception as e:
            return 1, f"slider \"{name}\" did not take the number ({str(e)[:60]}): drag it in a picture instead"
        try:
            undo.note("final", f"setting \"{name}\"", why="a slider moved through the app is not mine to move back")
        except Exception:
            pass
        if abs(got - to) <= near:
            return 0, f"set slider \"{name}\" to {got:g}"
        if step and abs(got - to) <= step:                       # (it moves in steps: the nearest one it has)
            return 0, f"set slider \"{name}\" to {got:g}, the nearest to {to:g} it takes"
        return 1, f"slider \"{name}\" is at {got:g}, not {to:g}: it did not take the number"

    def at(self, x, y):
        """What the window itself tells of the thing at that point of the screen, and of the small things it stands
        in: [{"name", "kind", "password"}], nearest first. 16 Dec 2026: a click at a point of a picture was judged by
        what the planner called the thing, and by the list, which a large window cuts short."""
        out = []
        try:
            from comtypes.gen.UIAutomationClient import tagPOINT
            a, _ = T.uia()
            el, walker = a.ElementFromPoint(tagPOINT(int(x), int(y))), a.ControlViewWalker
            for i in range(4):
                if not el:
                    break
                r = el.CurrentBoundingRectangle
                if i and (r.right - r.left > 500 or r.bottom - r.top > 120):
                    break                                    # (a pane, a page, the window: not the thing clicked)
                ctype = el.CurrentControlType
                out.append({"name": clean(el.CurrentName or "") or clean(el.CurrentHelpText or "")[:60], "kind": KIND.get(ctype), "type": ctype,
                            "password": bool(el.CurrentIsPassword) or (ctype == 50004 and T.is_password(el))})
                el = walker.GetParentElement(el)
        except Exception:
            pass
        return out

    def above(self, hwnd, rect):
        """The places, in real pixels of the screen, where another window lies over this one: [(l, t, r, b)]. Not
        its own menus, lists and tips (no title, of the same program), nor its own dialogs. 16 Dec 2026: a picture
        "of one window" was a piece of the screen, with whatever lay there: a notification, a chat, a private window."""
        import ctypes
        from ctypes import wintypes
        u, out, mine = self.u32, [], T.proc_of(hwnd)
        u.GetWindow.restype = wintypes.HWND
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(wintypes.HWND(int(hwnd)), ctypes.byref(pid))
        own, seen = pid.value, [False]

        def each(h, _):
            if seen[0] or int(h) == int(hwnd):
                seen[0] = True
                return 0                                     # (the windows are told from the top one down: the rest lie under it)
            H = wintypes.HWND(h)
            if not u.IsWindowVisible(H) or u.IsIconic(H) or u.GetWindowLongW(H, -20) & 0x20:      # (0x20: lets every click through)
                return 1
            cloaked, r = wintypes.DWORD(), wintypes.RECT()
            ctypes.windll.dwmapi.DwmGetWindowAttribute(H, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if cloaked.value:
                return 1
            if ctypes.windll.dwmapi.DwmGetWindowAttribute(H, 9, ctypes.byref(r), ctypes.sizeof(r)):
                u.GetWindowRect(H, ctypes.byref(r))
            box = (max(r.left, rect[0]), max(r.top, rect[1]), min(r.right, rect[2]), min(r.bottom, rect[3]))
            if box[2] - box[0] < 2 or box[3] - box[1] < 2:
                return 1
            p2 = wintypes.DWORD()
            u.GetWindowThreadProcessId(H, ctypes.byref(p2))
            owner = u.GetWindow(H, 4)
            for _ in range(8):
                nxt = u.GetWindow(owner, 4) if owner and int(owner) != int(hwnd) else None
                if not nxt:
                    break
                owner = nxt
            owned, title, proc = bool(owner and int(owner) == int(hwnd)), T.title_of(h), T.proc_of(h)
            if not title and (p2.value == own or proc == mine or owned):
                return 1                                  # (its own menu, drop-down or tip)
            if owned and p2.value == own and not T.is_private(proc, title):
                return 1                                  # (its own dialog)
            out.append(box)
            return 1
        u.EnumWindows(ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(each), 0)      # (BOOL: as c_bool a "stop" was not heard)
        return out if seen[0] else []

    def locked(self):
        """True while Windows shows its lock screen (the window in front is LockApp's), as screen.py tells it."""
        try:
            import ctypes, psutil
            from ctypes import wintypes
            pid = wintypes.DWORD()
            self.u32.GetWindowThreadProcessId(self.u32.GetForegroundWindow(), ctypes.byref(pid))
            return bool(pid.value) and psutil.Process(pid.value).name().lower() == "lockapp.exe"
        except Exception:
            return False

    def wake(self):
        """The display, when it has gone dark (awake.py). True when it was woken."""
        try:
            import awake
            return awake.ensure(self.sleep)
        except Exception:
            return False

    def sleep(self, s):
        time.sleep(s)

    def type(self, text):
        """(code, line): the text typed where the cursor is, by typetext.py itself: its refusals (a password field, a
        private window, his own screen), its look at the window before every 24 characters, its note for an undo."""
        import contextlib, io
        import typetext
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = typetext.main(["type", text], clocks=False)
        return code, out.getvalue().strip().splitlines()[-1] if out.getvalue().strip() else ""

    def key(self, combo):
        """(code, line): one of the few combinations a batch may press, refused where typing is refused."""
        import typetext
        import typing_keys as K
        import hands
        _, _, _, why = typetext.refusal()
        if why:
            return 2, f"REFUSED: {why}"
        K.combo(combo)
        hands.done()
        return 0, f"pressed {combo}"

    # ---- what a picture asks (look.py) ----
    def picture(self, hwnd):
        """(a picture of this window as it is on the screen, its place in real pixels)."""
        import ctypes
        from ctypes import wintypes
        from PIL import ImageGrab
        h, r, u = wintypes.HWND(int(hwnd)), wintypes.RECT(), self.u32
        if ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 9, ctypes.byref(r), ctypes.sizeof(r)):      # (9: without its shadow)
            u.GetWindowRect(h, ctypes.byref(r))
        vx, vy = u.GetSystemMetrics(76), u.GetSystemMetrics(77)
        l, t, rr, b = max(r.left, vx), max(r.top, vy), min(r.right, vx + u.GetSystemMetrics(78)), min(r.bottom, vy + u.GetSystemMetrics(79))
        if rr - l < 20 or b - t < 20:
            raise RuntimeError("the window is not on the screen")
        return ImageGrab.grab(bbox=(l, t, rr, b), all_screens=True), (l, t, rr, b)

    def window_at(self, x, y):
        """The window a click at that point of the screen would reach."""
        import ctypes
        from ctypes import wintypes
        u = self.u32
        u.WindowFromPoint.restype = u.GetAncestor.restype = wintypes.HWND
        h = u.WindowFromPoint(wintypes.POINT(x, y))
        return int(u.GetAncestor(wintypes.HWND(h), 2) or h or 0) if h else 0

    def point(self, verb, x, y, to=None, by=0):
        """(code, line): the mouse itself, only when it is still his to move (hands.py)."""
        import pyautogui as gui
        import hands
        gui.FAILSAFE, gui.PAUSE = True, 0.05

        def go(px, py):
            if verb == "drag":
                gui.moveTo(px, py)
                gui.mouseDown()
                try:
                    for i in range(1, 13):
                        gui.moveTo(px + (to[0] - px) * i // 12, py + (to[1] - py) * i // 12, _pause=False)
                        time.sleep(0.015)
                finally:
                    gui.mouseUp()
            else:
                {"click": gui.click, "double": gui.doubleClick, "right": gui.rightClick}[verb](px, py)
        try:
            if verb in ("up", "down", "left", "right") and by:
                hands.check()
                was = hands.cursor()
                self.u32.SetCursorPos(int(x), int(y))
                for _ in range(by):
                    self.u32.mouse_event(0x0800 if verb in ("up", "down") else 0x1000, 0, 0, 120 if verb in ("up", "right") else -120, 0)
                    time.sleep(0.02)
                if was:
                    time.sleep(0.06)
                    self.u32.SetCursorPos(int(was[0]), int(was[1]))
                hands.done()
            else:
                hands.click(int(x), int(y), go)
        except hands.Stopped as e:
            return hands.CODE, str(e)
        return 0, ""

    def named(self, h):
        """(program, title) of a window, for the question whether it is private."""
        try:
            return T.proc_of(h), T.title_of(h)
        except Exception:
            return "", "private"                         # (cannot tell whose it is: not read)

    def shows(self, text):
        """True, False or None (cannot tell): does the thing the keyboard is on hold what was just typed? Looked at
        here and nowhere kept or printed; never a password field. (16 Dec 2026: a sentence typed into a Notepad that
        had only just opened went nowhere, and was reported as typed.)"""
        try:
            a, U = T.uia()
            el = a.GetFocusedElement()
            if el.CurrentIsPassword:
                return None
            h = self.front()
            # (16 Dec 2026: this line passed the window's number where a program and a title are taken, raised, and
            # was caught below: so the look never happened and everything was "typed")
            if T.is_private(*self.named(h)):
                return None
            want = " ".join(text.split())[-40:]
            if len(want) < 4:
                return None
            got = None
            self.looked = True
            raw = el.GetCurrentPattern(10014)                    # TextPattern: a document
            if raw:
                got = raw.QueryInterface(U.IUIAutomationTextPattern).DocumentRange.GetText(200000)
            else:
                raw = el.GetCurrentPattern(10002)                # ValuePattern: a field
                if raw:
                    got = raw.QueryInterface(U.IUIAutomationValuePattern).CurrentValue
            if got is None:
                return None
            return want in " ".join(got.split())
        except Exception:
            return None

    def focused(self):
        """(name, kind) of the thing the keyboard is on, or None: what Enter would press (batch.py)."""
        try:
            a, _ = T.uia()
            el = a.GetFocusedElement()
            return clean(el.CurrentName or ""), KIND.get(el.CurrentControlType)
        except Exception:
            return None

    def click_quiet(self, it, say):
        """click(), its one line handed back instead of printed: (code, line)."""
        import contextlib, io
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.click(it, say)
        return code, out.getvalue().strip()

    def act(self, it, how):
        """Does it through the app's own pattern and returns how; "click" when the thing has no such way after all.
        Unsure when the app took the press but did not answer: it is not pressed a second time with the mouse."""
        import threading
        el = it["ref"]["el"]
        if how == "click":
            return "click"
        # In the background: the thing's own default action. 15 Dec 2026, Calculator and Chrome: Invoke brought the
        # window to the front every time, this one never, and both pressed once.
        if self.quiet and how != "expand":
            # (16 Dec 2026: this one had no clock on it: an app that did not answer held the whole tool until it was
            # stopped from outside, half a minute later, with nothing said of what had been pressed)
            late = threading.Timer(4.0, self._late, [it, how])
            late.daemon = True
            try:
                p = el.GetCurrentPattern(10018).QueryInterface(self.U.IUIAutomationLegacyIAccessiblePattern)
                if p.CurrentDefaultAction:
                    late.start()
                    p.DoDefaultAction()
                    return how
            except Exception:
                pass
            finally:
                late.cancel()
        if how == "focus":
            try:
                el.SetFocus()
                return "focus"
            except Exception:
                return "click"
        pid, iface = PATTERN[how]
        try:
            raw = el.GetCurrentPattern(pid)
            p = raw.QueryInterface(getattr(self.U, iface)) if raw else None
        except Exception:
            p = None
        if not p:
            return "click"
        # (a button that opens a dialog may not answer until the dialog is closed: then the line is said without it)
        late = threading.Timer(4.0, self._late, [it, how])
        late.daemon = True
        late.start()
        try:
            if how == "invoke":
                p.Invoke()
            elif how == "toggle":
                p.Toggle()
            elif how == "select":
                p.Select()
            elif it["ref"].get("expand") == 1:
                p.Collapse()
            else:
                p.Expand()
        except Exception as e:
            raise Unsure(str(e)[:120])
        finally:
            late.cancel()
        return how

    def _late(self, it, how):
        noted(it, how, self.say)
        if self.on_late:
            self.on_late(self.say + " (the app has not answered yet: a dialog of it may be open)")
        else:
            print(self.say + " (the app has not answered yet: a dialog of it may be open)")
        sys.stdout.flush()
        os._exit(0)

    def on_top(self, it, x, y):
        """Is the thing itself what a click at (x, y) would reach? Not when another window, or anything else, lies there."""
        try:
            from comtypes.gen.UIAutomationClient import tagPOINT
            hit, el = self.a.ElementFromPoint(tagPOINT(x, y)), it["ref"]["el"]
            for _ in range(12):
                if not hit:
                    return False
                if self.a.CompareElements(hit, el):
                    return True
                hit = self.walker.GetParentElement(hit)
        except Exception:
            pass
        return False

    def click(self, it, say):
        left, top, right, bottom = it["rect"]
        x, y = (left + right) // 2, (top + bottom) // 2
        if not self.on_top(it, x, y):
            print(f"Not pressed: \"{it['name']}\" has no way to be pressed but a mouse click, and something else lies on top of it. Bring its window to the front (elements.py front \"NAME OF THE APP\"), then try again.")
            return 2
        import screen
        return screen.click_at(x, y, say=say)


def show_act(w, it):
    """Every act shows where it happens (hands.acting: the click's ring, beside the act). Only when the thing is
    really what lies at that spot: not one covered by another window, scrolled away or with no place on the screen.
    Never raises, never holds the act."""
    try:
        left, top, right, bottom = it["rect"]
        if it.get("offscreen") or right <= left or bottom <= top:
            return False
        x, y = (left + right) // 2, (top + bottom) // 2
        if not w.on_top(it, x, y):
            return False
        import hands
        return bool(hands.acting(x, y))
    except Exception:
        return False


def noted(it, how, say):
    """For the record and for "undo that": a press cannot be taken back, and the answer to an undo says so."""
    if how not in ("invoke", "toggle", "click"):
        return                                           # a cursor put in a field, a row selected, a menu opened: nothing to take back
    try:
        undo.note("final", say.split(" (")[0].replace("pressed", "pressing", 1).replace("switched", "switching", 1).replace("clicked", "clicking", 1),
                  why="what an app did when something in it was pressed is not mine to take back")
    except Exception:
        pass


APPS = {"browser": ("chrome", "msedge", "firefox", "brave", "opera", "vivaldi"), "file explorer": ("explorer",), "edge": ("msedge",), "microsoft edge": ("msedge",),
        "google chrome": ("chrome",), "word": ("winword",), "powerpoint": ("powerpnt",), "vs code": ("code",), "terminal": ("windowsterminal",)}


def blank(app, items):
    """A browser that has told of its own buttons and of nothing in its page: it starts to describe a page only once it
    has been asked, and the first answer is empty (15 Dec 2026: the first look at a page just opened)."""
    return str(app or "").lower().replace(".exe", "") in APPS["browser"] and not any(it.get("page") for it in items)


def front(w, name, wait, most, peek=False):
    """`front "Notepad"`: that app's window is put in front and listed. Exit 1 when it has none (within --wait seconds).
    15 Dec 2026, the first benchmark in real windows: five of the pilot's seven tasks failed because the app they were
    about was open behind another window, or not there yet when the next look was taken.
    --peek (22 Dec 2026): listed just the same where it is, never brought up, and kept for no press: what the pilot
    plans on while he is still speaking (mind/pilot.js prepare), before anything may be done."""
    off = w.stopped()
    if off:
        print(off)
        return 3
    t0 = w.clock()
    while True:
        hits = w.of_app(name)
        if hits or w.clock() - t0 >= wait:
            break
        w.sleep(0.1)
    if not hits:
        print(f"No window of {clean(name)[:40]} is open.")
        return 1
    hwnd, app, title = hits[0]
    t1 = time.time()
    up = True if peek else w.bring(hwnd)
    try:
        import steplog
        steplog.note("front", getattr(w, "way", "") or "front", t1, time.time(), ok=up)
    except Exception:
        pass
    if not up:
        print(f"{nice(app)} is open, but Windows did not let it come to the front.")
        return 1
    shown, items, left, cut, says = [], [], 0, False, []
    for _ in range(8):                                       # (a window that has only just opened tells nothing yet)
        try:
            says = []
            items, cut = collect(w.root(hwnd), w.children, clock=w.clock, says=says)
        except Exception:
            items = []
        if len(items) > 3 and not blank(app, items):
            break
        w.sleep(0.15)
    shown, left = listing(items, None, most)
    if not peek:
        save(hwnd, shown, items)
    print(render(app, title, shown, left, cut, len(items), says))
    return 0


MARK = re.compile(r"""\s*(?:(\d{1,4}),(\d{1,4})|(["'])(.{1,200}?)\3)\s*=\s*(["'])(.{1,80}?)\5\s*(?:;|$)""")


def show(w, hwnd, app, text):
    """`show "'File' = 'open this first'; 120,300 = 'then here'"`: boxes over the window, for a few seconds, to show
    where something is. Nothing is pressed. A name as the list has it, or a point of the last picture (look.py)."""
    import subprocess, tempfile
    import look
    pos, want = 0, []
    while pos < len(text):
        m = MARK.match(text, pos)
        if not m or len(want) >= 5:
            print("Not shown: 'name' = 'a few words', or x,y = 'a few words', parted by ';', five at most.")
            return 1
        want.append(m)
        pos = m.end()
    try:
        items, _ = collect(w.root(hwnd), w.children, clock=w.clock)
    except Exception:
        items = []
    marks, miss = [], []
    for m in want:
        if m[4]:
            hit = [it for it in items if it["name"].lower() == clean(m[4]).lower() and not it["offscreen"] and it["rect"][2] > it["rect"][0]]
            if not hit:
                miss.append(m[4][:40])
                continue
            rect = hit[0]["rect"]
        else:
            rec, why = look.last(hwnd)
            at, why = look.point(w, hwnd, rec, int(m[1]), int(m[2]), same=False) if rec else (None, why)
            if not at:
                miss.append(f"{m[1]},{m[2]} ({why})")
                continue
            it = look.under(items, *at)                      # (the thing itself when the window tells of it)
            rect = it["rect"] if it and it["rect"][2] - it["rect"][0] < 500 and it["rect"][3] - it["rect"][1] < 120 else (at[0] - 34, at[1] - 22, at[0] + 34, at[1] + 22)
        marks.append({"rect": list(rect), "text": clean(m[6])})
    if not marks:
        print("Not shown: " + ("; ".join(miss) or "nothing to show") + " is not on the screen in this window.")
        return 1
    import ctypes
    sm, mid = w.u32.GetSystemMetrics, str(int(time.time() * 1000))
    now = P.data("marks-now.txt")
    with open(now, "w", encoding="utf-8") as f:
        f.write(mid)
    spec = os.path.join(tempfile.gettempdir(), f"assistant-marks-{mid}.json")
    try:
        scale = w.u32.GetDpiForWindow(ctypes.c_void_p(int(hwnd))) / 96
    except Exception:
        scale = 1
    with open(spec, "w", encoding="utf-8") as f:
        json.dump({"id": mid, "now": now, "hwnd": int(hwnd), "marks": marks, "seconds": 8 + 4 * len(marks), "scale": scale, "screen": [sm(76), sm(77), sm(76) + sm(78), sm(77) + sm(79)]}, f)
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    subprocess.Popen([exe if os.path.exists(exe) else sys.executable, os.path.join(HERE, "marks.pyw"), spec], creationflags=0x8 | 0x200, close_fds=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"shown: {len(marks)} in {nice(app)}" + (f"; not on the screen: {'; '.join(miss)}" if miss else ""))
    return 0


# ---------------- the commands ----------------
def options(a):
    o, rest, i = {"window": None, "kind": None, "max": "80", "dry": False, "name": False, "values": False, "look": False, "back": False, "budget": None, "wait": "0", "app": None, "peek": False}, [], 0
    while i < len(a):
        if a[i] in ("--dry", "--name", "--values", "--look", "--back", "--peek"):
            o[a[i][2:]] = True
        elif a[i] in ("--window", "--kind", "--max", "--budget", "--wait", "--app") and i + 1 < len(a):
            o[a[i][2:]] = a[i + 1]
            i += 1
        else:
            rest.append(a[i])
        i += 1
    return o, rest


ASK = ("Not pressed: {what} would {does}, and that waits for their spoken yes. Say in one sentence what you are about to press, then run it "
       "alone and by its full name: elements.py press \"{name}\". The guard holds that and tells you how to go on after the yes. "
       "A number, the beginning of a name or a yes that was already used does not press it.")


def needs_yes(it, how, cart=False):
    """'' or what pressing this thing does that cannot be taken back. Putting the cursor in a field or opening a
    menu is not the press of what it is named after. cart: the window is a shopping cart (R.in_cart), where taking
    an item out asks nothing."""
    if how in ("focus", "expand"):
        return ""
    does = R.pressing(it["name"], it["kind"], cart)
    if not does:
        does = R.around(plain(it["name"]), it["kind"], it.get("tip") or "", " ".join(it.get("dialog") or ()), cart)
        if does:
            R.hint(it["name"], does)                     # (the guard, which sees the name alone, then holds it too)
    return does


LOCKED = "The PC is locked: nothing on the screen can be worked until it is unlocked."


def window_of(w, o):
    """The window --window names; or, when its title is not found and --app was given, the one window of that program
    (a title that changes by the second, as a price in it does). 16 Dec 2026: `do` did not look here, and every step
    of the pilot is a `do`."""
    hwnd, app, title, err = w.window(o["window"])
    if not hwnd and o.get("app") and o["window"] and err.startswith("No window with") and hasattr(w, "of_app"):
        mine = [x for x in w.of_app(o["app"]) if x[1].lower().replace(".exe", "") == clean(o["app"]).lower().replace(" ", "")]
        if len(mine) == 1:
            hwnd, app, title, err = mine[0] + ("",)
    return hwnd, app, title, err


def main(a, world=None):
    began = steplog.born()
    # pressing things on their screen is the conversation's: a run nobody attends has no business with it (as typetext.py)
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        print("Not from a run that nobody attends.")
        return 1
    o, rest = options(a)
    cmd, target = (rest[0] if rest else ""), " ".join(rest[1:]).strip()
    Real.values = bool(o["values"])
    if cmd == "set":
        print("Not done: elements.py does not type. Put the cursor in the field with press \"its name\", then typetext.py type \"the text\" (it refuses password fields and can be undone).")
        return 1
    w = world or Real()
    if cmd in ("do", "front", "list", "press", "look", "show") and not o["dry"] and hasattr(w, "wake"):
        w.wake()                                         # (a display gone dark shows nothing, and Chrome tells nothing: awake.py)
        # 21 Dec 2026: with the lock screen in front, each request spent 7 to 9 s trying to bring a window up, then
        # said that the app could not be brought there. Nothing on the screen can be worked until it is unlocked.
        if getattr(w, "locked", None) and w.locked():
            print(LOCKED)
            return 1
    if cmd == "do":
        import batch                                     # (several steps in one call: batch.py)
        return batch.run(sys.modules[__name__], w, o, target)
    if cmd == "front" and target:
        try:
            return front(w, target, max(0.0, min(8.0, float(o["wait"]))), max(1, min(300, int(o["max"]))), peek=bool(o["peek"]))
        except ValueError:
            print("Not done: --wait and --max take a number.")
            return 1
    if cmd not in ("list", "press", "look", "show") or (cmd == "press" and not target):
        print(__doc__)
        return 1
    kinds = None
    if o["kind"]:
        asked = [k.strip().lower().rstrip("s") for k in o["kind"].split(",") if k.strip()]
        if any(k not in FILTER for k in asked):
            print("Not done: --kind takes " + ",".join(FILTER) + ".")
            return 1
        kinds = set().union(*(FILTER[k] for k in asked))
    try:
        most = max(1, min(300, int(o["max"])))
    except ValueError:
        most = 80
    hwnd, app, title, err = window_of(w, o)
    if err:
        print(err)
        return 1
    if T.is_private(app, title):
        print("private window, not read: nothing in it is listed or pressed.")
        return 2
    if cmd == "look":
        import look                                      # (a picture of this one window: look.py)
        try:
            at = [int(v) for v in target.split(",")] if target.count(",") == 1 and target.replace(",", "").isdigit() else None
            pic = look.take(w, hwnd, at)
        except Exception as e:
            print(f"No picture of this window: {str(e)[:120]}")
            return 1
        print(f"{nice(app)} - {title[:60]}\n{pic}")
        return 0
    if cmd == "show":
        return show(w, hwnd, app, target)
    last = load()
    number = cmd == "press" and target.isdigit() and not o["name"]
    if cmd == "press" and last and last.get("hwnd") != int(hwnd) and (number or not o["window"]):
        # (they may have gone to another window since the list: a press must never land in a window that was not looked at)
        print("Not pressed: the window in front is not the one that was listed: list again" + ("." if number else ", or name the window with --window."))
        return 1
    if number and not last:
        print(f"Not pressed: there is no recent list to take number {target} from: list again.")
        return 1
    try:
        # (--budget: a shorter look, for the list the app attaches to a request by itself: app/features/screen/preflight.js)
        budget = min(BUDGET, max(0.05, float(o["budget"]))) if o["budget"] and cmd == "list" else BUDGET
    except ValueError:
        budget = BUDGET
    try:
        says = []
        items, cut = collect(w.root(hwnd), w.children, clock=w.clock, budget=budget, says=says)
    except Exception:
        print("This window cannot be read that way here. Look at it instead: screen.py shot active, then click.")
        return 1
    for _ in range(5):
        if cmd != "list" or o["budget"] or not blank(app, items):
            break
        w.sleep(0.2)
        says = []
        items, cut = collect(w.root(hwnd), w.children, clock=w.clock, budget=budget, says=says)
    if cmd == "list":
        shown, left = listing(items, kinds, most)
        save(hwnd, shown, items)
        print(render(app, title, shown, left, cut, len(items), says))
        return 0
    if number:
        rec = next((r for r in last.get("items") or [] if r.get("n") == int(target)), None)
        it = by_number(rec, items) if rec else None
        if not it:
            print(f"Not pressed: number {target} is " + ("not in the last list" if not rec else "no longer there as it was listed") + ": list again.")
            return 1
    else:
        pool = [it for it in items if not kinds or it["kind"] in kinds]
        got, hit = find(pool, target)
        what = "/".join(sorted(kinds)) if kinds else "thing"
        if got == "none":
            import difflib
            near = difflib.get_close_matches(clean(target).lower(), sorted({it["name"].lower() for it in pool if it["name"]}), n=3, cutoff=0.6)
            names = [next(it["name"] for it in pool if it["name"].lower() == n) for n in near]
            print(f"No {what} named \"{target}\" in {nice(app)}." + (" Closest: " + ", ".join(f"\"{n[:40]}\"" for n in names) + "." if names else "")
                  + (" The look was cut short, so it may still be there: look at the screen." if cut else ""))
            return 1
        if got == "many":
            shown = sorted(hit, key=lambda it: (rank(it), it["rect"][1] // 10, it["rect"][0]))[:12]
            save(hwnd, shown, items)
            print(f"Several things fit \"{target}\" in {nice(app)}; nothing was pressed. Say which by its number (press 1, press 2 ...):")
            print("\n".join(line(i + 1, it, where=True) for i, it in enumerate(shown)) + (f"\n({len(hit) - len(shown)} more)" if len(hit) > len(shown) else ""))
            return 1
        it = hit
    how = plan(it)
    what = f"{it['kind']} \"{it['name']}\"" if it["name"] else f"{it['kind']} (no name)"
    if how == "password":
        print(f"Not pressed: \"{it['name']}\" is a password field. I never read, press or type in those.")
        return 2
    if how == "disabled":
        print(f"Not pressed: {what} is disabled (greyed out) in {nice(app)}.")
        return 2
    why = w.stopped()
    if why:
        print(why)
        return 3
    off = f"Not pressed: {what} has no way to be pressed but a mouse click, and it is not on the screen. Scroll to it first."
    if how == "click" and it["offscreen"]:
        print(off)
        return 2
    # 15 Dec 2026: "Send", "Pay now" and "Delete" were pressed as easily as "File". Their spoken yes first, the one
    # the guard took for this very command (engine/guard/screenrisk.py): asked for here again, so the guard is not the only gate.
    cart = R.in_cart(app, title)
    does, yes = needs_yes(it, how, cart), None
    if does == R.NO_CART and R.cart_page(o["window"]):
        R.hint(it["name"], R.CLAIMED)                    # (--window said cart, the window is none: the guard holds it from now on)
    if o["dry"]:
        print(f"would press {what} in {nice(app)} ({WAY[how]})" + (f"; it would {does}: only after their spoken yes" if does else ""))
        return 0
    if does:
        yes = R.grant()
        if not (yes and yes.covers(it["name"])):
            print(ASK.format(what=what, does=does, name=it["name"][:60]))
            return 2
        yes.use()
    w.say = said(it, how, app)
    if how != "click":
        show_act(w, it)                                  # (a real click shows its own ring first: hands.click)
    try:
        did = w.act(it, how)
    except Unsure as e:
        print(f"Not sure: {nice(app)} took the press of {what} but did not confirm it ({e}). It may be done: look before trying again.")
        return 1
    if did == "click":
        if it["offscreen"]:
            print(off)
            return 2
        does = needs_yes(it, "click", cart)              # (it could not be opened or focused after all: a click presses it)
        if does and not yes:
            yes = R.grant()
            if not (yes and yes.covers(it["name"])):
                print(ASK.format(what=what, does=does, name=it["name"][:60]))
                return 2
            yes.use()
        say = said(it, "click", app)
        code = w.click(it, say)
        if code == 0:
            noted(it, "click", say)
        steplog.note("press", "click", began, time.time(), ok=code == 0)
        return code
    noted(it, did, w.say)
    steplog.note("press", "press", began, time.time())
    print(w.say)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
