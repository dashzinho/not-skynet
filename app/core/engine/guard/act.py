"""What a held step is: what it does and to what, read from the step itself and never from the model's description of it.
The person's yes is to that ("uninstall Kestrel", "delete that folder"), so the step may be written another way, tried
again or be followed by the rest of the same job, and nothing else goes on it (consent.given).

    of(whats, cmd, cwd)      [act] for a command the guard held; whats: the reasons its rules gave
    pressed(found, window)   [act] for presses on the screen (screenrisk._scan)
    mail(what, to, name)     [act] for a connector's tool
    said(line)               the act of one line of a job plan ("uninstall: Kestrel"), or None
    covers(asked, act)       is this act within what was asked?
    words(acts)              the question, in one short sentence

An act is {"kind", "target"}: target '' when it could not be read for certain; then only the very same step goes on the yes.
"say", "does": words for the question, and nothing else looks at them."""
import json
import os
import re
import shlex
import subprocess

KINDS = ("delete", "uninstall", "install", "send", "publish", "pay", "sell", "run", "out", "protect")
_DEL = re.compile(r"(?i)^(?:rm|del|erase|rmdir|rd|remove-item|ri|unlink)$")
_SOFT = re.compile(r"(?i)\b(winget|choco|scoop|pip|npm|pnpm|cargo|gem|pipx|conda)[\d.]*(?:\.exe|\.cmd)?\s+(?:-\S+\s+)*(install|i|uninstall|remove|upgrade)\b(.*)")


def once(act):
    """One yes, one of these: a second message, payment or press on the screen is another one."""
    return bool(act.get("once")) or act["kind"] in ("pay", "sell", "send") or str(act.get("target") or "").startswith("screen:")


_QUIET = re.compile(r"\s*(?:\b[12]|&)?>\s*(?:&\s*[12]\b|(?:/dev/null|\$null|nul)(?![\w./]))")
_LOOKS = re.compile(r"(?i)^(?:(?:echo|ls|dir|tail|head|cat|wc|sleep|test-path|get-childitem|out-null|out-string|select-object|write-output|write-host|start-sleep|true)(?=\s|$)|[\w.-]+\s+--version$)")


def _parts(cmd):
    """The commands of a line, without what only looks or says something ("&& echo done", "| tail -3")."""
    return [p.strip() for p in re.split(r"&&|\|\||[;\n\r|&]", _QUIET.sub("", cmd)) if p.strip() and not (_LOOKS.match(p.strip()) and not re.search(r"[$`<>(){}]", p))]


def _places(cmd, ps):
    """the folders a line commonly names by a variable, written out as its shell does; not where the line gives them another value,
    nor in single quotes, nor one with a space in it outside quotes"""
    for name in ("HOME", *(("APPDATA", "LOCALAPPDATA", "ProgramFiles", "ProgramData", "USERPROFILE") if ps else ())):
        value = os.path.expanduser("~") if name == "HOME" and (ps or not os.environ.get(name)) else os.environ.get(name)
        if value and not re.search(rf"(?i)\b{name}\s*=", cmd):
            var = r"\$HOME" if name == "HOME" else rf"\$(?:env:{name}|\{{env:{name}\}})"
            put = lambda t: re.sub(var + r"([\\/])", lambda m: value.replace("\\", "/").replace("/", m[1]) + m[1], t, flags=re.I if ps else 0)
            cmd = re.sub(r"\"[^\"]*\"|'[^']*'|[^\"']+", lambda m: m[0] if m[0][0] == "'" or m[0][0] != '"' and re.search(r"[^\w:\\/.~-]", value) else put(m[0]), cmd)
    return cmd


def _path(p, cwd):
    p = os.path.expandvars(os.path.expanduser(p))
    p = re.sub(r"^/([A-Za-z])/", r"\1:/", p)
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


