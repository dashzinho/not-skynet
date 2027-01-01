"""Where everything in Assistant lives, in one place. Every Python part imports this instead of building paths itself:

    import os, sys; sys.path.insert(0, os.path.join(<the product folder>, "app", "core", "engine", "settings")); import notskynet_paths as P

The app (paths.js next to this file) uses the same layout. The product (this repository) and the instance (one person's Assistant:
~/not-skynet-brain, or NOTSKYNET_HOME) never mix: instance/config (settings, identity), instance/brain (what he knows),
instance/state (throwaway). Which instance file lives where is in layout.json next to this file; ask for a file by name with
P.data("settings.json")."""
import json
import os
import re
import sys

ROOT = os.environ.get("NOTSKYNET_ROOT") or os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
_REAL, _OLD, _NOW, _WAS = (os.path.join(os.path.expanduser("~"), d) for d in ("not-skynet-brain", "Brain", ".notskynet", ".aissistant"))
# (20 Dec 2026: the folder had another name; one that could not be moved yet is still the instance: engine/run/moved.js)
# (29 Dec 2026: one folder, ~/not-skynet-brain or ~/Brain before, with his part in self and state: paths.js says how, and has the same rule)
def _same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
def _pages_in(d):
    return next((p for p in (os.path.join(d, n) for n in ("wiki", "pages")) if os.path.isdir(os.path.join(p, "me"))), d) if d else d
_LIVES = next((d for d in (_REAL, _OLD) if os.path.isfile(os.path.join(d, "self", "settings", "instance.json"))), "")
_GIVEN = os.environ.get("NOTSKYNET_HOME") or ""
if _GIVEN and _LIVES and any(d != _LIVES and _same(_GIVEN, d) for d in (_OLD, _NOW)):
    _GIVEN = ""
HOME_DIR = _GIVEN or _LIVES or next((d for d in (_NOW, _WAS) if os.path.isdir(os.path.join(d, "config"))), "") \
    or (_REAL if _pages_in(_REAL) != _REAL else _NOW if os.path.isdir(os.path.join(_OLD, "me")) else _OLD if _pages_in(_OLD) != _OLD else _REAL)
REAL = any(_same(HOME_DIR, d) for d in (_REAL, _OLD, _NOW))      # the person's own, not a trial beside it
_ONE = any(_same(HOME_DIR, d) for d in (_REAL, _OLD)) or os.path.isdir(os.path.join(HOME_DIR, "self"))
BRAIN = os.path.join(HOME_DIR, "self" if _ONE else "brain")
CONFIG = os.path.join(BRAIN, "settings") if _ONE else os.path.join(HOME_DIR, "config")
STATE = os.path.join(HOME_DIR, "state")


def area(rel):
    """'config/x', 'brain/x', 'state/x', as layout.json says it -> where that is"""
    top, *rest = rel.split("/")
    return os.path.join({"config": CONFIG, "brain": BRAIN, "state": STATE}.get(top) or os.path.join(HOME_DIR, top), *rest)


try:
    with open(os.environ.get("NOTSKYNET_LAYOUT") or os.path.join(ROOT, "app", "core", "engine", "settings", "layout.json"), encoding="utf-8") as _f:
        LAYOUT = json.load(_f)
except Exception:
    LAYOUT = {}


# the folders the layout names exist before anything is written into them (in an instance that exists already)
try:
    if os.path.isdir(CONFIG if _ONE else HOME_DIR):
        for _k, _v in LAYOUT.items():
            _d = os.path.dirname(_v) if "." in _k or os.path.dirname(_v) == "state/live" else _v      # (what stands in state/live is a file: paths.js)
            if _k != "_" and (_d.startswith("state/") or _d in ("brain/tracking", "brain/upkeep")):
                os.makedirs(area(_d), exist_ok=True)
except Exception:
    pass


def data(*parts):
    """data("settings.json") -> <instance>/config/settings.json; data("logs", "x.log") -> <instance>/state/logs/x.log"""
    if not parts:
        return STATE
    where = LAYOUT.get(parts[0])
    return os.path.join(area(where), *parts[1:]) if where else os.path.join(STATE, *parts)


