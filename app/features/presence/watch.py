"""Watching for something to happen, and saying so when it does: "tell me when the download finishes", "when the
build goes red", "if Bitcoin drops below 60000", "when the render is done". A watch is a cheap check the app repeats
(no model), spoken once when it comes true, then gone.

    watch.py add "NAME" KIND ... [--say "sentence"] [--every SECONDS] [--for 12h] [--repeat] [--done TEXT]
        download                          the download now running in Downloads finishes
        process-ends NAME                 a program that is running now ends (part of its name: blender, ffmpeg, python)
        process-starts NAME               a program starts
        file-appears PATH                 a file or folder comes to exist (a * in the name is allowed)
        file-done PATH                    a file exists and has stopped growing (an export, a render, a copy)
        file-changes PATH                 a file is changed from now
        window-appears "TEXT"             a window whose title holds TEXT opens        window-gone "TEXT"
        command "CMD" exit0|fails|changes|contains TEXT|lacks TEXT|below N|above N
                                          a command that only reads, run every minute; below/above take the first
                                          number it prints. In --say, {out} is the first line it printed.
        a kind of an ability              what an ability can watch, each change said as it comes (listed at the end)
    watch.py list                         what is being watched
    watch.py remove NAME|all
    watch.py new KIND                     begins a kind of their own: a small ability with a tool to fill in
    watch.py tick                         (the app) check what is due; prints one JSON line per watch that came true or ran out

NAME is how it is said: "the download", "the build", "Bitcoin under 60000". Default: checked every 30 seconds (a
command every 60), for a day. --repeat keeps it after it came true (said again each time it turns true anew).
--done TEXT, for a repeating command: once its output holds TEXT it is said a last time and the watch ends. Give it whenever
the thing has an end (a match: --done "Full time"), or it is checked until its time is up."""
import ctypes, glob, json, os, re, subprocess, sys, time
from ctypes import wintypes

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("watches.json")
HALF = (".crdownload", ".part", ".partial", ".download", ".opdownload")
KINDS = ("download", "process-ends", "process-starts", "file-appears", "file-done", "file-changes", "window-appears", "window-gone", "command")
MAX = 20
KIND = re.compile(r"[a-z][a-z0-9-]{1,30}")                   # (as an ability's name)


def load():
    # (16 Dec 2026: the shared helpers. A list that was there but unreadable used to count as empty here, so the
    # next save wrote over it; now it is kept aside and said, as everywhere else.)
    return P.read_kept(FILE, [])


def save(items):
    P.write_kept(FILE, items)


# ---------------- kinds that abilities bring ----------------
# "watches" in an ability.json: [{"kind", "usage", "run": ["tool.py"], "done", "every", "for", "what"}]. The tool prints ONE
# line that changes only when something is worth saying, nothing while there is nothing to say, and ends with an exit
# code other than 0 when it could not look (what it printed is then the reason, read only when the watch is added).
def kinds():
    """{kind: its declaration, with "tool" (the full path) and "ability"}. One of their own wins, as abilities do; the kinds
    above cannot be replaced. A declaration that makes no sense is passed over: it never stops the other watches."""
    out = {}
    try:
        abilities = sorted((a for a in P.abilities() if a["on"]), key=lambda a: a["own"])
    except Exception:
        return out
    for a in abilities:
        declared = a["manifest"].get("watches")
        for d in declared if isinstance(declared, list) else ():
            run = d.get("run") if isinstance(d, dict) else None
            if not isinstance(run, list) or not run or not KIND.fullmatch(str(d.get("kind"))) or d["kind"] in KINDS:
                continue
            tool = os.path.join(a["dir"], str(run[0]))
            if re.fullmatch(r"[\w-][\w.-]*\.pyw?", str(run[0])) and os.path.isfile(tool):
                out[d["kind"]] = {**d, "tool": tool, "ability": a["name"]}
    return out


