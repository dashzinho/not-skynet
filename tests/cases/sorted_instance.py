"""6 Dec 2026: "the .notskynet looks a bit messy still". Seventy files lay side by side in state/ and thirty in the
brain. The instance is sorted: the brain's top level is who he is and how he works; what he keeps track of is
brain/tracking, the brain's own bookkeeping brain/upkeep, loose notes brain/notes; state/ is logs, live, marks and
sending. An instance made before that is moved once, on the first start, and what its instructions and skills say
about where a file lives is rewritten. Nothing is lost, nothing is moved twice, and the code finds every file through
the one layout map."""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-sorted-")
    put = {"brain/goals.json": "[]", "brain/reminders.json": "[1]", "brain/checks.jsonl": "{}", "brain/duties.md": "# Duties\n", "brain/selfreview-latest.md": "# Review\n",
           "brain/house.md": "---\nsources: [r-1]\nupdated: 2026-12-01\n---\n# House\n\n- A fact.\n", "brain/profile.md": "# Them\n", "brain/instructions.md": "Read {STATE}/briefing-notes.md and {BRAIN}/duties.md.\n",
           "brain/research/vacuums.md": "# Vacuums\n", "brain/skills/round/SKILL.md": "Write `{STATE}/round-last.json`, see {BRAIN}/selfreview-latest.md and {BRAIN}/skills/round/SKILL.md.\n",
           "brain/abilities/shop/ability.json": '{"prompt": "shops in {BRAIN}/carts.json"}',
           "state/actions.log": "a\n", "state/meter.jsonl": "{}\n", "state/watches.json": "[]", "state/send-known.json": "[]", "state/briefing-notes.md": "notes\n", "state/agenda.json": "{}",
           "state/muted": "", "state/endpoint.json": "{}", "state/logs/assistant.log": "x\n", "state/my-own-thing.json": "{}", "config/instance.json": '{"version": 2}', "config/settings.json": "{}",
           "state/kept-untold.json": '{"kept": []}', "state/unreachable.json": "{}", "state/health-told.json": "{}"}
    for rel, text in put.items():
        f = os.path.join(home, *rel.split("/"))
        os.makedirs(os.path.dirname(f), exist_ok=True)
        open(f, "w", encoding="utf-8").write(text)
    os.makedirs(os.path.join(home, "brain", "tracking"))
    open(os.path.join(home, "brain", "tracking", "reminders.json"), "w").write("[2]")          # (already there: never written over)
    js = """
const P = require('./app/core/engine/settings/paths'), inst = require('./app/core/engine/run/instance');
const log = []; inst.ensure(P, (m) => log.push(m));
const again = inst.tidy3(P, () => {});
console.log(JSON.stringify({ log, again, now: inst.VERSION, kept: P.data('kept-untold.json'), version: JSON.parse(require('fs').readFileSync(require('path').join(P.CONFIG, 'instance.json'), 'utf8')).version,
  goals: P.data('tracking', 'goals.json'), checks: P.CHECKS, actions: P.data('actions.log'), muted: P.data('muted'), other: P.data('my-own-thing.json') }));
"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, env=dict(os.environ, NOTSKYNET_HOME=home), encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the instance was sorted", False, (r.stderr or r.stdout)[-400:])
        return
    has = lambda rel: os.path.exists(os.path.join(home, *rel.split("/")))
    read = lambda rel: open(os.path.join(home, *rel.split("/")), encoding="utf-8").read()
    moved = ["brain/tracking/goals.json", "brain/upkeep/checks.jsonl", "brain/tracking/duties.md", "brain/upkeep/selfreview-latest.md", "brain/notes/house.md", "state/logs/actions.log",
             "state/logs/meter.jsonl", "brain/tracking/watches.json", "state/sending/send-known.json", "state/marks/briefing-notes.md", "state/marks/agenda.json"]
    gone = ["brain/goals.json", "brain/checks.jsonl", "brain/duties.md", "brain/house.md", "state/actions.log", "state/meter.jsonl", "state/watches.json", "state/agenda.json"]
    check("an older instance is sorted on its first start: what he tracks, the brain's bookkeeping, loose notes, logs, marks and what was sent each have their folder",
          all(has(m) for m in moved) and not any(has(g) for g in gone) and o["version"] == o["now"] >= 4, str([m for m in moved if not has(m)] + [g for g in gone if has(g)]) + str(o["log"]))
    check("who he is stays at the top of the brain; what the voice hooks read by path, the main log and files of his own making stay where they were",
          all(has(k) for k in ("brain/profile.md", "brain/instructions.md", "brain/research/vacuums.md", "state/muted", "state/endpoint.json", "state/logs/assistant.log", "state/my-own-thing.json")), "")
    check("a file already at the new place is never written over: the old one is left beside it", read("brain/tracking/reminders.json") == "[2]" and read("brain/reminders.json") == "[1]", "")
    check("his instructions, skills and abilities are told where things are now",
          read("brain/instructions.md") == "Read {STATE}/marks/briefing-notes.md and {BRAIN}/tracking/duties.md.\n"
          and read("brain/skills/round/SKILL.md") == "Write `{STATE}/marks/round-last.json`, see {BRAIN}/upkeep/selfreview-latest.md and {BRAIN}/skills/round/SKILL.md.\n"
          and "{BRAIN}/tracking/carts.json" in read("brain/abilities/shop/ability.json"), read("brain/instructions.md") + read("brain/skills/round/SKILL.md"))
    check("run again, nothing moves", o["again"] == [], str(o["again"]))
    # 15 Dec 2026: three marks written since that morning lay loose in state/ (what was kept untold for them is in one
    # of them): listed under state/marks now, and one that was already written is moved there, not lost
    marks = ["kept-untold.json", "unreachable.json", "health-told.json"]
    check("the marks of 15 Dec are under state/marks, and one already written loose in state/ went there with what it held",
          all(has("state/marks/" + m) and not has("state/" + m) for m in marks) and read("state/marks/kept-untold.json") == '{"kept": []}'
          and o.get("kept", "").replace("\\", "/").endswith("state/marks/kept-untold.json"), str(o.get("kept")) + str(o["log"]))
    norm = lambda p: p.replace("\\", "/")
    check("the code finds each file through the one map", norm(o["goals"]).endswith("brain/tracking/goals.json") and norm(o["checks"]).endswith("brain/upkeep/checks.jsonl")
          and norm(o["actions"]).endswith("state/logs/actions.log") and norm(o["muted"]).endswith("state/muted") and norm(o["other"]).endswith("state/my-own-thing.json"), str(o))
    py = subprocess.run([sys.executable, "-c", "import notskynet_paths as P; print(P.data('tracking', 'goals.json')); print(P.CHECKS); print(P.data('actions.log')); print(P.data('send-known.json'))"],
                        capture_output=True, text=True, env=dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings")), encoding="utf-8", timeout=60)
    lines = [norm(x) for x in py.stdout.split()]
    check("...the same from Python as from the app", len(lines) == 4 and lines[0].endswith("brain/tracking/goals.json") and lines[1].endswith("brain/upkeep/checks.jsonl")
          and lines[2].endswith("state/logs/actions.log") and lines[3].endswith("state/sending/send-known.json"), py.stdout + py.stderr[-200:])

    # no code builds the path of a moved file by hand any more
    moves = json.load(open(os.path.join(ROOT, "app", "core", "engine", "run", "moves-3.json"), encoding="utf-8")) + json.load(open(os.path.join(ROOT, "app", "core", "engine", "run", "moves-4.json"), encoding="utf-8"))
    names = sorted({m[0].split("/", 1)[1] for m in moves})
    rx = re.compile(r"(?:BRAIN|STATE)\s*,\s*['\"](" + "|".join(re.escape(n) for n in names) + r")['\"]")
    hits = []
    for top in ("app",):
        for root, dirs, files in os.walk(os.path.join(ROOT, top)):
            dirs[:] = [d for d in dirs if d not in ("node_modules", "__pycache__")]
            for f in files:
                if f.endswith((".py", ".js", ".pyw", ".ps1")):
                    try:
                        t = open(os.path.join(root, f), encoding="utf-8").read()
                    except (OSError, UnicodeDecodeError):
                        continue
                    hits += [f"{f}: {m.group(0)}" for m in rx.finditer(t)]
    check("no part of the product builds the path of a moved file by hand", not hits, str(hits[:6]))
    seed = "".join(open(os.path.join(r_, f), encoding="utf-8").read() for r_, _d, fs in os.walk(os.path.join(ROOT, "starter")) for f in fs if f.endswith(".md"))
    old = [f"{{{m[0].split('/')[0].upper()}}}/{m[0].split('/', 1)[1]}" for m in moves]
    check("a new instance's instructions and skills name the new places only", not [o_ for o_ in old if re.search(re.escape(o_) + r"(?![\w-])", seed)], str([o_ for o_ in old if o_ in seed][:5]))

    # Every file or folder the code asks for by one name, data('x.json'), has its place in layout.json; one that has
    # none falls loose into state/, which is how seventy files came to lie side by side. (15 Dec 2026: three new marks
    # did, the same day they were written.) The names below were loose before this check and stay where they are:
    # folders of state/, and files that something outside the app reads by path (the voice hooks, restart.ps1 for
    # start-reason.json). A new name goes into layout.json, not into this list.
    LOOSE = {"ask-pending.json", "backups", "cache", "clips", "created.json", "display", "endpoint.json", "hook.log", "index", "jobs", "logs", "missions", "muted", "run", "screen.json",
             "speak.pid", "start-reason.json", "submit.flag", "voice-cache", "work.json", "worknotes", "workpages"}
    layout = json.load(open(os.path.join(ROOT, "app", "core", "engine", "settings", "layout.json"), encoding="utf-8"))
    one = re.compile(r"""\bdata\(\s*(['"])([^'"]+)\1\s*\)""")
    asked = {}
    for root, dirs, files in os.walk(os.path.join(ROOT, "app")):
        dirs[:] = [d for d in dirs if d not in ("node_modules", "__pycache__")]
        for f in files:
            if f.endswith((".py", ".js", ".pyw", ".ps1")):
                try:
                    t = open(os.path.join(root, f), encoding="utf-8").read()
                except (OSError, UnicodeDecodeError):
                    continue
                for m in one.finditer(t):
                    asked.setdefault(m.group(2), f)
    nowhere = sorted(f"{n} ({f})" for n, f in asked.items() if n not in layout and n not in LOOSE)
    check("every file the code asks for by name has its place in layout.json (or is one of the few known to lie loose in state/)", len(asked) > 80 and not nowhere, str(nowhere[:8]))
    check("...and that list holds nothing that has a place, or that nothing asks for any more", not [n for n in LOOSE if n in layout or n not in asked], str([n for n in LOOSE if n in layout or n not in asked]))
