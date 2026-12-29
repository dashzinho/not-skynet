"""What is on this computer, for an AI that has to find it: where each project is and its address online, the programs and
games, where the documents are. This program looks for itself, no AI has a part in it, and it only looks: of a document it
takes the name, never what is in it. Off until the person wants it ("looks" in the settings, or `brain look on`).

What it finds stands on the pages as what was looked up does (store.LOOKED), never as something the person said, and is
written anew when it has changed: on the page of its project, and for the rest on a page of its own. That page is linked
to each page there is on something it lists: a project, a game, a program."""
import hashlib
import json
import os
import re
import subprocess
from collections import Counter
from datetime import date, datetime
from pathlib import Path

from . import settings, store, write
from .found import lines_of
from .keys import PASSWORD, hide

NAME, TITLE, PAGE = "the-brain", "On this computer", store.HERE
KINDS = ("project", "topic", "organisation", "system")         # what a page on a program or a game is
DOCUMENTS = {".pdf", ".doc", ".docx", ".odt", ".rtf", ".txt", ".md", ".xls", ".xlsx", ".ods", ".csv", ".ppt", ".pptx", ".odp", ".epub", ".pages", ".numbers", ".key"}
PLACES, LOOSE, NAMED = 60, 25, 3        # folders with documents that are told, the newest first; names of what lies in none, and of each folder
DEEP = 4                # folders below the first that are looked into
SECRET = re.compile(r"(?i)passw|mots? de passe|kennw|senha|secret|token|recovery|2fa|otp|seed|wallet|vault|credential|(?<![a-z])(?:keys?|codes?|login|logins|pin)(?![a-z])")
MANY = 8                # folders in one: with more, only the one they are in is told
DAY = re.compile(r"(?:19|20)\d\d(?:0\d|1[0-2])(?:[0-2]\d|3[01])|(?:[0-2]\d|3[01])(?:0\d|1[0-2])(?:19|20)\d\d")
PARTS = re.compile(r"(?i)redistributable|runtime|\bdrivers?\b|\bSDK\b|update for|hotfix|language pack|\bhelper\b|targeting pack|proton |steamworks")


def _git(folder, *args):
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(folder), *args], capture_output=True, timeout=15, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.stdout.decode("utf-8", "replace").strip() if r.returncode == 0 else ""


def address(remote):
    """Where it can be opened in a browser: without a name or a key that may stand in it."""
    m = re.fullmatch(r"(?:https?://(?:[^/@]*@)?|ssh://(?:[^/@]*@)?|[\w.-]+@)([\w.-]+\.[a-z]+)(?::\d+)?[:/]([\w./~-]+?)(?:\.git)?/?", remote.strip())
    return f"https://{m[1]}/{m[2]}" if m else ""


def about(folder):
    """The first sentence of its README that is one."""
    for f in sorted(folder.glob("*")):
        if f.name.lower() in ("readme.md", "readme.txt", "readme") and f.is_file():
            with open(f, encoding="utf-8", errors="replace") as text:
                body = re.sub(r"(?s)```.*?(?:```|$)|<!--.*?(?:-->|$)", "", text.read(8000))
            for part in re.split(r"\n\s*\n", body):
                line = " ".join(re.sub(r"!?\[([^\]]*)\]\([^)]*\)|<[^>]*>|[*_`]", lambda m: m[1] or "", part).split())
                if re.match(r"[^\W\d_]", line) and len(line) > 25:
                    return line if len(line) <= 200 else line[:200].rsplit(" ", 1)[0] + " ..."
    return ""


def base():
    given = str(settings.load().get("projects") or "").strip()
    return next((p for p in (Path(given) if given else None, *(Path.home() / d for d in ("Code Projects", "Projects", "source/repos", "code"))) if p and p.is_dir()), None)


def project(folder):
    found = {"folder": str(folder), "name": folder.name, "online": "", "changed": "", "about": about(folder)}
    if (folder / ".git").is_dir():
        found.update(online=address(_git(folder, "config", "--get", "remote.origin.url")), changed=_git(folder, "log", "-1", "--format=%cs"))
    return found


