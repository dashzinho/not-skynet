"""23 Nov 2026: "how do you make sure it doesn't get a lot of repetitive information, that it is well organised?"
The brain health check (memory/record/health.py) measures it by code; the nightly tidy is given its problems, judged on it
(undone if it left the brain messier, the journal kept), and once a week tidies the whole brain; a new note that looks
like an existing one is reported as it is written. The edge cases tried here: related-but-different notes, a summary in
the profile with the detail in a note, the journal and the archive repeating notes, files a skill reads, the name
coincidence "...under 300 (Oslo)", a profile longer than the tidy keeps it."""
import json, os, subprocess, sys, tempfile, textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

VACUUM = """---
sources: [r-20261122-000101]
updated: 2026-11-22
---
# Budget robot vacuums under 300 (Oslo)
The Roborock Q7 TF+ has the strongest suction in the budget range and maps the flat with lidar.
The Dreame D10s Plus empties itself into a dock, costs about CHF 289 at Galaxus and has weaker suction.
Verdict: the Roborock Q7 TF+ for hard floors and the small flat, mopping is a gimmick at this price.
"""
VACUUM_DUP = """---
sources: [r-20261122-000140]
updated: 2026-11-22
---
# Vacuums
Roborock Q7 TF+: strongest suction of the budget vacuums, lidar mapping of the flat, best pick for hard floors.
Dreame D10s Plus: self-emptying dock, CHF 289 at Galaxus, weaker suction. Mopping on these is a gimmick.
"""
HEADPHONES = """---
sources: soundguys.com
updated: 2026-11-22
---
# ANC over-ear headphones under CHF 300 (Oslo, gym and gaming)
Sony WH-1000XM6 has the best noise cancelling, Sennheiser Momentum 4 the longest battery at sixty hours.
Bose QC Ultra is the most comfortable for long sessions; for the gym a sweat-resistant pair matters more.
"""
PHONES = """---
sources: tomsguide
updated: 2026-11-22
---
# iPhone 17 Pro vs Pixel 10 Pro
The Pixel 10 Pro camera wins at night, its zoom is sharper and the Tensor chip runs the assistant features well.
The iPhone 17 Pro has the faster chip, better video, and fits the Mac and AirPods he already has.
"""
PIXEL = """---
sources: theverge
updated: 2026-11-23
---
# Pixel 10 Pro review
The Pixel 10 Pro camera wins at night and its zoom is sharper; the Tensor chip runs assistant features well.
Battery lasts a full day, charging is slow at thirty watts, and seven years of updates are promised.
"""
COPIED = """---
sources: [r-20261122-000300]
updated: 2026-11-22
---
# Cleaning the flat
The Roborock Q7 TF+ has the strongest suction in the budget range and maps the flat with lidar.
A cleaner comes every second Friday; the robot does the days between.
"""
PROFILE = """# Sam
## Home
- Lives in Oslo in a small flat with hard floors (2026-11-22).
- Bought a budget robot vacuum after comparing a few (2026-11-22).
"""
JOURNAL = """# 2026-11-22
- The Roborock Q7 TF+ has the strongest suction in the budget range and maps the flat with lidar.
"""
SKILL = """---
name: briefing
description: the morning briefing
---
Read the routine instructions in {BRAIN}/routines/ before you start.
"""
ROUTINE = "# Routine {n}\nCloud routine on the account (runs on the servers, not this PC), every weekday at seven fifteen.\nSchedule: weekdays 07:15 Europe/Zurich, model sonnet, enabled true, steps listed below in order.\n"


