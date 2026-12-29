"""Their files, found the way they talk about them: "the PDF I downloaded from the bank last week", "the spreadsheet
with the rent", "that photo from Lisbon". By words in the name or inside the file, kind and age, through the index
Windows already keeps (nothing extra is stored); by name alone, walking the usual folders, where that index is off.

    files.py find WORDS... [--type pdf|doc|sheet|slides|image|video|audio|text|code|archive|folder] [--days N]
                           [--in downloads|documents|desktop|pictures|videos|music|PATH] [--name] [--limit 8]
             every word must be in the name or in the file's text (--name: the name only). Newest first among equals.
    files.py recent [--type T] [--in WHERE] [--days N]     the newest files, no words needed ("what did I just download")
    files.py open N|PATH          open it (N: its number in the last list)
    files.py open WORDS... [--type T] [--days N] [--in WHERE]    find it and open it, in one go: only when a single
             document, picture, video or sound fits; otherwise the list, to ask which
    files.py reveal N|PATH        show it in its folder
    files.py move N|PATH WHERE    move it to a folder (downloads, documents, desktop, ... or a path); noted for "undo that"
    files.py rename N|PATH "NEW NAME"      the ending is kept unless the new name ends in another known one; noted for "undo that"

Move and rename leave alone what is not theirs to have handled here: files with keys or passwords, Windows' and
programs' own folders, another person's, the assistant's own, and their main folders themselves.

The first line of the answer is one to say. Nothing is ever deleted by this tool."""
import datetime as dt, json, os, re, shutil, subprocess, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

