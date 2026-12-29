"""Not Skynet, the assistant that comes with this brain: spoken to, or typed to. It keeps a record of its own, a file a day,
brain/raw/YYYY-MM-DD.jsonl in its folder, a line of JSON for each thing said. One conversation is what was said with no more
than half an hour of silence. Theirs is only what the assistant signed as said by them: what came from a tap on the screen or
from another program is nobody's word, and what its own tests said was not said.

A mark is the time and the number of the last thing read, looked at for the whole day: when something was forgotten, a
conversation may begin later than it did, and be called something else."""
import hashlib
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

SILENCE = 30 * 60
SETTLED = 60                    # seconds a sheet must have stopped changing
MOOD = re.compile(r"^\s*\[[a-z ]{2,20}\]\s*")          # how a line is to be said
MOST = 60_000                   # characters handed over at once
DAY = re.compile(r"\d{4}-\d\d-\d\d")
HOME = "the assistant's folder"    # (kept with the marks: the program that reads later is not started by the assistant)
_nothing_new = {}


def _places():
    """where it is, today's name first: shared with the pages, but for the last, a folder of its own until 29 Dec 2026"""
    return [Path.home() / d for d in ("not-skynet-brain", "Brain", ".notskynet")]


def _lives():
    return next((d for d in _places()[:-1] if (d / "self" / "settings" / "instance.json").is_file()), None)


def home():
    # (the same rule as core/engine/settings/notskynet_paths.py: what is made again at an older place later is not it)
    given, lives, was = os.environ.get("NOTSKYNET_HOME"), _lives(), _places()[-1]
    return Path(given) if given and not (lives and Path(given) != lives and Path(given) in _places()[1:]) else lives or was


def own(at):
    """what is his in that folder: his record, sheets and goals"""
    return Path(at) / ("self" if (Path(at) / "self").is_dir() else "brain")


def rooms():
    """the folders it works in by itself, today's and those of before each move (never the pages beside them)"""
    at, (*ones, was) = home(), _places()
    return [own(at), at / "state", was, *(d / part for d in ones for part in ("self", "state"))] + ([at] if at not in ones else [])


def _where(marks):
    """the folder the marks were made in; it may have been moved since"""
    at = Path(marks.get(HOME) or home())
    if at in _places():      # (it moved; what a stray program makes there again is not it)
        return _lives() or home()
    return at if own(at).is_dir() else home()


def _days(at):
    return sorted(f for f in (own(at) / "raw").glob("*.jsonl") if DAY.fullmatch(f.stem))


def now():
    marks = {HOME: str(home())}
    for f in _days(home()):
        said = _read(f)
        if said:
            marks[f.stem.replace("-", "")] = [max(t["at"] for t in said), max(t["n"] for t in said)]
    return marks


def _sheets(marks, since):
    """What he looked up and noted, whole, each time it changed and has been left alone for a minute."""
    held = None
    for f in sorted((own(_where(marks)) / "sheets").glob("*.md")):
        try:
            at, text = f.stat().st_mtime, f.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
        except OSError as e:        # (as in turns: the others first)
            held = e
            continue
        head = re.match(r"(?s)---\s*\n(.*?)\n---\s*(?:\n|$)", text)
        summary = re.search(r"(?m)^summary:[ \t]*(.+)$", head[1] if head else "")
        # (neither its name nor its words in the marks: they would outlive a forgetting)
        ident, mark = f"sheet-{_hash(f.stem)}", _hash(text)
        if at >= since and time.time() - at > SETTLED and marks.get(ident) != mark:
            yield ident, mark, "", [{"at": at, "who": "found", "of": ident, "title": re.sub(r"[-_]+", " ", f.stem).strip().capitalize() + (": " + summary[1].strip().strip("\"'") if summary else ""), "text": text[head.end():] if head else text}]
    if held:
        raise held


