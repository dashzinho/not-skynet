"""The queue: what was finished in the background while they were busy, kept by the app until they want it
(mind/tray.js). The app asks them once and presents an item when they say yes, its name or "what's in the queue",
with no help from the mind. This tool is for the rare time they ask in words the app did not catch.

    queuectl.py list        what is waiting, numbered
    queuectl.py show N      they want item N now. Its answer says who tells it: the app (say nothing more), or you, with the
                            report it gives you; the page comes up by itself
    queuectl.py hold "name" they want nothing of it until they ask: still at work, finished, or an answer of yours they just cut
                            off and put off (give it a name). The app keeps it and does not bring it up (your word alone
                            keeps nothing back). They want it after all: release "name"
    queuectl.py drop N      item N (or its "name") no longer matters: it leaves the queue (its page stays a "show me" away)
    queuectl.py drop all    every finished result leaves the queue (an overview they put aside is kept)
    queuectl.py said [N]    the reports the app presented lately, whole (or item N's): to answer questions about them
    queuectl.py keep "short name"
                            an answer of yours was cut off for another subject: the app keeps where you stopped (what
                            they had not heard, and its page) under that name, and soon offers the way back. Put off by
                            them ("hold that", "later"): hold, not keep
    queuectl.py add "short name" --say "two or three sentences" [--page file.html]
                            something of the mind's own that is finished but not for this moment: the app offers it
                            later, when they are free, instead of it being added to an answer. Never for something
                            they have just stopped: they know where it is and will ask"""
import os, sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main(a):
    if not a or a[0] not in ("list", "show", "drop", "add", "said", "keep", "hold", "release"):
        print(__doc__)
        return 1
    # what they hear and when is the conversation's to decide
    if a[0] in ("hold", "release") and (os.environ.get("NOTSKYNET_WORKER") or os.environ.get("NOTSKYNET_UNATTENDED") == "1"):
        print("Not from a run that nobody attends.")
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
    elif a[0] not in ("list", "said") and len(a) < 2:
        print(f"Which one? queuectl.py {a[0]} N (queuectl.py list shows the numbers).")
        return 1
    if not P.endpoint():
        print("Assistant is not running.")
        return 1
    r = P.call_app("/queue", {"do": a[0], "n": a[1]} if len(a) > 1 and (a[1].isdigit() or a[1] == "all") else {"do": a[0], "n": "0", "name": a[1] if len(a) > 1 else ""}, timeout=5)
    print(r if r is not None else "The queue did not answer.")
    return 0 if r is not None else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
