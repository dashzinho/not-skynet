"""Visual Studio Code: vscode.py <command> [args]. Every command prints one line of JSON.
Handles: the `code` CLI, git, ripgrep, VS Code's own state files, and its keyboard shortcuts / command palette. Keys go to
its window: before anything is typed the box that has the cursor is looked at, before Enter in the palette the row it would
run is read, and where the command was only an action their own window gets the focus back. What cannot be put back, runs
something or reaches others goes through K.Confirm. `vscode.py commands` lists them all."""
import argparse
import fnmatch
import functools
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse

import appkit as K  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)


class _Code(K.App):
    def windows(self):
        """its windows, the last used one first, from their handles (searching the desktop for each Code.exe took 15 s)"""
        hs = [h for h, _ in K.top_windows(K.pids_of(self.process))]
        if not hs:
            return []
        from pywinauto import Desktop
        d = Desktop(backend="uia")
        return [d.window(handle=h).wrapper_object() for h in hs]


app = _Code('vscode', process='Code.exe', title_re=None, launch=['exe:%LOCALAPPDATA%\\Programs\\Microsoft VS Code\\Code.exe', 'exe:%PROGRAMFILES%\\Microsoft VS Code\\Code.exe'])
cli = K.Cli(app, __file__)
gate = K.Confirm("vscode")
S = {"h": None, "was": None, "small": False, "start": False, "blind": False}      # this run: its window, theirs before it, was it minimised


class Untouched(K.AppError):
    """stopped before anything was done: a yes they gave still stands"""


def cmd(*a, window=None, **k):
    """a command; none needs the runner to launch/scan the app first. window: "act" presses keys and gives their window
    the focus back; "show" is for them to look at (started if need be), so VS Code stays in front where it would be covered"""
    k.setdefault("launch", False)

    def reg(fn):
        @functools.wraps(fn)
        def run(args):
            if not window:
                return fn(args)
            S["start"] = window == "show"
            with K._Lock("vscode", wait=12):                       # (two at once would mix their keys)
                try:
                    return fn(args)
                except Untouched as e:
                    if gate.give_back():
                        e.hint += "; nothing was done and their yes still stands: the same --confirm once more"
                    raise
                finally:
                    _give_back(window == "show")
        return cli.command(*a, **k)(run)
    return reg


USER = os.path.expandvars(r"%APPDATA%\Code\User")
VIEWS = {"explorer": "^+e", "search": "^+f", "source-control": "^+g", "scm": "^+g", "git": "^+g", "debug": "^+d",
         "run": "^+d", "extensions": "^+x"}
VIEW_TAB = {"explorer": "Explorer", "search": "Search", "source-control": "Source Control", "scm": "Source Control",
            "git": "Source Control", "debug": "Run and Debug", "run": "Run and Debug", "extensions": "Extensions"}
# palette commands that only show or move something: every other one goes through the gate
SURE = set("""format document|format selection|view: toggle word wrap|view: toggle zen mode|view: toggle minimap|view: toggle full screen
view: zoom in|view: zoom out|view: reset zoom|view: close all editors|view: close other editors in group|view: reopen closed editor
view: split editor right|view: split editor down|view: focus active editor group|view: toggle terminal|view: toggle primary side bar visibility
terminal: focus terminal|markdown: open preview|markdown: open preview to the side|preferences: color theme|problems: focus on problems view
fold all|unfold all|preferences: open user settings (json)""".replace("\n", "|").split("|"))      # (known by name, and ctrl+Z, the same again or VS Code's own question puts them back)
SHOWS = re.compile(r"view: (?:toggle|show|focus|split|zoom|increase|decrease|reset)\b|go to\b|preferences: open\b|help: (?:show|welcome|get started)\b|(?:un)?fold\b", re.I)
# shortcuts that only show or move something (never enter, which runs whatever is chosen, nor a letter, which is typed)
KEYS = {"esc": "{ESC}", "up": "{UP}", "down": "{DOWN}", "left": "{LEFT}", "right": "{RIGHT}", "pageup": "{PGUP}", "pagedown": "{PGDN}",
        "f8": "{F8}", "f12": "{F12}", "alt+left": "%{LEFT}", "alt+right": "%{RIGHT}",
        **{f"ctrl+{k}": "^" + k for k in "bfgjp123456789"}, "f3": "{F3}", "shift+f3": "+{F3}", "shift+f12": "+{F12}", **{f"ctrl+shift+{k}": "^+" + k for k in "defgmopux"}}
WORDS = ("words", {"nargs": "+", "help": "the words"})
REPO = ("--repo", {"help": "a git folder (default: the folder open in VS Code)"})
WHAT = ("words", {"nargs": "*", "help": "the words (not needed with --confirm)"})
CONF = ("--confirm", {"help": "the id of the question they answered yes to"})
STALE = ("--confirm", {"metavar": "ID", "help": "not needed any more: ignored"})


# never read out: keys and passwords live in files (and folders) of these names, whatever command would show their text
SECRET = ("*.env", ".env*", ".envrc", ".npmrc", ".netrc", ".pypirc", "*.pem", "*.key", "*.pfx", "*.p12", "credentials*", "secrets*", "id_*",
          ".git-credentials", ".pgpass", ".htpasswd", "passwords*", "service-account*.json", "*.tfvars", "*.tfvars.json", "*.tfstate*", "*.jks", "*.keystore", "*.ppk", "*.kdbx", "*.env.*")


def _secret(path):
    return any(fnmatch.fnmatchcase(part, x) for part in re.split(r"[\\/]", (path or "").lower()) for x in SECRET)


HELD = r"token|password|passwd|\bpwd|secret|api.?key|credential|authori[sz]ation|cookie"


# names of keys as programs write them: DB_PASS, PRIVATE_KEY, KEY (in capitals, else `key=` in any code would count), dbPass, private-key
NAMED = (rf"(?i:[\w.-]*(?:{HELD})[\w-]*)|[A-Z0-9_]*(?:KEY|PASS|PWD|PW)|(?i:[\w.-]*[_-]pass(?:phrase)?|pass(?:phrase)?)|\w*[a-z]Pass"
         r"|(?i:[\w.-]*(?:private|encryption|signing|access|master|ssh|client|shared|session|account|deploy|service)[_-]?key)")
NO_KEY = re.compile(r"[\w.-]*token_?(?:colou?rs?|types|ur[li]|endpoint)|[\w.-]*_errors?|[\w.-]*(?:pass(?:word)?|token|secret|key)_?(?:min_?|max_?)?(?:length|len|size|count|limit|timeout|ttl|expiry|retries|attempts)|(?:[\w.-]*[_.-])?(?:n|max|min|num|total|input|output)?tokens?(?:s|_?count|_?ids?|_?limit|_?type)|[\w.-]*max_?tokens?|(?:[\w.-]*[_-])?tokens|tokeniz\w*|secretar\w*"
                    r"|[\w.-]*(?:primary|foreign|sort|partition|public|cache|dict|lookup)[_-]?key", re.I)      # (sound like it, and are none)
VALUE = re.compile(rf"""(?<![\w.-])(?P<n>{NAMED})(?P<e>["']?\]?)(?P<s>\s*(?::=|=>|[!=]?={{1,2}}|=|:)\s*)(?P<v>"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|[^\n,;]+)""")
SHAPES = re.compile(r"\bSG\.[\w-]{8,}\.[\w-]{5,}|\bhooks\.slack\.com/services/[\w/-]+|\b[srp]k_(?:live|test)_\w{8,}|\bwhsec_\w{10,}|\bglpat-[\w-]{10,}|\bnpm_\w{20,}|\bgh[a-z]_\w{20,}|\bhf_\w{20,}|\beyJ[\w-]{5,}\.[\w-]{5,}(?:\.[\w-]*)?"
                    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)", re.S)
ELSEWHERE = r"(?:os\.)?(?:environ|getenv)\b|process\.env\b|import\.meta\.env\b|System\.getenv\b|ENV\[|\$\{|`?(?:(?:Bearer|Basic|Token) )?\$\{|\$[A-Z_]+\b"      # (it says where the key is, not what it is)


# a line that is nothing but a long run of base64 signs: the inside of a private key, met without its first line (a hash is only 0-9 a-f and stays, and so does a path: words between its slashes)
RUN = re.compile(r"""(?m)^(?P<a>[ +\-\t>"'`]*)(?![0-9a-fA-F]+\b)(?!/?(?:[A-Za-z]+/)+[A-Za-z]+\d{0,3}\b(?![+/=]))(?=[A-Za-z0-9+/]*[A-Z])(?=[A-Za-z0-9+/]*[a-z])(?=[A-Za-z0-9+/]*[0-9+/])[A-Za-z0-9+/]{40,}={0,2}(?P<b>(?:\\[nr])*[\s"'`,;+\\)]*)$""")
QUOTED = re.compile(r"""(?P<env>(?:environ|\benv)\[\s*|(?:getenv|\.get)\(\s*)?(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*')(?P<name>\s*(?::|=>))?""")
HOLDS = re.compile(rf"""(?<![\w.-])(?P<n>[\w.-]*(?:{HELD})[\w-]*)["']?\]?\s*(?::=|=>|=|:)\s*(?=[\[{{(])""", re.I)


def _in_brackets(line):
    """passwords = {"robin": "..."}: what is quoted in the brackets of such a name, up to where they close; the names before a colon stay"""
    out, at = "", 0
    for m in iter(lambda: HOLDS.search(line, at), None):
        end, deep = m.end(), 0
        for t in re.finditer(r""""(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|[\[{(]|[\]})]""", line[m.end():]):
            deep += (t[0] in "[{(") - (t[0] in "]})")
            end = m.end() + t.end()
            if not deep:
                break
        else:
            end = len(line)
        inside, jar = line[m.end():end], "cookie" in m["n"].lower()         # (cookies hold a theme as often as a sign-in: only what looks like one)
        out += line[at:m.end()] + (inside if NO_KEY.fullmatch(m["n"]) else QUOTED.sub(lambda q: q[0] if q["env"] or q["name"] or len(q[0]) < 3 or jar and not (len(q[0]) > 9 and re.search(r"\d", q[0])) else "(not shown)", inside))
        at = end
    return out + line[at:]


def _value(m):
    n, v = m["n"], m["v"]
    head, code, bare = m["n"] + m["e"] + m["s"], " " in m["s"] and not n.isupper(), v.strip("\"'` ")
    # (what is left readable can still have a key further on: a value to fall back on, or a name with its value inside brackets)
    left = lambda: head + VALUE.sub(_value, re.sub(r"""((?:\|\||\?\?|\bor\b|[^=!<>]=)\s*)("[^"\n]+"|'[^'\n]+')""", r"\1(not shown)", v))
    if v.startswith("(not shown)") or re.match(r"(?:Bearer|Basic) \(not shown\)", v):
        return m[0]
    if NO_KEY.fullmatch(n) or not bare or n.lower() == "pass" and re.fullmatch(r"\d+\W*", bare) or bare.rstrip(")}] ").lower() == re.split(r"[_.-]", n)[-1].lower() or bare.rstrip(")}] ").lower() == n.lower():
        return left()
    if re.search(r"==|!=", m["s"]):                                        # (a comparison, unless what it is compared with looks like a key)
        return head + "(not shown)" if v[0] in "\"'" and len(bare) > 7 and re.search(r"\d", bare) and re.search(r"[A-Za-z]", bare) else left()
    if v[0] not in "\"'":
        if v[0] in "{[(" or re.match(ELSEWHERE, v) or n.lower() == "pass" and re.match(r"\d+\b", v):
            return left()
        # (written with a space, as code is: a call, a name with a dot, None or a type holds no key itself)
        if " " in m["s"] and re.match(r"[A-Za-z_][\w.]*\(", v) or code and re.match(r"[A-Za-z_][\w.]*[(\[]|\w+\.\w|(?:None|null|undefined|true|false|str|string|bool|int|input|await|lambda|new)\b", v, re.I) or code and not re.search(HELD, n, re.I) and re.match(r"\w+ [+*%|&/-] \w", v):
            return left()
        cut_ = re.match(r"\S+", v).end() if ":" not in m["s"] or "=" in m["s"] else len(v)      # (after = one word; after a colon the rest of the line)
        return head + "(not shown)" + v[cut_:]
    return head + "(not shown)"


def _mask(text):
    """a text of theirs without the keys and passwords in it: as a sign-in in an address, a header, a name with its value, or by its shape"""
    import scrub
    text = SHAPES.sub("(not shown)", text)
    text = RUN.sub(r"\g<a>(not shown)\g<b>", text)
    text = re.sub(r"(\w://)[^/\s\"']+@", r"\1(not shown)@", text)
    text = re.sub(rf"""(<[^<>\n]*\b(?:key|name)=(["'])[^"'\n]*(?:{HELD}|key|pass)[^"'\n]*\2[^<>\n]*?\bvalue=)("[^"\n]+"|'[^'\n]+')""", r'\1"(not shown)"', text, flags=re.I)
    text = re.sub(r"(\b(?:mysql|maria)\w*\b[^\n|;]*?\s-p)(?!(?:ort|rotocol|ager)\b)[^\s|;]+", r"\1(not shown)", text)
    text = "\n".join(_in_brackets(l) for l in text.split("\n"))
    text = re.sub(r"((?:^|\s)(?:-u|--user)[ =]?)[^\s:]+:\S+", r"\1(not shown)", text)
    text = re.sub(r"\b((?i:Bearer|Basic))\s+(?=[\w.~+/=-]+[0-9A-Z])[\w.~+/=-]{12,}", r"\1 (not shown)", text)      # (a digit or a capital inside: else it is a word)
    text = re.sub(r"""((?:getenv|environ\.get)\(\s*(["'])[^"'\n]+\2\s*,\s*)("[^"\n]+"|'[^'\n]+')""", lambda m: m[1] + "(not shown)" if re.search(rf"{HELD}|key|pass", m[1], re.I) else m[0], text)
    text = re.sub(rf"(<([\w.-]*(?:{HELD})[\w.-]*)>)[^<\n]+", r"\1(not shown)", text, flags=re.I)
    text = re.sub(rf"(--?(?:{HELD})[\w-]*\s+)(?![(=:-]|\d+(?:px|em|rem|%))\S+", r"\1(not shown)", text, flags=re.I)
    return scrub.SECRET.sub("(not shown)", VALUE.sub(_value, text))


def _w(t):
    return " ".join(t).strip() if isinstance(t, list) else (t or "").strip()


def _run(cmd, cwd=None, timeout=40, what="command"):
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout,
                           stdin=subprocess.DEVNULL, env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except subprocess.TimeoutExpired:
        raise K.AppError(f"{what} was stopped after {timeout} s", hint="part of it may be done: look before trying again")
    except OSError as e:
        raise K.AppError(f"{what} failed: {e}", hint="is it installed and on this PC?")
    # (not read as text by Python: that makes a line break of a lone CR in a file of theirs)
    return r.returncode, *(x.decode("utf-8", "replace").replace("\r\n", "\n") for x in (r.stdout, r.stderr))


def _lines(text):
    """the lines a program answered: splitlines() would also cut at a form feed or another odd sign inside one"""
    return text.rstrip("\n").split("\n") if text.strip("\n") else []


def _undo(what, run, say):
    """what "undo that" runs to put back what was just done without a question (app/features/abilities/pc/undo.py)"""
    if K.testing():
        return
    try:
        sys.path.insert(0, os.path.join(K.P.ABILITIES, "pc"))
        import undo
        undo.note("command", what, run=[os.path.relpath(os.path.abspath(__file__), K.P.ROOT), *map(str, run)], say=say)
    except Exception:
        pass


def _no_undo(what, why):
    """what "undo that" says of something it cannot put back by itself"""
    if K.testing():
        return
    try:
        sys.path.insert(0, os.path.join(K.P.ABILITIES, "pc"))
        import undo
        undo.note("final", what, why=why)
    except Exception:
        pass


def _code(*args, timeout=40):
    """VS Code's own command line. It is a batch file, and Windows reads some characters in an argument of one as a command."""
    for p in (r"%LOCALAPPDATA%\Programs\Microsoft VS Code\bin\code.cmd", r"%PROGRAMFILES%\Microsoft VS Code\bin\code.cmd"):
        exe = os.path.expandvars(p)
        if os.path.isfile(exe):
            break
    else:
        exe = shutil.which("code")
    if not exe:
        raise K.AppError("VS Code's command line (code) was not found", hint="is VS Code installed?")
    if any(re.search(r'[&|<>^%"!\r\n]', x) for x in args):
        raise K.AppError("a name with one of & | < > ^ % ! in it is not handed to VS Code's command line", hint="they can open it from VS Code itself")
    return _run([exe, *args], what="code", timeout=timeout)


def _hwnd():
    """the VS Code window used last (the topmost), the same one for the whole run"""
    if not S["h"]:
        ws = K.top_windows(K.pids_of("Code.exe"))
        S["h"] = ws[0][0] if ws else None
    return S["h"]


def _title():
    import ctypes
    h = _hwnd()
    if not h:
        return ""
    t = ctypes.create_unicode_buffer(512)
    ctypes.windll.user32.GetWindowTextW(h, t, 512)
    return t.value


def _dirty():
    return _title().startswith("●")


def _until(test, seconds, every=0.1):
    for _ in range(max(1, round(seconds / every))):
        if test():
            return True
        time.sleep(every)
    return bool(test())


def _parse_title(t):
    """'● file.py - folder - Visual Studio Code' -> {file, folder_name, unsaved}; a name alone is the folder if it is one they had open"""
    t = re.sub(r"\s*-?\s*Visual Studio Code.*$", "", t)
    out = {"unsaved": t.startswith("●")}
    parts = [p.strip() for p in t.lstrip("● ").split(" - ") if p.strip()]
    if not parts:
        return out
    spaces = {_call(p) + " (Workspace)" for p, _ in _workspaces()}
    known = lambda n: n in _names() or n in spaces or n.endswith("(Workspace)") and " - " not in n
    if len(parts) > 1 and parts[-1] in _profiles():
        parts.pop()
    whole = next((i for i in range(len(parts) - 1) if known(" - ".join(parts[i:]))), None)
    if whole is not None:                                                  # (a folder's name can have a dash in it)
        parts[whole:] = [" - ".join(parts[whole:])]
    if len(parts) > 1:
        out["file"], out["folder_name"] = parts[0], parts[-1]
    else:
        out["folder_name" if known(parts[0]) and not out["unsaved"] else "file"] = parts[0]
    return out