# The ordinary way to delete one thing in PowerShell, as a whole line and nothing else on it: its path, given first a name or
# not, and a look afterwards at whether it is gone. In this shell only (the other reads "$f=" otherwise), and with these
# names only: a shell has names of its own, and what they hold cannot be set.
_ONE = r"""(?:"[A-Za-z]:[\\/][^"$`%:*?\[\]\r\n\u2018-\u201f]+"|'[A-Za-z]:[\\/][^'$`%:*?\[\]\r\n\u2018-\u201f]+')"""
_SAYS = r"""\{\s*(?:Write-Output\s+)?(?:"[^"$`\r\n\u2018-\u201f]*"|'[^'\r\n\u2018-\u201f]*')\s*\}"""
_PLAIN_PS = re.compile(rf"""(?i)\s*(?:\$(?P<n>f|file|filepath|p|path|folder|dir|target|old|item)[ \t]*=[ \t]*(?P<v>{_ONE})[ \t]*(?:;|\r?\n)\s*)?
    (?:Remove-Item|rm|del|ri)(?:[ \t]+-(?:Force|Recurse|Confirm:\$false|(?:ErrorAction|EA)[ \t]+(?:Stop|SilentlyContinue)))*[ \t]+(?:-(?:Literal)?Path[ \t]+)?(?P<w>\$(?P=n)|{_ONE})
    (?:[ \t]+-(?:Force|Recurse|Confirm:\$false|(?:ErrorAction|EA)[ \t]+(?:Stop|SilentlyContinue)))*[ \t]*
    (?:(?:;|\r?\n)\s*(?:Test-Path(?:[ \t]+-(?:Literal)?Path)?[ \t]+(?P=w)|if\s*\(\s*Test-Path(?:[ \t]+-(?:Literal)?Path)?[ \t]+(?P=w)\s*\)\s*{_SAYS}(?:\s*else\s*{_SAYS})?)\s*;?)?\s*""", re.X)


# Any other line that deletes is read only when all of it is written plainly: words, quoted names, what joins one command to
# the next, and output thrown away. A mark that is not here (a variable, a bracket, an escape, a "#") may mean anything.
_MARKS = re.compile(r"""(?P<off>(?:\b[12]|&)?>[ \t]*(?:&[ \t]*[12]|(?:/dev/null|\$null|nul)))(?=[ \t\r\n;|&]|$)|(?P<join>&&|\|\||[;|&]|\r?\n|\r)|(?P<comma>,)
    |(?P<word>-Confirm:\$false|"[^"$`%\x00-\x1f\u2018-\u201f]*"|'[^'$%\x00-\x1f\u2018-\u201f]*'|(?!@)[\w./:~\\+@=*?-]+)(?=[ \t\r\n;|&,>]|$)""", re.X | re.I)
_FLAGS = re.compile(r"-[rRfivd]+|--(?:recursive|force|verbose|interactive)")
_PS_FLAGS = re.compile(r"(?i)-(?:force|recurse|verbose|confirm:\$false)")


def _pieces(cmd, ps):
    """[[what joins it to the one before, [(word, was it quoted)], what follows it]] of a plain line, None of any other"""
    out, at, words, before = [], 0, [], []
    while at <= len(cmd):
        gap = re.compile(r"[ \t]*").match(cmd, at)
        m = _MARKS.match(cmd, gap.end()) if gap.end() < len(cmd) else None
        if not m and gap.end() < len(cmd) or m and (m["join"] == "\r" and not ps or m["comma"] and (not ps or not words or words[-1][0] == ",")):
            return None
        if not m or m["join"]:
            if words and words[-1][0] == ",":              # (goes on in the next line)
                return None
            join = "\n" if m and m["join"].strip() == "" else m["join"] if m else ""
            if words:
                out.append(["".join(before), words, join])
                before = []
            elif join == "\n" and before and before[-1] in ("&&", "||", "|"):
                join = ""                                 # (a line that ends in one goes on in the next)
            before, words = [*before, join] if join else before, []
            if not m:
                return out
        elif m["comma"]:
            words.append((",", False))
        elif m["word"]:
            quoted = m["word"][0] in "\"'"
            # (a backslash is a folder to one shell; to the other it is nothing, or keeps the quote after it from ending the name)
            if not ps and "\\" in m["word"] and (not quoted or m["word"][0] == '"' and re.search(r"^.\\|\\.$", m["word"])):
                return None
            words.append((m["word"][1:-1] if quoted else m["word"], quoted))
        at = m.end()
    return None


def _odd(w):
    """Letters that Windows keeps apart and lower() does not (the Kelvin sign and a "k")."""
    return w.lower().upper() != w.upper() or "\u03a3" in w


