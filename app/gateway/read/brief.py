"""What an AI is told when it connects, before it asks: how they want to be answered, which projects are live and since when that
stands, and what else the brain knows of. Code alone writes it, each time anew, and it is kept nowhere: a page of it would
change with nearly every fact, and undo would then refuse.

Nothing private is in it, nothing of a person or an organisation, no day of the log and nothing that was looked up. Of the
pages about them only working-with-me, and that only while it is not personal."""
import re
import time
from datetime import date
from pathlib import Path

from . import store

HOW, LIVE, AREAS = 480, 560, 140        # characters of each part, at most: with mcp.rules() it stays under 1,900
PROJECTS = 4
MOVED = 14                              # days after which work in its folder says that what stands on the page is old
FOLDER = re.compile(r"(?m)^- Folder: (.+?)(?: \(\d{4}-\d\d-\d\d\))?$")
HOWTO = "working-with-me"


def _open(page):
    return not page.personal and page.type not in ("me", "person", "organisation", "log", "document")


def _guard(pages):
    """-> whether a line may be told: it links to no page that may not, and names nobody and no organisation there is a page on."""
    names = set()
    for p in pages.values():
        if p.type in ("person", "organisation") or p.personal and p.type != "log" and p.id != HOWTO:
            words = re.findall(r"[^\W\d_]+", p.title)
            names |= {p.title, p.id.replace("-", " ")} | set(words if p.type == "person" else words[:1] if p.type == "organisation" else ())
    # (a name of two letters only as it is written: "An" is not "an")
    said = re.compile(rf"\b(?:(?i:{'|'.join(re.escape(n) for n in names if len(n) > 2) or '(?!)'})|{'|'.join(re.escape(n) for n in names if len(n) == 2 and n[0].isupper()) or '(?!)'})\b") if names else None
    shut = {p.id for p in pages.values() if not _open(p) and p.id != HOWTO}
    return lambda text: not (said and said.search(text)) and not {n.strip() for n in store.LINK.findall(text)} & shut


def _lines(body):
    """What it says, a line each: without headings, dates, links and what was looked up."""
    for line in store.LOOKED.sub("", body).splitlines():
        if line.strip() and not line.startswith(("#", "- Folder: ")):
            yield re.sub(r"\s*\((?:from [^()]*, )?\d{4}-\d\d-\d\d\)$", "", re.sub(r"^\s*[-*]\s+", "", line)).strip()


def _plain(text):
    return re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)


def _fit(lines, room):
    out = []
    for line in lines:
        if len(line) + 1 <= room:
            out.append(line)
            room -= len(line) + 1
    return out


def _day(text):
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def _worked(page):
    """The last day something was done in its folder, by the history there or else the folder itself."""
    said = str(page.front.get("path") or "") or next(iter(FOLDER.findall(page.body)), "")
    if not said or said.startswith(("\\\\", "//")):          # (a place in the network may take seconds to answer)
        return None
    for at in (Path(said) / ".git" / "logs" / "HEAD", Path(said)):
        try:
            return date.fromtimestamp(at.stat().st_mtime)
        except (OSError, ValueError):
            continue
    return None


def _project(page, fine):
    now = re.search(r"(?ms)^## Where it stands\n(.*?)(?=^## |\Z)", page.body)
    parts = [_plain(x) for x in (str(page.front.get("summary") or ""), next((x for x in _lines(now[1]) if fine(x)), "") if now else "") if x and fine(x)]
    stood, worked = _day(page.front.get("stood") or page.front.get("updated")), _worked(page)
    short = lambda d: f"{d.day} {d:%b}" + ("" if d.year == date.today().year else f" {d.year}")
    since = "" if not stood else f" (stands as of {short(stood)}, folder changed {short(worked)})" if worked and (worked - stood).days > MOVED else f" (as of {short(stood)})"
    room = LIVE // PROJECTS - len(page.id) - len(since) - 4
    text = ". ".join(x.rstrip(".") for x in parts)
    text = text if len(text) <= room else parts[0] if len(parts[0]) <= room else parts[0][:max(0, room - 3)].rsplit(" ", 1)[0] + "..."
    return f"- {page.id}{f': {text}' if text else ''}{since}"


def text(pages):
    fine, out = _guard(pages), []
    how = pages.get(HOWTO)
    if how and how.front.get("personal") != "true":
        said = [f"- {_plain(x)}" for x in _lines(how.body) if fine(x)]
        there = _fit(said, HOW)
        out += ["How they want to be answered:\n" + "\n".join(there) + ("\n(more on that page)" if len(there) < len(said) else "")] if there else []
    live = sorted((p for p in pages.values() if p.type == "project" and _open(p) and fine(f"{p.title} {p.id.replace('-', ' ')}")), key=lambda p: (str(p.front.get("stood") or ""), str(p.front.get("updated") or "")), reverse=True)
    if live:
        out.append("Their live projects:\n" + "\n".join(_fit([_project(p, fine) for p in live[:PROJECTS]], LIVE)))
    groups = {n: g for n, g in store.groups(pages).items() if "view" not in g}
    areas = [n for above, n in store.nested(groups) if not above and fine(n) and all(_open(pages[p]) for p in groups[n]["pages"])]
    if areas:
        out.append("It also knows about: " + ", ".join(_fit(areas, AREAS - 22)))
    return "\n\n".join([f"BRIEF, {time.strftime('%Y-%m-%d')}", *out]) if out else ""