def quoted(words):
    """One command line of these words, each in double quotes, where & | < > ( ) ; are only text, to cmd.exe as to the
    guard. What still means something inside the quotes is refused, not escaped: the two do not escape alike."""
    for x in words:
        if re.search(r'["%$`\\\x00-\x1f\x7f]', x):
            raise ValueError(x)
    return " ".join(f'"{x}"' for x in words)


def kinds_text():
    rows = [f"    {k} {d.get('usage') or ''}".rstrip() + f"\n        {d.get('what') or ''} (ability: {d['ability']})" for k, d in sorted(kinds().items())]
    return "\n\nKinds that abilities bring (watch.py add \"NAME\" KIND ...; --say, --every, --for and --done only to change what is set):\n" + "\n".join(rows) if rows else ""


TEMPLATE = '''"""What the watch kind KIND looks at (features/presence/watch.py runs it again and again; no model)."""
import sys
import notskynet_paths as P


def look(args):
    """The one line to say. It changes only when something worth saying happened (no clock, no "3 minutes ago" in it); ""
    while there is nothing. When it cannot look, let the error out: that is never taken for a change."""
    raise NotImplementedError("look() in this tool is not written yet")
    # page = P.fetch("https://example.com/orders/" + args[0], as_json=True)
    # return f"Order {args[0]}: {page['status']}."


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(look(sys.argv[1:]))
    except Exception as e:
        print(e or type(e).__name__)
        sys.exit(1)
'''


def new(kind):
    if not KIND.fullmatch(kind) or kind in KINDS or kind in kinds():
        print(f"{kind} is a kind already." if KIND.fullmatch(kind) else "A kind is one word: small letters, digits and dashes."); return 1
    folder = os.path.join(P.data("abilities"), kind)
    if os.path.exists(folder) or os.path.exists(os.path.join(P.ABILITIES, kind)):
        print(f"There is an ability called {kind} already: give its ability.json a \"watches\" entry, or take another word."); return 1
    tool, about = f"{kind}-look.py", os.path.join(folder, "ability.json")
    os.makedirs(folder)
    with open(os.path.join(folder, tool), "w", encoding="utf-8") as f:
        f.write(TEMPLATE.replace("KIND", kind))
    P.write_kept(about, {"name": kind, "description": f"Watches: {kind}.", "tools": [tool], "default": True,
                         "watches": [{"kind": kind, "usage": "WHAT", "run": [tool], "done": "", "every": 60, "for": "24h", "what": "fill in: what it tells"}]})
    print(f"Made {P.fwd(folder)}. Fill in:\n  {tool}: look(), which returns the one line to say\n"
          "  ability.json: usage (its arguments), what (what it tells), done (words in the line that end the watch, or leave it empty), every (seconds)\n"
          f"Then: watch.py add \"NAME\" {kind} ...")
    return 0


def downloads():
    return os.path.join(os.path.expanduser("~"), "Downloads")


def span(s, default):
    m = re.fullmatch(r"(\d+)\s*([smhd]?)", str(s).strip().lower())
    return int(m[1]) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[m[2]] if m else default


# ---------------- what is looked at ----------------
def procs(name):
    import psutil
    n = name.lower().replace(".exe", "")
    out = []
    for p in psutil.process_iter(["name", "pid"]):
        try:
            if n in (p.info["name"] or "").lower() and p.info["pid"] != os.getpid():
                out.append(p.info["pid"])
        except Exception:
            pass
    return out


def titles():
    u32 = ctypes.windll.user32
    out = []
    ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def each(h, _):
        if u32.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(300); u32.GetWindowTextW(h, b, 300)
            if b.value:
                out.append(b.value)
        return True
    u32.EnumWindows(ENUM(each), 0)
    return out


