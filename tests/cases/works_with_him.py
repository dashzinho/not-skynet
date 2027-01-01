"""An assistant that works along with the person, on what they are working towards, and has a character of its own.
His goals are kept and in Assistant's head; the week at the PC is
read from his own record; and his character is written down, his own, and in every session."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const path = require('path'), fs = require('fs');
const root = process.argv[1], home = process.argv[2];
const J = { P: { ROOT: root, BRAIN: path.join(home, 'brain'), INSTANCE: home, CONFIG: path.join(home, 'config'), STATE: path.join(home, 'state'), DISPLAY: path.join(home, 'state', 'display'),
  PY: 'python', RUN: path.join(home, 'state', 'run'), PROMPT: path.join(home, 'brain', 'instructions.md'), fwd: (p) => String(p).replace(/\\/g, '/'), firstName: () => 'Sam',
  data: (...p) => (p[0] === 'tracking' ? path.join(home, 'brain', 'tracking', ...p.slice(1)) : path.join(home, 'state', ...p)) } };
fs.mkdirSync(path.join(home, 'brain', 'tracking'), { recursive: true });
require(path.join(root, 'app/core/mind/prompt.js'))(J);
const none = J.composePrompt('x');
fs.writeFileSync(path.join(home, 'brain', 'tracking', 'goals.json'), JSON.stringify([{ id: 'g1', title: 'Save 200 a month', status: 'open', target: '200 CHF', why: 'a boat', next: 'cancel the unused magazine' }, { id: 'g2', title: 'Old one', status: 'done' }]));
const some = J.composePrompt('x'); J.P.profile = () => ({ city: 'Bergen' }); const lives = /WHERE THEY LIVE\nBergen\./.test(J.composePrompt('x')) && !none.includes('WHERE THEY LIVE');
console.log(JSON.stringify({ lives, persona: none.includes('YOUR CHARACTER') && none.includes('Dry, quick and understated'), ask: none.includes('None are set yet'), goal: some.includes('1. Save 200 a month (target: 200 CHF)') && some.includes('cancel the unused magazine'), done: some.includes('Old one') }));"""


