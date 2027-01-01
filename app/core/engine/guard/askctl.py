"""The question that waits for their yes. The app asks it, hears the answer and tells it: never ask for a yes yourself.

    askctl.py job --act "uninstall: Kestrel" --act "delete: D:/Games/Kestrel" --act "send: robin@example.org"
                  one yes for a whole job, put to them before it begins: every step that needs a yes, in one question.
                  Kinds: uninstall, install, delete (the whole path), send (the address, or the name as the app shows it),
                  publish, pay ("20 CHF, lamps.example": the most it may cost, and where). After their yes do all of it,
                  what follows from it too. Only what goes beyond it is asked again.
                  Entries of their calendar too, several in one question: --act "delete: calendar EVENT_ID" (or its exact title)
    askctl.py wait    for a helper: waits for their answer to the question it caused (90 s), and says it
    askctl.py show    what is waiting (nothing printed means nothing is)
    askctl.py drop    it is no longer waiting, because it no longer applies. Not because they spoke of something else: the app sees to that

Dropping removes the notice on their screen and the prepared action behind it (a message an app's tool had ready),
so nothing can still be confirmed later by a stray yes. It deletes nothing of theirs."""
import glob, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import consent                                # noqa: E402


def job(a):
    import act
    lines = [a[i + 1] for i, x in enumerate(a[:-1]) if x == "--act"]
    def one(x):
        m = re.fullmatch(r"(?i)\s*delete\s*:\s*calendar[\s:]+(.+?)\s*", x)
        return consent.entry(m[1], by_name=True) if m else act.said(x)
    got = [one(x) for x in lines]
    dates = [x for x in got if x and "act" in x]
    acts = [{**x["act"], "job": True} if x and "act" in x else x for x in got]
    if not acts or None in acts or len(acts) > 12:
        bad = [x for x, y in zip(lines, got) if y is None]
        print("Not asked. " + (f"This cannot be read: {'; '.join(bad)}. " if bad else "") + "Each --act is one kind and one thing, as shown here:\n" + __doc__.split("\n\n")[1])
        return 2
    w = consent.waiting()
    if w and w.get("source") != "guard":
        print("Another question is with them. End your turn; you are told the answer, then ask this one.")
        return 2
    whole = "; ".join(f"{x['kind']}: {x['target']}" for x in acts)
    # (a date in the calendar is asked about with its day, in words of its own; the rest of the job as ever)
    rest, text, shown = [a for a in acts if not a["target"].startswith("calendar:")], "", whole.replace("; ", "\n")
    if dates:
        text, shown = consent.entries(dates), "\n".join([*(x["said"].strip(",") for x in dates), *(f"{a['kind']}: {a['target']}" for a in rest)])
    if dates and rest:
        other = act.words(rest)
        text = f"{text[:-1]} and {other[0].lower()}{other[1:-1]}, all of it?"
    if not consent.note_ask("ask", text, what="a whole job", key="job " + whole, acts=acts, shown=shown):
        print("The question could not be put to them: do not do it.")
        return 2
    print(f"The app is asking them now: \"{consent.waiting()['text']}\" Say nothing about it and end your turn. You are told the answer; one yes covers all of it.")
    return 0


def wait():
    w = consent.waiting()
    if not w:
        print("Nothing is waiting.")
        return 0
    end = time.time() + 90
    while time.time() < end:
        said, words = consent.verdict(w["at"])
        if said:
            print({"yes": "They said yes. Run the same step again.", "no": "They said no. Do not do it."}.get(said, f"They said yes with a change: {words}"))
            return 0
        if (consent.waiting() or {}).get("at") != w["at"]:
            break
        time.sleep(1)
    print("No answer. Leave that step out, finish the rest, and report that it still needs their yes.")
    return 1


def main(a):
    f = os.path.join(P.STATE, "ask-pending.json")
    if a[:1] == ["job"]:
        return job(a[1:])
    if a[:1] == ["wait"]:
        return wait()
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
