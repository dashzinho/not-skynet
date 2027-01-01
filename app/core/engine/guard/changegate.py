"""The change gate: what keeps Assistant from breaking himself when he edits files (Write, Edit, MultiEdit, NotebookEdit).

Before an edit (called by guard.py, the PreToolUse hook):
- the product (the product folder) is never his to change: that is a person's work (app/core/evolve/change.py), so that
  every installation can take the next version. Nor are his shipped instructions: his own rules go in rules.md;
- his raw record is never edited;
- anything of his that matters (settings and data files, instructions, profile, notes, skills, abilities) is copied
  to state/backups/edits first.

After an edit (`changegate.py post`, the PostToolUse hook), the file is checked (engine/run/instancecheck.py):
- a data file that is no longer valid JSON, instructions or a profile that were emptied or gutted, the safety rules
  removed: the previous version is put back at once, and he is told what was wrong;
- an ability or tool with a problem (does not compile, a listed tool missing, a personal path): he is told, so he
  fixes it before using it (nothing is put back: abilities are written over several steps).
"""
import glob, json, os, re, shutil, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
sys.path.insert(0, P.RUNS)
import instancecheck as IC  # noqa: E402
import lands  # noqa: E402

PENDING = os.path.join(IC.BACKUPS, "pending")
KEEP = 20                       # copies kept per file

# 30 Dec 2026: he could change the product himself, through change.py. One commit of his in it, and that installation took no update
# any more: "git pull" goes forward only where nobody added anything. So the product is a person's to change, never his.
CHANGE = (f"The product folder ({P.fwd(P.ROOT)}) is the framework, the same for everyone who installs it, and it is not yours to change: never edited in place, "
          f"nor in a copy, nor through git. What this person wants goes in their own folder, which no update touches: an ability or a skill, or a rule in "
          f"{P.fwd(os.path.join(P.BRAIN, 'rules.md'))}. What the framework itself needs, or something of yours that others could use too, goes on the list: "
          f"PY {P.fwd(os.path.join(P.EVOLVE, 'openitems.py'))} seen KEY \"what is wrong or missing\" --evidence \"...\" --framework. Say it is on the list, never that it is done. "
          "Was it only work on files of your own, in a line that names this folder too? Then nothing is wrong with it: make the script or the change with the Write or Edit tool, "
          "and run it as a line of its own, by its whole path.")
def _root_forms():
    r = os.path.abspath(P.ROOT).replace("\\", "/").rstrip("/").lower()
    forms = {r, r.replace("/", "\\")}
    m = re.match(r"([a-z]):/(.*)", r)
    if m:
        forms.add(f"/{m.group(1)}/{m.group(2)}")
    home = os.path.expanduser("~").replace("\\", "/").rstrip("/").lower()
    if r.startswith(home + "/"):          # (the same folder said from the home folder)
        for h in ("~", "$home", "$env:userprofile", "%userprofile%"):
            forms |= {h + r[len(home):], (h + r[len(home):]).replace("/", "\\")}
    return forms


WRITES = re.compile(r"(?i)(?:^|[\s;&|(])(?:sed\s+(?:-\w+\s+)*(?:-\w*i|--in-place)|perl\s+-[a-z]*i|Set-Content|Add-Content|Out-File|New-Item|Remove-Item|Rename-Item|"
                    r"Copy-Item|Move-Item|cp|mv|rm|del|rmdir|rd|ren|touch|tee|truncate|git\s+(?:-C\s+\S+\s+)?(?:commit|apply|am|merge|"
                    r"checkout|switch|reset|revert|cherry-pick|stash|rm|mv|restore|pull|update-ref|rebase|clean|branch\s+-[fFdDmMcC]))\b|::(?:Write|Append|Delete|Copy|Move)|\b(?:change|fixguard)\.py[\"']?\s+[\"']?(?:start|test|finish|drop|merge)|>{1,2}")