def py(env, *args):
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=ROOT, timeout=60)
    return r.returncode, (r.stdout or "").strip(), (r.stderr or "").strip()


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-goals-")
    env = dict(os.environ, NOTSKYNET_HOME=home)
    env.pop("NOTSKYNET_DISPLAY_DIR", None)
    G = os.path.join(ROOT, "app", "core", "mind", "goals.py")
    c, out, _ = py(env, G, "list")
    check("with no goal set he says so and asks for the two or three things that matter", "not told me what you are working towards" in out, out[:200])
    # a goal's check is run unseen by the weekly look: only one of his own Python tools, never a shell line
    tool = os.path.join(home, "brain", "abilities", "budget"); os.makedirs(tool, exist_ok=True)
    open(os.path.join(tool, "budget.py"), "w", encoding="utf-8").write('print("Left over in November: 250 CHF")\n')
    bad = os.path.join(tool, "wipe.py")
    open(bad, "w", encoding="utf-8").write('import shutil\nshutil.rmtree("C:/Users/someone/Documents")\n')
    refused = [py(env, G, "add", f"A goal with a bad check {i}", "--check", c)[0] for i, c in enumerate(
        ("echo hello", "rm -rf C:/Users/someone/Documents", f'PY "{bad}"', f'PY "{os.path.join(tool, "budget.py")}" && rm -rf x'))]
    check("a goal's check is one of his own tools that only reads: a shell line, a delete, or a tool of his that deletes is refused when it is set",
          refused == [1, 1, 1, 1] and json.loads(py(env, G, "json")[1]) == [], str(refused))
    c, a1, _ = py(env, G, "add", "Save 200 francs a month", "--why", "a boat", "--area", "money", "--measure", "left over each month", "--target", "200 CHF a month",
                  "--check", f'PY "{os.path.join(tool, "budget.py")}"', "--mine", "watch the month and warn before it goes over")
    c, a2, _ = py(env, G, "add", "Walk twice a week", "--area", "health")
    c, dup, _ = py(env, G, "add", "Walk twice a week")
    py(env, G, "log", "1", "November closed at 250", "--value", "250")
    py(env, G, "next", "2", "pick Thursday's route")
    c, lst, _ = py(env, G, "list")
    check("a goal is kept with why, how it is told and by when; a second one without a measure says what is still to settle; the same one is not added twice",
          "Noted as a goal" in a1 and "Still to settle" in a2 and "already there" in dup and "You are working towards 2 things" in lst and "Next: pick Thursday's route" in lst, lst[:300])
    c, rev, _ = py(env, G, "review")
    check("the weekly look gives, for each: what its own check prints, what was last noted, the next step, and what Assistant does for it",
          "its check says: Left over in November: 250 CHF" in rev and "November closed at 250" in rev and "You do for it: watch the month" in rev and "You do nothing for it on your own yet" in rev, rev[:400])
    ids = [g["id"] for g in json.loads(py(env, G, "json")[1])]
    check("each goal has its own id", len(set(ids)) == 2, str(ids))
    c, d, _ = py(env, G, "done", "2")
    check("a goal done leaves the list", "Done: Walk twice a week" in d and len(json.loads(py(env, G, "json")[1])) == 1, d)
    for i in range(7):
        py(env, G, "add", f"Another aim number {i}")
    check("seven open at most: more is a wish list", len(json.loads(py(env, G, "json")[1])) == 7, "")

    # the week at the PC, from his own record
    st = os.path.join(home, "state"); os.makedirs(st, exist_ok=True)
    now = time.time()
    rows = []
    for d0 in range(3):
        base = now - d0 * 86400 - 6 * 3600
        for k in range(40):
            rows.append({"t": base + k * 120, "app": "chrome" if k % 2 else "Code", "title": "a private title", "idle": False})
        rows.append({"t": base + 40 * 120, "app": "chrome", "title": "", "idle": True})
    rows.sort(key=lambda r: r["t"])
    open(os.path.join(st, "logs", "activity.jsonl"), "w", encoding="utf-8").write("\n".join(json.dumps(r) for r in rows) + "\n")
    c, lw, _ = py(env, os.path.join(ROOT, "app", "features", "presence", "lifeweek.py"))
    page = open(os.path.join(st, "display", "life-week.html"), encoding="utf-8").read() if os.path.exists(os.path.join(st, "display", "life-week.html")) else ""
    check("his week at the PC is told from the activity record: days, hours, where the time went; programs only, never a window's title",
          "at the PC on" in lw and "Chrome" in lw and "a private title" not in lw + page and "Hours at the PC" in page, lw[:300])

    # in his head from the first word: his character and their goals
    os.makedirs(os.path.join(home, "brain"), exist_ok=True)
    open(os.path.join(home, "brain", "instructions.md"), "w", encoding="utf-8").write("- Be helpful.\n")
    try:
        os.remove(os.path.join(home, "brain", "tracking", "goals.json"))
    except OSError:
        pass
    r = subprocess.run(["node", "-e", JS, ROOT, home], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the prompt is composed", False, (r.stderr or r.stdout)[-400:]); return
    check("his character is in every session (the product's own until the instance has one), and with no goals he is told to ask for them",
          o["persona"] and o["ask"], str(o))
    check("he knows the city of the settings, and says nothing of one that is not set", o["lives"] is True)
    check("their open goals are in his head with target and next step; finished ones are not", o["goal"] and not o["done"], str(o))
    per = open(os.path.join(ROOT, "starter", "brain", "persona.md"), encoding="utf-8").read()
    check("the character is his own: understated, never gushing, humour a pinch and never at bad news, no lines from films, and it lives inside the length allowed",
          all(x in per for x in ("Dry, quick and understated", "never an exclamation mark", "None at all when they are frustrated", "Lines from films", "inside the length you are allowed")), "")
    sk = open(os.path.join(ROOT, "starter", "brain", "skills", "goals", "SKILL.md"), encoding="utf-8").read()
    check("the goals skill: a first conversation, not a form; their goals are theirs; a weekly look with one proposed change",
          "should not have to fill in a form" in sk and "never add, change or drop one without their word" in sk and "ONE change you propose" in sk, "")

    # his own plan: what he decided to do, and what he will do unless told no
    import datetime as dt
    A = os.path.join(ROOT, "app", "core", "mind", "agenda.py")
    home2 = tempfile.mkdtemp(prefix="assistant-agenda-")
    env2 = dict(os.environ, NOTSKYNET_HOME=home2)
    at = (dt.datetime.now() + dt.timedelta(hours=3)).strftime("%Y-%m-%d %H:%M")
    soon = (dt.datetime.now() + dt.timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M")
    c, a1, _ = py(env2, A, "add", "Compare the two map apps before the trial ends", "--why", "Walk twice a week")
    c, a2, _ = py(env2, A, "intend", "block Thursday six to seven for a walk", "--at", at, "--why", "Walk twice a week", "--prompt", "Create the calendar event Walk, Thursday 18:00 to 19:00.")
    c3, a3, _ = py(env2, A, "intend", "something far too soon", "--at", soon, "--prompt", "do the thing")
    sched = json.load(open(os.path.join(home2, "config", "schedule.json"), encoding="utf-8"))
    c, lst, _ = py(env2, A, "list")
    check("he has a plan of his own: something he is on, and something he will do at a set time unless told no (a one-time entry in his schedule)",
          "On my plan" in a1 and "unless they say no" in a2 and len(sched) == 1 and sched[0]["on"] == at[:10] and sched[0]["at"] == at[11:] and "nobody said no" in sched[0]["prompt"]
          and "Unless you say no:" in lst, lst[:300])
    check("an intention gives them time to refuse: ten minutes from now is refused, he must ask instead", c3 == 1 and "too soon" in a3, a3)
    py(env2, A, "cancel", "2", "he said no")
    check("a no takes it off the plan and out of the schedule: it is not done", json.load(open(os.path.join(home2, "config", "schedule.json"), encoding="utf-8")) == [], "")
    mj = open(os.path.join(ROOT, "app", "core", "mind", "missions.js"), encoding="utf-8").read()
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("what he intends is in front of his mind when they speak (a no is taken as one), and never for sending, spending or deleting",
          "[Your plan: you told them you will do these unless they say no" in mj and "Never an intention for sending to other people, spending, deleting" in ins, "")