# the body, one folder per ability (see docs/ARCHITECTURE.md)
APP = os.path.join(ROOT, "app")
WIKI = os.path.join(APP, "core", "memory")      # the folder `python -m brain` is found in, the program of the pages (it was app/wiki until 29 Dec 2026)
CORE = os.path.join(APP, "core")                # wiring, paths, settings, server, healing
EARS = os.path.join(APP, "features", "ears")                # listener, voiceprint
VOICE = os.path.join(APP, "features", "voice")              # text to speech
SCREEN = os.path.join(APP, "features", "screen")            # window, orb, card, pop-ups, tray
DESKTOP = SCREEN                                # old name
MIND = os.path.join(CORE, "mind")                # requests, replies, workers: what he does with what is asked
ENGINE = os.path.join(CORE, "engine")            # what everything else is plugged into
RUNS = os.path.join(ENGINE, "run")               # start, server, schedule, health and healing
GUARD = os.path.join(ENGINE, "guard")            # what may be done, and whose yes it needs
PLUGS = os.path.join(ENGINE, "plugs")            # how a feature, a model or an account of theirs is reached
SETUP = os.path.join(ENGINE, "settings")         # this folder: places, settings, languages
EVOLVE = os.path.join(CORE, "evolve")            # how he looks at himself, and how a person changes the product
RECORD = os.path.join(CORE, "memory", "record")  # what was said, kept, and recall over it
MODELS = os.path.join(APP, "features", "models")            # what he can think with, a folder each
PRESENCE = os.path.join(APP, "features", "presence")        # what he does by himself around their day
REMINDERS = os.path.join(APP, "features", "reminders")
APPS = os.path.join(APP, "features", "abilities", "apps")   # the kits for working apps, and the apps
ACT = os.path.join(APP, "gateway", "act")
# the brain's program is one package in several folders (app/core/memory/brain/__init__.py): these beside WIKI/brain
WIKI_PARTS = [os.path.join(APP, *p.split("/")) for p in ("core/memory/read", "core/memory/learn", "core/memory/write", "features/sources", "gateway/read", "gateway/act")]
ABILITIES = os.path.join(ROOT, "app", "features", "abilities")     # optional abilities shipped with the product
STARTER = os.path.join(ROOT, "starter")               # what a new instance starts with
def _down(old, *new):
    """What was downloaded for him: in <product>/downloads, or where it lay until 29 Dec 2026 while it is still there (run/moved.js)"""
    return old if os.path.isdir(old) else os.path.join(ROOT, "downloads", *new)


MODEL = _down(os.path.join(ROOT, "model"), "model")             # downloaded speech models
CHATTERBOX = _down(os.path.join(STATE, "voice-engines", "chatterbox"), "voice-engines", "chatterbox")      # the natural voice, a Python of its own
SMART_TURN = _down(os.path.join(STATE, "voice-engines", "smart-turn"), "voice-engines", "smart-turn")
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
PYW = os.path.join(ROOT, "venv", "Scripts", "pythonw.exe")

# The engine's modules are found by their names wherever this one is (last on the path: nothing here stands in for a module
# of whoever imports it, or of Python itself)
# (by where this file is, not by ROOT: that may name another product, which is worked on from here)
_BESIDE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
# (a work copy borrows the Python of the product it was made from, and that names the product's folders: of those only this
# one's own are looked in, or a test of the copy would run the other's code)
sys.path[:] = [_d for _d in sys.path if not re.search(r"[\\/]app[\\/](?:wiki|core(?:[\\/]engine[\\/]settings|[\\/]memory)?|features[\\/]abilities[\\/]apps)$", _d)
               or os.path.normcase(os.path.abspath(_d)).startswith(os.path.normcase(_BESIDE) + os.sep)]
# (names of before 29 Dec 2026, for a tool somebody made: nothing here uses them)
ROUTINE, MEMORY, BRAIN_CODE, HARNESSES, SEED = PRESENCE, RECORD, RECORD, MODELS, STARTER
for _d in (SETUP, RUNS, GUARD, PLUGS, EVOLVE, APPS, REMINDERS, EARS, PRESENCE, RECORD):
    _d = os.path.join(_BESIDE, os.path.relpath(_d, ROOT))
    if _d not in sys.path:
        sys.path.append(_d)