_PYTHON = r"""(?i)^\s*(?:\w+=[^\s<>`(]*\s+)*["']?[^\s"'<>|;&(`]*(?:python[\w.]*|py)(?:\.exe)?["']?\s+(?:-\w+\s+)*["']?"""
# His own lists are kept with a tool of the product, and what is on them is text: "Oslo v Harbour CP" and "touch base with
# Sam" were read as cp and touch. By their whole path only, and never watch.py add, which is handed a command to run.
_LISTS = r"""[\\/]app[\\/]features[\\/](?:presence[\\/]watch\.py["']?\s+(?:remove|list)\b|reminders[\\/](?:remind|nudge|desk)\.py["']?(?=\s|$))([^<>`$]*)$"""
# where a shell and _commands may not agree on what stands in quotes: something escaped, a curly quote (PowerShell takes it
# for one), a line end that only one of the two takes for one, a & or | that belongs to a redirect, a command inside the
# line, a text that runs over lines, words PowerShell reads no further
_UNSURE = re.compile(r"""\\["'\s;&|]|\r(?!\n)|[<>][&|]|`|[\u2018-\u201f]|\$[({'"]|<<|<#|@["']|--%""")


def _commands(c):
    """The commands of a line, cut at & && || ; | and line ends that are outside quotes; None when a # there has a quote
    behind it (a comment or not, that is for the shell to say, and what follows is then in quotes or not), or a line
    ends on a comma (PowerShell reads its list on in the next)."""
    out, cur, q, i = [], [], "", 0
    while i < len(c):
        ch = c[i]
        if q:
            cur.append(ch)
            if ch == q:
                q = ""
        elif ch in "\"'":
            q = ch; cur.append(ch)
        elif ch == "#" and re.match(r"[^\r\n]*[\"']", c[i:]):
            return None
        elif ch in "\r\n" and "".join(cur).rstrip().endswith(","):
            return None
        elif ch in ";|&\r\n":
            out.append("".join(cur)); cur = []
            if c.startswith(("&&", "||"), i):
                i += 1
        else:
            cur.append(ch)
        i += 1
    out.append("".join(cur))
    return out


def beside_his_lists(c, forms):
    """What a line does besides running one of his lists: those commands taken out, the rest as
    it was. One that names the product folder in its arguments too stays in, and so does all of a line that is not sure to
    be cut where the shell cuts it."""
    # (with nothing in it that ends a command there is one, whatever stands in its quotes)
    one = re.sub(r"^\s*&", "", c).strip()
    cut = [one] if not re.search(r"[;&|\r\n(]", one) else None if _UNSURE.search(c) else _commands(c)
    if cut is None:
        return c
    product = "(?:" + "|".join(re.escape(f) for f in forms) + r")(?![\w-]|\.+[\w-])"
    lists = re.compile(_PYTHON + product + _LISTS)
    # (PowerShell runs what stands in brackets among the words of a command: with one outside quotes it is no plain call)
    ways = lambda p: None if "(" in re.sub(r""""[^"]*"|'[^']*'""", "", p) else lists.match(p)
    return " ; ".join(p for p in cut if not ((m := ways(p)) and not re.search(product, m[1] or "", re.I)))


# code handed to an interpreter that writes, moves or removes files (the words of Python, Node and PowerShell)
CODE_WRITES = re.compile(r"\.write_(?:text|bytes)\s*\(|shutil\.(?:copy\w*|move|rmtree)\s*\(|os\.(?:remove|unlink|rename|replace|rmdir|removedirs|makedirs|mkdir|truncate)\s*\(|"
                         r"\.(?:unlink|rename|replace|rmdir|mkdir|touch)\s*\(|(?:write|append|copy|rename|rm|unlink|mkdir|rmdir)(?:File)?Sync\s*\(|"
                         r"\bfs(?:\.promises)?\.(?:writeFile|appendFile|copyFile|rename|rm|unlink|mkdir|rmdir)\s*\(|"
                         r"\b(?:Set-Content|Add-Content|Out-File|New-Item|Remove-Item|Rename-Item|Copy-Item|Move-Item)\b|\[System\.IO\.File\]::(?:Write|Append|Delete|Copy|Move)", re.I)