def projects(pages):
    """[project], of the folder they keep them in and of the pages that say where theirs is."""
    top, said = base(), [Path(p.front["path"]) for p in pages.values() if p.type == "project" and p.front.get("path")]
    there = [d for d in (sorted(top.iterdir()) if top else []) if d.is_dir() and not d.is_symlink() and not d.name.startswith(".")]
    out = {}
    for d in [*there, *(d for d in said if d.is_dir())]:
        if (d / ".git").is_dir() or any(f.name.lower().startswith("readme") for f in d.glob("*")):
            out.setdefault(_same(d), project(d))
    return list(out.values())


def _same(path):
    return str(path).replace("\\", "/").rstrip("/").lower()


def its_page(found, pages):
    """The one page of the project in this folder: it says so, or is called so. "" where that is not certain."""
    where, own = _same(found["folder"]), [p for p in pages.values() if p.type == "project"]
    named = re.sub("-", "", write.slug(found["name"]))
    says = re.compile(rf"{re.escape(where)}(?![\w-]| [\w-])")
    for fits in (lambda p: _same(p.front.get("path") or "") == where, lambda p: named and p.id.replace("-", "") == named,
                 lambda p: says.search(store.LOOKED.sub("", p.body).replace("\\", "/").lower())):
        hits = [p.id for p in own if fits(p)]
        if hits:            # (two pages may be about one folder: a part of it has its own)
            return hits[0] if len(hits) == 1 else next((h for h in hits if h.replace("-", "") == named), "")
    return ""


def _words(text):
    return tuple(re.findall(r"[^\W_]+", str(text).lower()))


def _named(pages):
    """[(page, what it is called, its short name, the words it is found by besides)] of the pages that may be about a
    program or a game. A page is called as its title says without what stands in brackets, and one word in brackets is
    its short name: the letters a firm goes by. The words a page is found by are everyday words, on a subject, a project
    or a system; only a firm is asked for by the name of what it makes. So only those of a firm count, and of them not
    one that another page is found by too."""
    also = lambda p: {_words(w) for w in (p.front.get("also") if isinstance(p.front.get("also"), list) else [p.front.get("also") or ""])} - {()}
    own = [p for p in pages.values() if p.type in KINDS and p.id not in store.LISTS]
    times = Counter(w for p in own for w in also(p))
    short = lambda p: {w for w in map(_words, re.findall(r"\(([^)]*)\)", p.title)) if len(w) == 1 and len(w[0]) > 1 and not w[0].isdigit()}
    return [(p, {_words(p.id), _words(re.sub(r"\([^)]*\)", " ", p.title))} - {()}, short(p),
             {w for w in also(p) if times[w] == 1} if p.type == "organisation" else set()) for p in own]


def _page_of(name, named):
    """The one page about the program or the game of this name, "" where that is not certain. It goes by whole words as
    they are written, and by the first of these that fits any page: the page is called so; that is its short name; a
    name of it stands in this one (the longest. A single word only at the start, and only of a firm or a system: the
    firm in "Firm Desktop". A subject or a project is not about every program with its word in it); this one is the
    start of its name (a single word only where the page is called that and one word more: a word begins many names).
    Only where no name fits any page, a word a firm is found by: this one is that word, or it stands in this one as a
    name does."""
    name = _words(name)

    def within(p, some):
        firm = p.type in ("organisation", "system")
        return max((len(n) for n in some if len(n) < len(name) and (any(name[i:i + len(n)] == n for i in range(len(name))) if len(n) > 1 else n == name[:1] and firm)), default=0)

    def begins(names):
        longer = [n for n in names if len(n) > len(name) and n[:len(name)] == name]
        return bool(longer) if len(name) > 1 else len(name[0]) > 4 and len(longer) == len(names) and all(len(n) == 2 for n in names)
    for fits in (lambda p, called, short, also: name in called, lambda p, called, short, also: name in short,
                 lambda p, called, short, also: within(p, called | short), lambda p, called, short, also: begins(called),
                 lambda p, called, short, also: name in also, lambda p, called, short, also: within(p, also)):
        hits = sorted(((fits(*x), x[0].id) for x in named if name and fits(*x)), reverse=True)
        if hits:
            return hits[0][1] if len(hits) == 1 or hits[0][0] > hits[1][0] else ""
    return ""


