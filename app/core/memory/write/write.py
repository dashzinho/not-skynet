"""Changing the brain: the same few actions for every AI, whoever it is. Each one takes the lock, checks what it is given,
writes whole files, and commits only those under the name of who asked. So two AIs never lose each other's work, and
what one wrote can be told and undone apart from the rest."""
import hashlib
import json
import os
import re
import subprocess
import time
from collections import namedtuple
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path

from . import lately, settings, store
from .search import words

ALIKE = 0.6             # of a new fact's words are in a line that is there: it is probably known
STAMP = re.compile(r"\(\d{4}-\d\d-\d\d\)")
SIDE = re.compile(r"\b(?:on|off|up|down|in|out|over|under|before|after)\b")
NOT = re.compile(r"(?i)\b(?:no|not|never|without|nor|none|cannot|stopped|former|formerly|ex|kein\w*|nicht|nie|niemals|ohne|pas|jamais|sans|aucune?|não|nao|nunca|sem|ne)\b|n['’]t\b")
Done = namedtuple("Done", "ok say")
MAIL = "ai@localhost"   # who the history names for what the program wrote: a commit with another one is not its own (outside.py)


class Refused(Exception):
    """What is wrong with a request, in words the AI that made it can act on."""


class Busy(Refused):
    """Not possible now, and nothing wrong with what was asked: the same again later may well work."""


@contextmanager
def lock(wait=15):
    git_folder, until = store.home() / ".git", time.time() + wait
    if not git_folder.is_dir():
        raise Refused(f"{store.home()} has no history (git init), so nothing is written there.")
    while True:
        with settings.only(git_folder / "brain.lock") as mine:
            if mine:
                _put_back()
                yield
                return
        if time.time() > until:
            raise Busy("Another AI is writing in the brain. Try again in a moment.")
        time.sleep(0.1)