# git told by code to change a repository, and the tools that change the product used as code
CODE_GIT = re.compile(r"""["']git["'].*?["'](?:commit|merge|reset|checkout|switch|restore|revert|rebase|apply|am|cherry-pick|pull|update-ref|stash|rm|mv)["']""", re.S)
CODE_TOOLS = re.compile(r"\bimport\b[^\n;]*\b(?:change|fixguard)\b.*\.\s*(?:start|finish|merge\w*|main)\s*\(", re.S)
NEAR = re.compile(r"""open\(\s*[rb]{0,2}["'](?![a-z]:|[/\\~])[^"']+["']\s*,\s*(?:mode\s*=\s*)?["'][^"']*[wax+]|path\(\s*[rb]{0,2}["'](?![a-z]:|[/\\~])[^"']+["']\s*\)\.(?:write|unlink|rename|touch)|writefilesync\(\s*["'](?![a-z]:|[/\\~])""")


def code_write(cmd, cwd=""):
    """Code handed to an interpreter (python -c, a heredoc, node -e, powershell -Command, a script outside the
    product) that would change the product in place. 14 Dec 2026, review: python -c "open('<product>/x','w')" is no
    shell write and deletes nothing, so neither this gate nor the code check saw it."""
    import guard_code
    forms = "|".join(re.escape(f) for f in _root_forms())
    named = re.compile("(?:" + forms + r")(?![\w.-])")
    # (run in the product, or after going there: a name without a folder is a file of it)
    here = inside(os.path.abspath(cwd).replace("\\", "/") if cwd else None) or bool(re.search(r"(?i)\b(?:cd|pushd|set-location)\s+[\"']?(?:" + forms + ")", cmd))
    opened = re.compile(r"""open\(\s*[rRbBfF]{0,2}["'](?:""" + forms + r""")[\\/][^"']*["']\s*,\s*(?:mode\s*=\s*)?["'][^"']*[wax+]""")
    for _src, code in guard_code.bodies(cmd, trusted=[os.path.join(P.ROOT, "app"), os.path.join(P.ROOT, "app", "features", "abilities")]):
        low = code.replace("\\\\", "\\").lower()
        if CODE_TOOLS.search(low) or here and (NEAR.search(low) or CODE_GIT.search(low)):
            return True
        if not named.search(low):
            continue
        if opened.search(low) or CODE_WRITES.search(low) or CODE_GIT.search(low):
            return True
    return False


def _spaceless(c):
    """(the line, the product folder's spellings) with the spaces of that folder's path taken out of both.
    18 Dec 2026: every pattern below reads a path as far as its first space, so with the product in a folder such as
    "My Projects" no write into it was seen, in quotes or not. The folder's own path is the only part the patterns
    must read whole: wherever the line spells it (plainly, in quotes, with its spaces escaped) it is made one word."""
    forms = _root_forms()
    if not any(" " in f for f in forms):
        return c, forms
    for f in sorted(forms, key=len, reverse=True):
        for spelt in (f, f.replace(" ", "\\ "), f.replace(" ", "` ")):
            c = re.sub(re.escape(spelt), lambda m, f=f: f.replace(" ", "\x01"), c, flags=re.I)
    return c, [f.replace(" ", "\x01") for f in forms]


def inside(path):
    """Is this whole path (lands.py) in the product, or his shipped instructions? His own folder may lie in the product's: that is his."""
    if not path:
        return False
    q = re.sub(r"[. ]+(?=/|$)", "", re.sub(r"(?<=/)\.\.?(?=/|$)", "", path)).lower().rstrip("/") + "/"
    n = lambda d: os.path.abspath(d).replace("\\", "/").lower().rstrip("/") + "/"
    if q == n(P.PROMPT):
        return True
    root = n(P.ROOT)
    return q.startswith(root) and not any(q.startswith(n(d)) for d in (P.HOME_DIR, P.STATE, P.BRAIN) if n(d) != root)


