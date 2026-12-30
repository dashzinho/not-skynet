"""The change gate: what keeps Assistant from breaking himself when he edits files (Write, Edit, MultiEdit, NotebookEdit).

Before an edit (called by guard.py, the PreToolUse hook):
- the product (the product folder) is never edited in place: product changes are made in a worktree with
  app/core/evolve/change.py, tested there with the whole self-test, and only then merged (or proposed);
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

PENDING = os.path.join(IC.BACKUPS, "pending")
KEEP = 20                       # copies kept per file

CHANGE = (f"The product folder (the product, shared by everyone who installs Assistant) is never edited in place. Make the "
          f"change in a worktree: PY {P.fwd(os.path.join(P.EVOLVE, 'change.py'))} start <short-name> prints a folder; edit "
          f"the same files there, then change.py finish <short-name> runs the whole self-test and merges it only if "
          f"everything passes (or makes it a proposal). Then restart if the person agrees. Run change.py on a line of its own, with nothing beside it.")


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


WRITES = re.compile(r"(?i)(?:^|[\s;&|(])(?:sed\s+-i|perl\s+-[a-z]*i|Set-Content|Add-Content|Out-File|New-Item|Remove-Item|Rename-Item|"
                    r"Copy-Item|Move-Item|cp|mv|rm|del|rmdir|rd|ren|touch|tee|truncate|git\s+(?:-C\s+\S+\s+)?(?:commit|apply|am|merge|"
                    r"checkout|switch|reset|revert|cherry-pick|stash|rm|mv|restore|pull))\b|>{1,2}")


# One command of a line that RUNS the way in: an interpreter, then change.py or fixguard.py, then its own words (and
# nothing sent to a file). 14 Dec 2026, review: any line that so much as named change.py passed whole, so
# "echo x > <product>/app/core/engine/guard/guard.py  # change.py" wrote over the guard itself.
_PYTHON = r"""(?i)^\s*(?:\w+=[^\s<>`(]*\s+)*["']?[^\s"'<>|;&(`]*(?:python[\w.]*|py)(?:\.exe)?["']?\s+(?:-\w+\s+)*["']?"""
_WAY_IN = re.compile(_PYTHON + r"""[^\s"'<>|;&(`]*(?:change|fixguard)\.py["']?(\s[^<>`$]*)?$""")
# His own lists are kept with a tool of the product, and what is on them is text: "Oslo v Harbour CP" and "touch base with
# Sam" were read as cp and touch. By their whole path only, and never watch.py add, which is handed a command to run.
_LISTS = r"""[\\/]app[\\/]features[\\/](?:presence[\\/]watch\.py["']?\s+(?:remove|list)\b|reminders[\\/](?:remind|nudge)\.py["']?(?=\s|$))([^<>`$]*)$"""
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


def beside_the_way_in(c, forms):
    """What a line does besides running change.py, fixguard.py or one of his lists: those commands taken out, the rest as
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
    ways = lambda p: None if "(" in re.sub(r""""[^"]*"|'[^']*'""", "", p) else _WAY_IN.match(p) or lists.match(p)
    return " ; ".join(p for p in cut if not ((m := ways(p)) and not re.search(product, m[1] or "", re.I)))


# code handed to an interpreter that writes, moves or removes files (the words of Python, Node and PowerShell)
CODE_WRITES = re.compile(r"\.write_(?:text|bytes)\s*\(|shutil\.(?:copy\w*|move|rmtree)\s*\(|os\.(?:remove|unlink|rename|replace|rmdir|removedirs|makedirs|mkdir|truncate)\s*\(|"
                         r"\.(?:unlink|rename|replace|rmdir|mkdir|touch)\s*\(|(?:write|append|copy|rename|rm|unlink|mkdir|rmdir)(?:File)?Sync\s*\(|"
                         r"\bfs(?:\.promises)?\.(?:writeFile|appendFile|copyFile|rename|rm|unlink|mkdir|rmdir)\s*\(|"
                         r"\b(?:Set-Content|Add-Content|Out-File|New-Item|Remove-Item|Rename-Item|Copy-Item|Move-Item)\b|\[System\.IO\.File\]::(?:Write|Append|Delete|Copy|Move)", re.I)