def write(base, rel, text):
    p = os.path.join(base, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", encoding="utf-8").write(text)
    return p


def py(home, code):
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=120,
                       env={**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1", "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")})
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-400:]


REPORT = "import sys, json; sys.path.insert(0, 'app/core/memory/record'); import health as H; r = H.report(); r['prompt'] = H.as_prompt(r); print(json.dumps(r))"


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-health-")
    B = os.path.join(home, "brain")
    write(B, "research/robot-vacuums.md", VACUUM)
    write(B, "vacuums.md", VACUUM_DUP)
    write(B, "research/anc-headphones.md", HEADPHONES)
    write(B, "research/iphone-vs-pixel.md", PHONES)
    write(B, "research/pixel-10-review.md", PIXEL)
    write(B, "home/cleaning.md", COPIED)
    write(B, "profile.md", PROFILE)
    write(B, "journal/2026-11-22.md", JOURNAL)
    write(B, "archive/old-vacuums.md", VACUUM_DUP.replace("# Vacuums", "# Vacuums (first look)"))
    write(B, "skills/briefing/SKILL.md", SKILL)
    write(B, "routines/a.md", ROUTINE.format(n=1))
    write(B, "routines/b.md", ROUTINE.format(n=2))
    write(B, "people/sam.md", "---\nsources: [r-1]\nupdated: 2026-11-20\n---\n# Sam\nWorks with him on the [[kitchen-renovation]] plan; plays padel on Thursdays.\n")
    write(B, "stub.md", "---\nsources: [r-2]\nupdated: 2026-11-20\n---\n# Stub\n")
    write(B, "nofm.md", "# A note without front matter\nIt says something useful about the bike he wants to buy next spring, the gravel one.\n")
    write(B, "long.md", "---\nsources: [r-3]\nupdated: 2026-11-20\n---\n# Long\n" + ("Every detail of the trip to Lisbon, day by day, with each place they ate. " * 120))

    r, err = py(home, REPORT)
    if r is None:
        check("the health check runs", False, err); return
    dup = [tuple(sorted(i["files"])) for i in r["issues"] if i["kind"] == "duplicate"]
    rep = [tuple(sorted(i["files"])) for i in r["issues"] if i["kind"] == "repeated"]
    kinds = {i["kind"]: [x for x in r["issues"] if x["kind"] == i["kind"]] for i in r["issues"]}
    check("two notes on one subject, in other words, are found", ("research/robot-vacuums.md", "vacuums.md") in dup, str(dup))
    check("two subjects that only share a title pattern (under CHF 300, Oslo) are not",
          not any("research/anc-headphones.md" in d for d in dup), str(dup))
    check("related notes that overlap a lot are reported (the tidy decides: merge, or link)",
          ("research/iphone-vs-pixel.md", "research/pixel-10-review.md") in dup, str(dup))
    check("the same sentence in two notes is found", ("home/cleaning.md", "research/robot-vacuums.md") in rep, str(rep))
    check("a summary in the profile with the detail in a note is the design, not a repeat",
          not any("profile.md" in d for d in rep + dup), str(rep))
    check("the journal and the archive repeating notes do not count",
          not any(f.startswith(("journal/", "archive/")) for i in r["issues"] if i["kind"] in ("duplicate", "repeated") for f in i["files"]), str(rep + dup))
    check("files a skill reads by path are left alone (their boilerplate repeats, they have no front matter)",
          not any(f.startswith("routines/") for i in r["issues"] for f in i["files"]) and "routines/a.md" in r["info"]["working_files"], str(r["info"]))
    check("a broken link, an empty note, an unsourced note and a long note are found",
          [i["files"][0] for i in kinds.get("broken", [])] == ["people/sam.md"] and [i["files"][0] for i in kinds.get("empty", [])] == ["stub.md"]
          and [i["files"][0] for i in kinds.get("unsourced", [])] == ["nofm.md"] and [i["files"][0] for i in kinds.get("long", [])] == ["long.md"], str(kinds.keys()))
    check("notes nothing links to are only information (scoring them would push junk links)",
          "unlinked" in r["info"] and not any(i["kind"] == "unlinked" for i in r["issues"]))
    check("the score is the sum of the weighted problems", r["score"] == sum(i["weight"] for i in r["issues"]) > 0, str(r["score"]))
    check("the nightly tidy gets them as a numbered list of fixes", r["prompt"].startswith("The brain health check (score") and "(1)" in r["prompt"], r["prompt"][:120])

    # linking two related notes is how he says "different subjects": not reported again
    p = os.path.join(B, "research", "pixel-10-review.md")
    open(p, "a", encoding="utf-8").write("\nCompared with the iPhone in [[iphone-vs-pixel]].\n")
    r2, err = py(home, REPORT)
    dup2 = [tuple(sorted(i["files"])) for i in (r2 or {}).get("issues", []) if i["kind"] == "duplicate"]
    check("once linked, related notes are not reported again", r2 and ("research/iphone-vs-pixel.md", "research/pixel-10-review.md") not in dup2, str(dup2) + err)

    # the profile past what the tidy keeps it under
    write(B, "profile.md", PROFILE + "\n".join(f"- A lasting fact number {i} about his routines and tastes, kept with a date (2026-11-{i % 28 + 1:02d})." for i in range(140)))
    r3, err = py(home, REPORT)
    check("a profile over 9,000 characters is reported", r3 and any(i["kind"] == "profile" for i in r3["issues"]), err)

    # the change gate: a new note that looks like an existing one is reported as it is written; an edit is not
    new = write(B, "robot-vacuum-pick.md", VACUUM_DUP.replace("# Vacuums", "# Robot vacuum pick"))
    o, err = py(home, f"""import sys, json; sys.path.insert(0, 'app/core/engine/settings'); import notskynet_paths, instancecheck as IC
p = {new!r}; t = open(p, encoding='utf-8').read()
print(json.dumps({{"new": IC.check_file(p, None), "edit": IC.check_file(p, t)}}))""")
    check("a new note like an existing one is reported when it is written",
          o and any("looks like a note you already have" in m and "robot-vacuums.md" in m for _r, m in o["new"]), str(o) + err)
    check("...as a report only, never put back", o and all(r_ == "report" for r_, _m in o["new"]), str(o))
    check("editing an existing note does not repeat it", o and not any("looks like" in m for _r, m in o["edit"]), str(o))
    # found while challenging it (23 Nov): a short note repeating part of a long one slipped through (its word overlap
    # was diluted by everything else the long note says)
    short = write(B, "vacuum-choice.md", "---\nsources: [r-9]\nupdated: 2026-11-23\n---\n# Vacuum choice\nPicked the Roborock Q7 TF+: "
                  "strongest suction in the budget range, lidar maps the flat; the Dreame D10s Plus self-empties but has weaker suction.\n")
    o, err = py(home, f"""import sys, json; sys.path.insert(0, 'app/core/memory/record'); import health as H
print(json.dumps(H.similar({short!r})))""")
    check("a short note repeating part of a long one is caught", o and any(x[0] == "research/robot-vacuums.md" for x in o), str(o) + err)

    # the nightly judgement: undo when recall or health got worse
    ix = open(os.path.join(ROOT, "app", "core", "memory", "record", "index.js"), encoding="utf-8").read()
    a, b = ix.index("  const same = (q)"), ix.index("  // a deep tidy (the whole brain")
    js = ix[a:b] + r"""
const R = (ok, failed = '') => ({ passed: ok.length, total: ok.length + failed.length, ok: [...ok], failed: [...failed].map((q) => ({ q })) }), H = (s, issues = []) => ({ score: s, issues });
console.log(JSON.stringify([
  judgeTidy(R('abcde', 'f'), R('abcde', 'f'), H(4), H(1)),       // cleaner, same recall: kept
  judgeTidy(R('abcde', 'f'), R('abcd', 'ef'), H(4), H(1)),       // cleaner but remembers less: undone
  judgeTidy(R('abcde', 'f'), R('abcdeg', 'fh'), H(4), H(4)),     // two new checks, one does not pass yet: kept
  judgeTidy(R('abcde', 'f'), R('abcde', 'f'), H(1), H(4)),       // messier: undone (after one chance to fix)
  judgeTidy(R('abcde', 'f'), R('abcde', 'f'), null, H(4)),       // the health check did not run before: not judged on it
  // (23 Dec 2026: the three below were kept, being judged by the count)
  judgeTidy(R('abcde', 'f'), R('abghi', 'cdef'), H(4), H(4)),    // three lost, three added that pass: undone
  judgeTidy(R('abcde', 'f'), R('aghi', 'bcdef'), H(4), H(4)),    // more lost than added: undone
  judgeTidy(R('abcde', 'f'), R('abcd', 'f'), H(4), H(4)),        // a check taken away with what it asked for: undone
  judgeTidy(R('abcde', 'f'), R('abcdef'), H(4), H(4)),           // one that failed is found again: kept
  newIssues(H(1, [{ kind: 'broken', detail: 'a' }]), H(4, [{ kind: 'broken', detail: 'a' }, { kind: 'duplicate', detail: 'b' }])).map((i) => i.detail),
]));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = None
    check("a tidy is kept only if recall and the brain's health are no worse",
          o == [None, "recall", None, "health", None, "recall", "recall", "recall", None, ["b"]], str(o) + r.stderr[-200:])
    check("a messier tidy gets one chance to fix what it broke, then is undone, the journal kept",
          "const fix = await silently(" in ix and "history.revertSince(base, why, ['journal'])" in ix)
    check("a tidy that runs over is still judged (it is stopped first)", "judging what it changed" in ix and "J.harness.interrupt()" in ix)
    check("once a week the tidy is a deep one (the whole brain), once there is something to organise",
          "upkeep-deep.md" in ix and "hb.info.notes < 3" in ix and os.path.exists(os.path.join(ROOT, "app", "core", "memory", "record", "upkeep-deep.md")))
    check("the health over time is logged, and three undone tidies in a row are reported", "health.jsonl" in ix and "last three tidies were all undone" in ix)
    up = open(os.path.join(ROOT, "app", "core", "memory", "record", "upkeep.md"), encoding="utf-8").read()
    check("the tidy's instructions carry the list and the weekly part before its last line",
          "{HEALTH}" in up and up.index("{DEEP}") < up.index("Reply with the single word"))

    # undoing keeps the journal: on a real repository
    g = tempfile.mkdtemp(prefix="assistant-hist-")
    gb = os.path.join(g, "brain")
    write(gb, "notes/a.md", "before\n")
    js = r"""const fs = require('fs'), path = require('path');
const H = require('./app/core/memory/record/history.js'), B = H.DIR;
(async () => {
  await H.ensure(); const base = await H.head();
  fs.writeFileSync(path.join(B, 'notes', 'a.md'), 'after the tidy\n');
  fs.mkdirSync(path.join(B, 'journal'), { recursive: true }); fs.writeFileSync(path.join(B, 'journal', '2026-11-22.md'), 'the day\n');
  await H.commit('tidy'); fs.writeFileSync(path.join(B, 'notes', 'b.md'), 'fix pass\n'); await H.commit('fix');
  const ok = await H.revertSince(base, 'test');
  const ok2 = await H.revertSince(await H.head(), 'nothing since');
  console.log(JSON.stringify({ ok, ok2, a: fs.readFileSync(path.join(B, 'notes', 'a.md'), 'utf8'), b: fs.existsSync(path.join(B, 'notes', 'b.md')),
    j: fs.existsSync(path.join(B, 'journal', '2026-11-22.md')) && fs.readFileSync(path.join(B, 'journal', '2026-11-22.md'), 'utf8'), log: await H.log(5) }));
})();"""
    js = js.replace("await H.revertSince(base, 'test')", "await H.revertSince(base, 'test', ['journal'])")
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60,
                       env={**os.environ, "NOTSKYNET_HOME": g})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = None
    check("undoing a tidy restores the notes and keeps the day's journal page",
          o and o["ok"] and o["a"].strip() == "before" and o["b"] is False and o["j"] == "the day\n", str(o) + r.stderr[-300:])
    check("...in one commit that says what was undone, and nothing to undo is fine", o and o["ok2"] and "Undo " in o["log"].splitlines()[0], str(o and o["log"]))
