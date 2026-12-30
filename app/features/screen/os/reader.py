"""What the screen gets to see of the brain. Reads only: the brain's writing side is never imported here."""
import hashlib
import re
from collections import Counter, defaultdict

from brain import health, lately, search, settings, store

DATED = re.compile(r"\s*\((?:from [^()]*, )?(\d{4}-\d\d-\d\d)\)$")
INLINE = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]|\*\*(.+?)\*\*|`([^`]+)`")
ROOM, LEAST = 10, 3         # how many groups the globe shows side by side, each in a colour of its own (COLORS in base.js); and the pages one needs
ITEM = re.compile(r"(\s*)(?:[-*]|\d+\.)\s+(.*)")


def version():
    """Changes whenever a page does, without opening any."""
    marks = []
    for path in (store.home() / "groups.jsonl", store.home() / "links.jsonl", *(p for folder in store.FOLDERS for p in (store.home() / folder).rglob("*.md"))):
        try:
            stat = path.stat()
        except OSError:         # taken away since it was listed, or no groups yet
            continue
        marks.append(f"{path}{stat.st_mtime_ns}{stat.st_size}")
    return hashlib.sha256("\n".join(sorted(marks)).encode()).hexdigest()[:16]


def inline(text, pages):
    """A line in pieces: plain text, {"to", "text"} for a link to a page that exists, {"b"} for bold."""
    out, at = [], 0
    for m in INLINE.finditer(text):
        if m.start() > at:
            out.append(text[at:m.start()])
        at = m.end()
        if m[1]:
            name = m[1].strip()
            out.append({"to": name, "text": m[2] or pages[name].title} if name in pages else m[2] or name)
        else:
            out.append({"b": m[3]} if m[3] else m[4])
    return out + [text[at:]] if at < len(text) else out


def blocks(body, pages):
    """A page's markdown as a list of headings, points, table rows and paragraphs. The title is left out: the screen has it."""
    raw, titled, fenced = [], False, False
    for line in body.split("\n"):
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        item, last = ITEM.fullmatch(line), raw[-1] if raw else None
        if fenced:
            raw.append(["code", line, 0])
        elif not line.strip():
            raw.append(["gap", "", 0])
        elif line.startswith("# ") and not titled:
            titled = True
        elif re.match(r"#{1,6} ", line):
            raw.append(["head", line.lstrip("#").strip(), 0])
        elif line.startswith("|"):
            if not re.fullmatch(r"[|\s:-]+", line):
                raw.append(["row", line.strip().strip("|"), 0])
        elif item:
            raw.append(["point", item[2], len(item[1]) // 2])
        elif last and last[0] in ("point", "text"):         # goes on from the line before
            last[1] += " " + line.strip()
        else:
            raw.append(["text", line.lstrip("> ").strip(), 0])
    out = []
    for kind, text, depth in raw:
        if kind == "gap":
            continue
        if kind == "row":
            out.append({"kind": kind, "cells": [inline(cell.strip(), pages) for cell in text.split("|")]})
            continue
        block = {"kind": kind}
        when = DATED.search(text) if kind == "point" else None
        if when:
            block["when"], text = when[1], text[:when.start()]
        if depth:
            block["depth"] = depth
        block["text"] = [text] if kind == "code" else inline(text, pages)
        out.append(block)
    return out


def plain(pieces):
    return "".join(p if isinstance(p, str) else p.get("text") or p.get("b", "") for p in pieces)


def kind(page):
    """What a page is: as it says, or by its folder where it says nothing the screen knows."""
    known = store.FOLDERS
    return page.type if page.type in known.values() else known[page.path.relative_to(store.home()).parts[0]]


def regions(tree, homes, ties=()):
    """{group: the one it is drawn as}. While the brain is small every group stands for itself, also one that lies in a wider
    one. As it fills up and there are more than there is room for, those in a wider one are drawn as that one again.
    Which one opens first: the one whose parts have the least to do with each other. What is left of one that opens, also its
    small parts, keeps its name and colour.
    tree: {name: the names above it, the widest first}; homes: how many pages lie in each and in none within it; ties: the
    links between pages, each as the two groups its ends lie in."""
    size = lambda n: sum(count for name, count in homes.items() if n in (name, *tree[name]))
    shown = {n for n in tree if not tree[n]}
    drawn = lambda n, some: next((x for x in (n, *reversed(tree[n])) if x in some), n)

    def across(n, into):
        mine = lambda x: x in tree and n in (x, *tree[x])
        return sum(mine(a) and mine(b) and drawn(a, into) != drawn(b, into) for a, b in ties) / size(n)
    while True:
        ways = {}
        for n in shown:
            parts = {x for x in tree if n in tree[x][-1:] and size(x) >= LEAST}
            left = size(n) - sum(map(size, parts))
            if left * 2 < size(n) and (not left or left >= LEAST):         # (no group of a page or two is left over)
                ways[n] = parts | ({n} if left else set())
        ways = {n: into for n, into in ways.items() if not into <= shown and len(shown - {n} | into) <= ROOM}
        if not ways:
            return {n: drawn(n, shown) for n in tree}
        n = min(sorted(ways), key=lambda n: (across(n, ways[n]), -size(n)))
        shown = shown - {n} | ways[n]


START, LOST = "From the start", "Origin not kept"
FROM = {**{n: "Y" + mine[1:] for n, (_, mine) in store.SOURCES.items()}, "papers": "Papers you gave it", "old conversations": "Your older conversations", "the-brain": "This computer", "person": "Your own hand", "upkeep": "The brain itself", "brain": "The brain itself",
        "the start": START, "": LOST}


def week(pages):
    """What came in during the last seven days, by where it is from, the newest first (lately.py): {"wrong", "began", "cleared",
    "total", "from": [{"name", "known", "count", "says", "days": lines of the log, "came": [{"at", "page", "title", and "text", or how many "lines"}]}]}.
    Of a private page, and of what was read in their papers, no word goes to the screen, only how many lines there are: what
    is on it is seen by who opens it."""
    found, out, theirs = lately.week(), {}, settings.private()
    for x in found["lines"]:
        page = pages.get(x["page"])
        if not page:            # (gone or new this very moment)
            continue
        its = out.setdefault(FROM.get(x["by"]) or x["by"].replace("-", " ").title(), {"count": 0, "days": 0, "came": {}})
        its["count"] += 1
        if kind(page) == "log":
            its["days"] += 1
            continue
        private = page.personal or kind(page) in ("me", "person") or not theirs.isdisjoint((x["by"], x.get("finder")))
        at = x["learnt"] or x["said"]
        one = {"at": at, "page": page.id, "title": page.title}
        if private or "looked" in x:            # (one entry for a page and a day)
            its["came"].setdefault((page.id, at[:10], "" if private else x["looked"]), {**one, "lines": 0, **({} if private else {"looked": x["looked"]})})["lines"] += 1
        else:
            its["came"][len(its["came"])] = {**one, "text": inline(x["line"], pages), **({"said": x["said"]} if x["said"] and x["said"] < at[:10] else {})}
    online = 0
    try:
        online = int(settings.read("lookup.json", {})["documents"]["there"]["online"])
    except (OSError, RuntimeError, ValueError, TypeError, KeyError):        # (it reads none of their documents, or its notes are being written)
        pass
    if online and not found["wrong"]:
        out.setdefault(FROM["documents"], {"count": 0, "days": 0, "came": {}})["says"] = f"{online} document{' is' if online == 1 else 's are'} only online and {'is' if online == 1 else 'are'} not read."
    last = lambda x: (not x[1]["count"], x[0] in (START, LOST), not any("text" in c for c in x[1]["came"].values()))       # (the window opens on the first: one with something to read)
    order = sorted(out.items(), key=lambda x: max((c["at"] for c in x[1]["came"].values()), default=""), reverse=True)
    return {**{k: found[k] for k in ("wrong", "began", "cleared")}, "total": sum(x["count"] for x in out.values()),
            "from": [{"name": name, "known": name != LOST, "says": "", **x, "came": list(x["came"].values())} for name, x in sorted(order, key=last)]}


class Brain:
    """The pages, read again only when one has changed."""

    def __init__(self):
        self.version, self.pages, self.near, self.drawn, self.listed = None, {}, {}, {}, {}

    def fresh(self):
        now = version()
        if now != self.version:
            pages, near, listed = store.pages(), defaultdict(set), set()
            for page in pages.values():
                for target in page.ties:
                    if target in pages and target != page.id and store.SELF not in (page.id, target):
                        near[page.id].add(target)
                        near[target].add(page.id)
                if page.id in store.LISTS:       # (a list the program keeps leads to what it names, and ties nothing together)
                    listed |= {(page.id, n) for n in {*page.ties} - {*store.said(page).ties} if n in pages and page.id not in pages[n].ties}
            self.drawn = defaultdict(dict)
            for (a, b), x in store.linked(pages).items():       # (what no page says, but the brain found or they said)
                if store.SELF not in (a, b):
                    self.drawn[a][b] = self.drawn[b][a] = x["why"]
                    near[a].add(b)
                    near[b].add(a)
                    listed -= {(a, b), (b, a)}
            self.listed = defaultdict(set)
            for a, b in listed:
                self.listed[a].add(b)
                self.listed[b].add(a)
            self.pages, self.near, self.version = pages, near, now
        return self

    def latest(self, page):
        """The newest dated point of a page; of a day, the last thing noted."""
        if kind(page) == "log":
            points = [b for b in blocks(page.body, self.pages) if b["kind"] == "point"]
            return plain(points[-1]["text"]) if points else ""
        dated = [b for b in blocks(page.body, self.pages) if b.get("when")]
        return plain(max(dated, key=lambda b: b["when"])["text"]) if dated else ""

    def map(self):
        """Every page in a few words, what it is linked to, the closest of the groups the brain has it in, the one that is
        drawn as, and those around that."""
        shape = store.groups(self.pages)
        its = lambda p: sorted((n for n, g in shape.items() if p in g["pages"]), key=lambda n: ("view" in shape[n], p not in shape[n].get("theirs", {}).get("pages", ()), len(shape[n]["pages"]), n))
        tree = {name: above for above, name in store.nested(shape) if "view" not in shape[name]}        # (a view lights its pages up where they are)
        def closest(p):         # (the smallest within the one they put it in themselves, if they did)
            first = next((n for n in its(p) if n in tree), "")
            return max((n for n in its(p) if n in tree and first in (n, *tree[n])), key=lambda n: len(tree[n]), default="")
        home = {p: closest(p) for p in self.pages}
        drawn = {"": "", **regions(tree, Counter(filter(None, home.values())), [(home[p], home[n]) for p, its_ in self.near.items() for n in its_ - self.listed.get(p, set()) if p < n and p in home and n in home])}
        return {"version": self.version, "pages": [
            {"id": p.id, "title": p.title, "type": kind(p), "group": home[p.id], "within": drawn[home[p.id]], "around": list(tree.get(drawn[home[p.id]], ())), "groups": its(p.id), "summary": p.front.get("summary", ""), "updated": p.front.get("updated", ""),
             "personal": p.personal, "points": sum(b["kind"] == "point" for b in blocks(p.body, self.pages)),
             "latest": self.latest(p), "near": sorted(self.near.get(p.id, ())), **(dict(zip(("parts", "parent"), store.over(p))) if p.main else {}), "listed": sorted(self.listed.get(p.id, ())), "list": p.id in store.LISTS, "drawn": self.drawn.get(p.id, {})} for p in self.pages.values()]}

    def page(self, name):
        p = self.pages.get(name)
        return p and {"id": p.id, "blocks": blocks(p.body, self.pages)}

    def plugs(self):
        """What is plugged in, each as {"name", "says", "wrong"}, when it reads, and what else is wrong. It must never stop
        the screen."""
        try:
            s = health.state()
        except (OSError, RuntimeError, ValueError, TypeError, KeyError) as e:
            return {"plugs": [], "reads": "", "wrong": [f"The brain's own notes cannot be read ({type(e).__name__})"]}
        each = [{"name": p["name"].replace("-", " ").title(), "wrong": p["wrong"],
                 "says": " \u00b7 ".join([f"heard {health.when(p['heard'])}" if p["learns"] else "not learnt from", f"looked {health.when(p['asked'])}" if p["asked"] else "has not looked yet", *(["may act"] if p.get("acts") else [])])} for p in s["plugs"]]
        of_one = [f"{p['name']}: {p['wrong']}" for p in s["plugs"] if p["wrong"]]
        return {"plugs": each, "reads": f"Last read {health.when(s['done'])}, {f"next {health.when(s['next'])}" if s['next'] else 'switched off'}", "wrong": [w[0].upper() + w[1:] for w in s["wrong"] if w not in of_one]}

    def search(self, words, most=8):
        """The best pages for some words, each with the piece that holds them."""
        named = search.called(words)        # (a page called so first: a main page answers nothing, and is what they look for here)
        out = {p.id: {"id": p.id, "text": p.front.get("summary", "")} for p in self.pages.values() if p.main and named and named == search.called(p.title)}
        for hit in search.search(words, k=most * 2, all_pages=self.pages):
            if hit["page"] not in out and len(out) < most:
                out[hit["page"]] = {"id": hit["page"], "text": self._line(hit["text"], words)}
        return list(out.values())

    def _line(self, text, words):
        wanted = set(search.words(words))
        lines = [plain(b["text"]) for b in blocks(text, self.pages) if b["kind"] in ("point", "text")] or [""]
        return max(lines, key=lambda line: len(wanted & set(search.words(line))))[:200]