def half_done(folder, fresh=None):
    """The downloads still coming in. `fresh`: only those written to in the last so many seconds (one abandoned
    last week is not "downloading")."""
    try:
        out = []
        for f in os.listdir(folder):
            if f.lower().endswith(HALF) and (fresh is None or time.time() - os.path.getmtime(os.path.join(folder, f)) < fresh):
                out.append(f)
        return sorted(out)
    except OSError:
        return []


def stat(path):
    hits = glob.glob(path) if any(c in path for c in "*?[") else ([path] if os.path.exists(path) else [])
    if not hits:
        return None
    try:
        p = max(hits, key=os.path.getmtime)
        st = os.stat(p)
        return [p, st.st_size, round(st.st_mtime, 1)]
    except OSError:
        return None


def allowed(cmd):
    """(True, "") when the safety guard lets this command through with nobody asked, else (False, what it would do).
    14 Dec 2026, review: a watched command is handed over as quoted text, which the guard reads as a message, and
    then ran here every minute for up to a week with no rule ever having read it; so did one written straight into
    watches.json. It is read by the guard itself (engine/guard/guard.py, as for a helper: nobody can be asked), when it is
    added and again each time it is due. A check that cannot be made is a no."""
    cmd, where = str(cmd), None
    # (the guard reads the code of the script a command runs, but not behind an interpreter in quotes, nor at a path with a
    # space in it: it is handed the same command without them)
    m = re.match(r'"[^"]*[\\/]pythonw?(?:\.exe)?" "([^"]+\.pyw?)"', cmd, re.I)
    if m:
        tool = m.group(1)
        if " " in tool:
            where, tool = os.path.split(tool)
        cmd = f"python {tool}{cmd[m.end():]}"
    event = json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}, "tool_use_id": "watch", "agent_id": "watch"})
    env = {**os.environ, "ASSISTANT": "1", "PYTHONUTF8": "1", "PYTHONPATH": os.pathsep.join(x for x in (P.SETUP, P.APPS, os.environ.get("PYTHONPATH")) if x)}
    try:
        r = subprocess.run([sys.executable, os.path.join(P.ROOT, "app", "core", "engine", "guard", "guard.py")], input=event, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=20, env=env, cwd=where, creationflags=0x08000000)
    except Exception as e:
        return False, f"could not be checked ({type(e).__name__})"
    out = (r.stdout or "").strip()
    if r.returncode != 0:
        return False, "could not be checked"
    if not out:
        return True, ""
    try:
        h = json.loads(out)["hookSpecificOutput"]
    except Exception:
        return False, "could not be checked"
    if h.get("permissionDecision") != "deny":
        return True, ""
    why = str(h.get("permissionDecisionReason") or "")
    m = re.match(r"(?:This|The code this runs) would ([^.]+)\.", why)
    return False, ("would " + m.group(1)) if m else ("changes the product folder" if "never edited in place" in why else "is not let through by the safety guard")


def run_cmd(cmd):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, creationflags=0x08000000)
        return r.returncode, (r.stdout or "").strip()[:4000]
    except subprocess.TimeoutExpired:
        return None, ""
    except Exception as e:
        return None, str(e)[:200]


def first_number(s):
    m = re.search(r"-?\d[\d,]*(?:\.\d+)?", s or "")
    return float(m.group(0).replace(",", "")) if m else None


def first_line(s):
    return (s.splitlines() or [""])[0][:160]


