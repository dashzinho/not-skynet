"""Pages change through the program alone (write.py). They are plain files, though, and whatever runs under the person's
account can write in them: an AI that works with files, an editor, a hand. Such a change is not lost and does not stay:

    a page that is not as the program left it -> put aside -> the page as it was -> the new lines are read at night

They are read like any conversation (conversations.py), as words nobody signed: what is said about the person needs their own
word, so from here it reaches the pages on projects and topics, and no AI passes for them. 29 Dec 2026: until then it went
into the history as "Changed by hand", under the person's name.

What was put aside stays in outside/ in the folder learning, whole. `python -m brain outside` lists it."""
import json
import time
from datetime import datetime

from . import feed, intake, settings, store, write

NAME = "outside"
QUIET = 60              # seconds a page must have been left alone: nobody is still writing in it
SPARE = ("checks.jsonl", "groups.jsonl", "links.jsonl", "AGENTS.md")       # not pages, and as much the program's
PIECE = 1500            # characters of one message: a longer one of an AI is cut in the middle (feed.OF_AI)
MOST = 40               # messages of one change that are read; all of it stays aside


def folder():
    return settings.folder() / NAME


def _seen():
    return settings.read("outside.json", {}).get("seen", "")


def watched():
    """Whether changes are looked for here: from the first time the program that runs did (step)."""
    return bool(_seen())


def _ours(name):
    return name in SPARE or name.endswith(".md") and name != "index.md" and name.split("/")[0] in store.FOLDERS and "/" in name


def changed():
    """[(path in the brain, as it stands in the history or None)] of what is not as the program left it."""
    names = {n for ask in (("diff", "--name-only", "--no-renames", "-z", "HEAD"), ("ls-files", "--others", "--exclude-standard", "-z")) for n in write.git(*ask)[1].split("\0") if n}
    return [(name, _was("HEAD", name)) for name in sorted(names) if _ours(name)]


def _was(commit, name):
    ok, text = write.git("show", f"{commit}:{name}")
    return text if ok else None


def _aside(name, was, now):
    """Kept whole, and what is new in it handed on. -> what was done, for the log: no word of it."""
    at = time.time()
    had = {line.strip() for line in (was or "").splitlines()}
    new = [] if now is None else [line.strip() for line in body_of(now).splitlines() if line.strip() and line.strip() not in had]
    held = intake.private(name, ["\n".join(new)]) if new else ""
    ident = f"{datetime.fromtimestamp(at):%Y%m%d-%H%M%S}-{name.replace('/', '-').rsplit('.', 1)[0]}"
    n = 0
    while (path := folder() / f"{ident}{f'-{n}' if n else ''}.json").exists():
        n += 1
    write.put(path, json.dumps({"at": round(at), "page": name, "new": len(new), "read": bool(new) and not held and name.endswith(".md") and name not in SPARE, "before": was, "after": now}, ensure_ascii=False))
    if not new or held or not name.endswith(".md") or name in SPARE:
        return
    if NAME not in feed.load():
        feed.keep(NAME, {"since": 0, "marks": {}, "heard": []}, new=True)
    about = f'Written into the page "{name.rsplit("/", 1)[-1][:-3]}" from outside; who wrote it is not known:\n'
    pieces, piece = [], ""
    for line in new:
        if piece and len(piece) + len(line) > PIECE - len(about):
            pieces, piece = [*pieces, piece], ""
        piece += line[:PIECE - len(about)] + "\n"
    lines = [json.dumps({"at": at + i / 1000, "who": "ai", "text": about + p.strip()}, ensure_ascii=False) + "\n" for i, p in enumerate([*pieces, piece][:MOST])]
    box = store.home() / "conversations" / NAME / f"{path.stem}.jsonl"
    write.put(box, "".join(lines))


def body_of(text):
    """A page without its front matter."""
    return text.split("\n---\n", 1)[1] if text.startswith("---\n") and "\n---\n" in text else text


def _text(path):
    try:
        return path.read_bytes().decode("utf-8", "replace").replace("\r\n", "\n")
    except FileNotFoundError:
        return None


def _back(names):
    """Those files as the history has them. First what was there is safe (_aside), then this."""
    for name in names:
        if write.git("cat-file", "-e", f"HEAD:{name}")[0]:
            write.git("reset", "-q", "--", name)
            write.git("checkout", "HEAD", "--", name)
        else:
            write.git("rm", "-q", "--cached", "--ignore-unmatch", "--", name)
            (store.home() / name).unlink(missing_ok=True)


