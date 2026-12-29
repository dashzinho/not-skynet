"""14 Dec 2026, from a week of use: of the 18 "notes" a session was told it keeps, 6 were the product's own
bookkeeping (his character, the cloud routines, what he tracks, the upkeep's files), and the nightly self-review's
file came first, being the newest. The journal carried was three days of up to 2,500 characters each, though the
recap and recall already give continuity; and a profile longer than its 9,000 characters was cut without a word.
Now the list is of notes only (the other files stay where they are, found and read as before), the journal is the
last two days, 1,200 characters each, and a cut profile is logged once per start, by size only.
23 Dec 2026: the profile had been over those 9,000 characters on 21 starts since then, and what was cut was its end, the
newest standing rules. 9,000 is what the tidy keeps it under; a session carries up to 14,000, and past that it is cut
between two lines and the session is told where the rest is."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable


def run(check):
    with tempfile.TemporaryDirectory() as d:
        b = os.path.join(d, "brain")
        w = lambda rel, text: (os.makedirs(os.path.dirname(os.path.join(b, rel)), exist_ok=True), open(os.path.join(b, rel), "w", encoding="utf-8").write(text))
        w("research/vacuums.md", "# Robot vacuums\n\n- Q7: enough suction for the flat.\n")
        w("people/sam.md", "# Sam\n\n- The plumber: fixed the boiler in March.\n")
        w("persona.md", "# Character\n\n- Dry, brief, kind: the zebra way.\n")
        w("upkeep/selfreview-latest.md", "# Self-review\n\n- Zebra crossing: answers were slow on Tuesday.\n")
        w("upkeep/routines.md", "# Routines\n\n- Zebra feeding at seven every morning.\n")
        w("tracking/duties.md", "# Duties\n\n- Zebra: water the plants on Fridays.\n")
        w("cloud-routines/morning.md", "# Morning routine\n\n- Zebra: read the mail at eight.\n")
        w("selfreview-latest.md", "# Self-review (old place)\n\n- Zebra: nothing to report.\n")
        w("profile.md", "# Him\n\n" + "- Likes the long way round, by the river. \n" * 360 + "- THE-END-OF-IT\n")          # over the cap (15,000)
        for ago, mark in ((3, "OLDEST"), (1, "MIDDLE"), (0, "NEWEST")):
            w("journal/" + time.strftime("%Y-%m-%d", time.localtime(time.time() - ago * 86400)) + ".md", f"## 09:00\n- {mark}-START\n" + "- filler line of the day\n" * 120 + f"- {mark}-END\n")
        env = dict(os.environ, NOTSKYNET_HOME=d, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        js = r"""
const logs = []; const J = { P: require('./app/core/engine/settings/paths'), log: (l) => logs.push(String(l)), settings: {}, on: () => {}, s: {}, emit: () => {} };
require('./app/core/memory/record')(J);
const fs = require('fs'), path = require('path');
const p = J.brain.promptBlock(); J.brain.promptBlock();
fs.writeFileSync(J.P.PROFILE + '.long', fs.readFileSync(J.P.PROFILE)); fs.writeFileSync(J.P.PROFILE, '# Him\n\n' + '- Likes the long way round, by the river. \n'.repeat(245) + '- THE-END-OF-IT\n');
const kept = J.brain.promptBlock(), keptLen = fs.readFileSync(J.P.PROFILE, 'utf8').length; fs.renameSync(J.P.PROFILE + '.long', J.P.PROFILE);
const list = p.slice(p.indexOf('\nYour notes ('));
const day = (m) => { const a = p.indexOf(m + '-START'), z = p.indexOf(m + '-END'); return { end: z >= 0, start: a >= 0 }; };
const jr = p.slice(p.indexOf('\nYour journal'), p.indexOf('\nYour notes ('));
console.log(JSON.stringify({ list, count: (list.match(/^Your notes \((\d+)/m) || [])[1], lines: list.split('\n').filter((l) => l.startsWith('- ')).length,
  days: (jr.match(/^### \d{4}-\d\d-\d\d$/gm) || []).length, oldest: day('OLDEST'), middle: day('MIDDLE'), newest: day('NEWEST'), jr: jr.length,
  index: fs.readFileSync(path.join(J.P.BRAIN, 'index.md'), 'utf8'), profileEnd: p.includes('THE-END-OF-IT'), profileLen: fs.readFileSync(J.P.PROFILE, 'utf8').trim().length,
  keptLen, keptEnd: kept.includes('THE-END-OF-IT') && !/not here/.test(kept), carried: p.slice(p.indexOf('# Him'), p.indexOf('\n[')).split('\n'), rest: (p.match(/^\[.*profile\.md.*\]$/m) || [''])[0],
  logs: logs.filter((l) => /profile/i.test(l)) }));
process.exit(0);
"""
        r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("brain prompt ran", False, (r.stderr or r.stdout)[-300:]); return
        ls = o["list"]
        check("a session is told which notes he keeps", "research/vacuums.md |" in ls and "people/sam.md |" in ls, ls[:300])
        check("...and not the bookkeeping: his character, the upkeep's files, what he tracks, the cloud routines",
              not any(x in ls for x in ("persona.md", "upkeep/", "tracking/", "cloud-routines/", "selfreview-latest.md")), ls[:600])
        check("...the count it is given is of the notes listed", o["count"] == "2" and o["lines"] == 2, f"{o['count']} / {o['lines']}")
        out = subprocess.run([PY, os.path.join(ROOT, "app", "core", "memory", "record", "recall.py"), "zebra", "--k", "9"], capture_output=True, text=True, env=env, encoding="utf-8").stdout
        check("the bookkeeping is still found by recall, and still in the brain's own index file",
              all(x in out for x in ("persona.md", "upkeep/routines.md", "tracking/duties.md", "cloud-routines/morning.md")) and "[[cloud-routines/morning]]" in o["index"] and "[[persona]]" in o["index"], out[:300])
        check("the journal carried is the last two days", o["days"] == 2 and o["newest"]["end"] and o["middle"]["end"] and not o["oldest"]["end"], str(o["days"]))
        check("...the end of each, 1,200 characters at most", not o["newest"]["start"] and not o["middle"]["start"] and o["jr"] < 2 * 1200 + 200, str(o["jr"]))
        check("a profile somewhat over what the tidy keeps it under is carried whole", 10000 < o["keptLen"] < 11000 and o["keptEnd"], str(o["keptLen"]))
        check("a profile over the cap is cut at the cap, between two lines", not o["profileEnd"] and all(l.strip() in ("# Him", "", "- Likes the long way round, by the river.") for l in o["carried"])
              and 13900 < len("\n".join(o["carried"])) <= 14000, o["carried"][-1])
        check("...and the session is told how much is missing and where it is", str(o["profileLen"] - len("\n".join(o["carried"]))) in o["rest"], o["rest"])
        check("...and that is logged, once per start, with the sizes and nothing of what it says",
              len(o["logs"]) == 1 and str(o["profileLen"]) in o["logs"][0] and "14000" in o["logs"][0] and "river" not in o["logs"][0], str(o["logs"]))
