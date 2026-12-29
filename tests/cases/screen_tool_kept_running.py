"""16 Dec 2026: the screen tool is asked in a process that stays up (app/features/abilities/pc/screend.py, app/core/mind/screentool.js),
where a new Python was started for every list and every batch of steps.

What must hold: the answer is what the started tool would give (its lines, its code); one call at a time; a call
that takes too long ends as a stopped tool ends, with what it had printed; a call that was begun is never done a
second time; where the kept one did nothing, the caller is told so (null) and starts the tool as before; when the
tool's files change on the disk the next call is done by the new code; and the pilot hands the guard the same command
line as ever, before anything is sent."""
import json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

# a stand-in for elements.py: says what it was asked, and can be slow, fail, or end the process as a late press does
FAKE = r'''
import os, sys, time
CALLS = 0
def main(argv):
    global CALLS
    CALLS += 1
    if argv[0] == "slow":
        print("first line"); time.sleep(float(argv[1])); print("never"); return 0
    if argv[0] == "late":
        print("Pressed it (the app has not answered yet: a dialog of it may be open)"); sys.stdout.flush(); os._exit(0)
    if argv[0] == "boom":
        raise RuntimeError("broken")
    if argv[0] == "exit":
        sys.exit(3)
    if argv[0] == "reconf":                      # (as typetext.py does when it is first imported)
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        print("typed it"); return 0
    print("VERSION-1 call %d: %s" % (CALLS, " ".join(argv)))
    print("unattended" if os.environ.get("NOTSKYNET_UNATTENDED") else "é attended")
    return 1 if argv[0] == "fail" else 0
'''

