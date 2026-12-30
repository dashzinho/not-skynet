"""What is said with every AI that is plugged in, kept as it happens and read once a day.

    BRAIN_HOME/conversations/NAME/ID.jsonl        waits for tonight
                                 /read/ID.jsonl   was read
                                 /later/ID.jsonl  was not understood: tried again after a week, or by another reader

A file per conversation, a line per message: {"at": seconds or ISO time, "who": "person" | "ai", "text": ..., "in": folder
worked in, if any}. A tool that keeps its own record has a source (tools/NAME.py), and gather() copies what is new from
it: no AI has a hand in that. Any other tool writes such lines itself. Only what is plugged in is read.

night() reads all of it at the hours that are set, or as soon as the PC is on after one, and after the last of the day puts
the pages in order. It never enters the history. How it went: nights.jsonl, a line of counts each time (health.py)."""
import hashlib
import json
import os
import re
import tempfile
import time
from collections import Counter
from datetime import datetime, timedelta

from . import arrange, checks, computer, feed, found, health, intake, links, lookup, mains, measure, projects, settings, shape, still, store, tend, worker, write
from .keys import hide

MOST = 60_000                   # characters read at once
AGAIN = 600                     # seconds after a reading in which nobody can ask for another
TRIES, WAIT = 5, 900            # only what is wrong with the conversation itself uses up a try
AWAY = (WAIT, 3600, 7200, 14400)        # seconds until the AI is asked again when it does not answer, longer each time
PARTS = ("tend", "still", "arrange", "shape", "mains", "links")          # of the upkeep, in this order
LATER = 7 * 86400               # seconds after which one that was set aside is tried again
HEARD = 20_000                  # messages of a tool that are known again


def folder():
    return store.home() / "conversations"


def _night():
    """A round is what is read in a day and the upkeep that ends it: from, by are where it began and who wrote in it, before
    is the same of the one before it, open and last how far it is, closed when the last one ended. began: when the reading
    that is not done yet did. did: the evening each part of the upkeep was last done for. refused, quiet: how often in a row
    the AI did not answer, and until when it is left alone (not "after": due() takes one far off for a clock put back)."""
    return settings.read("night.json", {"done": 0, "after": 0, "from": "", "by": [], "before": None, "open": False, "last": False, "closed": 0, "began": 0, "did": {}, "refused": 0, "quiet": 0, "tries": {}, "counts": {}, "why": "", "reader": ""})


def _parse(line):
    try:
        o = json.loads(line)
        at = o["at"] if isinstance(o["at"], (int, float)) else datetime.fromisoformat(o["at"]).timestamp()
        time.localtime(at)
        if o["who"] in ("person", "ai", "did", "found") and isinstance(o["text"], str) and o["text"].strip():
            return {"at": at, "who": o["who"], "text": o["text"], "in": str(o.get("in") or ""), **{k: str(o[k]) for k in ("title", "of") if o.get(k)}, **({"own": True} if o.get("own") is True else {})}
    except (ValueError, KeyError, TypeError, OverflowError, OSError):
        pass
    return None


def _lines(text):
    """(not splitlines: it also cuts at signs that may stand in what was said)"""
    return re.findall(r"[^\n]*\n|[^\n]+", text)


