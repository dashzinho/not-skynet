"""14 Dec 2026: every step of every turn of the mind carried about 90 KB of standing instructions (61,500 tokens of
base context), 52.7 KB of them starter/brain/instructions.md, and most of that was how-to for things done a few times a
fortnight: the page kit (4 KB, though most turns write no page), the tools for goals, paperwork, the desk, missions
and the rest (used 0 to 4 times in 14 days, each already explained by its skill or its own help), and a queue rule
that mostly described what the app does by itself. Long work was routed four ways in four places.

Now: a rarely used tool is one line in the instructions (when it applies, and the tool or skill to open), its how-to
is where that line points, the page kit is a file read before the first page of a session, and long work has one
rule. This case keeps it that way: a byte budget, every pointer leads somewhere, nothing moved has vanished."""
import json, os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KIT = "docs/screen-kit.md"
# the size it came to on 14 Dec 2026 (42,886 bytes, from 52,741) plus five percent: what is added from now on is weighed against it
BUDGET = 45410              # (29 Dec 2026: 45030, and what the folders add to the paths of his tools)
# an instance's own copy is put back by app/core/engine/run/instancecheck.py when one edit takes it under 60% of what it was
# (52,741 bytes before this): the new text stays above that, so it can be written over an old copy in one go
FLOOR = 31645
SKILL_BUDGET = 215          # bytes of one skill's description: the trigger only (they averaged 350)
PROMPT_BUDGET = 58740       # a fresh instance's whole prompt (instructions, places, abilities, character, goals): about 56,200
                            # bytes on 14 Dec 2026 (66,500 before; a little more or less with the length of the home's path), plus five percent.
                            # 29 Dec 2026: 58340, and the 400 the longer name of their folder adds to its paths

