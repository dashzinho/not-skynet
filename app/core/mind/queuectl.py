"""The queue: what was finished in the background while they were busy, kept by the app until they want it
(mind/tray.js). The app asks them once and presents an item when they say yes, its name or "what's in the queue",
with no help from the mind. This tool is for the rare time they ask in words the app did not catch.

    queuectl.py list        what is waiting, numbered
    queuectl.py show N      present item N now: the app says its report and puts up its page (say nothing more)
    queuectl.py drop N      item N no longer matters: it leaves the queue (its page stays a "show me" away)
    queuectl.py drop all    every finished result leaves the queue (an overview they put aside is kept)
    queuectl.py said [N]    the reports the app presented lately, whole (or item N's): to answer questions about them
    queuectl.py keep "short name"
                            an answer of yours was cut off for another subject: the app keeps where you stopped (what
                            they had not heard, and its page) under that name, and offers the way back later
    queuectl.py add "short name" --say "two or three sentences" [--page file.html]
                            something of the mind's own that is finished but not for this moment: the app offers it
                            when they are free, instead of it being added to an answer"""
import sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(a):
    if not a or a[0] not in ("list", "show", "drop", "add", "said", "keep"):
        print(__doc__)
        return 1
    if a[0] == "add":
        opt = lambda k: a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else ""
        name = a[1] if len(a) > 1 and not a[1].startswith("--") else ""
        if not P.endpoint():
            print("Assistant is not running.")
            return 1
        r = P.call_app("/queue", {"do": "add", "name": name, "say": opt("--say"), "page": opt("--page")}, timeout=5)
        print(r if r is not None else "The queue did not answer.")
        return 0 if r is not None else 1
    if a[0] == "keep":
        if not P.endpoint():
            print("Assistant is not running.")
            return 1
        r = P.call_app("/queue", {"do": "keep", "name": a[1] if len(a) > 1 else ""}, timeout=5)
        print(r if r is not None else "The queue did not answer.")
        return 0 if r is not None else 1
    if a[0] == "drop" and len(a) > 1 and a[1] == "all":
        pass
    elif a[0] not in ("list", "said") and (len(a) < 2 or not a[1].isdigit()):
        print(f"Which one? queuectl.py {a[0]} N (queuectl.py list shows the numbers).")
        return 1
    if not P.endpoint():
        print("Assistant is not running.")
        return 1
    r = P.call_app("/queue", {"do": a[0], "n": a[1] if len(a) > 1 else "0"}, timeout=5)
    print(r if r is not None else "The queue did not answer.")
    return 0 if r is not None else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