def _given(words, ps):
    """The names a delete is given, or [] when one of its words is not plainly a name or a way of deleting"""
    names, literal, plain, i = [], False, False, 1
    cmd, seps = words[0][0].lower(), [f"{w},{q}" for w, q in words]
    while i < len(words):
        w, quoted = words[i]
        listed = words[i - 1][0] == "," and not words[i - 1][1]
        i += 1
        if w == "," and not quoted:
            continue
        if not plain and not quoted and not listed:
            if ps and re.fullmatch(r"(?i)-(?:errora|warninga)ction|-(?:ea|wa)", w):
                if i >= len(words) or not re.fullmatch(r"(?i)stop|silentlycontinue|continue|ignore", words[i][0]):
                    return []
                i += 1
                continue
            if ps and re.fullmatch(r"(?i)-(?:literal)?path", w):
                literal = "literal" in w.lower()
                continue
            if (_PS_FLAGS if ps else _FLAGS).fullmatch(w) or not ps and cmd in ("del", "erase", "rd", "rmdir") and re.fullmatch(r"/[sqfapSQFAP]", w):
                continue
            if w == "--" and not ps:
                plain = True
                continue
        if (not w.strip() or w[0] == "-" or re.search(r"[*?]", w) or re.search(r"[\[\]]", w) and ps and not literal or ":" in re.sub(r"^[A-Za-z]:(?=[\\/])", "", w)
                or ps and w[0] in "/\\" and w[1:2] not in ("/", "\\") or "/" in w and "\\" in w or not ps and not quoted and "=~" in w or _odd(w) or w[0] == "~" and (quoted or not re.match(r"~(?:$|[\\/])", w))
                # (to Git's shell "/d" is the whole drive, "/tmp" and "/usr" are folders of its own; "007, 1kb" are numbers to the other)
                or not ps and w[0] in "/\\" and not re.match(r"/[A-Za-z]/[^/]", w) or ps and not quoted and ",,False" in seps and re.match(r"[+.]?\d", w)
                or w[0] == "+" and not _DEL.match(cmd)
                # (".." after a link goes up from where the link leads, in Git's shell; past the top of a drive it is somewhere else too)
                or not ps and ".." in re.split(r"[\\/]+", w)):
            return []
        names.append(w)
    return names


def _deletes(cmd, cwd, ps=False):
    """The paths a command line deletes, or [] when any of it could not be read for certain: a line that does anything else
    besides is not read (what deletes there too, by another word, would go unnamed)."""
    m = _PLAIN_PS.fullmatch(cmd) if ps else None
    if m and bool(m["n"]) == m["w"].startswith("$") and not _odd(m["v"] or m["w"]):
        return [_path((m["v"] or m["w"])[1:-1], cwd)]
    out, went, moved = [], False, False
    if not ps and re.search(r"(?i)\bremove-item\b", cmd):          # (a name of PowerShell's, and this is the other shell)
        return []
    for before, words, then in _pieces(_places(cmd, ps), ps) or [("", [("?", True)], "")]:
        moved = moved and before == "&&"          # (else it runs also when the folder it goes to is not there, and then in this one)
        first = "" if words[0][1] else words[0][0].lower()
        if _LOOKS.match(first) or len(words) == 2 and words[1][0] == "--version" and not _DEL.match(first) and not re.match(r"cd|chdir|sl$|p(?:ush|op)d|\w+-location", first) and re.fullmatch(r"[\w.-]+", first):
            continue
        names = _given(words, ps)
        if not names or "|" in before or went and not moved:                    # (after "|" what it is given is not named here; after "||" it may not run)
            return []
        if first in ("cd", "pushd", "set-location") and len(words) == 2 and then == "&&":
            cwd, went, moved = _path(names[0], cwd) + "/", True, True
        elif _DEL.match(first):
            out += [_path(n, cwd) for n in names]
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
    unread = {"kind": "publish" if push else "delete", "target": "", "what": "push work" if push else "throw away work with git"}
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


# ---- the words for a step that names nothing of its own ----
# Read from the command for the QUESTION alone ("say"), never for what a yes covers ("target"). The command may be written to fool
# the ear: only a line that is read whole names anything, and a name only as plain words. Anything else gets the general words.
_TURNS = set("and or but not no yes nothing nobody never none only to from for of is if say ok okay all others please cancel just instead oui non sim nein ja".split())
_SHOWS = re.compile(r"(?i)\.(?:exe|msi|bat|cmd|ps1|sh|vbs|com|scr|jar|appx|msix|py|js)$")
_STARTS = {"start", "start-process", "cmd", "/c", "msiexec", "/i", "bash", "sh", "java"}
_LOCAL = re.compile(r"(?:127\.0\.0\.1|localhost)$")


def _plainly(name):
    """a file, program or package as it may be said, or '' where its name could be heard as something else"""
    name = re.split(r"[\\/]", str(name or ""))[-1]
    return name if len(name) <= 40 and name == clean(name) and re.fullmatch(r"\w[\w+-]*(?:[ .][\w+-]+){0,5}", name) and not set(re.findall(r"[^\W\d_]+", name.lower())) & _TURNS else ""


