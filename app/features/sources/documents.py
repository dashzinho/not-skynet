"""The documents on this PC, as something the brain may read (lookup.py): PDF and Word files in the folders they chose.

WHAT A SOURCE IS. One file in this folder (or a folder with an __init__.py, which finds the rest by "from .. import") that has this line, written out just so:
    NAME, PLACE, MINE = "calendar", 3, "your calendar"
That is all it takes: the list, the commands, the screen, the settings, the order and the guards find it by that line (store.SOURCES). A
file without it is only a helper (computer.py, locked.py). It is off until they switch it on, and goes with its file: take back first what
came from it (sources NAME remove); what is left stays private (settings.private). NAME stands in their settings and on their pages, so it never changes; no other file of
the brain may be called as this one is. PLACE is its place in the order; MINE, "your ...", is what it is called when they are spoken to.

It says what there is and opens one thing at a time; what becomes of it is the same for every source (lookup.py):
    TITLE, THING                    what its page and its sections are called, and what one of its things is
    there(named) -> {key: Item}     all there is now, seen from outside; one with a private look says so (why) or is left out
    whole() -> bool                 whether all of it can be seen now: no drive is away
    again(item) -> Item or None     the same one as it is this moment
    read(item) -> (mark of what is in it, {page: text}); extract.Unreadable, or Gone when it is not to be had now
A key is made of where a thing is, and does not say it.

This one goes by folders. All others are asked for as a whole, in the brain's own window alone, and must also give
    found() -> [names or marks]     what could be read. What they said yes to is kept, and there(named) reads no more than that
    WHAT, HELD, HOW, where(named)   what the window says; NONE when there is nothing to read
    DOWN                            the only words for whatever goes wrong (OSError): an error could hold a name or an address
and may give
    KEEP, FACTS, DATED              what of it is worth keeping, for the AI that reads (lookup.ASK)
    OFFERED                         False: only the commands know it, the screen does not show it yet
    through(), HINT                 the account it comes through ("" for none), whose switch holds for it too; what to look at when that fails
    ASKED, tried, keep, stored, forget, AFTER      where something must be given first (locked.py), and goes when it is turned off"""
import hashlib
import re
import time
from collections import Counter, namedtuple
from pathlib import Path

from . import computer, extract, intake, settings, store

NAME, PLACE, MINE = "documents", 1, "your documents"
TITLE, THING = "From your documents", "paper"
KINDS = {".pdf", ".docx"}
LARGEST, FRESH = 20_000_000, 300        # bytes; seconds a file must have been left alone
MANY = 30               # files of one kind in a folder: with more they are a series (invoices, say), of which a few do
ONLINE = 0x441000       # (Windows: it is only in the cloud, and would be fetched if it were opened)
HOLD = re.compile(intake._bare(intake.WORDS))
Item = namedtuple("Item", "key at version name series why path top")
PRIVATE, SECRET, AWAY, LARGE, JUST = "private", "secret", "online", "large", "fresh"        # why it is not read


class Gone(Exception):
    """It was moved, is open in another program, or changed this minute: there is nothing wrong with it."""


def folders():
    """Those they chose. Anything else that stands there by mistake is an error: guessing could read what they never allowed."""
    given = settings.load()["folders"]
    given = [given] if isinstance(given, str) else given
    if not isinstance(given, list) or not all(isinstance(f, str) and Path(f).is_absolute() for f in given):
        raise RuntimeError('"folders" in settings.json must be a list of whole paths: correct it, no document is read until then')
    return [Path(f) for f in given]


def whole():
    return all(f.is_dir() for f in folders())


def _plain(text):
    return intake._bare(re.sub(r"[_\-.\\/]+|(?<=[a-z])(?=[A-Z])", " ", text))


def private(text):
    """Whether a name or a title says by itself that it is not for an AI."""
    plain = _plain(text)
    return bool(HOLD.search(plain) or intake.private(plain, []))


def told(text):
    """A title or a name as somebody wrote it, in one line, without addresses: a link can let a stranger in."""
    text = re.sub(r"\b[a-z][\w+.-]*:/*\S*[/.@]\S*|\bwww\.\S+|(?<![\w@])[\w-]+(?:\.[\w-]+)+[/?]\S*", "[link]", intake.UNLINKED.sub("", text), flags=re.I)
    return " ".join(re.sub(r"\S+@\S+", "[address]", text).split())


def _look(top, f):
    st = f.stat()
    # (all folders it is in count, whichever of them they chose)
    base = Path.home() if f.is_relative_to(Path.home()) else Path(f.anchor)
    own, where = str(f.relative_to(base)), computer._same(f)
    why = SECRET if computer.secret(f, base) else \
        PRIVATE if private(own) else \
        AWAY if getattr(st, "st_file_attributes", 0) & ONLINE else LARGE if st.st_size > LARGEST else JUST if time.time() - st.st_mtime < FRESH else ""
    return Item(hashlib.sha256(where.encode("utf-8", "replace")).hexdigest()[:12], st.st_mtime, f"{st.st_size}-{int(st.st_mtime)}", intake.UNLINKED.sub("", computer._told(f.name)), "", why, f, top)


def there(chosen=None):
    out, own = {}, [computer._same(d) + "/" for d in (store.home(), settings.folder(), *store.beside())]
    for top in folders() if chosen is None else chosen:
        for f in computer.files(top, KINDS):
            try:
                if not computer._same(f).startswith(tuple(own)):
                    item = _look(top, f)
                    out.setdefault(item.key, item)
            except OSError:
                continue
    kind = lambda i: f"{computer._same(i.path.parent)} {i.path.suffix.lower()}"
    many = Counter(map(kind, out.values()))
    return {k: i._replace(series=kind(i)) if many[kind(i)] > MANY else i for k, i in out.items()}


def again(item):
    try:
        return _look(item.top, item.path)._replace(series=item.series)
    except OSError:
        return None


def read(item):
    try:
        raw = item.path.read_bytes()
    except OSError as e:
        raise Gone() from e
    return hashlib.sha256(raw).hexdigest()[:16], dict(enumerate(extract.pages(item.path), 1))
