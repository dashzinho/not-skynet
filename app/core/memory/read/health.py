"""How the brain is: what is plugged into it and when each was last heard, how the last reading went and when the next one
is, and what is wrong, in plain words. One place says it, for `brain check`, an AI that asks for the status, the doctor and
the screen. It only looks, at times and counts, never at anything that was said."""
import json
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from . import files, settings, store

SILENT = 3 * 86400              # seconds a tool works on without a word of theirs being understood
STUCK = 36 * 3600               # seconds after which a reading that does not end is told


def _count(name, *kinds):
    return sum(1 for kind in kinds for _ in (store.home() / "conversations" / name).glob(kind))


def plugs():
    """[{"name", "learns", "heard", "there", "asked", "waits", "aside", "wrong"}], the times in seconds or 0. learns: the
    brain is given what is said there; there: it last started the plug; asked: it last looked something up; acts: it may hand
    things over to be done (gate.py)."""
    fed, seen, out = settings.read("feed.json", {}), settings.read("plugs.json", {}), []
    acts = settings.acting()
    for name in sorted({*fed, *seen} - {"outside"}):          # (no AI: changes from outside, outside.py)
        at, saw = fed.get(name), seen.get(name) or {}
        last = (at or {}).get("last", {})
        if at is not None and not last:         # (one that writes them here itself)
            box = store.home() / "conversations" / name
            last = {"person": max((f.stat().st_mtime for kind in ("*.jsonl", "*.reading", "read/*.jsonl") for f in box.glob(kind)), default=0)}
        its = {"name": name, "learns": at is not None, "heard": last.get("person", 0), "there": saw.get("there", 0), "asked": saw.get("asked", 0),
               "waits": _count(name, "*.jsonl", "*.reading") if at else 0, "aside": _count(name, "later/*.jsonl") if at else 0, "wrong": "", "acts": name in acts}
        source = f"tools/{name.replace('-', '_')}.py" in files()       # (its record itself says when it is not understood)
        if at and at.get("trouble"):
            its["wrong"] = f"its record cannot be read ({at['trouble']})"
        elif at and (last.get("unclear", 0) - max(last.get("person", 0), at.get("since", 0)) > SILENT or not source and its["asked"] - max(last.get("person", 0), last.get("ai", 0), at.get("since", 0)) > SILENT):
            its["wrong"] = "it is used, but nothing you say there is understood any more"
        elif at and not source and not (its["waits"] or last.get("person") or _count(name, "read/*.jsonl")):
            its["wrong"] = "the brain has no way to its conversations yet, so it learns nothing there"
        out.append(its)
    return out


def running():
    """Whether the program that does it all is on: it holds a lock while it is (__main__.py)."""
    if not (settings.folder() / "run.lock").exists():
        return False
    with settings.only(settings.folder() / "run.lock") as idle:
        return not idle


def nights(most=30):
    """The last readings, the newest at the end: {"at", "read", "pages", "out", "looked", "aside", "lost", "tended",
    "calls", "chars"}: the last two are what the AI was asked in it, how often and how much."""
    path, out = settings.folder() / "nights.jsonl", []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[-most:] if path.exists() else []:
        try:
            out.append({**json.loads(line)})
        except (ValueError, TypeError):
            continue
    return out


def became(days=30):
    """[what became of each thing that was read], the newest at the end (found.account)."""
    path = settings.folder() / "account.jsonl"
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else []:
        try:
            x = json.loads(line)
            out += [x] if x["at"] > time.time() - days * 86400 and x["id"] and x["became"] else []
        except (ValueError, KeyError, TypeError):       # (cut off by a stop)
            continue
    return out


def lost():
    """How many things that were handed over neither wait nor have a line that says what became of them. It must be none."""
    told = {x["id"] for x in became(36500)}
    return sum(1 for name, at in settings.read("feed.json", {}).items()
               for i in {i for i in at.get("marks", {}) if i.startswith(("sheet-", "report-"))} - told - {f.stem for f in (store.home() / "conversations" / name).rglob("*.*")})


