"""16 Dec 2026: three more things, asked for after his first evening with the pilot.

  - a routine with a name (tasks/routines.py there): "save that as a routine called tidy up" keeps what was just done
    for him, "add that to the tidy up routine" puts the next thing after it, "run tidy up" does them in order. Each
    step is his own request, done the one way everything is done: from memory where the window is as it was, by the
    planner where it is not, judged by the guard, a yes asked each time one is needed;
  - what stands in an open menu is on top of the window, is listed first and says so (brain/prompt.py there): a thing
    of the same name behind it may be covered;
  - ten turns for a task where there were six (there: six to ten, after tasks ran out of turns)."""
import importlib.util, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB", "NOTSKYNET_STATE", "NOTSKYNET_CONFIG")

MINE = r"""
const out = {};
const ON = { pilotPlans: true };
const BOLD = 'press #4 "Bold"\ndone "Bold is on."', FIND = 'fill #2 "Search" = "green tea"\ndone "Typed it."';
// (between two steps of a routine the pilot is idle for a moment: quiet means idle for a fifth of a second)
const quiet = async (c) => { for (let still = 0, t = Date.now(); still < 10 && Date.now() - t < 9000;) { await sleep(20); still = c.J.pilot.active() ? 0 : still + 1; } };
const one = async (o, text, also) => { const c = world({ settings: ON, ...o }); c.ask(text); await quiet(c); if (also) { c.J.s.lastSubmit = 0; c.ask(also); await quiet(c); } return { ran: c.ran.map((a) => a[1]), prompts: c.prompts.length, said: c.said.slice(), sent: c.sent.slice(), fits: c.J.pilot.fits(also || text, ''), logs: c.logs.filter((l) => /pilot/.test(l)) }; };
(async () => {
  out.turns = require(path.join(root, 'app/core/mind/pilot.js')).MAX_TURNS;
  // (the instant "run X" opens an app of that name; which apps there are is read in the background when first asked,
  // and until it is known a short name is taken for one. In the app that is long known by the time he speaks.)
  { const L = require(path.join(root, 'app/core/engine/run/local.js')); await until(() => !L.localIntent('run tidy up'), 12000); }
  // nothing done yet: nothing to save
  out.empty = await one({}, 'save that as a routine called tidy up');
  // done, then saved under a name
  out.save = await one({ answers: [BOLD] }, 'press the Bold button', 'Save that as a routine called Tidy Up.');
  out.saved = (() => { try { return fs.readFileSync(P.data('pilot-routines.json'), 'utf8'); } catch { return ''; } })();
  // run: from memory at once (saving it is his word that it was right), no planner
  out.run = await one({ answers: [] }, 'run tidy up');
  out.run2 = await one({ answers: [] }, 'Run the tidy up routine.');
  // a second step added, and both done in order
  out.add = await one({ answers: [FIND] }, 'put green tea in the search box', 'add that to the tidy up routine');
  out.both = await one({ answers: [] }, 'run tidy up');
  // the window is not as it was: the planner does that step from his own words, and the routine goes on
  out.changed = await one({ answers: ['press #4 "Fat"\ndone "Fat is on."'], lists: [WIN('Untitled', 'menu "File" closed', 'edit "Search"', 'button "Send"', 'button "Fat"')] }, 'run tidy up');
  // a step that cannot be done ends it there
  out.stuck = await one({ answers: ['defer "no such thing"', 'defer "no such thing"'], lists: [WIN('Other', 'button "Nothing"'), WIN('Other', 'button "Nothing"')] }, 'run tidy up');
  // names: which there are, one that is not known, one forgotten
  out.list = await one({}, 'what routines do you have');
  out.unknown = await one({}, 'run the dishwasher');
  out.forget = await one({}, 'forget the tidy up routine');
  out.gone = await one({}, 'run tidy up');
  // what waits for a yes waits for it in a routine too
  let said = false;                                                // (their yes, as the guard finds it in the record)
  const held = (cmd) => (/Send/.test(cmd) && !said ? { ok: false, ask: true, what: 'press "Send" in a window' } : { ok: true });
  const say = (c, yes) => { said = yes; c.J.pilot.answer(yes); };
  { let c = world({ settings: ON, judge: held, answers: ['press #3 "Send"\ndone "Sent."'] }); c.ask('press the Send button'); await until(() => c.J.pilot.waiting(), 4000); say(c, true); await c.over(); await sleep(30); c.J.s.lastSubmit = 0; c.ask('save that as a routine called post it'); await sleep(60);
    said = false; c = world({ settings: ON, judge: held, answers: [] }); c.ask('run post it'); await until(() => c.J.pilot.waiting(), 4000); out.yes = { asked: c.J.pilot.waiting(), ranBefore: c.ran.length }; say(c, false); await c.over(); out.yes.ran = c.ran.length; }
  out.file = (() => { try { return fs.readFileSync(P.data('pilot-routines.json'), 'utf8'); } catch { return ''; } })();
  // off: these words are an ordinary request
  { const c = world({ settings: { screenPilot: 'main' } }); out.off = c.J.pilot.fits('run tidy up', ''); }
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""

TREE = r"""
import json, sys
sys.path.insert(0, sys.argv[1] + '/app/features/abilities/pc')
import elements as E
B = lambda t, name, kids=(), **k: {"type": t, "name": name, "enabled": True, "rect": k.pop("rect", (10, 10, 60, 30)), "kids": list(kids), **k}
root = B(50032, "Mail", [
    B(50021, "toolbar", [B(50000, "Archive", rect=(10, 10, 60, 30)), B(50000, "Reply", rect=(70, 10, 120, 30))]),
    B(50009, "Context", [B(50011, "Archive", rect=(200, 300, 300, 320)), B(50011, "Delete", rect=(200, 320, 300, 340))]),
    B(50010, "Menu bar", [B(50011, "File", rect=(0, 0, 40, 10))]),
])
items, cut = E.collect(root, lambda n, expired: n["kids"])
shown, left = E.listing(items)
lines = [E.line(i + 1, it) for i, it in enumerate(shown)]
got, hit = E.find(items, "Archive")
print(json.dumps({"lines": lines, "find": [got, hit.get("kind") if got == "one" else len(hit)], "bar": [it.get("top") for it in items if it["name"] == "File"]}))
"""


def run(check):
    r = subprocess.run([sys.executable, "-c", TREE, ROOT], capture_output=True, text=True, timeout=60)
    try:
        t = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception as e:
        t = None; check("the tree is read", False, (str(e) + r.stdout + r.stderr)[-600:])
    if t:
        check("what is in an open menu is listed first, and says so", t["lines"][:2] == ['1 menu "Archive" in open menu', '2 menu "Delete" in open menu'], str(t["lines"]))
        check("what is behind it says nothing of the kind", any(l.endswith('button "Archive"') for l in t["lines"][2:]) and not any("in open menu" in l for l in t["lines"][2:]), str(t["lines"]))
        check("of two of a name, the one in the open menu is the one meant", t["find"] == ["one", "menu"], str(t["find"]))
        check("a menu bar is no open menu", t["bar"] == [False], str(t["bar"]))
    js = "const p=require('./app/core/mind/pilot.js');const t=p.readTable('Mail - Inbox\\n1 menu \"Archive\" in open menu\\n2 button \"Archive\"\\n3 check \"News\" checked in open menu = \"x\"');console.log(JSON.stringify({rows:[...t.rows.values()],sys:/in open menu/.test(p.SYSTEM),press:p.parse('press #1 \"Archive\"',t)}))"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, timeout=60)
    try:
        p = json.loads(r.stdout.strip().splitlines()[-1])
        check("the pilot reads such a line", [x["state"] for x in p["rows"]] == ["in open menu", "", "checked in open menu"] and p["rows"][2].get("value") == "x", str(p["rows"]))
        check("and its planner is told what it means", p["sys"], "")
        check("the one on top is pressed by its name, though another bears it behind the menu", p["press"].get("name") == "Archive" and not p["press"].get("nth") and not p["press"].get("rejected"), str(p["press"]))
    except Exception as e:
        check("the pilot reads such a line", False, (str(e) + r.stdout + r.stderr)[-600:])

    spec = importlib.util.spec_from_file_location("pilot_turns_world", os.path.join(HERE, "pilot_turns.py"))
    pt = importlib.util.module_from_spec(spec); spec.loader.exec_module(pt)
    head = pt.JS.split("const out = {}, pick =")[0]
    home = tempfile.mkdtemp(prefix="assistant-routines-")
    env = {**{k: v for k, v in os.environ.items() if k not in MARKS}, "NOTSKYNET_HOME": home}
    r = subprocess.run(["node", "-e", head + MINE, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=180, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "crashed" not in o, o["crashed"]
    except Exception as e:
        check("the world runs", False, (str(e) + r.stdout + r.stderr)[-1200:])
        return
    check("ten turns for a task", o["turns"] == 10, str(o["turns"]))
    check("nothing done: nothing to save, and he is told", o["empty"]["ran"] == [] and o["empty"]["sent"] == [] and len(o["empty"]["said"]) == 1 and "nothing" in o["empty"]["said"][0].lower(), str(o["empty"]))
    check("what was just done is saved under his name for it", o["save"]["said"][-1] == "Saved as tidy up." and '"tidy up"' in o["saved"] and "Bold" in o["saved"], str(o["save"]))
    check("run by its name: done with no planner asked", o["run"]["ran"] == ["press 'Bold'"] and o["run"]["prompts"] == 0 and o["run"]["sent"] == [] and o["run"]["said"] == ["Tidy up is done."], str(o["run"]))
    check("'run the ... routine' is the same", o["run2"]["ran"] == ["press 'Bold'"] and o["run2"]["prompts"] == 0, str(o["run2"]))
    check("a second step is added", o["add"]["said"][-1] == "Added to tidy up: 2 steps now.", str(o["add"]["said"]))
    check("both are done, in order, with no planner", len(o["both"]["ran"]) == 2 and o["both"]["ran"][0] == "press 'Bold'" and "type 'green tea'" in o["both"]["ran"][1] and o["both"]["prompts"] == 0 and o["both"]["said"] == ["Tidy up is done."], str(o["both"]))
    check("where the window is not as it was, the planner does that step from his words and the routine goes on", o["changed"]["prompts"] == 1 and o["changed"]["ran"][0] == "press 'Fat'" and len(o["changed"]["ran"]) == 2, str(o["changed"]))
    check("a step that cannot be done ends it there, and the conversation is told", len(o["stuck"]["sent"]) == 1 and "tidy up" in o["stuck"]["sent"][0] and o["stuck"]["ran"] == [], str(o["stuck"]))
    check("which routines there are", o["list"]["said"] == ["One routine: tidy up."], str(o["list"]))
    check("a name that is no routine is an ordinary request", o["unknown"]["fits"] is False, str(o["unknown"]))
    check("forgotten when he says so", o["forget"]["said"] == ["Forgotten: tidy up."] and o["gone"]["fits"] is False, str([o["forget"], o["gone"]]))
    check("what waits for his yes waits for it in a routine, and a no leaves it", o["yes"] == {"asked": True, "ranBefore": 0, "ran": 0}, str(o["yes"]))
    check("no yes is kept with a routine", "confirmed" not in o["file"] and "yes" not in o["file"].lower(), o["file"][:200])
    check("with the pilot off these words are an ordinary request", o["off"] is False, str(o["off"]))
