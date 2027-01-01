"""Bringing them up to date (features/presence/catchup.js), started by the mind: for "catch me up" in words the app did not catch.
The app looks at what is new by itself, in seconds, and brings it as a note of its own once this turn is over.

    catchup.py [mail|calendar|news]     start it now; with a word only that kind ("any mail?")"""
import os
import sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def main():
    if os.environ.get("NOTSKYNET_WORKER") or os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        print("Not from a run that nobody attends.")
        return 1
    only = next((x for x in sys.argv[1:] if x in ("mail", "calendar", "news")), "")
    r = P.call_app("/catchup", {"only": only} if only else {}, timeout=5) if P.endpoint() else None
    print(r if r is not None else "Assistant is not running.")
    return 0 if r is not None else 1


if __name__ == "__main__":
    sys.exit(main())
