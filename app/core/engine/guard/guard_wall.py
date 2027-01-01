"""The wall between what other people write and what Assistant remembers and does (used by guard.py).

He reads mail, chats and calendar entries for them. Whoever can send a mail can put words in front of him, and in
2026 that was shown to be enough to make an assistant leak a calendar (a hidden line in an invitation) or keep a
false "fact" for good (one mail, written into its memory). No model tells commands from data reliably, so the
protection is in what a run is able to do, not in what it is told:

1. A routine run beside the conversation (NOTSKYNET_UNATTENDED=1, mind/side.js) cannot be given a yes, so the guards
   refuse everything that sends, pays, deletes or installs, as for any helper.
2. With NOTSKYNET_WALL=1 (every routine but the ones marked "wall": false) its memory is closed: no file in the brain
   or the config is written by it, with the edit tools or from a command. What it learns goes through his own
   tools (the desk, the paperwork, tasks, reminders), which keep it where they can see it.
3. In the conversation: when a turn has read what others wrote, an edit to his standing memory (the profile, his
   character, his instructions, his skills, the schedule) is held until they say yes to it.

closed_write(path)            is this file behind the wall (brain or config)
writes_memory(cmd)            does this command write there (best effort: the edit tools are the hard line)
standing(path)                is this one of the files that shape him for good
read_others(transcript)       what this turn read that other people wrote (names of the tools), newest turn only"""
import json, os, re, sys
import notskynet_paths as P  # noqa: E402

HOME = os.path.expanduser("~").replace("\\", "/").lower().rstrip("/")


def _n(p):
    p = str(p or "").replace("\\", "/").lower()
    p = re.sub(r"(?<![\w:])/([a-z])/", r"\1:/", p)                      # /c/Users -> c:/users (Git Bash)
    p = re.sub(r"(?<![\w/.])~/", HOME + "/", p)
    p = re.sub(r"\$home/|\$env:userprofile/|%userprofile%/|\$\{home\}/", HOME + "/", p)
    return p


def own_part(c, at):
    """Whether the word that goes on at c[at:], right after the folder the pages are in, is his own part of it, by its whole
    name: what is in quotes halfway belongs to the word, and a ".." or a name that is only half there is not his."""
    w = re.match(r"((?:[^\s\"';|&<>]|[\"'](?=[\w/{\"'\\-]|\.[\w./])[^\"']*)*)", c[at:])[1].replace('"', "").replace("'", "")
    own = "|".join(re.escape(_n(d).rstrip("/").rsplit("/", 1)[-1]) for d in P.BRAIN_OPEN)
    return bool(re.match(rf"/(?:{own})(?:\.{{1,3}}$|(?![\w.*?\[{{-]))", w)) and ".." not in re.split(r"[/{},]", w) and "/./." not in w


# A brain of its own, and its library, which he runs by himself: by the setting, whether or not they are there just now
SHARED_LIB = os.path.join(P.SHARED_CODE_SET, "brain") if P.SHARED_CODE_SET else ""
# ...the product's own, in its folders, and the copy beside the pages that AIs were plugged in through until 29 Dec 2026
SHARED_FROM = [os.path.join(P.WIKI, "brain"), *P.WIKI_PARTS] if P.SHARED_CODE_SET else []
SHARED_FROM += [os.path.join(os.path.dirname(P.SHARED_HOME), "engine")] if os.path.basename(P.SHARED_HOME).lower() in ("wiki", "pages") else []
# ...and its settings (P.BRAIN_SETS): which AI reads for it, what it learns from, the papers it holds back
_MINE = [_n(d).rstrip("/") for d in P.BRAIN_MINE]      # (the folder of the pages that he lives in too)


def roots():
    return [_n(d).rstrip("/") for d in dict.fromkeys(d for d in (P.BRAIN, P.CONFIG, P.SHARED_HOME, SHARED_LIB, *SHARED_FROM, *P.BRAIN_SETS, *P.BRAIN_ROOTS) if d)]


def closed_write(path, rs=None):
    q = _n(os.path.abspath(path)) if path else ""
    # (the folder the pages are in is closed but for his own part of it, and of that his state is his to write)
    his = [_n(f(d)).rstrip("/") for d in P.BRAIN_OPEN for f in (os.path.abspath, os.path.realpath)]
    return any((q == r or q.startswith(r + "/")) and not (r in _MINE and any(q == d or q.startswith(d + "/") for d in his)) for r in (rs or roots()))


WRITE_CODE = re.compile(r"(?i)open\s*\([^)]*['\"][wax]\+?b?['\"]|write_text|write_bytes|writefilesync|appendfilesync|createwritestream|json\.dump\s*\(|\.write\s*\("
                        r"|shutil\.(?:copy|move)|os\.(?:replace|rename|remove|unlink)|\bunlink\(|\[io\.file\]::(?:write|append)")


