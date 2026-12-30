"""What a held step is: what it does and to what, read from the step itself and never from the model's description of it.
The person's yes is to that ("uninstall Kestrel", "delete that folder"), so the step may be written another way, tried
again or be followed by the rest of the same job, and nothing else goes on it (consent.given).

    of(whats, cmd, cwd)      [act] for a command the guard held; whats: the reasons its rules gave
    pressed(found, window)   [act] for presses on the screen (screenrisk._scan)
    mail(what, to, name)     [act] for a connector's tool
    said(line)               the act of one line of a job plan ("uninstall: Kestrel"), or None
    covers(asked, act)       is this act within what was asked?
    words(acts)              the question, in one short sentence

An act is {"kind", "target"}: target '' when it could not be read for certain; then only the very same step goes on the yes."""
import json
import os
import re
import shlex
import subprocess

KINDS = ("delete", "uninstall", "install", "send", "publish", "pay", "sell", "run", "out", "protect")
_DEL = re.compile(r"(?i)^(?:rm|del|erase|rmdir|rd|remove-item|ri|unlink)$")
_SOFT = re.compile(r"(?i)\b(winget|choco|scoop|pip|npm|pnpm|cargo|gem|pipx|conda)[\d.]*(?:\.exe|\.cmd)?\s+(?:-\S+\s+)*(install|i|uninstall|remove|upgrade)\b(.*)")
_SEP = re.compile(r"(&&|\|\||[;\n|])")


def once(act):
    """One yes, one of these: a second message, payment or press on the screen is another one."""
    return bool(act.get("once")) or act["kind"] in ("pay", "sell", "send") or str(act.get("target") or "").startswith("screen:")


_QUIET = re.compile(r"\s*(?:\b[12]|&)?>\s*(?:&\s*[12]\b|(?:/dev/null|\$null|nul)(?![\w./]))")
_LOOKS = re.compile(r"(?i)^(?:(?:echo|ls|dir|tail|head|cat|wc|sleep|test-path|get-childitem|out-null|out-string|select-object|write-output|write-host|start-sleep|true)\b|[\w.-]+\s+--version$)")


def _parts(cmd):
    """[(one command, what stood before it, what stands after it)], without what only looks or keeps quiet: a line is
    commonly written with "&& echo done" or "| tail -3" behind it."""
    bits = _SEP.split(_QUIET.sub("", cmd))
    all_ = [(p.strip(), b, a) for p, b, a in zip(bits[::2], [""] + bits[1::2], bits[1::2] + [""])]
    return [x for x in all_ if x[0] and not (_LOOKS.match(x[0]) and not re.search(r"[$`<>(){}]", x[0]))]


def _places(cmd):
    """the folders a line commonly names by a variable, written out; not where it gives them another value"""
    for name in ("APPDATA", "LOCALAPPDATA", "ProgramFiles", "ProgramData", "USERPROFILE", "HOME"):
        value = os.environ.get(name) or (os.path.expanduser("~") if name == "HOME" else "")
        if value and not re.search(rf"(?i)\b{name}\s*=", cmd):
            var = r"\$(?:env:)?HOME" if name == "HOME" else rf"\$(?:env:{name}|\{{env:{name}\}})"
            cmd = re.sub(rf"(?i){var}([\\/])", lambda m: value.replace("\\", "/").replace("/", m[1]) + m[1], cmd)
    return cmd


def _path(p, cwd):
    p = os.path.expandvars(os.path.expanduser(p))
    p = re.sub(r"^/([a-z])/", r"\1:/", p)
    if not re.match(r"[A-Za-z]:[\\/]|[\\/]{2}", p):
        p = os.path.join(cwd or os.getcwd(), p)
    return re.sub(r"/+", "/", os.path.normpath(p).replace("\\", "/")).rstrip("/").lower()


def _split(part):
    """The words of one command, or None where a shell would make something else of them than what stands there."""
    if re.search(r"[$`*?%{}<>()]", re.sub(r"\"[^\"$`]*\"|'[^']*'", lambda m: re.sub(r"[()]", "", m[0]), part)):          # (a bracket in a quoted name is only that)
        return None
    try:
        lex = shlex.shlex(part, posix=True)
        lex.whitespace_split, lex.escape, lex.commenters = True, "", ""
        return list(lex)
    except ValueError:
        return None