# ---------------- one check: (came true?, memo to keep, words for {out}) ----------------
def check(w):
    k, a, memo = w["kind"], w.get("args") or [], w.get("memo")
    if k == "download":
        now = half_done(downloads())
        still = [f for f in (memo or {}).get("files", []) if f in now]
        if still:
            return False, memo, ""
        # what came out of it: the newest finished file since the watch began
        try:
            new = [f for f in os.listdir(downloads()) if not f.lower().endswith(HALF) and os.path.getmtime(os.path.join(downloads(), f)) >= w["created"] - 5]
            name = max(new, key=lambda f: os.path.getmtime(os.path.join(downloads(), f))) if new else ""
        except OSError:
            name = ""
        return True, memo, name
    if k == "process-ends":
        return (not procs(a[0])), memo, a[0]
    if k == "process-starts":
        return bool(procs(a[0])), memo, a[0]
    if k == "file-appears":
        st = stat(a[0])
        return bool(st), memo, os.path.basename(st[0]) if st else ""
    if k == "file-done":
        st = stat(a[0])
        if not st or st[1] == 0 or any(os.path.exists(st[0] + h) for h in HALF):
            return False, None, ""
        if memo == st and time.time() - st[2] >= 5:          # the same size and time as at the last look
            return True, memo, os.path.basename(st[0])
        return False, st, ""
    if k == "file-changes":
        st = stat(a[0])
        return (st is not None and st != memo), memo, os.path.basename(a[0])
    if k in ("window-appears", "window-gone"):
        there = any(a[0].lower() in t.lower() for t in titles())
        return (there if k == "window-appears" else not there), memo, a[0]
    if k == "command":
        code, out = run_cmd(a[0])
        if code is None:
            return False, memo, ""                           # it could not be run this time: looked at again next time
        if w.get("of") and (code or not out):
            return False, memo, ""                           # an ability's kind: it could not look, or has nothing to say. The line before stands
        cond, arg = a[1], (a[2] if len(a) > 2 else "")
        w["seen"] = out                                      # (for --done; not kept)
        first = first_line(out)
        if cond == "exit0":
            return code == 0, memo, first
        if cond == "fails":
            return code != 0, memo, first
        if cond == "changes":
            if memo is None:
                return False, {"out": out}, ""
            return out != memo.get("out"), {"out": out}, first
        if cond == "contains":
            return arg.lower() in out.lower(), memo, first
        if cond == "lacks":
            return code == 0 and arg.lower() not in out.lower(), memo, first
        n = first_number(out)
        if n is None:
            return False, memo, ""
        return (n < float(arg) if cond == "below" else n > float(arg)), memo, f"{n:g}"
    return False, memo, ""


DEFAULT_SAY = {"download": "The download finished{out_colon}.", "process-ends": "{name} has finished.", "process-starts": "{name} has started.",
               "file-appears": "{name} is there now.", "file-done": "{name} is ready.", "file-changes": "{name} just changed.",
               "window-appears": "{name} is up.", "window-gone": "{name} is gone.", "command": "{name}{out_colon}."}


def sentence(w, out):
    say = w.get("say") or DEFAULT_SAY.get(w["kind"], "{name}.")
    name = w["name"][:1].upper() + w["name"][1:]
    return say.replace("{out_colon}", f": {out}" if out else "").replace("{out}", out or "").replace("{name}", name).replace("..", ".").strip()


