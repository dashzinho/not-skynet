"""22 Dec 2026: an adversarial review of the planner asked at the pause (0.45.0 / 0.45.1). Five of these failed: words
that went on after a pause were never asked (one request in five pauses more than once), a second pause within the
second was dropped whole, a request done from memory still asked the planner, a stopped order ending late cut short
the next one's question, and capitals or a full stop made the pause's answer unused. Each check is what must hold."""
import json, os, subprocess, tempfile
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

MINE = r"""
(async () => {
  const out = {};
  const slow = () => [['press #4 "Bold"\n', 600], ['done "Bold is on."\n', 5]];
  const fresh = (c) => { c.J.s.lastSubmit = 0; c.J.s.turnOpen = false; };
  // A: the request's words differ from the pause's only in case and a full stop (start() compares them normalised)
  let c = world({ answers: [slow(), slow()] }); c.J.pilot.prepare('press the Bold button'); await sleep(900);
  let t = Date.now(); c.ask('Press the Bold button.'); await until(() => c.ran.length); out.caseMs = Date.now() - t; await c.over();
  out.casing = { prompts: c.prompts.length, ran: c.ran.map((x) => x[1]), interrupts: c.interrupts || 0, made: c.made };
  // B: words that grew between two pauses; the request is exactly the last pause's words
  c = world({ answers: [slow(), slow(), slow()] }); c.J.pilot.prepare('press the Bold'); await sleep(1100); c.J.pilot.prepare('press the Bold button'); await sleep(900);
  t = Date.now(); c.ask('press the Bold button'); await until(() => c.ran.length); out.growMs = Date.now() - t; await c.over();
  out.grow = { prompts: c.prompts.length, ran: c.ran.map((x) => x[1]), made: c.made };
  // C: a task stopped ("cancelled") is still winding down when he pauses on his next order; it ends after the pause
  let hold = null;
  const DEF = (a) => { const n = a[1] === 'do' ? a[2].split('; ').length : 1; return { code: 0, out: Array.from({ length: n }, (_, i) => `${i + 1} done: did it`).join('\n') + '\n\n' + LIST }; };
  c = world({ answers: ['press #4 "Bold"', [['press #2 "Sea', 5], ['rch"\n', 500], ['done "In the search box."\n', 5]], 'press #2 "Search"\ndone "In the search box."', 'press #2 "Search"\ndone "In the search box."'],
    run: (a, cc) => (cc.ran.length === 1 ? new Promise((r) => { hold = () => r({ code: 0, out: '1 done: did it\n\n' + LIST }); }) : DEF(a)) });
  c.ask('press the Bold button'); await until(() => c.ran.length); c.J.emit('cancelled'); await sleep(20);
  c.J.pilot.prepare('press the Search box'); await sleep(300); const m0 = c.made, pr0 = c.prompts.length; hold(); await sleep(50); const m1 = c.made;
  fresh(c); c.ask('press the Search box'); await c.over(); await sleep(50);
  out.cancel = { spawnedByOldFinish: m1 - m0, promptsAtPause: pr0, ran: c.ran.map((x) => x[1]), said: c.said, sent: c.sent, prompts: c.prompts.length, logs: c.logs.filter((l) => /^pilot/.test(l)).slice(-4) };
  // D: a request done from memory (no planner at all) still costs a planner call when he paused on it
  c = world({ settings: { pilotPlans: true }, answers: Array(4).fill('press #4 "Bold"\ndone "Bold is on."') });
  for (let i = 0; i < 2; i++) { fresh(c); c.ask('press the Bold button'); await c.over(); await sleep(50); }
  const p0 = c.prompts.length; fresh(c); c.J.pilot.prepare('press the Bold button'); await sleep(900); fresh(c); c.ask('press the Bold button'); await c.over(); await sleep(50);
  out.memory = { before: p0, after: c.prompts.length, ran: c.ran.length, logs: c.logs.filter((l) => /^pilot: (done|said)/.test(l)) };
  // E: two orders in a row, each with its pause
  c = world({ answers: [slow(), [['press #2 "Search"\n', 600], ['done "In the search box."\n', 5]]] });
  c.J.pilot.prepare('press the Bold button'); await sleep(900); c.ask('press the Bold button'); await c.over(); await sleep(30);
  fresh(c); c.J.pilot.prepare('press the Search box'); await sleep(900); t = Date.now(); const n0 = c.ran.length; fresh(c); c.ask('press the Search box'); await until(() => c.ran.length > n0); out.twoMs = Date.now() - t; await c.over();
  out.two = { prompts: c.prompts.length, ran: c.ran.map((x) => x[1]), said: c.said };
  // F: the early answer is one step with no done: the second turn goes on in that same conversation
  c = world({ answers: ['press #4 "Bold"', 'done "Bold is on."'] }); c.J.pilot.prepare('press the Bold button'); await sleep(900); c.ask('press the Bold button'); await c.over();
  out.second = { prompts: c.prompts.length, ran: c.ran.map((x) => x[1]), said: c.said, sent: c.sent };
  // G: processes started for three pauses on growing words
  c = world({ answers: [slow(), slow(), slow()] }); c.J.pilot.prepare('press the Bold'); await sleep(1100); c.J.pilot.prepare('press the Bold button'); await sleep(1100); c.J.pilot.prepare('press the Bold button now'); await sleep(900);
  out.spawns = { made: c.made, prompts: c.prompts.length };
  // H: the request comes before the pause's reading of the window is back
  c = world({ answers: [slow(), slow()] }); c.J.pilot.prepare('press the Bold button'); c.ask('press the Bold button'); await c.over(); await sleep(700);
  out.quick = { prompts: c.prompts.length, ran: c.ran.map((x) => x[1]), said: c.said };
  // I: two pauses 0.6 s apart on growing words; the request is the second pause's words
  c = world({ answers: [slow(), slow(), slow()] }); c.J.pilot.prepare('press the Bold'); await sleep(600); c.J.pilot.prepare('press the Bold button'); await sleep(900);
  t = Date.now(); c.ask('press the Bold button'); await until(() => c.ran.length); out.closeMs = Date.now() - t; await c.over();
  out.close = { prompts: c.prompts.length, ran: c.ran.map((x) => x[1]) };
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    spec = importlib.util.spec_from_file_location("pilot_turns_rt", os.path.join(HERE, "pilot_turns.py"))
    pt = importlib.util.module_from_spec(spec); spec.loader.exec_module(pt)
    head = pt.JS.split("const out = {}, pick =")[0]
    home = tempfile.mkdtemp(prefix="assistant-early-rt-")
    env = {**{k: v for k, v in os.environ.items() if k not in pt.MARKS}, "NOTSKYNET_HOME": home}
    r = subprocess.run(["node", "-e", head + MINE, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "crashed" not in o, o["crashed"]
    except Exception as e:
        check("the pilot's world runs", False, (str(e) + r.stdout + r.stderr)[-900:])
        return
    print(json.dumps(o, indent=1))
    check("A: same words but for case and a full stop: the pause's answer is used", o["casing"]["prompts"] == 1 and o["caseMs"] < 250, f"{o['caseMs']} ms, {o['casing']}")
    check("B: the request is exactly the last pause's words: that pause's answer is used", o["growMs"] < 250, f"{o['growMs']} ms, {o['grow']}")
    check("C: an old task ending after the pause does not spoil the new order (no second planner call, one turn)", o["cancel"]["sent"] == [] and o["cancel"]["prompts"] == 2 and "pilot: done after 1 turn, 1 step" in o["cancel"]["logs"], str(o["cancel"]))
    check("D: done from memory: no planner call at all", o["memory"]["after"] == o["memory"]["before"], str(o["memory"]))
    check("E: two orders in a row, each from its pause", o["two"]["prompts"] == 2 and o["twoMs"] < 250 and o["two"]["said"] == ["Bold is on.", "In the search box."], f"{o['twoMs']} ms, {o['two']}")
    check("F: second turn on the same conversation", o["second"]["said"] == ["Bold is on."] and o["second"]["sent"] == [], str(o["second"]))
    check("H: request before the pause's reading is back: one question, one press", o["quick"]["prompts"] == 1 and o["quick"]["ran"] == ["press 'Bold'"], str(o["quick"]))
    check("I: two pauses under a second apart, request = the second pause's words: an answer from the pause", o["closeMs"] < 250, f"{o['closeMs']} ms, {o['close']}")
    check("G: info only (spawns)", True, str(o["spawns"]))