# the instance
DATA = STATE                                    # old name: anything unnamed is state
DISPLAY = os.environ.get("NOTSKYNET_DISPLAY_DIR") or data("display")   # pages Assistant shows
LOGS = data("logs")
LOG = data("logs", "assistant.log")
LOG_OLD = data("logs", "assistant.old.log")
ENDPOINT = data("endpoint.json")                # port and token of the running app
SETTINGS = data("settings.json")
PROMPT = data("voice-prompt.txt")               # his instructions (brain/instructions.md)
SKILLS = data("skills")


def _own_brain():
    """(folder, library) of the brain of its own that settings.json "brain" names, "" for what it does not: see
    paths.js, which reads it the same way."""
    try:
        with open(SETTINGS, encoding="utf-8-sig") as f:
            own = json.load(f).get("brain")
        named = [own.get(k) for k in ("home", "code")]
    except Exception:
        # (a settings file that cannot be read must not open the pages that lie beside it to the guards' eyes)
        beside = _pages_in(HOME_DIR)
        return (beside if _ONE and os.path.exists(SETTINGS) and beside != HOME_DIR else ""), ""
    home, code = (os.path.abspath(os.path.expanduser(v.strip())) if isinstance(v, str) and v.strip() else "" for v in named)
    return _pages_in(home), (code or WIKI) if home else code


SHARED_HOME, SHARED_CODE_SET = _own_brain()     # as the setting has them, there or not (the guards go by these)
SHARED = bool(SHARED_HOME and SHARED_CODE_SET and os.path.isdir(os.path.join(SHARED_HOME, "me"))
              and os.path.isfile(os.path.join(SHARED_CODE_SET, "brain", "__main__.py")))      # what he knows is in a brain other AIs use too
# that brain's settings: learning beside its wiki, or settings, its name before; else ~/.brain (app/core/memory/read/settings.py)
_BESIDE_PAGES = [os.path.join(os.path.dirname(SHARED_HOME), n) for n in ("learning", "settings")] if os.path.basename(SHARED_HOME).lower() in ("wiki", "pages") else []
_DOT = os.path.join(os.path.expanduser("~"), ".brain")
# (a folder of their own that happens to be called wiki: its settings are where they were)
_LOOK = _BESIDE_PAGES + ([_DOT] if re.search(r"[\\/]wiki$", SHARED_HOME, re.I) and not re.search(r"[\\/](?:not-skynet-)?brain[\\/]wiki$", SHARED_HOME, re.I) else [])
BRAIN_SETTINGS = os.environ.get("BRAIN_SETTINGS") or next((d for d in _LOOK if os.path.isdir(d)), "") \
    or (_BESIDE_PAGES[os.path.basename(SHARED_HOME).lower() == "pages"] if _BESIDE_PAGES else _DOT)