# ---------------- commands ----------------
def add(a):
    opts, rest, i = {}, [], 0
    while i < len(a):
        if a[i] in ("--say", "--every", "--for", "--done") and i + 1 < len(a):
            opts[a[i][2:]] = a[i + 1]; i += 2
        elif a[i] == "--repeat":
            opts["repeat"] = True; i += 1
        else:
            rest.append(a[i]); i += 1
    of = None
    if len(rest) > 1 and rest[1] not in KINDS and rest[1] in (more := kinds()):
        d, of = more[rest[1]], " ".join(rest[1:])
        try:
            cmd = quoted([P.fwd(sys.executable), P.fwd(d["tool"]), *map(str, d["run"][1:]), *rest[2:]])
        except ValueError as e:
            print(f"Not watched: {str(e)!r} holds a sign that means something in a command (\" % $ ` \\ or a new line). Write it without."); return 1
        rest = [rest[0], "command", cmd, "changes"]
        opts = {"say": "{out}", **{k: str(d[k]) for k in ("done", "every", "for") if d.get(k)}, **opts, "repeat": True}
    if len(rest) < 2 or rest[1] not in KINDS:
        print("usage: watch.py add \"NAME\" KIND ...   kinds: " + ", ".join([*KINDS, *kinds()])); return 1
    name, kind, args = rest[0].strip(), rest[1], rest[2:]
    need = {"download": 0, "command": 2}.get(kind, 1)
    if len(args) < need:
        print(f"{kind} needs {'a command and a condition' if kind == 'command' else 'what to watch'}"); return 1
    done = opts.get("done", "").strip()
    if done and (kind != "command" or not opts.get("repeat")):
        print("--done is for a repeating command: any other watch is over once it came true"); return 1
    items = load()
    if len(items) >= MAX:
        print(f"Already watching {MAX} things, which is the most. Remove one first."); return 1
    w = {"name": name, "kind": kind, "args": args, "created": round(time.time(), 1), "every": max(10, span(opts.get("every", 60 if kind == "command" else 30), 30)),
         "until": round(time.time() + min(7 * 86400, span(opts.get("for", "24h"), 86400))), "last": 0}
    if kind == "command":
        w["every"] = max(30, w["every"])
        if args[1] not in ("exit0", "fails", "changes", "contains", "lacks", "below", "above"):
            print("the condition is one of: exit0, fails, changes, contains TEXT, lacks TEXT, below N, above N"); return 1
        if args[1] in ("contains", "lacks", "below", "above") and len(args) < 3:
            print(f"{args[1]} needs a value"); return 1
        if args[1] in ("below", "above"):
            try:
                float(args[2])
            except ValueError:
                print(f"{args[1]} needs a number"); return 1
    if of:
        w["of"] = of
    if opts.get("say"):
        w["say"] = opts["say"]
    if opts.get("repeat"):
        w["repeat"] = True
    if done:
        w["done"] = done
    # where it starts from, and whether it can come true at all
    if kind == "download":
        files = half_done(downloads(), fresh=180)
        if not files:
            print("Nothing is downloading in the Downloads folder right now."); return 1
        w["memo"] = {"files": files}
    elif kind == "process-ends" and not procs(args[0]):
        print(f"No program with {args[0]} in its name is running, so there is nothing to wait for."); return 1
    elif kind == "file-changes":
        w["memo"] = stat(args[0])
        if w["memo"] is None:
            print(f"{args[0]} does not exist. Use file-appears to wait for it."); return 1
    elif kind == "command":
        ok, why = allowed(args[0])
        if not ok:
            print(f"That command is not watched: it {why}. A watch runs its command again and again with nobody asked, so it may only read."); return 1
        code, out = run_cmd(args[0])
        if code is None:
            print(f"That command could not be run ({out or 'no answer in 30 seconds'}), so it is not watched."); return 1
        if of and code:
            print(f"Not watched: {first_line(out) or 'its tool failed'}."); return 1
        if done.lower() in out.lower() and done:
            print(f"That is over already, so there is nothing to wait for (it printed: {first_line(out)})."); return 1
        if args[1] == "changes":
            w["memo"] = {"out": out}
        elif args[1] in ("below", "above") and first_number(out) is None:
            print(f"That command prints no number to compare (it printed: {out[:120] or 'nothing'})."); return 1
    true_now, _, _ = check(w) if kind not in ("download", "file-done", "file-changes") and not (kind == "command" and args[1] == "changes") else (False, None, "")
    if true_now and not w.get("repeat"):
        print(f"That is already the case right now, so there is nothing to wait for ({name})."); return 1
    w.pop("seen", None)
    items = [x for x in items if x["name"].lower() != name.lower()] + [w]
    save(items)
    hours = round((w["until"] - time.time()) / 3600)
    print(f"Watching {name}: I will say so when it happens (checked every {w['every']} seconds, for {hours} hours{f', or until it says "{done}"' if done else ""}).")
    try:
        sys.path.insert(0, os.path.join(P.ABILITIES, "pc"))
        import undo
        undo.note("command", f"the watch on {name}", run=[os.path.relpath(os.path.abspath(__file__), P.ROOT), "remove", name], say=f"I stopped watching {name}.")
    except Exception:
        pass
    return 0