def _calm(s):
    """a button or a window as it stands on the screen, with nothing in it that ends a sentence"""
    return re.sub(r"\s+", " ", re.sub(r"[?!;:]|\.(?=\s|$)", " ", clean(s, 80))).strip()


def _all(names):
    """they as a list, '' when one cannot be said, two sound the same, or they are too many to follow"""
    said = [_plainly(n) for n in names]
    return _list(said) if said and all(said) and len(set(said)) == len(said) <= MOST else ""


def _line(cmd, ps):
    """the words of each command in a line that is plain from end to end, without what only looks or goes to a folder; [] of any other"""
    cmd = cmd if ps else re.sub(r"(?<=\s)@[\w./:~-]+(?=\s|$)", r"'\g<0>'", re.sub(r"(?<!\\)\\\r?\n", " ", cmd))       # (-d @a.json: a plain word in this shell)
    got = _pieces(_places(cmd, ps), ps) or []
    return [w for w in ([x for x, _ in words] for _, words, _ in got) if not _LOOKS.match(w[0]) and not _MOVES.fullmatch(w[0])]


_ASKED = {**dict.fromkeys("silent show-error location fail insecure include compressed get verbose fail-with-body remote-name quiet no-verbose no-check-certificate usebasicparsing".split(), ""),
          **dict.fromkeys("header user-agent output max-time connect-timeout retry request user write-out referer method outfile contenttype timeoutsec".split(), "skip"),
          **dict.fromkeys("data data-ascii data-binary json".split(), "data"), **dict.fromkeys("data-raw data-urlencode form-string cookie body post-data body-data".split(), "text"),
          **dict.fromkeys("upload-file infile post-file body-file".split(), "file"), "form": "form", "url": "url", "uri": "url"}
_SHORT = {**dict.fromkeys("XHAomweu", "skip"), "d": "data", "F": "form", "T": "file", "b": "text"}


def _goes(words):
    """([(host, path)] a curl, wget, web request or scp goes to, [the files it takes along, '' for anything else]); None when a word of it is not known"""
    tool, to, held, i = re.sub(r"\.exe$", "", re.split(r"[\\/]", words[0].lower())[-1]), [], [], 1
    web = tool in ("iwr", "irm", "invoke-webrequest", "invoke-restmethod")
    if tool in ("scp", "rsync"):
        rest = [w for w in words[1:] if not re.fullmatch(r"-[rqpCvaz]+", w)]
        m = re.fullmatch(r"(?:[\w.-]+@)?([\w.-]{2,40}):[^:]*", rest[-1]) if len(rest) > 1 else None
        return ([(m[1].lower(), "")], rest[:-1]) if m and not any(w[0] == "-" or ":" in re.sub(r"^[A-Za-z]:[\\/]", "", w) for w in rest[:-1]) else None
    if tool not in ("curl", "wget") and not web:
        return None
    while i < len(words):
        w, kind, value = words[i], "url", None
        i += 1
        if w.startswith("--") and not web:
            name, eq, value = w[2:].partition("=")
            kind, value = _ASKED.get(name), value if eq else None
        elif w.startswith("-") and web:
            kind = _ASKED.get(w[1:].lower())
        elif w.startswith("-"):
            m = re.fullmatch(r"-([sSLfkivgGNOJ]*)(?:([XHAomweudFTb])(.*))?", w, re.S) if tool == "curl" else re.fullmatch(r"-(nv|q)?(?:(O)(.*))?", w)
            kind, value = (_SHORT.get(m[2].replace("O", "o"), "skip") if m[2] else "") if m and len(w) > 1 else None, (m[3] or None) if m and m[2] else None
        else:
            value = w
        if kind is None:
            return None
        if kind and value is None:
            if i >= len(words):
                return None
            value, i = words[i], i + 1
        if kind == "url":
            m = re.fullmatch(r"(?:(?:https?|ftp)://)?((?:[a-z0-9-]+\.)*[a-z0-9-]+)(?::\d+)?((?:[/?#].*)?)", value, re.I | re.S)
            if not m or len(m[1]) > 40 or "xn--" in m[1].lower() or not ("://" in value or "." in m[1]):
                return None
            to.append((m[1].lower(), re.split(r"[?#]", m[2])[0]))
        elif kind in ("data", "form"):                        # (an "@" further on is only text: "lunch robin@example.org")
            m = re.match(r"@(.+)" if kind == "data" else r"[^=]*=[@<]([^;]+)", value, re.S)
            held.append(m[1] if m else "")
        elif kind in ("file", "text"):
            held.append(value if kind == "file" else "")
    return to, held