def _goals(marks, since):
    """What they are working towards, as the assistant keeps it with them: handed over whole when it changed, like a sheet.
    What is open comes first: a very long list is cut at its end."""
    f, ident = own(_where(marks)) / "tracking" / "goals.json", f"sheet-{_hash('tracking/goals')}"
    try:
        at, goals = f.stat().st_mtime, json.loads(f.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return
    day, out = lambda t: f"{datetime.fromtimestamp(t):%Y-%m-%d}", []
    for g in goals if isinstance(goals, list) else ():
        try:
            state, log = g.get("status", "open"), g.get("log") or []
            some = [f"### {g['title']}", f"- {state.capitalize()}, set on {day(g['added'])}" + (f", {state} since {day(g['closed'])}" if state != "open" and g.get("closed") else "")]
            some += [f"- {label}: {g[k]}" for k, label in (("why", "Why"), ("measure", "Told by"), ("target", "Target"), ("by", "By"), ("next", "Their next step"), ("mine", "What the assistant does for it")) if g.get(k)]
            some += [f"- {day(e['t'])}: {e['text']}" + (f" ({e['value']:g})" if "value" in e else "") for e in log[-12 if state == "open" else -2:]] + [""]
            out.append((state != "open", -float(g.get("closed") or g["added"]), some))
        except (KeyError, TypeError, ValueError, AttributeError, OSError, OverflowError):
            continue
    text = "\n".join(line for *_, some in sorted(out, key=lambda x: x[:2]) for line in some).strip() or ("No goals are set now." if ident in marks and goals == [] else "")
    if text and at >= since and time.time() - at > SETTLED and marks.get(ident) != _hash(text):
        yield ident, _hash(text), "", [{"at": at, "who": "found", "of": ident, "own": True, "title": "Goals: what they are working towards, and how it goes", "text": text}]


def _hash(text):
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:12]


def turns(marks, since):
    where, held = _where(marks), None
    if not (own(where) / "raw").is_dir():
        raise FileNotFoundError("the assistant's folder is not where it was")
    for f in _days(where):
        day = f.stem.replace("-", "")
        read = [m for ident, m in marks.items() if ident.startswith(day)]
        at, n = max((m[0] for m in read), default=0), max((m[1] for m in read), default=0)
        try:
            st = f.stat()
            same = (st.st_mtime_ns, st.st_size, at, n, since)
            if st.st_mtime < since - 2 or _nothing_new.get(f) == same:
                continue
            said = _read(f)
        except OSError as e:    # held by another program: the others first, and it is told if it stays so
            held = e
            continue
        some = False
        for t in said:
            if t["who"] == "found" and t["at"] >= since and t["of"] not in marks:
                some = True
                yield t["of"], 1, "", [{k: t[k] for k in ("at", "who", "text", "title", "of", "held")}]
        for talk in _conversations(said):
            # (either is enough: after something was forgotten a number can be given out again, and a clock can be put back)
            new = [t for t in talk if (t["at"] > at or t["n"] > n) and t["at"] >= since]
            if not new:
                continue
            some, size, take = True, 0, []
            for t in new:
                if size > MOST:
                    break
                take.append(t)
                size += len(t["text"])
            ident = f"{day}-{datetime.fromtimestamp(talk[0]['at']):%H%M}"
            yield ident, [max(at, *(t["at"] for t in take)), max(n, *(t["n"] for t in take))], "", [{k: t[k] for k in ("at", "who", "text")} for t in take]
            if len(take) < len(new):        # (the rest of the day after the rest of this one: a mark is for the whole day)
                break
        if not some:
            _nothing_new[f] = same
    for some in (_goals, _sheets):
        try:
            yield from some(marks, since)
        except OSError as e:        # (the others first)
            held = held or e
    if held:
        raise held


def _read(f):
    out = []
    for line in f.read_bytes().split(b"\n")[:-1]:      # (the last one is still being written, or nothing)
        try:
            o = json.loads(line)
            text, more = str(o.get("text") or ""), {}
            if o["kind"] == "turn" and o.get("via") != "bench":
                who = "ai" if o["role"] != "user" else "did" if o.get("via") else "person" if o.get("sig") else "unclear"
                text = MOOD.sub("", text) if who == "ai" else f"asked for by a press or a program: {text[:300]}" if who == "did" else text
            elif o["kind"] == "page" and o.get("title"):
                who, text = "did", f"showed a page: {o['title']}"
            elif o["kind"] == "event" and o["what"] == "done":
                who = "did"
            elif o["kind"] == "event" and o["what"] == "report":
                who, more = "found", {"title": str(o.get("title") or ""), "held": str(o.get("held") or ""), "of": f"report-{_hash(str(o['of']) + text)}"}
            else:
                continue
            out.append({"at": datetime.fromisoformat(o["at"]).timestamp(), "n": int(o["id"].rpartition("-")[2]), "who": who, "text": text, **more})
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return out


def _conversations(said):
    talks, last = [], None
    for t in said:
        if t["who"] == "found":
            continue
        if last is None or t["at"] - last > SILENCE:
            talks.append([])
        last = t["at"]
        if t["text"].strip():
            talks[-1].append(t)
    return [t for t in talks if t]
