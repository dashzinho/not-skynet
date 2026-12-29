"""Whether one shape of the brain is better than another. A shape is {name of a group: the pages in it}; a page may be in
several groups or in none, and a group may lie within another.

What it goes by is use, not taste. Pages that come up in one conversation belong together, so a good shape foretells the
others from some of them: `surprise` is how many bits it takes to name a page, given the rest of its conversation and the
shape. One group of everything foretells nothing, a group for each page neither, and chance groups cost more than none.
A shape is only ever judged by conversations it was not made from, and only a clear gain counts (`clearly`)."""
import json
import math
import os
import time
from collections import defaultdict

from . import settings
from .search import ready, search

STRAY = 0.3             # how often a conversation goes to a page that has nothing to do with the others
DEEP = 5                # passages an answer is looked for in
SURE = 8.0              # bits a new shape has to save in all: what was seen is then 2^8 times as likely with it as without
LATELY = 300            # conversations that count, the newest: a life changes, and its shape with it
MANY = 12               # pages: a conversation that went through more of them says nothing about what belongs together
FEW = 12                # conversations below which nothing is judged
DAYS = 30               # for which it is kept how often an AI looked in vain


def surprise(shape, uses, pages):
    """[bits per page, for each use]. A use is the set of pages that came up together."""
    inside = defaultdict(list)
    for group in shape.values():
        for page in group:
            inside[page].append(group)
    out = []
    for use in uses:
        bits = 0.0
        for page in use:
            others = use - {page}
            any_page = 1 / (len(pages) - len(others))
            votes = [(1 / len(group - others) if page in group else 0.0) for other in others for group in inside[other] if group - others]
            silent = sum(not any(group - others for group in inside[other]) for other in others)      # (a page in no group says nothing)
            told = (sum(votes) + silent * any_page) / (len(votes) + silent)
            bits -= math.log2(STRAY * any_page + (1 - STRAY) * told)
        out.append(bits / len(use))
    return out


def clearly(before, after):
    """Whether the second of two lists of costs, one for each use, is lower by more than chance would make it. The bits
    add up, so a small group is judged by the few conversations it is in, and no single one may decide it."""
    gains = [b - a for b, a in zip(before, after)]
    return len(gains) >= FEW and sum(gains) - max(gains) > SURE


def answers(checks, all_pages, shape=None):
    """For each memory question, how high the answer stands: 1 at the top, 1/2 second, 0 not among the first."""
    items, out = ready(all_pages, shape), []
    for c in checks:
        expect = c["expect"] if isinstance(c["expect"], list) else [c["expect"]]
        hits = (f"{h['page']}\n{h['text']}".lower() for h in search(c["q"], DEEP, items=items))
        out.append(next((1 / n for n, text in enumerate(hits, 1) if any(e.lower() in text for e in expect)), 0.0))
    return out


# ---------- what is known of its use ----------
def _path():
    return settings.folder() / "used.jsonl"


def used(pages, talk):
    """These came up together, in the conversation of this name. Only names are kept, on this PC."""
    pages = sorted(set(pages))
    if pages:
        settings.folder().mkdir(parents=True, exist_ok=True)
        with open(_path(), "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": round(time.time()), "talk": talk, "pages": pages}, ensure_ascii=False) + "\n")


def seen(name, *what, vain=False):
    """An AI started its plug ("there") or looked something up ("asked"): only when, for `brain check` and the screen. vain:
    it found nothing or hardly an answer, and that is one more for today. What it asked is not kept."""
    if name in ("", "person", "check"):
        return
    path = settings.folder() / "plugs.json"
    fresh = path.with_name(f"plugs.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(5):
            with settings.only(path.with_suffix(".lock")) as mine:
                if mine:
                    every = settings.read("plugs.json", {})
                    its, day = every.get(name) or {}, time.strftime("%Y-%m-%d")
                    now = {**its, **{w: round(time.time()) for w in what}}
                    if vain:
                        days = its["vain"] if isinstance(its.get("vain"), dict) else {}
                        now["vain"] = dict(sorted({**days, day: days.get(day, 0) + 1}.items())[-DAYS:])
                    fresh.write_text(json.dumps({**every, name: now}), encoding="utf-8")
                    return os.replace(fresh, path)
            time.sleep(0.02)
    except (OSError, RuntimeError):         # (it is only a note: no answer waits for it)
        fresh.unlink(missing_ok=True)


def _lines():
    """The conversations. What an AI opened over the plug was noted here until 26 Dec 2026 (mcp.py): it does not count, and a
    plug that was started before that and still runs may add some."""
    return [x for x in _path().read_text(encoding="utf-8", errors="replace").splitlines() if '"talk": "looked up ' not in x] if _path().exists() else []


def heard():
    """How much was ever noted: `uses` holds only the newest, so by their number nobody sees that there are new ones."""
    return len(_lines())


def uses(all_pages):
    """[(when, pages that came up together)], the newest last, of the pages that are still there. One conversation is one of
    them, in however many stretches it was read: a long one does not decide more than a short one. One that went through
    more than MANY pages in all counts by its largest stretch that did not."""
    talks = {}
    for line in _lines():
        try:
            u = json.loads(line)
            at, there = float(u["at"]), {p for p in u["pages"] if p in all_pages}
            _, every, best = talks.get(str(u["talk"]), (0, set(), set()))
            talks[str(u["talk"])] = (at, every | there, max(best, there if len(there) <= MANY else set(), key=len))
        except (ValueError, KeyError, TypeError):
            continue
    out = [(at, u) for at, every, best in talks.values() if len(u := every if len(every) <= MANY else best) > 1]
    return sorted(out, key=lambda x: x[0])[-LATELY:]