# ...and the folder that holds both, when it is the brain's own (pages may as well lie in a folder with other work)
BRAIN_ROOT = os.path.dirname(SHARED_HOME) if re.search(r"[\\/](?:not-skynet-)?brain[\\/](?:wiki|pages)$", SHARED_HOME, re.I) else ""
# ...with both names the person's own has had, there or not: a program of before the move may make the old one again
BRAIN_ROOTS = list(dict.fromkeys(d for d in (BRAIN_ROOT, *((_REAL, _OLD) if REAL and SHARED_HOME else ())) if d))
# ...and the settings under both their names (the guards close them all)
BRAIN_SETS = list(dict.fromkeys([BRAIN_SETTINGS, _DOT, *_BESIDE_PAGES, *(os.path.join(d, n) for d in BRAIN_ROOTS for n in ("learning", "settings"))])) if SHARED_HOME else []
# ...in which only this is not the brain's: his own part. Whatever else is there, or comes there, is closed to every AI
BRAIN_MINE = [d for d in BRAIN_ROOTS if _same(os.path.realpath(d), os.path.realpath(HOME_DIR))]      # (the one he lives in; the other is closed whole)
BRAIN_OPEN = [BRAIN, STATE] if BRAIN_MINE else []
SHARED_LOST = "" if SHARED else SHARED_HOME     # ...or should be, and it cannot be reached
KNOWLEDGE, SHARED_CODE = (SHARED_HOME, SHARED_CODE_SET) if SHARED else (BRAIN, "")      # where what he knows is
PROFILE = os.path.join(KNOWLEDGE, "me") if SHARED else os.path.join(BRAIN, "profile.md")     # who he is, always in Assistant's head (a folder of pages in a brain of its own)
JOURNAL = os.path.join(BRAIN, "days" if SHARED_HOME else "journal")      # one file per day: what was talked about, decided, left open (his own, wherever the pages are: paths.js)
RESEARCH = os.path.join(BRAIN, "sheets" if SHARED_HOME else "research")  # fact sheets from research
RAW = os.path.join(BRAIN, "raw")                # the record: one file per day, append-only (memory/record/raw.py)
CHECKS = os.path.join(KNOWLEDGE, "checks.jsonl") if SHARED else data("checks.jsonl")                  # "do you remember...?" questions recall must keep answering
INDEX = data("index")                           # search indexes: derived from the brain, rebuilt at any time