def _deletes(cmd, cwd):
    """The paths a command line deletes, or [] when any of it could not be read for certain: a line that does anything else
    besides is not read (what deletes there too, by another word, would go unnamed)."""
    out = []
    for part, before, then in _parts(re.sub(r"(?i)\s-(?:ErrorAction|WarningAction|EA|WA)\s+[\"']?\w+[\"']?", "", _places(cmd))):
        toks = _split(part)
        if toks is None or any("/" in t and "\\" in t for t in toks):          # (a backslash is a folder to one shell and nothing to the other)
            return []
        if not toks:
            continue
        if toks[0].lower() in ("cd", "pushd", "set-location"):
            if len(toks) != 2 or then != "&&":                                 # (after ";" the rest runs where it stands when there is no such folder)
                return []
            cwd = _path(toks[1], cwd)
        elif _DEL.match(toks[0]):
            switch = r"/[sqfapSQFAP]" if re.fullmatch(r"(?i)del|erase|rd|rmdir", toks[0]) else r"(?!)"
            if before == "|" or any(t.startswith("-") and re.search(r"[:=]", t) for t in toks[1:]):          # (what is handed to it is not named here)
                return []
            got = [t for t in toks[1:] if not t.startswith("-") and not re.fullmatch(switch, t)]
            if not got:
                return []
            out += [_path(t, cwd) for g in got for t in g.split(",") if t.strip()]
        else:
            return []
    return out


_GITS = re.compile(r"\bgit\b(?:\s+-[cC]\s+(?:\"[^\"]*\"|'[^']*'|\S+)|\s+--[\w-]+(?:=\S+)?)*\s+(push|reset|clean|checkout|restore|stash)\b([^|;&\n]*)")
# what points git at another folder or another address than the one its folder says
_ELSEWHERE = re.compile(r"\s-c\s|--git-dir|--work-tree|\bGIT_|\bremote\s+(?:add|set-url|rename)|\bgit\b[^|;&\n]*\sconfig\b|\s-C\s[^|;&\n]*?\s-C\s|\b(?:env|foreach|submodule|worktree|eval|xargs)\b")
_SAID = re.compile(r"(\s(?:-\w*m|--message)[\s=]+)(?:\"[^\"$`]*\"|'[^']*')")          # (a commit's message says nothing about where it goes)
_MOVES = re.compile(r"(?i)(?<![\w./\\-])(?:cd|pushd|popd|chdir|sl|set-location|push-location)(?![\w./\\-])")


