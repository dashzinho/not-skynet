"""21 Nov 2026: the brain. What Assistant knows lives in the brain (profile, journal, fact sheets, every exchange); only
the profile, the last journal entries and the last exchanges go into a session, the rest is found with recall. The
session is refreshed (journal first) once the conversation has grown, so every request stays small."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")


def run(check):
    with tempfile.TemporaryDirectory() as d:
        b = os.path.join(d, "brain")   # d is the instance (NOTSKYNET_HOME)
        os.makedirs(os.path.join(b, "journal")); os.makedirs(os.path.join(b, "research"))
        t = time.time()
        turns = [("user", "Should I take the A-Z or the Compact street map?"), ("assistant", "Take the A-Z: the Compact has no index."),
                 ("user", "Book a table in Rome for Friday"), ("assistant", "Booked at eight.")]
        os.makedirs(os.path.join(b, "raw"))
        day = time.strftime("%Y-%m-%d", time.localtime(t - 86400))
        with open(os.path.join(b, "raw", day + ".jsonl"), "w", encoding="utf-8") as f:     # the record
            for i, (r, x) in enumerate(turns):
                f.write(json.dumps({"id": f"r-{day.replace('-', '')}-{i + 1:06d}", "t": t - 86400 + i * 30, "kind": "turn", "role": r, "text": x}) + "\n")
        open(os.path.join(b, "profile.md"), "w", encoding="utf-8").write("# Him\n\n## Games and hobbies\n- Plays chess a lot. (2026-11-20)\n")
        open(os.path.join(b, "research", "street-maps.md"), "w", encoding="utf-8").write("# Street maps\n\n## Compared\n- A-Z: 25 towns.\n- Compact: 7 towns, no index.\n")
        open(os.path.join(b, "journal", time.strftime("%Y-%m-%d") + ".md"), "w", encoding="utf-8").write("## 21:10\n- Open: fado dinner or a quiet place?\n")
        env = dict(os.environ, NOTSKYNET_HOME=d)
        r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "recall.py"), "which street map did we pick", "--k", "3"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("recall finds the decision in the conversation and the fact sheet", "A-Z" in r.stdout and "research" in r.stdout and "conversation" in r.stdout, r.stdout[:300] + r.stderr[-200:])
        check("recall shows the raw ids of the exchanges it found (for a note's sources)", "| r-" in r.stdout, r.stdout[:300])
        r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "recall.py"), "Rome table", "--source", "journal"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("recall can stay within one source", "conversation" not in r.stdout, r.stdout[:200])
        r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "recall.py"), "quantum chromodynamics"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("recall says plainly when nothing matches", r.stdout.startswith("Nothing in the brain"), r.stdout[:120])
        r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "day.py"), "yesterday"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("one day of conversation for the nightly upkeep", "He: Should I take" in r.stdout or "No conversation" in r.stdout, r.stdout[:200])
        # the session prompt: profile, journal and fact sheets, nothing else from the history
        js = r"""
const J = { P: require('./app/core/engine/settings/paths'), log: () => {}, settings: {}, on: () => {}, s: {}, emit: () => {} };
require('./app/core/memory/record')(J);
const p = J.brain.promptBlock(), rec = J.brain.recapBlock();
const fs = require('fs'), path = require('path');
const ix = fs.readFileSync(path.join(J.P.BRAIN, 'index.md'), 'utf8');
fs.writeFileSync(path.join(J.P.BRAIN, 'sam.md'), '---\nsources: [r-1]\nupdated: 2026-11-30\nsummary: Sam, the plumber: his number and what he fixed.\n---\n# Sam\n\n- Fixed the boiler. See [[research/street-maps]].\n');
const p2 = J.brain.promptBlock(), ix2 = fs.readFileSync(path.join(J.P.BRAIN, 'index.md'), 'utf8');
const m1 = fs.statSync(path.join(J.P.BRAIN, 'index.md')).mtimeMs; J.brain.promptBlock();
console.log(JSON.stringify({ profile: /Plays chess a lot/.test(p), journal: /fado dinner/.test(p), research: /research\/street-maps\.md/.test(p), noHistory: !/Booked at eight/.test(p), recap: /Book a table in Rome/.test(rec),
  line: /research\/street-maps\.md \| Street maps: A-Z: 25 towns\./.test(p), file: /\[\[research\/street-maps\]\] Street maps/.test(ix) && /## journal\n1 day/.test(ix),
  summary: /sam\.md \| Sam: Sam, the plumber: his number and what he fixed\. \(2026-11-30\)/.test(p2) && /\[\[sam\]\] Sam: Sam, the plumber/.test(ix2),
  notItself: !/index\.md \|/.test(p2) && !/\[\[index\]\]/.test(ix2), still: fs.statSync(path.join(J.P.BRAIN, 'index.md')).mtimeMs === m1 }));
process.exit(0);
"""
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("brain prompt ran", False, (r.stderr or r.stdout)[-300:])
            return
        check("a session knows his profile", o["profile"], "")
        check("...and the last journal entries", o["journal"], "")
        check("...and which notes exist", o["research"], "")
        check("...with what each one holds, not only its file name", o["line"], "")
        check("the same index is kept as a file in the brain, with the journal's span", o["file"], "")
        check("a note's own summary line is what the index says about it, as soon as the note exists", o["summary"], "")
        check("the index does not list itself, and is not rewritten when nothing changed", o["notItself"] and o["still"], "")
        r = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "health.py"), "--json"], capture_output=True, text=True, env=env, encoding="utf-8")
        check("...and is no note to the health check or to recall (it would repeat every note)", "index.md" not in r.stdout, r.stdout[:300])
        check("the history itself is not carried into every request", o["noHistory"], "")
        check("after a restart the last exchanges come back word for word", o["recap"], "")
    src = __import__("source").app_source()
    check("the session is refreshed by growth, not a fixed size", "grown = tokens - base" in src and "grown > c.refreshGrowth" in src, "")
    check("a grown session is refreshed before the prompt cache runs out in a pause (not after: that would pay it twice)",
          "grown > c.cacheGrowth" in src and "quiet < (c.cacheIdleMin + 9) * 60e3" in src, "")
    check("a journal entry is written before a refresh, silently", "J.sendSilently(`[Housekeeping" in src and "J.restartHarness('fresh context (brain refresh)')" in src, "")
    check("the nightly upkeep uses the instructions in brain/upkeep.md", "'upkeep.md'" in src and os.path.exists(os.path.join(ROOT, "app", "core", "memory", "record", "upkeep.md")), "")
