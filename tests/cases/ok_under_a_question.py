"""15 Dec 2026: "OK" in a box that says "Delete 3 files?" deletes, and an icon may say what it
does only in its tooltip. The tool saw neither: it judged the name of the button alone. Nothing real is pressed."""
import os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    for p in ("app/features/abilities/pc", "app/core/engine/settings"):
        sys.path.insert(0, os.path.join(ROOT, *p.split("/")))
    import elements as E, screenrisk as R
    B = (0, 0, 50, 20)
    box = {"type": 50032, "name": "Files", "dialog": True, "rect": B, "kids": [{"type": 50020, "name": "Delete 3 samples? This cannot be undone.", "rect": B},
           {"type": 50000, "name": "OK", "rect": B}, {"type": 50000, "name": "Cancel", "rect": B}, {"type": 50000, "name": "More details", "rect": B}]}
    calm = {"type": 50032, "name": "Format cells", "dialog": True, "rect": B, "kids": [{"type": 50000, "name": "OK", "rect": B}]}
    page = [{"type": 50020, "name": "How to delete a file", "rect": B}, {"type": 50000, "name": "Next", "rect": B}, {"type": 50000, "name": "", "help": "Move to bin and delete", "rect": B},
            {"type": 50000, "name": "", "help": "Bold", "rect": B}]
    items = lambda *kids: E.collect({"type": 50032, "kids": list(kids)}, lambda n, e: n.get("kids") or [])[0]
    keep, f = R._hint_file, os.path.join(tempfile.mkdtemp(prefix="assistant-hold-"), "hold.json")
    R._hint_file = lambda: f
    try:
        check("before anything was seen, the guard knows nothing of an OK", not R.command_reason('python app/features/abilities/pc/elements.py press "OK"'))
        got = {i["name"]: E.needs_yes(i, "invoke") for i in items(box)}
        check("OK under a question that deletes needs their yes; what backs out does not", got == {"OK": "delete", "Cancel": "", "More details": ""}, str(got))
        check("...and from then on the guard holds it too", "delete" in R.command_reason('python app/features/abilities/pc/elements.py press "OK"') and "delete" in R.command_reason("python app/features/abilities/pc/elements.py do \"press 'OK'\""), "")
        check("...for ten minutes, and no other name", R._hints(R.time.time() + 700) == [] and not R.command_reason('python app/features/abilities/pc/elements.py press "Next"'), str(R._hints()))
        os.remove(f)
        got = {i["name"]: E.needs_yes(i, "invoke") for i in items(calm, *page)}
        check("OK of a harmless box, and a page that only talks of deleting, ask nothing", got["OK"] == "" and got["Next"] == "", str(got))
        check("an icon goes by its tooltip, and is judged by it", got.get("Move to bin and delete") == "delete" and got.get("Bold") == "", str(got))
        # what stands in the fields
        fld = {"type": 50004, "name": "City", "value": "Lisbon", "rect": B}
        a = E.line(1, items(fld)[0])
        E.Real.values = True
        b, c = E.line(1, items(fld)[0]), E.line(1, items({**fld, "password": True})[0])
        check("what a field holds is told only when asked for, and never of a password", a == '1 edit "City"' and b == '1 edit "City" = "Lisbon"' and "Lisbon" not in c, str([a, b, c]))
    finally:
        E.Real.values = False
        R._hint_file = keep
