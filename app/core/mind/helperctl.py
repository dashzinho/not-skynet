"""A look inside his helpers (the background agents his session starts for long jobs): what each one is doing, its
last steps and what each step returned, so he never runs one blind (24 Nov 2026: "there should be a way for you to
control this, you can't just be running blindly without knowing what's going on").

    helperctl.py list                 each helper: id, what, state, how long, the step it is on
    helperctl.py show [id|words] [-n 6]   the last steps of one (the newest working one by default): the command or
                                      tool, how long ago, and the end of what it returned; then its final report
Reads state/live/helpers.json (app/core/mind/helpers.js keeps it) and the helper's own transcript. Changes nothing.
Stopping or steering one is done with the session's own tools (its id is printed)."""
import json, os, sys, time
import notskynet_paths as P  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


STALE = 90        # seconds: the app writes the record every few seconds; older means the app is not running


def helpers():
    """The record the app keeps. When the app has not written it for a while, what was "working" then is not known
    to be working now: it is shown as stopped (a helper lives inside the app's session)."""
    try:
        d = json.load(open(P.data("helpers.json"), encoding="utf-8-sig"))
    except (OSError, ValueError):
        return []
    hs = [h for h in (d.get("helpers") or []) if isinstance(h, dict)]
    if time.time() - float(d.get("at") or 0) > STALE:
        for h in hs:
            if h.get("state") in ("working", "quiet"):
                h["state"], h["ended"] = "stopped", "session"
    return hs


def ago(ms):
    s = max(0, int(time.time() - ms / 1000))
    return f"{s}s" if s < 90 else f"{s // 60} min"


def one_line(v, n):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def tail_of(v, n):
    if isinstance(v, list):
        v = "\n".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in v)
    lines = [l.rstrip() for l in str(v or "").splitlines() if l.strip()]
    out = "\n".join(lines[-6:])
    return out[-n:]


def steps(path, n):
    """The last n tool calls of a transcript with their results, and the final text if it ended with one."""
    calls, results, final = [], {}, None
    try:
        size = os.path.getsize(path)
        with open(path, encoding="utf-8", errors="replace") as f:
            if size > 3_000_000:
                f.seek(size - 3_000_000); f.readline()
            for line in f:
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                c = (o.get("message") or {}).get("content")
                if not isinstance(c, list):
                    continue
                for x in c:
                    if not isinstance(x, dict):
                        continue
                    if x.get("type") == "tool_use":
                        calls.append({"id": x.get("id"), "name": x.get("name"), "input": x.get("input") or {}, "at": o.get("timestamp", "")}); final = None
                    elif x.get("type") == "tool_result":
                        results[x.get("tool_use_id")] = (x.get("content"), bool(x.get("is_error")))
                    elif x.get("type") == "text" and o.get("type") == "assistant" and x.get("text", "").strip():
                        final = x["text"].strip()
    except OSError as e:
        return [], None, str(e)
    return [(c, results.get(c["id"])) for c in calls[-n:]], final, ""


def show(h, n):
    print(f'"{h.get("what")}" (id {h.get("id")}): {h.get("state")}, started {ago(h.get("started", 0))} ago, last sign of life {ago(h.get("lastAt", 0))} ago')
    if h.get("ended") == "session":
        print("It ended with the session that started it: it is NOT running and its work is unfinished.")
    path = h.get("file")
    if not path or not os.path.exists(path):         # (a record from before the file was kept: Claude Code's own place)
        import glob
        found = glob.glob(os.path.join(os.path.expanduser("~"), ".claude", "projects", "*", "*", "subagents", f'agent-{h.get("id")}.jsonl'))
        path = found[0] if found else None
    if not path or not os.path.exists(path):
        print("(its transcript is not there: nothing more can be seen)"); return
    st, final, err = steps(path, n)
    if err:
        print(f"(its transcript cannot be read: {err})"); return
    for c, r in st:
        i = c["input"] if isinstance(c["input"], dict) else {"command": str(c["input"])}
        what = i.get("description") or i.get("command") or i.get("file_path") or i.get("pattern") or i.get("prompt") or ""
        print(f'- {c["name"]}: {one_line(what, 160)}')
        if c["name"] == "Bash" and i.get("description") and i.get("command"):
            print(f'    $ {one_line(i["command"], 200)}')
        if r is None:
            print("    (no result yet: this step is still running)" if h.get("state") in ("working", "quiet") else "    (no result: it stopped here)")
        else:
            t = tail_of(r[0], 400)
            print(("    FAILED: " if r[1] else "    -> ") + (t.replace("\n", "\n       ") if t else "(nothing printed)"))
    if final and h.get("state") in ("done", "stopped"):
        print("Its last words: " + one_line(final, 600))
    if h.get("state") in ("working", "quiet"):
        print(f'To stop it: the TaskStop tool with id {h.get("id")}. To tell it something: SendMessage to that id.')


def main():
    a = sys.argv[1:]
    hs = helpers()
    if not a or a[0] == "list":
        if not hs:
            print("No helpers: nothing is running in the background.")
        for h in hs:
            print(f'{h.get("id")}  {h.get("state"):8} {ago(h.get("started", 0)):>7} in  "{h.get("what")}"' + (f'  now: {h.get("step")}' if h.get("step") and h.get("state") != "done" else ""))
        return 0
    if a[0] != "show":
        print(__doc__); return 2
    n = 6
    if "-n" in a:
        try:
            n = max(1, min(30, int(a[a.index("-n") + 1])))
        except (ValueError, IndexError):
            pass
        del a[a.index("-n"):a.index("-n") + 2]
    want = " ".join(a[1:]).strip().lower()
    if not hs:
        print("No helpers: nothing is running in the background."); return 0
    pick = [h for h in hs if want and (want == str(h.get("id", "")).lower() or want in str(h.get("what", "")).lower())]
    if want and not pick:
        print(f'No helper matches "{want}". There are: ' + "; ".join(f'"{h.get("what")}" ({h.get("id")})' for h in hs)); return 1
    for h in (pick or hs):
        show(h, n); print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
