"""Taking back what Assistant just did: "undo that", "put it back", "take that back".

Every tool that changes something it can reverse writes one line to state/logs/undo.jsonl as it does it: text typed at
the cursor, a file moved or renamed, a window moved, an app opened or docked, a volume changed, a workspace laid out.
Things that cannot be taken back (a message sent) write a line too, so the answer is honest: "that is sent, I cannot
take it back", never a silent nothing.

    undo.py last            take back the newest thing still standing (done in the last 15 minutes)
    undo.py last --json     the same, answer as JSON (the app acts on {"display": ...} and {"groups": ...} itself)
    undo.py list            what could be taken back, newest first
    undo.py note KIND "WHAT" [JSON]     written by a tool that is not Python (the app)

From Python: import undo; undo.note("typed", "the 42 characters typed into Notepad", hwnd=..., n=42)"""
import ctypes, json, os, re, subprocess, sys, time
from ctypes import wintypes

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("undo.jsonl")
FRESH = 15 * 60                               # older than this is not taken back on a bare "undo that"
TYPED_FRESH = 120                             # typed text: two minutes
KEEP = 60
u32 = ctypes.windll.user32
u32.GetForegroundWindow.restype = wintypes.HWND
HERE = os.path.dirname(os.path.abspath(__file__))


def read():
    try:
        out = []
        for ln in open(FILE, encoding="utf-8").read().splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
        return out
    except OSError:
        return []


def write(items):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for e in items[-KEEP:]:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    os.replace(tmp, FILE)


def note(kind, what, **data):
    """One thing done, and what is needed to take it back. Never raises: a journal that cannot be written must not
    stop the action itself."""
    try:
        items = read()
        items.append({"t": round(time.time(), 1), "kind": kind, "what": what, **data})
        write(items)
    except Exception:
        pass


def shrink_typed(hwnd, n):
    """Some of what was typed into this window was taken back again (a "scratch that", a rewrite): the earlier notes
    are made that much shorter, newest first, so an undo never eats text of theirs that stood before."""
    try:
        items, left = read(), int(n)
        for e in reversed(items):
            if left <= 0:
                break
            if e.get("kind") == "typed" and not e.get("undone") and int(e.get("hwnd") or 0) == int(hwnd or 0):
                take = min(left, int(e.get("n") or 0))
                e["n"] = int(e.get("n") or 0) - take
                left -= take
                if e["n"] <= 0:
                    e["undone"] = True
        write(items)
    except Exception:
        pass


def ago(t):
    s = max(0, time.time() - t)
    return "just now" if s < 45 else f"{round(s / 60) or 1} minute{'s' if round(s / 60) > 1 else ''} ago" if s < 3600 else f"{round(s / 3600)} hour{'s' if round(s / 3600) > 1 else ''} ago"


# ---------------- how each kind is taken back: returns (done?, sentence) ----------------
def back_typed(e):
    import typing_keys as K
    if int(u32.GetForegroundWindow() or 0) != int(e.get("hwnd") or -1):
        return False, "The window I typed into is not in front any more, so I left the text alone."
    if K.password_focused():
        return False, "The cursor is in a password field now. I do not type there."
    K.backspace(int(e.get("n") or 0))
    return True, "Removed what I typed."


def back_moved(e):
    import shutil
    src, dst = e.get("src"), e.get("dst")
    if not dst or not os.path.exists(dst):
        return False, f"{os.path.basename(dst or '')} is not where I put it any more."
    if os.path.exists(src):
        return False, f"Something else is at {src} now, so I left it."
    os.makedirs(os.path.dirname(src), exist_ok=True)
    shutil.move(dst, src)
    return True, f"Put {os.path.basename(src)} back in {os.path.basename(os.path.dirname(src)) or os.path.dirname(src)}."