def code_write(cmd):
    """Code handed to an interpreter (python -c, a heredoc, node -e, powershell -Command, a script outside the
    product) that would change the product in place. 14 Dec 2026, review: python -c "open('<product>/x','w')" is no
    shell write and deletes nothing, so neither this gate nor the code check saw it."""
    import guard_code
    forms = "|".join(re.escape(f) for f in _root_forms())
    inside = re.compile("(?:" + forms + r")(?![\w.-])")
    opened = re.compile(r"""open\(\s*[rRbBfF]{0,2}["'](?:""" + forms + r""")[\\/][^"']*["']\s*,\s*(?:mode\s*=\s*)?["'][^"']*[wax+]""")
    for _src, code in guard_code.bodies(cmd, trusted=[os.path.join(P.ROOT, "app"), os.path.join(P.ROOT, "app", "features", "abilities")]):
        low = code.replace("\\\\", "\\").lower()
        if not inside.search(low):
            continue
        if opened.search(low) or CODE_WRITES.search(low):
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


def product_write(cmd):
    """A shell command that would change the product in place (a write, copy, move, delete or git change whose target
    is in the product folder). change.py and fixguard.py are the way in: a command that runs one of them passes, and
    whatever else is on the line is judged as it would be alone."""
    c = cmd.replace("\\\\", "\\")
    # stream plumbing writes nothing to disk: 2>&1, >&2, 2>/dev/null, >NUL
    c = re.sub(r"(?i)\d*>>?\s*&\s*\d+|\d*>>?\s*(?:/dev/null|nul)\b", " ", c)
    c, forms = _spaceless(c)
    c = beside_the_way_in(c, forms)
    low = c.lower()
    if not WRITES.search(c):
        return False
    # the product folder itself, or something inside it: not a sibling whose name merely starts the same (Assistant-next,
    # and the person's own folder: not-skynet-brain beside not-skynet). Windows opens "folder." as folder.
    inside = re.compile("(?:" + "|".join(re.escape(f) for f in forms) + r")(?![\w-]|\.+[\w-])")
    # (what sed is told to substitute is text, not a target: s#old#new# may name the folder and write elsewhere)
    probe = re.sub(r"""(["'])s([#|/@,]).*?\2.*?\2[a-zA-Z]*\1""", " ", low)
    if not inside.search(probe):
        return False
    work = P.STATE.replace("\\", "/").lower()
    # every mention of the product folder is only being read from (the target is elsewhere)?
    if re.search(r"(?i)git\s+-C\s+[\"']?(?:" + "|".join(re.escape(f) for f in forms) + r")[\"']?\s+(?:status|log|diff|show|worktree|branch\s+--list|rev-parse|ls-files|grep|blame)\b", c) \
            and not re.search(r"(?i)git\s+-C\s+\S+\s+(?:commit|apply|am|merge|checkout|switch|reset|revert|cherry-pick|stash|rm|mv|restore|pull)", c):
        return False
    m = re.search(r">{1,2}\s*[\"']?([^\s\"';|&]+)", c)
    if m and not inside.search(m.group(1).replace("\\", "/").lower()):
        if not re.search(r"(?i)(sed\s+-i|Set-Content|Add-Content|Out-File|New-Item|Remove-Item|Rename-Item|Move-Item|\bmv\b|\brm\b|\bdel\b|git\s)", c):
            return False                                   # only a redirect, and it goes elsewhere
    if re.search(r"(?i)(?:^|[\s;&|(])(?:cp|Copy-Item)\b", c) and not re.search(r"(?i)(sed\s+-i|Set-Content|Add-Content|Out-File|>|(?:^|[\s;&|(])(?:rm|mv|del|tee|touch|Remove-Item|Move-Item|Rename-Item|New-Item)\s)", c):
        last = re.findall(r"[\"']?([A-Za-z]:[\\/][^\s\"';|&]*|/[a-z]/[^\s\"';|&]*)", c)
        # (standing in the product folder, a target without a folder of its own is in the product)
        near = here = False
        for p in re.split(r"[;&|\r\n]+", re.sub(r"""\"[^\"]*\"|'[^']*'""", lambda q: q[0].replace(" ", "_"), c)):
            if went := re.match(r"(?i)[\s({]*(?:cd|pushd|set-location)\s+[\"']?(.*)", p):
                here = bool(inside.match(went[1].lower()))
            near = near or here and bool(re.search(r"(?i)(?:^|[\s(])(?:cp|Copy-Item)\s.*?\s[\"']?(?![\"'A-Za-z]:|[\"'\\/~$-])[^\s:]+\s*$", p))
        if last and not near and not inside.search(last[-1].replace("\\", "/").lower()):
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
    return not IC.inside(path, P.STATE) and not (temp and low.startswith(temp + "/")) and "/tmp/" not in low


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