def _append(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(text)


def gather():
    """What was said since the last time, from each tool's own record into the folder. One whose record cannot be read does
    not stop the others: what is wrong is kept with it (health.py says so)."""
    write.keep_out()
    for name in feed.load():
        try:
            _gather(name)
            wrong = ""
        except Exception as e:
            wrong = f"{type(e).__name__}: {str(e)[:120]}"
        if wrong != feed.load().get(name, {}).get("trouble", ""):
            with write.lock():
                if at := feed.load().get(name):
                    feed.keep(name, {**at, "trouble": wrong})


def _gather(name):
    """Passwords are left out here."""
    source = feed.source(name)
    more = source is not None
    while more:             # (a source hands over a stretch of each conversation at a time)
        more = False
        at = feed.load().get(name)
        if not at:
            break
        for ident, mark, where, turns in source.turns(at["marks"], at["since"]):
            more, heard, lines, held = True, set(at["heard"]), [], ""
            for t in turns:
                if t["who"] == "unclear":       # (who said it is not known: only that somebody did)
                    at["last"] = {**at.get("last", {}), "unclear": t["at"]}
                    continue
                t = {**t, "text": (hide if t["who"] == "found" else feed.stripped)(t["text"]).encode("utf-8", "replace").decode(), "in": where, **({"title": hide(t["title"])} if t.get("title") else {})}
                if t["who"] == "found" and (held := t.pop("held", "") or not t.get("own") and intake.private(t.get("title", ""), [t["text"]]) or ("" if t["text"].strip() else "empty")):
                    continue
                if t["text"] and feed.ident(t) not in heard:
                    at["heard"].append(feed.ident(t))
                    at["last"] = {**at.get("last", {}), t["who"]: max(t["at"], at.get("last", {}).get(t["who"], 0))}
                    lines.append(json.dumps(t, ensure_ascii=False) + "\n")
            with write.lock():
                if feed.load().get(name, {}).get("since") != at["since"]:        # (unplugged meanwhile)
                    break
                if held:        # (before its mark: with a mark it does not come again)
                    found.account(name, ident, "held", why=held)
                if lines:
                    _append(folder() / name / f"{ident}.jsonl", "".join(lines))
                at["marks"][ident] = mark
                feed.keep(name, at)


def waiting():
    """How many conversations wait to be read."""
    return sum(1 for name in feed.load() for kind in ("jsonl", "reading") for _ in (folder() / name).glob(f"*.{kind}"))


def _hour(now):
    """(the last hour of reading that has come, whether it is the last of its day)"""
    hours = settings.hours()
    come = [h for h in hours if h <= (now.hour, now.minute)]
    day, (hour, minute) = (now, come[-1]) if come else (now - timedelta(days=1), hours[-1])
    return day.replace(hour=hour, minute=minute, second=0, microsecond=0).timestamp(), (hour, minute) == hours[-1]


def _evening(now):
    """The day whose last hour of reading was the latest to come: its upkeep is done once, however often it is read after."""
    return (now if now.timetuple()[3:5] >= settings.hours()[-1] else now - timedelta(days=1)).date().isoformat()


def due(now=None):
    """Whether an hour of reading has come since the last time it was all read."""
    now, n = now or datetime.now(), _night()
    at = now.timestamp()
    if at < n["quiet"] <= at + AWAY[-1]:
        return False
    after, done = (n["after"] if n["after"] <= at + WAIT else 0), (n["done"] if n["done"] <= at else 0)        # (the clock was put back)
    own = _hour(now)[0]        # (first: an hour that is none stops here, before anything is read)
    hour = settings.told_hour(at) or own
    return after <= at and (done < hour and hour > settings.load()["readsAfter"] or n["after"] > 0)


def ask_now():
    """To be read at once, not at the next hour: the program that runs sees it."""
    n = _night()
    if time.time() - n["done"] < AGAIN:
        return write.Done(False, "It was all read a few minutes ago.")
    if not health.running():
        return write.Done(False, "The brain's program is not running.")
    write.put(settings.folder() / "now", "")
    return write.Done(True, "It reads what waits now; that takes a few minutes. See: brain plug")


def asked():
    return (settings.folder() / "now").exists()


def going():
    """For the screen: whether what they said is being read now, or waits for another try, and when all of it was last read."""
    n, now = _night(), time.time()
    return {"talks": asked() or 0 < n["after"] <= now, "stuck": n["after"] > now and not asked(), "last": n["done"]}


def night(tell=print, ask=None):
    """Everything that waits, read, checked and written. What could not be read now is tried again a little later."""
    with write.lock():          # (a brain that is not there now: the night has not been)
        pass
    ask, began, n = ask or worker.ask, time.time(), _night()
    if n["from"] and not write.git("merge-base", "--is-ancestor", n["from"], "HEAD")[0]:       # (forgetting made the history anew)
        n.update({"before": None, "from": write.git("rev-parse", "HEAD")[1], "by": []})
    if not n["after"]:          # (not the second go of the same reading, nor one that was cut off)
        if not n["open"]:
            n.update({"before": _wrote(n), "from": write.git("rev-parse", "HEAD")[1], "by": [], "last": False, "closed": n["closed"] or began})
        n.update({"after": began, "began": began, "open": True, "counts": {}})
    n["by"] = list({*n["by"], *feed.load(), *lookup.SOURCES, tend.BY})
    reader, was = tend._mark(json.dumps([feed.ASK, feed.CHECK, *worker.who()])), n["reader"]
    for name in feed.load():
        _once_more(name, bool(was) and reader != was)
    n["reader"] = reader
    _keep(n)
    asked, failed = checks.run()
    knew, wrote, count, away, wait = {c["q"] for c in asked if c not in failed}, [], Counter(n["counts"]), "", False
    real = ask

    def ask(system, text):
        count.update(calls=1, chars=len(system) + len(text))
        return real(system, text)
    for name, at in feed.load().items():
        for f in _claimed(name) if not away else ():
            key = f"{name}/{f.stem}"
            try:
                pages, out = _read(name, at, f, ask, lambda: n["tries"].pop(key, None))
                count.update(read=1, out=out)
                wrote += pages
                wait = wait or f.with_suffix(".jsonl").exists()     # (what was set aside went first: the rest of that talk is next)
                if out:
                    tell(f"{name}: {out} things left out of a conversation, not proven or not possible")
            except Exception as e:
                why = f"{type(e).__name__}: {str(e)[:120]}"
                if isinstance(e, worker.Unavailable) and not worker.there(ask):
                    away = why
                    tell(f"{name}: a conversation could not be read ({why}), tried again later")
                    break
                tries = n["tries"].get(key, 0) + (not isinstance(e, (write.Busy, OSError)))       # (nothing wrong with the conversation)
                tell(f"{name}: a conversation could not be read ({why}), " + ("set aside" if tries >= TRIES else "tried again later"))
                if tries >= TRIES:
                    n["tries"].pop(key, None)
                    count.update(aside=1)
                    with write.lock():
                        _done(f, getattr(e, "used", 1), "later")
                    wait = wait or f.exists()      # (only this stretch)
                else:
                    n["tries"][key], wait = tries, True
    # (a PC that is never on at the last hour of the day ends its round at another)
    last = n["last"] = n["last"] or _hour(datetime.fromtimestamp(began))[1] or 0 < n["closed"] < began - 30 * 3600
    if settings.load()["looks"] and last:
        try:
            computer.look(tell)
        except Exception as e:      # (another night)
            tell(f"This computer: could not be looked at ({type(e).__name__}: {str(e)[:120]})")
    if last:
        _listed(tell)
        _viewed(tell)
        lookup.nightly(_hour(datetime.fromtimestamp(began))[0], tell)
    if settings.load()["tends"] and last and not away and any(n["did"].get(part) != _evening(datetime.fromtimestamp(began)) for part in PARTS):
        looked, away = _upkeep(tell, ask, n=n)
        count.update(looked=looked, tended=1)
    lost = [c["q"] for c in checks.run()[1] if c["q"] in knew]
    count.update(pages=len(set(wrote)))
    if count["read"] or lost:            # (never what was written: it can be forgotten)
        tell(f"The night: {count['read']} conversations read, {len(set(wrote))} pages written on"
             + (f". {len(lost)} memory questions are no longer answered: see brain check, and brain undo takes the night back" if lost else ""))
    n["counts"] = {k: count[k] for k in ("read", "pages", "out", "aside", "looked", "calls", "chars", "tended")}
    n["refused"] = n["refused"] + 1 if away else 0
    n["quiet"] = began + AWAY[min(n["refused"], len(AWAY)) - 1] if away else 0
    if away or wait:
        n.update({"after": began + WAIT, "why": away or "a conversation is not understood yet"})
    else:
        n.update({"done": began, "after": 0, "why": "", "open": not last, "closed": began if last else n["closed"]})
        for name in feed.load():
            _forget_heard(name)
        settings.note(json.dumps({"at": round(began), **n["counts"], "lost": len(lost), "tended": bool(count["tended"])}), "nights.jsonl")
    _keep(n)
    return count["read"]


def _wrote(n):
    """(where the last round began that wrote something, who wrote in it): a quiet night leaves nothing to take back, and
    does not hide the one before it."""
    for start, by in filter(None, ((n["from"], n["by"]), n["before"])):
        ok, log = write.git("log", "--format=%an%x09%s", f"{start}..HEAD") if start else (False, "")
        if ok and any(who in by and not what.startswith(shape.BACK) for who, _, what in (line.partition("\t") for line in log.splitlines())):
            return [start, by]
    return [n["from"], n["by"]]


def tidy(most, tell=print, ask=None):
    """The upkeep alone, now. undo() then takes this back."""
    _listed(tell)
    n = _night()
    _keep({**n, "before": _wrote(n), "from": write.git("rev-parse", "HEAD")[1], "by": [tend.BY, *lookup.SOURCES], "open": False})
    _viewed(tell)
    return _upkeep(tell, ask, most)[0]


def _listed(tell=lambda line: None):
    """Every project on its one page (projects.py), and the list on each main page (mains.py), as they are now. Not a part of the upkeep: undo() does not take it
    back, as it does not take back what was seen on this computer."""
    try:
        projects.night()
    except Exception as e:      # (another night)
        tell(f"Projects: could not be listed ({type(e).__name__}: {str(e)[:120]})")
    try:
        mains.refresh()
    except Exception as e:
        tell(f"Main pages: their lists could not be kept in step ({type(e).__name__}: {str(e)[:120]})")


def _viewed(tell):
    """What their own view of the projects gains (projects.view) is a change in the groups as any other: made after the
    round began, told, taken back with it, and then not made again. So never before a round, and never by undo()."""
    try:
        if gained := projects.view():
            tell(f"Shape: {', '.join(gained)} in their view of every project")
    except Exception as e:      # (another night)
        tell(f"Projects: their view of them could not be kept in step ({type(e).__name__}: {str(e)[:120]})")


def _upkeep(tell, ask, most=tend.PAGES, n=None):
    """What is of no use goes first; what is left is arranged, but no page this night wrote on: undo could not take that back
    from under new headings. Its turn comes on a night that has nothing new for it. n: the night this is for, which notes
    each part that is done, so that another go does only what is missing. -> (pages looked at, why the AI does not answer)"""
    ask, did, looked, evening = ask or worker.ask, n["did"] if n else {}, 0, _evening(datetime.fromtimestamp(time.time()))

    def arranged():
        ok, wrote = write.git("log", "--format=", "--name-only", f"{_night()['from']}..HEAD")
        if ok:
            arrange.night(ask, tell, {n.rpartition("/")[2].removesuffix(".md") for n in wrote.splitlines()})

    def shaped():
        shape.night(ask, tell)
        try:
            if wider := shape.grow(ask):
                tell(f"Shape: {' and '.join(wider)}, for a better overview")
        except write.Busy:          # (another night)
            pass
    do = {"tend": lambda: tend.night(tell, ask, most), "still": lambda: still.night(ask, tell), "arrange": arranged, "shape": shaped, "mains": lambda: mains.night(ask, tell), "links": lambda: links.night(ask, tell)}
    for part in PARTS:
        if did.get(part) == evening:
            continue
        try:
            done = do[part]()
            looked += done if part == "tend" else 0
        except Exception as e:      # (one part that fails holds up no other)
            looked += getattr(e, "looked", 0)
            tell(f"Upkeep: not all of it was possible, {part} ({type(e).__name__}: {str(e)[:120]})")
            if isinstance(e, worker.Unavailable) and not worker.there(ask):
                return looked, f"the upkeep: {type(e).__name__}: {str(e)[:120]}"
            continue
        did[part] = evening
        if n:
            _keep(n)
    return looked, ""


def _forget_heard(name):
    """The list of what was heard is only as long as it must be: nothing that waits is proven by it any more."""
    with write.lock():
        at, box = feed.load().get(name), folder() / name
        if at and len(at["heard"]) > HEARD and not any(f for kind in ("*.jsonl", "*.reading", "later/*.jsonl") for f in box.glob(kind)):
            feed.keep(name, {**at, "heard": at["heard"][-HEARD:]})


def _once_more(name, other_reader):
    """What was set aside waits again: after a week, or when another AI reads or is asked in another way."""
    for f in (folder() / name / "later").glob("*.jsonl"):
        own = folder() / name / f.name
        try:
            with write.lock():
                if (other_reader or time.time() - f.stat().st_mtime > LATER) and not own.with_suffix(".reading").exists():
                    f.replace(own.with_suffix(".reading"))
        except OSError:
            continue


def _keep(n):
    write.put(settings.folder() / "night.json", json.dumps(n))


def _claimed(name):
    """The files to read, under a name that no tool writes to: what is said meanwhile starts a new one."""
    own = folder() / name
    for f in sorted(own.glob("*.jsonl")):
        mine = f.with_suffix(".reading")
        try:
            with write.lock():
                if not mine.exists():      # (one that could not be read yet goes first)
                    f.rename(mine)
        except OSError:         # a tool is writing in it: the next night
            continue
    return sorted(own.glob("*.reading"), key=lambda f: f.stat().st_mtime)      # the oldest first: the last word counts


def _read(name, at, f, ask, went):
    """One conversation, a stretch at a time. What was read moves on at once, so a stop in between costs one stretch."""
    wrote, out, known = [], 0, set(at["heard"]) if feed.source(name) else None
    while True:
        raw = f.read_bytes()
        lines, take, size, used, day, seen, sent = _lines(raw.decode("utf-8", "replace")), [], 0, 0, None, set(), []
        ours = lambda t: t["at"] >= at["since"] and (known is None or feed.ident(t) in known)
        # (a sheet is handed over whole each time it changed: only its last version here is read)
        firsts = {}             # (a line that is there twice counts where it stood first)
        for i, t in enumerate(map(_parse, lines), 1):
            if t and t["who"] == "found" and t.get("of") and ours(t):
                firsts.setdefault(feed.ident(t), (t["of"], i))
        newest = dict(firsts.values())
        for line in lines:
            t = _parse(line)
            # (a stretch is of one day: "today" must mean it; and of talk or of what was found: one that is not understood does not have the other read again)
            if t and take and (time.localtime(t["at"])[:3] != day or size > MOST or (t["who"] == "found") != (take[-1]["who"] == "found")):
                break
            used += 1
            if not t or t["at"] < at["since"] or feed.ident(t) in seen:
                continue
            if not ours(t):         # (not from the tool's own record: somebody else wrote it here)
                out += 1
                continue
            seen.add(feed.ident(t))
            if t["who"] == "found" and used < newest.get(t.get("of"), 0):
                continue
            take.append(t)
            size += len(t["text"])
            day = time.localtime(t["at"])[:3]
        if take and all(_passing(t["in"]) for t in take):
            take = []
        if take:
            where = next((t["in"] for t in reversed(take) if t["in"]), "")
            still = lambda: feed.load().get(name, {}).get("since") == at["since"] and f.exists() and f.read_bytes() == raw       # (not unplugged, nothing forgotten meanwhile)
            talk = [t for t in take if t["who"] != "found"]
            things = {found.ref(name, t): t for t in take if t["who"] == "found"}       # (of one that came twice, the later)
            try:
                pages, left = feed.learn(name, _before(f, talk[0]["at"]) + talk, where, _once(f, raw, ask or worker.ask, sent), still) if talk else ([], 0)
                became = [found.read(name, t, _around(name, t["at"]), ask, still) for t in things.values()]
            except Exception as e:
                e.used = used
                if isinstance(e, worker.Unclear):       # (only what it answered last is of no use)
                    kept = _answers(f)
                    if sent and kept.pop(sent[-1], None) is not None:
                        write.put(f.with_suffix(".answer"), json.dumps(kept))
                elif not isinstance(e, (write.Busy, worker.Unavailable)):
                    f.with_suffix(".answer").unlink(missing_ok=True)
                raise
            if not still():
                raise write.Busy("it changed while it was read")
            if talk:
                found.account(name, f.stem, "read", said=len(talk), pages=pages, out=left)
            for b in became:
                found.account(name, f.stem, **b)
                pages = pages + b.get("pages", [])
            wrote, out = wrote + pages, out + left
            measure.used((p for p in pages if not re.fullmatch(r"\d{4}-\d\d-\d\d", p)), f.stem)
        elif lines[:used]:
            found.account(name, f.stem, "left", why="nothing of it is new, or it is from a trial")
        with write.lock():
            if f.read_bytes() != raw:
                raise write.Busy("it changed while it was read")
            _done(f, used)
        went()
        if used == len(lines):
            return wrote, out


def _passing(where):
    """Whether that is a folder of the system that is emptied: a trial, or a program at work, not something of theirs."""
    here, temp = (os.path.normcase(os.path.realpath(p)) for p in (where or os.curdir, tempfile.gettempdir()))
    return bool(where) and (here + os.sep).startswith(temp + os.sep)


def _answers(f):
    """What is kept of the answers to a stretch."""
    try:
        was = json.loads(f.with_suffix(".answer").read_text(encoding="utf-8"))
        return was if isinstance(was, dict) else {}
    except (OSError, ValueError):
        return {}


def _once(f, raw, ask, sent=None):
    """The answers to this stretch are kept until all of it is written: after a stop in between it is not read again by
    somebody who would word it differently. What comes after the reading goes by numbers, of lines or of statements: that
    is kept only as the answer to the very same list, as the pages may have changed since. sent: gets which was asked."""
    of, sent = hashlib.sha256(raw).hexdigest(), [] if sent is None else sent

    def asked(system, text):
        which, was = hashlib.sha256((system + (text if sent else "")).encode("utf-8", "replace")).hexdigest(), _answers(f)
        was = was if was.get("of") == of else {"of": of}
        if not sent and which not in was:       # (read anew: what checked the reading before is to other statements)
            was = {"of": of}
        sent.append(which)
        if which not in was:
            was[which] = ask(system, text)
            write.put(f.with_suffix(".answer"), json.dumps(was))        # (it may hold half an emoji)
        return was[which]
    return asked


def _around(name, at, back=3600, on=1800):
    """What was said with a tool about that time, read already or not."""
    out = {}
    for f in (f for kind in ("*.jsonl", "*.reading", "read/*.jsonl") for f in (folder() / name).glob(kind)):
        if f.stat().st_mtime >= at - back:
            for t in map(_parse, _lines(f.read_text(encoding="utf-8", errors="replace"))):
                if t and t["who"] != "found" and at - back <= t["at"] <= at + on:
                    out[feed.ident(t)] = t
    return sorted(out.values(), key=lambda t: t["at"])


def _before(f, at):
    """What each side said last, before this: "yes, that one" means nothing without it. Over midnight that is in another file."""
    path, last = f.parent / "read" / f"{f.stem}.jsonl", {}
    own = [t for t in map(_parse, _lines(path.read_text(encoding="utf-8", errors="replace"))) if t] if path.exists() else []
    silence = getattr(feed.source(f.parent.name), "SILENCE", 0)          # (one that cuts a talk by its silences)
    for t in own or [t for t in _around(f.parent.name, at, silence, 0) if silence and t["at"] < at]:
        if t["who"] in ("person", "ai"):
            last[t["who"]] = {**t, "before": True}
    return sorted(last.values(), key=lambda t: t["at"])


def _done(f, used, to="read"):
    lines = _lines(f.read_bytes().decode("utf-8", "replace"))
    if feed.source(f.parent.name):      # (as it was gathered: cleaned twice, some are no longer known again)
        read = lines[:used]
    else:                               # (one that writes here itself may have left a password in)
        read = [json.dumps({**t, "text": feed.stripped(t["text"])}, ensure_ascii=False) + "\n" for t in map(_parse, lines[:used]) if t]
    _append(f.parent / to / f"{f.stem}.jsonl", "".join(read))
    if lines[used:]:
        write.put(f, "".join(lines[used:]))
    else:
        f.unlink()
    f.with_suffix(".answer").unlink(missing_ok=True)        # (last: after a stop before this it is still needed)
    if to == "read" and f.stem.startswith("sheet-"):        # (an older version of it that was set aside is outdated)
        (f.parent / "later" / f"{f.stem}.jsonl").unlink(missing_ok=True)


def _headed_and_changed(commit):
    """Whether it gave a page headings, or made a main page, and the page is another one now. Git would take them back without a word, and with
    them bring back a line that was taken out since, or leave a new one without its heading. No fact hangs on them: they stay."""
    if not write.git("show", "-s", "--format=%s", commit)[1].startswith((arrange.MARK, mains.MARK)):
        return False
    pages = [p for p in write.git("show", "--format=", "--name-only", commit)[1].splitlines() if p != "index.md"]
    return not write.git("diff", "--quiet", commit, "--", *pages)[0]


def undo():
    """What the last night wrote, taken back whole. The conversations stay in read/."""
    n = _night()
    start, by = _wrote(n)
    write.keep_out()
    with write.lock():
        ok, log = write.git("log", "--format=%H%x09%an%x09%s", f"{start}..HEAD") if start else (False, "")
        own = [(h, what) for h, who, what in (line.split("\t", 2) for line in log.splitlines()) if who in by] if ok else []
        # (what they took back in the groups before this night made any was of a night before: it stays so)
        theirs = [h for i, (h, what) in enumerate(own) if not what.startswith(shape.BACK) or any(w.startswith(shape.MARK) for _, w in own[i + 1:])]
        if not theirs:
            return write.Done(False, "There is nothing of the last night to take back.")
        if not write.git("diff", "--cached", "--quiet")[0]:
            return write.Done(False, "Somebody has changed a page and not finished: try again in a moment.")
        back = [h for h in theirs if not _headed_and_changed(h)]
        if not back:
            return write.Done(False, "The last night only gave headings to pages that were changed again since. They stay.")
        marks = lookup._marks()
        if not write.git("revert", "--no-commit", *back, by="person")[0]:
            write.git("revert", "--abort")
            return write.Done(False, "Some of those pages were changed again since, so nothing was taken back.")
        if write.git("diff", "--cached", "--quiet")[0]:
            write.git("revert", "--quit")
            return write.Done(False, "That was taken back already.")
        write.put(store.home() / "index.md", store.index(store.pages()))
        write.git("add", "-A", "--", "index.md")
        done = write.git("commit", "-q", "-m", f"The last night taken back ({len(back)} changes)", by="person")[0]
        if done:
            _keep({**n, "from": write.git("rev-parse", "HEAD")[1], "before": None})
            tend.undone([h for h in theirs if write.git("show", "-s", "--format=%an", h)[1] == tend.BY])
            lookup.undone(marks)
    if done and store.ALL in store.pages():        # (a project that went with the night goes from the list of them)
        _listed()
    return write.Done(done, f"Taken back: {len(back)} changes." + (" The headings some long pages got stay: these pages were written on since." if back != theirs else "") if done else "The history could not be written.")


def _between(since, until):
    """[(commit, its subject, the groups before it, and after)] of what changed the groups from one commit to another, the
    newest first; None when these are no more (forgetting makes the history anew)."""
    if not all(re.fullmatch(r"[0-9a-f]{40}", c or "") for c in (since, until)) or not write.git("merge-base", "--is-ancestor", since, until)[0]:
        return None
    pages, at = store.pages(), lambda c: store.groups(pages, write.git("show", f"{c}:groups.jsonl")[1])
    lines = [line.split("\t", 2) for line in write.git("log", "--format=%H%x09%an%x09%s", f"{since}..{until}", "--", "groups.jsonl")[1].splitlines()]
    return [(h, what, at(f"{h}~"), at(h)) for h, who, what in lines if who == tend.BY and what.startswith((shape.MARK, shape.SAID, shape.BACK))]


def _learnt(since, until):
    """What came into the brain between two commits and is still there: {"learnt": [the lines, of pages that may be told],
    "private": how many on the others, and on the pages about them and their people, "cleaned": how many lines went}."""
    pages, by, out = store.pages(), feed.load().keys(), {"learnt": [], "private": 0, "cleaned": 0}
    flat = lambda text: " ".join(text.split())
    for line in reversed(write.git("log", "--format=%H%x09%an%x09%s", f"{since}..{until}")[1].splitlines()):
        commit, who, what = line.split("\t", 2)
        name, _, said = what.partition(": ")
        new = name == "New page"
        page = pages.get(said if new else name)
        if not page or page.type in ("log", "system"):
            continue
        if who == tend.BY and re.search(r"\d+ (?:same|replaced|over|useless)\b", said):
            went = re.findall(r"(?m)^-([-*] .+)$", write.git("show", "--format=", "--unified=0", commit, "--", page.path.relative_to(store.home()).as_posix())[1])
            out["cleaned"] += sum(flat(x) not in flat(page.body) for x in went)
        elif who in by and (new or flat(said.removeprefix("now "))[:120] in flat(page.body)):       # (else corrected or taken back since)
            if page.personal or page.type in ("me", "person"):
                out["private"] += 1
            else:
                out["learnt"].append(store.LINK.sub(lambda m: m[1].rpartition("|")[2], f"New: {page.title}, {page.front.get('summary', '')}" if new else f"{page.title}: {said.removeprefix('now ')}"))
    return out


def news(since):
    """What was done since that commit: {"since", "until": now, "lines": [what the brain made of its groups, as it can be
    told], "asked": [what they asked for there]} and what it learnt (_learnt). With no such commit it begins now, with nothing
    to tell."""
    until, pages = write.git("rev-parse", "HEAD")[1], store.pages()
    new = _between(since, until)
    now, out, undone = store.groups(pages), {"lines": [], "asked": []}, False
    for _, what, was, then in new or []:
        undone = undone or what.startswith(shape.BACK)
        # (what was taken back since is not told)
        if not what.startswith(shape.BACK) and not (undone and shape.without(now, *shape.differ(was, then)) == now):
            kind = out["asked" if what.startswith(shape.SAID) else "lines"]
            kind[:0] = [line for line in shape.news(was, then, pages) if line not in kind]
    return {"since": since if new is not None else until, "until": until, **out, **_learnt(since if new is not None else until, until)}


def undo_groups(since="", until=""):
    """What an AI changed in the groups between two commits, or else in the last night, taken back. What the person asked
    for stays, and so do the pages."""
    write.keep_out()
    head = write.git("rev-parse", "HEAD")[1]
    now, since, until = store.groups(store.pages()), since or _wrote(_night())[0], until or head
    changes, shaped, back = _between(since, until), now, []
    if changes is None:
        return write.Done(False, "I cannot tell any more what I changed there. Tell me how you want the group to be.")
    ours = [c for c in changes if c[1].startswith(shape.MARK) and c[2] != c[3]]
    for h, _, was, new in ours:
        less = shape.without(shaped, *shape.differ(was, new))
        back += [h] if less != shaped else []
        shaped = less
    if shaped == now:
        if ours and not any(what.startswith(shape.BACK) for _, what, *_ in _between(since, head) or []):
            return write.Done(False, "Something that came later builds on that, so I left it. Tell me how you want the group to be.")
        return write.Done(False, "There is nothing left of what I changed there to take back.")
    try:
        shape.save(shaped, "without what was changed in them", now, views=True, mark=shape.BACK)
    except write.Busy:
        return write.Done(False, "I am writing in the brain just now. Say it again in a moment.")
    tend.undone(back)
    return write.Done(True, "I took back what I changed in the groups. What you asked for yourself stays." if len(back) == len(ours) else
                      "I took back what I changed in the groups, except where something later builds on it.")