def changes(script, words):
    """Running this script puts a change in the product (it refuses in his sessions by itself too: evolve/fixguard.py, his)."""
    name = script.lower().rsplit("/", 1)[-1]
    if name not in ("change.py", "fixguard.py") or not (inside(script) or "app/core/evolve/" in script.lower()):
        return False
    first = next((w for w in words if not w.startswith("-")), "")
    return bool(first) and not (name == "change.py" and first == "list")


def _cut(c):
    """_commands, or None where that cannot be trusted: what _UNSURE names, and brackets outside quotes."""
    # (in quotes a \\| is only text, and so is the $ at the end of a pattern)
    c = re.sub(r""""[^"]*"|'[^']*'""", lambda q: re.sub(r"\\(?=[\s;&|])", "", q[0][:-1]).rstrip("$") + q[0][-1], c)
    if _UNSURE.search(c) or "(" in re.sub(r""""[^"]*"|'[^']*'""", "", c):
        return None
    return _commands(c)


def without_texts(cmd):
    """The line without the texts it hands over (a heredoc's body): what stands in one is no command, except to a shell. What one does
    that an interpreter runs is for code_write to say."""
    import guard_io
    lines, found = guard_io.heredocs(cmd)
    for first, last, _tag, col in reversed(found):
        if not re.search(r"(?i)\b(?:ba|z)?sh\b|\bssh\b", lines[first][:col]):
            lines[first:last + 1] = [guard_io.HEREDOC.sub(" ", lines[first], count=1)]
    return "\n".join(lines) if found else cmd


