"""What they set, and what is kept beside the pages but is none of them: the folder learning next to the wiki (settings, before; or BRAIN_SETTINGS)."""
import json
import os
import re
from contextlib import contextmanager
from pathlib import Path

from . import store

# worker, model: the AI that reads. "claude" (Claude Code), "codex" (model "" is its own choice), and two that send nothing out of this
# PC: "ollama" (any model it holds), "local" with "url" (a server here that speaks the OpenAI protocol).
# meanwhile: another worker for as long as it stands there (an assistant that is told to stay on this PC sets it)
# papers: false leaves the inbox alone (an assistant that reads the pages must know that a paper's words are not the person's)
# reads: when the conversations are read, one hour or several ["13:00", "22:00"]: the pages are put in order after the last; tends: whether the pages are put in order after that (tend.py)
# sources: what they let the brain read by itself, {the name of a source (store.SOURCES): "off" | "once" | "nightly"}, and folders: the documents of which folders (lookup.py). What is not there was never asked
# paused: nothing is read by itself, until they switch it on again (the assistant's Settings, Routines); what they ask for at once still is
# readsAfter: when the hours above were last changed (a time): one that lies before it is not made up for (the assistant's app/core/engine/run/runs.js)
# looks: whether this program looks at the computer itself each night (computer.py); projects: the folder they keep theirs in, "" finds the usual ones
DEFAULT = {"worker": "claude", "model": "sonnet", "papers": False, "reads": "22:00", "readsAfter": 0, "tends": True, "paused": False, "held": False, "looks": False, "projects": "", "sources": {}, "folders": [], "url": "", "meanwhile": {}}


def folder() -> Path:
    """learning beside the wiki, or settings, its name before 29 Dec 2026; ~/.brain where the pages are in a folder of another
    name. The assistant goes by the same rule (app/core/engine/settings/paths.js, notskynet_paths.py)."""
    if os.environ.get("BRAIN_SETTINGS"):
        return Path(os.environ["BRAIN_SETTINGS"])
    home = store.home()
    if home.name.lower() not in store.NAMES:
        return Path.home() / ".brain"
    sets = [home.parent / n for n in ("learning", "settings")]
    # (a folder of their own that happens to be called wiki: its settings are where they were)
    old = Path.home() / ".brain"
    if home.name.lower() == "wiki" and home.parent.name.lower() not in ("not-skynet-brain", "brain") and old.is_dir():
        sets.append(old)
    return next((d for d in sets if d.is_dir()), sets[home.name.lower() == "pages"])


def read(name, default):
    """A file of this folder. One that is damaged is an error: guessing could send to the cloud what they keep here."""
    path = folder() / name
    try:
        return {**default, **json.loads(path.read_text(encoding="utf-8"))}
    except FileNotFoundError:
        return dict(default)
    except (ValueError, TypeError) as e:
        raise RuntimeError(f"{path} cannot be read ({e}): correct it, nothing is done until then") from e


def load():
    return read("settings.json", DEFAULT)


def private():
    """The sources whose lines are told only when they ask: also one whose file is gone, or changed, while its lines still stand."""
    try:
        return {*store.SOURCES, *load()["sources"]}
    except RuntimeError:
        return {*store.SOURCES}


def resting():
    """Nothing is read by itself: this reading is switched off, or everything is ("held")."""
    s = load()
    return bool(s["paused"] or s["held"])


