"""The pages of the brain, as files. A page is markdown with a front matter; its name is its id.

    BRAIN_HOME (default ~/not-skynet-brain/wiki, or ~/Brain/pages where that is there) / me people organisations projects documents topics systems log / ID.md
"""
import hashlib
import json
import os
import re
from dataclasses import dataclass, replace
from pathlib import Path

FOLDERS = {"me": "me", "people": "person", "organisations": "organisation", "projects": "project",
           "documents": "document", "topics": "topic", "systems": "system", "log": "log"}
LINK = re.compile(r"\[\[([^\]|#]+)(?:[|#][^\]]*)?\]\]")
REQUIRED = ("type", "summary", "updated", "from")
NAMES = ("wiki", "pages")       # what the folder of the pages is called, today's first


def home(named=None) -> Path:
    """The folder of the pages: ~/not-skynet-brain/wiki, with the settings beside it (settings.py). Until 29 Dec 2026 it was
    ~/Brain/pages, and before that ~/Brain itself: one that is there goes on so. BRAIN_HOME (or named) may name the pages or the
    folder they are in; home("") is where they usually are."""
    named = os.environ.get("BRAIN_HOME") if named is None else named
    for root in [Path(named)] if named else [Path.home() / "not-skynet-brain", Path.home() / "Brain"]:
        for at in (*(root / n for n in NAMES), root):
            if (at / "me").is_dir():
                return at
    return Path(named) if named else Path.home() / "not-skynet-brain" / "wiki"


def beside():
    """What lies beside the pages and is none of them: the settings, by both their names, the assistant's own part of the folder,
    and the program an older version put there."""
    at = home()
    return [at.parent / d for d in ("learning", "settings", "engine", "self", "state")] if at.name.lower() in NAMES else []


@dataclass
class Page:
    id: str
    path: Path
    front: dict
    body: str

    @property
    def type(self):
        return self.front.get("type", "")

    @property
    def personal(self):
        """What is not told unasked. Each day of the log is: any line of it may come from a page that is."""
        return self.front.get("personal") == "true" or self.type == "log"

    @property
    def main(self):
        """Whether it stands over all there is on one thing, with a list of it that the program keeps (mains.py)."""
        return self.front.get("main") == "true"

    @property
    def title(self):
        m = re.search(r"(?m)^#\s+(.+)$", self.body)
        return m[1].strip() if m else self.id

    @property
    def links(self):
        return list(dict.fromkeys(m.strip() for m in LINK.findall(self.body)))

    @property
    def ties(self):
        """The pages it says something about: a line that only lists others (More: [[a]], [[b]], [[c]]) ties nothing together."""
        return list(dict.fromkeys(name for line in self.told for name in line))

    @property
    def told(self):
        """The pages named in each line that says something about them."""
        lists = lambda line: len(LINK.findall(line)) > 2 and len(re.findall(r"\w+", LINK.sub("", line))) < 3
        return [[m.strip() for m in LINK.findall(line)] for line in self.body.splitlines() if not lists(line)]


def split_front(text: str):
    """(front matter as {key: text or list}, the rest). One line per key: that is all a page needs."""
    text = text.lstrip("\ufeff").replace("\r\n", "\n")
    if not text.startswith("---\n"):
        return {}, text
    head, mark, body = text[4:].partition("\n---\n")
    if not mark:
        return {}, text
    front = {}
    for line in head.split("\n"):
        key, colon, value = line.partition(":")
        value = value.strip()
        if colon and re.fullmatch(r"[a-z_]+", key):
            listed = value.startswith("[") and value.endswith("]")
            front[key] = [v.strip() for v in value[1:-1].split(", ") if v.strip()] if listed else value
    return front, body


def pages() -> dict:
    """Every page by id. A second page with a name that is taken goes by its folder too ("people/sam"): `problems` says
    so, and everything else still works."""
    out = {}
    for folder in FOLDERS:
        for path in sorted((home() / folder).rglob("*.md")):
            try:
                front, body = split_front(path.read_text(encoding="utf-8", errors="replace"))
            except OSError:      # held open by another program, or a folder named like a page: the others are still read
                continue
            name = path.stem if path.stem not in out else path.relative_to(home()).with_suffix("").as_posix()
            out[name] = Page(name, path, front, body)
    return out