JS = r"""
const path = require('path'), fs = require('fs');
const root = process.argv[1], dir = process.argv[2];
const make = require(path.join(root, 'app/core/mind/screentool.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const logs = [];
const tool = (o = {}) => make({ py: process.argv[3], script: path.join(dir, 'screend.py'), env: () => ({ ...process.env }), log: (m) => logs.push(m), ...o });
(async () => {
  const out = {};
  const t = tool();
  out.first = await t.call(['list', '--max', '5'], () => {}, 20000);
  out.second = await t.call(['list', 'again'], () => {}, 20000);       // the same process: its count goes on
  out.fail = await t.call(['fail'], () => {}, 20000);
  out.boom = await t.call(['boom'], () => {}, 20000);
  out.exit = await t.call(['exit'], () => {}, 20000);
  out.after = await t.call(['list', 'still'], () => {}, 20000);
  // two at once: one after the other, each its own answer
  const [a, b] = await Promise.all([t.call(['list', 'A'], () => {}, 20000), t.call(['list', 'B'], () => {}, 20000)]);
  out.pair = [a.out.split('\n')[0], b.out.split('\n')[0]];
  // too long: ended, what it had printed is its answer, and the next call has a new process
  const t0 = Date.now(); out.slow = await t.call(['slow', '30'], () => {}, 700); out.slowMs = Date.now() - t0;
  out.next = await t.call(['list', 'fresh'], () => {}, 20000);
  // stopped from outside (he said stop): the same
  let k = null; const p = t.call(['slow', '30'], (c) => { k = c; }, 20000); await sleep(500); k.kill(); out.killed = await p;
  // a press the app does not answer ends the tool: its line is the answer, nothing is wrong
  out.late = await t.call(['late'], () => {}, 20000);
  out.afterLate = await t.call(['list', 'on'], () => {}, 20000);
  out.reconf = await t.call(['reconf'], () => {}, 20000);
  // the tool's files changed on the disk: the next call is done by the new code, once
  const f = path.join(dir, 'elements.py'); fs.writeFileSync(f, fs.readFileSync(f, 'utf8').replace('VERSION-1', 'VERSION-2')); const later = new Date(Date.now() + 5000); fs.utimesSync(f, later, later);
  out.changed = await t.call(['list', 'new'], () => {}, 20000);
  t.stop(); await sleep(200);
  out.stopped = await t.call(['list'], () => {}, 5000);
  out.alive = t.alive();
  // it cannot be started: null, so the caller starts the tool as before
  out.none = await tool({ spawn: () => { throw new Error('no'); } }).call(['list'], () => {}, 5000);
  out.missing = await tool({ script: path.join(dir, 'nothing.py') }).call(['list'], () => {}, 5000);
  out.logs = logs.length;
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-screend-")
    try:
        shutil.copy(os.path.join(ROOT, "app", "features", "abilities", "pc", "screend.py"), d)
        open(os.path.join(d, "elements.py"), "w", encoding="utf-8").write(FAKE)
        open(os.path.join(d, "steplog.py"), "w", encoding="utf-8").write("import time\nLOADED = time.time()\nSTART = None\n")
        env = {k: v for k, v in os.environ.items() if k != "NOTSKYNET_UNATTENDED"}
        r = subprocess.run(["node", "-e", JS, ROOT, d, sys.executable], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240, env=env)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
            assert "crashed" not in o, o["crashed"]
        except Exception as e:
            check("the kept tool runs", False, (str(e) + r.stdout + r.stderr)[-1200:])
            return
        check("the answer is the tool's lines and its code", o["first"] == {"code": 0, "out": "VERSION-1 call 1: list --max 5\né attended\n"}, str(o["first"]))
        check("the next call is the same process", o["second"]["out"].startswith("VERSION-1 call 2: list again"), str(o["second"]))
        check("a tool that says no says no", o["fail"]["code"] == 1 and "call 3: fail" in o["fail"]["out"], str(o["fail"]))
        check("a tool that breaks is an answer, and the process stays", o["boom"]["code"] == 1 and "Not done" in o["boom"]["out"] and o["exit"]["code"] == 3 and "call 6: list still" in o["after"]["out"], str([o["boom"], o["exit"], o["after"]]))
        check("two at once are done one after the other, each with its own answer", o["pair"] == ["VERSION-1 call 7: list A", "VERSION-1 call 8: list B"], str(o["pair"]))
        check("one that takes too long is ended, and what it had printed is its answer", o["slow"] == {"code": -1, "out": "first line\n"} and o["slowMs"] < 5000, str([o["slow"], o["slowMs"]]))
        check("the call after it has a new process", o["next"]["code"] == 0 and "call 1: list fresh" in o["next"]["out"], str(o["next"]))
        check("stopped from outside: the same", o["killed"] == {"code": -1, "out": "first line\n"}, str(o["killed"]))
        check("a press the app does not answer: its line, and nothing wrong", o["late"]["code"] == 0 and "has not answered yet" in o["late"]["out"], str(o["late"]))
        # 21 Dec 2026: every lone key or typed text of the pilot failed: typetext.py, first imported inside a call, set the
        # encoding of what it prints, and what the kept tool prints through could not ("'Lines' object has no attribute
        # 'reconfigure'"). Handed back as "the tool refused it", twice in each benchmark.
        check("a tool that sets how its output is written works in the kept process too", o["reconf"] == {"code": 0, "out": "typed it\n"}, str(o["reconf"]))
        check("and the call after that is done", o["afterLate"]["code"] == 0 and "call 1: list on" in o["afterLate"]["out"], str(o["afterLate"]))
        check("the tool's files changed: the call is done by the new code, once", o["changed"] == {"code": 0, "out": "VERSION-2 call 1: list new\né attended\n"}, str(o["changed"]))
        check("stopped for good: nothing done, and the caller is told", o["stopped"] is None and o["alive"] is False, str([o["stopped"], o["alive"]]))
        check("it cannot be started: the caller is told, to start the tool as before", o["none"] is None and o["missing"] is None, str([o["none"], o["missing"]]))
    finally:
        shutil.rmtree(d, ignore_errors=True)

    # the daemon itself: a request for a run nobody attends is refused by the tool, as ever; a broken line is passed over
    env = {**os.environ, "NOTSKYNET_UNATTENDED": "1"}
    r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "abilities", "pc", "screend.py")], input='not json\n{"id": 4, "argv": ["list"]}\n', capture_output=True, text=True, encoding="utf-8", timeout=120, env=env)
    got = [json.loads(l) for l in r.stdout.splitlines() if l.strip()]
    check("the real tool, asked so, answers as it does when started", got == [{"ready": 1}, {"id": 4, "go": 1}, {"id": 4, "line": "Not from a run that nobody attends."}, {"id": 4, "code": 1}], str(got)[:400] + r.stderr[-300:])

    # in the pilot: the guard is asked first with the command line it always saw; the kept tool gets what was let through
    spec_path = os.path.join(HERE, "pilot_turns.py")
    import importlib.util
    spec = importlib.util.spec_from_file_location("pilot_turns_world2", spec_path)
    pt = importlib.util.module_from_spec(spec); spec.loader.exec_module(pt)
    head = pt.JS.split("const out = {}, pick =")[0]
    mine = r"""
(async () => {
  const out = {};
  const src = fs.readFileSync(path.join(root, 'app/core/mind/pilot.js'), 'utf8');
  out.judgedFirst = /async judged\(/.test(src) && src.indexOf('const run = async (argv, onChild, ms = TOOL_MS)') > 0;
  out.onlyElements = /argv\[0\] === tools\(\)\.elements \? keptTool\(\) : null/.test(src);
  out.fallback = /return r \|\| started\(argv, onChild, ms\)/.test(src);
  out.off = /settings\.screenServer === false/.test(src);
  // the worlds of the tests give their own run: no process is kept there
  const c = world({ answers: ['press #4 "Bold"\ndone "Bold is on."'] }); c.ask('press the Bold button'); await c.over();
  out.ran = c.ran.length; out.judged = c.judged.length;
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""
    r = subprocess.run(["node", "-e", head + mine, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    try:
        p = json.loads(r.stdout.strip().splitlines()[-1])
        check("in the pilot: only the screen tool is kept, the old way stands behind it, and a setting turns it off", p.get("onlyElements") and p.get("fallback") and p.get("off") and p.get("judgedFirst"), str(p))
        check("and every step is still judged before it is run", p.get("ran") == 1 and p.get("judged", 0) >= 1, str(p))
    except Exception as e:
        check("the pilot's world runs", False, (str(e) + r.stdout + r.stderr)[-800:])