HOME = os.path.expanduser("~")
LAST = P.data("cache", "files-last.json")
TYPES = {
    "pdf": [".pdf"], "doc": [".docx", ".doc", ".odt", ".rtf", ".pages", ".md", ".txt"], "sheet": [".xlsx", ".xls", ".csv", ".ods", ".numbers", ".xlsm"],
    "slides": [".pptx", ".ppt", ".odp", ".key"], "image": [".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".bmp", ".tif", ".tiff", ".svg"],
    "video": [".mp4", ".mkv", ".mov", ".avi", ".webm", ".wmv"], "audio": [".mp3", ".wav", ".flac", ".m4a", ".ogg", ".aac"],
    "text": [".txt", ".md", ".log", ".json", ".xml", ".yaml", ".yml", ".ini"], "code": [".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".java", ".cs", ".cpp", ".c", ".go", ".rs", ".sql", ".sh", ".ps1"],
    "archive": [".zip", ".rar", ".7z", ".tar", ".gz"],
}
ALIAS = {"document": "doc", "documents": "doc", "word": "doc", "spreadsheet": "sheet", "excel": "sheet", "csv": "sheet", "presentation": "slides", "powerpoint": "slides",
         "photo": "image", "photos": "image", "picture": "image", "pictures": "image", "images": "image", "screenshot": "image", "movie": "video", "videos": "video",
         "music": "audio", "song": "audio", "zip": "archive", "pdfs": "pdf", "sheets": "sheet", "docs": "doc", "folders": "folder", "directory": "folder"}
# words that say nothing about a file ("the pdf from the bank" is: bank, a pdf)
FILLER = {"the", "a", "an", "my", "our", "that", "this", "from", "of", "with", "in", "on", "for", "about", "and", "to", "i", "file", "files", "document", "one", "called", "named"}
SKIP = ("\\appdata\\", "\\.notskynet\\", *(os.path.normcase(os.path.abspath(d)) + "\\" for d in (P.BRAIN, P.STATE, P.CONFIG, os.path.join(P.ROOT, "downloads"), *(os.path.join(HOME, one, d) for one in ("not-skynet-brain", "Brain") for d in ("engine", "learning", "settings")))), "\\node_modules\\", "\\.git\\", "\\venv\\", "\\__pycache__\\", "\\.cache\\", "\\$recycle.bin\\", "\\.claude\\", "\\site-packages\\")


# What "open WORDS" may open by itself
OPENS = {x for k in ("pdf", "doc", "sheet", "slides", "image", "video", "audio") for x in TYPES[k]} - {".xlsm", ".svg", ".key"}


def known_folders():
    out = {}
    for k in ("Downloads", "Documents", "Desktop", "Pictures", "Videos", "Music"):
        for base in (HOME, os.path.join(HOME, "OneDrive")):
            p = os.path.join(base, k)
            if os.path.isdir(p):
                out.setdefault(k.lower(), p)
    return out


def where(name):
    """A folder they name ("downloads", "the desktop") or a path. None when it is neither."""
    n = str(name or "").strip().strip('"').lower().replace("my ", "").replace("the ", "").replace(" folder", "")
    kf = known_folders()
    if n in kf:
        return kf[n]
    p = os.path.expandvars(os.path.expanduser(str(name).strip().strip('"')))
    return p if os.path.isdir(p) else None


def nice_place(path):
    d = os.path.dirname(path)
    for k, p in known_folders().items():
        if d.lower() == p.lower():
            return k.capitalize()
        if d.lower().startswith(p.lower() + os.sep):
            return f"{k.capitalize()}, {os.path.relpath(d, p)}"
    return d.replace(HOME, "~")


def nice_when(ts):
    d = dt.datetime.fromtimestamp(ts)
    days = (dt.date.today() - d.date()).days
    if days == 0:
        return f"today at {d:%H:%M}"
    if days == 1:
        return "yesterday"
    if days < 7:
        return f"{d:%A}"
    return f"{d.day} {d:%b}" + (f" {d.year}" if d.year != dt.date.today().year else "")


def nice_size(n):
    for unit, k in (("GB", 1 << 30), ("MB", 1 << 20), ("KB", 1 << 10)):
        if n >= k:
            return f"{n / k:.1f} {unit}" if n < 10 * k else f"{round(n / k)} {unit}"
    return f"{n} bytes"


def skip(path, scope=""):
    """Not a file of theirs: an app's own data, a code library, a temporary file. Judged on the part of the path below
    the folder that was asked for (a folder they name is searched whatever it is called)."""
    low = path.lower()
    below = low[len(scope):] if scope and low.startswith(scope.lower()) else low
    return any(s in below for s in SKIP) or os.path.basename(low).startswith(("~$", "."))


# ---------------- finding ----------------
def in_time(work, limit=12):
    """What `work` gives, or an error when it takes longer (26 Dec 2026: Windows Search ran but never answered)."""
    import threading
    got = {}
    def go():
        import pythoncom
        pythoncom.CoInitialize()
        try:
            got["ok"] = work()
        except Exception as e:
            got["bad"] = e
    t = threading.Thread(target=go, daemon=True); t.start(); t.join(limit)
    if "ok" not in got:
        raise got.get("bad") or TimeoutError("no answer in time")
    return got["ok"]


def by_index(words, exts, folder, days, scope, name_only, top=120):
    """Through the Windows Search index: names and the text inside files. Raises when the index cannot be asked."""
    import win32com.client
    conn = win32com.client.Dispatch("ADODB.Connection")
    conn.Open("Provider=Search.CollatorDSO;Extended Properties='Application=Windows';")
    cond = [f"scope='file:{scope.replace(os.sep, '/')}'"]
    for w in words:
        w = re.sub(r"['\"%\[\]*]", "", w)
        if not w:
            continue
        cond.append(f"System.FileName LIKE '%{w}%'" if name_only else f"(System.FileName LIKE '%{w}%' OR CONTAINS(*, '\"{w}*\"'))")
    if folder:
        cond.append("System.ItemType = 'Directory'")
    elif exts:
        cond.append("(" + " OR ".join(f"System.FileExtension = '{e}'" for e in exts) + ")")
    else:
        cond.append("System.ItemType <> 'Directory'")
    if days:
        cond.append(f"System.DateModified >= '{(dt.datetime.utcnow() - dt.timedelta(days=days)):%Y/%m/%d %H:%M:%S}'")
    sql = f"SELECT TOP {top} System.ItemPathDisplay, System.DateModified, System.Size FROM SystemIndex WHERE {' AND '.join(cond)} ORDER BY System.DateModified DESC"
    rs = win32com.client.Dispatch("ADODB.Recordset")
    rs.Open(sql, conn)
    out = []
    while not rs.EOF:
        p = rs.Fields.Item(0).Value
        if p and not skip(p, scope) and os.path.exists(p):
            try:
                st = os.stat(p)
                out.append({"path": p, "t": st.st_mtime, "size": st.st_size})
            except OSError:
                pass
        rs.MoveNext()
    rs.Close(); conn.Close()
    return out


def by_walk(words, exts, folder, days, scope, limit=4000, depth=5):
    """By name only, through the usual folders (or the one named)."""
    roots = [scope] if scope != HOME else list(known_folders().values())
    since = time.time() - days * 86400 if days else 0
    out, seen = [], 0
    for root in roots:
        base = root.rstrip(os.sep).count(os.sep)
        for d, dirs, files in os.walk(root):
            dirs[:] = [x for x in dirs if not x.startswith((".", "$")) and x.lower() not in ("node_modules", "venv", "__pycache__", "appdata")]
            if d.count(os.sep) - base >= depth:
                dirs[:] = []
            for f in (dirs if folder else files):
                seen += 1
                if seen > limit * 10:
                    break
                low = f.lower()
                if exts and not folder and not low.endswith(tuple(exts)):
                    continue
                if not all(w.lower() in low for w in words):
                    continue
                p = os.path.join(d, f)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if st.st_mtime >= since and not skip(p, scope):
                    out.append({"path": p, "t": st.st_mtime, "size": st.st_size})
    return out


def find(words, kind, days, scope, name_only, limit):
    folder = kind == "folder"
    exts = TYPES.get(kind) if kind and not folder else None
    how = "index"
    try:
        hits = in_time(lambda: by_index(words, exts, folder, days, scope, name_only))
        if not hits and words:                               # the index may not cover that folder: the names are walked too
            hits = by_walk(words, exts, folder, days, scope)
    except Exception:
        hits = by_walk(words, exts, folder, days, scope); how = "names"
    # those with every word in the name first, then the newest
    def rank(h):
        n = os.path.basename(h["path"]).lower()
        return (-sum(1 for w in words if w.lower() in n), -h["t"])
    seen, out = set(), []
    for h in sorted(hits, key=rank):
        k = h["path"].lower()
        if k not in seen:
            seen.add(k); out.append(h)
    return out[:limit], len(out), how


def remember(hits):
    try:
        os.makedirs(os.path.dirname(LAST), exist_ok=True)
        json.dump({"at": time.time(), "files": [h["path"] for h in hits]}, open(LAST, "w", encoding="utf-8"), ensure_ascii=False)
    except OSError:
        pass


# ---------------- what move and rename leave alone ----------------
SECRET = re.compile(r"^(\.env(\..*)?|.*\.env|\.(ssh|gnupg|aws|azure|kube|netrc|npmrc|pypirc|git-credentials)|id_(rsa|dsa|ecdsa|ed25519).*|_netrc|login data.*|key[34]\.db|logins\.json|"
                    r"cookies(\.sqlite)?|credentials(\..*)?|.*\.(pem|ppk|pfx|p12|kdbx?|keystore|jks|gpg|agekey))$", re.I)


def _inside(p, top):
    p, top = os.path.normcase(os.path.abspath(p)), os.path.normcase(os.path.abspath(top))
    return p == top or p.startswith(top.rstrip("\\/") + os.sep)


def not_theirs(p):
    """Why this file or folder is not moved or renamed here; "" when it may be. 25 Dec 2026: a .env was moved, which
    the File Explorer ability refuses: the same rules for both."""
    real, name = os.path.realpath(p), os.path.basename(os.path.normpath(p))
    env, drive = os.environ.get, os.path.splitdrive(real)[0] + os.sep
    system = [env("SystemRoot"), env("ProgramFiles"), env("ProgramFiles(x86)"), env("ProgramW6432"), env("ProgramData")]
    system += [os.path.join(drive, x) for x in ("$Recycle.Bin", "System Volume Information", "Recovery", "Boot")]
    if any(x and _inside(real, x) for x in system):
        return f"{name} belongs to Windows or a program. I left it alone."
    users = os.path.dirname(HOME)
    if _inside(real, users) and not _inside(real, HOME) and not _inside(real, os.path.join(users, "Public")):
        return "That is another person's folder. I left it alone."
    small = os.path.isfile(real) and os.path.getsize(real) < 32768           # (a larger .key is a Keynote presentation)
    if any(SECRET.match(x) for x in real.split(os.sep)[1:] + [name]) or (name.lower().endswith(".key") and small):
        return f"{name} holds keys or passwords: that one is yours alone to handle."
    temp = os.path.realpath(env("TEMP") or os.path.join(HOME, "AppData", "Local", "Temp"))
    if _inside(real, os.path.join(HOME, "AppData")) and not (_inside(real, temp) and os.path.normcase(real) != os.path.normcase(temp)):
        return "A program keeps its data there. I left it alone."
    if any(_inside(real, x) for x in (P.ROOT, P.HOME_DIR, os.path.join(HOME, "not-skynet-brain"), os.path.join(HOME, "Brain"), os.path.join(HOME, ".notskynet"), os.path.join(HOME, ".claude"))):
        return "That is my own folder. I left it alone."
    main = {os.path.normcase(HOME), os.path.normcase(os.path.join(HOME, "OneDrive"))} | {os.path.normcase(x) for x in known_folders().values()}
    if os.path.normcase(real) in main or os.path.dirname(real) == real:
        return f"{name} is one of your main folders: Windows and your programs look for it by that name and place. I left it."
    return ""


def new_name(old, said):
    """The name a file gets: its ending stays, unless the new name ends in another ending this tool knows (then they
    meant to change it). 25 Dec 2026: "report v1.2" for report.docx lost the .docx, because ".2" passed for an ending."""
    new = re.sub(r'[\\/:*?"<>|]', "", str(said).strip().strip('"')).strip().rstrip(".")
    if not new or os.path.isdir(old):
        return new
    ext, given = os.path.splitext(old)[1], os.path.splitext(new)[1].lower()
    if given and (given == ext.lower() or given in {e for v in TYPES.values() for e in v}):
        return new
    return new + ext


def pick(arg):
    """A number from the last list, or a path."""
    a = str(arg).strip().strip('"')
    if a.isdigit():
        try:
            files = json.load(open(LAST, encoding="utf-8"))["files"]
            return files[int(a) - 1] if 1 <= int(a) <= len(files) else None
        except (OSError, ValueError, KeyError):
            return None
    p = os.path.expandvars(os.path.expanduser(a))
    return p if os.path.exists(p) else None


def show(hits, total, what, how):
    if not hits:
        print(f"I found no {what}." + (" (Only names were searched: the Windows index could not be asked.)" if how == "names" else "")); return
    if len(hits) == 1:
        h = hits[0]
        print(f"Found one: {os.path.basename(h['path'])}, in {nice_place(h['path'])}, from {nice_when(h['t'])}.")
    else:
        print(f"Found {total if total <= len(hits) else f'{total}, the first {len(hits)}'}. The best match is {os.path.basename(hits[0]['path'])}, in {nice_place(hits[0]['path'])}, from {nice_when(hits[0]['t'])}.")
    for i, h in enumerate(hits, 1):
        print(f"{i}. {os.path.basename(h['path'])} | {nice_place(h['path'])} | {nice_when(h['t'])} | {nice_size(h['size']) if not os.path.isdir(h['path']) else 'folder'} | {h['path']}")
    print("(Open one with: files.py open N. Say only the name and where it is, never the full path.)")


def opts_of(a):
    o, words, i = {}, [], 0
    while i < len(a):
        if a[i] in ("--type", "--days", "--in", "--limit") and i + 1 < len(a):
            o[a[i][2:]] = a[i + 1]; i += 2
        elif a[i] == "--name":
            o["name"] = True; i += 1
        else:
            words.append(a[i]); i += 1
    return o, [w for x in words for w in x.split() if w and w.lower() not in FILLER]


def main(a):
    if not a:
        print(__doc__); return 0
    cmd, rest = a[0], a[1:]
    by_words = cmd == "open" and rest and not re.search(r"[\\/]", rest[0]) and (len(rest) > 1 or not (rest[0].isdigit() or pick(rest[0])))
    if cmd in ("find", "recent") or by_words:
        o, words = opts_of(rest)
        kind = ALIAS.get(str(o.get("type", "")).lower(), str(o.get("type", "")).lower()) or None
        if kind and kind != "folder" and kind not in TYPES:
            print(f"I do not know the kind {kind}. Kinds: {', '.join(TYPES)}, folder."); return 1
        scope = HOME
        if o.get("in"):
            scope = where(o["in"])
            if not scope:
                print(f"There is no folder {o['in']}."); return 1
        days = int(o["days"]) if str(o.get("days", "")).isdigit() else (14 if cmd == "recent" else 0)
        limit = max(1, min(20, int(o["limit"]))) if str(o.get("limit", "")).isdigit() else 8
        if (cmd == "find" and not words and not kind) or (by_words and not words):
            print("Find what? Give a word from its name or its text, or a kind."); return 1
        hits, total, how = find(words if cmd != "recent" else [], kind, days, scope, bool(o.get("name")), limit)
        remember(hits)
        what = " ".join(x for x in [(kind or "file") + ("s" if not kind or kind == "folder" else " files"), f"with {' and '.join(words)}" if words and cmd != "recent" else "",
                                    f"in {os.path.basename(scope)}" if scope != HOME else "", f"from the last {days} days" if days else ""] if x)
        # (what runs, and code, is never opened on a guess: only what is looked at)
        if by_words and total == 1 and os.path.splitext(hits[0]["path"])[1].lower() in OPENS:
            os.startfile(hits[0]["path"])
            print(f"Opened {os.path.basename(hits[0]['path'])}, from {nice_when(hits[0]['t'])}."); return 0
        show(hits, total, what, how)
        if by_words and total:
            print("Nothing was opened: ask which one they mean, then open N.")
        return 0
    if cmd in ("open", "reveal") and rest:
        p = pick(rest[0])
        if not p:
            print(f"I cannot find {rest[0]}: run find again."); return 1
        if cmd == "open":
            os.startfile(p)
            print(f"Opened {os.path.basename(p)}.")
        else:
            subprocess.Popen(["explorer.exe", "/select,", os.path.normpath(p)])
            print(f"Showing {os.path.basename(p)} in {nice_place(p)}.")
        return 0
    if cmd == "move" and len(rest) >= 2:
        p, dest = pick(rest[0]), where(" ".join(rest[1:]))
        if not p:
            print(f"I cannot find {rest[0]}."); return 1
        if not dest:
            print(f"There is no folder {' '.join(rest[1:])}."); return 1
        why = not_theirs(p) or not_theirs(os.path.join(dest, os.path.basename(p)))      # (into a main folder is fine; into Windows' or a program's is not)
        if why:
            print(why); return 1
        target = os.path.join(dest, os.path.basename(p))
        if os.path.abspath(os.path.dirname(p)).lower() == os.path.abspath(dest).lower():
            print(f"{os.path.basename(p)} is already in {nice_place(target)}."); return 0
        if os.path.exists(target):
            print(f"There is already a {os.path.basename(p)} in {nice_place(target)}. I left both where they are."); return 1
        shutil.move(p, target)
        note("moved", f"moving {os.path.basename(p)} to {nice_place(target)}", src=p, dst=target)
        print(f"Moved {os.path.basename(p)} to {nice_place(target)}.")
        return 0
    if cmd == "rename" and len(rest) >= 2:
        p = pick(rest[0])
        if not p:
            print(f"I cannot find {rest[0]}."); return 1
        why = not_theirs(p)
        if why:
            print(why); return 1
        new = new_name(p, " ".join(rest[1:]))
        if not new:
            print("That is not a name a file can have."); return 1
        target = os.path.join(os.path.dirname(p), new)
        if new == os.path.basename(p):
            print(f"It is already called {new}."); return 0
        capitals = os.path.normcase(os.path.abspath(target)) == os.path.normcase(os.path.abspath(p))      # ("notes" to "Notes": the same file, not another one in the way)
        if os.path.exists(target) and not capitals:
            print(f"There is already a {new} there. I left it."); return 1
        os.rename(p, target)
        note("moved", f"renaming {os.path.basename(p)} to {new}", src=p, dst=target)
        print(f"Renamed it to {new}.")
        return 0
    print(__doc__)
    return 1


def note(kind, what, **data):
    try:
        import undo
        undo.note(kind, what, **data)
    except Exception:
        pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
