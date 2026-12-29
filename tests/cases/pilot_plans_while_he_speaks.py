"""22 Dec 2026: the screen pilot asked its planner only once the request was over, and the planner takes 0.5 to 1.4 s
before its first word (logs/pilot-stages.jsonl, the benchmark of 21 Dec). His words so far are heard at a pause before
the request is known to be over (ears "early"), and that pause is 0.9 to 2.7 s long. The planner is asked then.

What must hold: its answer is used only when the request, when it comes, gives the very same question (the same words,
the same window, the same notes): it is then the answer that would have been given. Nothing is done before the request
is over. Words that change after the pause: that answer is dropped and the planner is asked again. Off with
"pilotEarly": false."""
import json, os, subprocess, tempfile
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))

MINE = r"""
(async () => {
  const out = {};
  const slow = [[['press #4 "Bold"\n', 600], ['done "Bold is on."\n', 5]]];
  // the same words: one question, and the first press soon after he is done
  let c = world({ answers: slow }); c.J.pilot.prepare('press the Bold button'); await sleep(900);
  out.before = { ran: c.ran.length, prompts: c.prompts.length };
  let t = Date.now(); c.ask('press the Bold button'); await until(() => c.ran.length); out.sameMs = Date.now() - t; await c.over();
  out.same = { ran: c.ran.map((x) => x[1]), prompts: c.prompts.length, said: c.said };
  // asked again without the pause: the full wait, for comparison
  c = world({ answers: slow }); t = Date.now(); c.ask('press the Bold button'); await until(() => c.ran.length); out.coldMs = Date.now() - t; await c.over();
  // other words after the pause: that answer is not used, the planner is asked anew
  c = world({ answers: [[['press #4 "Bold"\n', 600], ['done "Bold is on."\n', 5]], 'press #2 "Search"\ndone "In the search box."'] });
  c.J.pilot.prepare('press the Bold button'); await sleep(300); c.ask('press the Search box'); await c.over();
  out.other = { ran: c.ran.map((x) => x[1]), prompts: c.prompts.length, said: c.said };
  // the window changed between the pause and the end: another question, asked anew
  c = world({ answers: [[['press #4 "Bold"\n', 600], ['done "Bold is on."\n', 5]], 'press #3 "Bold"\ndone "Bold."'], lists: [LIST, WIN('Untitled', 'menu "File" closed', 'button "Send"', 'button "Bold"')] });
  c.J.pilot.prepare('press the Bold button'); await sleep(2700); c.ask('press the Bold button'); await c.over();
  out.moved = { ran: c.ran.map((x) => x[1]), prompts: c.prompts.length };
  // 22 Dec 2026: the session asked at the pause is down (it failed, or rests): the request is planned as ever
  c = world({ answers: ['press #4 "Bold"\ndone "Bold is on."', 'press #4 "Bold"\ndone "Bold is on."'], dead: 2 }); c.J.emit('addressed'); await sleep(50); c.J.pilot.prepare('press the Bold button'); await sleep(600); c.ask('press the Bold button'); await c.over();
  out.down = { ran: c.ran.map((x) => x[1]), said: c.said, sent: c.sent.length, made: c.made, why: c.sent.join(' | ').slice(0, 300), logs: c.logs.slice(-6) };
  // 22 Dec 2026: an order that names its app ("in Notepad, ..."): that window is looked at where it is (front --peek),
  // never brought up before the request is over; the answer is used when bringing it up shows the very same window
  const named = (argv, c) => ({ code: 0, out: argv[1] === 'front' ? LIST : '1 done: did it\n\n' + LIST });
  c = world({ answers: slow, run: named }); c.J.pilot.prepare('in Notepad, press the Bold button'); await sleep(900);
  out.namedBefore = { ran: c.ran.map((x) => x.join(' ')), prompts: c.prompts.length };
  t = Date.now(); c.ask('in Notepad, press the Bold button'); await until(() => c.ran.some((x) => x[0] === 'do')); out.namedMs = Date.now() - t; await c.over();
  out.named = { ran: c.ran.map((x) => x.join(' ')), prompts: c.prompts.length, said: c.said };
  // ...and bringing it up shows another window: asked anew
  c = world({ answers: [[['press #4 "Bold"\n', 600], ['done "Bold is on."\n', 5]], 'press #3 "Bold"\ndone "Bold."'], run: (argv, c) => ({ code: 0, out: argv[1] === 'front' ? (argv.includes('--peek') ? LIST : WIN('Untitled', 'menu "File" closed', 'button "Send"', 'button "Bold"')) : '1 done: did it\n\n' + LIST }) });
  c.J.pilot.prepare('in Notepad, press the Bold button'); await sleep(900); c.ask('in Notepad, press the Bold button'); await c.over();
  out.namedMoved = { prompts: c.prompts.length, did: c.ran.filter((x) => x[0] === 'do').map((x) => x[1]) };
  // switched off
  c = world({ answers: slow, settings: { pilotEarly: false } }); c.J.pilot.prepare('press the Bold button'); await sleep(900);
  out.off = { prompts: c.prompts.length };
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    spec = importlib.util.spec_from_file_location("pilot_turns_early", os.path.join(HERE, "pilot_turns.py"))
    pt = importlib.util.module_from_spec(spec); spec.loader.exec_module(pt)
    head = pt.JS.split("const out = {}, pick =")[0]
    home = tempfile.mkdtemp(prefix="assistant-early-")
    env = {**{k: v for k, v in os.environ.items() if k not in pt.MARKS}, "NOTSKYNET_HOME": home}
    r = subprocess.run(["node", "-e", head + MINE, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "crashed" not in o, o["crashed"]
    except Exception as e:
        check("the pilot's world runs", False, (str(e) + r.stdout + r.stderr)[-900:])
        return
    check("at the pause the planner is asked, and nothing is done before the request is over", o["before"] == {"ran": 0, "prompts": 1}, str(o["before"]))
    check("the same words: that answer is the one used, with no second question", o["same"]["prompts"] == 1 and o["same"]["ran"] == ["press 'Bold'"] and o["same"]["said"] == ["Bold is on."], str(o["same"]))
    check("...and the first press comes much sooner than without the pause", o["sameMs"] < 250 and o["coldMs"] > 550, f"{o['sameMs']} ms against {o['coldMs']} ms")
    check("other words after the pause: that answer is dropped, and what is done is the answer to the request", o["other"]["prompts"] == 2 and o["other"]["ran"] == ["focus 'Search'"] and o["other"]["said"] == ["In the search box."], str(o["other"]))
    check("the window changed meanwhile: another question, asked anew", o["moved"]["prompts"] == 2 and o["moved"]["ran"] == ["press 'Bold'"], str(o["moved"]))
    check("the session asked at the pause is down: the request is planned and done as ever, not handed back", o["down"]["ran"] == ["press 'Bold'"] and o["down"]["said"][-1:] == ["Bold is on."] and o["down"]["sent"] <= 1, str(o["down"]))
    nb = o["namedBefore"]
    check("an order naming its app: at the pause that window is only looked at (front --peek), nothing brought up or done", nb["prompts"] == 1 and len(nb["ran"]) == 1 and "--peek" in nb["ran"][0].split() and nb["ran"][0].startswith("front Notepad"), str(nb))
    check("...and when bringing it up shows the same window, the pause's answer is used: one question", o["named"]["prompts"] == 1 and o["named"]["said"] == ["Bold is on."] and o["namedMs"] < 450, f"{o['namedMs']} ms, {o['named']}")
    check("...and when it shows another window, the planner is asked anew", o["namedMoved"]["prompts"] == 2 and o["namedMoved"]["did"] == ["press 'Bold'"], str(o["namedMoved"]))
    check("\"pilotEarly\": false asks nothing at the pause", o["off"] == {"prompts": 0}, str(o["off"]))
