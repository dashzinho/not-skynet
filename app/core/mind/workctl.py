"""Workers: a job of your own, done in a session of its own beside the conversation (mind/workers.js).
For a job that needs nobody and takes a minute or more: a briefing, a comparison, research, a check of many things.
The worker has none of your conversation: the brief must say all of it (what to find or make, from where, what
the result should look like, and any fact from the conversation it needs). It has no browser, no screen, no login
and (unless started with --shell) no shell, cannot ask, sends, pays and deletes nothing, and its memory is closed like a routine's. The app says its
report and shows its page when it is done, through the queue, and says so if it fails: do not wait for it and do not
report it yourself. What it worked out is kept in a notes file (list shows where): answer later questions from it.

    workctl.py start "Short name" --brief "everything the job needs" [--long] [--model name]
    workctl.py start "Short name" --brief-file path/to/brief.txt
    workctl.py start "Short name" --shell --brief "..."   only for a job that must run your own scripts (a briefing
                            that uses quotes.py): it is given a shell, under the guards of a routine. Without it a
                            worker reads, searches the web, looks things up with connectors and writes its pages.
    workctl.py start "Short name" --self --brief "..."    a change to your own abilities, skills or rules: its memory
                            is open, so it gets no web and no connector. Only for that.
    ... --quiet             they want it on the screen and not read out; --first: they want it before anything else
    workctl.py list         what is at work, waiting and done today
    workctl.py again N      job N once more, from the brief that was kept (after it failed or was cut short)
    workctl.py stop N       stop job N

Two run at a time; more wait their turn. --long: it may take up to ninety minutes (thirty otherwise)."""
import os, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(a):
    if not a or a[0] not in ("start", "list", "stop", "again"):
        print(__doc__)
        return 1
    # a worker hands nothing on and ends nothing: what is started and stopped is the conversation's to decide
    if a[0] != "list" and (os.environ.get("NOTSKYNET_WORKER") or os.environ.get("NOTSKYNET_UNATTENDED") == "1"):
        print("Not from a run that nobody attends: do the work here, or say in your result what is left.")
        return 1
    if not P.endpoint():
        print("Assistant is not running.")
        return 1
    if a[0] == "list":
        r = P.call_app("/work", {"do": "list"}, timeout=5)
    elif a[0] in ("stop", "again"):
        if len(a) < 2 or not a[1].isdigit():
            print(f"Which one? workctl.py {a[0]} N (workctl.py list shows the numbers).")
            return 1
        r = P.call_app("/work", {"do": a[0], "n": a[1]}, timeout=10)
    else:
        opt = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else ""
        name = a[1] if len(a) > 1 and not a[1].startswith("--") else ""
        brief = opt("--brief")
        if opt("--brief-file"):
            try:
                brief = open(opt("--brief-file"), encoding="utf-8-sig").read()
            except OSError as e:
                print(f"The brief file could not be read: {e}")
                return 1
        # (the brief can be long: it goes by file, not in the address)
        run = P.data("run"); os.makedirs(run, exist_ok=True)
        f = os.path.join(run, f"brief-{os.getpid()}-{int(time.time())}.txt")
        with open(f, "w", encoding="utf-8") as h:
            h.write(brief)
        r = P.call_app("/work", {"do": "start", "name": name, "file": f, "long": "1" if "--long" in a else "0", "self": "1" if "--self" in a else "0", "shell": "1" if "--shell" in a else "0", "how": "quiet" if "--quiet" in a else "first" if "--first" in a else "", "model": opt("--model")}, timeout=10)
        if r is None:
            try:
                os.remove(f)
            except OSError:
                pass
        elif not r.startswith("Not started") and opt("--brief-file"):
            # (a brief written for this is taken away once the work has begun; any other file named is left where it is. Refused, it is
            # still needed: a helper was sent to read it, and it was gone)
            try:
                bf, home = os.path.realpath(opt("--brief-file")), os.path.realpath(os.path.join(P.STATE, "briefs"))
                if os.path.dirname(bf).lower() == home.lower():
                    os.remove(bf)
            except OSError:
                pass
    print(r if r is not None else "The app did not answer.")
    return 0 if r is not None else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
