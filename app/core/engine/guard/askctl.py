"""The question that is waiting for their yes: see it, or take it away.

    askctl.py show     what is waiting (nothing printed means nothing is)
    askctl.py drop     it is no longer waiting: they said no, changed the subject, or it no longer applies

Dropping removes the notice on their screen and the prepared action behind it (a message an app's tool had ready),
so nothing can still be confirmed later by a stray yes. It deletes nothing of theirs."""
import glob, json, os, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import consent                                # noqa: E402


def main(a):
    f = os.path.join(P.STATE, "ask-pending.json")
    if a[:1] == ["show"]:
        try:
            d = json.load(open(f, encoding="utf-8"))
            print(f"Waiting for their yes ({d.get('source')}): {d.get('text') or d.get('what') or ''}")
        except (OSError, ValueError):
            pass
        return 0
    if a[:1] == ["drop"]:
        was = os.path.exists(f)
        consent.clear_ask()
        n = 0
        for p in glob.glob(os.path.join(P.STATE, "*-pending.json")):
            if os.path.basename(p) == "ask-pending.json":
                continue
            try:
                os.remove(p); n += 1
            except OSError:
                pass
        print("Dropped: nothing is waiting for a yes any more." if was or n else "Nothing was waiting.")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