def tick():
    items, keep, changed = load(), [], False
    now = time.time()
    for w in items:
        if now >= w.get("until", 0):
            if not w.get("told"):                            # (a repeating one that told something just ends)
                print(json.dumps({"expired": w["name"]}, ensure_ascii=False))
            changed = True
            continue
        if now - w.get("last", 0) < w.get("every", 30):
            keep.append(w); continue
        w["last"] = round(now, 1); changed = True
        if w.get("kind") == "command":
            ok, why = allowed((w.get("args") or [""])[0])
            if not ok:
                print(json.dumps({"refused": w["name"], "why": why}, ensure_ascii=False))
                continue
        try:
            ok, memo, out = check(w)
        except Exception as e:
            ok, memo, out = False, w.get("memo"), ""
            w["errors"] = w.get("errors", 0) + 1
            if w["errors"] >= 20:
                print(json.dumps({"broken": w["name"], "why": str(e)[:160]}, ensure_ascii=False))
                continue
        w["memo"] = memo
        seen = w.pop("seen", "")
        if w.get("done") and w["done"].lower() in seen.lower():
            # the last word, also when it was true before (a sentence with no {out} in it tells of what came before the end)
            last = w if "{out}" in w.get("say", "") else {**w, "say": ""}
            print(json.dumps({"name": w["name"], "say": sentence(last, out or first_line(seen)), "kind": w["kind"], "repeat": True}, ensure_ascii=False))
            continue
        if w.get("repeat"):
            was = w.get("was", False)
            w["was"] = bool(ok)
            if ok and not was:
                w["told"] = True
                print(json.dumps({"name": w["name"], "say": sentence(w, out), "kind": w["kind"], "repeat": True}, ensure_ascii=False))
            if w["kind"] == "command" and w["args"][1] == "changes" and ok:
                w["was"] = False                             # (compared with this one from now on: every change is told, also one right after another)
            keep.append(w)
        elif ok:
            print(json.dumps({"name": w["name"], "say": sentence(w, out), "kind": w["kind"]}, ensure_ascii=False))
        else:
            keep.append(w)
    if changed:
        # the checks above can take a while (a command, up to half a minute each): what was added or removed meanwhile
        # by "watch.py add" / "remove" is in the file, not in the list read at the start
        key = lambda w: (w.get("name"), w.get("created"))
        seen, mine, now_there = {key(w) for w in items}, {key(w): w for w in keep}, load()
        merged = [mine[key(w)] for w in now_there if key(w) in mine] + [w for w in now_there if key(w) not in seen]
        save(merged)
    return 0


def main(a):
    if not a:
        print(__doc__ + kinds_text()); return 0
    if a[0] == "new" and len(a) == 2:
        return new(a[1])
    if a[0] == "add":
        return add(a[1:])
    if a[0] == "tick":
        return tick()
    if a[0] == "list":
        items = load()
        if not items:
            print("I am not watching for anything."); return 0
        print(f"Watching {len(items)} thing{'s' if len(items) > 1 else ''}: " + "; ".join(
            f"{w['name']} ({w.get('of') or w['kind'] + (' ' + ' '.join(str(x) for x in w['args'])[:60] if w.get('args') else '')}, {max(0, round((w['until'] - time.time()) / 3600))} h left)" for w in items) + ".")
        return 0
    if a[0] == "remove" and len(a) > 1:
        items = load()
        what = " ".join(a[1:]).lower().strip()
        keep = [] if what in ("all", "everything") else [w for w in items if what not in w["name"].lower()]
        gone = [w["name"] for w in items if w not in keep]
        if not gone:
            print(f"I am not watching anything called {what}." if items else "I am not watching for anything."); return 3
        save(keep)
        print("Stopped watching " + ", ".join(gone) + ".")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