def _hosts(to):
    there = list(dict.fromkeys(h for h, _ in to if not _LOCAL.match(h)))
    return there[0] + (" and others" if len(there) > 1 else "") if there else ""


def _code(cmd):
    """the code of a command that is one interpreter and the code it is handed there, and nothing else"""
    import guard_code
    found = guard_code.bodies(cmd)
    if len(found) != 1 or found[0][0] not in ("inline", "heredoc") or re.search(r"[$`]|\b(?:exec|eval|getattr|setattr|globals|compile|__import__)\b", found[0][1]) or guard_code.RUNS_SHELL.search(found[0][1]):
        return ""
    rest = cmd.replace(found[0][1], "", 1)
    return found[0][1] if re.fullmatch(r"\s*" + guard_code.INTERP + r"(?:\s+-[\w:.-]*(?:\s+(?:utf8|bypass))?)*\s*(?:\"\"|''|<<-?\s*(['\"]?)(\w+)\1\s*\2)\s*", rest, re.I) else ""


_GONE = re.compile(r"(?:\bshutil\.rmtree|\bos\.(?:remove|unlink|rmdir|removedirs))\(\s*r?(['\"])([^'\"\n]+)\1\s*[,)]|\bPath\(\s*r?(['\"])([^'\"\n]+)\3\s*\)\.(?:unlink|rmdir)\(")
_POSTS = re.compile(r"\b(?:requests|httpx)\.(?:post|put|patch|delete)\(\s*(['\"])(https?://[^'\"\s]+)\1\s*[,)]")
_PROTECTS = [(r"firewall|NetFirewall|mpssvc", "the firewall"), (r"MpPreference|Defender|WinDefend|SecurityHealth|wscsvc|\bSense\b", "the virus scanner"), (r"Set-ExecutionPolicy", "the rule for which scripts may run"),
             (r"BitLocker|manage-bde", "the disk encryption"), (r"EnableLUA", "the question Windows asks before big changes"), (r"SmartScreen", "the warning about unknown programs"), (r"\bbcdedit\b", "the way it starts"),
             (r"ComputerRestore", "the restore points"), (r"WindowsOptionalFeature|Policies\\+Microsoft(?!\\+Windows Defender)", "a protection")]


def _protects(text):
    which = [name for rx, name in _PROTECTS if re.search(rf"(?i){rx}", text)]
    user = re.search(r"(?i)\bNew-LocalUser\b|\bnet\s+(?:user|localgroup)\b|\bAdd-LocalGroupMember\b", text)
    return " and ".join(([f"switch off or change {_list(which)} on this PC"] if which else []) + (["add a user account, or rights for one, to this PC"] if user else []))


def _wipes(words):
    tool, rest = re.sub(r"\.(?:exe|com)$", "", words[0].lower()), words[1:]
    drive = next((w for w in rest if re.fullmatch(r"[A-Za-z]:", w)), "") if tool == "format" else rest[1] if tool == "format-volume" and len(rest) > 1 and "," not in rest and rest[0].lower() == "-driveletter" else ""
    if re.fullmatch(r"[A-Za-z]:?", drive):
        return f"wipe drive {drive[0].upper()}"
    if tool == "clear-recyclebin":
        return "empty the recycle bin for good"
    if tool == "robocopy":
        return "make one folder a copy of another, and delete what else is in it"
    if tool == "vssadmin":
        return "delete the restore points of this PC"
    line = " ".join(f'"{w}"' if " " in w else w for w in rest)
    m = re.fullmatch({"truncate": r"(?:-s ?0|--size[= ]0) (.+)", "shred": r"(?:(?:-[uvzf]+|-n ?\d+) )*(.+)", "clear-content": r"(?i)(?:-(?:literal)?path )?(.+)"}.get(tool, r"(?!)"), line)
    names = m and _all([a or b for a, b in re.findall(r'"([^"]*)"|(\S+)', m[1])])
    return f"{'wipe' if tool == 'shred' else 'empty'} {names} for good" if names and " -" not in " " + m[1] else ""


_THINGS = {"pr": "pull request", "issue": "issue", "release": "release", "repo": "repository", "gist": "gist"}
_DOES = {"merge": "merge", "close": "close", "comment": "comment on", "review": "review", "edit": "change", "reopen": "reopen", "delete": "delete", "rename": "rename", "archive": "archive", "upload": "add files to"}