def read_json(path, default=None):
    """a JSON file (a byte-order mark is fine), or default"""
    try:
        with open(path, encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return default


def read_jsonl(path, since=0, tail=0):
    """The rows of a log, one JSON object a line, that have a time "t" of `since` or later (a row without "t" counts
    as 0). A line that is not an object (the last, half written; a bare number) is passed over, and so is a row whose
    "t" is not a number (15 Dec 2026: "t": null made a whole report fail). tail: read no more than this many bytes
    from the end. A file that is not there is no rows. (16 Dec 2026: one reader; six tools had their own, and only
    one of them had that fix.)"""
    out = []
    try:
        with open(path, "rb") as f:
            if tail and os.path.getsize(path) > tail:
                f.seek(-tail, os.SEEK_END)
                f.readline()                                    # (the line the cut fell in)
            for raw in f:
                try:
                    e = json.loads(raw.decode("utf-8", errors="replace"))
                except ValueError:
                    continue
                if not isinstance(e, dict):
                    continue
                t = e.get("t", 0)
                if isinstance(t, (int, float)) and not isinstance(t, bool) and t >= since:
                    out.append(e)
    except OSError:
        pass
    return out


class lock:
    """One call at a time changes a file (read, change, write): `with P.lock(FILE): ...`. Two at once used to lose
    one's change (2 Dec 2026 review: eight adds in parallel kept five). A lock left by a call that died is taken
    over at once on Windows, where nobody can remove one that is still held open (they cut him off in the middle of an add, and
    the next question about their bills waited half a minute), elsewhere after thirty seconds; a file that stays busy raises TimeoutError."""
    def __init__(self, path, wait=15):
        self.p, self.wait, self.fd = str(path) + ".lock", wait, None

    def __enter__(self):
        import time
        os.makedirs(os.path.dirname(self.p), exist_ok=True)
        t0 = time.time()
        while True:
            try:
                self.fd = os.open(self.p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                return self
            except (FileExistsError, PermissionError):
                try:
                    if os.name == "nt" or time.time() - os.path.getmtime(self.p) > 30:
                        os.remove(self.p)
                except OSError:
                    pass
                if time.time() - t0 > self.wait:
                    raise TimeoutError(f"{os.path.basename(self.p)[:-5]} is busy (another call holds it)")
                time.sleep(0.03)

    def __exit__(self, *a):
        try:
            os.close(self.fd); os.remove(self.p)
        except OSError:
            pass


def read_kept(path, default):
    """A file of theirs that a tool reads, changes and writes back. Missing: `default`. There but unreadable (cut
    off, hand-edited wrong): it is kept aside under another name first, and said on stderr, so that the next save
    never wipes what it held (2 Dec 2026 review: one add after a truncated file left only the new entry)."""
    import sys, time
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8-sig") as f:
            d = json.load(f)
        if isinstance(d, type(default)):
            return d
        why = "it is not the kind of list it should be"
    except (OSError, ValueError) as e:
        why = str(e)[:80]
    aside = path + time.strftime(".unreadable-%Y%m%d-%H%M%S")
    try:
        os.replace(path, aside)
        print(f"{os.path.basename(path)} could not be read ({why}); kept as {os.path.basename(aside)}, starting again from nothing", file=sys.stderr)
    except OSError:
        pass
    return default


def write_kept(path, data):
    """Whole or not at all, under its own temporary name; on Windows the swap is tried again while a reader has the file open."""
    import time
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    for i in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    os.replace(tmp, path)


def endpoint():
    """The running app's {port, token, pid}, or None."""
    return read_json(ENDPOINT)


def settings():
    return read_json(SETTINGS, {}) or {}


def projects():
    """Where their code lives (paths.js projects() is the same): settings "projectsFolder", else the first of
    ~/Code Projects, ~/Projects, ~/source/repos, ~/code that exists, else the home folder."""
    home = os.path.expanduser("~")
    for d in (str(settings().get("projectsFolder") or "").strip(), os.path.join(home, "Code Projects"), os.path.join(home, "Projects"),
              os.path.join(home, "source", "repos"), os.path.join(home, "code")):
        if d and os.path.isdir(d):
            return d
    return home




def profile():
    """config/profile.json: name, city, chrome_profile..."""
    return read_json(data("profile.json"), {}) or {}


def product():
    """app/core/engine/settings/product.json: what the product is called, and the assistant's name until someone chooses one."""
    return read_json(os.path.join(os.path.dirname(os.path.abspath(__file__)), "product.json"), {}) or {}


def assistant():
    """What the assistant is called: the person's own choice (profile.json "assistant"), else the product's default.
    A name is a word or two: a letter first, then letters, digits, spaces or dashes, at most 24 characters (it goes into the prompt and into the
    pattern the ear wakes on); anything else is not a name and the default stands. The same rule as engine/settings/paths.js."""
    import re as _re
    own = str(profile().get("assistant") or "").strip()
    if _re.fullmatch(r"[^\W\d_][\w \-]{1,23}", own) and "_" not in own:
        return own
    return str(product().get("assistant") or "Assistant")


def self_pages():
    """The pages about the assistant in a brain of its own, how they want him to be (paths.js, selfPages)."""
    import re as _re
    at = lambda n: os.path.join(KNOWLEDGE, "systems", f"{n}.md")
    own = (read_json(os.path.join(BRAIN_SETTINGS, "named.json"), {}) or {}).get("page") if SHARED else ""
    return [at(n) for n in dict.fromkeys(("not-skynet", own if own and os.path.exists(at(own)) else _re.sub(r"[\W_]+", "-", assistant().lower())))]


def brain_rel(path):
    """A file of his memory as it is named to him: from the folder that holds what he knows, else from his own."""
    return os.path.relpath(path, KNOWLEDGE if in_shared(path) else BRAIN).replace(os.sep, "/")


def in_shared(path):
    """Is it a file of the brain of its own?"""
    return SHARED and os.path.normcase(os.path.abspath(path)).startswith(os.path.normcase(KNOWLEDGE).rstrip(os.sep) + os.sep)


def person():
    """How to refer to the person in what is told to the model: profile.json "pronouns" (he / she), else "they".
    Keys: he, him, his, himself, is, s (verb ending: "he prefers" / "they prefer"), He, His."""
    import re as _re
    pr = str(profile().get("pronouns") or "").lower()
    if _re.match(r"\s*(he|him|his)\b", pr):
        w = dict(he="he", him="him", his="his", himself="himself", is_="is", s="s")
    elif _re.match(r"\s*(she|her)\b", pr):
        w = dict(he="she", him="her", his="her", himself="herself", is_="is", s="s")
    else:
        w = dict(he="they", him="them", his="their", himself="themselves", is_="are", s="")
    w["is"] = w.pop("is_")
    w["He"], w["His"] = w["he"].capitalize(), w["his"].capitalize()
    return w


def personal():
    """Things only this person's Assistant knows about (config/personal.json): extra hot words, apps and sites, which
    connectors mean what. The product ships neutral defaults; this grows with the person."""
    return read_json(data("personal.json"), {}) or {}


def _installed_apps():
    """The apps of this PC by name, small letters and no spaces: the Start menu's shortcuts and the Store apps' folders."""
    import re as _re
    names = []
    for base in (os.environ.get("APPDATA"), os.environ.get("PROGRAMDATA")):
        for _d, _s, files in os.walk(os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs")) if base else ():
            names += [f[:-4] for f in files if f.lower().endswith(".lnk")]
    try:
        names += os.listdir(os.path.join(os.environ.get("LOCALAPPDATA") or "", "Packages"))
    except OSError:
        pass
    return [_re.sub(r"[^a-z0-9]", "", n.lower()) for n in names]


def abilities():
    """Every ability, the same list as engine/plugs/abilities.js: the product's, then their own (which win by name), each
    {"name", "dir", "own", "on", "missing", "manifest"}. Whoever acts for an ability asks for those that are "on"."""
    import re as _re
    by, on, apps = {}, settings().get("abilities") or {}, None
    for own, base in ((False, ABILITIES), (True, os.path.join(BRAIN, "abilities"))):
        for d in sorted(os.listdir(base)) if os.path.isdir(base) else ():
            m = read_json(os.path.join(base, d, "ability.json"))
            if isinstance(m, dict):
                name = str(m.get("name") or d)
                by[name] = {"name": name, "dir": os.path.join(base, d), "own": own, "manifest": m}
    for a in by.values():
        lacks, needs = [], a["manifest"].get("needs")
        for n in needs if isinstance(needs, list) else ():
            if not isinstance(n, dict):
                continue
            if n.get("app"):
                apps = _installed_apps() if apps is None else apps
                if not any(_re.sub(r"[^a-z0-9]", "", str(n["app"]).lower()) in x for x in apps):
                    lacks.append(f"{n.get('called') or n['app']} is not on this PC")
            if n.get("country") and str(profile().get("country") or "").upper() != n["country"]:
                lacks.append(f"only for people in {n['country']} (country in self/settings/profile.json)")
        a["missing"] = lacks
        a["on"] = bool(on[a["name"]]) if a["name"] in on else a["manifest"].get("default") is not False and not lacks
    return sorted(by.values(), key=lambda a: a["name"])


# ---- the kit: what every tool and ability needs, so none of them builds it again ----

def fwd(p):
    """A path with forward slashes, the way the instructions and messages to Assistant write them."""
    return str(p).replace("\\", "/")


def call_app(path, params=None, body=None, timeout=3, as_json=False):
    """Ask the running app (its local server): call_app("/state"), call_app("/dcmd", {"c": "close"}),
    call_app("/say", body={"text": "Hi"}). The text (or JSON) it answered, or None when it is not running or failed."""
    import urllib.parse, urllib.request
    # a run nobody attends (a routine, a worker) only looks: speaking, showing and steering are the conversation's
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1" and not (path in ("/state", "/stagestate", "/calendar") or (path == "/work" and (params or {}).get("do") == "list")):
        return None
    e = endpoint()
    if not e:
        return None
    # (k: the key of this run of the app, in the environment of its own children only: engine/run/server.js)
    q = urllib.parse.urlencode({**(params or {}), "t": e["token"], **({"k": os.environ["NOTSKYNET_KEY"]} if os.environ.get("NOTSKYNET_KEY") else {})})
    url = f"http://127.0.0.1:{e['port']}{path}?{q}"
    try:
        if body is None:
            r = urllib.request.urlopen(url, timeout=timeout)
        else:
            r = urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout)
        text = r.read().decode("utf-8", "replace")
        return json.loads(text) if as_json else text
    except Exception:
        return None


def say(text, interrupt=False, hook=False):
    """Say it with Assistant's voice (through the app). False when the app is not there (the caller falls back)."""
    return call_app("/say", body={"text": str(text), "interrupt": bool(interrupt), "source": "hook" if hook else ""}) is not None


def page(name, html, quiet=False):
    """Write a display page (body HTML) and say so the way Assistant reads it ("Display page written: name")."""
    os.makedirs(DISPLAY, exist_ok=True)
    path = os.path.join(DISPLAY, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    if not quiet:
        print(f"Display page written: {name}")
    return path


UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"


def fetch(url, timeout=15, as_json=False, headers=None, max_bytes=None, raw=False):
    """GET a web page or API, the same way for every tool (a browser's User-Agent, a timeout, the page's own charset).
    raw=True gives the bytes. Raises on failure."""
    import re, urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = r.read(max_bytes) if max_bytes else r.read()
        m = re.search(r"charset=([\w-]+)", r.headers.get("Content-Type", ""))
    if raw:
        return data
    text = data.decode(m.group(1) if m else "utf-8", "replace")
    return json.loads(text) if as_json else text


def install():
    """Make `import notskynet_paths` work for the venv's Python from anywhere (a notskynet.pth in its site-packages)."""
    import glob
    # a worktree (app/core/evolve/change.py) borrows the real venv through a link: never point that venv at the worktree
    if os.path.normcase(os.path.realpath(os.path.join(ROOT, "venv"))) != os.path.normcase(os.path.abspath(os.path.join(ROOT, "venv"))):
        return
    for sp in glob.glob(os.path.join(ROOT, "venv", "Lib", "site-packages")) + glob.glob(os.path.join(ROOT, "venv", "lib", "python*", "site-packages")):
        f = os.path.join(sp, "notskynet.pth")
        try:
            both = f"{SETUP}\n{APPS}\n{WIKI}\n"           # (APPS: an ability begins with `import appkit`; WIKI: `python -m brain` from any folder)
            if not os.path.exists(f) or open(f, encoding="utf-8").read() != both:
                open(f, "w", encoding="utf-8").write(both)
        except OSError:
            pass


if __name__ == "__main__":
    install()
    print(f"notskynet_paths is importable from the venv ({SETUP})")


def own_tool_argv(cmd):
    """A command that was STORED to be run later without anyone looking (a goal's check, a tool's way back for undo):
    [python, script, args...] when it is one of Assistant's own Python tools (the product's app and abilities, or an
    ability in the brain) whose code would not need a yes; None for anything else. Never through a shell.
    (1 Dec 2026, review: goals.py set 1 check "rm -rf ..." was run by the weekly look with shell=True and no yes.)"""
    import shlex, sys
    try:
        parts = [str(x) for x in cmd] if isinstance(cmd, (list, tuple)) else [x.strip("\"'") for x in shlex.split(str(cmd), posix=False)]
    except ValueError:
        return None
    if parts and (parts[0] in ("PY", "python", "python3", "py") or os.path.basename(parts[0]).lower() in ("python.exe", "pythonw.exe", "python")):
        parts = parts[1:]
    if not parts or not parts[0].lower().endswith(".py") or any(x in ("&&", "||", "|", ";", ">", ">>", "<", "&") for x in parts):
        return None
    script = os.path.normpath(parts[0] if os.path.isabs(parts[0]) else os.path.join(ROOT, parts[0]))
    low = script.replace("\\", "/").lower()
    homes = [os.path.join(ROOT, "app"), os.path.join(ROOT, "app", "features", "abilities"), os.path.join(BRAIN, "abilities")]
    if not any(low.startswith(os.path.normpath(h).replace("\\", "/").lower() + "/") for h in homes) or not os.path.isfile(script):
        return None
    try:
        mind = os.path.join(ROOT, "app", "core", "mind")
        if mind not in sys.path:
            sys.path.insert(0, mind)
        import guard_code
        line = " ".join(['python', '"' + script + '"'] + ['"' + a.replace('"', "'") + '"' for a in parts[1:]])
        if guard_code.risky(line, own=[ROOT, STATE], trusted=[os.path.join(ROOT, "app"), os.path.join(ROOT, "app", "features", "abilities")]):
            return None
    except Exception:
        return None
    return [sys.executable, script, *parts[1:]]
