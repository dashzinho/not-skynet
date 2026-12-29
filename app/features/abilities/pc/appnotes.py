"""How they like things done in one app, kept for the screen pilot: "in Notepad, always sign with my first name".
  appnotes.py add "Notepad" "sign with my first name" -> kept, and given to the pilot whenever that app is the one it works in
  appnotes.py list ["Notepad"]
  appnotes.py forget "Notepad" [N]              -> all of them, or the one with that number
Ten apps, five notes each, two hundred characters a note. A note is a preference: it never makes a press that needs
their yes go without it. (15 Dec 2026.) Not from a run that nobody attends."""
import json
import os
import re
import sys

import notskynet_paths as P

APPS, NOTES, LONG = 10, 5, 200
FILE = P.data("app-notes.json")


def key(app):
    return re.sub(r"\.exe$", "", re.sub(r"\s+", " ", str(app or "")).strip().lower())


def read():
    try:
        with open(FILE, encoding="utf-8") as f:
            d = json.load(f)
        return {k: [str(n) for n in v] for k, v in d.items() if isinstance(v, list)} if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def write(d):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    with open(FILE + ".new", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(FILE + ".new", FILE)


def main(a):
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        print("Not from a run that nobody attends.")
        return 1
    d, cmd, app = read(), a[0] if a else "", key(a[1]) if len(a) > 1 else ""
    if cmd == "add" and app and len(a) > 2:
        note = re.sub(r"[\x00-\x1f\x7f]+|\s+", " ", " ".join(a[2:])).strip()[:LONG]
        if not note:
            print("Nothing to keep.")
            return 1
        if app not in d and len(d) >= APPS:
            print(f"There are notes for {APPS} apps already ({', '.join(sorted(d))}): forget one first.")
            return 1
        if note not in d.setdefault(app, []):
            if len(d[app]) >= NOTES:
                print(f"{app} has {NOTES} notes already: forget one first (appnotes.py list \"{app}\").")
                return 1
            d[app].append(note)
        write(d)
        print(f"Kept for {app}: {note}")
        return 0
    if cmd == "list":
        rows = [f"{k}: " + "; ".join(f"{i + 1}. {n}" for i, n in enumerate(v)) for k, v in sorted(d.items()) if not app or k == app]
        print("\n".join(rows) or "No notes.")
        return 0
    if cmd == "forget" and app:
        n = int(a[2]) if len(a) > 2 and a[2].isdigit() else 0
        if app not in d or n > len(d[app]):
            print("No such note.")
            return 1
        if n:
            d[app].pop(n - 1)
        if not n or not d[app]:
            d.pop(app)
        write(d)
        print("Forgotten.")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