def _publishes(words):
    """a line of a tool that publishes; the tool is always named (asks.js looks for it)"""
    tool, words = words[0].lower(), words[1:]
    if tool != "gh":
        verb = next((w for w in words if w in ("publish", "unpublish", "push", "upload", "deploy")), "")
        rest = words[words.index(verb) + 1:] if verb else []
        name = _plainly(re.sub(r":[\w.-]+$", "", rest[0])) if len(rest) == 1 and tool != "vsce" else ""      # (there it is "minor", or a number)
        return f"{'unpublish' if verb == 'unpublish' else 'publish'} {name or 'something'} online with {tool}"
    words = words[2:] if words[:1] in (["-R"], ["--repo"]) else words
    thing, verb = _THINGS.get(words[0] if words else ""), words[1] if len(words) > 1 else ""
    does = ("open" if verb == "create" and thing in ("pull request", "issue") else "create" if verb == "create" else _DOES.get(verb)) if thing else ""
    if not does:
        return "publish or change something on GitHub"
    name = _plainly(words[2]) if len(words) > 2 and words[2][:1] != "-" and verb != "rename" else ""      # (that is the new name)
    does = "change who can see" if any(w.startswith("--visibility") for w in words) else does
    return f"publish on GitHub: {does} " + (f"{thing} {name}" if name.isdigit() else f"the {thing} {name}" if name else f"{'an' if thing[0] == 'i' else 'a'} {thing}") + (" for good" if verb == "delete" else "")


def _fetched(line, cmd):
    """a script or program that is fetched and run in one line"""
    import guard_more
    got = _goes(line[0]) if len(line) == 2 else None
    if not got or len(got[0]) != 1 or not _hosts(got[0]):
        return ""
    at, run = got[0][0][1], line[1]
    if re.fullmatch(r"(?i)(?:ba|da|z)?sh|python\d?|node|iex|invoke-expression", run[0]) and all(w in ("-", "-s", "-x", "-e") for w in run[1:]):
        name = _plainly(at) if _SHOWS.search(at) else ""
    else:
        name = _plainly(guard_more.fetched_and_run(cmd)) if not any(" " in w for w in run) else ""      # (sh -c "this; and that")
        if not name:
            return ""
    return f"run {name or 'something'}, just downloaded from {_hosts(got[0])}"


def _downloaded(line, cmd):
    """a program from the Downloads or a temporary folder"""
    words = line[0] if len(line) == 1 and ".." not in cmd else []
    progs = [i for i, w in enumerate(words) if _SHOWS.search(w)]
    name = _plainly(words[progs[0]]) if len(progs) == 1 and (not progs[0] or " " not in words[progs[0]]) and all(w.lower() in _STARTS or not w or re.fullmatch(r"-[\w-]+", w) for w in words[:progs[0]]) else ""
    return f"run {name} from " + ("your Downloads" if re.search(r"(?i)[\\/]Downloads(?![\w.-])", cmd) else "a temporary folder") if name else ""


def _address(cmd):
    """an address that carries something along"""
    import guard_trust as GT
    found = GT.URL.findall(cmd)
    # (a second address that is not written as one, or anything that leads elsewhere: not named)
    if any(rest[:1] not in ("", "/", "?", "#") for _, rest in found) or len(GT.NET.findall(cmd)) > len(found) or re.search(r"(?:^|\s)[\"']?(?:[$`]|(?:[\w-]+\.)+[a-z\d]{2,}(?=[\"'/:\s]|$))|\s(?:-x|-K|--(?:proxy|config|url|next|resolve|connect-to))\b", cmd):
        return ""
    there = [h.lower() for h, _ in found]
    return f"open {_hosts([(h, '') for h in there])} with something of yours in the address" if _hosts([(h, "") for h in there]) and all(re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z0-9-]+", h) and len(h) <= 40 and "xn--" not in h for h in there) else ""


def _shells(cmd):
    """what the shell commands written in some code do, each of them"""
    import guard_code
    out = []
    for _, code in guard_code.bodies(cmd):
        for m in guard_code.SHELL_IN_CODE.finditer(code):
            t = m[0].lower()
            out.append("wipe a disk" if re.search("format-volume|diskpart", t) else "push your work online" if re.search(r"git\s+push", t) else "throw away unsaved work" if "git" in t else "publish a package online" if "publish" in t
                       else "install or remove software" if re.search("winget|choco|install", t) else _protects(t) or "switch off a protection of this PC")
    return " and ".join(dict.fromkeys(out))


