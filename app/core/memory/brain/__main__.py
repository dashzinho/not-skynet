"""python -m brain start                                       a new brain, where there is none
                search | read | map | check | index        looking
                brief                                        what an AI is told when it connects (brief.py)
                where                                        which message a line was made of, in your own terminal
                add | inbox | release                        papers
                forget                                       take something out for good
                plug [--act] | unplug                        an AI: the brain learns from it (feed.py), and it looks things up
                                                             there (connect.py). Without a name: what is plugged in
                tend                                         a few pages put in order now, as every night (tend.py)
                undo                                         what was learnt and tidied last night, taken back
                undo --groups                                only what it changed in the groups
                sources [documents once | nightly | off]     what it may read by itself, and how that stands (lookup.py); release: what
                                                             was held, remove: take back all that came from there
                sources calendar connect | once | nightly | off | remove, sources history show | once | ...
                                                             the same for these; show: what would be read; a yes is given in the window alone
                ask documents once | nightly | off | remove   the same, asked in a window of its own (ask.py): the screen opens it
                look [on | off]                              what is on this computer: projects, programs, where documents are (computer.py)
                counts                                       how it stands, in numbers only, for a screen that shows it (health.py)
                run | stop | mcp                             the program that reads all that by itself, its end, and the plug for an AI

What changes anything is for the person alone, at a keyboard: an AI that runs commands is refused."""
import argparse
import getpass
import json
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

from . import ask, brief, checks, computer, connect, conversations, documents, feed, files, gate, health, intake, lately, lookup, named, outside, settings, store, tend, write
from .start import start
from .search import search