def switched_off(server):
    """Whether they switched this account off where the assistant and its routines use it too (its Settings; app/core/engine/run/instance.js
    writes it here). Without an assistant nothing is. One that cannot be read counts as off: it is read when that is known."""
    try:
        said = json.loads((folder() / "owner").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False
    except (OSError, ValueError):
        return True
    return isinstance(said, dict) and server in (said.get("off") or ())


GONE = 240          # seconds without a word of the assistant ("owner"), and it is gone


def told_hour(now):
    """The hour of reading that has come, as the assistant's clock says it each minute in "owner" (app/core/engine/run/clock.js). 0
    without an assistant, once it is gone, and when it says none: the brain goes by its own clock then. It is the same hour either way,
    so what was read for it is not read again when one takes over from the other."""
    path = folder() / "owner"
    try:
        hour = json.loads(path.read_text(encoding="utf-8")).get("hour")
        return hour if isinstance(hour, (int, float)) and hour <= now and abs(now - path.stat().st_mtime) < GONE else 0
    except (OSError, ValueError, AttributeError):
        return 0


def hours():
    """The hours of reading, [(hour, minute)], the last of the day at the end."""
    reads = load()["reads"]
    return sorted(tuple(map(int, str(h).split(":"))) for h in (reads if isinstance(reads, list) and reads else [reads]))


@contextmanager
def only(path):
    """Yields whether nobody else holds this file now. It is let go by itself when a program ends, however it ends."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        try:
            f.seek(0)
            try:
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            except ImportError:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            yield False
            return
        try:
            yield True
        finally:
            if os.name == "nt":
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def note(line, name="intake.log"):
    folder().mkdir(parents=True, exist_ok=True)
    path = folder() / name
    with open(path, "a+b") as f:
        if f.tell():
            f.seek(-1, 2)
            line = line if f.read(1) == b"\n" else "\n" + line        # (one that a stop cut off ends here)
        f.write((line + "\n").encode("utf-8"))


# What forgetting leaves alone in this folder, each with the reason. (26 Dec 2026: it went through six files by their names,
# and a seventh would have been passed over without a word. Now it goes through all that is there but these.)
LEFT = {
    "settings.json": "what they set themself: without a folder or a model it names, the brain would do other than they chose",
    "feed.json": "how far each conversation was read, by times and marks, none of its words: without it old talk is read again, and what was forgotten comes back",
    "lookup.json": "which documents, weeks and months were read, by marks of their places, none of their words: without it they are read again, and what was forgotten comes back",
    "locked": "what only Windows can open for them (locked.py): no words of a page, and turning the source off deletes it",
    "night.json": "how far today's reading is, in times and counts: it is written anew at each reading, and undo goes by it",
    "plugs.json": "when each AI last looked, and how often in vain: names of AIs, times and counts",
    "held": "papers no AI was shown: each is a whole, and goes as one (forget --paper)",
}
LOCK = ".lock"              # (empty: a program holds it while it runs, and then nobody can read it)
OWN = ("at", "tool", "id", "became")        # of a line in account.jsonl: when, which AI, a mark, and one of the program's own words
TAKEN = "taken out"


def _without(value, holds):
    if isinstance(value, dict):
        return {k: TAKEN if isinstance(v, str) and holds(v) else _without(v, holds) for k, v in value.items() if not holds(k)}
    return [_without(v, holds) for v in value if not (isinstance(v, str) and holds(v))] if isinstance(value, list) else value


def _cut(name, text, holds, word):
    """One of these files without what holds it. word: the same question for a text that is a name and nothing else."""
    name = name.removesuffix(".tmp")        # (a write that was cut off: write.put)
    if name.endswith(".json"):
        was = [json.loads(text)]
        now = _without(was, word)
        return text if now == was else json.dumps(now[0] if now else None)
    if not name.endswith(".jsonl"):
        return "".join(line for line in text.splitlines(True) if not holds(line))
    out = []
    for line in text.splitlines(True):
        try:
            x = json.loads(line)
        except ValueError:          # (cut off by a stop: nobody reads it, and what is in it cannot be told)
            continue
        its = [*x.values()] if isinstance(x, dict) else [x]         # (the names of its fields are the program's)
        if name == "account.jsonl" and isinstance(x, dict):         # (the line stays: what became of a thing is known for each)
            less = {k: v if k in OWN else _without([v], word) for k, v in x.items()}
            less = {k: v if k in OWN else v[0] if v else TAKEN for k, v in less.items()}
            out.append(line if less == x else json.dumps(less) + "\n")
        elif _without(its, word) == its:
            out.append(line)
    return "".join(out)


def unnote(text, name="", parts=False):
    """What is noted here that holds this, taken out: the words, and the pages with this name. -> [the files it could not go
    through, each with why]: they may still hold it, and whoever forgets is told."""
    # (a page may be called by a plain word, as lease: in a sentence that is not the page)
    marked = rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])" if "-" in name else rf"(?:\[\[|documents/|\"|filed as ){re.escape(name)}(?![a-z0-9-])"
    from . import store, tend, write
    there, missed = store.pages(), []
    # (a line of a page is here with its links, and they forget it as they read it: 26 Dec 2026)
    says = lambda t: text.lower() in " ".join(t.split()).lower() or text.lower() in write.shown(t)
    # (the page of Zoë Miller goes with Zoë: a name that is no page any more)
    gone = lambda t: parts and bool(name) and re.fullmatch(rf"(?:[a-z0-9-]*-)?{re.escape(name)}(?:-[a-z0-9-]*)?", t) is not None and t not in there
    holds = lambda t: says(t) or bool(name) and (re.search(marked, t) is not None or any(map(gone, re.findall(r'(?:"|\[\[)([a-z0-9-]+)(?=["\]|#])', t))))
    word = lambda t: holds(t) or bool(name) and (t == name or gone(t))
    # (tend.json has the name of a group as its words in order, tend.key, and two pages as one text, links.py)
    its = {*tend.words(text)}
    kept = lambda t: word(t) or bool(its) and its <= {*t.split()} or bool(name) and any(n == name or gone(n) for n in t.split())
    for path in sorted(folder().rglob("*")):
        rel = path.relative_to(folder())
        if rel.parts[0] in LEFT or path.suffix == LOCK or path.is_dir():
            continue
        try:
            data = path.read_bytes()
            if b"\0" in data:
                raise ValueError("it is no text")
            was = data.decode("utf-8", "replace")
            now = _cut(path.name, was, holds, kept if path.name.startswith("tend.json") else word)
            if now != was:
                write.put(path, now)
        except FileNotFoundError:       # (gone since it was listed)
            continue
        except (OSError, ValueError) as e:
            missed.append(f"{rel.as_posix()} ({'it is damaged' if isinstance(e, json.JSONDecodeError) else e if type(e) is ValueError else type(e).__name__})")
    return missed


def unread(missed):
    """The sentence for them, or nothing."""
    return f" Not looked through, so it may still be there: {', '.join(missed)}, in {folder()}. Put that right or delete it, then the same command again." if missed else ""


def gate():
    """Where the assistant lets in an AI that may act, as it says itself every minute (app/core/engine/run/instance.js, keepBrain):
    {"at": its address file, "keys": who may}; {} without one."""
    try:
        said = json.loads((folder() / "owner").read_text(encoding="utf-8"))["gate"]
        return said if all(isinstance(said.get(k), str) and said[k] for k in ("at", "keys")) else {}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def acting():
    """{name: {"hash", "since"}} of the AIs that may hand something over to be done (gate.py)."""
    try:
        kept = json.loads(Path(gate()["keys"]).read_text(encoding="utf-8"))
        return kept if isinstance(kept, dict) else {}
    except (OSError, ValueError, KeyError):
        return {}
