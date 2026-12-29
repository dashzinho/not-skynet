"""A list of things watched for that cannot be read is kept aside, never taken for empty and written over
(16 Dec 2026: watch.py had its own reader, which did)."""
import glob, importlib.util, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    spec = importlib.util.spec_from_file_location("watch_under_test", os.path.join(ROOT, "app", "features", "presence", "watch.py"))
    w = importlib.util.module_from_spec(spec); spec.loader.exec_module(w)
    os.makedirs(os.path.dirname(w.FILE), exist_ok=True)
    for f in glob.glob(w.FILE + "*"):
        os.remove(f)
    check("no list yet is an empty list", w.load() == [], "")
    w.save([{"id": "a"}]); check("a saved list is read back", w.load() == [{"id": "a"}], "")
    open(w.FILE, "w", encoding="utf-8").write('[{"id": "a"}, {"id": "b"')          # cut off in the middle
    got = w.load(); w.save(got + [{"id": "c"}])
    aside = [f for f in glob.glob(w.FILE + ".unreadable-*")]
    check("a list cut off in the middle is kept aside before anything is saved over it", got == [] and len(aside) == 1 and '"b"' in open(aside[0], encoding="utf-8").read(), str(aside))
    check("and the new list is whole", w.load() == [{"id": "c"}], "")
    for f in glob.glob(w.FILE + "*"):
        os.remove(f)