def product_write(cmd, cwd=""):
    """A shell command that would change the product in place (a write, copy, move, delete or git change whose target
    is in the product folder), or running what puts a change in it. cwd: the folder it is run in."""
    cmd = without_texts(cmd)
    line = re.sub(r"(?i)\d*>>?\s*&\s*\d+|\d*>>?\s*(?:/dev/null|nul)\b", " ", cmd.replace("\\\\", "\\"))
    at = os.path.abspath(cwd).replace("\\", "/") if cwd else None
    # (a command inside the line, $(...), that only looks is a line of its own; the word it leaves is not known)
    asked = [line]
    while (m := re.search(r"""\$\(([^()"'`]*)\)""", asked[0])) and not WRITES.search(m[1]) and len(asked) < 20:
        asked[0] = asked[0][:m.start()] + "_said_" + asked[0][m.end():]
        asked.append(m[1])
    got = [lands.lands(x, _cut, inside, at, changes) for x in asked]
    if True in got or None not in got:
        return True in got
    # not sure where its commands end: any word that writes, in a line that names the product or is run in it
    if inside(at):
        cmd = f"cd {P.fwd(P.ROOT)} ; {cmd}"
    c = cmd.replace("\\\\", "\\")
    # stream plumbing writes nothing to disk: 2>&1, >&2, 2>/dev/null, >NUL
    c = re.sub(r"(?i)\d*>>?\s*&\s*\d+|\d*>>?\s*(?:/dev/null|nul)\b", " ", c)
    c, forms = _spaceless(c)
    c = beside_his_lists(c, forms)
    low = c.lower()
    if not WRITES.search(c):
        return False
    # the product folder itself, or something inside it: not a sibling whose name merely starts the same (Assistant-next,
    # and the person's own folder: not-skynet-brain beside not-skynet). Windows opens "folder." as folder.
    within = re.compile("(?:" + "|".join(re.escape(f) for f in forms) + r")(?![\w-]|\.+[\w-])")
    # (what sed is told to substitute is text, not a target: s#old#new# may name the folder and write elsewhere)
    probe = re.sub(r"""(["'])s([#|/@,]).*?\2.*?\2[a-zA-Z]*\1""", " ", low)
    if not within.search(probe):
        return False
    work = P.STATE.replace("\\", "/").lower()
    # every mention of the product folder is only being read from (the target is elsewhere)?
    if re.search(r"(?i)git\s+-C\s+[\"']?(?:" + "|".join(re.escape(f) for f in forms) + r")[\"']?\s+(?:status|log|diff|show|worktree|branch\s+--list|rev-parse|ls-files|grep|blame)\b", c) \
            and not WRITES.search(re.sub(r"(?i)git\s+-C\s+\S+\s+\w[\w-]*", " ", c)) \
            and not re.search(r"(?i)git\s+-C\s+\S+\s+(?:commit|apply|am|merge|checkout|switch|reset|revert|cherry-pick|stash|rm|mv|restore|pull)", c):
        return False
    m = re.search(r">{1,2}\s*[\"']?([^\s\"';|&]+)", c)
    # (standing in the product, a name without a folder is a file of it)
    stands = re.search(r"(?i)\b(?:cd|pushd|set-location)\s+[\"']?(?:" + "|".join(re.escape(f) for f in forms) + r")(?![\w-])", c)
    if m and not within.search(m.group(1).replace("\\", "/").lower()) and not (stands and not re.match(r"[A-Za-z]:|[\\/~$%]", m.group(1))):
        if not re.search(r"(?i)(sed\s+-i|Set-Content|Add-Content|Out-File|New-Item|Remove-Item|Rename-Item|Move-Item|\bmv\b|\brm\b|\bdel\b|git\s)", c):
            return False                                   # only a redirect, and it goes elsewhere
    if re.search(r"(?i)(?:^|[\s;&|(])(?:cp|Copy-Item)\b", c) and not re.search(r"(?i)(sed\s+-i|Set-Content|Add-Content|Out-File|>|(?:^|[\s;&|(])(?:rm|mv|del|tee|touch|Remove-Item|Move-Item|Rename-Item|New-Item)\s)", c):
        last = re.findall(r"[\"']?([A-Za-z]:[\\/][^\s\"';|&]*|/[a-z]/[^\s\"';|&]*)", c)
        # (standing in the product folder, a target without a folder of its own is in the product)
        near = here = False
        for p in re.split(r"[;&|\r\n]+", re.sub(r"""\"[^\"]*\"|'[^']*'""", lambda q: q[0].replace(" ", "_"), c)):
            if went := re.match(r"(?i)[\s({]*(?:cd|pushd|set-location)\s+[\"']?(.*)", p):
                here = bool(within.match(went[1].lower()))
            near = near or here and bool(re.search(r"(?i)(?:^|[\s(])(?:cp|Copy-Item)\s.*?\s[\"']?(?![\"'A-Za-z]:|[\"'\\/~$-])[^\s:]+\s*$", p))
        if last and not near and not within.search(last[-1].replace("\\", "/").lower()):
            return False                                   # copying out of the product, not into it
    return not any(work == f or work.startswith(f + "/") for f in _root_forms())


def target(tool, inp):
    return inp.get("file_path") or inp.get("notebook_path") or ""


def deny(reason):
    return {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}


def snapshot(path):
    """A copy of the file as it is now (None when it does not exist yet)."""
    if not os.path.isfile(path):
        return None
    # (a file of his outside the instance keeps its whole path in the name: two notes.txt never share their copies)
    rel = os.path.relpath(path, P.HOME_DIR) if IC.inside(path, P.HOME_DIR) else re.sub(r"^[A-Za-z]:", "", path).strip("\\/")
    d = os.path.join(IC.BACKUPS, re.sub(r"[\\/:]+", "__", rel))
    os.makedirs(d, exist_ok=True)
    snap = os.path.join(d, time.strftime("%Y%m%d-%H%M%S") + f"-{int(time.time() * 1000) % 1000:03d}")
    shutil.copy2(path, snap)
    for old in sorted(glob.glob(os.path.join(d, "*")))[:-KEEP]:
        try:
            os.remove(old)
        except OSError:
            pass
    return snap