JS = r"""const path = require('path');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
require(path.join(root, 'app/core/engine/run/instance.js')).ensure(P, () => {});
const J = { P, settings: {}, abilities: require(path.join(root, 'app/core/engine/plugs/abilities.js')), brain: null };
require(path.join(root, 'app/core/mind/prompt.js'))(J);
const full = J.composePrompt('x'), worker = J.composeRoutinePrompt('x', '', { wall: true, full: true });
// (16 Dec 2026: counted with the product's folder written at a usual length. It was counted as it lay, so a change made
// in a work folder with a longer name was over the budget before a word of it was written. 29 Dec 2026: and their Brain too.)
const home = path.dirname(P.BRAIN), sized = full.split(P.fwd(home)).join('C:/Users/name/not-skynet-brain').split(home).join('C:\\Users\\name\\not-skynet-brain').split(P.fwd(root)).join('C:/Users/name/Assistant').split(root).join('C:\\Users\\name\\Assistant');
console.log(JSON.stringify({ bytes: Buffer.byteLength(sized), kitInFull: full.includes('/docs/screen-kit.md'), workerScreen: /^YOUR SCREEN$/m.test(worker),
  workerKit: worker.includes('/docs/screen-kit.md'), unfilled: (worker.match(/\{(?:PRODUCT|BRAIN|DISPLAY)\}\//g) || []).length }));
"""


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8", newline="").read()
    ins = src("starter", "brain", "instructions.md")
    size = len(ins.encode("utf-8"))
    check("the instructions stay under their budget, and above what an instance's check would put back", FLOOR < size <= BUDGET, f"{size} bytes (budget {BUDGET}, floor {FLOOR})")
    check("the file keeps its line endings", "\r\n" in ins and "\n" not in ins.replace("\r\n", ""), "")

    # ---- every pointer leads somewhere ----
    tools = sorted(set(re.findall(r"\{PRODUCT\}/([\w/.-]+\.(?:py|ps1|md))", ins)))
    gone = [t for t in tools if not os.path.exists(os.path.join(ROOT, *t.split("/")))]
    check("every tool and file the instructions name is in the product", len(tools) > 30 and not gone, str(gone))
    skills = {os.path.basename(os.path.dirname(f)) for f in __import__("glob").glob(os.path.join(ROOT, "starter", "brain", "skills", "*", "SKILL.md"))}
    for f in __import__("glob").glob(os.path.join(ROOT, "app", "features", "abilities", "*", "ability.json")):
        m = json.load(open(f, encoding="utf-8"))
        if m.get("skill"):
            skills.add(m.get("skillName") or m["name"])
    named = set(re.findall(r"(?:your|the) ([a-z]+(?:-[a-z]+)+|goals) skill", ins))
    check("every skill the instructions name exists", len(named) >= 8 and named <= skills, str(sorted(named - skills)))
    # the one-line triggers: each names the tool or skill that holds the how-to, and that place holds it
    line = lambda first: next((l for l in ins.split("\r\n") if l.startswith(first)), "")
    moved = [
        ("  * voices:", "voice.py with no arguments", ("app", "features", "ears", "voice.py"), "at your own pace"),
        ("  * You have a plan of your own for them", "agenda.py (with no arguments it says how)", ("app", "core", "mind", "agenda.py"), "real time to refuse (hours, never"),
        ("  * Their goals", "your goals skill", ("starter", "brain", "skills", "goals", "SKILL.md"), "goals.py log"),
        ("  * Their paperwork", "your house-admin skill", ("starter", "brain", "skills", "house-admin", "SKILL.md"), "--every year"),
        ("  * Their desk:", "desk.py with no arguments", ("app", "core", "mind", "desk.py"), "ONE yes, to exactly those words"),
        ("  * Their week and their time.", "your week-plan skill", ("app", "features", "presence", "timeledger.py"), "offered to be taken over"),
        ("  * Three moments are prepared for you", "your my-evening skill", ("starter", "brain", "skills", "my-evening", "SKILL.md"), '"nudgesPerDay": N'),
        ("  * A job that takes more than a few steps", "mission.py with no arguments", ("app", "core", "mind", "mission.py"), "mission.py finish ID"),
        ("  * You bring things up, like a colleague.", "colleague.py settled ID", ("app", "features", "presence", "colleague.py"), "quiet for thirty days"),
        ("  * Be their assistant, not a tool that waits.", "lookouts.py help", ("app", "features", "presence", "lookouts.py"), '"repeatHours": 8'),
        ('  * "tell me when ...", "let me know if ...", "watch X":', "watch.py with no arguments", ("app", "features", "presence", "watch.py"), "process-ends NAME"),
        ("- A worker:", "workctl.py with no arguments", ("app", "core", "mind", "workctl.py"), "workctl.py again N"),
    ]
    for first, pointer, place, held in moved:
        l = line(first)
        check(f"a rarely used tool is one short line that says where the how-to is ({first.strip(' *-')[:28]})", pointer in l and 0 < len(l.encode("utf-8")) < 1100, f"{len(l)}: {l[:120]}")
        check(f"...and the how-to is there ({'/'.join(place[-2:])})", held in src(*place), held)
    env = dict(os.environ, NOTSKYNET_HOME=tempfile.mkdtemp(prefix="assistant-slim-"), PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONIOENCODING="utf-8")
    for tool in (("app", "features", "ears", "voice.py"), ("app", "core", "mind", "agenda.py"), ("app", "core", "mind", "desk.py"), ("app", "core", "mind", "mission.py"), ("app", "features", "presence", "watch.py"), ("app", "core", "mind", "workctl.py"), ("app", "features", "presence", "lookouts.py")):
        r = subprocess.run([__import__("sys").executable, os.path.join(ROOT, *tool)] + (["help"] if tool[-1] == "lookouts.py" else []), capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=60)
        check(f"{tool[-1]} says how when asked the way its line says", f"{tool[-1]} " in (r.stdout + r.stderr) and len(r.stdout + r.stderr) > 300, (r.stdout + r.stderr)[-200:])

    # ---- the page kit: read before the first page, by him, by a helper and by a worker ----
    kit = src(*KIT.split("/")) if os.path.exists(os.path.join(ROOT, *KIT.split("/"))) else ""
    check("the page kit is a file of its own and holds what left the instructions",
          all(x in kit for x in ('stat tile: <div class="stats">', 'chart: <div class="chart"', 'verdict: <div class="verdict"', 'compare: <div class="compare"', "<section data-overview data-say=", "data-sub=", 'data-stage="wide"', "Write body content only")), "")
    check("the instructions send him there before his first page of a session, and keep what matters when no page is written",
          "before your first page in a session, Read {PRODUCT}/" + KIT in ins and "Show, don't read out." in ins and "an overview with topics" in ins and "opens with the kit's verdict block" in ins
          and 'stat tile: <div class="stats">' not in ins and "<section data-overview" not in ins, "")
    check("a helper building a page is sent to the kit, not to a section of the instructions",
          "Read {PRODUCT}/" + KIT + ", build the page" in line("- Visuals that take work") and "YOUR SCREEN section of" not in ins, "")
    pr, wk = src("app", "core", "mind", "prompt.js"), src("app", "core", "mind", "workers.js")
    check("a routine and a worker are sent to it too (their instructions come without YOUR SCREEN)", "{PRODUCT}/" + KIT in pr and "'docs', 'screen-kit.md'" in wk and "Read ${kit} before you write it" in wk, "")

    # ---- long work: one rule, referred to elsewhere ----
    rule = line("- LONG WORK goes to the background")
    check("long work is routed by one rule: a helper for the browser, the screen, a login or a question; a worker for the rest",
          "goes to a background helper (the Agent tool with run_in_background: true)" in rule and "work on your own abilities and skills to a worker with --self" in rule
          and "a tool or watch that reads the web, or a --self job that stopped for it, goes to a background helper at once" in rule      # (29 Dec 2026: match alerts were asked for, given to a --self run, refused the web and left at that)
          and "a shell to a worker with --shell" in rule and "any other long look-up, research or comparison to a worker" in rule and ins.count("run_in_background") == 1, rule[:200])
    check("...and the other places refer to it instead of saying it their own way",
          ins.count("(LONG WORK, ") >= 3 and "LONG WORK" in src("starter", "brain", "skills", "self-improve", "SKILL.md") and "LONG WORK" in src("app", "core", "mind", "helpers.js") and wk.count("LONG WORK") >= 3
          and "a subagent for multi-step work" not in ins and "A job that stands on its own goes to a worker, not a helper" not in ins, "")
    check("what they say while he works is answered now, in the words the app uses",
          "answer it now, in a sentence or two, before your next step, then carry on" in ins and "answer it now, in a sentence or two, before your next step, then carry on" in src("app", "core", "mind", "requests.js") and "afterthought" not in ins, "")

    # ---- the skills are listed by their trigger only ----
    descs = {}
    for f in sorted(__import__("glob").glob(os.path.join(ROOT, "starter", "brain", "skills", "*", "SKILL.md")) + [os.path.join(ROOT, "app", "features", "abilities", "apps", "SKILL.md")]):
        m = re.search(r"(?m)^description: (.+?)\r?$", open(f, encoding="utf-8", newline="").read())
        descs[os.path.basename(os.path.dirname(f))] = m.group(1) if m else ""
    long = {k: len(v.encode("utf-8")) for k, v in descs.items() if not v or len(v.encode("utf-8")) > SKILL_BUDGET}
    check("a skill's description is its trigger, short", len(descs) >= 13 and not long, str(long))
    check("...and still says when: the names of the routines and their words",
          '"Daily round"' in descs["daily-round"] and '"Inbox watch"' in descs["inbox-watch"] and '"Message watch"' in descs["message-watch"] and "[First awakening]" in descs["first-awakening"]
          and "good morning" in descs["arrival-briefing"] and "good night" in descs["my-evening"] and "plan my week" in descs["week-plan"] and "what could go in the framework" in descs["self-improve"], "")

    # ---- the whole prompt of a fresh instance ----
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", env=dict(os.environ, NOTSKYNET_HOME=tempfile.mkdtemp(prefix="assistant-slim-")), cwd=ROOT, timeout=120)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the prompt of a fresh instance can be composed", False, (r.stdout + r.stderr)[-400:])
        return
    check("a fresh instance's whole prompt is under its budget and names the kit", o["bytes"] <= PROMPT_BUDGET and o["kitInFull"], str(o))
    check("a worker's instructions come without YOUR SCREEN, so its job says where the kit is", not o["workerScreen"] and o["workerKit"] and o["unfilled"] == 0, str(o))