# what an AI looked up, on a page: found.py writes it anew with each version, and nobody else touches it
LOOKED = re.compile(r"(?ms)^## Looked up: [^\n]*\n+Looked up by (?P<by>\S+) on (?P<when>\S+ \S+), not said by the person \(ref (?P<ref>[0-9a-f]{12})\)\.\n.*?(?=^## |\Z)")


def _sources(folder=Path(__file__).resolve().parents[3] / "features" / "sources"):
    """{name: (its module, what it is called to them)} of what the brain may read by itself (lookup.py), in their order. Each says it in
    a line of its own (documents.py), which is looked for here and not run. Only the product's own folder counts, never one of theirs."""
    said = ((f, re.search(r'(?m)^NAME, PLACE, MINE = "([a-z][a-z0-9-]*)", (\d+), "(your [^"\n]+)"$', f.read_text(encoding="utf-8", errors="replace")))
            for f in (*folder.glob("*.py"), *folder.glob("*/__init__.py")) if (f.parent.name if f.stem == "__init__" else f.stem).isidentifier())
    found = sorted((int(m[2]), m[1], f.parent.name if f.stem == "__init__" else f.stem, m[3]) for f, m in said if m)
    return {name: (module, mine) for _, name, module, mine in found}


SOURCES = _sources()   # what is from there is told only when they ask


def called(name):
    """A source as a heading: "Browser history"."""
    mine = SOURCES[name][1].removeprefix("your ")
    return mine[:1].upper() + mine[1:]


SELF = "about"         # the page on the person: the whole brain is about them, so a line to it would say nothing
ALL = "projects"       # the page that names every project: each lies with its subject, and here they are found together (projects.py)
HERE = "this-computer"         # the page on what is on this computer (computer.py)
CLEARED = "History cleared after forgetting something"       # the one commit that is left then (write.squash): who brought a line is not known from it (lately.py)
LISTS = (ALL, HERE)    # the pages the program keeps a list on


# what the program can have written in the list of a main page; any other line there is somebody's own
OURS = re.compile(r"- (?:It (?:belongs to|comes up on) )?\[\[[^\]|#]+\]\]|- More: \[\[[^\]|#]+\]\](?:, \[\[[^\]|#]+\]\])*")


def listed(part):
    """The lines under a heading of what was looked up."""
    return [line.strip() for line in part.splitlines()[1:] if line.strip() and not line.startswith("Looked up by ")]


def over(page):
    """(the pages a main page stands over, the one it belongs to itself or ""), for the picture of the brain."""
    its = [line for m in LOOKED.finditer(page.body) if m["by"] == "upkeep" for line in listed(m[0]) if OURS.fullmatch(line)]
    return [line[4:-2] for line in its if line.startswith("- [[")], next((line[len("- It belongs to [["):-2] for line in its if line.startswith("- It belongs to ")), "")


def ref(name, lines):
    """The mark of the list of a main page: it no longer fits when somebody wrote in the list."""
    return hashlib.sha256("\n".join(["main page", name, *lines]).encode()).hexdigest()[:12]


def said(page):
    """A page without the list the program keeps on it. Such a list links it to what it names, so that it is found from
    there, but it says nothing about what belongs together. What somebody said on the same page does."""
    if page.id not in LISTS and "\nLooked up by upkeep on " not in page.body:
        return page
    return replace(page, body=LOOKED.sub(lambda m: "" if page.id in LISTS or m["by"] == "upkeep" else m[0], page.body))         # (upkeep: the list of a main page, mains.py)


def groups(all_pages, text=None):
    """{name: {"about": one line, "pages": {ids}, "finds": whether the search goes by its name too}} of groups.jsonl: the shape the brain gives itself (shape.py). A page may be
    in several or in none, and a group lies within another when all its pages do, as deep as it goes. One with a "view"
    lies across the others, and "theirs" is what the person said of it (theirs.py)."""
    path, out = home() / "groups.jsonl", {}
    if text is None:
        text = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
    for line in text.splitlines():
        try:
            g = json.loads(line)
            there = {p for p in g["pages"] if p in all_pages}
            if len(there) > 1:
                out[str(g["name"])] = {"about": str(g["about"]), "pages": there, "finds": g.get("finds") is True}
                view, said = g.get("view"), g.get("theirs")
                if isinstance(view, dict):
                    out[str(g["name"])]["view"] = {**{k: str(view.get(k) or "") for k in ("since", "seen")}, "word": view.get("word") is True}
                if isinstance(said, dict):
                    out[str(g["name"])]["theirs"] = {"name": said.get("name") is True, "pages": {p for p in said["pages"] if p in there}, "not": {str(p) for p in said["not"]}}
        except (ValueError, KeyError, TypeError):       # (a damaged line stops nothing)
            continue
    return out