def _values(root, key):
    import winreg
    try:
        with winreg.OpenKey(root, key) as k:
            return {n.lower(): v for n, v, _ in (winreg.EnumValue(k, i) for i in range(winreg.QueryInfoKey(k)[1]))}
    except OSError:
        return {}


def programs():
    """The names of the programs that were installed, without what only belongs to others."""
    if os.name != "nt":
        return sorted({p.stem for p in Path("/Applications").glob("*.app")}, key=str.lower)
    import winreg
    names = set()
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for key in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall", r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
            try:
                with winreg.OpenKey(root, key) as k:
                    subs = [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
            except OSError:
                continue
            for sub in subs:
                v = _values(root, rf"{key}\{sub}")
                name = " ".join(str(v.get("displayname") or "").split())
                if name and not v.get("systemcomponent") and not v.get("parentkeyname") and not sub.startswith("Steam App ") and not PARTS.search(name):
                    # (its version changes, and says nothing about them)
                    names.add(re.sub(r"\s*(?:- [a-z]{2}-[a-z]{2}$|\((?:x64|x86|64-bit|32-bit|user|remove only)[^)]*\)|\bversion\b.*|\bv?\d+(?:\.\d+)+\S*.*)", "", name, flags=re.I).strip(" -,") or name)
    return sorted(names, key=str.lower)


def games():
    """["name (shop), last played day"]"""
    out, shops = {}, []
    if os.name == "nt":
        import winreg
        shops = [_values(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam").get("steampath")]
    for steam in filter(None, [*shops, Path.home() / ".steam/steam", Path.home() / "Library/Application Support/Steam"]):
        shelf = Path(steam) / "steamapps/libraryfolders.vdf"
        if not shelf.is_file():
            continue
        for place in re.findall(r'"path"\s+"([^"]+)"', shelf.read_text(encoding="utf-8", errors="replace")):
            for f in (Path(place.replace("\\\\", "\\")) / "steamapps").glob("appmanifest_*.acf"):
                says = dict(re.findall(r'"(name|LastPlayed|StateFlags)"\s+"([^"]*)"', f.read_text(encoding="utf-8", errors="replace")))
                played = int(says.get("LastPlayed") or 0) if (says.get("LastPlayed") or "0").isdigit() else 0
                if says.get("name") and not PARTS.search(says["name"]) and int(says.get("StateFlags") or 0) & 4:
                    out[says["name"]] = "Steam" + (f", last played {date.fromtimestamp(played).isoformat()}" if played else "")
    for f in (Path(os.environ.get("PROGRAMDATA") or "/nowhere") / "Epic/EpicGamesLauncher/Data/Manifests").glob("*.item"):
        try:
            out.setdefault(str(json.loads(f.read_text(encoding="utf-8", errors="replace"))["DisplayName"]), "Epic")
        except (ValueError, KeyError, TypeError, OSError):
            continue
    return [f"{name} ({where})" for name, where in sorted(out.items(), key=lambda x: x[0].lower())]


def shelves():
    """Where a person keeps documents, as Windows has it: these folders may have been moved."""
    names = {"Documents": "personal", "Desktop": "desktop", "Downloads": "{374de290-123f-4565-9164-39c4925e467b}"}
    moved = {}
    if os.name == "nt":
        import winreg
        moved = _values(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders")
    found = [Path(os.path.expandvars(str(moved.get(key) or Path.home() / name))) for name, key in names.items()]
    found += [Path(p) for p in {os.environ.get("OneDrive")} if p]
    return [p for i, p in enumerate(found) if p.is_dir() and p not in found[:i]]


def secret(f, top):
    own = str(f.relative_to(top))
    return bool(PASSWORD.search(own) or SECRET.search(own)) or hide(str(f)) != str(f)


def _told(name):
    """A file's name without the number of an account that may stand in it. A day stays."""
    return re.sub(r"[A-Za-z]{2}\d{2}(?:[ _-]?[A-Za-z0-9]{4}){3,}[A-Za-z0-9]*|\d{8,}", lambda m: m[0] if DAY.fullmatch(m[0]) or not re.search(r"\d.*" * 8, m[0]) else "[number]", str(name))


def files(top, kinds):
    """The files of these kinds below a folder, not those that belong to a program, to code or to nobody."""
    code = _same(base()) if base() else None
    for folder, below, names in os.walk(top):
        here = Path(folder)
        deep = len(here.relative_to(top).parts)
        below[:] = [d for d in below if not d.startswith((".", "$", "~")) and d != "node_modules" and deep < DEEP and _same(here / d) != code and not (here / d / ".git").exists()]
        yield from (here / name for name in names if Path(name).suffix.lower() in kinds and not name.startswith(("~", ".")))


def documents():
    """[a line for each place, with how many there are], [a line for each folder in it, and the newest there by name]"""
    seen, places, names = set(), [], {}
    for top in shelves():
        count = Counter()
        for f in files(top, DOCUMENTS):
            if _same(f) in seen:
                continue
            seen.add(_same(f))
            count[f.suffix.lower()[1:]] += 1
            try:
                at = f.stat().st_mtime
            except OSError:
                continue
            # (what is called after a password or a key is not even named)
            if not secret(f, top):
                names.setdefault(top.joinpath(*f.relative_to(top).parts[:-1][:2]), []).append((at, f))
        if count:
            places.append(f"{top}: {sum(count.values())} documents ({', '.join(f'{n} {kind}' for kind, n in count.most_common(4))})")
    lines, tops = [], set(shelves())
    under = Counter(folder.parent for folder in names if folder not in tops and folder.parent not in tops)
    for folder in [f for f in names if f not in tops and under[f.parent] > MANY]:
        names.setdefault(folder.parent, []).extend(names.pop(folder))
    names = {folder: held for folder, held in names.items() if folder in tops or any(f.suffix.lower() != ".txt" for _, f in held)}        # (only .txt: a program's own)
    for folder, held in sorted(names.items(), key=lambda x: max(x[1]), reverse=True)[:PLACES]:
        held.sort(reverse=True)
        newest = "; ".join(f"{_told(f.relative_to(folder))} ({date.fromtimestamp(at).isoformat()})" for at, f in held[:LOOSE if folder in tops else NAMED])
        lines.append(f"{_told(folder)}: {len(held)}, the newest: {newest}")
    return places, lines


def wanted(pages):
    """{page: lines}, and what could not be looked at. A line is its text, or (text, the page it is about)."""
    out, own, rest, failed, named = {}, [], [], [], _named(pages)

    def part(title, look):
        try:
            lines = look()
        except Exception as e:
            failed.append(f"{title} ({type(e).__name__})")
            return []
        return [f"### {title}", "", *((f"- {line[0]}", line[1]) if isinstance(line, tuple) else f"- {line}" for line in lines), ""] if lines else []

    found = projects(pages)
    for p in found:
        page = its_page(p, pages)
        lines = [f"- In {p['folder']}", *([f"- Online: {p['online']}"] if p["online"] else []), *([f"- Last changed on {p['changed']}"] if p["changed"] else []), *([f"- Its README says: {p['about']}"] if p["about"] else [])]
        if page:
            out.setdefault(page, []).extend(lines)
            own.append((p["folder"], page))
        else:
            rest.append(f"{p['folder']}{', online: ' + p['online'] if p['online'] else ''}")
    places, names = [], []

    def where():
        places[:], names[:] = documents()
        return places
    # (a game's name is what stands before its shop)
    out[PAGE] = [*part("Projects", lambda: own), *part("Code that no page is about", lambda: rest), *part("Games", lambda: [(g, _page_of(g.rpartition(" (")[0], named)) for g in games()]),
                 *part("Programs", lambda: [(p, _page_of(p, named)) for p in programs()]), *part("Where the documents are", where), *part("Folders with documents", lambda: names)]
    return out, failed


def look(tell=print):
    """Once around. -> how many pages were written on"""
    before = store.pages()
    want, failed = wanted(before)
    if failed:
        tell(f"This computer: not all of it could be looked at: {', '.join(failed)}")
    now, changed, new = f"{datetime.now():%Y-%m-%d %H:%M}", {}, []
    with write.lock():
        pages = store.pages()
        for page in pages.values():
            body, own = page.body, next((m for m in store.LOOKED.finditer(page.body) if m["ref"] == ref(page.id)), None)
            lines = _text(want.get(page.id) or [], pages) if page.id in before else ""
            if failed and page.id == PAGE and own:       # (what is there stays, till all of it is seen again)
                continue
            if own and not lines and (page.id == PAGE or base()):
                body = body.replace(own[0], "")
            elif lines and not (own and own[0].split("\n\n", 2)[2].strip() == lines):
                section = f"{_head(page.id, now)}{lines}\n\n"
                body = body.replace(own[0], section) if own else write.first(body, section) if page.id == PAGE else _after(body, section)
            body = "\n".join(line for line in body.split("\n") if not _gone(line)) if page.type == "project" else body
            if body.strip() != page.body.strip():
                changed[page.path] = write.render(page.front, body)
                new.append(page.id)
        if want[PAGE] and PAGE not in pages:
            front = {"type": "topic", "summary": "What is on this computer: programs, games, code, and where the documents are. The program looked; nobody said it.", "updated": date.today().isoformat(), "from": ["this computer"], "personal": "true"}
            changed[store.home() / "topics" / f"{PAGE}.md"] = write.render(front, f"# This computer\n\n{_head(PAGE, now)}{_text(want[PAGE], pages)}\n\n## Known\n")
            new.append(PAGE)
        if changed:
            write.save(changed, NAME, f"Looked at this computer: {', '.join(new)[:200]}")
    if new:
        tell(f"This computer: looked at, {len(new)} pages written on")
    return len(new)


def ref(page):
    return hashlib.sha256(f"{NAME} {page}".encode()).hexdigest()[:12]


def _head(page, now):
    return f"## Looked up: {TITLE}\n\nLooked up by {NAME} on {now}, not said by the person (ref {ref(page)}).\n\n"


def _text(lines, pages):
    """As it goes on a page: every line cleaned (lines_of), and only then the link to the page it is about, if that is
    there. So no name that comes from outside can carry a link."""
    out = []
    for line in lines:
        text, page = line if isinstance(line, tuple) else (line, "")
        clean = lines_of(text) if text else [""]
        if clean and page in pages:
            clean[-1] += f": [[{page}]]"
        out += clean
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).strip()


def _after(body, section):
    """Below where it stands, before what is known: a line added at the end is never part of it."""
    at = re.search(r"(?ms)^## Where it stands\n.*?(?=^## |\Z)", body)
    if not at:
        return write.first(body, section)
    rest = body[at.end():].strip()
    return f"{body[:at.end()].rstrip()}\n\n{section}" + (rest or "## Known") + "\n"


def _gone(line):
    """A folder that a conversation was once open in: a passing copy of a project (its .git is a file), or not there any more."""
    m = re.fullmatch(r"- Folder: (.+)", line.strip())
    where = Path(m[1].strip()) if m else None
    return bool(m) and Path(where.anchor or ".").exists() and (not where.is_dir() or (where / ".git").is_file())