def run_tool(script, *args, timeout=25):
    r = subprocess.run([sys.executable, os.path.join(HERE, script), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, creationflags=0x08000000)
    return r.returncode == 0, (r.stdout or "").strip().splitlines()[:1]


def back_docked(e):
    apps, back = [str(a) for a in e.get("apps") or []], [str(a) for a in e.get("back") or []]
    # (one app docked in the place of another: that one is docked again)
    ok, out = run_tool("dock.py", "put", *back, *(["--off", *apps] if apps else [])) if back else run_tool("dock.py", "off", *apps)
    return ok, (out[0] if out else "Put them back.")


def back_windows(e):
    """Windows put back where they were (a snap, a maximise, a workspace laid out)."""
    import dock
    n = 0
    for w in e.get("windows") or []:
        h = wintypes.HWND(w["hwnd"])
        if not u32.IsWindow(h):
            continue
        try:
            dock.place(h, w["rc"], w.get("show", 1), w.get("flags"))
            if w.get("hidden"):
                u32.ShowWindow(h, 0)
            n += 1
        except Exception:
            pass
    return (n > 0), ("Put the window back." if n == 1 else f"Put {n} windows back where they were." if n else "Those windows are gone.")


def back_workspace(e):
    """A workspace laid out: the windows go back where they were, and what was docked for it comes off."""
    said = []
    if e.get("docked"):
        ok, out = run_tool("dock.py", "off", *[str(a) for a in e["docked"]])
        if ok:
            said.append("took the apps off my screen")
    ok, line = back_windows(e)
    if ok:
        said.append("put the windows back where they were")
    if e.get("undocked") and run_tool("dock.py", "put", *[str(a) for a in e["undocked"]])[0]:
        said.append("put your apps on my screen again")
    return bool(said), ("I " + " and ".join(said) + "." + (" The apps I started are still open." if e.get("started") else "") if said else "Those windows are gone.")


def back_opened(e):
    """The windows that appeared when the app was opened are asked to close (the app's own "do you want to save?"
    still asks). Only when the app was not running before: a new window of an app already open cannot be told apart."""
    import psutil, dock
    before, t, closed = set(e.get("before") or []), e.get("t", 0), 0
    # only that app's windows: something he opened himself in the same minutes is not ours to close
    words = [x for x in "".join(ch if ch.isalnum() else " " for ch in str(e.get("name") or "").lower()).split() if len(x) >= 3]
    for w in dock.windows():
        hwnd = w[0]
        if hwnd in before:
            continue
        if words and not any(x in (str(w[1]) + " " + str(w[2])).lower() for x in words):
            continue
        try:
            started = psutil.Process(dock.pid_of(wintypes.HWND(hwnd))).create_time()
        except Exception:
            continue
        if started >= t - 3:
            u32.PostMessageW(wintypes.HWND(hwnd), 0x0010, 0, 0)          # WM_CLOSE
            closed += 1
    return (closed > 0), (f"Closed {e.get('name') or 'it'}." if closed else f"I cannot tell which window was {e.get('name') or 'that'}: it was already running, so I left it open.")


def back_appvolume(e):
    ok, out = run_tool("pcctl.py", "appvolume", str(e["app"]), "set", str(e["was"]))
    return ok, (f"{str(e['app']).capitalize()} is back at {e['was']} percent." if ok else f"{e['app']} is not playing any more.")


def back_keys(e):
    ok, _ = run_tool("pcctl.py", *e["args"])
    return ok, e.get("say") or "Done."


def back_command(e):
    """A tool's own way back: {"run": [script, args...]} (a watch removed, a reminder taken out)."""
    run = [str(x) for x in e.get("run") or []]
    if not run:
        return False, "I do not know how to take that back."
    argv = P.own_tool_argv(run)          # one of his own tools only: a note is text anyone could have written
    if not argv:
        return False, "I do not know how to take that back."
    r = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=25, creationflags=0x08000000)
    first = ((r.stdout or "").strip().splitlines() or [""])[0]
    try:
        said = json.loads(first)
        first = said.get("error") or first
        # (25 Dec 2026: the way back can need their yes by now, and this said it was done)
        if r.returncode == 0 and (said.get("result") or {}).get("ask"):
            e["next"] = said["result"].get("next") or ""                   # (what to do with their answer: for who runs this)
            return False, said["result"]["ask"]
    except (ValueError, AttributeError):
        pass
    return r.returncode == 0, (e.get("say") or first or "Done.") if r.returncode == 0 else (first or f"I could not take back {e['what']}.")