def state(now=None):
    now = now or datetime.now()
    n, its, last = settings.read("night.json", {}), plugs(), (nights(1) or [None])[0]
    hours = [now.replace(hour=h, minute=m, second=0, microsecond=0) for h, m in settings.hours()]
    wrong = [f"{p['name']}: {p['wrong']}" for p in its if p["wrong"]]
    if not running():
        wrong.append("the brain's program is not running, so nothing new is learnt")
    elif not settings.resting() and n.get("after") and now.timestamp() - (n.get("began") or now.timestamp()) > STUCK:
        wrong.append(f"the conversations could not all be read since {when(n['began'], now)}: {n.get('why') or 'it was stopped each time'}")
    if not (store.home() / ".git").exists():
        wrong.append(f"{store.home()} is not there or has no history, so nothing is read or written")
    if n_lost := lost():
        wrong.append(f"{n_lost} things were handed over, and what became of them is not known")
    box = store.home() / "conversations"
    left = [d.name for d in sorted(box.iterdir()) if d.is_dir() and any(d.glob("*.jsonl")) and d.name not in {"outside", *(p["name"] for p in its if p["learns"])}] if box.is_dir() else []
    if left:
        wrong.append(f"conversations with {', '.join(left)} wait, but it is not plugged in")
    return {"plugs": its, "last": last, "done": n.get("done", 0), "next": 0 if settings.resting() else min([h for h in hours if h > now] or [hours[0] + timedelta(days=1)]).timestamp(), "wrong": wrong}


def counts(now=None):
    """How it stands, for a screen that shows it: numbers and yes or no, and who reads. No name of a page, a paper or a
    folder is in it, and nothing that was said; nothing is written for it."""
    from . import checks, intake, lookup, shape       # (only here, as in text())
    s, set_, everything = state(now), settings.load(), store.pages()
    last, (who, leaves), (asked, failed) = s["last"], lookup.reader(), checks.run()
    groups = shape.subjects(store.groups(everything))
    return {"running": running(), "next": s["next"],
            "last": last and {"at": last.get("at", 0), "read": last.get("read", 0), "pages": last.get("pages", 0), "tidied": last.get("looked", 0) if last.get("tended") else 0},
            "papers": {"on": bool(set_["papers"]), "filed": sum(i.get("state") == "filed" for _, i in intake.items(intake.files())), "held": len(intake.items(intake.held()))}, "looks": {"on": bool(set_["looks"])},
            "reader": {"name": who, "leaves": leaves, "meanwhile": bool(set_["meanwhile"])},
            "pages": {"all": len(everything), "personal": sum(p.front.get("personal") == "true" for p in everything.values()), "projects": sum(p.type == "project" for p in everything.values())},
            "groups": {"all": len(groups), "lived": len(shape.lived(groups, shape.life(everything)))},         # (lived: their conversations or their word speak for it)
            "check": {"asked": len(asked), "answered": len(asked) - len(failed)}}


def when(at, now=None):
    if not at:
        return "never"
    now, t = now or datetime.now(), datetime.fromtimestamp(at)
    gone = now.timestamp() - at
    if 0 <= gone < 120:
        return "just now"
    return f"{t:%H:%M}" if t.date() == now.date() else f"{t:%d %b %H:%M}"


def text(s=None, now=None):
    """[lines] as a person reads them."""
    from . import lookup        # (only here: it can write, and the screen, which asks for the state, must not even know how)
    s, now, (reads, bad) = s or state(now), now or datetime.now(), lookup.text()
    out = [f"{p['name']}: " + "; ".join([f"learns from it, last heard {when(p['heard'], now)}" if p["learns"] else "does not learn from it",
                                         f"looked something up {when(p['asked'], now)}" if p["asked"] else f"connected {when(p['there'], now)}, has not looked anything up yet" if p["there"] else "has not been in the brain yet",
                                         *(["may hand things over to be done"] if p["acts"] else []), *([f"{p['waits']} waiting"] if p["waits"] else []), *([f"{p['aside']} set aside, tried again later"] if p["aside"] else [])]) for p in s["plugs"]] or ["Nothing is plugged in: brain plug claude-code"]
    last = s["last"]
    out.append((f"Last read {when(last['at'], now)}: {last.get('read', 0)} conversations, {last.get('pages', 0)} pages written on" + (f", {last.get('looked', 0)} looked after" if last.get("tended") else "") if last else f"Last read {when(s['done'], now)}")
               + (f". Next at {when(s['next'], now)}." if s["next"] else ". Switched off: it reads only when asked."))
    out += reads
    things = Counter(x["became"] for x in became() if x["became"] != "read")
    if things:
        out.append("What your AIs found, in 30 days: " + ", ".join(f"{n} {k}" for k, n in things.items()) + ". Each one: brain account")
    return out + [f"WRONG: {w}" for w in [*s["wrong"], *bad]]