def linked(all_pages):
    """{(a, b): {"why", "said": whether the person said so, "from": what the brain read by itself and was before the AI
    that worded the reason, where it was}} of links.jsonl: what belongs together though no page says it (links.py)."""
    path, out = home() / "links.jsonl", {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines() if path.exists() else ():
        try:
            x = json.loads(line)
            a, b = sorted(map(str, x["pages"]))
            if a != b and a in all_pages and b in all_pages:
                own = [s for s in SOURCES if isinstance(x.get("from"), list) and s in x["from"]]
                out[a, b] = {"why": str(x["why"]), "said": x.get("said") is True, **({"from": own} if own else {})}
        except (ValueError, KeyError, TypeError):       # (a damaged line stops nothing)
            continue
    return out


def problems(all_pages: dict) -> list:
    """What is wrong with the pages themselves, one line each."""
    out, linked = [], set()
    for p in all_pages.values():
        folder = p.path.relative_to(home()).parts[0]
        if p.id != p.path.stem:
            out.append(f"{p.id}: another page is called {p.path.stem} too, so a link could mean either")
        for key in REQUIRED:
            if not p.front.get(key):
                out.append(f"{p.id}: no {key}")
        if p.type != FOLDERS[folder]:
            out.append(f"{p.id}: is a {p.type or '?'} in the folder {folder}")
        for target in p.links:
            if target not in all_pages:
                out.append(f"{p.id}: links to {target}, which does not exist")
            elif p.type != "log":
                linked.add(target)
    out += [f"{p.id}: nothing links to it" for p in all_pages.values() if p.type != "log" and p.id not in linked and p.id not in (SELF, ALL) and not p.main]
    return out


def nested(shape):
    """[(the names above it, name)] of every group, a wider one before what lies in it. In two that overlap it is in the smaller."""
    out = {}
    for name in sorted(shape, key=lambda n: (-len(shape[n]["pages"]), n)):
        around = [n for n in out if shape[name]["pages"] < shape[n]["pages"] and ("view" in shape[n]) == ("view" in shape[name])]
        out[name] = (*out[around[-1]], around[-1]) if around else ()
    return sorted(((above, name) for name, above in out.items()), key=lambda x: (*x[0], x[1]))


def index(all_pages: dict) -> str:
    """The map of the brain: every page but the log in a line, in the groups it is in; those in none by what they are.

    26 Dec 2026: any AI that is connected may ask for it and it is told without being asked for, and what private pages are
    about stood in it without a mark. Such a page has its name and the mark now. A group has its name alone: the line on it was
    worded from the pages it had then, and nobody can tell from it whether a private one was among them."""
    lines = ["# The brain, in a line per page", "", "Written by `brain index`. Do not edit.", ""]
    every, line = groups(all_pages), lambda p: f"- [[{p.id}]]" + (" (personal, only when they ask)" if p.personal else f": {p.front.get('summary', '')}")
    shape = {n: g for n, g in every.items() if "view" not in g}
    for above, name in nested(shape):
        g = shape[name]
        deeper = set().union(*(shape[n]["pages"] for a, n in nested(shape) if a[:len(above) + 1] == (*above, name)))
        lines += [f"{'#' * min(6, len(above) + 2)} {name}", ""] + [line(all_pages[p]) for p in sorted(g["pages"] - deeper)] + [""]
    views = [(above, n) for above, n in nested(every) if n not in shape]
    if views:
        lines += ["## Across the groups", ""] + [f"{'  ' * len(above)}- {n}: {', '.join(f'[[{p}]]' for p in sorted(every[n]['pages']))}" for above, n in views] + [""]
    placed = set().union(*(g["pages"] for g in shape.values()))
    for folder, kind in FOLDERS.items():
        of_kind = [p for p in all_pages.values() if p.type == kind and p.id not in placed]
        if kind == "log" or not of_kind:
            continue
        lines += [f"## {folder}", ""] + [line(p) for p in of_kind] + [""]
    days = sorted(p.id for p in all_pages.values() if p.type == "log")
    if days:
        lines += ["## log", "", f"- {len(days)} days, {days[0]} to {days[-1]}", ""]
    return "\n".join(lines)