def take_back(only=None, at_once=False):
    """What was changed in the files, put aside and undone. Under the lock (write.py). -> the names of the pages"""
    done = []
    for name, was in changed():
        path = store.home() / name
        now = _text(path)
        if only is not None and name not in only or not at_once and now is not None and time.time() - path.stat().st_mtime < QUIET:
            continue
        if now is not None and was is not None and now.rstrip("\n") == was.rstrip("\n"):        # (only its line ends)
            _back([name])
            continue
        _aside(name, was, now)
        if _text(path) != now:          # (written in again at this moment: the next time)
            continue
        _back([name])
        done.append(name)
    if done:
        write.put(store.home() / "index.md", store.index(store.pages()))
        write.git("add", "--", "index.md")
        if not write.git("diff", "--cached", "--quiet", "--", "index.md")[0]:
            write.git("commit", "-q", "-m", "The map after a change from outside was put aside", "--", "index.md", by="the-brain")
    return done


def _commits(seen):
    """The commits since then that the program did not make, the newest first: another program wrote into the history itself."""
    ok, out = write.git("log", "--format=%H %ce", f"{seen}..HEAD")
    return [line.split(" ")[0] for line in out.splitlines() if not line.endswith(f" {write.MAIL}")] if ok else []


def _commits_back(seen):
    """-> (the names of the pages, whether all of it could be taken back)"""
    foreign, names = _commits(seen), {}
    if not foreign:
        return [], True
    for c in reversed(foreign):
        for name in write.git("show", "--format=", "--name-only", "--no-renames", "-m", "--first-parent", c)[1].splitlines():
            if _ours(name):
                names[name] = (names.get(name, (_was(f"{c}^", name),))[0], _was(c, name))
    if not write.git("revert", "--no-commit", *foreign, by="the-brain")[0]:
        write.git("revert", "--abort")
        return sorted(names), False
    for name, (was, now) in names.items():
        if was != now:
            _aside(name, was, now)
    write.git("revert", "--quit")
    write.put(store.home() / "index.md", store.index(store.pages()))
    write.git("add", "--", "index.md")
    if not write.git("diff", "--cached", "--quiet")[0]:
        write.git("commit", "-q", "-m", f"Put aside: {len(names)} pages were changed from outside", by="the-brain")
    return sorted(names), True


def step(tell=lambda line: None, at_once=False):
    """Every minute, and before a night (at_once: then nobody's last minute is waited for)."""
    seen = _seen()
    ok, head = write.git("rev-parse", "HEAD")
    if not ok:
        return
    if seen and seen == head and not changed():
        return
    with write.lock():
        names, clean = [], True
        # (the first time: what is there is taken as it is. The history made anew, by forgetting: from here on)
        if seen and write.git("merge-base", "--is-ancestor", seen, "HEAD")[0] and _commits(seen):
            names += take_back(at_once=True)            # (a revert needs the files as the history has them)
            more, clean = _commits_back(seen)
            names += more
        if seen:
            names += take_back(at_once=at_once)
        head = write.git("rev-parse", "HEAD")[1]
        if head != seen:
            write.put(settings.folder() / "outside.json", json.dumps({"seen": head}))
    if names:
        tell(f"{len(set(names))} pages were changed from outside: " + ("put aside and as they were; what is new in them is read tonight (brain outside)" if clean else "in the history itself, and that could not be undone by itself: look at the last commits of the pages"))


def listed():
    out = []
    for f in sorted(folder().glob("*.json")) if folder().is_dir() else []:
        try:
            x = json.loads(f.read_text(encoding="utf-8"))
            waits = any((store.home() / "conversations" / NAME / f"{f.stem}.{kind}").exists() for kind in ("jsonl", "reading"))
            what = "the page was taken away" if x["after"] is None else f"{x['new']} new line{'s' if x['new'] != 1 else ''}" if x["new"] else "lines were taken out, or the order changed"
            out.append(f"{datetime.fromtimestamp(x['at']):%Y-%m-%d %H:%M}  {x['page']}: {what}" + (", " + ("waits for tonight" if waits else "read") if x.get("read") else ", only kept") + f"  ({f})")
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return out
