"""20 Dec 2026: a session carries a line for each note, most recent first, within 6,000 characters. At about 200
characters a line that is 29 notes; his brain had 19 after a month. Past that, a note simply was not there any more,
and the first to go were the ones that had not CHANGED lately: a person, a standing preference. And "recent" was the
file's time, which a tidy or a move of the folder resets for every note at once.
Now the same space holds more: the recent ones in full, older ones by name, and a note that is in neither is named
with the request it fits."""
import json, os, subprocess, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const ni = require(process.argv[1]), fs = require('fs'), path = require('path');
const brain = process.argv[2];
const notes = fs.readdirSync(path.join(brain, 'notes')).map((f) => ({ rel: 'notes/' + f, m: fs.statSync(path.join(brain, 'notes', f)).mtimeMs }));
const ix = ni.forPrompt(brain, notes);
const asks = JSON.parse(process.argv[3]);
console.log(JSON.stringify({ lines: ix.lines, total: ix.total, left: ix.left, full: ix.full, rest: (ix.rest || []).map((e) => e.rel),
  fit: asks.map((a) => ni.fit(a, ix.rest || []).map((e) => e.rel)) }));
"""


def brain(home, n):
    d = os.path.join(home, "notes"); os.makedirs(d)
    for i in range(n):
        day = "2026-%02d-%02d" % (1 + i // 28, 1 + i % 28)
        with open(os.path.join(d, "topic%03d.md" % i), "w", encoding="utf-8") as f:
            f.write("---\nsources: [r-1]\nupdated: %s\nsummary: %s\n---\n# Topic %03d\n\ntext\n" % (day, ("what is known about subject number %03d, in a sentence that is as long as real ones are " % i) * 2, i))
    return d


def run_js(home, asks=()):
    r = subprocess.run(["node", "-e", JS, os.path.join(ROOT, "app", "core", "memory", "record", "noteindex.js"), home, json.dumps(list(asks))], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {"err": r.stderr[-400:]}


def run(check):
    with tempfile.TemporaryDirectory() as home:
        brain(home, 12)
        o = run_js(home)
        check("a small brain is carried whole, every note with what it holds", o.get("left") == 0 and len(o.get("lines", [])) == 12 and all("what is known" in l for l in o.get("lines", [])), str(o)[:300])
    with tempfile.TemporaryDirectory() as home:
        d = brain(home, 150)
        with open(os.path.join(d, "dentist.md"), "w", encoding="utf-8") as f:
            f.write("---\nsources: [r-2]\nupdated: 2025-01-02\nsummary: the dentist they go to, and when the next appointment is due\n---\n# Dentist\n\ntext\n")
        # the oldest note by what it says, the newest file on the disk: a tidy touched it
        os.utime(os.path.join(d, "topic000.md"), (time.time() + 500, time.time() + 500))
        o = run_js(home, ["When is my next dentist appointment?", "Play some music.", "What do you know about subject number 003?"])
        lines = o.get("lines", [])
        check("a large one still fits the same space", 0 < sum(len(l) + 1 for l in lines) <= 6000, str(sum(len(l) + 1 for l in lines)))
        check("the most recent notes are there with what they hold", o.get("full", 0) >= 10 and "topic149" in lines[0] and "what is known" in lines[0], lines[0] if lines else str(o)[:300])
        short = [l for l in lines if "what is known" not in l]
        check("older ones are there by name: more notes are seen than before in the same space", len(short) >= 25 and len(lines) >= 50 and "Topic" in short[0], "%d lines, %d by name" % (len(lines), len(short)))
        check("the rest is counted, and known", o.get("left") == 151 - len(lines) and len(o.get("rest", [])) == o.get("left"), str(o.get("left")))
        check("recent is when the note last changed by its own word, not the file's time", "topic000" not in lines[0] and not any("topic000" in l for l in lines[:20]), lines[0] if lines else "")
        fit = o.get("fit", [[], [], []])
        check("a request that names a note he no longer sees gets it named", fit[0][:1] == ["notes/dentist.md"], str(fit[0]))
        check("a request about nothing he keeps gets none", fit[1] == [], str(fit[1]))
        check("and never more than two", len(fit[2]) <= 2, str(fit[2]))
    src = open(os.path.join(ROOT, "app", "core", "memory", "record", "index.js"), encoding="utf-8").read()
    check("the request carries their names only when some note is left out of the list", "noteindex.fit(" in src and "request:compose" in src and "[Notes:" in src and "if (!unseen.length" in src, "")
    check("and he is told what such a line is", "[Notes: ...]" in src, "")