def _say(what, cmd, ps):
    """what a held step does, as the question says it, or '' for the general words (_ANY)"""
    if len(cmd) > 8000:                                        # (a hook that takes too long stops nothing)
        return ""
    try:
        line = _line(cmd, ps)
        if what.startswith("install something, wipe"):
            return _shells(cmd)
        if what == "send data out":
            got = [_goes(w) for w in line]
            if not got or None in got or not _hosts([t for to, _ in got for t in to]):
                return ""
            held = [_plainly(h) for _, hs in got for h in hs]
            name = next(filter(None, held), "")
            return f"send {name + (' and more' if len(held) > 1 else '') if name else 'something'} to {_hosts([t for to, _ in got for t in to])}"
        if what == "send data out of this PC":
            import guard_code
            code = _code(cmd)
            to = [_goes(["curl", m[1]]) for m in _POSTS.findall(code)]
            sure = to and None not in to and len(to) == len(guard_code.SEND.findall(code)) and not re.search(r"\bsocket\b|urllib|http\.client|\bprox|\bas\s+(?:requests|httpx)\b|\b(?:requests|httpx)\s*=", code)
            return f"send something to {_hosts([t for x, _ in to for t in x])}" if sure and _hosts([t for x, _ in to for t in x]) else ""
        if what.startswith("carry something out"):
            return _address(cmd)
        if what == "run code that was fetched or hidden, unseen":
            return _fetched(line, cmd)
        if what == "run a program that was downloaded":
            return _downloaded(line, cmd)
        if what == "switch off a protection":
            return _protects(cmd)
        if what.startswith("wipe") or what == "delete files" and len(line) == 1 and line[0][0].lower().startswith("clear-"):
            return _wipes(line[0]) if len(line) == 1 else ""
        if what.startswith("delete"):
            import guard_code
            code = _code(cmd)
            gone = [a or b for _, a, _, b in _GONE.findall(code)]
            if not gone and re.match(r"\s*Remove-Item\b", code, re.I):
                gone = _deletes(code, "", True)
            elif len(gone) != len(guard_code.DELETE.findall(code)):
                return ""
            return f"delete {_all(gone)} for good" if _all(gone) else ""
    except Exception:
        pass                                                  # (only the words: what is not read is asked about in general ones)
    return ""


_ANY = [("carry something out", "open a web address with something of yours in it"), ("data out", "send something from this PC to a place I can't name"), ("serve their", "let other devices on your network open your files"),
        ("run code", "run a script I can't read through"), ("run a program", "run a program that was downloaded"), ("install something, wipe", "install, wipe, publish or unprotect something"),
        ("publish or", "publish or change something online in your name"), ("protection", "switch off a protection of this PC"), ("wipe a disk", "wipe a disk of this PC"), ("wipe files", "wipe files for good"),
        ("push", "push your work to a place I can't name"), ("throw away", "throw away work in a project I can't name")]


def unread(what, window=""):
    """the act of something on the screen that could not be read for certain. what: as screenrisk.command_reason says it"""
    where, does = _calm(window)[:40].strip(), re.search(r"that would (.+)$", what)
    return {"kind": "run", "target": "", "what": what, "say": f"press something {f'in {where}' if where else 'on your screen'} that may {does[1]}" if does else f"type something and send it{f' in {where}' if where else ' from your screen'}"}


def of(whats, cmd, cwd="", ps=False):
    acts = []
    named = lambda what: {"say": s} if (s := _say(what, cmd, ps)) else {}
    for what in dict.fromkeys(whats):
        if what in ("delete files", "delete files outside Assistant's own folders", "delete a whole folder"):
            got = _deletes(cmd, cwd, ps) if what == "delete files" else []
            acts += [{"kind": "delete", "target": t} for t in got] or [{"kind": "delete", "target": "", **named(what)}]
        elif what == "change or publish git history":
            acts.append(_git(cmd, cwd))
        elif what == "install or remove software":
            got = [a for part in _parts(cmd) if not re.match(r"(?:cd|pushd)\s", part) for a in _software(part)]
            acts += got if got and None not in got else [{"kind": "uninstall" if re.search(r"(?i)uninst|remove|unins\w*\.exe", cmd) else "install", "target": ""}]
        elif "publish" in what:
            m = re.fullmatch(r"\s*((?:gh|npm|docker|twine|vsce|cargo|vercel|netlify|firebase|wrangler)\b[^|;&\n$`]{1,300})\s*", cmd)
            line = _pieces(m[1], ps) if m else None
            acts.append({"kind": "publish", "target": re.sub(r"\s+", " ", m[1]).strip().lower() if m else "", "what": what,
                         **({"say": _publishes([w for w, _ in line[0][1]] if line and len(line) == 1 else re.split(r"\s+", m[1].strip())[:1])} if m else named(what))})
        else:
            kind = ("run" if what.startswith("run ") else "protect" if "protection" in what else "out" if re.search(r"\bdata out\b|carry something out|serve their", what) else "delete" if re.search(r"delete|wipe", what) else "run")
            acts.append({"kind": kind, "target": "", "what": what, **named(what)})
    return acts