def _storage():
    try:
        with open(os.path.join(USER, "globalStorage", "storage.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _uri_path(u):
    p = urllib.parse.urlparse(u or "")
    if p.scheme != "file" or p.netloc:                                     # (a folder on another computer or in WSL: looking would start it)
        return None
    p = urllib.parse.unquote(p.path)
    return os.path.normpath(p.lstrip("/") if re.match(r"^/[A-Za-z]:", p) else p)


def _profiles():
    return {x.get("name") for x in _storage().get("userDataProfiles") or [] if isinstance(x, dict)}


@functools.lru_cache(None)
def _uris():
    """[(address, when)] of the folders and workspaces that were open in VS Code: each has a small state folder of its own"""
    out = []
    for f in glob.glob(os.path.join(USER, "workspaceStorage", "*", "workspace.json")):
        try:
            with open(f, encoding="utf-8") as h:
                d = json.load(h)
            u = d.get("folder") or d.get("workspace")
            out.append((u, max(os.path.getmtime(x) for x in glob.glob(os.path.join(os.path.dirname(f), "state.vscdb")) + [f])))
        except (OSError, ValueError, AttributeError):
            continue
    return [x for x in out if isinstance(x[0], str)]


@functools.lru_cache(None)
def _recent():
    """[(folder, when)] they had open in VS Code, the last used first"""
    seen = {}
    for u, t in _uris():
        p = _uri_path(u)
        if p and os.path.isdir(p):
            seen[p] = max(t, seen.get(p, 0))
    return sorted(seen.items(), key=lambda x: -x[1])


def _workspaces():
    """[(file, when)] of the workspaces they saved (several folders in one window), the last used first"""
    out = {}
    for u, t in _uris():
        p = _uri_path(u)
        if p and p.lower().endswith(".code-workspace") and os.path.isfile(p):
            out[p] = max(t, out.get(p, 0))
    return sorted(out.items(), key=lambda x: -x[1])


def _projects():
    return sorted(_recent() + _workspaces(), key=lambda x: -x[1])


def _call(p):
    """a project's name as VS Code shows it"""
    return re.sub(r"\.code-workspace$", "", os.path.basename(p), flags=re.I)


def _in_workspace(name):
    """the folders of the workspace the window's title names"""
    out = []
    for f in [p for p, _ in _workspaces() if _call(p) + " (Workspace)" == name]:
        try:
            with open(f, encoding="utf-8-sig") as h:
                got = [x.get("path") for x in json.loads(_blank(h.read())).get("folders") or []]
        except (OSError, ValueError, AttributeError):
            continue
        out += [os.path.normpath(os.path.join(os.path.dirname(f), p)) for p in got if p]
    return [p for p in dict.fromkeys(out) if os.path.isdir(p)]


@functools.lru_cache(None)
def _names():
    return {os.path.basename(p) for p in _folders() + [p for p, _ in _recent()]}


def _windows():
    ws = _storage().get("windowsState", {})
    return [w for w in [ws.get("lastActiveWindow"), *(ws.get("openedWindows") or [])] if isinstance(w, dict)]


def _folders():
    out = []
    for w in _windows():
        p = _uri_path(w.get("folder"))
        if p and os.path.isdir(p) and p not in out:
            out.append(p)
    return out


def _open_folder():
    """([the folders the window used last can be showing], the name in its title). Its title gives only a name: with more
    than one folder of that name, or none on this PC (WSL, SSH, a shared drive), it is not known which"""
    if not _title():                                                       # (not running: the one VS Code wrote down last)
        return _folders()[:1], None
    name = _parse_title(_title()).get("folder_name")
    if not name:
        return [], None
    if name.endswith("(Workspace)"):
        return _in_workspace(name), name
    # (the name read either way when a dash in it leaves two: "Mum - house" is a folder, or the file Mum in house)
    same = {name, *(name.split(" - ", i)[-1] for i in range(1, name.count(" - ") + 1))}
    away = [u for u in [w.get("folder") for w in _windows()] + [u for u, _ in _uris()] if u and urllib.parse.urlparse(u).scheme == "file" and not _uri_path(u)]
    hits = {}
    for p in _folders() + [p for p, _ in _recent()] + [urllib.parse.unquote(u) for u in away]:
        if re.split(r"[\\/]", p.rstrip("\\/"))[-1] in same:
            hits.setdefault(p if p.startswith("file:") else os.path.normcase(p), p)
    return list(hits.values()), name


def _folder():
    """the folder of the window used last; None when it cannot be told for certain"""
    hits, _ = _open_folder()
    return hits[0] if len(hits) == 1 and not hits[0].startswith("file:") else None


def _repo(a):
    r = getattr(a, "repo", None)
    if r:
        return os.path.abspath(r)
    f = _folder()
    if not f:
        hits, name = _open_folder()
        if not _title():
            raise K.AppError("no folder is open in VS Code", hint="use --repo <folder>, or open one with `open-path <folder>`")
        if hits and name.endswith("(Workspace)"):
            raise K.AppError(f"which project? {name} has {len(hits)} folders", hint="nothing was done: ask them, then the same with --repo <full path>", seen=hits)
        raise K.AppError(f"which project? {f'{len(hits)} folders are' if len(hits) > 1 else 'no folder on this PC is known that is'} called {name!r}, as VS Code's window says" if name
                         else "which project? VS Code's window does not say which folder it has open", hint="nothing was done: ask them, then the same with --repo <full path>", seen=hits)
    return f


def _called_as(repo):
    """the project's name as they know it; with its path when another one they had open has the same"""
    name = os.path.basename(os.path.normpath(repo)) or repo
    twins = [p for p in _folders() + [p for p, _ in _recent()] if os.path.basename(p).lower() == name.lower() and os.path.normcase(p) != os.path.normcase(os.path.normpath(repo))]
    return f"{name} ({os.path.normpath(repo)})" if twins else name


def _git(repo, *args, timeout=40):
    # (fsmonitor: a program a repository's own settings can name, and every look at it would run. A clean filter named
    # there still runs, as on any `git status`: without it a file kept through one, git LFS's too, could look changed.
    # showSignature: `git log` would run the gpg.program it names)
    rc, out, err = _run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", "-c", "log.showSignature=false", "-C", repo, *args], timeout=timeout, what="git")
    if rc != 0:
        said = _mask(err.strip())
        raise K.AppError(f"git {args[0]} failed: {said[:300]}", hint=next((h for p, h in GIT_SAYS if re.search(p, said, re.I)), ""))
    return out


GIT_SAYS = ((r"not a git repository", "is this folder a git repository?"), (r"rejected|non-fast-forward", "the remote has commits that are not here: `git-pull` first"),
            (r"authentication|could not read (?:username|password)|permission denied", "the remote did not take their sign-in: they sign in once from VS Code or a terminal"),
            (r"would be overwritten", "their own changes are in the way: nothing was changed"), (r"index\.lock", "another git program is busy in this folder"))


def _top(repo):
    """the folder git's names start from: the open one can be a folder inside it"""
    return os.path.normpath(_git(repo, "rev-parse", "--show-toplevel").strip())


def _entries(repo, *spec, opt=()):
    """[{status, file, was}] of what has changed, each new file by its own name (-z: else a name with a space or an accent comes back in quotes)"""
    parts, out = _git(repo, "status", "--porcelain=v1", "-z", "-uall", *opt, "--", *spec).split("\0"), []
    while parts and parts[0]:
        l = parts.pop(0)
        out.append({"status": l[:2], "file": l[3:], **({"was": parts.pop(0)} if l[0] in "RC" or l[1] in "RC" else {})})
    return out


def _tracked(repo):
    return [x for x in _git(_top(repo), "ls-files", "-z").split("\0") if x]


def _pick_files(repo, files, names):
    """the files they mean, by git's own names (from the top folder): a name as this tool gave it, or as seen from the open folder"""
    top, out = _top(repo), []
    under = os.path.relpath(os.path.realpath(repo), os.path.realpath(top)).replace("\\", "/")
    under = "" if under == "." else under + "/"
    for f in files:
        full = f if os.path.isabs(f) else None
        f = (os.path.relpath(os.path.realpath(f), os.path.realpath(top)) if full else f).replace("\\", "/")
        f = re.sub(r"^(?:\./)+", "", f).rstrip("/") or "."
        a, b = f, os.path.normpath(under + f).replace("\\", "/")
        if a.startswith("../") and full or b.startswith("../"):
            raise K.AppError(f"{full or f} is not in this repository", hint=f"it starts at {top}")
        has = lambda x: any(n == x or n.startswith(x + "/") for n in names)
        if f == ".":
            out.append(under.rstrip("/") or ".")
        elif not full and a != b and all(has(x) or os.path.lexists(os.path.join(top, x)) for x in (a, b)) and (has(a) or has(b)):
            raise K.AppError(f"which {f}? there is {a} and {b}", hint="nothing was done: give the full path", seen=[os.path.join(top, a), os.path.join(top, b)])
        else:
            out.append(a if full or has(a) else b)
    return top, out


def _both(names, entries):
    """with the old name of a file that was given another one: the two belong together"""
    return list(dict.fromkeys([*names, *(e["was"] for e in entries if e.get("was") and e["file"] in names)]))


def _spec(names):
    """names for git, each only itself; a pattern like *.py still works"""
    return [n if n == "." else f":(glob)**/{n}" if re.search(r"[*?]", n) and "/" not in n else f":(glob){n}" if re.search(r"[*?]", n) else f":(literal){n}" for n in names]


def _runs_own(repo, *hooks, online=False, more=""):
    """does this repository run a program of its own when the index or the branch changes (a hook, a filter)? Then what
    happens is not only git's, and cannot be promised back. more: other settings of its own that name or start a program"""
    for h in ("post-index-change", "reference-transaction", *hooks):
        if os.path.isfile(os.path.join(repo, _git(repo, "rev-parse", "--git-path", f"hooks/{h}").strip())):
            return True
    keys = r"filter\..*\.(clean|smudge|process)|hook\..*\.command" + (r"|core\.(sshcommand|gitproxy)|credential\..*helper|credential\.helper|remote\..*\.(uploadpack|vcs)|url\..*" if online else "") + (f"|{more}" if more else "")
    rc, out, _ = _run(["git", "-C", repo, "config", "--show-scope", "--get-regexp", f"^({keys})$"], what="git")
    return rc > 1 or any(l.split("\t")[0] in ("local", "worktree") for l in _lines(out))


# ---------------------------------------------------------------- its window: keys, and where they land
def _front():
    """VS Code in front, and theirs remembered"""
    import ctypes
    u = ctypes.windll.user32
    if not _hwnd():
        if not S["start"]:
            raise Untouched("VS Code is not running", hint="`open-path` or `recent` opens something")
        app.start()
        if not _until(_hwnd, 25, 0.5) or not _until(lambda: "Visual Studio Code" in _title(), 10, 0.5):
            raise Untouched("VS Code did not open a window in time", hint="try again in a moment")
        time.sleep(2)
    h, fg = _hwnd(), u.GetForegroundWindow()
    if fg != h and S["was"] is None:
        S["was"], S["small"] = fg, bool(u.IsIconic(h))
    if u.IsIconic(h):
        u.ShowWindow(h, 9)
    if not K.give_focus(h):
        raise Untouched("VS Code could not be brought to the front", hint="close what is in the way and retry")


def _give_back(show):
    """their window gets the focus again; after a command that shows them something only if it does not cover VS Code"""
    was, h = S["was"], S["h"]
    if not was or not h:
        return
    import ctypes
    from ctypes import wintypes as W
    u, a, b = ctypes.windll.user32, W.RECT(), W.RECT()
    if u.GetForegroundWindow() != h:                                       # (they moved on, or a dialog of VS Code is up)
        return
    u.GetWindowRect(h, ctypes.byref(a)); u.GetWindowRect(was, ctypes.byref(b))
    if show and min(a.right, b.right) - max(a.left, b.left) > 20 and min(a.bottom, b.bottom) - max(a.top, b.top) > 20:
        return
    if S["small"] and not show:
        u.ShowWindow(h, 7)
    K.give_focus(was)


def _press(keys):
    from pywinauto.keyboard import send_keys
    send_keys(keys, with_spaces=True, pause=0.01)


def _send(*steps, pause=0.25, edits=False):
    """keys to VS Code's window (stops if it cannot be brought to the front), pywinauto syntax. Guard: a clean file that
    turns unsaved got keys meant for elsewhere: they are undone and the command fails; `edits=True` where a change is asked for"""
    for s in steps:
        _front()
        was = _title()
        _press(s)
        time.sleep(pause)
        if edits or _title() != "● " + was:                                # (another tab that comes up unsaved is their own work: never undone)
            continue
        for _ in range(30):
            if _title() == was:
                raise K.AppError("the keys landed in the open file; the change was undone (nothing saved)",
                                 hint="the editor had the focus instead of the box: click into the right place and retry")
            if _title() != "● " + was:
                break
            _press("^z")
            time.sleep(0.1)
        raise K.AppError("the keys landed in the open file and could not all be undone: it is unsaved now, the copy on disk is as it was",
                         hint="say so; palette \"File: Revert File\" takes the file back to disk after their yes")


def _uia():
    from pywinauto.uia_defines import IUIA
    return IUIA().iuia


def _focused():
    """what has the cursor in VS Code: {name, cls, type, up: the classes of what it is in}, or None when it cannot be told"""
    try:
        A = _uia()
        e, up = A.GetFocusedElement(), []
        out = {"name": e.CurrentName or "", "cls": e.CurrentClassName or "", "type": e.CurrentControlType}
        for _ in range(12):
            e = A.RawViewWalker.GetParentElement(e)
            if not e:
                break
            up.append(e.CurrentClassName or "")
        return {**out, "up": " / ".join(up)}
    except Exception:
        return None


ITEM, TAB, TREEITEM = 50007, 50019, 50024                                  # UI Automation control types


def _rows():
    """(the rows under the open palette, which of them Enter would take); ([], 0) when they cannot be read"""
    try:
        A = _uia()
        rows, e, up = A.CreatePropertyCondition(30003, ITEM), A.GetFocusedElement(), A.ControlViewWalker
        for _ in range(10):
            if e is None or e.CurrentControlType in (50030, 50032):        # (the page itself: too far)
                break
            if e.CurrentControlType != ITEM and e.FindFirst(4, rows):
                found = e.FindAll(4, rows)
                found = [found.GetElement(i) for i in range(min(found.Length, 30))]
                chosen = [x for x in found if x.GetCurrentPropertyValue(30079)] or [x for x in found if "focused" in (x.CurrentClassName or "")]
                return [x.CurrentName or "" for x in found], found.index(chosen[0]) if chosen else 0
            e = up.GetParentElement(e)
    except Exception:
        pass
    return [], 0


def _named(*types):
    """[(name, selected, class)] of the controls of these kinds in its window, wherever it is; None when it cannot be read"""
    try:
        A, out = _uia(), []
        root, ask = A.ElementFromHandle(_hwnd()), A.CreateCacheRequest()
        for prop in (30005, 30012, 30079):                                 # name, class, selected: fetched in one go
            ask.AddProperty(prop)
        for t in types:
            found = root.FindAllBuildCache(4, A.CreatePropertyCondition(30003, t), ask)
            for i in range(min(found.Length, 4000)):
                e = found.GetElement(i)
                out.append((e.CachedName or "", bool(e.GetCachedPropertyValue(30079)), e.CachedClassName or ""))
        return out or None
    except Exception:
        return None


# a search box that is a small editor itself (settings, extensions), told from the file's by what it is in; the terminal
SMALL, TERM = "search-container", "terminal"


def _where(box=None):
    """is the cursor in a box to type in? True, False (the file itself, or not the box wanted), None: cannot be told"""
    f = _focused()
    if not f:
        return None
    editor = re.search(r"inputarea|native-edit-context|ime-text-area", f["cls"])
    if box == TERM:
        return True if "xterm" in f["cls"] else False if editor or f["type"] == ITEM or re.search(r"\binput\b", f["cls"]) else None
    if editor:
        return box == SMALL and SMALL in f["up"]
    return True if f["type"] == ITEM or re.search(r"(?:^|\s)input(?:\s|$)", f["cls"]) else None


def _autosave():
    """may VS Code be saving by itself? Then no dot shows that something landed in the file"""
    for p in [os.path.join(USER, "settings.json"), *glob.glob(os.path.join(USER, "profiles", "*", "settings.json")), os.path.join(_folder() or "", ".vscode", "settings.json")]:
        try:
            with open(p, encoding="utf-8") as f:
                if re.search(r'"files\.autoSave"\s*:\s*"(?!off")', f.read()):
                    return True
        except OSError:
            pass
    return False


def _box(box=None):
    """wait for the cursor to be in the box; never type where it could stay in their file"""
    at = None
    for i in range(3 if S["blind"] else 60):                               # (busy, it may take seconds to answer a key)
        at = _where(box)
        if at:
            return
        if at is None and i > 24:
            break
        time.sleep(0.1)
    if at is False:
        raise Untouched("the box to type in did not get the cursor: nothing typed", hint="is a dialog or another panel of VS Code in the way? try once more")
    S["blind"] = True
    if _dirty() or _autosave():
        raise Untouched("where the cursor is could not be seen, and the file showing is unsaved or saves itself: nothing typed", hint="save the file first (`save`), then try again")


def _lit(text):
    if re.search(r"[\x00-\x1f]", text):         # (typed, a line break is Enter)
        raise K.AppError("text with a line break in it is not typed into VS Code", hint="one line at a time")
    return K._keys_literal(text)


def _type(text, box=None, clear=False):
    t = _lit(text)
    _box(box)
    _send(("^a" if clear else "") + t)


def _same(command, row):
    """is this row of the palette ("View: Zoom In, Ctrl+=, recently used") the command meant ("zoom in")?"""
    c = command.lower().rstrip(". ")
    row = row.lower()
    parts = [p.strip().rstrip(". ") for p in [row, *row.split(",")]]
    return any(p == c or p.endswith(": " + c) and p.count(": ") == 1 for p in parts)


def _choose(name, sure=False, what="command"):
    """type it in the open list and take it: Enter only on its own row. sure: a known one, or one they said yes to, may also run unread"""
    _type(name)
    rows, known, still = [], False, 0
    for _ in range(5 if S["blind"] else 25):
        top, (rows, at) = rows[:1], _rows()
        want = next((i for i, r in enumerate(rows) if _same(name, r)), None)
        known = want is not None and want == at
        still = still + 1 if rows and rows[:1] == top else 0
        if known or want is None and still > 6:                            # (rows that stay, and none of them is it)
            break
        if want is not None:                                               # (they are sorted by name: it is often not the first)
            _press(f"{{DOWN {want - at}}}" if want > at else f"{{UP {at - want}}}")
        time.sleep(0.1)
    if not known and (rows or not sure):
        _send("{ESC}")
        if rows:
            e = Untouched(f"VS Code has no {what} {name!r} right now: nothing run", hint="take one of `seen` if it is what they mean")
            e.seen = rows[:8]
            raise e
        raise Untouched(f"the {'palette' if what == 'command' else 'list'} could not be read, so {name!r} was not run", hint="use a named command of this tool")
    _send("{ENTER}", pause=0.5, edits=True)
    return {"ran": rows[at].split(",")[0] if known else name, "checked": known}


def _palette(command, sure=False):
    """run a palette command"""
    _lit(command)
    _send("{F1}")
    return _choose(command, sure)


def _asks_more():
    """did the command open a list or a box of its own that waits for a choice?"""
    f = _focused() or {}
    return "quick-input" in f.get("up", "") and bool(re.search(r"(?:^|\s)input(?:\s|$)", f["cls"]))


def _gone(command):
    """close a part of the window; VS Code offers this only while that part is open. -> was it open?"""
    try:
        _palette(command)
        return True
    except Untouched as e:
        if e.seen:                                                         # (the list was read, and it is not in it)
            return False
        raise


def _cursor():
    """(line, column) from the status bar, or None"""
    return next((tuple(map(int, m.groups())) for n, _, _ in _named(50000, 50005) or [] if (m := re.match(r"Ln (\d+), Col (\d+)", n))), None)


def _said(pattern, seconds=2):
    """the first text in the window that reads like this, or None"""
    got = []
    _until(lambda: got.extend(m for n, _, _ in _named(50020, 50026, 50005, 50000) or [] if (m := re.match(pattern, n))) or got, seconds, 0.3)
    return got[0] if got else None


def _matches():
    """what the find box counts: {count, at}; {} when it cannot be read"""
    m = _said(r"(\d+|\?) of (\d+)\+?$|No results$", 1.5)
    return {} if not m else {"count": int(m[2] or 0), **({"at": int(m[1])} if (m[1] or "?") != "?" else {})}


def _editor():
    """the cursor in the file that is showing (not the file list or the terminal, where the same keys do other things)"""
    if not _parse_title(_title()).get("file"):
        raise Untouched("no file is showing in VS Code", hint="`goto-file` opens one")
    _palette("View: Focus Active Editor Group", sure=True)
    _until(lambda: "editor-instance" in (_focused() or {}).get("up", ""), 1)
    if _where() or _where(TERM):
        raise Untouched("the file did not get the cursor: nothing done", hint="try once more")


def _path():
    """the file showing by its path, as its tab names it ("src\\index.ts, preview, Editor Group 1"): the title has only its name. None when that is not certain"""
    file = _parse_title(_title()).get("file")
    names = {re.sub(r"(?:, preview)?(?:, pinned)?(?:, Editor Group \d.*)?(?: \u2022 .*)?$", "", n) for n, on, c in _named(TAB) or [] if on and "action-item" not in c}
    hits = [n for n in names if file and re.split(r"[\\/]", n)[-1] == file]
    return hits[0] if len(hits) == 1 else None


def _showing():
    """what a question about the window is about: a yes is to that and nothing else"""
    return {"title": _title().lstrip("\u25cf "), "path": _path() or ""}


def _still(w):
    now_ = _showing()
    if any(w.get(k) != now_[k] for k in now_):
        raise K.AppError(f"VS Code shows something else now than when they were asked ({w.get('path') or w.get('title')}): nothing done", hint="show it again and ask again")


def _ask(name, what, ask):
    if None in what.values():
        raise K.AppError(f"{name} of what?", hint=f"vscode.py {name} --help")
    return gate.prepare({"do": name, **what}, ask=ask, command=f"vscode.py {name}")


def _yes(a, name):
    """what they said yes to, when this is the second step (only this command's own question counts), else None"""
    return gate.take(a.confirm, do=name) if a.confirm else None


def _waits(a, name):
    """is --confirm the id of a question of this command that still waits? For a command that asks only sometimes (the
    ask-less rule): any other id is a stale one, from when it always asked, and is ignored"""
    if not a.confirm:
        return False
    try:
        with open(gate.file, encoding="utf-8") as f:
            p = json.load(f)
        return p.get("id") == a.confirm and p["what"].get("do") == name
    except (OSError, ValueError, KeyError, AttributeError):
        return False


def _free(what):
    """For what is done without a question now (the ask-less rule): with nobody there it refuses, in a test it says what
    it would do and does nothing. None: go on and do it."""
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        raise K.AppError(f"nobody is at the PC to see it: {what} not done", hint="do it when they ask for it in the conversation")
    if K.testing():
        return {"test": True, "would": what, "done": False, "note": "a test round stops here: nothing was done"}


# ---------------------------------------------------------------- whose folder is it (26 Dec 2026: a task or the program in their own project asks nothing)
def _opened_file():
    return os.path.join(K.P.STATE, "apps", "vscode-opened.json")


def _opened():
    """{folder: {"at", "ordered"}}: the folders this tool opened in VS Code. One they opened themself is not in it.
    None when the note is there and cannot be read: then no folder counts as theirs"""
    if not os.path.lexists(_opened_file()):
        return {}
    try:
        with open(_opened_file(), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _key(path):
    return os.path.normcase(os.path.normpath(os.path.abspath(path)))


def _told_to_open(path):
    """did they say themself, just now and in so many words, to open this folder? Read from the signed record of what they
    said: its name and a word of opening are in their last words, and nothing there takes it back"""
    try:
        turns = K.consent.user_turns_since(time.time() - 240)[-2:]
        if not turns or K.consent.takes_back(str(turns[-1].get("text", ""))):
            return False
        said = K.fold(" ".join(str(e.get("text", "")) for e in turns))
        squash = lambda x: re.sub(r"[\W_]+", "", x)
        name = squash(K.fold(_call(path)))
        return len(name) > 2 and name in squash(said) and bool(re.search(r"\b(?:open|show|launch|start|load|bring up|pull up|go to|switch to)\b", said))
    except Exception:
        return False


def _note_opened(path, was_open):
    """written down when this tool opens a folder that was not open already: `task` and `debug` ask there, unless they ordered
    exactly that folder opened"""
    if was_open:
        return
    try:
        d = _opened() or {}
        d[_key(path)] = {"at": time.time(), "ordered": bool(_told_to_open(path))}
        _keep_opened(d)
    except Exception as e:                                                 # (not written down, it would count as opened by them)
        raise K.AppError(f"it is open, but I could not write down that I opened it ({type(e).__name__})", hint="say so: a task there would run without a question")


APPROVED = "approved"          # (in the same note, beside the folders: {folder: [hash of what they said yes to running]})


def _keep_opened(d):
    yes = d.pop(APPROVED, None)
    d = dict(sorted(d.items(), key=lambda x: -float(x[1].get("at") or 0) if isinstance(x[1], dict) else 0)[:300])
    if yes:
        d[APPROVED] = yes
    os.makedirs(os.path.dirname(_opened_file()), exist_ok=True)
    tmp = _opened_file() + ".new"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, _opened_file())


def _approved(folder, h):
    """did they say yes once to running exactly this (a task's entry, a script's line, the launch file), in this folder?"""
    try:
        return bool(h) and h in (_opened().get(APPROVED) or {}).get(_key(folder), [])
    except Exception:
        return False


def _approve(folder, h):
    """after their yes: this definition, as it is now, runs without a question from here on. Changed by anyone, it asks again"""
    try:
        d = _opened()
        if d is None or not h:
            return
        yes = d.setdefault(APPROVED, {})
        yes[_key(folder)] = [*[x for x in yes.get(_key(folder), []) if x != h], h][-60:]
        _keep_opened(d)
    except Exception:
        pass


def _sum(*what):
    import hashlib
    return hashlib.sha256(json.dumps(what, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:32]


def _read_json(*path):
    with open(os.path.join(*path), encoding="utf-8-sig") as f:
        return json.loads(_blank(f.read()))


def _definition(folder, name, script=""):
    """(hash, the command to say) of exactly what a task or a package script would run now; (None, "") when it cannot be read"""
    try:
        if script:
            all_ = _read_json(folder, "package.json").get("scripts") or {}
            return _sum("script", script, {k: all_[k] for k in (name, "pre" + name, "post" + name) if k in all_}), _mask(str(all_[name]))[:200]
        d = _read_json(folder, ".vscode", "tasks.json")
        one = next(t for t in d.get("tasks") or [] if isinstance(t, dict) and str(t.get("label") or t.get("taskName")) == name)
        # (what stands beside the tasks holds for each; a task that runs others first is the whole file)
        said = " ".join(str(x.get("value", x) if isinstance(x, dict) else x) for x in [one.get("command") or one.get("script") or "", *(one.get("args") or [])]).strip()
        return _sum("task", name, one, {k: v for k, v in d.items() if k != "tasks"}, d.get("tasks") if "dependsOn" in one else None), _mask(said)[:200] or "what tasks.json says under that name"
    except Exception:
        return None, ""


def _launch(folder):
    """(hash, what to say) of what F5 can start in this folder: its launch.json, with the tasks it may run before and after.
    (None, "") without one: then the file showing is what runs, and that is asked about each time"""
    try:
        d = _read_json(folder, ".vscode", "launch.json")
        try:
            tasks = _read_json(folder, ".vscode", "tasks.json")
        except OSError:
            tasks = None
        said = "; ".join(f"{c.get('name')}: {c.get('program') or c.get('module') or c.get('command') or c.get('runtimeExecutable') or c.get('request')}" for c in d.get("configurations") or [] if isinstance(c, dict))
        return _sum("launch", d, tasks), _mask(said)[:200] or "what launch.json says"
    except Exception:
        return None, ""


def _is_open(path):
    """is this folder showing in a VS Code window now, for certain? (a title has only its name: with another folder of that name known, it is not)"""
    name = os.path.basename(os.path.normpath(path))
    twins = [x for x in _folders() + [x for x, _ in _recent()] if os.path.basename(x).lower() == name.lower() and _key(x) != _key(path)]
    try:
        titles = [t for _, t in K.top_windows(K.pids_of("Code.exe"))]
    except Exception:
        return False
    return not twins and any(_parse_title(t).get("folder_name") == name for t in titles)


def _trusted(folder):
    """has VS Code no question about trusting this folder? They said they trust it or a folder above it (VS Code's own list),
    or they turned that question off. Anything else, also what cannot be read: not known, so no"""
    if "Restricted Mode" in _title():
        return False
    try:
        with open(_settings_file()[0], encoding="utf-8-sig") as f:
            if json.loads(_blank(f.read())).get("security.workspace.trust.enabled") is False:
                return True
    except (OSError, ValueError, AttributeError):
        pass
    try:
        import sqlite3
        db = os.path.join(USER, "globalStorage", "state.vscdb")
        if not os.path.isfile(db):
            return False
        import pathlib
        con = sqlite3.connect(pathlib.Path(db).as_uri() + "?mode=ro", uri=True, timeout=1)
        try:
            row = con.execute("SELECT value FROM ItemTable WHERE key = 'content.trust.model.key'").fetchone()
        finally:
            con.close()
        me = _key(os.path.realpath(folder))
        for x in json.loads(row[0]).get("uriTrustInfo") or [] if row else []:
            u = x.get("uri") or {}
            at = _uri_path(u.get("external") or "") or (_uri_path("file://" + urllib.parse.quote(u.get("path") or "")) if u.get("scheme") == "file" and u.get("path") and not u.get("authority") else None)
            if x.get("trusted") is True and at and (me == _key(at) or me.startswith(_key(at).rstrip("\\/") + os.sep)):
                return True
    except Exception:
        pass
    return False


def _own(folder):
    """True when a task or the program of this folder may run without a question: it is the folder showing in VS Code, they
    opened it themself (this tool did not, or did on their spoken order to open exactly it), it lies in their projects folder,
    and VS Code has no trust question about it. Anything not certain: False, and the one question stays"""
    try:
        if not folder or not _hwnd() or _key(_folder() or "?") != _key(folder) or str(_parse_title(_title()).get("folder_name", "")).endswith("(Workspace)"):
            return False
        got = _opened()[_key(folder)] if _key(folder) in _opened() else None      # (a note that cannot be read: an error, so no)
        if got is not None and not (isinstance(got, dict) and got.get("ordered") is True):
            return False
        real, home, base = _key(os.path.realpath(folder)), _key(os.path.realpath(os.path.expanduser("~"))), _key(os.path.realpath(K.P.projects()))
        if base == home or not real.startswith(base.rstrip("\\/") + os.sep):      # (no projects folder is known: the home folder holds downloads too)
            return False
        return _trusted(folder)
    except Exception:
        return False


# ---------------------------------------------------------------- what is open
@cmd("now", "what is open now: window title, active file, folder, unsaved, VS Code windows, open tabs", safe=True,
     launch=False, args=[("--tabs", {"action": "store_true", "help": "also list the open tabs"})], example=[])
def now(a):
    if not _hwnd():
        return {"running": False, "folders_last_session": _folders()}
    t = _title()
    out = {"running": True, "title": t, **_parse_title(t), "folder": _folder(), "folders": _folders(), "windows": len(K.top_windows(K.pids_of("Code.exe")))}
    if a.tabs:
        out["tabs"] = _tabs()
    return out


def _tabs():
    """the open files' tabs (not those of the sidebar and the panel); None when they cannot be read"""
    tabs = _named(TAB)
    return tabs and [n for n, _, c in tabs if n and "action-item" not in c][:40]


@cmd("recent", "the folders and saved workspaces they had open in VS Code, the last used first (words: only those with them in the path); open one with open-path <name>",
     safe=True, args=[("words", {"nargs": "*"}), ("-n", {"type": int, "default": 10})], example=[])
def recent(a):
    hits = [(p, t) for p, t in _projects() if all(K.fold(w) in K.fold(p) for w in a.words)]
    return {"count": len(hits), "folders": [{"name": _call(p), "path": p, "last_used": time.strftime("%Y-%m-%d %H:%M", time.localtime(t))} for p, t in hits[:a.n]]}


def _called(name):
    """the folder they had open by this name, as heard"""
    all_ = [p for p, _ in _projects()]
    squash = lambda s: re.sub(r"[\W_]+", "", K.fold(s))
    want = squash(name)
    hits = [p for p in all_ if squash(_call(p)) == want] or [p for p in all_ if want and want in squash(_call(p))]
    if len(hits) != 1:
        raise K.AppError(f"{'several folders are' if hits else 'no such file or folder, and no recent project is'} called {name!r}",
                         hint="give the full path" + (", or ask which" if hits else ""), seen=hits or all_[:10])
    return hits[0]


# ---------------------------------------------------------------- open things
@cmd("open-path", "open a folder or file in VS Code, by its path (a file may carry :line) or by the name of a project they had open; never changes it", args=[("path", {}), ("--new", {"action": "store_true", "help": "in a new window"})])
def open_(a):
    p = a.path
    base = re.sub(r":\d+(:\d+)?$", "", p)
    # (a bare name is a project of theirs: a folder of that name where this tool happens to run is not what they mean)
    if not os.path.exists(base) or os.path.isdir(base) and not re.search(r"[\\/:]", p) and p not in (".", ".."):
        if re.search(r"[\\/:]", p):
            raise K.AppError(f"no such file or folder: {base}", hint="give a full path")
        p = base = _called(p)
    args = (["-n"] if a.new else ["-r"] if os.path.isfile(base) and not base.lower().endswith(".code-workspace") else []) + (["--goto", p] if p != base else [base])
    was = os.path.isdir(base) and _is_open(base)
    rc, out, err = _code(*args)
    if rc:
        raise K.AppError(f"code refused: {err.strip()[:200]}")
    if os.path.isdir(base):                                                # (so that `task` and `debug` know it was not them who opened it)
        _note_opened(base, was)
    return {"opened": p, "in_title": _shows(_call(os.path.abspath(base)))}


def _shows(name, seconds=6):
    """does a VS Code window carry this name in its title by now? (a new window takes a few seconds)"""
    return _until(lambda: any(name in t for _, t in K.top_windows(K.pids_of("Code.exe"))), seconds, 0.3)


@cmd("diff-files", "open VS Code's side-by-side diff of two files", args=[("left", {}), ("right", {})])
def diff_files(a):
    for p in (a.left, a.right):
        if not os.path.isfile(p):
            raise K.AppError(f"no such file: {p}")
    rc, _, err = _code("-r", "--diff", a.left, a.right)
    if rc:
        raise K.AppError(err.strip()[:200])
    return {"diff": [a.left, a.right], "in_title": _shows(os.path.basename(a.right))}


@cmd("view", "switch the sidebar: explorer, search, source-control, run (debug), extensions",
     window="show", args=[("name", {"choices": sorted(VIEWS)})])
def view(a):
    _send(VIEWS[a.name])
    tab = lambda: any(sel and n.startswith(VIEW_TAB[a.name]) for n, sel, _ in _named(TAB) or [])
    return {"view": a.name, "checked": _until(tab, 1.2, 0.3)}


@cmd("add-folder", "add a folder to the window used last, next to the one it has (it becomes a workspace); --remove takes it out of the window again, the folder itself stays", args=[("path", {}), ("--remove", {"action": "store_true"})])
def add_folder(a):
    p = os.path.abspath(a.path) if os.path.isabs(a.path) else _called(a.path)
    if not os.path.isdir(p):
        raise K.AppError(f"no such folder: {p}", hint="give a full path")
    if not _hwnd():
        raise K.AppError("VS Code is not running", hint="`open-path` opens a folder")
    rc, _, err = _code("--remove" if a.remove else "--add", p)
    if rc:
        raise K.AppError(f"code refused: {err.strip()[:200]}")
    if not a.remove:
        _note_opened(p, False)
    if a.remove:
        return {"removed": p, "checked": False, "note": "asked of VS Code; its window does not say which folders it has"}
    seen = _shows("(Workspace)")
    _undo(f"adding {os.path.basename(p)} to the VS Code window", ["add-folder", p, "--remove"], f"{os.path.basename(p)} is out of the window again.")
    return {"added": p, "checked": seen}


HOW = ("how", {"nargs": "?", "choices": ["show", "hide"], "help": "without it: the other way round from now"})
TOGGLED = {"checked": False, "note": "toggled: whether it is open or hidden now was not looked at (say show or hide to be sure)"}


@cmd("sidebar", "show or hide the sidebar, or the bottom panel", window="act", args=[("what", {"choices": ["sidebar", "panel"]}), HOW])
def sidebar(a):
    side = a.what == "sidebar"
    if a.how == "hide":
        was = _gone("View: Close Primary Side Bar" if side else "View: Hide Panel")
        return {"hidden": a.what, "checked": True, **({} if was else {"note": "it was hidden already"})}
    if a.how:
        return {"shown": a.what, "checked": _palette("View: Focus into Primary Side Bar" if side else "View: Focus into Panel")["checked"]}
    _send("^b" if side else "^j")
    return {"toggled": a.what, **TOGGLED}


# ---------------------------------------------------------------- command palette
@cmd("palette", "run a command-palette command by its name (e.g. 'View: Toggle Word Wrap'), only if VS Code has it; one that does more than show something or cannot be put back needs their yes. "
     "--pick: the row to take in the list it then opens", window="show", args=[WHAT, ("--pick", {"help": "e.g. palette \"Change Language Mode\" --pick Python"}), CONF])
def palette(a):
    c = _w(a.words) or None
    sure = bool(c) and c.lower() in SURE

    def run(c, pick, sure):
        if pick:
            _lit(pick)
        r = {**_palette(c, sure)}
        if pick:
            if not _until(_asks_more, 3):
                raise K.AppError(f"{r['ran']} ran, but the list to pick {pick!r} in was not seen: nothing picked", hint="say so")
            return {**r, "picked": _choose(pick, what="row")["ran"], "title": _title()}
        if _until(_asks_more, 0.3):
            r["note"] = "it opened a list or box that waits for a choice: nothing is chosen yet. Say that; `--pick <row>` takes one"
            r["choices"] = _rows()[0][:12]
        return {**r, "title": _title()}
    if c and not a.confirm and not a.pick and (sure or SHOWS.match(c)):
        return run(c, None, sure)
    w = _yes(a, "palette")
    if not w:
        return _ask("palette", {"palette": c, **_showing(), **({"pick": a.pick} if a.pick else {})}, f'Run the VS Code command "{c}"' + (f' and pick "{a.pick}"?' if a.pick else "?"))
    _still(w)
    r = run(w["palette"], w.get("pick"), True)
    gate.done(w)
    return r


@cmd("keys", "send a shortcut that only shows or moves something, e.g. ctrl+shift+g, alt+left, f12", window="show", args=[("combo", {})])
def keys(a):
    k = KEYS.get(a.combo.lower().replace(" ", ""))
    if not k:
        raise K.AppError(f"{a.combo} is not one of the shortcuts that only show something", hint="use the named command (palette, debug, terminal-run): they are asked first where it matters. Known: " + " ".join(KEYS))
    _send(k)
    return {"sent": a.combo, "checked": False, "note": "the keys were pressed; what they did was not looked at"}


# ---------------------------------------------------------------- editor
@cmd("save", "save the file that is showing, or every open one with --all (their own unsaved edits; nothing else is changed)",
     window="act", args=[("--all", {"action": "store_true"})])
def save(a):
    file = _parse_title(_title()).get("file")
    new = re.match(r"Untitled-\d", file or "")
    if a.all:
        _palette("File: Save All Files", sure=True)
    elif not file:
        raise Untouched("no file is showing in VS Code: nothing saved", hint="`save --all` saves every open one")
    else:
        _send("^s", edits=True)
    _until(lambda: not _dirty(), 0.5 if new else 3)
    if _dirty():                                                           # (a new file's title is its own first line, not Untitled-1)
        S["was"] = None                                                    # (it stays in front: they have to answer)
        return {"unsaved_now": True, "title": _title(), "note": "a new file: VS Code is asking them for a name and a place" if new
                else "not saved yet: a new file (VS Code is then asking them for a name and a place), or VS Code could not write it and says why"}
    return {"unsaved_now": False, "title": _title(), **({"note": "only the file showing was looked at"} if a.all else {})}


@cmd("close", "close the editor tab that is showing (a file with unsaved changes is left open); never the window", window="act", args=[])
def close(a):
    t = _title()
    if _dirty():
        raise K.AppError("the file has unsaved changes", hint="save it first, or they decide in VS Code")
    if t and not _parse_title(t).get("file") and not _tabs():
        raise K.AppError("no file is showing: nothing to close", hint="only a tab is closed here, never VS Code itself")
    _send("^{F4}")                                                         # (ctrl+W closes the window when no tab is left)
    return {"closed": _until(lambda: _title() != t, 3), "title": _title()}


@cmd("undo", "undo the last change in the file that is showing (ctrl+Z), or put it back again with --redo; not saved", window="act",
     args=[("--redo", {"action": "store_true"}), ("--times", {"type": int, "default": 1})])
def undo(a):
    if not 1 <= a.times <= 30:
        raise K.AppError("between 1 and 30 times")
    _editor()
    _send(*(["^y" if a.redo else "^z"] * a.times), pause=0.12, edits=True)
    return {"pressed": "redo" if a.redo else "undo", "times": a.times, **_parse_title(_title())}


@cmd("format", "format the file that is showing with its own formatter; `undo` puts it back, nothing is saved", window="act", args=[])
def format_(a):
    before = _dirty()
    _editor()
    r = _palette("Format Document", sure=True)
    changed = not before and _until(_dirty, 2.5)
    return {"file": _parse_title(_title()).get("file"), "checked": r["checked"], "changed": True if changed else None,
            **({} if changed else {"note": "the file was already unsaved, so whether this changed it cannot be seen" if before else "no change seen: it was tidy already, saves itself, or there is no formatter for this kind of file"})}


def _go(line, column=None):
    _send("^g")
    _type(f"{line}" + (f":{column}" if column else ""))
    _send("{ENTER}")
    return _until(lambda: (_cursor() or (0,))[0] == line, 1.5, 0.3)


@cmd("goto-line", "go to a line (and column) in the file that is showing", window="show", args=[("line", {"type": int}), ("column", {"type": int, "nargs": "?"})])
def goto_line(a):
    there = _go(a.line, a.column)
    at = _cursor()
    return {"line": a.line, "title": _title(), "checked": there, **({"note": f"the cursor is on line {at[0]}: the file may be shorter"} if at and not there else {})}


@cmd("goto-symbol", "go to a function, class or heading by its name in the file that is showing, or with --project in the whole project", window="show",
     args=[WORDS, ("--project", {"action": "store_true"})])
def goto_symbol(a):
    _lit(_w(a.words))
    if not a.project:
        _editor()
    _send("^t" if a.project else "^+o")
    r = _choose(_w(a.words), what="symbol")
    at = _cursor()
    return {"symbol": r["ran"], "checked": r["checked"], "file": _parse_title(_title()).get("file"), **({"line": at[0]} if at else {})}


@cmd("comment", "make the line with the cursor a comment, or a comment a line again (or line N of the file showing); not saved, `undo` puts it back", window="act", args=[("line", {"type": int, "nargs": "?"})])
def comment(a):
    before = _dirty()
    _editor()
    if a.line and not _go(a.line):
        raise Untouched(f"the cursor was not seen to reach line {a.line}: nothing changed", hint="is the file that long?")
    at = _cursor()
    r = _palette("Toggle Line Comment", sure=True)
    changed = not before and _until(_dirty, 1.5)
    # (not pressed by "undo that" itself: another file may be showing by then)
    _no_undo(f"the comment in {_parse_title(_title()).get('file')}", "it is an edit in the file; ask me to undo in VS Code while that file is showing")
    return {"file": _parse_title(_title()).get("file"), "line": at[0] if at else None, "checked": r["checked"], "changed": True if changed else None,
            **({} if changed else {"note": "the file was already unsaved, so whether this changed it cannot be seen" if before else "no change seen: it saves itself, or this kind of file has no comments"})}


def _files(folder, name):
    """the files of the folder called this (a path's end counts), what git ignores left out"""
    out = _rg(folder, "--files")
    if out is None:
        return []
    want = re.sub(r"^\./", "", name.replace("\\", "/").lower())
    return [f for f in out.replace("\\", "/").split("\n") if f and ("/" + f.lower()).endswith("/" + want)]


@cmd("goto-file", "open a file of the open folder by its name, e.g. README.md", window="show", args=[WORDS])
def goto_file(a):
    name = _w(a.words)
    if re.match(r"[^\w.]|(?:task|debug|term|ext|edt|view|chat|issue)\s", name, re.I):     # (in that box these run things: ">" is the palette)
        raise K.AppError(f"{name!r} is not the name of a file", hint="a command goes through `palette`")
    folder = _folder()
    hits = _files(folder, name) if folder else []
    others = len(hits) - 1
    hits = [h for h in hits if h.lower() == re.sub(r"^\./", "", name.replace("\\", "/").lower())] or hits      # (its whole path: the one at the top)
    if len(hits) > 1:
        raise K.AppError(f"{len(hits)} files are called {name}", hint="ask which, then goto-file with more of its path", seen=hits[:12])
    if hits and not re.search(r'[&|<>^%"!]', folder + hits[0]):
        rc, _, err = _code("-r", os.path.join(folder, os.path.normpath(hits[0])))
        if rc:
            raise K.AppError(f"code refused: {err.strip()[:200]}")
        return {"opened": hits[0], "folder": folder, "in_title": _shows(os.path.basename(hits[0])), **({"others_by_that_name": others} if others else {})}
    _send("^p")
    _type(name)
    time.sleep(0.6)
    _send("{ENTER}", pause=0.6)
    file = _parse_title(_title()).get("file") or ""
    return {"title": _title(), "is_it": os.path.basename(name.replace("\\", "/")).lower() in file.lower()}


@cmd("find", "open find in the file showing and type the text (finds only; changes nothing); to know where it is, use `search`", window="show", args=[WORDS])
def find(a):
    _lit(_w(a.words))
    _send("^f")
    _type(_w(a.words), clear=True)
    m = _matches()
    return {"find": _w(a.words), "checked": bool(m), **m}


@cmd("find-next", "go to the next place of what is in the find box (--previous: the one before)", window="show", args=[("--previous", {"action": "store_true"})])
def find_next(a):
    if not _parse_title(_title()).get("file"):
        raise Untouched("no file is showing in VS Code", hint="`goto-file` opens one")
    was = _cursor()
    _send("+{F3}" if a.previous else "{F3}")
    moved = _until(lambda: _cursor() != was, 1, 0.2) if was else False
    at = _cursor()
    return {"checked": moved, **({"line": at[0]} if at else {}), **_matches(), **({} if moved else {"note": "the cursor was not seen to move: nothing to find, or only one place"})}


OPTIONS = {"Use Regular Expression": "%r", "Match Whole Word": "%w", "Find in Selection": "%l", "Match Case": None}


def _find_options():
    """{option: on?} of the find box that has the cursor (the Search view has the same buttons); None when they cannot be read"""
    try:
        A = _uia()
        e, up = A.GetFocusedElement(), A.RawViewWalker
        for _ in range(12):
            if "find-widget" in (e.CurrentClassName or ""):
                found = e.FindAll(4, A.CreatePropertyCondition(30003, 50002))      # (check boxes; 30086: on or off)
                found = [found.GetElement(i) for i in range(found.Length)]
                return {o: x.GetCurrentPropertyValue(30086) == 1 for x in found for o in OPTIONS if (x.CurrentName or "").startswith(o)} or None
            e = up.GetParentElement(e)
    except Exception:
        pass
    return None


def _plain():
    """the find box looks for the words themselves: what they left on there from an earlier search is turned off. -> (options, turned off)"""
    was = _find_options()
    on = [o for o, k in OPTIONS.items() if k and (was or {}).get(o)]
    for o in on:
        _press(OPTIONS[o])
        if not _until(lambda: not (_find_options() or {o: True}).get(o), 1.5):
            raise Untouched(f"{o!r} is on in the find box and could not be turned off: nothing replaced", hint="they turn it off there")
    return was, on


@cmd("replace", "fill the replace box in the file showing; --apply replaces all, at once (no question: nothing is saved by it, and `undo` puts it back)",
     window="show", args=[("find", {"nargs": "?"}), ("with", {"nargs": "?"}), ("--apply", {"action": "store_true"}), STALE])
def replace(a):
    """It asks nothing (the ask-less rule): ctrl+Z in the editor puts every one of them back. A stale --confirm is ignored."""
    find_, with_, w = a.find, getattr(a, "with"), None
    file = _parse_title(_title()).get("file")
    if not find_ or with_ is None:
        raise K.AppError("replace what with what?", hint="replace <find> <with> [--apply]")
    elif a.apply and not file:
        raise K.AppError("no file is showing in VS Code", hint="`goto-file` opens one")
    elif a.apply:
        stop = _free(f'replace every "{find_}" with "{with_}" in {file}')
        if stop:
            return stop
    _lit(find_), _lit(with_)
    before = _dirty()
    _send("^h")
    _box()
    options, off = _plain()
    _type(find_, clear=True)
    find_box = (_focused() or {}).get("name")
    _send("{TAB}")
    _until(lambda: (_focused() or {}).get("name") != find_box, 2 if find_box else 0.1)
    _type(with_, clear=True)
    if not (w or a.apply):
        return {"prepared_in_box": True, "applied": False, **({"turned_off": off} if off else {})}
    _send("^%{ENTER}", pause=0.4, edits=True)
    changed = None if before else _until(_dirty, 1)
    _no_undo(f'replacing "{find_}" with "{with_}" in {file}', "`undo` (ctrl+Z in that file) puts it back while the file is still open")
    how = {"undo": "`undo` puts it back (ctrl+Z in that file)" + ("" if _autosave() else "; nothing was saved"), **({"turned_off": off} if off else {}), **({"only_same_capitals": True} if (options or {}).get("Match Case") else {})}
    if options is None:
        how["note"] = "whether the find box still had a pattern or whole words on from an earlier search could not be read: look at the result"
    return {"replaced": changed, "file": file, "unsaved": _dirty(), **how,
            **({} if changed else {"note": "the file was already unsaved: whether anything matched cannot be seen" if before else "nothing changed: no match"})}


@cmd("split", "split the editor to the right", window="show", args=[])
def split(a):
    return {"split": True, "checked": _palette("View: Split Editor Right", sure=True)["checked"]}


@cmd("new-file", "make a new, empty file with this name in the open folder (src/utils.py makes src too) and show it; without a name an untitled one (nothing on disk)", window="show",
     args=[("name", {"nargs": "*"}), ("--folder", {"help": "in this folder (default: the one open in VS Code)"})])
def new_file(a):
    name = _w(a.name)
    if not name:
        t = _title()
        _send("^n")
        return {"opened": _until(lambda: _title() != t, 1.5), "title": _title()}
    p = os.path.abspath(name if os.path.isabs(name) else os.path.join(_repo(argparse.Namespace(repo=a.folder)), name))
    if re.search(r'[<>:"|?*%^&!\r\n]', os.path.splitdrive(p)[1]) or name[-1] in "\\/. ":
        raise K.AppError(f"{name!r} cannot be the name of a file here", hint="letters, digits, . - _ and / for folders")
    if os.path.lexists(p):
        raise K.AppError(f"there is a {name} already: nothing made", hint="`open-path` shows it", seen=[p])
    if K.testing():
        raise K.AppError("a test round makes no file of theirs: nothing done")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    os.close(os.open(p, os.O_CREAT | os.O_EXCL))
    rc, _, err = _code("-r", p)
    return {"made": p, "in_title": not rc and _shows(os.path.basename(p)), **({"note": f"made, but VS Code did not show it: {err.strip()[:150]}"} if rc else {})}


@cmd("reopen", "open the tab again that was closed last", window="show", args=[])
def reopen(a):
    t = _title()
    r = _palette("View: Reopen Closed Editor", sure=True)
    new = _until(lambda: _title() != t, 2)
    return {"reopened": _parse_title(_title()).get("file") if new else None, "checked": new and r["checked"], "title": _title(), **({} if new else {"note": "no other file came up: there may be none to reopen"})}


@cmd("preview", "show the Markdown file that is showing as it will look, beside it (--here: in its place)", window="show", args=[("--here", {"action": "store_true"})])
def preview(a):
    file = _parse_title(_title()).get("file") or ""
    if not re.search(r"\.(?:md|markdown|mdown|mkd)$", file, re.I):
        raise Untouched(f"{file or 'no file'} is showing: only Markdown has a preview here", hint="`goto-file` shows the file first")
    _editor()
    r = _palette("Markdown: Open Preview" + ("" if a.here else " to the Side"), sure=True)
    return {"preview": file, "checked": r["checked"] and _until(lambda: any(n.startswith("Preview " + file) for n in _tabs() or []), 4, 0.4)}


@cmd("tab", "next or previous editor tab", window="show", args=[("which", {"choices": ["next", "previous"]})])
def tab(a):
    t = _title()
    _send("^{PGDN}" if a.which == "next" else "^{PGUP}")
    moved = _until(lambda: _title() != t, 1)
    return {"title": _title(), **_parse_title(_title()), "checked": moved, **({} if moved else {"note": "the same file is showing: no other tab, or the terminal has the cursor"})}


# ---------------------------------------------------------------- searching and problems
def _rg(folder, *args):
    """ripgrep (VS Code brings its own) in this folder; None when there is none. Its answer; a wrong pattern is said"""
    exe = next((x for r in (r"%LOCALAPPDATA%\Programs\Microsoft VS Code", r"%PROGRAMFILES%\Microsoft VS Code")
                for x in glob.glob(os.path.join(os.path.expandvars(r), "**", "node_modules.asar.unpacked", "@vscode", "ripgrep*", "bin", "**", "rg.exe"), recursive=True)), None) or shutil.which("rg")
    if not exe:
        return None
    rc, out, err = _run([exe, "--no-config", "--color", "never", "--hidden", *args,
                         *(x for g in ("!.git", *("!" + s for s in SECRET)) for x in ("--iglob", g))], cwd=folder, timeout=25, what="the search")
    if rc > 1 and not out:
        raise K.AppError(f"the search failed: {err.strip()[:300]}", hint="with --regex the words are a pattern")
    return out


@cmd("search", "where is this text in the project: every file and line with it (needs no window; what git ignores and files with keys are left out)",
     safe=True, args=[WORDS, REPO, ("--in", {"dest": "only", "default": "", "help": "only files like this, e.g. *.py"}), ("--regex", {"action": "store_true"}),
                      ("--case", {"action": "store_true", "help": "capitals count"}), ("-n", {"type": int, "default": 40})], example=["import"])
def search(a):
    folder, words, cap = _repo(a), _w(a.words), 200
    if not os.path.isdir(folder):
        raise K.AppError(f"no such folder: {folder}")
    # (ripgrep leaves such folders out only below the one it starts in; the project's own name does not count)
    rc, top, _ = _run(["git", "-C", folder, "rev-parse", "--show-toplevel"], what="git")
    inside = os.path.relpath(os.path.realpath(folder), os.path.realpath(top.strip())) if not rc and top.strip() else os.path.basename(os.path.realpath(folder))
    if _secret(inside):
        raise K.AppError(f"{inside} holds keys or passwords by its name: it is not read out", hint="search the project itself")
    out = _rg(folder, "--null", "--line-number", "--no-heading", "--with-filename", "--max-filesize", "5M", "--max-count", str(cap), "--max-columns", "300", "--max-columns-preview", "--sort", "path",
              *([] if a.regex else ["--fixed-strings"]), *([] if a.case else ["--ignore-case"]), *(["--glob", a.only] if a.only else []), "-e", words, ".")
    if out is None:
        raise K.AppError("ripgrep was not found", hint="VS Code brings it: is VS Code installed?")
    hits, per = [], {}
    for l in _lines(out):
        file, _, rest = l.partition("\0")
        line, _, text = rest.partition(":")
        if line.isdigit():
            file = re.sub(r"^\.[\\/]", "", file).replace("\\", "/")
            per[file] = per.get(file, 0) + 1
            hits.append({"file": file, "line": int(line), "text": _mask(text.strip()[:1000])[:200]})
    return {"folder": folder, "lines": len(hits), "files": len(per), "hits": hits[:a.n], **({"at_least": True} if cap in per.values() else {}),
            **({"most": sorted(per.items(), key=lambda x: -x[1])[:8]} if len(hits) > a.n else {})}


@cmd("search-in-files", "show them the Search view with this text typed in (for the results themselves: `search`)", window="show", args=[WORDS])
def search_in_files(a):
    _lit(_w(a.words))
    _send("^+f")
    _type(_w(a.words), clear=True)
    _send("{ENTER}")
    m = _said(r"([\d.,]+) results? in ([\d.,]+) files?|No results found", 3)
    return {"searched": _w(a.words), "checked": bool(m), **({"said": m[0]} if m else {})}


def _marks():
    """the errors, warnings and notes VS Code counts, from its status bar; None when it cannot be read"""
    for n, _, _ in _named(50000, 50005) or []:                             # button, link
        if n == "No Problems":
            return {}
        if re.match(r"(?:Errors|Warnings|Infos): \d", n):
            return {k.lower(): int(v) for k, v in re.findall(r"(Errors|Warnings|Infos): (\d+)", n)}
    return None


@cmd("problems", "the errors and warnings VS Code has found (of the files it has looked at), with file and line", window="act", args=[])
def problems(a):
    if not _hwnd():
        raise Untouched("VS Code is not running", hint="it finds problems only in files that are open in it")
    n = _marks()
    if n == {}:
        return {"count": 0, "problems": []}
    _palette("Problems: Focus on Problems View", sure=True)
    out = []

    def read():
        out[:], file = [], None
        for t, _, _ in _named(TREEITEM) or []:
            f = re.match(r"\d+ problems? in file (.+?) of folder ", t)
            m = re.match(r"(Error|Warning|Info|Problem): (.*) at line (\d+) and character \d+", t, re.S)
            if f:
                file = f[1]
            elif m:
                out.append({"kind": m[1].lower(), "file": file, "line": int(m[3]), "text": "(not shown: this file may hold keys)" if _secret(file) else _mask(m[2])[:300]})
        return out
    _until(read, 2.5, 0.3)
    if n is None and not out:
        raise K.AppError("the Problems panel could not be read", hint="it is open in VS Code: `shot` to look")
    return {"count": sum(n.values()) if n else len(out), **(n or {}), "problems": out[:40],
            **({"note": "only the rows that fit on its panel are listed"} if n and sum(n.values()) > len(out) else {})}


# ---------------------------------------------------------------- terminal
@cmd("terminal", "show or hide the integrated terminal (neither: the other way round); --new opens a fresh one", window="show", args=[HOW, ("--new", {"action": "store_true"})])
def terminal(a):
    if a.how == "hide":
        was = _gone("View: Hide Panel")
        return {"terminal": "hidden", "checked": True, **({} if was else {"note": "it was hidden already"})}
    if a.how and not a.new:                                                # (the toggle would close it while they are in it)
        return {"terminal": "shown", "checked": _palette("Terminal: Focus Terminal", sure=True)["checked"]}
    r = _palette("Terminal: Create New Terminal" if a.new else "View: Toggle Terminal", sure=True)      # (the keys differ by keyboard)
    return {"terminal": "new", "checked": r["checked"]} if a.new else {"terminal": "toggled", **TOGGLED}


SHELLS = {"powershell.exe", "pwsh.exe", "cmd.exe", "bash.exe", "zsh.exe", "fish.exe", "nu.exe"}      # (not ssh or wsl: what sits behind those cannot be seen)
# run beside a shell: its own screen, up to the cursor, and what stands after it on that line
SCREEN = r"""
import ctypes, json, sys
from ctypes import wintypes as W
k = ctypes.WinDLL("kernel32", use_last_error=True)
class B(ctypes.Structure): _fields_ = [("w", W.SHORT), ("h", W.SHORT), ("x", W.SHORT), ("y", W.SHORT), ("attr", W.WORD), ("win", W.SMALL_RECT), ("mw", W.SHORT), ("mh", W.SHORT)]
k.CreateFileW.restype = W.HANDLE
k.CreateFileW.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, W.LPVOID, W.DWORD, W.DWORD, W.HANDLE]
k.GetConsoleScreenBufferInfo.argtypes = [W.HANDLE, ctypes.POINTER(B)]
k.ReadConsoleOutputCharacterW.argtypes = [W.HANDLE, W.LPWSTR, W.DWORD, W.DWORD, ctypes.POINTER(W.DWORD)]
k.FreeConsole()
b, n = B(), W.DWORD()
if not k.AttachConsole(int(sys.argv[1])): sys.exit(1)
h = k.CreateFileW("CONOUT$", 0xC0000000, 3, None, 3, 0, None)
if not k.GetConsoleScreenBufferInfo(h, ctypes.byref(b)): sys.exit(1)
rows = []
for y in range(max(0, b.y - 40), b.y + 1):
    t = ctypes.create_unicode_buffer(b.w + 1)
    k.ReadConsoleOutputCharacterW(h, t, b.w, (y << 16), ctypes.byref(n))
    rows.append(t[:b.w].replace(chr(0), " "))
print(json.dumps({"rows": rows, "row": rows[-1][:b.x], "upto": "".join(rows[:-1]) + rows[-1][:b.x], "after": rows[-1][b.x:].strip()}))
"""


def _shells(also=()):
    """{process id: does nothing but a shell run in it?} of the shells VS Code itself started"""
    import psutil
    out = {}
    for pid in K.pids_of("Code.exe"):
        try:
            for c in psutil.Process(pid).children():
                if c.name().lower() in SHELLS | set(also):
                    out[c.pid] = all(x.name().lower() in SHELLS | {"conhost.exe", "openconsole.exe"} for x in c.children(recursive=True))
        except psutil.Error:
            pass
    return out


def _console(pid):
    """what stands on that shell's screen: {row: the cursor's line up to it, upto: all before the cursor, after}; None if it cannot be read"""
    try:
        r = subprocess.run([sys.executable, "-c", SCREEN, str(pid)], capture_output=True, text=True, encoding="utf-8", timeout=5, stdin=subprocess.DEVNULL,
                           creationflags=0x08000000, env=dict(os.environ, PYTHONUTF8="1"))
        return json.loads(r.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def _prompt(before):
    """(the new terminal's shell, its prompt) once it waits for a command, seen twice the same; None when that is not seen"""
    last = {}
    for _ in range(50):
        for pid, alone in _shells().items():
            at = _console(pid) if pid not in before and alone else None
            row = at["row"] if at and not at["after"] and re.search(r"[>$#%❯➜λ»]\s*$", at["row"]) else None
            if row and last.get(pid) == row:
                return pid, row
            last[pid] = row
        time.sleep(0.3)
    return None


@cmd("terminal-run", "run a command in a new integrated terminal (always asks them first; `terminal-read` reads what it prints)", window="show", args=[WHAT, CONF])
def terminal_run(a):
    w = _yes(a, "terminal-run")
    if not w:
        c = _w(a.words) or None
        return _ask("terminal-run", {"command": c}, f'Run "{c}" in a new VS Code terminal?')
    r = _in_terminal(w["command"])
    gate.done(w)
    return r


def _in_terminal(command):
    """types this command at the prompt of a new terminal and runs it; stops untouched where the prompt is not seen"""
    w = {"command": command}
    _lit(w["command"])
    # (never one that is open: what they typed there, a program or a session elsewhere would take the command in)
    before = _shells()
    _palette("Terminal: Create New Terminal", sure=True)
    ready = _prompt(before)
    if not ready or not _until(lambda: _where(TERM), 3):
        raise Untouched("the prompt of the new terminal could not be seen: nothing typed, nothing run", hint="VS Code's terminal may be asking something, or be on another computer (WSL, SSH)")
    pid, prompt = ready
    _send(_lit(w["command"]))
    if not _until(lambda: ((_console(pid) or {}).get("upto") or "").endswith(prompt + w["command"]), 3, 0.2):
        raise Untouched("what stands at the prompt is not exactly the command: Enter was not pressed, nothing run", hint="it is left in the new terminal for them to look at")
    _send("{ENTER}")
    return {"ran": w["command"], "next": "what it prints: terminal-read"}


@cmd("terminal-read", "what stands in VS Code's terminals: the last lines of each, the newest first, and whether something still runs in it (keys and passwords are not shown)", safe=True,
     args=[("-n", {"type": int, "default": 40, "help": "lines of each, 40 at most"})])
def terminal_read(a):
    import psutil
    out = []
    for pid, idle in _shells(also=("wsl.exe", "ssh.exe")).items():
        at = _console(pid)
        if not at:
            continue
        lines, cont = [], False
        for r in at["rows"]:                                               # (a full row goes on in the next: a key cut in two would not be known as one)
            lines[-1:] = [lines[-1] + r] if cont else [*lines[-1:], r]
            cont = not r.endswith(" ")
        text = _mask("\n".join(l.rstrip() for l in lines)).strip("\n").splitlines()
        try:
            p = psutil.Process(pid)
            out.append((p.create_time(), {"shell": p.name(), "busy": not idle, "lines": text[-max(1, min(a.n, 40)):]}))
        except psutil.Error:
            continue
    out = [x for _, x in sorted(out, key=lambda x: -x[0])]
    if not out:
        raise K.AppError("no terminal of VS Code could be read", hint="is one open? One on another computer cannot be read")
    return {"count": len(out), "terminals": out[:4], **({"note": "which one is showing is not known"} if len(out) > 1 else {})}


# how a file of this kind is run (py: with the project's own Python, if it has one)
RUNS = {".py": "python", ".js": "node", ".mjs": "node", ".cjs": "node", ".ts": "node", ".ps1": "powershell -File", ".rb": "ruby", ".go": "go run", ".php": "php"}


def _to_run(command):
    return _ask("terminal-run", {"command": command}, f'Run "{command}" in a new VS Code terminal?')


@cmd("run-file", "run a file of the open folder in a new terminal: the one showing, or by its name. Asks them first; their yes goes to terminal-run", args=[("name", {"nargs": "*"})])
def run_file(a):
    folder, name = _repo(argparse.Namespace(repo=None)), _w(a.name)
    showing = _parse_title(_title())
    name = name or showing.get("file")
    if not name:
        raise K.AppError("no file is showing in VS Code: run what?", hint="run-file <name>")
    if showing.get("unsaved") and showing.get("file") == os.path.basename(name):
        raise K.AppError(f"{name} has changes that are not saved: the old one would run", hint="`save` first")
    hits = _files(folder, name)
    hits = [h for h in hits if h.lower() == name.replace("\\", "/").lower()] if len(hits) > 1 and a.name and "/" in name.replace("\\", "/") else hits
    if len(hits) != 1:
        raise K.AppError(f"{len(hits) or 'no'} files are called {name}", hint="run-file with its path from the open folder" if hits else "is it in the open folder?", seen=hits[:12])
    how = RUNS.get(os.path.splitext(hits[0])[1].lower())
    if not how:
        raise K.AppError(f"how a {os.path.splitext(hits[0])[1] or 'file like this'} is run is not known here", hint="`debug run`, or `terminal-run` with the command they want")
    file = hits[0].replace("/", os.sep)
    if re.search(r"[\"'`$%&;|<>^!()]", file):
        raise K.AppError(f"{file}: a name with such signs in it is not put in a command", hint="they run it from VS Code")
    own = next((x for x in (r".venv\Scripts\python.exe", r"venv\Scripts\python.exe") if how == "python" and os.path.isfile(os.path.join(folder, x))), None)
    return _to_run(f"{own or how} " + (f'"{file}"' if " " in file else file))


def _tasks(folder):
    """{name: (command or None, where it is from)} of the project's tasks and package scripts; a script has a command of its own"""
    out = {}
    for f, key in ((os.path.join(".vscode", "tasks.json"), "tasks"), ("package.json", "scripts")):
        try:
            with open(os.path.join(folder, f), encoding="utf-8-sig") as h:
                got = json.loads(_blank(h.read())).get(key) or []
        except (OSError, ValueError, AttributeError):
            continue
        if isinstance(got, dict):
            by = next((n for l, n in (("pnpm-lock.yaml", "pnpm"), ("yarn.lock", "yarn"), ("bun.lockb", "bun"), ("bun.lock", "bun")) if os.path.isfile(os.path.join(folder, l))), "npm")
            out.update({n: (f"{by} run {n}", f) for n in got if n not in out})
        else:
            out.update({str(t.get("label") or t.get("taskName")): (None, f) for t in got if isinstance(t, dict) and (t.get("label") or t.get("taskName"))})
    return out


def _run_task(name):
    _palette("Tasks: Run Task", sure=True)
    if not _until(_asks_more, 4):
        raise K.AppError("the list of tasks did not come up: nothing run", hint="say so")
    r = _choose(name, what="task")
    return {"started": r["ran"], "checked": r["checked"], "next": "what it prints: terminal-read"}


@cmd("task", "run a task of the project or a script of its package.json by its name; without a name: which there are. Asks once per task, with the command it runs; after that yes the unchanged task runs with no question in a project of theirs that they opened themself (in their projects folder, trusted in VS Code). Changed, or anywhere else: it asks",
     window="show", args=[("name", {"nargs": "*"}), REPO, CONF])
def task(a):
    w = _yes(a, "task") if a.confirm and (_waits(a, "task") or not _own(_folder())) else None      # (an id from when it always asked: ignored)
    if w:
        if os.path.normcase(_folder() or "") != os.path.normcase(w["folder"]):
            raise Untouched("another project is showing in VS Code now: nothing run", hint="`open-path` the project first")
        if w.get("hash") and _definition(w["folder"], w["task"], w.get("command"))[0] != w["hash"]:
            raise K.AppError("what that task runs was changed since they were asked: nothing run", hint="ask again: the question shows what it runs now")
        r = _in_terminal(w["command"]) if w.get("command") else _run_task(w["task"])
        gate.done(w)
        if w.get("hash"):                                                  # (their yes holds for exactly this definition from here on)
            _approve(w["folder"], w["hash"])
        return r
    folder, name = _repo(a), _w(a.name)
    all_ = _tasks(folder)
    if not name:
        return {"folder": folder, "tasks": [{"name": n, "from": f.replace("\\", "/")} for n, (_, f) in all_.items()]}
    hit = [n for n in all_ if n == name] or [n for n in all_ if K.fold(n) == K.fold(name)]
    if len(hit) != 1:
        raise K.AppError(f"this project has no task {name!r}", hint="take one of `seen` if it is what they mean", seen=list(all_)[:20])
    command, _ = all_[hit[0]]
    if command and not re.fullmatch(r"[\w:.-]+", hit[0]):
        raise K.AppError(f"{hit[0]!r}: a name with such signs in it is not put in a command", hint="they run it from VS Code")
    if a.repo and os.path.normcase(folder) != os.path.normcase(_folder() or ""):
        raise K.AppError("a task runs in the window that has its project open, and that is another one", hint="`open-path` the project first")
    h, shown = _definition(folder, hit[0], command or "") if _own(folder) else (None, "")
    if not h:
        return _to_run(command) if command else _ask("task", {"task": hit[0], "folder": folder}, f'Run the task "{hit[0]}" of {_called_as(folder)}?')
    if not _approved(folder, h):                                           # (new, or changed since their yes: once, with what it runs)
        return _ask("task", {"task": hit[0], "folder": folder, "hash": h, "command": command or "", "runs": shown},
                    (f'Run "{command}" in a new VS Code terminal?' if command else f'Run the task "{hit[0]}" of {_called_as(folder)}?') + f" It runs: {shown}")
    stop = _free(f'running "{command}" in a new VS Code terminal' if command else f'running the task "{hit[0]}" of {_called_as(folder)}')
    if stop:
        return stop
    _no_undo(f"running {hit[0]} in {_called_as(folder)}", "what a program did cannot be taken back; `terminal-read` says what it printed")
    return {**(_in_terminal(command) if command else _run_task(hit[0])), "asked": False, "note": "their own project, and they said yes to exactly this before: run at once"}


# ---------------------------------------------------------------- run and debug
def _session():
    """what the debug toolbar says: "paused", "running", "" with no toolbar to be seen"""
    names = [n for n, _, c in _named(50000) or []]
    on = lambda *w: any(re.match(rf"(?:{'|'.join(w)})(?: \(|$)", n) for n in names)
    return "" if not on("Step Over") or not on("Stop", "Disconnect") else "paused" if on("Continue") else "running"


@cmd("debug", "start (F5), run without debugging, restart, continue, step (these start the program: they ask; after one yes to its launch.json, unchanged, no question in a project of theirs that they opened themself, in their projects folder and trusted; continue and step ask only when no program is seen to be paused), stop, breakpoint on the line with the cursor",
     window="show", args=[("action", {"choices": ["start", "run", "stop", "restart", "continue", "step-over", "step-into", "step-out", "breakpoint"], "nargs": "?"}), CONF])
def debug(a):
    keymap = {"start": "{F5}", "run": "^{F5}", "stop": "+{F5}", "restart": "^+{F5}", "continue": "{F5}",
              "step-over": "{F10}", "step-into": "{F11}", "step-out": "+{F11}", "breakpoint": "{F9}"}
    action, w = a.action, None
    now_ = _session() if _hwnd() else ""
    on = action in ("continue", "step-over", "step-into", "step-out")
    if on and now_ == "running" and not a.confirm:
        raise Untouched("the program is running, not paused: nothing to " + action.replace("-", " "), hint="it stops at a breakpoint, or `debug stop`")
    if action not in ("stop", "breakpoint") and not (on and now_ == "paused"):
        f = _folder()
        own = _own(f)                                                      # (their own project, opened by them, and a launch file they said yes to: no question)
        h, shown = _launch(f) if own else (None, "")
        w = _yes(a, "debug") if a.confirm and (_waits(a, "debug") or not own) else None
        if not w and (not h or not action or not _approved(f, h)):
            return _ask("debug", {"action": action, **_showing(), **({"folder": f, "hash": h, "runs": shown} if h else {})}, f"Start the program in VS Code ({action})?" + (f" It runs: {shown}" if h else ""))
        if not w:
            stop = _free(f"starting the program in VS Code ({action})")
            if stop:
                return stop
            _no_undo("starting the program in VS Code", "what a program did cannot be taken back; `debug stop` stops it")
        else:
            _still(w)
            action = w["action"]
            if w.get("hash") and _launch(w["folder"])[0] != w["hash"]:
                raise K.AppError("what the program starts with was changed since they were asked: nothing started", hint="ask again: the question shows what it runs now")
    if action == "breakpoint":
        _editor()                                                          # (in the file list F9 does nothing)
    was = _cursor()
    _send(keymap[action], edits=action != "breakpoint")                    # (starting saves the file, or a program writes to it)
    if w:
        gate.done(w)
        if w.get("hash"):
            _approve(w["folder"], w["hash"])
    if action == "breakpoint":
        return {"pressed": action, "title": _title(), **({"line": was[0]} if was else {}), "checked": False, "note": "it is put on or taken off that line: which of the two was not seen"}
    if action == "stop":
        ok = bool(now_) and _until(lambda: not _session(), 4, 0.3)
        return {"pressed": action, "title": _title(), "checked": ok, **({} if ok else {"note": "it was not seen to stop" if now_ else "no program was seen running"})}
    ok = _until(lambda: _cursor() != was or _session() == "running", 2, 0.2) if on and now_ else action != "run" and _until(_session, 8, 0.4)
    at = _cursor()
    return {"pressed": action, "title": _title(), "checked": bool(ok), "state": _session(), **({"line": at[0]} if at else {}),
            **({} if ok else {"note": "pressed; the program was not seen to go on or start (VS Code may be asking something)"})}


# ---------------------------------------------------------------- extensions
@cmd("ext-list", "list installed extensions with versions", safe=True, launch=False, example=[])
def ext_list(a):
    rc, out, err = _code("--list-extensions", "--show-versions")
    if rc:
        raise K.AppError(err.strip()[:200])
    items = [l.strip() for l in out.splitlines() if "@" in l]
    return {"count": len(items), "extensions": items}


@cmd("ext-search", "open the Extensions view searching for words (does not install)", window="show", args=[WORDS])
def ext_search(a):
    _lit(_w(a.words))
    _send("^+x")
    _type(_w(a.words), SMALL, clear=True)
    _send("{ENTER}")
    return {"searched": _w(a.words), "checked": False, "note": "the list is on their screen; `ext-find` gives the names and ids"}


@cmd("ext-find", "find extensions in VS Code's own store: name, id (what ext-install takes), maker, how often installed (needs no window)", safe=True, args=[WORDS, ("-n", {"type": int, "default": 8})])
def ext_find(a):
    import urllib.request
    # (filters: 8 for VS Code, 10 the words, 12 not those taken down; flags 256: with the numbers. The same service VS Code asks)
    ask = {"filters": [{"criteria": [{"filterType": 8, "value": "Microsoft.VisualStudio.Code"}, {"filterType": 10, "value": _w(a.words)}, {"filterType": 12, "value": "4096"}],
                        "pageNumber": 1, "pageSize": max(1, min(a.n, 30))}], "flags": 256}
    r = urllib.request.Request("https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery", json.dumps(ask).encode(),
                               {"Content-Type": "application/json", "Accept": "application/json;api-version=3.0-preview.1"})
    try:
        with urllib.request.urlopen(r, timeout=15) as h:
            got = json.load(h)["results"][0]["extensions"]
    except (OSError, ValueError, LookupError) as e:
        raise K.AppError(f"the store did not answer: {e}", hint="is the PC online?")
    count = lambda x: next((int(s["value"]) for s in x.get("statistics") or [] if s.get("statisticName") == "install"), None)
    return {"count": len(got), "extensions": [{"id": f"{x['publisher']['publisherName']}.{x['extensionName']}", "name": x.get("displayName"), "by": x["publisher"].get("displayName"),
                                               "about": (x.get("shortDescription") or "")[:120], "installs": count(x)} for x in got]}


def _ext(a, verb, flag, timeout):
    w = _yes(a, f"ext-{verb}")
    if not w:
        if not re.fullmatch(r"\w[\w-]*\.\w[\w.-]*", a.id or ""):
            raise K.AppError(f"{a.id!r} is not an extension's id", hint="it reads publisher.name; `ext-find <words>` gives it")
        return _ask(f"ext-{verb}", {"id": a.id}, f"{verb.capitalize()} the VS Code extension {a.id}?")
    rc, out, err = _code(flag, w["id"], timeout=timeout)
    gate.done(w)
    return {f"{verb}ed": rc == 0, "said": (out + err).strip()[:200]}


@cmd("ext-install", "install an extension by id (publisher.name): asks them first", args=[("id", {"nargs": "?"}), CONF], timeout=260)
def ext_install(a):
    return _ext(a, "install", "--install-extension", 240)


@cmd("ext-uninstall", "uninstall an extension by id: asks them first", args=[("id", {"nargs": "?"}), CONF], timeout=140)
def ext_uninstall(a):
    return _ext(a, "uninstall", "--uninstall-extension", 120)


@cmd("ext-update", "bring every extension to its newest version: asks them first (it downloads and installs)", args=[CONF], timeout=300)
def ext_update(a):
    w = _yes(a, "ext-update")
    if not w:
        return _ask("ext-update", {"extensions": "all"}, "Update all VS Code extensions to their newest versions?")
    have = lambda: dict(x.rsplit("@", 1) for x in ext_list(a)["extensions"])
    was = have()
    rc, out, err = _code("--update-extensions", timeout=270)
    gate.done(w)
    new = {k: f"{was.get(k)} -> {v}" for k, v in have().items() if was.get(k) != v}
    return {"updated": new, "count": len(new), **({"note": "VS Code said: " + _mask((err or out).strip())[-200:]} if rc else {} if new else {"note": "nothing was newer"})}


# ---------------------------------------------------------------- settings
def _blank(text):
    """VS Code's JSON as plain JSON of the same length: comments and commas too many become spaces"""
    text = re.sub(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*|/\*.*?\*/', lambda m: m[0] if m[0][0] == '"' else re.sub(r"[^\n]", " ", m[0]), text.lstrip("\ufeff"), flags=re.S)
    return re.sub(r'"(?:[^"\\\n]|\\.)*"|,(?=\s*[}\]])', lambda m: m[0] if m[0][0] == '"' else " ", text)


def _spans(plain):
    """{name: (start of the name, end of the value)} at the top of it, and where its last bracket is"""
    out, deep, name, colon, end = {}, 0, None, None, None
    for m in re.finditer(r'"(?:[^"\\]|\\.)*"|[{}\[\]:,]', plain):
        c = m[0]
        if c in "{[":
            deep += 1
        elif c in "}]" or c == "," and deep == 1:
            if deep == 1 and name and colon:
                out[name[0]] = (name[1], len(plain[:m.start()].rstrip()), colon)
            if deep == 1:
                name = colon = None
            if c != ",":
                deep -= 1
                end = m.start()
        elif deep == 1 and c == ":" and colon is None:
            colon = m.end()
        elif deep == 1 and name is None:
            name = (json.loads(c), m.start())
    return out, end


def _with(text, key, value, drop=False):
    """the settings file with this one setting changed (or taken out); every comment and line of theirs stays as it is"""
    plain = _blank(text)
    if not plain.strip():
        text = plain = "{\n}\n"
    spans, end = _spans(plain)
    said = json.dumps(value, ensure_ascii=False)
    nl = "\r\n" if "\r\n" in text else "\n"
    commas = re.sub(r'"(?:[^"\\\n]|\\.)*"|//[^\n]*|/\*.*?\*/', lambda m: re.sub(r"[^\n]", " ", m[0]), text, flags=re.S)      # (with the commas that are really there)
    if key in spans and not drop:
        a, b, c = spans[key]
        v = c + len(plain[c:b]) - len(plain[c:b].lstrip())
        return text[:v] + said + text[b:]
    if key in spans:
        a, e, c = spans[key]
        v = c + len(plain[c:e]) - len(plain[c:e].lstrip())
        after = re.match(r"\s*,", commas[e:])
        b = e + after.end() if after else e
        # (what they wrote beside it, before the value or after it, is theirs)
        said = [m[0] for part in (text[a:v], text[e:b]) for m in re.finditer(r'"(?:[^"\\\n]|\\.)*"|//[^\r\n]*|/\*.*?\*/', part, re.S) if m[0][0] == "/"]
        if not after:                                                      # (it was the last one: the comma before it goes)
            c = max((x for _, x, _ in spans.values() if x <= a), default=None)
            if c is not None and "," in commas[c:a]:
                i = commas.index(",", c)
                text = text[:i] + text[i + 1:]
                a, b = a - 1, b - 1
        if said:
            return text[:a] + "".join(x + nl if x[1] == "/" else x for x in said) + text[b:]
        line = text.rfind("\n", 0, a) + 1
        stop = text.find("\n", b)
        if stop >= 0 and not text[line:a].strip() and not text[b:stop].strip():
            a, b = line, stop + 1
        return text[:a] + text[b:]
    if drop:
        return text
    last = max((e for _, e, _ in spans.values()), default=None)
    m = re.search(r"\n([ \t]+)\"", plain)
    head = text[:end].rstrip()
    if last is not None and "," not in commas[last:end]:
        head = head[:last] + "," + head[last:]
    return head + nl + (m[1] if m else "    ") + json.dumps(key) + ": " + said + nl + text[end:]


def _settings_file():
    """the settings of the profile the window uses (its name stands in the title), and that name"""
    parts = [p.strip() for p in re.sub(r"\s*-?\s*Visual Studio Code.*$", "", _title()).split(" - ")]
    for x in _storage().get("userDataProfiles") or []:
        if isinstance(x, dict) and x.get("name") in parts[-1:] and isinstance(x.get("location"), str) and not (x.get("useDefaultFlags") or {}).get("settings"):
            return os.path.join(USER, "profiles", os.path.basename(x["location"].rstrip("/")), "settings.json"), x["name"]
    return os.path.join(USER, "settings.json"), None


@functools.lru_cache(None)
def _known():
    """the names of settings that VS Code and the extensions here know, as one text; None when it cannot be read"""
    app_ = next((x for r in (r"%LOCALAPPDATA%\Programs\Microsoft VS Code", r"%PROGRAMFILES%\Microsoft VS Code") for x in glob.glob(os.path.join(os.path.expandvars(r), "**", "out", "vs", "workbench", "workbench.desktop.main.js"), recursive=True)), None)
    if not app_:
        return None
    text = []
    for f in [app_, *glob.glob(os.path.join(os.path.dirname(app_), "..", "..", "..", "extensions", "*", "package.json")), *glob.glob(os.path.expanduser(os.path.join("~", ".vscode", "extensions", "*", "package.json")))]:
        try:
            with open(f, encoding="utf-8", errors="replace") as h:
                text.append(h.read())
        except OSError:
            pass
    return "\n".join(text)


def _kind_of(key, names):
    """boolean, number or the few words it can be, where VS Code's own text says a setting is only that; else None"""
    few = lambda t: [x[1:-1] for x in re.findall(r'"[^"\\]*"', t)] if re.fullmatch(r'\s*"[^"\\]*"(?:\s*,\s*"[^"\\]*")*\s*', t) else None
    m = re.search(rf'"{re.escape(key)}"\s*:\s*{{[^{{}}]{{0,400}}?"?\btype"?\s*:\s*("\w+"|\[[^\]]*\])', names)
    if m:
        words = re.match(r'[^{}\[\]]{0,300}?"?\benum"?\s*:\s*\[([^\[\]]*)\]', names[m.end():m.end() + 1500]) if m[1] == '"string"' else None
        return few(words[1]) if words else {'"boolean"': "boolean", '"number"': "number", '"integer"': "number"}.get(m[1])
    m = re.search(rf'\(\d+,"{re.escape(key[7:])}",(!|-?\d)', names) if key.startswith("editor.") else None      # (the editor's own: number, name, default)
    words = re.search(rf'\(\d+,"{re.escape(key[7:])}","[^"]*",\[([^\[\]]*)\]', names) if key.startswith("editor.") and not m else None
    return few(words[1]) if words else None if not m else "boolean" if m[1] == "!" else "number"


def _themes():
    """the names of the colour themes that are installed; [] when they cannot be read"""
    out = []
    for r in (r"%LOCALAPPDATA%\Programs\Microsoft VS Code\*\resources\app\extensions", r"%LOCALAPPDATA%\Programs\Microsoft VS Code\resources\app\extensions", r"%PROGRAMFILES%\Microsoft VS Code\*\resources\app\extensions", r"%PROGRAMFILES%\Microsoft VS Code\resources\app\extensions", r"%USERPROFILE%\.vscode\extensions"):
        for f in glob.glob(os.path.join(os.path.expandvars(r), "*", "package.json")):
            try:
                with open(f, encoding="utf-8-sig") as h:
                    got = (json.load(h).get("contributes") or {}).get("themes") or []
                out += [n for t in got if (n := t.get("id") or t.get("label")) and not n.startswith("%")]
            except (OSError, ValueError, AttributeError):
                continue
    return list(dict.fromkeys(out))


# settings that only change how VS Code looks or edits: done at once, also in a run nobody attends; "undo that" puts them back
LOOKS = re.compile(r"""editor\.(?!codeActionsOnSave|defaultFormatter|unicodeHighlight|experimental|language)[\w.]+|(?:breadcrumbs|zenMode|problems|outline|diffEditor)\.[\w.]+
|workbench\.(?:colorTheme|iconTheme|productIconTheme|preferred\w+Theme|startupEditor|fontAliasing|reduceMotion|tips\.enabled|(?:sideBar|secondarySideBar|activityBar|statusBar|panel|tree|list|view|layoutControl)\.[\w.]+)
|workbench\.editor\.(?:show\w+|tab\w+|enablePreview\w*|pinned\w+|wrapTabs|highlightModifiedTabs|decorations\.\w+|labelFormat|openPositioning|openSideBySideDirection|scrollToSwitchTabs|centered\w+)
|window\.(?:zoomLevel|zoomPerWindow|title\w*|menuBarVisibility|menuStyle|commandCenter|density\.\w+|autoDetect\w+|newWindowDimensions|open\w+InNewWindow|restore\w+|customTitleBarVisibility)
|files\.(?:autoSave\w*|trimTrailingWhitespace|insertFinalNewline|trimFinalNewlines|eol)|explorer\.(?:compactFolders|sortOrder\w*|autoReveal|openEditors\.\w+|decorations\.\w+|fileNesting\.enabled)
|scm\.(?:input\w+|diffDecorations\w*|compactFolders|default\w+)|terminal\.integrated\.(?:font\w+|cursor\w+|scrollback|lineHeight|letterSpacing)""".replace("\n", ""))
# the few settings that still take their yes, once (the ask-less rule: every other one is done at once and can be put back):
# which program is run or opened, what is trusted or goes through a proxy, and whether unsaved work or what is deleted can be got back
RISKS = re.compile(r"""security\..+|.*trust.*|http\..+|.*proxy.*|remote\..+|task\.allowAutomaticTasks|files\.(?:enableTrash|hotExit)|.*\.confirmDelete|workbench\.localHistory\..+
|terminal\.integrated\.(?:profiles|defaultProfile|automationProfile|shell|shellArgs|env|cwd)\b.*|.*\.env(?:\.\w+)?
|.*(?:path|executable|browser|command|interpreter|shell|args|program)(?:\.(?:windows|linux|osx))?""".replace("\n", ""), re.I)


@cmd("set", "change one of their VS Code settings, e.g. set editor.fontSize 16, set workbench.colorTheme \"Dark Modern\", set files.autoSave afterDelay; --reset puts it back to VS Code's own. "
     "No question (\"undo that\" puts it back), except for a setting that names a program to run, trusts or sends something, or lets work or deleted things be lost for good", args=[("key", {"nargs": "?"}), ("value", {"nargs": "?"}), ("--reset", {"action": "store_true"}), ("--if-still", {"help": "only while it is this now (for undo)"}), CONF])
def set_(a):
    w = _yes(a, "set") if _waits(a, "set") else None                       # (a stale --confirm is ignored: most settings no longer ask)
    key, drop = (w["key"], w["reset"]) if w else (a.key, a.reset)
    if not w:
        if not key or (a.value is None) != drop:
            raise K.AppError("set what to what?", hint="set <setting> <value>, or set <setting> --reset")
        if not re.fullmatch(r"[A-Za-z][\w-]*(?:\.[\w-]+)+", key) or re.search(HELD, key, re.I):
            raise K.AppError(f"{key!r} is not a setting that is changed here", hint="they change it in the Settings screen (`settings-open --search`)")
    try:
        value = None if drop else json.loads(w["to"] if w else a.value)
    except ValueError:
        value = a.value
    file, profile = _settings_file()
    file = os.path.realpath(file)                                          # (a link to a settings file kept elsewhere stays one)
    try:
        with open(file, encoding="utf-8", newline="") as f:
            text = f.read()
    except FileNotFoundError:
        text = ""
    except (OSError, UnicodeError) as e:                                   # (held by another program for a moment, or not UTF-8: never as if it were empty)
        raise K.AppError(f"their settings file could not be read ({getattr(e, 'strerror', None) or 'it is not saved as UTF-8'}): nothing changed", hint="once more in a moment")
    mark, text = ("\ufeff", text[1:]) if text[:1] == "\ufeff" else ("", text)
    try:
        have = json.loads(_blank(text) if _blank(text).strip() else "{}")
    except ValueError:
        have = None
    if not isinstance(have, dict):
        raise K.AppError("their settings file has a mistake in it: nothing changed", hint="`settings-open --json` shows it; VS Code marks the place")
    was = have.get(key)
    if a.if_still is not None and (json.dumps(was) if key in have else "") != a.if_still:      # ("" = not set)
        raise K.AppError(f"{key} is {json.dumps(was, ensure_ascii=False) if key in have else 'not set'} by now, which is not what I set: left as it is")
    if key == "workbench.colorTheme" and not drop and (all_ := _themes()):      # (VS Code says nothing of a name it does not have, and looks as before)
        value = next((n for n in all_ if K.fold(n) == K.fold(value)), None) or (value if value == was else None)
        if value is None:
            raise K.AppError("no colour theme of that name is installed: nothing changed", hint="take one of `seen` if it is what they mean", seen=all_[:40])
    if not w:
        names = _known() if not drop and key not in have else None
        if names and f'"{key}"' not in names and not (key.startswith("editor.") and re.search(rf'["{{,]{re.escape(key[7:])}["]?[:,]', names)):
            import difflib
            near = difflib.get_close_matches(key, set(re.findall(r'"([a-z]\w*(?:\.\w+)+)"', names)), 5, 0.7)
            raise K.AppError(f"VS Code has no setting called {key}: nothing changed", hint="take one of `seen` if it is what they mean" if near else "`settings-open --search` finds it", seen=near)
        want = _kind_of(key, names) if names and a.if_still is None else None
        if isinstance(want, list) and value not in want:
            raise K.AppError(f"{key} takes one of {', '.join(map(str, want))}, not {json.dumps(value, ensure_ascii=False)}: nothing changed", hint="once more with the one they mean", seen=want[:20])
        if want == "boolean" and not isinstance(value, bool) or want == "number" and (isinstance(value, bool) or not isinstance(value, (int, float))):
            raise K.AppError(f"{key} takes {'true or false' if want == 'boolean' else 'a number'}, not {json.dumps(value, ensure_ascii=False)}: nothing changed", hint="once more with " + ("true (on) or false (off)" if want == "boolean" else "the number in digits"))
        kind = lambda v: "on or off" if isinstance(v, bool) else "number" if isinstance(v, (int, float)) else type(v).__name__
        if key in have and not drop and was is not None and kind(was) != kind(value) and {kind(was), kind(value)} & {"on or off", "number"}:
            raise K.AppError(f"{key} is {json.dumps(was)} now, and {json.dumps(value)} is another kind of value: nothing changed", hint="true or false, or a number")
        if key not in have and drop or key in have and not drop and was == value and kind(was) == kind(value):
            return {"setting": key, "value": was, "note": "it was that already: nothing changed" if not drop else "it is VS Code's own value already", "nothing_changed_yet": True}
        if RISKS.fullmatch(key) and not LOOKS.fullmatch(key):
            return _ask("set", {"key": key, "to": "" if drop else json.dumps(value), "reset": drop}, f"Put the VS Code setting {key} back to its own value?" if drop else f"Set the VS Code setting {key} to {json.dumps(value, ensure_ascii=False)}?")
    if not w and not LOOKS.fullmatch(key):                                 # (asked about until the ask-less rule)
        stop = _free(f"put the VS Code setting {key} back to its own value" if drop else f"set the VS Code setting {key} to {json.dumps(value, ensure_ascii=False)}")
        if stop:
            return stop
    if K.testing():
        raise K.AppError("a test round changes no setting of theirs: nothing done")
    if _parse_title(_title()).get("file") == "settings.json" and _dirty():
        raise K.AppError("their settings file is open with changes that are not saved: nothing changed", hint="`save` first, then again")
    new = _with(text, key, value, drop)
    if json.loads(_blank(new)) != ({k: v for k, v in have.items() if k != key} if drop else {**have, key: value}):
        raise K.AppError("the settings file is written in a way that is not changed safely here: nothing changed", hint="`settings-open --search` for them")
    os.makedirs(os.path.dirname(file), exist_ok=True)
    tmp = f"{file}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(mark + new)
    try:
        with open(file, encoding="utf-8", newline="") as f:
            same = f.read() == mark + text
    except OSError:
        same = not text and not os.path.lexists(file)
    if not same:
        os.remove(tmp)
        raise K.AppError("the settings file was changed by something else just now: nothing changed", hint="once more")
    try:
        os.replace(tmp, file)
    except OSError as e:
        os.remove(tmp)
        raise K.AppError(f"the settings file could not be written: {e.strerror}", hint="nothing was changed; once more in a moment")
    with open(file, encoding="utf-8") as f:
        now_ = json.loads(_blank(f.read())).get(key)
    if w:
        gate.done(w)
    else:
        _undo(f"the VS Code setting {key}", ["set", *(["--reset"] if key not in have else []), f"--if-still={'' if drop else json.dumps(value)}", "--", key, *([json.dumps(was)] if key in have else [])], f"{key} is what it was.")
    try:
        with open(os.path.join(_folder() or "?", ".vscode", "settings.json"), encoding="utf-8") as f:
            own = key in json.loads(_blank(f.read()))
    except (OSError, ValueError, TypeError):
        own = False
    return {"setting": key, "value": now_, "was": was if key in have else "VS Code's own value", "checked": now_ == (None if drop else value), **({"profile": profile} if profile else {}),
            **({} if w else {"undo": "\"undo that\" puts it back"}),
            **({"note": "the project that is open has its own value for this, and that one counts there"} if own else {})}


def _shown(lines):
    """settings lines without what is in them that is a key: by its name, in a list of variables or headers, or by its shape"""
    out, deep = [], 0
    hold = re.compile(rf'"[^"]*(?:{HELD})[^"]*"\s*:|"(?:[^"]*\.)?(?:env|headers)(?:\.\w+)?"\s*:', re.I)
    for l in lines:
        bare = re.sub(r'"(?:[^"\\]|\\.)*"', "", l)
        step = len(re.findall(r"[{\[]", bare)) - len(re.findall(r"[}\]]", bare))
        if deep:
            m = re.match(r'("(?:[^"\\]|\\.)*"\s*:\s*)', l)
            deep = max(0, deep + step)
            out.append(l if re.fullmatch(r"[\s{}\[\],]*", l) else (m[1] if m else "") + "(not shown)")
        elif hold.search(l):
            deep = max(0, step)
            out.append(l[:hold.search(l).end()] + " (not shown)")
        else:
            out.append(_mask(l))
    return out


@cmd("settings", "read their user settings (all, or lines matching --key; a password or token is not shown); read-only", safe=True, launch=False,
     args=[("--key", {"default": ""})], example=[])
def settings(a):
    try:
        with open(_settings_file()[0], encoding="utf-8-sig") as f:
            lines = [l for l in _shown([l.strip() for l in f if l.strip() and not l.strip().startswith("//")]) if not l.startswith(("{", "}"))]
    except FileNotFoundError:
        raise K.AppError("no user settings file", hint="all settings are at their defaults")
    except (OSError, UnicodeError) as e:
        raise K.AppError(f"their settings file could not be read ({getattr(e, 'strerror', None) or 'it is not saved as UTF-8'})", hint="once more in a moment")
    if a.key:
        lines = [l for l in lines if a.key.lower() in l.lower()]
    return {"count": len(lines), "settings": lines[:80]}


@cmd("settings-open", "open the Settings screen, optionally searching for a word; --json opens settings.json", window="show", args=[("--search", {"default": ""}), ("--json", {"action": "store_true"})])
def settings_open(a):
    if a.json:
        _palette("Preferences: Open User Settings (JSON)", sure=True)
        return {"opened": "settings.json"}
    _lit(a.search)
    _palette("Preferences: Open Settings (UI)", sure=True)
    if a.search:
        _type(a.search, SMALL, clear=True)
    return {"opened": "settings", "search": a.search}


@cmd("settings-theme", "open the colour-theme picker (this only opens it)", window="show", args=[])
def settings_theme(a):
    _send("^k^t")
    return {"opened": "theme picker", "checked": _until(_asks_more, 1.5), "note": "nothing is chosen yet: they choose, or `set workbench.colorTheme`"}


# ---------------------------------------------------------------- git
@cmd("git-status", "branch and changed files of the folder open in VS Code", safe=True, launch=False, args=[REPO], example=[])
def git_status(a):
    return _status(_repo(a))


def _status(repo):
    b = _lines(_git(repo, "status", "--porcelain=v1", "-b", "-uno"))
    files = _entries(repo)
    top = _top(repo)
    return {"repo": repo, **({"names_start_at": top} if os.path.normcase(os.path.realpath(top)) != os.path.normcase(os.path.realpath(repo)) else {}), "project": _called_as(repo),
            "branch": b[0][3:] if b else None, "changed": len(files), "files": [{**f, "status": f["status"].strip()} for f in files[:60]]}


@cmd("git-branches", "list local (and with --all remote) branches and which is current", safe=True, launch=False,
     args=[REPO, ("--all", {"action": "store_true"})], example=[])
def git_branches(a):
    repo = _repo(a)
    out = _git(repo, "branch", "--no-color", *(["-a"] if a.all else []))
    cur, names = None, []
    for l in _lines(out):
        n = l[2:].strip()
        if l.startswith("*"):
            cur = n
        names.append(n)
    return {"repo": repo, "project": _called_as(repo), "current": cur, "branches": names}


def _patch(look, one):
    """the start of a change, without the text of files that hold keys: {stat, patch, truncated, not_shown}"""
    # (names of the whole change, not only of the files asked for: a file with keys that was given another name still holds them)
    names, moved, i = look("--name-status", "-z").split("\0"), [], 0
    while i + 1 < len(names):
        n = 2 if names[i][:1] in "RC" else 1
        pair = names[i + 1:i + 1 + n]
        if n == 2 and any(map(_secret, pair)):
            moved += pair
        i += 1 + n
    hide = [f":(top,exclude,icase,glob)**/{x}{end}" for x in SECRET for end in ("", "/**")] + [f":(top,exclude,literal){x}" for x in moved]
    touched = [x for x in look("--name-only", "-z", "--", *one).split("\0") if x]
    hidden = [x for x in touched if _secret(x) or x in moved]
    stat, patch = look("--stat", "--", *one), look("--no-color", "-U2", "--", *one, *hide)
    # (a block with a private key begins and ends on lines of its own: masked before it is cut)
    return {"stat": _lines(stat.strip())[-20:], "patch": _mask(patch[:200000])[:6000], "truncated": len(patch) > 6000,
            **({"not_shown": hidden[:30], "note": "changed too, but their content is not shown: such files hold keys or passwords"} if hidden else {})}


HOW_DIFF = ("--no-ext-diff", "--no-textconv", "--submodule=short", "-M")


@cmd("git-diff", "what changed (stat and the start of the patch), new files by name; --staged for staged changes", safe=True, launch=False,
     args=[REPO, ("--staged", {"action": "store_true"}), ("--file", {"default": ""})], example=[])
def git_diff(a):
    repo, of = _repo(a), ["--cached"] if a.staged else []
    all_ = _entries(repo)
    top, names = _pick_files(repo, [a.file] if a.file else [], [e["file"] for e in all_])
    one = _spec(names)
    r = {"repo": repo, "project": _called_as(repo), **_patch(lambda *how: _git(top, "diff", *HOW_DIFF, *of, *how), one)}
    some = _entries(top, *one) if one else all_
    new, staged = [e["file"] for e in some if e["status"] == "??"], [e["file"] for e in some if e["status"][0] not in " ?!"]
    if new and not a.staged:
        r["new_files"] = new[:40]                                          # (git's own diff says nothing of them)
    if staged and not a.staged:
        r["staged_too"] = f"{len(staged)} files have staged changes, which are not in this: --staged"
    return r


@cmd("git-log", "the last commits (hash, author, date, subject), of one file with --file", safe=True, launch=False,
     args=[REPO, ("-n", {"type": int, "default": 10}), ("--file", {"default": ""})], example=[])
def git_log(a):
    repo = _repo(a)
    top, names = _pick_files(repo, [a.file] if a.file else [], _tracked(repo) if a.file else [])
    if _run(["git", "-C", top, "rev-parse", "--verify", "-q", "HEAD"], what="git")[0]:
        _git(repo, "rev-parse", "--git-dir")
        return {"repo": repo, "project": _called_as(repo), "commits": [], "note": "nothing was committed here yet"}
    out = _git(top, "log", "--no-ext-diff", "--no-textconv", f"-{max(1, a.n)}", "--date=short", "--format=%h%x1f%an%x1f%ad%x1f%s", *(["--follow"] if names else []), "--", *names)
    r = [dict(zip(("hash", "author", "date", "subject"), _mask(l).split("\x1f", 3))) for l in _lines(out)]
    return {"repo": repo, "project": _called_as(repo), **({"file": names[0]} if names else {}), "commits": r, **({} if r else {"note": "no commit has a file of that name"})}


@cmd("git-show", "what was in a commit: its message, files and the start of the patch (without a hash: the last one)", safe=True, launch=False, args=[("commit", {"nargs": "?", "default": "HEAD"}), REPO], example=[])
def git_show(a):
    repo = _repo(a)
    rc, out, _ = _run(["git", "-C", repo, "rev-parse", "--verify", "-q", "--end-of-options", a.commit + "^{commit}"], what="git")
    if rc:
        _git(repo, "rev-parse", "--git-dir")
        raise K.AppError(f"no commit {a.commit} here", hint="`git-log` has the last ones")
    top, c = _top(repo), out.strip()
    h, who, when, text = _git(top, "log", "-1", "--no-ext-diff", "--no-textconv", "--date=short", "--format=%h%x1f%an%x1f%ad%x1f%B", c).split("\x1f", 3)
    # (a merge: against the branch it came into)
    return {"repo": repo, "project": _called_as(repo), "hash": h, "author": who, "date": when, "message": _mask(text.strip())[:1500],
            **_patch(lambda *how: _git(top, "show", "--format=", "-m", "--first-parent", *HOW_DIFF, c, *how), [])}


@cmd("git-blame", "who last changed a line of a file, when and in which commit (--to N: up to that line); without a line, how many lines are whose", safe=True, launch=False,
     args=[("file", {}), ("line", {"type": int, "nargs": "?"}), ("--to", {"type": int}), REPO])
def git_blame(a):
    repo = _repo(a)
    top, (name,) = _pick_files(repo, [a.file], tracked := _tracked(repo))
    if name not in tracked:
        raise K.AppError(f"git does not keep a file {name} here", hint="its path from the top of the project", seen=[x for x in tracked if x.endswith("/" + os.path.basename(name))][:8])
    if _secret(name):
        raise K.AppError(f"{name} may hold keys or passwords: it is not read out", hint="`git-log --file` says who changed it")
    span = ["-L", f"{a.line},{max(a.line, a.to or a.line)}"] if a.line else []
    out, one, lines, whose = _git(top, "blame", "--no-textconv", "--line-porcelain", *span, "--", name), {}, [], {}
    for l in _lines(out):
        if l.startswith("\t"):
            new = set(one["hash"]) == {"0"}
            who = "not committed yet" if new else one["author"]
            whose[who] = whose.get(who, 0) + 1
            lines.append({"line": one["line"], "author": who, **({} if new else {"hash": one["hash"][:8], "date": time.strftime("%Y-%m-%d", time.localtime(int(one["author-time"]))), "subject": one["summary"]}),
                          "text": _mask(l[1:])[:200]})
            one = {}
        elif not one:
            h, _, n = l.split(" ")[:3]
            one = {"hash": h, "line": int(n)}
        else:
            k, _, v = l.partition(" ")
            one[k] = v
    return {"project": _called_as(repo), "file": name, **({"lines": lines[:40]} if a.line else {"whose": dict(sorted(whose.items(), key=lambda x: -x[1])[:12]), "lines": len(lines)})}


@cmd("commit-draft", "draft a commit message from the staged (or else all) changes: files and stats; commits nothing",
     safe=True, launch=False, args=[REPO], example=[])
def commit_draft(a):
    repo = _repo(a)
    all_ = _entries(repo)
    on = [e for e in all_ if e["status"][0] not in " ?!"]
    src, of = ("staged", ["--cached"]) if on else ("unstaged", [])
    if not all_:
        return {"project": _called_as(repo), "draft": None, "note": "nothing changed"}
    # (a new file is a change too, though git's own diff says nothing of it)
    files = [("A" if e["status"] == "??" else e["status"].strip()[0], e["file"]) for e in on or all_]
    kind = {"A": "add", "M": "update", "D": "remove", "R": "rename"}
    verbs = sorted({kind.get(s, "change") for s, _ in files})
    top = sorted({n.split("/")[0] if "/" in n else os.path.splitext(n)[0] for _, n in files})
    subject = f"{verbs[0].capitalize()} {', '.join(top[:3])}" + (" and more" if len(top) > 3 else "")
    stat = _git(repo, "diff", "--no-ext-diff", "--no-textconv", *of, "--stat").strip().split("\n")
    stat = [x for x in stat if x]
    return {"project": _called_as(repo), "source": src, "suggested_subject": subject[:72], "files": [f"{s}\t{n}" for s, n in files[:40]], "stat": stat[-1] if stat else f"{len(files)} new files",
            "note": "rewrite the subject from the files and stat; nothing was committed"}


def _index(a, name, ask, *do):
    """stage or unstage: each is the other's way back, unless what was staged differs from the file (that version is only there)"""
    w = _yes(a, name)
    if not w:
        repo = _repo(a)
        if not a.files:
            raise K.AppError(f"{name} of what?", hint="name the files; `.` is all of them")
        all_ = _entries(repo)
        top, names = _pick_files(repo, a.files, [e["file"] for e in all_])
        both = _both(names, all_)
        if name == "git-stage" and len(both) > len(names):                 # (the old name of a file that was moved: gone already when the move is staged)
            known = set(_tracked(repo))
            both = names + [n for n in both[len(names):] if n in known]
        spec = _spec(both)
        found = _entries(top, *spec)
        states = [e["status"] for e in found]
        lost = any("U" in x or x in ("AA", "DD") or (x[0] not in " ?!" and x[1] != " ") for x in states)
        if not states:
            raise K.AppError("nothing has changed there", hint="`git-status` lists what has")
        if lost or _runs_own(repo):
            why = "what is staged of it now differs from the file and is replaced" if lost else "this repository then runs a program of its own"
            return _ask(name, {"repo": top, "files": spec}, f"{ask} {', '.join(names)} in {_called_as(top)}? ({why})")
        w = {"repo": top, "files": spec, "open": repo}
        _git(top, *do, "--", *spec)
        # (the way back is only for what this changes: what was staged before stays staged)
        back = [n for e in found if (e["status"][0] in " ?") == (name == "git-stage") for n in (e["file"], e.get("was")) if n]
        if back and len(back) <= 40:
            other = "git-unstage" if name == "git-stage" else "git-stage"
            _undo(f"{'staging' if name == 'git-stage' else 'unstaging'} {len(back)} files", [other, "--repo", top, *back], "They are as they were in what is staged.")
    else:
        _git(w["repo"], *do, "--", *w["files"])
        gate.done(w)
    return _status(w.get("open") or w["repo"])


@cmd("git-stage", "stage files (git add); `git-unstage` puts it back, so it asks first only where that is not certain", args=[REPO, ("files", {"nargs": "*"}), CONF])
def git_stage(a):
    return _index(a, "git-stage", "Stage", "add")


@cmd("git-unstage", "take files out of what is staged; the files themselves are not touched", args=[REPO, ("files", {"nargs": "*"}), CONF])
def git_unstage(a):
    return _index(a, "git-unstage", "Unstage", "reset", "-q")


def _staged(repo):
    return [x for x in _git(repo, "diff", "--no-ext-diff", "--cached", "--name-only", "-z").split("\0") if x]


def _on(repo):
    """{branch, head}: where a commit would go"""
    return {"branch": _git(repo, "branch", "--show-current").strip(), "head": _run(["git", "-C", repo, "rev-parse", "-q", "--verify", "HEAD"], what="git")[1].strip()}


def _as_staged(repo):
    """what exactly is staged, by content: a yes is to that"""
    return _git(repo, "diff", "--no-ext-diff", "--cached", "--raw", "--no-abbrev")


# what a commit starts besides git itself, when the repository names it: its hooks, and a program that signs
COMMIT_HOOKS = ("pre-commit", "prepare-commit-msg", "commit-msg", "post-commit")
SIGNS = r"gpg\..*|commit\.gpgsign|core\.hookspath|commit\.template"


@cmd("git-commit", "commit what is staged with this message, at once (`git-undo-commit` takes it back while it is not pushed). It asks them first only where the repository "
     "runs programs of its own at a commit (hooks), or a staged file may hold keys", args=[REPO, ("message", {"nargs": "?"}), CONF], timeout=130)
def git_commit(a):
    w = _yes(a, "git-commit") if _waits(a, "git-commit") else None         # (a stale --confirm is ignored)
    free = not w
    if not w:
        repo = _repo(a)
        staged = _staged(repo)
        if not staged:
            raise K.AppError("nothing is staged", hint="stage files first")
        held = [x for x in staged if _secret(x)]
        on = _on(repo)
        why = "this repository then runs a program of its own" if _runs_own(repo, *COMMIT_HOOKS, more=SIGNS) else f"{', '.join(held[:3])} among them may hold keys or passwords" if held else ""
        if why or not a.message:
            return _ask("git-commit", {"repo": repo, "message": a.message, "files": staged, "exactly": _as_staged(repo), **on},
                        f'Commit {len(staged)} staged files {"on the branch " + on["branch"] if on["branch"] else "on no branch"} in {_called_as(repo)} with "{a.message}"? ({why})')
        stop = _free(f'commit {len(staged)} staged files {"on the branch " + on["branch"] if on["branch"] else "on no branch"} in {_called_as(repo)} with "{a.message}"')
        if stop:
            return stop
        w = {"repo": repo, "message": a.message, **on}
    else:
        if _on(w["repo"]) != {"branch": w["branch"], "head": w["head"]}:
            raise K.AppError(f"the branch is no longer {w['branch'] or 'the same'} as it was when they were asked: nothing committed", hint="ask again")
        if _as_staged(w["repo"]) != w["exactly"]:
            raise K.AppError("what is staged changed since they were asked: nothing committed", hint="ask again")
    out = _git(w["repo"], "commit", "-m", w["message"], timeout=120)
    if free:
        _undo(f"the commit {w['message']}", ["git-undo-commit", "--repo", w["repo"]], "The commit is taken back; its changes are staged again.")
    else:
        gate.done(w)
    return {"project": _called_as(w["repo"]), "committed": _lines(out.strip())[0], **({"branch": w["branch"] or "no branch", "undo": "`git-undo-commit` takes it back while it is not pushed"} if free else {})}


@cmd("git-switch", "switch to another branch, also one that is only on the remote (`git-fetch` gets the newest): at once when nothing is changed, else it asks them first", args=[REPO, ("branch", {"nargs": "?"}), CONF])
def git_switch(a):
    w = _yes(a, "git-switch")
    if not w:
        repo = _repo(a)
        out = _lines(_git(repo, "branch", "--no-color"))
        names = [n[2:].strip() for n in out if not n[2:].startswith("(")]
        far = None
        if a.branch and a.branch not in names:
            refs = [r[13:] for r in _lines(_git(repo, "for-each-ref", "--format=%(refname)", "refs/remotes")) if not r.endswith("/HEAD")]
            hits = [r for r in refs if r == a.branch] or [r for r in refs if any(r == f"{m}/{a.branch}" for m in _git(repo, "remote").split())]
            if len(hits) > 1:
                raise K.AppError(f"{len(hits)} remotes have a branch {a.branch}: which?", hint="ask them, then with its remote before it", seen=hits)
            far = hits[0] if hits else None
            if far:
                a.branch = far[len(max((m for m in _git(repo, "remote").split() if far.startswith(m + "/")), key=len)) + 1:]
                far = None if a.branch in names else far
        if a.branch not in names and not far:
            raise K.AppError(f"no branch {a.branch}, here or on a remote as last seen", hint="`git-fetch` looks for new ones. Here: " + ", ".join(names))
        now = next((n[2:].strip() for n in out if n.startswith("*")), "(")
        w = {"repo": repo, "branch": a.branch, **({"from": far} if far else {})}
        changed = [l for l in _lines(_git(repo, "status", "--porcelain=v1")) if not l.startswith("??")]
        why = "there are changes that are not committed" if changed else "no branch is checked out now: commits made here could be lost" if now.startswith("(") \
            else "this repository then runs a program of its own" if _runs_own(repo, "post-checkout") else ""
        if why:
            return _ask("git-switch", w, f"Switch {_called_as(repo)} to branch {a.branch}? ({why})")
    _git(w["repo"], "switch", "--no-guess", "--no-overwrite-ignore", *(["--track", "-c", w["branch"], w["from"]] if w.get("from") else [w["branch"]]))      # (a file git ignores is never written over)
    if a.confirm:
        gate.done(w)
    elif now != w["branch"]:
        _undo(f"switching to {w['branch']}", ["git-switch", "--repo", w["repo"], now], f"It is on {now} again.")
    return _status(w["repo"])


@cmd("git-new-branch", "make a new branch from here and switch to it; the files stay as they are, changes included", args=[REPO, ("name", {"nargs": "*"}), CONF])
def git_new_branch(a):
    w = _yes(a, "git-new-branch")
    if not w:
        repo, name = _repo(a), "-".join(_w(a.name).split())
        if not name or name.startswith("-") or _run(["git", "check-ref-format", "--branch", name], what="git")[0]:
            raise K.AppError(f"{name!r} cannot be the name of a branch", hint="letters, digits, - and /")
        w = {"repo": repo, "branch": name}
        if _runs_own(repo, "post-checkout"):
            return _ask("git-new-branch", w, f"Make the branch {name} in {_called_as(repo)} and switch to it? (this repository then runs a program of its own)")
    _git(w["repo"], "switch", "--no-track", "-c", w["branch"])
    if a.confirm:
        gate.done(w)
    return _status(w["repo"])


@cmd("git-pull", "get what is new on the current branch's remote and move the branch up to it, at once; never merges, a branch that went its own way is left alone. "
     "It asks them first only where the repository runs programs of its own on it", args=[REPO, CONF], timeout=130)
def git_pull(a):
    w = _yes(a, "git-pull") if _waits(a, "git-pull") else None             # (a stale --confirm is ignored)
    free = not w
    if not w:
        repo = _repo(a)
        cur = _git(repo, "branch", "--show-current").strip()
        if not cur:
            raise K.AppError("no branch is checked out", hint="`git-switch` to one first")
        try:
            up = _git(repo, "rev-parse", "--abbrev-ref", "@{upstream}").strip()
        except K.AppError:
            raise K.AppError(f"{cur} follows no branch on a remote", hint="it has not been pushed from here yet")
        w = {"repo": repo, "branch": cur, "from": up}
        if _runs_own(repo, "post-merge", online=True):
            return _ask("git-pull", w, f"Pull what is new from {up} into {cur} of {_called_as(repo)}? (this repository then runs a program of its own)")
        stop = _free(f"pull what is new from {up} into {cur} of {_called_as(repo)}")
        if stop:
            return stop
    r = w["repo"]
    if _git(r, "branch", "--show-current").strip() != w["branch"] or _git(r, "rev-parse", "--abbrev-ref", "@{upstream}").strip() != w["from"]:
        raise K.AppError(f"the branch is no longer {w['branch']}: nothing pulled", hint="ask again")
    _git(r, "fetch", *(["--no-recurse-submodules"] if free else []), timeout=100)
    was = _git(r, "rev-parse", "HEAD").strip()
    mine, theirs = map(int, _git(r, "rev-list", "--left-right", "--count", "HEAD...@{upstream}").split())
    if mine and theirs:
        raise K.AppError(f"{w['branch']} has {mine} commits of its own and {w['from']} has {theirs} new ones: nothing changed here", hint="they decide how to join them, in VS Code")
    if theirs:
        _git(r, "merge", "--ff-only", "--no-overwrite-ignore", "@{upstream}")
    back = f"the branch was at {was[:10]} before; `git reset --keep {was[:10]}` in a terminal there moves it back"
    if not free:
        gate.done(w)
    elif theirs:
        _no_undo(f"pulling {theirs} new commits into {w['branch']} of {_called_as(r)}", back)
    new = _lines(_git(r, "log", "-20", "--format=%h|%an|%s", f"{was}..HEAD")) if theirs else []
    return {"project": _called_as(r), "branch": w["branch"], "new_commits": theirs, "commits": [dict(zip(("hash", "author", "subject"), l.split("|", 2))) for l in new],
            "files": _lines(_git(r, "diff", "--no-ext-diff", "--no-textconv", "--name-only", was, "HEAD"))[:30] if theirs else [], **({"not_pushed": mine} if mine else {}),
            **({"undo": back} if free and theirs else {})}


def _push_to(repo, cur):
    """(remote, the branch there, is it new there?) for a push of this branch: where it goes already, else a new one of the same name"""
    up = _run(["git", "-C", repo, "rev-parse", "--symbolic-full-name", "@{upstream}"], what="git")
    conf = lambda k: _run(["git", "-C", repo, "config", "--get", k], what="git")[1].strip()
    remotes = _git(repo, "remote").split()
    if not remotes:
        raise K.AppError(f"{_called_as(repo)} has no remote to push to", hint="they make one first (Source Control: Publish Branch)")
    chosen = conf(f"branch.{cur}.pushRemote") or conf("remote.pushDefault")
    has = conf(f"branch.{cur}.remote") if not up[0] else ""
    if has in remotes and chosen in ("", has):
        there = up[1].strip()[len(f"refs/remotes/{has}/"):]
        if there != cur and conf("push.default") not in ("upstream", "tracking"):
            raise K.AppError(f"{cur} follows a branch with another name ({has}/{there}): it is not clear which they mean", hint="they push it once themselves")
        return has, there, False
    to = chosen or ("origin" if "origin" in remotes else remotes[0] if len(remotes) == 1 else "")
    if to not in remotes:
        raise K.AppError("which remote? there are " + ", ".join(remotes), hint="they push it once themselves")
    return to, cur, bool(_run(["git", "-C", repo, "rev-parse", "--verify", "-q", f"refs/remotes/{to}/{cur}"], what="git")[0])


def _address(repo, remote, push=True):
    """where a push to this remote really goes (it can be another place than where it is got from)"""
    return ", ".join(_lines(_git(repo, "remote", "get-url", *(["--push"] if push else []), "--all", remote)))


@cmd("git-push", "push the current branch, a new one too (it then follows the one there): asks them first", args=[REPO, CONF], timeout=130)
def git_push(a):
    w = _yes(a, "git-push")
    if not w:
        repo = _repo(a)
        cur = _git(repo, "branch", "--show-current").strip()
        if not cur:
            raise K.AppError("no branch is checked out: nothing to push", hint="`git-new-branch` keeps the commits made here")
        to, there, new = _push_to(repo, cur)
        n = None if new else int(_git(repo, "rev-list", "--count", f"refs/remotes/{to}/{there}..HEAD"))
        if n == 0:
            return {"project": _called_as(repo), "pushed": None, "note": f"{to} has all of {cur} already", "nothing_changed_yet": True}
        at = _address(repo, to)
        odd = to != "origin" or at != _address(repo, to, False)
        return _ask("git-push", {"repo": repo, "branch": cur, "remote": to, "address": at, "there": there, "head": _git(repo, "rev-parse", "HEAD").strip()},
                    f"Push {cur} of {_called_as(repo)} to {f'{to}, which is {_mask(at)}' if odd else 'its remote'}?" + (f" (a new branch on {to})" if new else f" ({n} commit{'s' if n > 1 else ''})"))
    r = w["repo"]
    if _git(r, "branch", "--show-current").strip() != w["branch"] or _git(r, "rev-parse", "HEAD").strip() != w["head"]:
        raise K.AppError(f"the branch is no longer {w['branch']} as it was: nothing pushed", hint="ask again")
    if _address(r, w["remote"]) != w["address"]:
        raise K.AppError(f"{w['remote']} is at another address now than when they were asked: nothing pushed", hint="ask again")
    follows = not _run(["git", "-C", r, "rev-parse", "-q", "--verify", "@{upstream}"], what="git")[0]
    _git(r, "push", "--no-follow-tags", *([] if follows else ["-u"]), w["remote"], f"refs/heads/{w['branch']}:refs/heads/{w['there']}", timeout=120)
    gate.done(w)
    rc, there, _ = _run(["git", "-C", r, "rev-parse", "--verify", "-q", f"refs/remotes/{w['remote']}/{w['there']}"], what="git")
    return {"project": _called_as(r), "pushed": w["branch"], "to": f"{w['remote']}/{w['there']}", "checked": there.strip() == w["head"]}


@cmd("git-fetch", "look what is new on the remote, without changing the branch or the files (`git-pull` brings it in)", args=[REPO, CONF], timeout=130)
def git_fetch(a):
    w = _yes(a, "git-fetch")
    if not w:
        repo = _repo(a)
        if not _git(repo, "remote").split():
            raise K.AppError(f"{_called_as(repo)} has no remote", hint="nothing to look at")
        w = {"repo": repo}
        if _runs_own(repo, online=True):
            return _ask("git-fetch", w, f"Look what is new on the remote of {_called_as(repo)}? (this repository then runs a program of its own)")
    r = w["repo"]
    refs = lambda: dict(l.split(" ", 1) for l in _lines(_git(r, "for-each-ref", "--format=%(refname:lstrip=2) %(objectname)", "refs/remotes")) if "/HEAD " not in l)
    was = refs()
    _git(r, "fetch", "--no-recurse-submodules", timeout=110)
    if a.confirm:
        gate.done(w)
    now_ = refs()
    rc, n, _ = _run(["git", "-C", r, "rev-list", "--left-right", "--count", "HEAD...@{upstream}"], what="git")
    mine, theirs = map(int, n.split()) if not rc else (None, None)
    return {"project": _called_as(r), "branch": _git(r, "branch", "--show-current").strip(), **({} if rc else {"to_pull": theirs, "not_pushed": mine}),
            "new_branches": [b for b in now_ if b not in was][:30], "moved": [b for b in now_ if b in was and was[b] != now_[b]][:30], "nothing_changed_yet": True}


# ---------------------------------------------------------------- git: taking back, and putting aside
def _busy(repo):
    """stops in the middle of a merge and the like: its files and what git remembers of it are not ordinary changes"""
    for name, what in (("MERGE_HEAD", "a merge"), ("rebase-merge", "a rebase"), ("rebase-apply", "a rebase"), ("CHERRY_PICK_HEAD", "a cherry-pick"), ("REVERT_HEAD", "a revert")):
        if os.path.exists(os.path.join(repo, _git(repo, "rev-parse", "--git-path", name).strip())):
            raise K.AppError(f"{what} is not finished in {_called_as(repo)}: nothing done", hint="they finish or stop it first, in VS Code")


def _in_the_way(top, *spec):
    """stops where a file now stands in the place of a folder git keeps, or a folder in the place of a file: git makes room by
    deleting what is there, and what it ignores or does not know yet is then nowhere"""
    for e in _entries(top, *spec, opt=("--no-renames",)):
        if "D" not in e["status"]:
            continue
        parts = e["file"].split("/")
        for i in range(1, len(parts) + 1):
            p = os.path.join(top, *parts[:i])
            if os.path.lexists(p) and (os.path.isdir(p) and not os.path.islink(p) and not os.path.isjunction(p)) == (i == len(parts)):
                raise K.AppError(f"{'/'.join(parts[:i])} is a {'folder' if i == len(parts) else 'file'} now, where git has {'a file' if i == len(parts) else 'a folder'} of that name: it would be lost, so nothing was done",
                                 hint="it is given another name or place first", seen=[p])


def _own_project(top, name):
    """is it a project of its own that lies inside this one (a repository, a work copy, a submodule), or a file in one?"""
    parts = name.rstrip("/").split("/")
    return name.endswith("/") or any(os.path.lexists(os.path.join(top, *parts[:i], ".git")) for i in range(1, len(parts) + 1))


def _hashes(top, names, *how):
    """{name: what git would call the file as it is on disk now}"""
    out = {}
    names = [n for n in names if os.path.isfile(os.path.join(top, n))]
    for i in range(0, len(names), 100):
        out.update(zip(names[i:i + 100], _lines(_git(top, "hash-object", *how, "--", *names[i:i + 100], timeout=100))))
    return out


def _differs(top, want):
    """of {name: git's own name for a content}, the files that are not that on disk"""
    now_ = _hashes(top, want)
    odd = [n for n in want if now_.get(n) != want[n]]
    raw = _hashes(top, odd, "--no-filters")                                # (line ends git keeps as they are, or turns: either is the same text)
    return [n for n in odd if raw.get(n) != want[n]]


def _tree(top, commit):
    """{name: git's name for its content} of a commit"""
    return {l.split("\t", 1)[1]: l.split("\t")[0].split(" ")[2] for l in _git(top, "ls-tree", "-r", "-z", commit).split("\0") if l}


def _only_plain(top, names, every=False):
    """git-stash and git-discard are for the plain case: stops at what git would lose, or write somewhere else, without a word.
    `names`: the files it touches; `every`: git touches each file it keeps"""
    names = set(names)
    entries = _entries(top, opt=("--no-renames",))
    if x := next((e["file"] for e in entries if e["status"][1] == "A"), None):
        raise K.AppError(f"{x} is only announced to git (git add -N), and git keeps no copy of anything while that is so: nothing done", hint="`git-stage` or `git-unstage` that file first")
    gone, come = ({e["file"].lower(): e["file"] for e in entries if pick(e["status"])} for pick in (lambda s: "D" in s, lambda s: "A" in s or "?" in s))
    if x := next((n for n in gone if n in come and gone[n] != come[n] and (every or {gone[n], come[n]} & names)), None):
        raise K.AppError(f"{gone[x]} was only given other capitals ({come[x]}), and to Windows the two are one file: nothing done", hint="they commit that new name first, or do it in VS Code")
    seen = set()
    for n in sorted(names):
        parts = n.rstrip("/").split("/")
        for i in range(1, len(parts)):
            if (up := "/".join(parts[:i])) in seen:
                continue
            seen.add(up)
            p = os.path.join(top, *parts[:i])
            if os.path.islink(p) or os.path.isjunction(p):
                raise K.AppError(f"{'/'.join(parts[:i])} is a link to {os.path.realpath(p)}: what is in it is not only this project's, so nothing was done", hint="they do it there, or name other files", seen=[os.path.realpath(p)])
    # (files git was told not to look at: small letter = assume-unchanged, S = skip-worktree. It says nothing of changes in them, and writes over them)
    marks = {l[2:]: l[0] for l in _git(top, "ls-files", "-v", "-z").split("\0") if l and (l[0].islower() or l[0] == "S")}
    marks = [n for n, m in marks.items() if n in names or every and m != "S"]
    if marks:
        kept = {l.split("\t", 1)[1]: l.split(" ")[1] for l in _git(top, "ls-files", "-s", "-z").split("\0") if l}
        if x := next(iter(_differs(top, {n: kept[n] for n in marks if n in kept})), None):
            raise K.AppError(f"git was told not to look at {x} (assume-unchanged or skip-worktree), and it has changes that would be lost: nothing done", hint=f'they can take that off: git update-index --no-assume-unchanged --no-skip-worktree "{x}"')


def _has_commit(repo):
    return not _run(["git", "-C", repo, "rev-parse", "-q", "--verify", "HEAD"], what="git")[0]


BACK_IF = "only while those files are not changed since: it writes over them"


def _way_back(top, id_, names, new=()):
    """the command that writes these files as they are in this copy, and no others (`new`: those that were new files in a stash). Only the
    ones that are not so now; "" when all of them are"""
    out = []
    for part, some in (("", names), ("^3", new)):
        have = _tree(top, id_ + part) if some else {}
        some = _differs(top, {n: have[n] for n in some if n in have and not os.path.isdir(os.path.join(top, n))})
        if some:                                                           # (their names in a file: there can be thousands, and any sign can be in one)
            os.makedirs(os.path.join(K.P.STATE, "apps"), exist_ok=True)
            file = os.path.join(K.P.STATE, "apps", f"vscode-back-{id_[:12]}{part.strip('^')}.txt")
            with open(file, "w", encoding="utf-8", newline="") as f:
                f.write("\0".join(some))
            out.append(f'git --literal-pathspecs -C "{top}" restore "--source={id_}{part}" --worktree --overlay "--pathspec-from-file={file}" --pathspec-file-nul')
    return "; ".join(out)


def _there_again(top, last, work, names):
    """files they had deleted or given another name, that are on disk again"""
    return [n for n in names if n in last and n not in work and os.path.isfile(os.path.join(top, n))]


def _changes_print(top, spec):
    """what is changed in these files, as one sign: a yes is to that and no more"""
    import hashlib
    h = hashlib.sha256()
    for e in _entries(top, *spec, opt=("--no-renames",)):
        h.update(f"{e['status']} {e['file']}\0".encode())
        try:
            with open(os.path.join(top, e["file"]), "rb") as f:
                for part in iter(lambda: f.read(1 << 20), b""):
                    h.update(part)
        except OSError:
            pass
    return h.hexdigest()


@cmd("git-discard", "throw away their changes in these files, staged ones too: back to the last commit (new files go to the recycle bin). Always asks them first", args=[REPO, ("files", {"nargs": "*"}), CONF], timeout=130)
def git_discard(a):
    w = _yes(a, "git-discard")
    if not w:
        repo = _repo(a)
        if not a.files:
            raise K.AppError("git-discard of what?", hint="name the files; `.` is all of them")
        _busy(repo)
        top, names = _pick_files(repo, a.files, [e["file"] for e in _entries(repo, opt=("--no-renames",))])
        spec = _spec(_both(names, _entries(repo)))
        some = _entries(top, *spec, opt=("--no-renames",))
        # (with a file that was moved its old place belongs, also when they named the folder it is in now)
        files = {e["file"] for e in some}
        more = [e["was"] for e in _entries(top) if e.get("was") and e["file"] in files and e["was"] not in files]
        if more:
            spec += _spec(more)
            some = _entries(top, *spec, opt=("--no-renames",))
        alone = [e["file"] for e in some if _own_project(top, e["file"])]
        found = [e for e in some if e["file"] not in alone]
        if not found:
            raise K.AppError(f"{alone[0].rstrip('/')} is a project of its own inside this one: nothing thrown away" if alone else "nothing has changed there",
                             hint="open that project itself (--repo)" if alone else "`git-status` lists what has")
        if any("U" in e["status"] or e["status"] in ("AA", "DD") for e in found):
            raise K.AppError("a merge is not finished in these files: nothing done", hint="they settle it in VS Code")
        keep = any("?" not in e["status"] for e in found)
        if keep and not _has_commit(top):
            raise K.AppError("nothing was committed here yet, so there is nothing to go back to: nothing thrown away", hint="`git-unstage` takes a file out of what is staged")
        _only_plain(top, [e["file"] for e in found])
        _in_the_way(top, *spec)
        # (a file the last commit does not have: git's restore would delete it. One taken out of git and still there is both)
        new = list(dict.fromkeys(e["file"] for e in found if "?" in e["status"] or "A" in e["status"]))
        old = list(dict.fromkeys(e["file"] for e in found if not ("?" in e["status"] or "A" in e["status"])))
        there = [n for n in new if os.path.lexists(os.path.join(top, n))]
        only = [n for n in new if n not in there]
        stuck = next((x for n in there if (x := K.bin_refuses(os.path.join(top, n)))), None)
        if stuck:
            raise K.AppError(f"a new file there cannot go to the recycle bin: {stuck}", hint="nothing done; name the other files")
        name = lambda x: ", ".join(x[:4]) + (f" and {len(x) - 4} more" if len(x) > 4 else "")
        return _ask("git-discard", {"repo": top, "files": spec, "old": old, "new": new, "alone": alone, "keep": keep, "print": _changes_print(top, spec)},
                    f"In {_called_as(top)}: " + " and ".join([*([f"throw away the changes in {name(old)}"] if old else []), *([f"put the new {name(there)} in the recycle bin"] if there else []),
                                                             *([f"throw away what is staged of {name(only)}, which is not on disk any more"] if only else [])]) + "?"
                    + (f" ({name(alone)}: a project of its own, left alone)" if alone else ""))
    top = w["repo"]
    if _changes_print(top, w["files"]) != w["print"]:
        raise K.AppError("the files changed since they were asked: nothing thrown away", hint="ask again")
    _busy(top)
    _only_plain(top, [*w["old"], *w["new"]])
    _in_the_way(top, *w["files"])
    # (a copy git keeps for some weeks, in case the yes was a mistake; it is in no list. Without one nothing is thrown away)
    kept = _run(["git", "-c", "core.fsmonitor=false", "-C", top, "stash", "create"], timeout=100, what="git")[1].strip() if w["keep"] else ""
    if w["keep"] and not kept:
        raise K.AppError("git could not keep a copy of the changes first: nothing thrown away", hint="they do it in VS Code")
    copy = {}
    if kept:
        last, index, work = _tree(top, "HEAD"), _tree(top, kept + "^2"), _tree(top, kept)
        on = [n for n in w["old"] if os.path.isfile(os.path.join(top, n))]
        if bad := [n for n in on if n not in work] or _differs(top, {n: work[n] for n in on}):      # (said to be in the copy, so looked at before)
            raise K.AppError(f"the copy git made does not have {bad[0]} as it is now: nothing thrown away", hint="they do it in VS Code", seen=bad[:12])
        mine = [*dict.fromkeys(w["old"] + w["new"])]
        had = [n for n in mine if n in work and work[n] != last.get(n)]
        staged = [n for n in mine if n in index and index[n] not in (last.get(n), work.get(n))]
        copy = {"copy": kept, "in_copy": had[:40], **({"staged_copy": kept + "^2", "in_staged_copy": staged[:40]} if staged else {}),
                "note": "for some weeks git still has " + " and ".join([*([f'the files under in_copy: git restore "--source={kept[:10]}" -- <file>'] if had else []),
                                                                        *([f'what was staged of those under in_staged_copy: git restore "--source={kept[:10]}^2" -- <file>'] if staged else [])] or ["nothing more than the last commit has: only names went"]) + (f" ({BACK_IF})" if had or staged else "")}
    lit = lambda x: [f":(literal){n}" for n in x]
    there, old, binned, stopped = [p for n in w["new"] if os.path.lexists(p := os.path.join(top, n))], [], None, ""
    try:
        for i in range(0, len(w["new"]), 100):
            _git(top, "reset", "-q", "--", *lit(w["new"][i:i + 100]))
        if there:
            K.to_bin(there)
        binned = [p for p in there if not os.path.lexists(p)]
        old = [n for n in w["old"] if n not in w["new"] or not os.path.lexists(os.path.join(top, n))]      # (one that did not reach the bin is not written over)
        for i in range(0, len(old), 100):
            _git(top, "restore", "--source=HEAD", "--staged", "--worktree", "--", *lit(old[i:i + 100]), timeout=100)
    except Exception as e:                                                 # (half done, by a file that is held or a disk that is full: then they hear how far, and what brings it back)
        stopped = _mask(str(e))[:300]
    gate.done(w)
    left = [e["file"] for e in _entries(top, *w["files"], opt=("--no-renames",)) if e["file"] not in w["alone"]]
    tell = lambda x: [os.path.relpath(p, top).replace("\\", "/") for p in x][:40]
    back = _way_back(top, kept, had) if stopped and kept else ""
    again = _there_again(top, last, work, mine) if stopped and kept else []
    if stopped:
        _no_undo("throwing changes away", "it stopped half-way" + (f"; this brings back what is in git's copy, {BACK_IF}: {back}" if back else ""))
    return {"project": _called_as(top), **({"stopped": f"it stopped half-way: {stopped}"} if stopped else {}), "discarded": [n for n in old if n not in left][:40],
            "in_recycle_bin": tell(binned or []), **({"moved_but_not_seen_in_the_bin": tell(p for p in there if not os.path.lexists(p))} if binned is None else {}), "left": left[:40], "checked": not left and not stopped, **copy,
            **({"left_alone": w["alone"][:20]} if w["alone"] else {}), **({"bring_back": back, "bring_back_is_right": BACK_IF} if back else {}),
            **({"there_again": again[:40], "there_again_note": "they had deleted or moved these; bring_back does not take them away again"} if again else {})}


def _stashes(repo):
    return [dict(zip(("id", "made", "about"), l.split("\x1f"))) for l in _lines(_git(repo, "stash", "list", "--format=%H%x1f%cr%x1f%gs"))]


@cmd("git-stash", "put their changes aside so that the files are as last committed (push; --untracked: new files too), bring the last ones back (pop), or say what is put aside (list)",
     args=[("what", {"nargs": "?", "choices": ["push", "pop", "list"], "default": "push"}), ("--message", {"default": ""}), ("--untracked", {"action": "store_true"}), ("--id", {"help": "pop only this one (from list)"}), REPO, CONF], timeout=130)
def git_stash(a):
    w = _yes(a, "git-stash")
    if not w:
        repo = _repo(a)
        have, all_ = _stashes(repo), _entries(repo)
        if a.what == "list":
            return {"project": _called_as(repo), "count": len(have), "stashes": have[:20], "nothing_changed_yet": True}      # (a look: "undo that" goes past it)
        _busy(repo)
        if not _has_commit(repo):
            raise K.AppError("nothing was committed here yet, so there is nothing to go back to: nothing done")
        own = _runs_own(repo, "post-checkout")
        top = _top(repo)
        changed = [e for e in all_ if (a.untracked or e["status"] != "??") and not _own_project(top, e["file"])]
        w = {"repo": repo, "what": a.what}
        why = "this repository then runs a program of its own" if own else ""
        if a.what == "push":
            if not changed:
                raise K.AppError("nothing has changed: nothing to put aside", hint="what has changed is new files (--untracked takes them too) or a project of its own inside this one" if all_ else "")
            if any("U" in e["status"] for e in changed):
                raise K.AppError("a merge is not finished here: nothing put aside", hint="they settle it in VS Code")
            w.update(message=a.message, untracked=a.untracked)
        else:
            hit = [s for s in have if s["id"] == a.id] if a.id else have[:1]
            if not hit:
                raise K.AppError("nothing is put aside" if not have else "that one is not in the list any more", hint="`git-stash list`")
            w["id"], w["about"] = hit[0]["id"], hit[0]["about"]
            _room_for(top, w["id"])
            if [e for e in all_ if e["status"] != "??"]:
                why = why or "there are changes that are not committed: they come together"
            elif _git(repo, "rev-parse", "HEAD") != _git(repo, "rev-parse", w["id"] + "^1"):
                why = why or "the branch has moved on since: the changes may not fit"
        if why:
            return _ask("git-stash", w, (f"Put the changes in {_called_as(repo)} aside?" if a.what == "push" else f"Bring back what was put aside ({w['about']}) in {_called_as(repo)}?") + f" ({why})")
    r, top = w["repo"], _top(w["repo"])
    _busy(r)
    if w["what"] == "push":
        now_ = [e for e in _entries(r) if w["untracked"] or e["status"] != "??"]
        alone = [e for e in now_ if _own_project(top, e["file"])]
        if x := next((e["file"] for e in alone if e["status"][0] not in " ?" or e["status"] == "??" and not e["file"].endswith("/")), None):
            raise K.AppError(f"{x} belongs to a project of its own inside this one: nothing put aside", hint="`git-unstage` it if it is staged, or without --untracked")
        _only_plain(top, [n for e in now_ if e not in alone for n in (e["file"], e.get("was")) if n], every=True)
        _in_the_way(top)
        was, stopped = [s["id"] for s in _stashes(r)], ""
        try:
            _git(r, "stash", "push", "-q", *(["-u"] if w["untracked"] else []), *(["-m", w["message"]] if w["message"] else []), timeout=100)
        except K.AppError as e:
            stopped = str(e)
        new = next((s for s in _stashes(r) if s["id"] not in was), None)
        if stopped and not new:                                            # (git makes its copy before it touches a file)
            raise K.AppError(f"{stopped}. Nothing was put aside, the files are as they were")
        if a.confirm:
            gate.done(w)
        left = [e["file"] for e in _entries(r) if not _own_project(top, e["file"])]
        if stopped:
            last, work = _tree(top, new["id"] + "^1"), _tree(top, new["id"])
            fresh = list(_tree(top, new["id"] + "^3")) if _has_part(r, new["id"], 3) else []
            back = _way_back(top, new["id"], [n for n in work if work[n] != last.get(n)], fresh)
            again = _there_again(top, last, work, last)
            _no_undo("putting the changes aside", "it stopped half-way" + (f"; this brings them back, {BACK_IF}: {back}" if back else "; every file is still as it was"))
            return {"project": _called_as(r), "stopped": f"it stopped half-way: {stopped}", "put_aside": {**new, "name": "stash@{0}"}, "checked": False, "left": left[:40], **({"bring_back": back, "bring_back_is_right": BACK_IF} if back else {}),
                    **({"there_again": again[:40], "there_again_note": "they had deleted or moved these; bring_back does not take them away again"} if again else {}),
                    "note": "all of the changes are in what was put aside; the files under `left` are not taken back yet. " + (f"bring_back is right {BACK_IF}. After it" if back else "Nothing has to be brought back;") + " `git stash drop` clears the copy"}
        if new:
            _undo("putting the changes aside", ["git-stash", "pop", "--id", new["id"], "--repo", r], "The changes are back.") if not a.confirm else None
        return {"project": _called_as(r), "put_aside": new, "checked": bool(new), "left": left[:40], **({"note": "new files stay where they are without --untracked"} if left else {}),
                **({"left_alone": [e["file"] for e in alone][:20]} if alone else {})}
    at = next((i for i, s in enumerate(_stashes(r)) if s["id"] == w["id"]), None)
    if at is None:
        raise K.AppError("that one is not in the list any more: nothing brought back", hint="`git-stash list`")
    index, same = _room_for(top, w["id"])
    was = _entries(r)
    # (as they are in the stash already, from a time it stopped half-way: git would trip over them. Their text is in the stash; out of its way first)
    if same and (x := _not_as(top, same)):                                 # (saved in between: that text is only there)
        raise K.AppError(f"{x[0]} was changed just now: nothing brought back", hint="it is still put aside; ask again", seen=x[:12])
    known, off = set(_tracked(top)), []
    lost = lambda: [n for n in off if same[n] and not os.path.lexists(os.path.join(top, n))]
    taken = lambda x: f"{', '.join(x[:6])}{' and more' if len(x) > 6 else ''} were taken off the disk; their text is in the stash {w['id'][:10]}"
    again = "`git-stash pop` once more, when nothing holds the files, brings them back"
    try:
        for n in same:
            if n in known:
                continue
            p = os.path.join(top, n)
            try:
                os.remove(p)
            except PermissionError:                                        # (marked read-only)
                os.chmod(p, 0o666)
                os.remove(p)
            off.append(n)
        back = [n for n in same if n in known]
        for i in range(0, len(back), 100):
            off += [n for n in back[i:i + 100] if same[n]]
            _git(top, "restore", "--worktree", "--", *[f":(literal){n}" for n in back[i:i + 100]])
        rc, out, err = _run(["git", "-c", "core.fsmonitor=false", "-C", r, "stash", "pop", "-q", *(["--index"] if index else []), f"stash@{{{at}}}"], timeout=100, what="git")
    except (OSError, K.AppError) as e:
        gone = _not_as(top, {n: same[n] for n in off})
        raise K.AppError(f"it stopped half-way: {_mask(str(e))[:300]}" + (f". {taken(gone)}" if gone else ""), hint=again, seen=gone[:20])
    now_ = _entries(r)
    clash = [e["file"] for e in now_ if "U" in e["status"] or e["status"] == "AA"]
    kept = any(s["id"] == w["id"] for s in _stashes(r))
    gone = _not_as(top, {n: same[n] for n in off}) if rc and not clash else lost() if kept else []
    if rc and not clash:
        half = [e["file"] for e in now_ if e not in was]
        raise K.AppError(f"git did not bring it back: {_mask(err.strip())[:300]}" + (f". It stopped half-way: {', '.join(half[:6])} changed already" if half else "") + (f". {taken(gone)}" if gone else ""),
                         hint=again if gone else "it is still put aside, as " + w["id"][:10] if kept else "", seen=(gone or half)[:20])
    if a.confirm:
        gate.done(w)
    return {"project": _called_as(r), "back": w["about"], "checked": not clash and not kept, "files": [e["file"] for e in now_][:40],
            **({"note": "something was staged here already, so what was staged of it came back as not staged"} if index is False else {}),
            **({"clash": clash, "note": "these lines were changed in both: they choose in VS Code. It is still put aside too" + (f". {taken(gone)}: they settle the clash first, then `git restore \"--source={w['id'][:10]}^3\" -- <file>`" if gone else "")} if clash else {})}


def _not_as(top, want):
    """of {name: its content, or None for a file that is gone}, the ones that are not so on disk now"""
    return _differs(top, {n: h for n, h in want.items() if h}) + [n for n, h in want.items() if not h and os.path.lexists(os.path.join(top, n))]


def _has_part(repo, id_, n):
    return not _run(["git", "-C", repo, "rev-parse", "-q", "--verify", f"{id_}^{n}"], what="git")[0]


def _room_for(top, id_):
    """stops where what was put aside would write over something here. Else: may what was staged be staged again (True), is
    there nothing staged in it (None), or is it given up because something else is staged here now (False)? With it the files
    that are here already just as they were put aside, and are not staged"""
    names = lambda *x: {n for n in _git(top, "diff", "--no-ext-diff", "--no-textconv", "--name-only", "--no-renames", "-z", *x).split("\0") if n}
    staged, half = names(id_ + "^1", id_ + "^2"), names(id_ + "^2", id_)
    new = _tree(top, id_ + "^3") if _has_part(top, id_, 3) else {}
    all_, known = sorted(names(id_ + "^1", id_) | staged | set(new)), set(_tracked(top))
    _only_plain(top, all_)
    work, state = _tree(top, id_), {e["file"]: e["status"] for e in _entries(top, opt=("--no-renames",))}
    text = {n: (new if n in new else work).get(n) for n in all_ if state.get(n, "  ")[0] in " ?"}
    here = [n for n in text if text[n] and os.path.isfile(os.path.join(top, n)) and (n in state or n not in known)]
    same = set(here) - set(_differs(top, {n: text[n] for n in here})) | {n for n in text if not text[n] and state.get(n) == " D"}
    for n in all_:
        if n in same:
            continue
        parts = n.split("/")
        for i in range(1, len(parts) + 1):
            p = os.path.join(top, *parts[:i])
            if os.path.lexists(p) and (not os.path.isdir(p) if i < len(parts) else n in new or n not in known):
                there = "/".join(parts[:i])
                raise K.AppError(f"{there} is there already, and what was put aside would write over it: nothing brought back", hint="it is still put aside; the one that is there is given another name first", seen=[p])
    _in_the_way(top)
    if not any(e["status"][0] not in " ?!" for e in _entries(top)):
        return True if staged else None, {n: text[n] for n in sorted(same)}
    if x := sorted(staged & half):
        raise K.AppError(f"{x[0]} was put aside partly staged, and something else is staged here now: nothing brought back", hint="commit that or `git-unstage` it first; it is still put aside", seen=x[:12])
    return False if staged else None, {n: text[n] for n in sorted(same)}


@cmd("git-undo-commit", "take back the last commit, only while it is not pushed: its changes stay, staged. --back <hash> puts the commit back", args=[REPO, ("--back", {"help": "the hash this command gave"}), CONF])
def git_undo_commit(a):
    w = _yes(a, "git-undo-commit")
    if not w:
        repo = _repo(a)
        _busy(repo)
        cur = _git(repo, "branch", "--show-current").strip()
        if not cur:
            raise K.AppError("no branch is checked out: nothing done", hint="`git-switch` to one first")
        if _run(["git", "-C", repo, "rev-parse", "-q", "--verify", "HEAD"], what="git")[0]:
            raise K.AppError("nothing was committed here yet")
        head, *parents = _git(repo, "rev-list", "--parents", "-1", "HEAD").split()
        if a.back:
            rc, out, _ = _run(["git", "-C", repo, "rev-list", "--parents", "-1", "--end-of-options", a.back], what="git")
            to = out.split()
            if rc or to[1:] != [head]:
                raise K.AppError("that commit does not follow the one the branch is on: nothing done", hint="something was committed since")
            w = {"repo": repo, "from": head, "to": to[0]}
        else:
            if len(parents) != 1:
                raise K.AppError("the last commit is a merge: nothing done" if parents else "it is the only commit there is: nothing done", hint="they do it in VS Code")
            there = _git(repo, "branch", "-r", "--contains", "HEAD", "--format=%(refname:lstrip=2)").split()
            if there:
                raise K.AppError(f"the last commit is pushed already ({there[0]}): nothing done", hint="others may have it; a new commit that puts it right is the way")
            w = {"repo": repo, "from": head, "to": parents[0]}
        if _runs_own(repo):
            return _ask("git-undo-commit", w, f"{'Put the commit back' if a.back else 'Take back the last commit'} in {_called_as(repo)}? (this repository then runs a program of its own)")
    r = w["repo"]
    if _git(r, "rev-parse", "HEAD").strip() != w["from"]:
        raise K.AppError("the branch has moved since they were asked: nothing done", hint="ask again")
    about = _git(r, "log", "-1", "--format=%s", w["to"] if a.back else w["from"]).strip()
    _git(r, "reset", "--soft", w["to"])
    if a.confirm:
        gate.done(w)
    elif not a.back:
        _undo(f"taking back the commit {about}", ["git-undo-commit", "--back", w["from"], "--repo", r], "The commit is back.")
    return {**_status(r), **({"committed_again": about} if a.back else {"taken_back": about, "hash": w["from"]}), "checked": _git(r, "rev-parse", "HEAD").strip() == w["to"]}


def _not_of_secrets(fn):
    """the window's picture and its controls carry the text of the file that is showing"""
    @functools.wraps(fn)
    def run(a):
        if _secret(_parse_title(_title()).get("file")):
            raise K.AppError("the file showing may hold keys or passwords: it is not looked at", hint="show another file first")
        return fn(a)
    return run


for _n in ("tree", "controls", "shot"):
    cli.cmds[_n]["fn"] = _not_of_secrets(cli.cmds[_n]["fn"])


if __name__ == "__main__":
    cli.run()
