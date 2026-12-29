"""What came in lately, and where from: each line of a page that was not there a week ago, by its receipt, else out of the history (git). The
screen shows it (26 Dec 2026: what the brain takes in by itself every night was seen by nobody).

It only looks: it asks no AI, writes nothing, and never imports what writes (write.py)."""
import hashlib
import json
import re
import subprocess
import time
from datetime import datetime, timedelta

from . import settings, store

OWN = "ai@localhost"    # the address on all that the brain's own program writes (write.git). Another one is somebody at the keyboard
ITS = ("upkeep", "brain", "the-brain")      # who puts a line in other words or in another place, so that it came in before that. Not the person: what they put right by hand is theirs
LIKE = 0.6              # of a line's words that stood in one it took the place of: it is that one, reworded
WAIT = 60               # seconds for git
BULLET = re.compile(r"\s*(?:[-*]|\d+\.)\s+")
DATE = re.compile(r"\s*\((?:from [^()]*, )?(\d{4}-\d\d-\d\d)\)$")
MARK = re.compile(r"\s*\(#[0-9a-f]{8}\)$")               # (what lookup.py knows its own lines by)
HUNK = re.compile(r"@@ -\d+(?:,(\d+))? \+\d+(?:,(\d+))? @@")


def _bare(line):
    """-> (what a line says, the day it was said or ""). Its bullet and its day do not make it another line."""
    text = MARK.sub("", " ".join(BULLET.sub("", line, count=1).split()))
    day = DATE.search(text)
    return (text[:day.start()], day[1]) if day else (text, "")


def key(page, line):
    """What a line is known by in receipts.jsonl: a mark of its words, never the words."""
    return hashlib.sha256(f"{page}\n{_bare(line)[0]}".encode("utf-8", "replace")).hexdigest()[:12]


def receipts():
    """{key: the last receipt} of learning/receipts.jsonl: which message a line was made of (feed.learn). {"k", "page", "said": the
    day, "learnt", "by": which AI it was said to, "msg": feed.ident of the message, "" when it stands in no single one}. A
    lost file costs where a line is from, never a fact."""
    out = {}
    try:
        text = (settings.folder() / "receipts.jsonl").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        try:
            x = json.loads(line)
            out[x["k"]] = {k: str(x[k]) for k in ("k", "page", "said", "learnt", "by", "msg")}
        except (ValueError, KeyError, TypeError):       # (cut off by a stop)
            continue
    return out


def receipt(kept, page, line):
    """The receipt of a line as it stands on a page, or None. The same words with another day are another line."""
    x, day = kept.get(key(page, line)), _bare(line)[1]
    return x if x and (not day or day == x["said"]) else None