def run(once=False, again=False):
    """One of these at a time: a second one ends at once."""
    last = ""

    def tell(line):
        nonlocal last
        if line != last:        # (what stays wrong is said once)
            print(line, flush=True)
            settings.note(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {line}")
        last = line

    with settings.only(settings.folder() / "run.lock") as mine:
        if not mine and not again:          # (somebody may only have looked whether it runs: health.py)
            time.sleep(1)
            return run(once, True)
        if not mine:
            print("It is running already.")
            return 0
        heard, mine, stop = 0, _code(), settings.folder() / "stop"
        stop.unlink(missing_ok=True)
        owned = Owned()
        his = owned.pid
        while True:
            now = _code()
            if not now:             # (new code takes the place of the old at this very moment)
                time.sleep(3)
                now = _code()
            if stop.exists() or not now:        # (told to, or uninstalled)
                stop.unlink(missing_ok=True)
                return 0
            if owned.left():                    # (it belongs to an assistant, and that is gone)
                tell("The assistant it belongs to is gone: it ends, and starts again with it.")
                return 0
            # (an update puts new code here before it is tested: it is gone on with once the assistant himself was started
            # anew, and only if it loads. Without an assistant the installer starts it anew)
            if now == mine:
                his = owned.pid
            elif owned.pid != his and time.time() - max(at for _, at in now) > 30:
                if _loads():
                    break
                tell("The new program does not load: it goes on with the one from before.")
                mine, his = now, owned.pid
            for part in ("name", "papers", "conversations", "night", "sources"):
                try:
                    if part == "name":
                        named.step(tell)
                    elif part == "papers" and settings.load()["papers"]:
                        intake.step(tell)
                    elif part == "conversations" and (time.time() - heard >= 60 or conversations.asked()):
                        heard = time.time()
                        outside.step(tell)
                        conversations.gather()
                    elif part == "night" and heard and (conversations.asked() or conversations.due() and not settings.resting()):
                        at_once = conversations.asked()
                        (settings.folder() / "now").unlink(missing_ok=True)
                        if at_once:
                            lookup.nightly(0, tell, True)
                        outside.step(tell, at_once=True)
                        conversations.night(tell)
                    elif part == "sources" and (settings.resting() or not conversations.due()) and not conversations.asked():       # (one thing at a time: what they said goes first)
                        lookup.step(tell)
                except Exception as e:      # (a folder that is away for a moment: it goes on when it is back)
                    tell(f"{part}: not possible now: {type(e).__name__}" + ("" if part == "sources" else f": {e}"))       # (what it says could name what it was reading)
            if once:
                return 0
            time.sleep(3)
    return _on()


class Owned:
    """Whether the assistant that started this has gone: it touches the "owner" file every minute (app/core/engine/run/instance.js). One
    that was old already when this started says nothing: this runs without an assistant then. A PC that slept makes the file old
    as well, so it is looked at some eighty times, awake, before it counts. pid: which one of him wrote it last."""
    LOOKS, GONE = 80, settings.GONE

    def __init__(self):
        self.seen, self.looks, self.pid = self._at(), 0, None
        self._who()
        self.ours = time.time() - self.seen < self.GONE

    @staticmethod
    def _at():
        try:
            return (settings.folder() / "owner").stat().st_mtime
        except OSError:
            return 0.0

    def _who(self):
        try:
            self.pid = json.loads((settings.folder() / "owner").read_text(encoding="utf-8")).get("pid")
        except (OSError, ValueError, AttributeError):       # (as it was)
            pass

    def left(self):
        at = self._at()
        if at != self.seen:
            self.seen, self.looks, self.ours = at, 0, bool(at)
            self._who()
        self.looks += 1
        return self.ours and self.looks > self.LOOKS and time.time() - at > self.GONE


def _loads():
    """Whether the code as it is now starts, tried in a program of its own."""
    try:
        return subprocess.run([sys.executable, "-c", "import brain.__main__"], cwd=Path(__file__).resolve().parents[1], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _on():
    """It goes on as a new program, with its new code."""
    subprocess.Popen([sys.executable, "-m", "brain", "run"], cwd=Path(__file__).resolve().parents[1],
                     creationflags=getattr(subprocess, "DETACHED_PROCESS", 0), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 0


def _code():
    try:
        return [(str(f), f.stat().st_mtime) for f in sorted(files().values()) if f.suffix == ".py"]
    except OSError:
        return [("", time.time())]


def at_keyboard():
    """Whether a person can be typing: what an AI runs has no terminal behind it. (On Windows isatty also says yes to NUL.)"""
    if not (sys.stdin and sys.stdin.isatty()):
        return False
    if sys.platform != "win32":
        return True
    import ctypes
    import msvcrt
    from ctypes import wintypes
    return bool(ctypes.windll.kernel32.GetConsoleMode(wintypes.HANDLE(msvcrt.get_osfhandle(sys.stdin.fileno())), ctypes.byref(wintypes.DWORD())))


def _plug(name, out=False, act=False):
    """Both halves of it, each said for itself. The tool's own settings are only touched on a yes. act: it may hand things over
    to be done too; plugged in again without that, it may only look."""
    if act and name == "not-skynet":
        raise write.Refused("He is the one who acts.")
    key = gate.new() if act else None
    learns, what = name in feed.load(), connect.how(name, out, key)
    if out and not learns and not what:
        raise write.Refused(f"{name} is not plugged in.")
    if not act and gate.drop(name):
        print(f"{name} may not hand anything over any more.")
    print(feed.unplug(name) if out and learns else feed.plug(name) if not out and not learns else f"The brain {'did not learn from ' + name if out else 'learns from ' + name + ' already'}.")
    if name == "not-skynet":        # (he looks in it by himself)
        if out:
            print("He can still look things up here: he is installed with it.")
        return
    if act:
        print(f"\n{name} may then ask your assistant to do things on this PC. What sends, pays or deletes still waits for your own yes.")
        if not what and input("Let it? [y/n] ").strip().lower() not in ("y", "yes"):
            print("Left as it is.")
            return
        if not what:
            gate.keep(name, key)
    if not what:
        print("It can still look things up here until the server called brain is taken out of its own settings." if out else
              f"For {name} to look things up here, give it this server in its own settings:\n{connect.entry(name, key)}")
        return
    print(f"\n{'To take out its way to look things up here' if out else 'To let it look things up here too'}, this runs{'' if out else ' (an older server called brain is replaced)'}:\n  {subprocess.list2cmdline(what).replace(key or chr(0), '(its key)')}")
    if input("Do it? [y/n] ").strip().lower() not in ("y", "yes"):
        print("Left as it is.")
        return
    fine, said = connect.run(what) if out else connect.join(name, key)
    if fine and act:
        gate.keep(name, key)
    if not fine:
        print(f"That did not work: {said.replace(key or chr(0), '(its key)')}")
    else:
        print("Done." if out else "Done. It answers: open a new conversation there and ask it something about you." if connect.works() else "Done, but the brain does not answer it yet: see brain check.")


def _where(text):
    """The lines that hold this, each with what is known of where it is from, and the message itself where that is kept."""
    kept, out = lately.receipts(), []
    for page in store.pages().values():
        for _, line, _ in lately._lines(page):
            if text.lower() not in line.lower() and text.lower() not in write.shown(line):
                continue
            x = lately.receipt(kept, page.id, line)
            out.append(f"{page.id}: {line}\n   " + (f"said on {x['said']} to {x['by']}, learnt {x['learnt'].replace('T', ' ')}" if x else "origin not kept"))
            if x:
                there = (t for f in sorted((conversations.folder() / x["by"]).rglob("*")) if f.suffix in (".jsonl", ".reading")
                         for t in map(conversations._parse, conversations._lines(f.read_text(encoding="utf-8", errors="replace"))) if t and feed.ident(t) == x["msg"])
                said = next(there, None) if x["msg"] else None
                out.append(f"   {'You' if said['who'] == 'person' else 'It'}: {said['text']}" if said else "   The message is not kept, or it was made of several.")
    return "\n".join(out) or "No line holds that."


def _yes(question):
    return input(f"{question} [y/n] ").strip().lower() in ("y", "yes")


def _sources(name, turn, key="", folders=None):
    """What the brain may read by itself: they see what there is and who would read it before they say yes."""
    who, leaves = lookup.reader()
    source, asked = lookup.SOURCES[name], lookup.asks(name)
    if asked and turn in ("once", "nightly") or turn == "connect":      # (a terminal is no hand: a program can type in one)
        done = _connect(source, name) if turn == "connect" else _ask(name, turn)
        print(done.say)
        return done.ok
    if turn == "show":
        items = source.there(source.found()).values() if asked else ()
        print("\n\n".join(lookup._clean(source.read(i)[1][1]) for i in sorted(items, key=lambda i: -i.at)) or "There is nothing to show.")
        return True
    if turn == "release" and asked:
        print(lookup.release(name, None).say)
        return False
    if turn in ("once", "nightly") and (off := lookup.switched_off(name)):
        print(f"{off[0].upper()}{off[1:]}. Switch it on there first.")
        return False
    if who == lookup.TOOLS and turn in ("once", "nightly", "release"):
        print(f"Not possible now: {lookup.barred(name)}. With another AI as the worker it is (settings.json).")
        return False
    where = f"What it reads goes to {who}, the AI that reads for your brain." if leaves else f"{who[0].upper()}{who[1:]}, reads it. Nothing of it leaves."
    if turn == "off":
        lookup.turn(name, "off")
        print(f"It reads {source.MINE} no more. What it learnt from {'it' if asked else 'them'} stays; to take that back: {lookup.command(f'sources {name} remove')}{_after(source)}")
        return True
    if turn == "remove":
        print(f"Everything that came from {source.MINE} goes from the pages. The older versions of all pages go too, so last night can no longer be undone. {f'{source.MINE.capitalize()} stays as it is.' if asked else 'Your files stay as they are.'}{_after(source)}")
        done = lookup.take_back(name) if _yes("Remove it?") else write.Done(False, "Left as it is.")
        print(done.say)
        return done.ok
    if turn == "release" and not key:
        items = lookup.held(name)
        print("\n".join([*(f"{i.key}  {time.strftime('%Y-%m-%d', time.localtime(i.at))}  {i.path}" for i in items),
                         f"These look private, and no AI has seen them. To let one be read: {lookup.command(f'sources {name} release NUMBER')}" if items else "Nothing is held."]))
        return True
    if turn == "release":
        item = next((i for i in lookup.held(name) if i.key == key), None)
        done = write.Done(False, f"Nothing that is held is called {key}.") if not item else lookup.release(name, item) if _yes(f"{where} Let it read {item.path}?") else write.Done(False, "Left as it is.")
        print(done.say)
        return done.ok
    folders = [Path(f).expanduser().resolve() for f in folders or ()] or documents.folders() or computer.shelves()
    if gone := [f for f in folders if not f.is_dir()]:
        print(f"There is no folder {gone[0]}.")
        return False
    there = lookup.SOURCES[name].there(folders)
    n = Counter(i.why for i in there.values())
    print("In these folders (others: --folder PATH, once for each):\n" + "\n".join(f"  {f}" for f in folders))
    print(f"{len(there)} found. {n[documents.PRIVATE]} look private and {n[documents.SECRET]} speak of passwords or keys: they are not read." + (f" {n[documents.AWAY]} are only online and are not opened." if n[documents.AWAY] else "")
          + (f" {n[documents.LARGE]} are too large." if n[documents.LARGE] else ""))
    print(f"{where}\nIt keeps what is worth knowing and notes where each thing came from. Papers that look private (identity, pay, tax, bank, health) are held back until you release them. It can miss one: leave out a folder where that must not happen.")
    goes_on = _goes_on(name, folders)
    if not _yes(f"Read the newest {lookup.ONCE} that were not read yet?{f' {goes_on}' if goes_on else ''}" if turn == "once" else "Read every night what is new?"):
        print("Left as it is.")
        return False
    old = turn == "once" or not goes_on and _yes(f"Also read what is there already, the newest {lookup.ONCE} now?")
    lookup.turn(name, turn, old, folders)
    waits = lookup.state(name)["waits"]
    print((f"{waits} will be read, one after the other. How it goes: {lookup.command('sources')}" if waits else "There is nothing new to read now.") + ("" if health.running() else f" The brain's program is not running: it reads when that is started ({lookup.command('run')})."))
    return True


def _after(source):
    return f"\n\n{source.AFTER}" if hasattr(source, "AFTER") and source.stored() else ""


def _connect(source, name):
    """What must be given before it can be read: they type it, it is tried, and it is only kept on their yes in the window."""
    if not hasattr(source, "tried"):
        return write.Done(False, f"There is nothing to connect for {source.MINE}.")
    given, called = source.tried(getpass.getpass(source.ASKED))
    with settings.only(settings.folder() / "ask.lock") as alone:
        said = alone and ask.yes("Your brain", f"Keep this address for {source.MINE}?", f"It is {called}. The address is kept locked to your Windows account; a program that runs as you could open it.\n\n"
                                 "Nothing is read yet: that is asked next, when you choose how often. If another one was read until now, that stops.", "Yes, keep it")
    if not said:
        return write.Done(False, "Left as it is.")
    lookup.turn(name, "off")        # (the yes was for another one)
    source.keep(given)
    return write.Done(True, f"It is kept. To let the brain read it: {lookup.command(f'sources {name} nightly')}, or once. Or on the brain's screen, in \"What it may read\".")


FOLDERS = 12            # as many as its window shows by name


def _goes_on(name, folders):
    """What a reading once means for the one every night, where that is on: there is one list of folders."""
    same = {*map(computer._same, folders)} == {*map(computer._same, documents.folders())}
    return "" if lookup.mode(name) != "nightly" else "Every night goes on." if same else "Every night goes on too, from now on only in these folders."


def _ask(name, turn, old=False, folders=None):
    """The same decision, made in the brain's own window. It says what would be read and by whom, and only their own hand can agree."""
    if turn == "now":           # (no decision: it changes when, never what)
        done = conversations.ask_now()
        return write.Done(True, "It reads what is new now: your talks with your AIs, and what is read every night here. That takes a few minutes.") if done.ok else done
    who, leaves = lookup.reader()
    source, asked = lookup.SOURCES[name], lookup.asks(name)
    mine, reads = source.MINE, turn in ("once", "nightly")
    if turn in ("once", "nightly") and who == lookup.TOOLS:
        return write.Done(False, f"Not possible now: {lookup.barred(name)}.")
    if reads and (off := lookup.switched_off(name)):
        return write.Done(False, f"{off[0].upper()}{off[1:]}. Switch it on there first.")
    # (where it really is: by another name it would look harmless to them, and to the code that holds back what is private)
    folders = [] if asked else [Path(f).resolve() for f in folders or ()] or documents.folders()
    named = source.found() if asked and reads else ()
    if asked and reads and not named:
        return write.Done(False, source.NONE)
    if reads and not asked:
        if not folders or not all(f.is_dir() for f in folders) or any(str(f).startswith(("\\\\", "//")) for f in folders):
            return write.Done(False, "Choose a folder that is there, on this computer.")
        if len(folders) > FOLDERS:
            return write.Done(False, f"Choose at most {FOLDERS} folders, or the one they are in.")
    where = f"The first pages of what it reads go to {who}, the AI that reads for your brain." if leaves else f"{who[0].upper()}{who[1:]}, reads it. Nothing of it leaves."
    listed = "\n".join(f"    {f}" for f in folders)
    held = "Papers that look private (identity, pay, tax, bank, health) are held back. It can miss one: leave out a folder where that must not happen."
    goes_on = "" if asked else _goes_on(name, folders)
    about = ""
    if asked and reads:
        where = where.replace("The first pages of what it reads go", "What it reads goes")
        about = f"{source.WHAT}\n\n{source.where(named)}\n\n{source.HOW['nightly' if lookup.mode(name) == 'nightly' else turn]}\n\n{where}\n\n{source.HELD}"
    head, text, button = {
        "once": (f"May the brain read {mine} once?", f"The newest {lookup.ONCE} that it has not read yet, in:\n{listed}\n\n{where}\n\n{held}" + (f"\n\n{goes_on}" if goes_on else ""), "Yes, read them"),
        "nightly": (f"May the brain read {mine} every night?", f"Only what is new, up to {lookup.NIGHTLY} a night{f', and now the newest {lookup.ONCE} that are there' if old else ''}, in:\n{listed}\n\n{where}\n\n{held}", "Yes, every night"),
        "off": (f"Stop reading {mine}?", f"What it learnt from {'it' if asked else 'them'} stays.{_after(source)}", "Yes, stop"),
        "remove": (f"Take back all that came from {mine}?", "It goes from the pages, and reading stops. The older versions of all pages go too, so last night can no longer be undone. Your files stay as they are." + (f"{_after(source)}\n\nWhat was already sent to the AI that reads cannot be fetched back." if asked else ""), "Yes, take it back"),
    }[turn]
    text = about or text
    with settings.only(settings.folder() / "ask.lock") as alone:
        said = ask.yes("Your brain", head, text, button) if alone else False
    if not said:
        return write.Done(False, "Left as it is." if said is False else "No window can be shown here, and without one this stays as it is." if asked and reads else f"No window can be shown here. In a terminal: {lookup.command(f'sources {name} {turn}')}")
    if turn == "remove":
        return lookup.take_back(name)
    if turn != "off" and lookup.reader()[0] != who:
        return write.Done(False, "Another AI reads for the brain since the question was asked. Left as it is.")
    try:
        lookup.turn(name, turn, old or turn == "once" or asked, folders if turn != "off" and not asked else None, named)
    except OSError as e:
        if asked and str(e) == source.DOWN:
            return write.Done(False, f"{str(e)[0].upper()}{str(e)[1:]}. Left as it is." + (f" {source.HINT}" if lookup.through(name) else ""))
        raise
    waits = lookup.state(name)["waits"]
    return write.Done(True, f"It reads {mine} no more." if turn == "off" else f"{waits} will be read, one after the other." if waits else
                      "From now on it reads every night what is new." if lookup.mode(name) == "nightly" else "There is nothing new to read now.")


def _about(name):
    """For the screen: what the sources are called, the others it shows and how often they are read; and of one of those what its window will say, without
    a host or a name of a thing."""
    source = lookup.SOURCES[name]
    others = {n: lookup.mode(n) for n, s in lookup.SOURCES.items() if lookup.asks(n) and getattr(s, "OFFERED", True)}
    talks, rest = conversations.going(), lookup.going()
    going = {"talks": talks["talks"], "queue": rest["queue"], "stuck": not talks["talks"] and (rest["stuck"] or talks["stuck"] and not rest["queue"]), "last": max(talks["last"], rest["last"])}
    return {"names": {n: store.called(n) for n in store.SOURCES}, "others": others, "through": {n: via for n in others if (via := lookup.through(n))}, "going": going, **({"what": source.WHAT, "kept": source.HELD, "how": source.HOW, "ready": bool(source.found()), "none": source.NONE,
                                  "connect": lookup.command(f"sources {name} connect") if hasattr(source, "tried") and (source.stored() or not source.found()) else ""} if lookup.asks(name) else {})}


def main(argv=None):
    if sys.stdout:      # (none under pythonw)
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="brain")
    sub = ap.add_subparsers(dest="do", required=True)
    s = sub.add_parser("search", help="what the brain knows about something")
    s.add_argument("question", nargs="+")
    s.add_argument("-k", type=int, default=6)
    s.add_argument("--type", action="append", choices=sorted(set(store.FOLDERS.values())))
    sub.add_parser("read", help="one page, whole").add_argument("page")
    sub.add_parser("start", help="make a new brain, where there is none")
    sub.add_parser("replug", help="the AIs that still go to it by an older place, for the assistant and the installer")
    sub.add_parser("brief", help="what an AI is told when it connects")
    sub.add_parser("where", help="which message a line was made of").add_argument("line", nargs="+")
    sub.add_parser("map", help="every page in a line")
    sub.add_parser("check", help="are the pages sound, and does the search still find what it must")
    sub.add_parser("counts", help="how it stands, in numbers only, for a program")
    sub.add_parser("index", help="write index.md")
    p = sub.add_parser("forget", help="take something out for good")
    p.add_argument("phrase", nargs="+"), p.add_argument("--paper", action="store_true"), p.add_argument("--yes", action="store_true")
    p = sub.add_parser("add", help="a file for the brain to read")
    p.add_argument("path"), p.add_argument("--source", default="they added it")
    sub.add_parser("now", help="read what waits at once, not at the next hour")
    sub.add_parser("account", help="what became of each thing that was read")
    sub.add_parser("inbox", help="what was dropped in, and what became of it")
    sub.add_parser("release", help="let the AIs have a held paper").add_argument("id")
    for name, what in (("plug", "learn from what is done with an AI, and let it look things up here"), ("unplug", "stop that")):
        p = sub.add_parser(name, help=what)
        p.add_argument("source", nargs="?" if name == "plug" else None)
        if name == "plug":
            p.add_argument("--act", action="store_true", help="it may also hand things over to be done")
    sub.add_parser("undo", help="take back what was learnt and tidied last night").add_argument("--groups", nargs="?", const="..", metavar="FROM..TO", help="only what it changed in the groups, then or between two moments of the history")
    sub.add_parser("tend", help="put a few pages in order now").add_argument("-n", type=int, default=tend.PAGES)
    sub.add_parser("look", help="look now at what is on this computer; on or off: whether that is done each night").add_argument("turn", nargs="?", choices=("on", "off"))
    p = sub.add_parser("sources", help="what the brain may read by itself: off, once, or every night what is new")
    p.add_argument("name", nargs="?", choices=tuple(lookup.SOURCES)), p.add_argument("turn", nargs="?", choices=("once", "nightly", "off", "release", "remove", "connect", "show")), p.add_argument("id", nargs="?")
    p.add_argument("--folder", action="append", help="read in this one (once for each)")
    p.add_argument("--json", choices=("state", "folders"), help="how it stands, or what is in which folder, for a program")
    p = sub.add_parser("ask", help="the same decision in a window of the brain's own, where only a hand can agree")
    p.add_argument("name", choices=(*lookup.SOURCES, "folder")), p.add_argument("turn", nargs="?", choices=("now", "once", "nightly", "off", "remove"))
    p.add_argument("--folder", action="append"), p.add_argument("--old", action="store_true", help="also what is there already")
    sub.add_parser("outside", help="what was changed in the pages from outside, and what became of it")
    sub.add_parser("run", help="read what is dropped in and what is said, until it is stopped").add_argument("--once", action="store_true")
    sub.add_parser("stop", help="end that program, until it is started again")
    sub.add_parser("mcp", help="the plug for an AI")
    for p in sub.choices.values():
        p.add_argument("--as", dest="by", default="person", help="who is asking")
    a = ap.parse_args(argv)
    # (the assistant that is installed with it plugs itself in, once; and "undo that", said to it, is the person's word: it
    # is the app that hears it, no AI, and it only reaches names of groups, never a page)
    by_app = a.by == "app" and (a.do == "plug" and a.source == "not-skynet" or a.do == "undo" and a.groups or a.do == "replug")
    if a.do == "plug" and not a.source:
        print("\n".join(health.text()))
        return 0
    if a.do in ("forget", "add", "release", "plug", "unplug", "replug", "undo", "tend", "look", "stop", "where") and not at_keyboard() and not by_app or a.do == "sources" and a.turn and not at_keyboard():
        print("Only the person does this, in a terminal of their own. Tell them the command; do not look for another way.")
        return 1
    if a.do in ("start", "forget", "add", "undo"):
        try:
            if a.do == "forget" and not a.paper:       # (what was said this very minute too)
                conversations.gather()
            done = {"start": start,
                    "forget": lambda: (intake.forget_paper if a.paper else write.forget)(" ".join(a.phrase), a.by, a.yes),
                    "undo": lambda: conversations.undo_groups(*a.groups.partition("..")[::2]) if a.groups else conversations.undo(),
                    "add": lambda: intake.hand_over(a.by, a.source, a.path)}[a.do]()
        except write.Refused as e:
            done = write.Done(False, str(e))
        print(done.say)
        return 0 if done.ok else 1
    if a.do == "replug":
        print("\n".join(connect.replug()))
        return 3 if connect.lags() else 0       # (the app keeps the old program for as long as one goes by it)
    if a.do in ("plug", "unplug"):
        try:
            print(feed.plug(a.source)) if by_app else _plug(a.source, a.do == "unplug", getattr(a, "act", False))
        except write.Refused as e:
            print(e)
            return 1
        return 0
    if a.do == "account":
        for x in health.became():
            print(health.when(x["at"]), x["tool"], x["id"], x["became"], x.get("why", ""), " ".join(x.get("pages", [])), f"{x['lines'][0]} of {x['lines'][1]} lines" if "lines" in x else f"{x['out']} left out" if x.get("out") else "")
        return 0
    if a.do == "outside":
        print("\n".join(outside.listed()) or "Nothing was changed from outside.")
        return 0
    if a.do == "counts":        # (whoever asks: it only looks, and tells no name)
        print(json.dumps(health.counts()))
        return 0
    if a.do == "now":           # (whoever asks: it changes when, never what)
        done = conversations.ask_now()
        print(done.say)
        return 0 if done.ok else 1
    if a.do == "tend":
        conversations.tidy(a.n)
        return 0
    if a.do == "look":
        if a.turn:
            write.put(settings.folder() / "settings.json", json.dumps({**settings.read("settings.json", {}), "looks": a.turn == "on"}))
        if a.turn == "off":
            print("It no longer looks. What it found stays on the pages.")
        elif not settings.load()["looks"]:
            print("It does not look at this computer. To let it: brain look on")
        elif not computer.look():
            print("Nothing has changed.")
        return 0
    if a.do == "ask":
        if a.name == "folder" or not a.turn:
            print(json.dumps({"folder": ask.folder()}))
            return 0
        try:
            done = _ask(a.name, a.turn, a.old, a.folder)
        except (RuntimeError, write.Refused, OSError) as e:
            done = write.Done(False, str(e))
        print(json.dumps({"ok": done.ok, "say": done.say}))
        return 0 if done.ok else 1
    if a.do == "sources" and a.json:
        name = a.name or next(iter(lookup.SOURCES))
        print(json.dumps(lookup.look("documents", [Path(f) for f in a.folder or ()]) if a.json == "folders" else {**lookup.state(name), **_about(name), "once": lookup.ONCE, "night": lookup.NIGHTLY, "possible": lookup.reader()[0] != lookup.TOOLS, "running": health.running()}))
        return 0
    if a.do == "sources":
        if a.turn:
            try:
                return 0 if _sources(a.name, a.turn, a.id, a.folder) else 1
            except (RuntimeError, write.Refused, OSError) as e:
                print(e)
                return 1
        said, wrong = lookup.text()
        print("\n".join([*(said or ["It reads nothing by itself. To let it: " + lookup.command("sources documents once") + ", or nightly"]), *(f"WRONG: {w}" for w in wrong)]))
        return 0
    if a.do == "stop":
        with settings.only(settings.folder() / "run.lock") as idle:
            if not idle:
                write.put(settings.folder() / "stop", "")
        print("It was not running." if idle else "It stops in a moment, or after what it is reading now.")
        return 0
    if a.do == "mcp":
        from . import mcp
        return mcp.serve(a.by)
    if a.do == "run":
        return run(a.once)
    if a.do == "release":
        print(intake.release(a.id))
        return 0
    if a.do == "inbox":
        for _, i in intake.items(intake.held()) + intake.items(intake.files()):
            print(f"{i['id']}  {i['added']}  {i['state']:9} {i['name']}" + (f" -> {i['page']}" if i.get("page") else f": {i['why']}" if i.get("why") else ""))
        return 0

    if a.do == "search":
        hits = search(" ".join(a.question), a.k, a.type)
        for h in hits:
            print(f"--- {h['page']} ({h['type']}, {h['date']})\n{h['text']}\n")
        if not hits:
            print("Nothing about that in the brain.")
        return 0
    if a.do == "where":
        print(_where(" ".join(a.line)))
        return 0
    everything = store.pages()
    if a.do == "brief":
        print(brief.text(everything) or "There is nothing to say yet.")
        return 0
    if a.do == "read":
        page = everything.get(a.page)
        print(page.path.read_text(encoding="utf-8") if page else f"There is no page called {a.page}.")
        return 0 if page else 1
    if a.do == "map":
        print(store.index(everything))
        return 0
    if a.do == "index":
        (store.home() / "index.md").write_text(store.index(everything), encoding="utf-8", newline="\n")
        return 0
    wrong = store.problems(everything)
    asked, failed = checks.run()
    print(f"{len(everything)} pages, {len(wrong)} problems; {len(asked) - len(failed)} of {len(asked)} memory questions answered")
    for line in wrong + [f"not found: {c['q']}" for c in failed]:
        print("-", line)
    print("\n" + "\n".join(health.text()))
    return 1 if wrong or failed else 0


if __name__ == "__main__":
    sys.exit(main())