_PRESS = {"send": "send", "post": "publish", "publish": "publish", "commit or merge": "publish", "pay": "pay", "buy": "pay", "purchase": "pay", "order": "pay", "transfer": "pay", "donate": "pay",
          "book or bid": "pay", "sell": "sell", "install or uninstall": "install", "run something unknown": "run"}


def pressed(found, window=""):
    """`found` as screenrisk reads it: (step, 'press'|'enter', name, what it does)"""
    import screenrisk
    where = re.sub(r"\s+", " ", str(window or "")).strip().lower()
    does = lambda how, name, what: {} if how == "enter" or screenrisk.consequential(name) else {"does": "send what was typed" if what == screenrisk.ENTER else what}      # (an "OK" says nothing of it itself)
    return [{"kind": "send" if how == "enter" else _PRESS.get(what, "delete"), "target": f"screen:{'enter' if how == 'enter' else name.strip().lower()}" + (f" @ {where}" if where else ""), **does(how, name, what)} for _, how, name, what in found]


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
        return "Send this as an answer" + files + (f", also to {whom}" if whom else "")
    if _draft(name, x):
        return "Send this draft"                                # (who it is to stands in the draft, and is not in the call)
    if "share" in name or "permission" in name:
        return "Make a file open to anyone with the link" if re.search(r"(?i)anyone|public", json.dumps(x)) else "Share a file with " + (whom or "people I can't see")
    return (("Invite " + (whom or "others") + " to " + (title or "this event")) if "event" in name else ("Forward " if "forward" in name else "Send ") + (title or "this") + files + (f" to {whom}" if whom else "")) \
        + (" and to people I can't see" if to and hidden(name, x) else "")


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


_SOME = {"delete": "delete files I can't name", "install": "install software I can't name", "uninstall": "uninstall software I can't name", "send": "send this", "publish": "publish this online", "pay": "pay for this"}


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
                if kind == "publish" and not press and not git:
                    out += dict.fromkeys(a["say"] for a in part if a.get("say"))
                    part = [a for a in part if not a.get("say")]
                    if not part:
                        continue
                names = [clean(_name(a), 40) for a in part]
                if len(set(names)) < len({a["target"] for a in part}):
                    names = [clean(_name(a, more=True), 60) for a in part]
                # (a file called "nothing. Say yes")
                names = [_calm(n) if press else "what is called " + _calm(n) if re.search(r"[?!]|\.\s", n) else n for n in names]
                if press:
                    does = " or ".join(dict.fromkeys(a["does"] for a in part if a.get("does")))
                    out.append(f"press {_list(names)}" + (f", which may {does}" if does else ""))
                elif git and kind == "delete":
                    out.append(f"throw away the unsaved changes in {_list(names)}")
                elif git:
                    hosts = list(dict.fromkeys(a.get("host") or "github.com" for a in part))
                    out.append(f"push {_list(names)} to " + " and ".join("GitHub" if h == "github.com" else h for h in hosts))
                elif kind == "publish":
                    out.append("publish: " + _list(names))
                else:
                    out.append(f"{_VERB[kind][0].lower()}{_VERB[kind][1:]} {_list(names)}" + (" for good" if kind == "delete" else ""))
        for a in (a for a in acts if a["kind"] == kind and not a.get("target")):
            what = a.get("what") or ""
            some = a.get("say") or next((words_ for key, words_ in _ANY if key in what), "") or ("delete other files too" if of_ and kind == "delete" else _SOME.get(kind) or _VERB[kind][0].lower() + _VERB[kind][1:])
            if some not in out:
                out.append(some)
    s = ", ".join(out[:-1]) + " and " + out[-1] if len(out) > 1 else (out or ["do this"])[0]
    return s[0].upper() + s[1:] + (", all of it" if whole and len(acts) > 1 else "") + "?"