def _git(*args):
    r = subprocess.run(["git", "--no-optional-locks", "-C", str(store.home()), "-c", "core.quotepath=false", "-c", "log.showSignature=false", *args], stdin=subprocess.DEVNULL,
                       capture_output=True, timeout=WAIT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.returncode == 0, r.stdout.decode("utf-8", "replace")


def _none():
    """Whether the history is there and has nothing in it yet: `git log` calls that an error."""
    try:
        return _git("rev-list", "-n", "1", "--all") == (True, "")
    except (OSError, subprocess.TimeoutExpired):
        return False


def _commits(text):
    """[{"first": whether nothing is before it, "at", "by", "why", "out": {page: [lines]}, "in": the same}], the oldest first."""
    out, page, lines, at = [], "", text.split("\n"), 0
    while at < len(lines):
        line, at = lines[at], at + 1
        if line.startswith("\x01"):
            before, when, by, address, why = line[1:].split("\0", 4)
            out.append({"first": not before, "at": int(when), "by": "person" if address != OWN else "papers" if by == "brain" and why.startswith("Paper: ") else by, "why": why, "out": {}, "in": {}})
        elif line.startswith(("--- a/", "+++ b/")):
            page = line[6:].rstrip("\t")
        elif m := HUNK.match(line):
            left = int(m[1] or 1) + int(m[2] or 1)          # (counted: a line of a page may look like one of git's own)
            while left and at < len(lines):
                line, at = lines[at], at + 1
                if line[:1] in ("-", "+"):
                    left -= 1
                    if said := _bare(line[1:])[0]:
                        out[-1]["out" if line[0] == "-" else "in"].setdefault(page, []).append(said)
    return out


def _origins(commits):
    """{(page, what a line says): the commit it came in with, the (page, line) it was before that, or None when it was there
    from before} and {those that were put there}. By the page too: the same few words may come in on two, from two AIs."""
    came, put, last = {}, set(), {}         # last: {what a line says: where it was put or taken out last}
    for c in commits:
        gone = [(page, said) for page, lines in c["out"].items() for said in lines]
        for line in gone:
            if line not in put:         # (it is taken from where nobody put it since: so it was there before)
                came[line] = None
        moved = {said: (page, said) for page, said in gone}         # (a page that is renamed goes and comes like this)
        last.update(moved)
        were = [(line, set(re.findall(r"\w+", line[1].lower()))) for line in gone] if c["by"] in ITS else []
        for page, lines in c["in"].items():
            for said in lines:
                line = (page, said)
                put.add(line)
                if line not in came:
                    its = set(re.findall(r"\w+", said.lower()))
                    like, _, was = max(((len(its & words) / len(its), old[0] == page, old) for old, words in were), default=(0, False, None)) if its else (0, False, None)
                    came[line] = moved.get(said) or c["by"] in ITS and last.get(said) or (was if like >= LIKE else c)
                last[said] = line
    return came, put


def _from(came, line):
    while isinstance(line, tuple):      # (moved or reworded, perhaps more than once)
        line = came.get(line)
    return line


def _lines(page):
    """[(first line of it as it stands, all of it, what it stands under when that was looked up)] of a page: its points, rows and
    paragraphs, without headings, code, and what only lists other pages."""
    looked, out, at, fenced = [(m.start(), m.end(), m[0].split("\n", 1)[0][14:].strip(), m["by"]) for m in store.LOOKED.finditer(page.body)], [], 0, False
    going = False           # whether the next line may go on with this one
    for line in page.body.split("\n"):
        here, at = at, at + len(line) + 1
        text = line.strip()
        if text.startswith(("```", "~~~")):
            fenced, going = not fenced, False
        elif fenced or not text or re.match(r"#{1,6} ", text) or re.fullmatch(r"[|\s:-]+", text):
            going = False
        elif going and not BULLET.match(line) and not text.startswith("|"):
            out[-1][1] += " " + text
        else:
            under = next((x for x in looked if x[0] <= here < x[1]), None)
            if going := not (under and text.startswith("Looked up by ")):
                out.append([line, text, under and under[2:]])
    lists = lambda t: len(store.LINK.findall(t)) > 2 and len(re.findall(r"\w+", store.LINK.sub("", t))) < 3
    return [x for x in out if not lists(x[1])]


def week(days=7):
    """{"lines": [{"page", "line", "said": the day they said it or "", "learnt": when it came into the brain, "by": who brought it}],
    the newest first, "since", "began": when the history starts, if that is within these days, "cleared", "wrong"}.

    by: the name of an AI, "documents" (read by itself) or "papers" (given to it), one of ITS, "the start" for what the brain began with, or "" when it is not known:
    forgetting something clears the history (write.squash), and then "cleared" is True and only what was said in these days is here.
    What was looked up has "looked" too, the heading it stands under, and "finder", who looked. wrong: why there is nothing to tell from, in a sentence."""
    now = datetime.now()
    since = now - timedelta(days=days)
    out = {"lines": [], "since": since.isoformat(timespec="minutes"), "began": "", "cleared": False, "wrong": ""}
    if not (store.home() / ".git").exists():        # (git would look in the folders above it)
        return {**out, "wrong": "This brain keeps no history, so what came in lately cannot be told."}
    try:
        ok, text = _git("log", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames", "--src-prefix=a/", "--dst-prefix=b/", "-p", "--unified=0", "--topo-order", "--reverse",
                        f"--since={int(since.timestamp())}", "--format=%x01%P%x00%ct%x00%an%x00%ae%x00%s", "--", *store.FOLDERS)
    except FileNotFoundError:
        return {**out, "wrong": "Git is not on this computer, so what came in lately cannot be told."}
    except (OSError, subprocess.TimeoutExpired):
        ok = False
    if not ok and _none():
        return out
    if not ok:
        return {**out, "wrong": "The brain's history cannot be read right now, so what came in lately cannot be told."}
    commits = _commits(text)
    came, put = _origins(commits)
    kept = receipts()
    cut = (store.home() / ".git" / "shallow").exists()          # (a copy without its older part: its first commit is not where it began)
    for c in commits:
        if c["first"]:
            out["began"], out["cleared"] = datetime.fromtimestamp(c["at"]).isoformat(timespec="minutes"), cut or c["why"] == store.CLEARED
    for page in store.pages().values():
        where = page.path.relative_to(store.home()).as_posix()
        for first, whole, looked in _lines(page):
            if x := receipt(kept, page.id, whole):          # (code saw it come in: the history can only be read for that)
                if x["learnt"] >= out["since"]:
                    out["lines"].append({"page": page.id, "line": _bare(whole)[0], **{k: x[k] for k in ("said", "learnt", "by")}})
                continue
            c = _from(came, (where, said)) if (where, said := _bare(first)[0]) in put else None
            if not c:
                continue
            line, day = _bare(whole)
            lost = c["first"] and out["cleared"]
            if lost and not since.date().isoformat() <= day <= now.date().isoformat():
                continue
            out["lines"].append({"page": page.id, "line": line, "said": day, "learnt": "" if lost else datetime.fromtimestamp(c["at"]).isoformat(timespec="minutes"),
                                 "by": "" if lost else "the start" if c["first"] else c["by"], **({"looked": looked[0], "finder": looked[1]} if looked else {})})
    out["lines"].sort(key=lambda x: x["learnt"] or x["said"], reverse=True)
    return out