def writes_memory(cmd, rs=None):
    """The reason, or '' (a command that names a file behind the wall as the place it writes to)."""
    c = _n(re.sub(r'"(\$\{?HOME\}?|\$env:USERPROFILE)"(?=[\\/])', r"\1", cmd, flags=re.I))
    for r in (rs or roots()):
        # (such a brain has neighbours that begin like it: Brain, Brainstorm.txt)
        root = re.escape(r) + (r"(?!\w|[.-]\w)" if P.SHARED_HOME and r in [_n(d).rstrip("/") for d in (P.SHARED_HOME, SHARED_LIB, *SHARED_FROM, *P.BRAIN_SETS, *P.BRAIN_ROOTS)] else "")
        if r in _MINE:
            # (his own part goes by another name here, so that only the rest is looked for)
            c = re.sub(root, lambda m: "his" if own_part(c, m.end()) else m[0], c)
        if not re.search(root, c):
            continue
        pat = root + r"[^\s\"'|;&<>)]*"
        if re.search(r">>?\s*[\"']?" + pat, c):
            return "redirects its output into your memory"
        if re.search(r"\b(?:set-content|add-content|out-file|tee|new-item|ni|clear-content|remove-item|rm|del)\b[^|;&]*?[\"'\s=]" + pat, c):
            return "writes a file of your memory"
        if re.search(r"\b(?:cp|mv|copy|move|copy-item|move-item|rename-item|ren|install|robocopy|xcopy)\b[^|;&]*[\"'\s]" + pat + r"[\"']?\s*(?:$|[;&|\n])", c):
            return "copies a file into your memory"
        if re.search(r"\bsed\s+(?:-\w+\s+)*-\w*i|\bperl\s+-\w*i|\bgit\s+(?:-c\s+\S+\s+)*(?:checkout|restore|reset|apply|stash)\b", c):
            return "changes a file of your memory in place"
        if WRITE_CODE.search(c):
            return "runs code that writes into your memory"
    return ""


STANDING = re.compile(r"(?:^|/)(?:profile|persona|rules|instructions|duties|routines|brain)\.md$|/skills/.+|/abilities/.+|/schedule\.json$|/settings\.json$")


# in a brain of its own: who they are, how they want each AI to be, the rules every AI follows
_CORE = r"(?:me|systems|agents\.md)(?!\w|[.-]\w)"
SHARED_STANDING = re.compile("|".join([re.escape(_n(P.SHARED_HOME).rstrip("/")) + "/+(?:\\./)*" + _CORE] + [re.escape(_n(d)) + r"(?!\w|[.-]\w)" for d in (SHARED_LIB, *SHARED_FROM, *P.BRAIN_SETS) if d])) if P.SHARED_HOME else None
# ...in a command that went into its folder first (writes_memory has said that it writes there)
SHARED_NEAR = re.compile(r"(?:^|[\s\"'=/])(?:(?:me|systems)/|agents\.md(?!\w|[.-]\w))")
GOES_IN = re.compile(r"\b(?:cd|chdir|pushd|sl|set-location|push-location)\b|\bgit\s+-c\s|\bcwd\b")


def shared_standing(cmd):
    c = _n(cmd)
    return bool(SHARED_STANDING and (SHARED_STANDING.search(c) or GOES_IN.search(c) and SHARED_NEAR.search(re.sub(r"https?://\S+", "", c))))


def standing(path, rs=None):
    q = _n(os.path.abspath(path)) if path else ""
    return (closed_write(q, rs) and bool(STANDING.search(q))) or bool(SHARED_STANDING and SHARED_STANDING.match(q))


OTHERS_TOOL = re.compile(r"(?i)^mcp__.*(?:gmail|mail|outlook|calendar|drive|docs|slack|teams|chat|whatsapp|telegram|discord|message)")
OTHERS_CMD = re.compile(r"(?i)\b(?:whatsapp|telegram|discord|signal|messenger|mail|inbox)\w*\.py[\"']?\s+(?:read|unread|peek|find|starred|chat|chats|messages|show|list|inbox|open)\b|\bconnect\.py[\"']?\s+(?:look|set|send|add|again)\b")


def read_others(transcript, limit=400_000):
    """Names of what this turn used that brings in other people's words (a mail, a chat, a calendar, a shared file)."""
    try:
        size = os.path.getsize(transcript)
        with open(transcript, "rb") as f:
            f.seek(max(0, size - limit))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except (OSError, TypeError):
        return []
    found = []
    for line in reversed(lines):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        m = o.get("message") or {}
        c = m.get("content")
        if o.get("type") == "user" and not o.get("isSidechain"):
            # their own words open the turn (a tool's result is a "user" line too: it does not)
            text = c if isinstance(c, str) else " ".join(str(x.get("text") or "") for x in c if isinstance(x, dict) and x.get("type") == "text") \
                if isinstance(c, list) and not any(isinstance(x, dict) and x.get("type") == "tool_result" for x in c) else None
            # (a request the app made by itself, a scheduled task or a note with nothing of theirs after it, opens no turn of theirs)
            if text is not None and text.strip() and not re.match(r"\s*\[(?:Scheduled task|Routine)\b", text) and re.sub(r"\[[^\]]*\]", "", text).strip():
                break
        if o.get("type") != "assistant" or not isinstance(c, list):
            continue
        for x in c:
            if not isinstance(x, dict) or x.get("type") != "tool_use":
                continue
            name, inp = str(x.get("name") or ""), x.get("input") or {}
            if OTHERS_TOOL.search(name):
                found.append(name.split("__")[-1])
            elif name in ("Bash", "PowerShell") and OTHERS_CMD.search(str(inp.get("command") or "")):
                found.append(OTHERS_CMD.search(str(inp.get("command"))).group(0).split(".py")[0].split("/")[-1].split("\\")[-1])
    return sorted(set(found))


if __name__ == "__main__":        # guard_wall.py TRANSCRIPT: all of it, for the record (app/core/memory/record/happened.js)
    with open(sys.argv[1], "rb"):     # (one that cannot be read is an error, not a clean one)
        print(json.dumps(read_others(sys.argv[1], 10**9)))