def _remote(path):
    """where a push from this folder goes: (the host, all its addresses as one short word), so that a yes to one place is none to another"""
    try:
        r = subprocess.run(["git", "-C", path, "config", "--get-regexp", r"^(remote\..*\.(url|pushurl)|remote\.pushdefault|branch\..*\.(push)?remote|url\..*)$"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=5, env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        lines = sorted(x for x in r.stdout.splitlines() if not re.match(r"branch\..* origin$", x))
    except (OSError, subprocess.SubprocessError):
        lines = []
    if not lines:
        return {}
    import hashlib
    url = next((x.split(" ", 1)[1] for x in lines if re.match(r"remote\.origin\.(?:push)?url ", x)), lines[0].split(" ", 1)[-1])
    host = re.search(r"(?:://|^)(?:[^/@\s]*@)?([\w.-]+\.[a-z]{2,})(?=[:/])", url)
    return {"host": host[1].lower() if host else "another place", "to": hashlib.sha256("\n".join(lines).encode()).hexdigest()[:16]}


def _git(cmd, cwd):
    """The act of a git command that publishes or throws work away; its folder, and whatever else it was given."""
    cmd = _SAID.sub(r"\1x", _QUIET.sub("", cmd))
    all_ = list(_GITS.finditer(cmd))
    push = any(m[1] == "push" for m in all_)
    unread = {"kind": "publish" if push else "delete", "target": "", "what": "push work of yours to somewhere I can't name" if push else "throw away work with git"}
    if len(all_) != 1 or _ELSEWHERE.search(cmd):
        return unread
    m = all_[0]
    at = re.search(r"\s-C\s+(?:\"([^\"]*)\"|'([^']*)'|(\S+))", m[0])
    cds = re.findall(r"(?i)(?:^|[;&|\n])\s*(?:cd|pushd|Set-Location|sl|chdir)\s+(?:/d\s+|-(?:Literal)?Path\s+)?(?:\"([^\"]*)\"|'([^']*)'|([^\s;&|]+))", cmd)
    if len(cds) != len(_MOVES.findall(cmd)):                                    # (it goes somewhere in a way that is not read here)
        return unread
    where = next(filter(None, at.groups())) if at else "".join(cds[0]) if len(cds) == 1 else "." if not cds else ""
    if not where or re.search(r"[$`%*]", where + m[2]) or re.match(r"-|/[a-zA-Z]$", where):
        return unread
    path = _path(where, cwd)
    if push:
        rest = " ".join(w for w in m[2].split() if w not in ("origin", "-u", "--set-upstream", "main", "master", "HEAD"))
        return {"kind": "publish", "target": f"git:{path}" + (f" with {rest}" if rest else ""), **_remote(path)}
    return {"kind": "delete", "target": f"git:{path} with {m[1]} {m[2].strip()}".rstrip()}


_SHOPS = ("winget", "choco", "scoop", "exe")
_PLAIN = re.compile(r"(?i)-(?:e|h|g|y|q|U|D)|--(?:exact|id|name|silent|accept-\S+|source|global|upgrade|user|quiet|yes|scope|force|disable-interactivity|purge|save-dev|no-cache-dir|no-input|no-audit|no-fund)")
_ROOTS = re.compile(r"^[a-z]:/(?:program files(?: \(x86\))?|programdata|users/[^/]+/appdata/(?:local|locallow|roaming)|(?:[a-z]+ )?games|xboxgames|(?:[^/]+/)*steamapps/common)/")


def _software(part):
    """[act] of one command that installs or removes programs, [None] when it could not be read for certain"""
    part = re.sub(r"(?i)^\s*start-process\s+(?:-filepath\s+)?(\"[^\"$`%]+\"|[^\s\"$`%]+)((?:\s+(?:-argumentlist\s+[\"']?(?:/\w+[\"', ]*)+|-wait|-passthru|-nonewwindow|-verb\s+runas))*)\s*$", r"\1", part)
    m = re.fullmatch(r"\s*(?:&\s*)?(?:\"([^\"$`%]+)\"|([^\s\"$`%]+))((?:\s+[/-]\w+)*)\s*", part)
    exe = m and _path(m[1] or m[2], "")
    if exe and re.search(r"/unins[^/]*\.exe$", exe) and _ROOTS.match(exe) and len(_ROOTS.sub("", exe).split("/")) > 1:
        return [{"kind": "uninstall", "target": "exe:" + exe.split("/")[-2]}]                 # (a program's own uninstaller, where programs live)
    m = _SOFT.search(part)
    if not m or not re.fullmatch(r"(?i)(?:(?:python[\d.]*|py)(?:\.exe)?\s+-m)?", part[:m.start()].strip()):
        return [None]
    words, tool = _split(re.sub(r"\s--version[\s=]+[\w.]+", " ", m[3])) or [], m[1].lower()
    names = [n for n in words if not n.startswith("-") and n.lower() not in ("winget", "msstore", "user", "machine")]
    # an option that is not known (another index, a list in a file), an address or a folder in place of a name: only that very step
    if not names or any(n.startswith("-") and not _PLAIN.fullmatch(n) for n in words) or not all(re.fullmatch(r"(?:@[\w.-]+/)?\w[\w.+-]*(?:(?:==|@)[\w.]+)?" + (r"(?: [\w.+-]+)*" if tool in _SHOPS else ""), n) for n in names):
        return [None]
    return [{"kind": "install" if m[2].lower() in ("install", "i", "upgrade") else "uninstall", "target": f"{tool}:{n.lower()}"} for n in names]


def of(whats, cmd, cwd=""):
    acts = []
    for what in dict.fromkeys(whats):
        if what in ("delete files", "delete files outside Assistant's own folders", "delete a whole folder"):
            got = _deletes(cmd, cwd) if what == "delete files" else []
            acts += [{"kind": "delete", "target": t} for t in got] or [{"kind": "delete", "target": ""}]
        elif what == "change or publish git history":
            acts.append(_git(cmd, cwd))
        elif what == "install or remove software":
            got = [a for part, _, _ in _parts(cmd) if not re.match(r"(?:cd|pushd)\s", part) for a in _software(part)]
            acts += got if got and None not in got else [{"kind": "uninstall" if re.search(r"(?i)uninst|remove|unins\w*\.exe", cmd) else "install", "target": ""}]
        elif "publish" in what:
            m = re.fullmatch(r"\s*((?:gh|npm|docker|twine|vsce|cargo|vercel|netlify|firebase|wrangler)\b[^|;&\n$`]{1,300})\s*", cmd)
            acts.append({"kind": "publish", "target": re.sub(r"\s+", " ", m[1]).strip().lower() if m else "", "what": what})
        else:
            kind = ("run" if what.startswith("run ") else "protect" if "protection" in what else "out" if re.search(r"\bdata out\b|carry something out|serve their", what) else "delete" if re.search(r"delete|wipe", what) else "run")
            acts.append({"kind": kind, "target": "", "what": what})
    return acts


_PRESS = {"send": "send", "post": "publish", "publish": "publish", "commit or merge": "publish", "pay": "pay", "buy": "pay", "purchase": "pay", "order": "pay", "transfer": "pay", "donate": "pay",
          "book or bid": "pay", "sell": "sell", "install or uninstall": "install", "run something unknown": "run"}


def pressed(found, window=""):
    """`found` as screenrisk reads it: (step, 'press'|'enter', name, what it does)"""
    where = re.sub(r"\s+", " ", str(window or "")).strip().lower()
    return [{"kind": "send" if how == "enter" else _PRESS.get(what, "delete"), "target": f"screen:{'enter' if how == 'enter' else name.strip().lower()}" + (f" @ {where}" if where else "")} for _, how, name, what in found]


def mail(what, to, name="", tool=""):
    if what.startswith("buy"):
        return [{"kind": "pay", "target": ""}]
    if what.startswith("delete"):
        return [{"kind": "delete", "target": f"{tool}:{name}" if name else ""}]
    return [{"kind": "send", "target": a} for a in sorted(set(to))] or [{"kind": "send", "target": ""}]


_TO = ("to", "cc", "bcc", "recipient", "recipients", "attendees", "attendeeemails", "addedattendees", "addedattendeeemails", "emailaddress")
_WORDS = ("subject", "body", "text", "message", "html", "htmlbody", "summary", "title", "description", "location", "from", "calendarid")
_ADDRESS = r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"
ANSWERS = re.compile(r"(?:^|_)(?:reply|respond|rsvp)(?:_|$)")


def addresses(x):
    """every address a connector's call goes to, whole and lower-cased"""
    return [a.lower() for k, v in (x.items() if isinstance(x, dict) else ()) if str(k).lower() in _TO for a in re.findall(_ADDRESS, json.dumps(v, ensure_ascii=False))]


def recipients(x):
    """who it goes to, as the word of each address they would have to hear in a question: the name before the @, or for an
    address at a company the company ("service@acme.example.com": "acme")"""
    out = []
    for a in addresses(x):
        local, first = a.split("@")[0], a.split("@")[1].split(".")[0]
        out.append(first if first not in ("gmail", "googlemail", "outlook", "hotmail", "live", "yahoo", "icloud", "me", "proton", "protonmail", "gmx", "bluewin", "sapo") else local)
    return out


def carried(x):
    """the names of the files it takes along"""
    return [clean(os.path.basename(s.replace("\\", "/")), 30) for k, v in (x.items() if isinstance(x, dict) else ()) if v and re.search(r"(?i)attach|^(?:files?|file_?(?:path|name|url)s?)$", str(k))
            for s in (re.findall(r"\"([^\"]*\.\w{1,5})\"", json.dumps(v, ensure_ascii=False)) or ["something attached"])]


def _draft(name, x):
    return "draft" in name or any("draft" in str(k).lower() and v for k, v in x.items())


def hidden(name, x):
    """does it reach anybody it does not name plainly: the writer of the message it answers, whoever a draft is to, an address
    under another name, a receiver that is no address?"""
    x = x if isinstance(x, dict) else {}
    if ANSWERS.search(name) or _draft(name, x) or (name and not addresses(x)):
        return True
    if re.search(r"[\w.+-]+@[\w-]+\.\w", json.dumps({k: v for k, v in x.items() if str(k).lower() not in _TO + _WORDS}, ensure_ascii=False)):
        return True

    def each(v):
        if isinstance(v, dict):
            return [e for y in v.values() if "@" in str(y) for e in each(y)] or [str(v)]
        return [e for y in v for e in each(y)] if isinstance(v, list) else [e for e in re.split(r"[,;](?=(?:[^\"]*\"[^\"]*\")*[^\"]*$)", str(v)) if e.strip()] if v else []
    return any(not re.fullmatch(rf"\s*(?:(?:\"[^\"@]*\"|[^\"@<>]*)\s*<\s*{_ADDRESS}\s*>|{_ADDRESS})\s*", e) for k, v in x.items() if str(k).lower() in _TO for e in each(v))


def letter(name, x):
    """What a connector's call sends, and to whom, as the question says it: read from the call itself."""
    x = x if isinstance(x, dict) else {}
    to, title = list(dict.fromkeys(addresses(x))), clean(next((str(x.get(k)) for k in ("subject", "summary", "title") if x.get(k)), ""))
    whom = " and ".join(to[:3]) + (f" and {len(to) - 3} more" if len(to) > 3 else "")
    held = carried(x)
    files = f" with {_list(held)}" if held else ""
    if ANSWERS.search(name):
        return "Answer that" + files + (f", also to {whom}" if whom else "")
    if _draft(name, x):
        return "Send this draft"                                # (who it is to stands in the draft, and is not in the call)
    if "share" in name or "permission" in name:
        return "Make a file open to anyone with the link" if re.search(r"(?i)anyone|public", json.dumps(x)) else f"Share a file with {whom or 'somebody it does not name'}"
    return (("Invite " + (whom or "others") + " to " + (title or "this event")) if "event" in name else ("Forward " if "forward" in name else "Send ") + (title or "this") + files + (f" to {whom}" if whom else "")) \
        + (", and to others it does not name plainly" if to and hidden(name, x) else "")


def said(line, cwd=""):
    """"uninstall: Kestrel", "delete: D:/x", "send: robin@example.org", "pay: 20 CHF, lamps.example" """
    k, _, t = str(line or "").partition(":")
    k, t = k.strip().lower(), re.sub(r"\s+", " ", t).strip()
    if k not in ("delete", "uninstall", "install", "send", "publish", "pay") or len(t) < 2 or len(t) > 200:
        return None
    if k == "delete":
        if not re.match(r"[A-Za-z]:[\\/]|/[a-z]/|~[\\/]", t) or len(_path(t, cwd).split("/")) < 3:
            return None                                     # (a whole path, and never a drive or a folder at its top)
        t = _path(t, cwd)
    if k == "publish":
        if re.match(r"[A-Za-z]:[\\/]|/[a-z]/|~[\\/]", t):
            return {"kind": k, "target": "git:" + _path(t, cwd), "job": True, **_remote(_path(t, cwd))}
    if k in ("install", "uninstall"):
        t = re.sub(r"(?i)^(winget|choco|scoop|pip|npm|pnpm|cargo|gem|pipx|conda)[\d.]*[ :]+", r"\1:", t)          # ("install: pip kestrel")
    if k == "pay" and price(t) is None:
        return None
    return {"kind": k, "target": t.lower(), "job": True}


_PRICE = re.compile(r"(?i)(?:\b(chf|fr(?=[. ])|eur|usd|gbp|brl)\.?|([\u20ac$\u00a3]))\s?(\d[\d',. ]*)|(\d[\d',. ]*)\s?(?:(chf|eur|usd|gbp|brl)\b|([\u20ac$\u00a3]))")
_SIGN = {"\u20ac": "eur", "$": "usd", "\u00a3": "gbp"}


def prices(text):
    """[(amount, currency)] of every price in a text"""
    out, text = [], re.sub("[\u00a0\u202f\u2009]", " ", str(text or "")).replace("\u2019", "'")
    for m in _PRICE.finditer(text):
        n = re.sub(r"[' ]", "", m[3] or m[4]).strip(".,")
        n = re.sub(r"[.,](?=\d{3}(?:\D|$))", "", n).replace(",", ".")
        try:
            out.append((float(n), (m[1] or m[5] or _SIGN.get(m[2] or m[6]) or "").lower().replace("fr", "chf")))
        except ValueError:
            pass
    return out


def price(text):
    return next(iter(prices(text)), None)


_MENU = re.compile(r"^microsoft/windows/start menu/programs/")
_ANY_SHOP = {"store", "shop", "online", "www", "http", "https", "buy", "the", "and"}


def _names(t):
    return set(re.findall(r"[^\W_]+", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", t).lower())) - {"the", "a", "app", "game", "exe"}


def _program(t):
    """(the tool it comes from or '', its name): "winget:example.kestrel" """
    tool, sep, name = t.partition(":")
    return (tool, name) if sep and tool in ("winget", "choco", "scoop", "pip", "npm", "pnpm", "cargo", "gem", "pipx", "conda", "exe") else ("", t)


def _flat(name):
    return re.sub(r"[\W_]+", "", name)


def _known_as(name):
    """a program's name as one word, with and without its publisher ("example.kestrel": also "kestrel")"""
    return {_flat(name), _flat(name.partition(".")[2])} - {""}


def covers(asked, act):
    """Is this act within `asked`, one act of a question they said yes to? What cannot be read is within nothing."""
    a, t = asked.get("target") or "", act.get("target") or ""
    if not a or not t:
        return False
    if act["kind"] == "delete" and asked["kind"] == "uninstall":
        # what a removed program leaves behind: a folder or shortcut of that very name, where programs keep theirs
        return bool(_ROOTS.match(t)) and any(len(x) >= 3 and x in _known_as(_program(a)[1]) for x in (_flat(re.sub(r"\.(?:lnk|exe)$", "", p)) for p in _MENU.sub("", _ROOTS.sub("", t)).split("/")[:2]))
    if act["kind"] != asked["kind"]:
        return False
    if act["kind"] == "delete" and not a.startswith(("git:", "screen:")):
        return t == a or t.startswith(a + "/")
    if act["kind"] in ("install", "uninstall") and asked.get("job") and not a.startswith("screen:"):
        (tool, name), (from_, what) = _program(a), _program(t)
        return (tool == from_ or act["kind"] == "uninstall" or (not tool and from_ in _SHOPS)) and bool(_flat(name)) and _flat(name) in _known_as(what)
    if act["kind"] == "pay" and asked.get("job"):
        # the page is the shop's that was named; what it costs is looked at by the tool that presses (screenrisk.Grant)
        shop = _names(re.sub(r"(?<=\w)\.[a-z]{2,}\b", " ", _PRICE.sub(" ", a))) - _ANY_SHOP
        return " @ " in t and bool(shop) and shop <= _names(t.split(" @ ")[1])
    return t == a and act.get("to") == asked.get("to")


_NTH = {"first": 0, "second": 1, "third": 2, "fourth": 3, "last": -1}
_ONLY = {"only", "just", "solo", "s\u00f3", "nur", "seulement"}
_NOT = {"but", "not", "except", "without", "keep", "leave", "don't", "apart", "mas", "n\u00e3o", "menos", "mais", "pas", "sauf", "sans", "aber", "nicht", "au\u00dfer", "ohne", "pero", "no", "salvo"}
_AGREE = set("yes yeah yep ok okay sure please delete remove uninstall install send push publish and the a one ones it them that this for good now go ahead do sim oui ja s\u00ed si e et und y".split())


def chosen(words, acts):
    """Which of several acts a "yes, but ..." is to: {index}. A thing counts as wanted when it is named after "only", or with
    nothing said but a yes and names; whatever else is named was spoken of for a reason, and is left out ("yes, but the
    letters stay"). Unclear: none, and each is asked by itself."""
    own = [_names(_name(a)) for a in acts]
    own = [x - set().union(*(y for j, y in enumerate(own) if j != i)) for i, x in enumerate(own)]
    said = re.findall(r"[^\W_]+(?:'[a-z]+)?", str(words or "").lower())
    if set(said) & set(_NTH) and set(said) & {"two", "three", "four", "few", "couple"}:
        return set()

    def hit(ws):
        return {j for j, x in enumerate(own) if x & set(ws)} | {_NTH[w] % len(acts) for w in ws if w in _NTH and _NTH[w] < len(acts)}
    only = next((i for i, w in enumerate(said) if w in _ONLY), None)
    turn = next((i for i, w in enumerate(said) if w in _NOT), None)
    if only is not None and (turn is None or said[turn] in ("but", "mas", "mais", "aber", "pero") and turn < only):
        rest, before = said[only + 1:], set()
    elif turn is None:
        rest, before = said, set()
    else:
        before, out = hit(said[:turn]), hit(said[turn:])
        return (before or set(range(len(acts)))) - out if out else set()
    names = set().union(*own) | set(_NTH)
    return hit(rest) if all(w in names or w in _AGREE for w in rest) else set()


_VERB = {"delete": "Delete", "uninstall": "Uninstall", "install": "Install", "send": "Send it to", "publish": "Publish", "pay": "Pay", "sell": "Sell", "run": "Run something I can't vouch for", "out": "Send data out of this PC",
         "protect": "Switch off a protection of this PC"}


def _name(act, more=False):
    """more: with the folder it is in, where two things have the same name"""
    t = act.get("target") or ""
    if t.startswith("git:"):
        path, _, rest = t[4:].partition(" with ")
        return os.path.basename(path) + (f" with {rest}" if rest and (act["kind"] == "publish" or rest.startswith("-") or "://" in rest) else "")
    if t.startswith("screen:"):
        what, _, where = t[7:].partition(" @ ")
        return ("Enter" if what == "enter" else what.capitalize()) + (f" in {where[:40]}" if where else "")
    if act["kind"] == "delete":
        return (os.path.basename(t) or t) + (f" in {os.path.basename(os.path.dirname(t))}" if more else "")
    tool, name = _program(t) if act["kind"] in ("install", "uninstall") else ("", t)
    return name + (f" with {tool}" if tool and tool not in _SHOPS else "")


def clean(s, n=60):
    s = re.sub(r"[\[\]{}<>`\"\\]|[\x00-\x1f]", " ", str(s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " and so on"


MOST = 5            # so many are named one by one; more than that nobody can follow by ear


def _list(xs):
    xs = list(dict.fromkeys(xs))
    if len(xs) > MOST:
        return f"{len(xs)} things, listed on my screen,"
    return " and ".join([", ".join(xs[:-1]), xs[-1]] if len(xs) > 1 else xs)


_SOME = {"delete": "delete files", "install": "install software", "uninstall": "uninstall software", "send": "send this", "publish": "publish this online", "pay": "pay for this"}


def words(acts, whole=False):
    """The one question for all of it, and nothing it does left out. whole: a job, which one yes covers to its end."""
    out = []
    for kind in dict.fromkeys(a["kind"] for a in acts):
        of_ = [a for a in acts if a["kind"] == kind and a.get("target")]
        for press in (True, False):
            some = [a for a in of_ if a["target"].startswith("screen:") == press]
            for git in (True, False):
                part = [a for a in some if a["target"].startswith("git:") == git]
                if not part:
                    continue
                names = [clean(_name(a), 40) for a in part]
                if len(set(names)) < len({a["target"] for a in part}):
                    names = [clean(_name(a, more=True), 60) for a in part]
                if press:
                    out.append(f"press {_list(names)}")
                elif git and kind == "delete":
                    out.append(f"throw away the unsaved changes in {_list(names)}")
                elif git:
                    hosts = list(dict.fromkeys(a.get("host") or "github.com" for a in part))
                    out.append(f"push {_list(names)} to " + " and ".join("GitHub" if h == "github.com" else h for h in hosts))
                elif kind == "publish":
                    out.append("publish: " + _list(names))
                else:
                    out.append(f"{_VERB[kind][0].lower()}{_VERB[kind][1:]} {_list(names)}" + (" for good" if kind == "delete" else ""))
        for what in dict.fromkeys(a.get("what") or "" for a in acts if a["kind"] == kind and not a.get("target")):
            out.append((clean(what, 80) if what.startswith("run ") else "run a step that would " + clean(what, 80)) if what else
                       "delete other files too" if of_ and kind == "delete" else _SOME.get(kind, _VERB[kind].lower()))
    s = ", ".join(out[:-1]) + " and " + out[-1] if len(out) > 1 else (out or ["do this"])[0]
    return s[0].upper() + s[1:] + (", all of it" if whole and len(acts) > 1 else "") + "?"
