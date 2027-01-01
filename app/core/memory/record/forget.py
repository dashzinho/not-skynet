"""Forget: take something out of the brain for good (docs/ARCHITECTURE.md, the forget rule).

    PY memory/record/forget.py "the thing"          show what would be forgotten: the raw entries and the recall checks that
                                              mention it, and every other text file of the brain that does (the notes, what he
                                              tracks, his instructions) or that cites those entries in its `sources`
    PY memory/record/forget.py "the thing" --yes    remove those raw entries and checks, and print the files still to rewrite

Assistant then rewrites (or removes) each listed file without it; the app squashes the brain's history afterwards, so
nothing forgotten survives in an old commit, and the search index is rebuilt from what is left. Claude Code's own
transcripts of the sessions are outside the brain: they are named, never touched. With a brain of its own (engine/settings/paths.js)
this reaches only his folder and the record: that brain forgets for the person alone, and the line they type is printed."""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import raw  # noqa: E402
from search import P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CHECKS = P.data("checks.jsonl")


def matches(text, phrase):
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), str(text or ""))      # (a json file may write "é" as \u00e9)
    return phrase.lower() in text.lower()


def files():
    """Every file of the brain besides the record and the checks: the notes, what he tracks, his instructions, abilities."""
    for root, dirs, names in os.walk(P.BRAIN):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__") and os.path.join(root, d) not in (P.RAW, P.CONFIG)]
        for n in sorted(names):
            f = os.path.join(root, n)
            if f not in (CHECKS, os.path.join(P.KNOWLEDGE, "index.md")):     # (index.md: written again from the notes)
                yield f


def find(phrase):
    hits = []
    for f in raw.files():
        path = os.path.join(raw.DIR, f)
        try:
            lines = open(path, encoding="utf-8").read().split("\n")      # (not splitlines: a report from the web can hold other line ends)
        except OSError:
            continue
        for line in lines:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if matches(json.dumps({k: v for k, v in e.items() if k not in ("id", "at", "t", "kind")}, ensure_ascii=False), phrase):
                hits.append((path, e))
    ids = {e.get("id") for _, e in hits}
    notes = []
    for f in files():
        try:
            with open(f, "rb") as fh:
                head = fh.read(8192)
                if b"\0" in head:                         # a picture, a database: not text
                    continue
                t = (head + fh.read()).decode("utf-8", "replace")
        except OSError:
            continue
        cited = set(re.findall(r"r-\d{8}-\d{6}", t.split("---", 2)[1] if t.startswith("---") else "")) & ids
        if matches(t, phrase) or cited:
            notes.append(f)
    return hits, notes


def theirs(phrase):
    """What the person types to have the brain of its own forget it too: PowerShell, as the terminals here are."""
    q = lambda s: "'" + re.sub("(['\u2018-\u201b])", r"\1\1", str(s)) + "'"      # (it takes a curly quote for a straight one)
    return (f"$env:BRAIN_HOME={q(P.KNOWLEDGE)}; $env:PYTHONPATH={q(P.SHARED_CODE)}; & {q(P.PY)} -m brain forget "
            + q(phrase.replace('"', '\\"')))


def checks(phrase, take=False):
    """How many recall checks hold it; with take, they are taken out."""
    try:
        lines = list(filter(None, open(CHECKS, encoding="utf-8").read().split("\n")))
    except OSError:
        return 0
    keep = [line for line in lines if not matches(line, phrase)]
    if take and len(keep) < len(lines):
        rewrite(CHECKS, keep)
    return len(lines) - len(keep)


def rewrite(path, lines):
    tmp = path + ".tmp"
    open(tmp, "w", encoding="utf-8").write("\n".join(lines) + ("\n" if lines else ""))
    os.replace(tmp, path)


def remove(hits):
    by_file = {}
    for path, e in hits:
        by_file.setdefault(path, []).append(e)
    for path, gone in by_file.items():                    # (the entry itself, not its id: older days hold some ids twice)
        keep = []
        for line in filter(None, open(path, encoding="utf-8").read().split("\n")):
            try:
                if json.loads(line) in gone:
                    continue
            except ValueError:
                pass
            keep.append(line)
        rewrite(path, keep)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--yes"]
    if not args:
        print(__doc__); sys.exit(1)
    phrase = " ".join(args).strip()
    if len(phrase) < 3:
        print("Too short to forget safely: give a few words."); sys.exit(1)
    if P.SHARED_LOST:
        print(f"Nothing was forgotten: the brain at {P.SHARED_LOST} cannot be reached, and it may hold it. Tell them, and do it again when it is back."); sys.exit(1)
    hits, notes = find(phrase)
    if "--yes" not in sys.argv:
        print(f"{len(hits)} raw entries, {checks(phrase)} recall checks and {len(notes)} other files mention it.")
        for _, e in hits[:8]:
            print(f"- {e.get('id')} {e.get('kind')}: {str(e.get('text') or e.get('about') or '')[:100]}")
        for n in notes:
            print(f"- {n}")
        print('Run again with --yes to forget it.')
    else:
        remove(hits)
        taken = checks(phrase, take=True)
        # (14 Dec 2026: what is kept for the search is made from the record and the notes: gone with what was
        # forgotten, made again from what is left)
        try:
            import shutil
            shutil.rmtree(P.INDEX, ignore_errors=True)
        except Exception:
            pass
        print(f"Forgot {len(hits)} raw entries and {taken} recall checks.")
        for n in notes:
            print(f"Rewrite without it: {n}")
        if not notes:
            print("No other text file of the brain mentions it.")
        if P.SHARED:
            print("NOT DONE YET: the brain may hold it too, and only they can have it forgotten there. Put this line on screen for them to paste into a "
                  "terminal of their own; it says what it found and asks to be run again with --yes. Never run or type it yourself, do not repeat what is "
                  f"to be forgotten, and do not say it is forgotten before they have done it:\n{theirs(phrase)}")
        kept = os.path.join(os.path.expanduser("~"), ".claude", "projects")
        if os.path.isdir(kept):
            print(f"Not touched: the transcripts Claude Code keeps of its sessions ({kept}). They may hold it too, until they are cleaned up: tell them so once, as a fact and not a question, offer nothing more, and look for no other conversations.")
        flag = P.data("forget.flag")
        try:                                                  # (those of a forget just before this one that are still as they were)
            with open(flag, encoding="utf-8") as f:
                at = os.path.getmtime(flag)
                notes += [n for n in f.read().splitlines() if n not in notes and os.path.isfile(n) and os.path.getmtime(n) <= at]
        except OSError:
            pass
        try:
            with open(flag, "w", encoding="utf-8") as f:      # the app squashes the brain's history, once these are rewritten
                f.write("\n".join(notes))
        except OSError:
            pass