def git(*args, by="brain"):
    r = subprocess.run(["git", "-C", str(store.home()), "-c", f"user.name={by}", "-c", f"user.email={MAIL}", "-c", "core.autocrlf=false",
                        "-c", "core.quotepath=false", *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.returncode == 0, r.stdout.strip()


def put(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    for left in range(9, -1, -1):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:     # (Windows: someone is reading it this very moment)
            if not left:
                raise
            time.sleep(0.05)


def _doing():
    return store.home() / ".git" / "brain.doing"


def _sum(data):
    return hashlib.sha256(data).hexdigest()


def _put_back():
    """A program that was stopped while it wrote left half a change: what it had written goes, and is done anew by who
    wanted it. A page that is not as it wrote it was changed since, and stays."""
    try:
        wrote = json.loads(_doing().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return
    except ValueError:          # (stopped before it was whole: no page was touched yet)
        wrote = {}
    git("reset", "-q", "--", *wrote, "index.md")
    for name, had in wrote.items():
        path = store.home() / name
        if (_sum(path.read_bytes()) if path.exists() else None) != had:
            continue
        if git("cat-file", "-e", f"HEAD:{name}")[0]:
            git("checkout", "HEAD", "--", name)
        else:
            path.unlink(missing_ok=True)
    put(store.home() / "index.md", store.index(store.pages()))
    _doing().unlink()


def save(changed, by, why):
    """{path: new text, or None to delete}: written, the map renewed, committed. All of it, or none."""
    theirs = [str(p.relative_to(store.home())) for p in changed if p.exists()]
    from . import outside
    if theirs and outside.watched() and (held := outside.take_back([n.replace(os.sep, "/") for n in theirs], at_once=True)):
        raise Busy(f"{', '.join(held)} had been changed from outside: that was put aside, and this can be done again now.")
    if theirs and git("add", "--", *theirs)[0] and not git("diff", "--cached", "--quiet", "--", *theirs)[0]:      # (changed by hand and not in the history yet)
        git("commit", "-q", "-m", "Changed by hand", "--", *theirs, by="person")
    before = {p: p.read_bytes() if p.exists() else None for p in changed}
    index = store.home() / "index.md"
    put(_doing(), json.dumps({p.relative_to(store.home()).as_posix(): None if text is None else _sum(text.encode("utf-8")) for p, text in changed.items()}))
    try:
        for p, text in sorted(changed.items(), key=lambda x: x[1] is None):      # (what goes, goes last)
            p.unlink(missing_ok=True) if text is None else put(p, text)
        put(index, store.index(store.pages()))
        paths = [str(p.relative_to(store.home())) for p in (*changed, index)]
        ok = git("add", "-A", "--", *paths)[0]
        if not ok or not (git("diff", "--cached", "--quiet", "--", *paths)[0] or git("commit", "-q", "-m", why[:200], "--", *paths, by=by)[0]):
            raise Busy("The brain's history could not be written, so nothing was changed. (If it stays so: is there a .git/index.lock that a stopped program left?)")
    except BaseException as e:
        for p, old in before.items():
            p.unlink(missing_ok=True) if old is None else p.write_bytes(old)
        put(index, store.index(store.pages()))
        git("reset", "-q", "--", *(str(p.relative_to(store.home())) for p in (*changed, index)))
        _doing().unlink(missing_ok=True)
        if isinstance(e, OSError):
            raise Busy(f"A page could not be written ({type(e).__name__}), so nothing was changed.") from e
        raise
    _doing().unlink()


def render(front, body):
    lines = [f"{k}: [{', '.join(v)}]" if isinstance(v, list) else f"{k}: {v}" for k, v in front.items()]
    return "---\n" + "\n".join(lines) + "\n---\n" + body.strip("\n") + "\n"


def one_line(text, most, what):
    text = " ".join(str(text or "").encode("utf-8", "ignore").decode().split())       # (half an emoji cannot be written)
    if not text:
        raise Refused(f"Give {what}.")
    if len(text) > most:
        raise Refused(f"{what[0].upper()}{what[1:]} is {len(text)} characters, at most {most}: one fact at a time, in short words.")
    return text


def _page(name):
    page = store.pages().get(str(name or "").strip().strip("[]").removesuffix(".md"))
    if not page:
        raise Refused(f"There is no page called {name}. Search for the right one, or create it.")
    if page.type in ("log", "document"):
        raise Refused(f"{page.id} is a {page.type} page: it is written by " + ("the log action." if page.type == "log" else "the intake, from the paper itself."))
    return page


def _touched(page, by, source):
    """The page's front matter after a change by `by`."""
    said = f"{source} (by {by})".replace(",", ";").replace("[", "(").replace("]", ")")
    came = page.front.get("from") or []
    came = came if isinstance(came, list) else [came]
    return {**page.front, "updated": date.today().isoformat(), "from": came if said in came else [*came, said][-12:]}


def _dated(text, day=None):
    text = re.sub(r"^[-*]\s+", "", text)
    return text if re.search(r"\(\d{4}-\d\d-\d\d\)$", text) else f"{text} ({day or date.today().isoformat()})"


def _missing_links(text, pages):
    gone = [name for name in store.LINK.findall(text) if name.strip() not in pages]
    if gone:
        raise Refused(f"No page is called {', '.join(gone)}: create it first, or write it without [[ ]].")


def alike(text, pages):
    """[(how close, page, line)] that already say much of it, the closest first. A line without a number that the new one
    has does not say it: that is what changed."""
    text = STAMP.sub("", text)
    want, figures = set(words(text)), set(re.findall(r"\d+", text))
    found = []
    for page in pages.values():
        if page.type == "log" or not want:
            continue
        for line in page.body.splitlines():
            line = STAMP.sub("", line).rstrip()
            has = set(words(line)) if line.startswith(("-", "*")) else set()
            if len(want & has) >= max(2, ALIKE * len(want)) and figures <= set(re.findall(r"\d+", line)):
                found.append((len(want & has) / len(want | has), page.id, line))
    return sorted(found, reverse=True)[:3]


def says(fact, page, pages):
    """Whether this page says it already, or another one that names it. Close is not the same: "sold the boat" is close to
    "the boat was the best", "does not work there" to "works there", "is off" to "is on"."""
    turn = lambda t: (bool(NOT.search(t)), set(SIDE.findall(t.lower())))
    names = set(words(f"{page} {pages[page].title}")) if page in pages else set()
    return any((page == p or names & set(words(line))) and (close > 0.85 or page == p and set(words(fact)) <= set(words(line))) and turn(fact) == turn(line)
               for close, p, line in alike(fact, pages))


def remember(fact, page, by, source, anyway=False, day=None):
    """One lasting fact, on the page of the thing it is about."""
    fact, source = one_line(fact, 400, "the fact"), one_line(source, 120, "where it comes from")
    with lock():
        pages, target = store.pages(), _page(page)
        _missing_links(fact, pages)
        known = [] if anyway else alike(fact, pages)
        if known:
            return Done(False, "Not written: the brain already says something close.\n" + "\n".join(f"{p}: {line}" for _, p, line in known)
                        + "\nIf that has changed, use correct. If it is the same, there is nothing to do. If yours is another fact, send it again with anyway.")
        save({target.path: render(_touched(target, by, source), f"{target.body.rstrip()}{_below(target)}- {_dated(fact, day)}")}, by, f"{target.id}: {fact}")
    return Done(True, f"Written on {target.id}.")


def _below(page):
    """What stands between a page and a new fact: a heading of its own where the last one is about something else."""
    from . import arrange
    last = arrange.sections(page.body)[-1][0]
    return "\n" if last in (None, arrange.LOOSE) or page.id in arrange.STARTS or page.type in ("log", "document") else f"\n\n## {arrange.LOOSE}\n\n"


def whole(lines, at):
    """Where the point that starts on this line ends: one may go on over the next lines, set in."""
    end = at + 1
    while lines[at].startswith(("-", "*")) and end < len(lines) and re.match(r"\s+[^\s*-]", lines[end]):
        end += 1
    return end


def correct(page, old, new, by, source, day=None):
    """A line that is no longer right, or the summary, replaced; with no new text it is taken out. The memory questions that
    wanted to hear the old one go with it."""
    from . import checks
    source = one_line(source, 120, "where it comes from")
    old = " ".join(str(old or "").split())
    with lock():
        pages, target = store.pages(), _page(page)
        lines = target.body.splitlines()
        at = [i for i, line in enumerate(lines) if old and old in " ".join(line.split()) and not line.startswith("# ")]
        front, summary = _touched(target, by, source), not at and new and old == " ".join(str(target.front.get("summary") or "").split())
        if len(at) != 1 and not summary:
            raise Refused(f"{'No' if not at else len(at)} lines of {target.id} hold that text: read the page and give a piece of the one line.")
        end = 0 if summary else whole(lines, at[0])
        was = old if summary else " ".join(line.strip() for line in lines[at[0]:end])
        if summary:
            front["summary"] = new = one_line(new, 150, "the summary")
            _missing_links(new, pages)
        elif new:
            new = one_line(new, 400, "the new text")
            _missing_links(new, pages)
            lines[at[0]:end] = ["- " + _dated(new, day) if was.startswith(("-", "*")) else new]
        else:
            del lines[at[0]:end]
        asked, changed = checks.load(), {target.path: render(front, "\n".join(lines))}
        if new and (left := checks.after(asked, was, new)) != asked:
            changed[store.home() / "checks.jsonl"] = checks.text(left)
        save(changed, by, f"{target.id}: {'now ' + new if new else 'taken out: ' + was}")
    return Done(True, f"Changed on {target.id}. It said: {was}")


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", " ".join(words_kept(name))).strip("-")[:60]


def words_kept(name):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFKD", str(name).lower().replace("ß", "ss")) if not unicodedata.combining(c)).split()


def page_name(phrase):
    """What a page about just this is called, or "" where the name would stand for something else too: C++ is no page c, nor
    12:30 a day."""
    name = slug(phrase)
    return name if len(re.findall("[a-z]", name)) > 2 else ""


def create(kind, title, summary, facts, by, source, personal=False, day=None):
    """A page for a real thing that has none."""
    folder = {v: k for k, v in store.FOLDERS.items()}.get(kind)
    if not folder or kind in ("log", "document"):
        raise Refused(f"A page is one of: {', '.join(k for k in store.FOLDERS.values() if k not in ('log', 'document'))}.")
    title, summary, source = one_line(title, 80, "a title"), one_line(summary, 150, "a summary"), one_line(source, 120, "where it comes from")
    name = slug(title)
    facts = [one_line(f, 400, "each fact") for f in facts or []]
    with lock():
        pages = store.pages()
        if not name or name in pages:
            raise Refused(f"There is a page called {name} already: write on that one." if name else "Give a title with letters in it.")
        _missing_links("\n".join(facts), pages)
        front = {"type": kind, "summary": summary, "updated": date.today().isoformat(), "from": [f"{source} (by {by})".replace(",", ";").replace("[", "(").replace("]", ")")]}
        if personal or kind in ("me", "person"):
            front["personal"] = "true"
        save({store.home() / folder / f"{name}.md": render(front, f"# {title}\n\n" + "\n".join(f"- {_dated(f, day)}" for f in facts))}, by, f"New page: {name}")
    return Done(True, f"Created {name}. Link to it from a related page as [[{name}]].")


def first(body, part):
    """A page with this section before all else: what is known comes after, so a line added at the end is never part of it."""
    head = re.match(r"\s*(?:# .*\n+)?", body)[0]
    rest = body[len(head):].strip()
    return f"{head.strip()}\n\n{part}" + (rest if rest.startswith("## ") else f"## Known\n\n{rest}")


def stands(page, title, summary, lines, folder, by, source, day=None):
    """Where a project is now: the first section of its page, written anew each time (what it said before is in the
    history). What is known about it comes after, so a line added at the end is never part of what is replaced.
    A project worked on for the first time gets its page. The memory questions that wanted to hear what is over go with it."""
    from . import checks
    day = day or date.today().isoformat()
    lines = [one_line(line, 313, "each line") for line in lines]       # (300, and the day of one that stood there)
    with lock():
        pages = store.pages()
        target = pages.get(page) or pages.get(slug(title))
        # (a folder that holds several projects is only where the AI was opened, and says nothing about this one)
        if target and target.front.get("path") or folder and any(Path(folder).glob("*/.git")):
            folder = ""
        old = re.search(r"(?ms)^## Where it stands\n.*?(?=^## |\Z)", target.body) if target else None
        known = re.search(r"(?m)^- Folder: (.+)$", old[0]) if old and not folder and not target.front.get("path") else None
        folder = known[1].strip() if known else folder
        part = "## Where it stands\n\n" + "\n".join(f"- {_dated(line, day)}" for line in lines) + (f"\n- Folder: {folder}" if folder else "") + "\n\n"
        if target and target.type != "project":
            raise Refused(f"{target.id} is not a project.")
        new = [line for line in lines if not old or line not in old[0]]       # (named after what is new: it is told by that)
        if target and lines and not new and len(lines) == len(re.findall(r"(?m)^- (?!Folder: )", old[0])):
            return Done(True, f"{target.id} says so already.")
        if target:
            if target.front.get("stood", "") > day:
                raise Refused(f"What {target.id} says is newer.")
            body = first(target.body.replace(old[0], "") if old else target.body, part)
            asked, changed = checks.load(), {target.path: render({**_touched(target, by, source), "stood": day}, body)}
            left = asked
            for was in old[0].splitlines() if old else ():      # (a line at a time: words of several lines are no statement)
                left = checks.after(left, was, body)
            if left != asked:
                changed[store.home() / "checks.jsonl"] = checks.text(left)
            save(changed, by, f"{target.id}: {(new or lines)[0]}" if new else f"Stands: {target.id}")
            return Done(True, f"Written on {target.id}.")
        title, summary = one_line(title, 80, "a title"), one_line(summary, 150, "a summary")
        if not slug(title):
            raise Refused("Give a title with letters in it.")
        front = {"type": "project", "summary": summary, "updated": date.today().isoformat(), "stood": day, "from": [f"{source} (by {by})"]}
        save({store.home() / "projects" / f"{slug(title)}.md": render(front, f"# {title}\n\n{part}## Known")}, by, f"New page: {slug(title)}")
    return Done(True, f"Created {slug(title)}.")


def log(text, by, day=None, clock=None):
    """What happened or was decided, in a line, today or on the day it was."""
    text, day = one_line(text, 600, "what happened"), day or date.today().isoformat()
    path = store.home() / "log" / f"{day}.md"
    with lock():
        page = store.pages().get(day)
        if page and re.search(rf"(?m)^- \S+ {re.escape(f'{by}: {text}')}$", page.body):
            return Done(True, "That is in the log already.")
        front = page.front if page else {"type": "log", "summary": f"What happened on {day}.", "updated": day, "from": [f"the AIs, on {day}"]}
        body = page.body.rstrip() if page else f"# {day}\n"
        save({path: render(front, f"{body}\n- {clock or time.strftime('%H:%M')} {by}: {text}")}, by, f"log: {text}")
    return Done(True, "Noted in today's log.")


def changes(days=7):
    """[(when, who, what)] of what was written lately, the newest first."""
    ok, out = git("log", f"--since={int(days)} days ago", "-200", "--format=%ad%x09%an%x09%s", "--date=format:%Y-%m-%d %H:%M")
    return [tuple(line.split("\t", 2)) for line in out.splitlines() if line.count("\t") >= 2] if ok else []


def shown(text):
    """As it is read: a link is its label."""
    return " ".join(re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text).split()).lower()


def forget(phrase, by, confirm=False):
    """Every line that holds it goes, from the pages, the originals of the first import and the memory questions, and
    then from the history. A paper is named, not cut: intake.forget_paper takes it out whole."""
    phrase = " ".join(str(phrase or "").split())
    if len(phrase) < 3:
        raise Refused("Too short to forget safely: give a few words.")
    with lock():
        changed, held, touched, gone_whole, name = {}, [], set(), [], page_name(phrase)
        named = re.compile(rf"(?:\[\[|\")(?:[a-z0-9-]*-)?{re.escape(name)}(?:-[a-z0-9-]*)?[\]|#\"]") if name else None        # (a page is called zoe-miller where they say Zoë Miller)
        has = lambda t: phrase.lower() in " ".join(t.split()).lower() or phrase.lower() in shown(t) or bool(named and named.search(t))
        for path in sorted(store.home().rglob("*")):
            rel = path.relative_to(store.home())
            if not path.is_file() or rel.parts[0] in (".git", "files", "inbox") or path.name == "index.md":
                continue
            if path.suffix == ".answer":             # (what an AI answered, kept against asking twice: it is asked again)
                changed[path] = ""
                continue
            if rel.parts[0] == "conversations":      # (a message a line, and what holds it goes whole)
                kept, gone = _unsaid(path, phrase)
                if gone:
                    held.append((rel.as_posix(), gone, True))
                    changed[path] = kept
                continue
            text = path.read_bytes().decode("utf-8", "replace")
            if "\0" in text or not has(text) and not (rel.as_posix() == "links.jsonl" and any(has(_reason(line)) for line in text.splitlines())):
                continue
            if rel.as_posix() == "links.jsonl":         # (a link a line; `has` is for words, not for how a file writes them)
                keep = [line for line in text.splitlines() if not has(line) and not has(_reason(line))]
                changed[path] = "".join(line + "\n" for line in keep)
                held.append((rel.as_posix(), len(text.splitlines()) - len(keep), True))
                continue
            if rel.as_posix() == "groups.jsonl":        # (the page goes from its groups; a group that is about it goes)
                without = lambda names: [p for p in names if not has(f'"{p}"')]
                changed[path] = "".join(json.dumps({**g, "pages": without(g["pages"]), **({"theirs": {**g["theirs"], "pages": without(g["theirs"]["pages"]), "not": without(g["theirs"]["not"])}} if "theirs" in g else {})}, ensure_ascii=False) + "\n" for g in _groups(text) if not has(f"{g['name']} | {g['about']}"))
                held.append((rel.as_posix(), sum(has(line) for line in text.splitlines()), True))
                continue
            front, body = store.split_front(text)
            lines, gone = text.splitlines(), []
            if front.get("main") == "true" and rel.parts[0] == "topics":
                title, own = store.Page(path.stem, path, front, body).title, lambda m: "" if m["by"] == "upkeep" and m["ref"] == store.ref(path.stem, store.listed(m[0])) else m[0]
                # (a main page the brain made of it goes whole, unless somebody wrote on it or in its list)
                if has(title) and not re.search(r"(?m)^(?!#)\S", store.LOOKED.sub(own, body)):
                    held.append((rel.as_posix(), len(lines), True))
                    gone_whole.append(path)
                    continue
                if not has(title):          # (what it says of it is the brain's own line: a plain one does)
                    gone = [line for line in lines[:lines.index("---", 1)] if line.startswith("summary:") and has(line)]
                    lines = [f"summary: All there is on {title}." if line in gone else line for line in lines]
                    gone = ["its line"] * len(gone)
            keep, at = [], 0
            while at < len(lines):
                end = whole(lines, at)
                point = lines[at:end]
                if not has(" ".join(point)):
                    keep += point
                else:
                    gone += point
                    if re.match(r"##+ ", point[0]):          # (what stood under it does not stand under the one before now)
                        keep.append("## Looked up: something" if point[0].startswith("## Looked up: ") else f"{point[0].split(' ')[0]} Known")
                    if point[0].startswith("from: ["):
                        keep.append("from: [" + (", ".join(v for v in point[0][7:-1].split(", ") if not has(v)) or "taken out") + "]")
                at = end
            kept = "\n".join(keep) + "\n"
            cut = not has(kept) and not any(line.startswith(("# ", "summary:")) for line in gone)
            held.append((rel.as_posix(), len(gone), cut))
            if cut:
                changed[path] = kept if rel.parts[0] not in store.FOLDERS else re.sub(r"(?m)\Aalso: .*\n|(?<=\n)also: .*\n", "", kept, count=1)
                touched.add(path.stem)
        papers = [i["id"] for i in _papers() if has(f"{i['name']} {i.get('source', '')}") or has((i["at"] / "text.md").read_text(encoding="utf-8", errors="replace"))]
        box = store.home() / "inbox"
        waiting = [f.name for f in box.rglob("*") if f.is_file() and f.relative_to(box).parts[0] not in ("done", "private") and has(f"{f.name} {f.read_bytes().decode('utf-8', 'replace')}")]
        if waiting:
            return Done(False, f"Nothing was forgotten yet: it is also in {', '.join(waiting)}, which waits in the inbox and would be read. Take that out first, or wait until it is a page.")
        names = "\n".join(f"- {rel}: {n} line{'s' if n != 1 else ''}{'' if cut else ' (also in its title, its summary or over several lines: correct that by hand first)'}" for rel, n, cut in held)
        if not held and not papers:
            past = git("log", "--all", "-p", "--format=%B")[1]
            if not has(past) and not has(re.sub(r"(?m)^[-+ ]", "", past)):
                left = settings.unread(settings.unnote(phrase, name, parts=True))
                return Done(not left, f"Nothing in the brain holds that.{left}")
            if not confirm:
                return Done(False, "Only the history holds that: an older version of a page. To clear the history (every page stays as it is now), the same command again with --yes.")
            _unsign()
            clean = squash(by)
            left = settings.unread(settings.unnote(phrase, name, parts=True))
            return Done(clean and not left, ("The history was cleared." if clean else "The history still holds it: another branch or a stash is there.") + left)
        say = f"{names}\n" + (f"In these papers, which are kept whole: {', '.join(papers)}. A paper is forgotten by its page (forget with paper).\n" if papers else "")
        if not confirm:
            return Done(False, f"This would go:\n{say}To do it: the same command again with --yes.")
        if any(not cut for *_, cut in held):
            return Done(False, f"Nothing was forgotten yet:\n{say}")
        asks = store.home() / "checks.jsonl"
        if asks.exists():      # (what the upkeep asked itself about these pages)
            there = changed.get(asks, asks.read_text(encoding="utf-8")).splitlines(True)
            changed[asks] = "".join(line for line in there if line.strip() and not ((c := json.loads(line)).get("by") == "upkeep" and c.get("page") in touched))
        for path, text in changed.items():
            put(path, text)
        for path in gone_whole:
            path.unlink(missing_ok=True)
        put(store.home() / "index.md", store.index(store.pages()))
        _unsign()
        clean = squash(by)
        left = settings.unread(settings.unnote(phrase, name, parts=True))
    return Done(clean and not left, f"Gone from:\n{say}" + ("The history was cleared too." if clean else "But the history still holds it: another branch or a stash is there.")
                + left + " An AI's own record of a conversation is its own to clear.")


def sign(page, by, of, day, done):
    """A receipt for each line that stands on this page now and was made of what was said on that day. of: {its words: the message}."""
    page = store.pages().get(page)
    for _, line, _ in lately._lines(page) if page else ():
        k, (what, its) = lately.key(page.id, line), lately._bare(line)
        what = re.sub(rf"^\d\d:\d\d {re.escape(by)}: ", "", what) if page.type == "log" else what
        if what in of and k not in done and (its or day) == day:
            done.add(k)
            settings.note(json.dumps({"k": k, "page": page.id, "said": day, "learnt": datetime.now().isoformat(timespec="minutes"), "by": by, "msg": of[what]}), "receipts.jsonl")


def _unsign():
    """The receipts of lines that are gone go too."""
    path = settings.folder() / "receipts.jsonl"
    if path.exists():
        there = {lately.key(p.id, line) for p in store.pages().values() for _, line, _ in lately._lines(p)}
        put(path, "".join(json.dumps(x) + "\n" for k, x in lately.receipts().items() if k in there))


def _groups(text):
    for line in text.splitlines():
        try:
            g = json.loads(line)
            yield {**g, "name": str(g["name"]), "about": str(g["about"]), "pages": [str(p) for p in g["pages"]],
                   **({"theirs": {**g["theirs"], "pages": [str(p) for p in g["theirs"]["pages"]], "not": [str(p) for p in g["theirs"]["not"]]}} if "theirs" in g else {})}
        except (ValueError, KeyError, TypeError):
            continue


def _reason(line):
    try:
        return str(json.loads(line)["why"])
    except (ValueError, KeyError, TypeError):
        return ""


def _unsaid(path, phrase):
    """(a kept conversation without the messages that hold this, how many they are)"""
    keep, gone = [], 0
    for line in re.findall(r"[^\n]*\n|[^\n]+", path.read_bytes().decode("utf-8", "replace")):
        try:
            said = str(json.loads(line)["text"])
        except (ValueError, KeyError, TypeError):
            said = ""
        if any(phrase.lower() in " ".join(t.split()).lower() for t in (line, said)):
            gone += 1
        else:
            keep.append(line)
    return "".join(keep), gone


def _papers():
    out = []
    for f in sorted([*(store.home() / "files").glob("*/item.json"), *(settings.folder() / "held").glob("*/item.json")]):
        try:
            item = {**json.loads(f.read_text(encoding="utf-8")), "at": f.parent}
        except (OSError, ValueError):
            continue
        if (f.parent / "text.md").exists():
            out.append(item)
    return out


def keep_out():
    """What is dropped in, the papers themselves and the conversations never reach the history."""
    exclude = store.home() / ".git" / "info" / "exclude"
    there = exclude.read_text(encoding="utf-8").splitlines() if exclude.exists() else []
    missing = [line for line in ("/files/", "/inbox/", "/conversations/", "*.tmp") if line not in there]
    if exclude.parent.parent.is_dir() and missing:
        exclude.parent.mkdir(exist_ok=True)
        with open(exclude, "a", encoding="utf-8") as f:
            f.write("\n" + "\n".join(missing) + "\n")
    # (index.md is written anew after every change: it is never what two changes disagree on)
    attributes = exclude.with_name("attributes")
    if exclude.parent.is_dir() and not attributes.exists():
        attributes.write_text("index.md merge=union\n", encoding="utf-8")


def squash(by):
    """One commit with everything as it is now, and nothing before it. False when an older one had to be left: a branch or
    a stash of another's may be unfinished work."""
    ok, branch = git("symbolic-ref", "-q", "HEAD")
    if not ok or any(ref != branch for ref in git("for-each-ref", "--format=%(refname)")[1].splitlines()):
        return False
    keep_out()
    git("rm", "-r", "-q", "--cached", "--ignore-unmatch", "files", "inbox", "conversations")
    ok, _ = git("add", "-A")
    done, tree = git("write-tree")
    made, commit = git("commit-tree", tree, "-m", store.CLEARED, by=by) if ok and done else (False, "")
    if not made or not git("update-ref", "HEAD", commit)[0]:
        return False
    git("reflog", "expire", "--expire=now", "HEAD", branch)
    (store.home() / ".git" / "COMMIT_EDITMSG").unlink(missing_ok=True)
    return git("gc", "-q", "--prune=now")[0] and git("rev-list", "--all", "--count")[1] == "1"
