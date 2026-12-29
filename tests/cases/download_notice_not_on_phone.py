"""Dec 2026: every finished download (one per mod zip) reached the person's own WhatsApp chat as a note while they were
away: of no use. A finished download is said or shown at the PC at most, never pushed to the phone, and
"downloadNotices": false in settings turns it off entirely."""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
        return f.read()


def run(check):
    sj, wj, sp = read("app", "features", "presence", "sentinel.js"), read("app", "features", "presence", "watch.js"), read("app", "features", "presence", "sentinel.py")
    check("sentinel.js announces downloads with phone off", re.search(r"phone:\s*o\.kind\s*!==\s*'downloads'", sj) is not None)
    check("sentinel.js honours downloadNotices false", "downloadNotices === false" in sj)
    check("watch.js skips pc-only lines in toPhone", "if (pcOnly.has(line)) continue;" in wj and "opts.phone === false" in wj)
    check("sentinel.py honours downloadNotices false", '"downloadNotices"' in sp)
