"""29 Dec 2026: the wiki tidied itself, the assistant reviewed his program at night, and the screen had nobody: its errors only
went to the log. One loop now: faults.py looks at all three, and a merged fix is judged by the wiki's and the screen's figures
too (evolve/fixguard.py). Of the wiki only numbers are told."""
import datetime as dt, json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EVOLVE = os.path.join(ROOT, "app", "core", "evolve")
FIGURES = "import json, datetime as d, notskynet_paths, faults as F; n = d.datetime.now(); print(json.dumps([F.figures(n - d.timedelta(days=3)), F.wiki(n - d.timedelta(days=3))]))"


def run(check):
    import faults as F, fixguard as G
    now = dt.datetime(2026, 12, 22, 20, 0)
    at = lambda hours: now - dt.timedelta(hours=hours)
    since = at(24)

    # ---- the screen, from the log it writes ----
    err = 'stage: error in its own script: "x is not a function" at app.js:%d'
    log = [(at(60 - i), f"stage: boats.html painted ({200 + i} ms)") for i in range(12)] + [(at(12 - i / 10), f"stage: boats.html painted ({900 + i} ms)") for i in range(12)]
    log += [(at(3), err % 12), (at(2), err % 40), (at(50), err % 7), (at(1), "display: lakes.html did not fit the stage (20% too tall)"), (at(1), "stage: lakes.html (full) not painted after 4 s, sent again")]
    log += [(at(40 - i), 'stage vitals: {"mins":%d,"rest":true,"heap":%d,"nodes":900}' % (i * 60, 60 + 5 * i)) for i in range(40)] + [(at(1), "stage: boats.html (full)")]
    s = F.screen(sorted(log), since)
    check("the screen's errors, a page that did not fit and one that was not painted are on the list, each counted", len(s) == 5 and s[0].startswith("failed 2 times") and "app.js:40" in s[0]
          and any("did not fit" in x for x in s) and any("not painted after" in x for x in s), str(s))
    check("...and that it became slow, and that its memory grows", any(x.startswith("slow: a page takes 906 ms") and "206 ms in the days before" in x for x in s) and any(x.startswith("memory grows: ") for x in s), str(s))
    calm = [(at(40 - i), 'stage vitals: {"mins":%d,"heap":%d}' % (i * 60 % 600, 60 + 5 * (i % 10))) for i in range(40)] + [(at(20 - i), "stage: boats.html painted (210 ms)") for i in range(15)]
    check("a screen that is well says nothing, nor one that was started anew before it grew", F.screen(calm, since) == [], str(F.screen(calm, since)))

    # ---- the program: what he told them again and again, and what was handed to the review (30 Dec 2026: neither was on the list) ----
    log = [(at(9 - i), f"nudge{' (to his phone)' if i % 2 else ''}: The boat leaves in {9 - i} hours.") for i in range(3)] + [(at(9 - i), f"watch: said Goal for Oslo: {i}, 0") for i in range(4)]
    log += [(at(5), "nudge: Water the plants."), (at(4), "nudge: Water the plants.")]
    heals = [{"t": at(3).timestamp(), "part": "stage", "why": "it used 42% of a core", "action": "reported for the nightly review", "repair": False},
             {"t": at(30).timestamp(), "part": "ear", "why": "old", "action": "reported for the nightly review", "repair": False},
             {"t": at(3).timestamp(), "part": "schedule", "why": "missed", "action": "said so", "repair": False}]
    log += [(at(8 - i), f"nudge: Heads up. Boat {i} in {9 - i} minutes.") for i in range(3)]      # (deadlines they set themselves)
    p = F.faults(sorted(log), heals, [], since)
    check("the same thing told them unasked three times in a day is on the list, twice is not, nor the goals of a match",
          [x for x in p if x.startswith("told")] == ["told them 3 times on 2026-12-22, unasked: The boat leaves in # hours."], str(p))
    check("...and so is a part over its budget that was reported for the review, and no other entry that is no repair",
          [x for x in p if not x.startswith("told")] == ["over its budget, reported 1 time: stage, last: it used 42% of a core"], str(p))

    # ---- the wiki, on made-up pages: numbers and never a word of it ----
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        put = lambda rel, text: (os.makedirs(os.path.dirname(os.path.join(home, rel)), exist_ok=True), open(os.path.join(home, rel), "w", encoding="utf-8").write(text))
        day = dt.datetime.now() - dt.timedelta(hours=20)
        put("wiki/me/profile.md", "---\ntype: me\nsummary: Mika\nupdated: 2026-05-02\n---\n# Mika\n\nMika keeps a green canoe at the harbour.\n")
        put("wiki/checks.jsonl", "".join(json.dumps({"q": f"where is the canoe {i}", "expect": "harbour" if i < 6 else "purple zeppelin"}) + "\n" for i in range(12)))
        put("self/settings/settings.json", json.dumps({"brain": {"home": os.path.join(home, "wiki")}}))
        put("learning/nights.jsonl", "".join(json.dumps({"at": day.timestamp() - i * 3600, "read": 4, "aside": 1, "lost": i}) + "\n" for i in range(3)) + json.dumps({"at": 5, "read": 9, "aside": 9, "lost": 9}) + "\n")
        put("learning/feed.json", json.dumps({"some-ai": {"trouble": "ValueError: Mika keeps a green canoe"}}))
        put("learning/night.json", json.dumps({"after": 1, "began": day.timestamp() - 3 * 86400, "why": "Unavailable: Mika keeps a green canoe\nand more of it"}))
        put("state/logs/assistant.log", f"{day:%H:%M:%S} --- day {day:%Y-%m-%d}\n" + f"{day:%H:%M:%S} stage: boats.html (full)\n{day:%H:%M:%S} stage: boats.html painted (300 ms)\n" * 10 + f"{day:%H:%M:%S} {err % 3}\n")
        env = {k: v for k, v in os.environ.items() if k not in ("BRAIN_HOME", "BRAIN_SETTINGS")}
        env |= {"NOTSKYNET_HOME": home, "NOTSKYNET_ROOT": ROOT, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings"), "PYTHONUTF8": "1"}
        go = lambda *a: subprocess.run([sys.executable, *a], capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
        r = go("-c", FIGURES)
        try:
            figures, wiki = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            figures, wiki = {}, []
        check("the wiki's and the screen's figures are measured, each with how much it was counted on",
              figures == {"pages shown": 10, "screen errors /100 pages": 10.0, "screen misfits /100 pages": 0.0, "pages painted": 10, "screen ms": 300.0,
                          "conversations": 15, "wiki set aside %": 20.0, "questions": 12, "wiki unanswered %": 50.0}, str(figures) + r.stderr[-600:])
        check("what went wrong in the wiki is told in numbers", "3 memory questions lost their answer in a reading" in wiki and "3 conversations were set aside, not understood" in wiki
              and "6 of 12 memory questions are not answered" in wiki and any(w.startswith("some-ai: its record cannot be read") for w in wiki), str(wiki))
        said = go(os.path.join(EVOLVE, "faults.py"))
        check("one command lists all three, each line with its part", {x.split(":")[0] for x in said.stdout.splitlines()} == {"- wiki", "- screen"}, said.stdout + said.stderr[-300:])
        # (the reason of a reading that hangs shows only while the brain's program runs: held here as it holds it)
        held = go("-c", "import notskynet_paths, faults as F, datetime as d; F.its_program()\nfrom brain import health; health.running = lambda: True\nprint('\\n'.join(F.wiki(d.datetime.now() - d.timedelta(days=1))))").stdout
        check("...and no word of a page or a question", "could not all be read since" in held and not re.search("canoe|zeppelin|harbour|and more", said.stdout + held, re.I), said.stdout + held)

    # ---- what a merged fix is judged by ----
    base = {"pages shown": 100, "screen errors /100 pages": 0.0, "pages painted": 100, "screen ms": 300.0, "questions": 60, "wiki unanswered %": 5.0}
    check("a screen that got slower or breaks, and a wiki that answers less, are worse, also when he was hardly spoken to",
          [x.split(" ->")[0] for x in G.worse(base, {**base, "screen errors /100 pages": 9.0, "screen ms": 900.0, "wiki unanswered %": 20.0})]
          == ["screen errors /100 pages 0", "screen ms 300", "wiki unanswered % 5"], "")
    check("...not on a handful of pages, nor against a merge from before these were measured", G.worse(base, {**base, "pages shown": 6, "screen errors /100 pages": 50.0}) == []
          and G.worse({"requests": 90}, {**base, "requests": 90, "screen ms": 900.0, "wiki unanswered %": 40.0}) == [], "")
    was, G.touched, git = G.touched, lambda a, b: ["app/features/screen/os/web/app.js"], G.git
    G.git = lambda *a, **k: ""
    try:
        can = G.cause({"before": "a", "after": "b"}, ["screen ms 300 -> 900", "wiki unanswered % 5 -> 20", "wake miss % 5 -> 30"], "b")
    finally:
        G.touched, G.git = was, git
    check("a change to the screen is blamed for the screen, not for the wiki or his ears", can == (["screen ms 300 -> 900"], []), str(can))

    # ---- the steps, in one order ----
    sk = open(os.path.join(ROOT, "starter", "brain", "skills", "self-improve", "SKILL.md"), encoding="utf-8").read()
    steps = [sk.find(x) for x in ("## 1. Look", "## 2. One list", "## 3. Fix in a copy", "## 4. Test", "## 5. Their yes", "## 6. Watch")]
    check("the review has one order for the program, the wiki and the screen, and weighs less than it did", -1 not in steps and steps == sorted(steps) and len(sk) < 17800, f"{steps} {len(sk)}")
    check("...it never writes a page, and how things look is only ever proposed", "never touch a page" in sk and "is taste: never changed on your own, only proposed" in sk, "")