def pre(tool, inp, tool_use_id=""):
    """None (go ahead) or a deny answer."""
    path = target(tool, inp)
    if not path:
        return None
    path = os.path.abspath(os.path.expanduser(path))
    k = IC.kind_of(path)
    if k == "product":
        return deny(CHANGE)
    if k == "instructions":
        return deny(f"These instructions come with the product and are renewed with it; edited, they get no updates any more. Your own rules for this person "
                    f"go in {P.fwd(os.path.join(P.BRAIN, 'rules.md'))}: it is read after them, and wins.")
    if k == "raw":
        return deny("The raw record is never edited: to remove something, use memory/record/forget.py (it rewrites the notes that cite it too).")
    if IC.protected(path):
        try:
            snap = snapshot(path)
            os.makedirs(PENDING, exist_ok=True)
            with open(os.path.join(PENDING, re.sub(r"\W", "_", tool_use_id or str(time.time())) + ".json"), "w", encoding="utf-8") as f:
                json.dump({"path": path, "snap": snap, "at": time.time()}, f)
        except OSError:
            pass
    elif own_file(path):
        # the person's own file (a document, a note, a project file): a copy before every edit, so an overwrite that
        # was a mistake can be put back (state/backups/edits). It never asks: editing their files is his everyday work
        try:
            snapshot(path)
        except OSError:
            pass
    return None


OWN_MAX = 25 * 1024 * 1024      # bytes: bigger files are not copied before an edit


def own_file(path):
    """An existing file of the person's that an edit would change: not Assistant's own throwaway files (state, temp)."""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > OWN_MAX:
            return False
    except OSError:
        return False
    low = path.replace("\\", "/").lower()
    temp = (os.environ.get("TEMP") or "").replace("\\", "/").lower()
    return not IC.inside(path, P.STATE) and not (temp and low.startswith(temp + "/")) and not low.startswith("/tmp/")


def post(tool, inp, tool_use_id=""):
    """None (fine) or an answer that tells him what is wrong (and what was put back)."""
    path = target(tool, inp)
    if not path:
        return None
    path = os.path.abspath(os.path.expanduser(path))
    if not IC.protected(path):
        return None
    snap = None
    pf = os.path.join(PENDING, re.sub(r"\W", "_", tool_use_id) + ".json") if tool_use_id else None
    if pf and os.path.exists(pf):
        try:
            with open(pf, encoding="utf-8") as f:
                snap = json.load(f).get("snap")
            os.remove(pf)
        except Exception:
            pass
    for old in glob.glob(os.path.join(PENDING, "*.json")):          # left over from edits that never finished
        try:
            if time.time() - os.path.getmtime(old) > 3600:
                os.remove(old)
        except OSError:
            pass
    before = None
    if snap and os.path.exists(snap):
        try:
            before = open(snap, encoding="utf-8-sig").read()
        except Exception:
            pass
    problems = IC.check_file(path, before)
    if not problems:
        return None
    restore = [m for r, m in problems if r == "restore"]
    report = [m for r, m in problems if r == "report"]
    name = os.path.basename(path)
    if restore and snap and os.path.exists(snap):
        shutil.copy2(snap, path)
        msg = f"That edit broke {name} ({'; '.join(restore)}), so the previous version was put back. Make the change again, correctly."
    elif restore:
        msg = f"{name} is broken now ({'; '.join(restore)}) and there was no earlier version to put back: fix it straight away."
    else:
        msg = f"{name} has a problem: {'; '.join(report)}. Fix it before using it."
    try:
        with open(P.data("actions.log"), "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  gate  {msg[:300]!r}\n")
    except OSError:
        pass
    return {"decision": "block", "reason": msg}


if __name__ == "__main__":
    if os.environ.get("ASSISTANT") != "1":
        sys.exit(0)
    try:
        raw = sys.stdin.buffer.read()
        d = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        sys.exit(0)
    fn = post if (sys.argv[1:] or ["post"])[0] == "post" else pre
    try:
        r = fn(d.get("tool_name", ""), d.get("tool_input") or {}, d.get("tool_use_id") or "")
    except Exception as e:                       # the gate must never stop him working by crashing
        r = None
        try:
            with open(P.data("hook.log"), "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%H:%M:%S')} changegate: {type(e).__name__}: {e}\n")
        except OSError:
            pass
    if r:
        print(json.dumps(r))
    sys.exit(0)