BACK = {"workspace": back_workspace, "typed": back_typed, "moved": back_moved, "docked": back_docked, "windows": back_windows, "opened": back_opened,
        "appvolume": back_appvolume, "keys": back_keys, "command": back_command}


def last(as_json=False, force=False, since=0.0):
    """since: only what was done after this moment (what they asked for last): \"undo that\" after a note took back a watch of before it"""
    items = read()
    live = [e for e in items if not e.get("undone") and e["t"] >= since]
    out = {"ok": False}
    if not live:
        out["say"] = "There is nothing of mine to undo."
        out["none"] = True
    else:
        e = live[-1]
        # typed text is taken back only while it is surely still the last thing in that window: later he has typed on
        if e["kind"] == "typed" and time.time() - e["t"] > TYPED_FRESH and not force:
            out["say"] = f"I typed that {ago(e['t'])}, and you may have written more since, so I left it. Say undo it anyway if you want those {e.get('n')} characters removed from where the cursor is."
            out["stale"] = True
        elif time.time() - e["t"] > FRESH and not force:
            out["say"] = f"The last thing I could take back is {e['what']}, {ago(e['t'])}. That is a while back, so I left it. Say so if you do want it undone."
            out["stale"] = True
        elif e["kind"] == "final":
            out["say"] = f"I cannot take back {e['what']}: {e.get('why') or 'it is done and out of my hands'}."
            e["undone"] = "told"                             # said once; the next "undo" reaches what came before it
            write(items)
        elif e["kind"] == "display":
            out.update(ok=True, display=e.get("cmd") or "show", say="")
            e["undone"] = True; write(items)
        elif e["kind"] == "groups":
            # (the brain is no AI's to change: only the app, that heard them say it, takes this back)
            out.update(ok=as_json, groups=True, say="" if as_json else "Only they can take that back: they say \"undo the groups\".")
            if as_json:
                e["undone"] = True; write(items)
        else:
            fn = BACK.get(e["kind"])
            try:
                ok, say = fn(e) if fn else (False, f"I do not know how to take back {e['what']}.")
            except Exception as x:
                ok, say = False, f"I could not take back {e['what']}: {str(x)[:120]}."
            out.update(ok=ok, say=say, **({"next": e["next"]} if e.get("next") else {}))
            e["undone"] = True if ok else "failed"
            write(items)
    print(json.dumps(out, ensure_ascii=False) if as_json else out["say"] + (f"\n({out['next']})" if out.get("next") else ""))
    return 0


def main(a):
    if a[:1] == ["last"]:
        since = a[a.index("--since") + 1] if "--since" in a[:-1] else ""
        return last("--json" in a, since=float(since) if re.fullmatch(r"\d+(?:\.\d+)?", since) else 0.0)
    if a[:1] == ["force"]:                                   # "yes, undo it": the newest one, however old
        return last("--json" in a, force=True)
    if a[:1] == ["list"]:
        live = [e for e in read() if not e.get("undone")][::-1]
        if not live:
            print("Nothing to undo."); return 0
        for e in live[:10]:
            print(f"- {e['what']} ({ago(e['t'])})" + (" [cannot be taken back]" if e["kind"] == "final" else ""))
        return 0
    if a[:1] == ["note"] and len(a) >= 3:
        try:
            data = json.loads(a[3]) if len(a) > 3 else {}
        except ValueError:
            data = {}
        note(a[1], a[2], **(data if isinstance(data, dict) else {}))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
