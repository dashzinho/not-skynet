"""16 Dec 2026: he asked for a faster screen pilot at no cost. Of the 3 to 7 s a screen request took,
2 to 5 s was the planner's answer. Two ways around it:

  - what the pilot did for a request, twice the same way, it does again for the same words in the same app without a
    planner (mind/pilotplans.js): found afresh by kind, name and how it stands, judged afresh by the guard;
  - a planner on this PC (mind/localplanner.js, setting "pilotModel": "local"): asked only while it is loaded, and
    the other one for whatever it does not answer.

The pilot's world of tests/cases/pilot_turns.py is used as it stands (a planner that is no model, tools that touch
nothing); the local planner is a little server here that speaks as Ollama does."""
import importlib.util, json, os, subprocess, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB", "NOTSKYNET_STATE", "NOTSKYNET_CONFIG")

MINE = r"""
const out = {}, http = require('http');
const ON = { pilotPlans: true };
const BOLD = 'press #4 "Bold"\ndone "Bold is on."';
const one = async (o, text) => { const c = world({ settings: ON, ...o }); c.ask(text); await c.over(); return { ran: c.ran.map((a) => a[1]), prompts: c.prompts.length, said: c.said.slice(), sent: c.sent.slice(), judged: c.judged.length, logs: c.logs.filter((l) => /^pilot/.test(l)) }; };
(async () => {
  // ---- done again from memory ----
  out.first = await one({ answers: [BOLD] }, 'press the Bold button');
  out.second = await one({ answers: [BOLD] }, 'Press the bold button.');
  out.third = await one({ answers: [] }, 'please press the Bold button');
  out.fourth = await one({ answers: [] }, 'press the Bold button');
  // switched off: the planner is asked as before
  { const c = world({ settings: { pilotPlans: false }, answers: [BOLD] }); c.ask('press the Bold button'); await c.over(); out.off = { prompts: c.prompts.length }; }
  // the thing is not there any more: the planner is asked, and nothing was pressed from memory
  out.gone = await one({ answers: ['defer "no Bold here"'], lists: [WIN('Untitled', 'menu "File" closed', 'edit "Search"', 'button "Send"', 'button "Italic"')] }, 'press the Bold button');
  // two of the name now: not from memory
  out.twins = await one({ answers: ['defer "two of them"'], lists: [WIN('Untitled', 'button "Bold"', 'edit "Search"', 'button "Send"', 'button "Bold"')] }, 'press the Bold button');
  // a box that stands otherwise than it did: not pressed from memory
  const BOX = (how) => WIN('Untitled', `check "News" ${how}`, 'edit "Search"', 'button "Send"', 'button "Bold"');
  const TICK = 'press #1 "News"\ndone "News is on."', boxed = { run: () => ({ code: 0, out: '1 done: did it\n\n' + BOX('checked') }) };
  await one({ answers: [TICK], lists: [BOX('unchecked')], ...boxed }, 'press the News box');
  await one({ answers: [TICK], lists: [BOX('unchecked')], ...boxed }, 'press the News box');
  out.sameBox = await one({ answers: [], lists: [BOX('unchecked')], ...boxed }, 'press the News box');
  out.otherBox = await one({ answers: ['say "It is on already."'], lists: [BOX('checked')], ...boxed }, 'press the News box');
  // typed words: his own are typed again, a model's are never kept
  const TYPE = (t) => `fill #2 "Search" = "${t}"\ndone "Typed it."`;
  await one({ answers: [TYPE('green tea')] }, 'put green tea in the search box'); await one({ answers: [TYPE('green tea')] }, 'put green tea in the search box');
  out.typed = await one({ answers: [] }, 'put green tea in the search box');
  await one({ answers: [TYPE('something made up')] }, 'put my usual words in the search box'); await one({ answers: [TYPE('something made up')] }, 'put my usual words in the search box');
  out.madeUp = await one({ answers: [TYPE('something made up')] }, 'put my usual words in the search box');
  // words whose meaning is in what came before: never kept
  await one({ answers: [BOLD] }, 'press it again'); await one({ answers: [BOLD] }, 'press it again');
  out.again = await one({ answers: [BOLD] }, 'press it again');
  // a run in which something went amiss is not kept
  const MISS = ['press #9 "Nothing"', BOLD];
  await one({ answers: MISS }, 'press the fat button'); await one({ answers: MISS }, 'press the fat button');
  out.amiss = await one({ answers: MISS }, 'press the fat button');
  // two windows, one after the other
  const TWO = { answers: ['press #1 "File"', 'press #1 "Save"\ndone "Saved."'], run: (a, c) => ({ code: 0, out: '1 done: x\n\n' + (c.ran.length === 1 ? WIN('Save as', 'button "Save"') : LIST) }) };
  await one(TWO, 'press file and then save'); await one(TWO, 'press file and then save');
  out.two = await one({ ...TWO, answers: [] }, 'press file and then save');
  // the second window is not what it was: the planner goes on from where it stands, and that memory is let go
  out.half = await one({ answers: ['done "Left it open."'], run: (a, c) => ({ code: 0, out: '1 done: x\n\n' + WIN('Something else', 'button "Close"') }) }, 'press file and then save');
  out.after = await one({ ...TWO }, 'press file and then save');
  // what waits for his yes waits for it every time
  let said = false;                                                // (their yes, as the guard finds it in the record)
  const held = (cmd) => (/Send/.test(cmd) && !said ? { ok: false, ask: true, what: 'press "Send" in a window' } : { ok: true });
  const say = (c, yes) => { said = yes; c.J.pilot.answer(yes); };
  const SEND = 'press #3 "Send"\ndone "Sent."';
  const yes = async (o) => { said = false; const c = world({ settings: ON, judge: held, ...o }); c.ask('press the Send button'); await until(() => c.J.pilot.waiting(), 4000); const asked = c.J.pilot.waiting(), ranBefore = c.ran.length; say(c, true); await c.over(); return { asked, ranBefore, ran: c.ran.length, prompts: c.prompts.length, said: c.said.slice() }; };
  await yes({ answers: [SEND] }); await yes({ answers: [SEND] });
  out.yes = await yes({ answers: [] });
  { said = false; const c = world({ settings: ON, judge: held, answers: [] }); c.ask('press the Send button'); await until(() => c.J.pilot.waiting(), 4000); say(c, false); await c.over(); out.no = { ran: c.ran.length, prompts: c.prompts.length }; }
  out.file = (() => { try { const o = JSON.parse(fs.readFileSync(P.data('pilot-plans.json'), 'utf8')); return { n: Object.keys(o).length, made: JSON.stringify(o).includes('made up'), text: JSON.stringify(o) }; } catch (e) { return { n: -1 }; } })();
  // ---- its own functions ----
  const PL = require(path.join(root, 'app/core/mind/pilotplans.js'));
  out.fn = { same: PL.norm('Hey Assistant, press the Bold button.') === PL.norm('press the bold button'), rel: ['press it', 'do that one again', 'the next tab', 'scroll back'].map((t) => PL.fits(t)), fit: PL.fits('set the Volume slider to 70'), q: PL.fits('is the box ticked?') };
  const T = { rows: new Map([[1, { n: 1, kind: 'slider', name: 'Volume', state: '', value: '20 (0 to 100)' }], [2, { n: 2, kind: 'edit', name: 'Pin', state: 'password field' }], [3, { n: 3, kind: 'button', name: 'Go', state: 'disabled' }]]) };
  out.keep = { slide: PL.keep([{ verb: 'slide', name: 'Volume', kind: 'slider', to: 70 }], T, 'set the volume slider to 70'), other: PL.keep([{ verb: 'slide', name: 'Volume', kind: 'slider', to: 70 }], T, 'make it loud'),
    pw: PL.keep([{ verb: 'focus', name: 'Pin', kind: 'edit' }], T, 'click pin'), off: PL.keep([{ verb: 'press', name: 'Go', kind: 'button' }], T, 'press go'), point: PL.keep([{ verb: 'click', x: 3, y: 4, name: 'a blob' }], T, 'click the blob'), nth: PL.keep([{ verb: 'press', name: 'Go', kind: 'button', nth: 2 }], T, 'press go') };

  // ---- the planner on this PC ----
  const { Local, either, named } = require(path.join(root, 'app/core/mind/localplanner.js'));
  out.named = [named('local'), named('local:qwen3:8b'), named('ollama:x/y:1'), named('haiku'), named(''), named('local; rm')];
  const mk = (o = {}) => new Promise((res) => { const seen = { chats: [], ps: 0, loads: 0 }; const srv = http.createServer((rq, rs) => { let b = ''; rq.on('data', (d) => { b += d; }); rq.on('end', async () => {
    if (rq.url === '/api/ps') { seen.ps++; rs.end(JSON.stringify({ models: o.loaded === false && !seen.loads ? [] : [{ name: 'm1' }] })); return; }
    if (rq.url === '/api/generate') { seen.loads++; rs.end(JSON.stringify({ done: true })); return; }
    const j = JSON.parse(b); seen.chats.push(j);
    if (o.silent) return;                                   // (never a word)
    for (const piece of (o.says || ['press #4 "Bold"\n', 'done "Bold is on."\n'])) { rs.write(JSON.stringify({ message: { content: piece } }) + '\n'); await sleep(20); }
    rs.end(JSON.stringify({ done: true }) + '\n'); }); });
    srv.listen(0, '127.0.0.1', () => res({ srv, seen, port: srv.address().port })); });
  const other = (text) => { const o = { asked: [], interrupts: 0, ask: async (p, onDelta) => { o.asked.push(p); onDelta(text); return { text, why: '' }; }, interrupt() { o.interrupts++; } }; return o; };
  {
    const s = await mk(), L = new Local({ model: 'm1', system: 'SYS', log() {}, port: s.port }), far = other('done "far"'), both = either(L, far, () => {});
    let got = ''; const r = await both.ask('They asked: x', (d) => { got += d; });
    const r2 = await both.ask('next', () => {});
    const pic = await both.ask({ text: 'with a picture', images: [{}] }, () => {});
    out.near = { text: r.text, got, why: r.why, sys: s.seen.chats[0].messages[0], think: s.seen.chats[0].think, kept: s.seen.chats[1].messages.length, far: far.asked.length, pic: pic.text };
    L.renew(); await both.ask('fresh', () => {}); out.near.fresh = s.seen.chats[2].messages.length; s.srv.close();
  }
  {
    const s = await mk({ loaded: false }), L = new Local({ model: 'm1', system: 'SYS', log() {}, port: s.port }), far = other('done "far"'), both = either(L, far, () => {});
    const r = await both.ask('They asked: x', () => {}); await sleep(80);
    out.cold = { text: r.text, chats: s.seen.chats.length, loads: s.seen.loads, far: far.asked.length };
    const r2 = await both.ask('They asked: y', () => {}); out.cold.then = r2.text; s.srv.close();
  }
  {
    const s = await mk({ silent: true }), L = new Local({ model: 'm1', system: 'SYS', log() {}, port: s.port, firstMs: 150 }), far = other('done "far"'), logs = [], both = either(L, far, (m) => logs.push(m));
    const t = Date.now(), r = await both.ask('They asked: x', () => {}); out.mute = { text: r.text, ms: Date.now() - t, far: far.asked.length, logs: logs.length }; s.srv.close();
  }
  {
    const L = new Local({ model: 'm1', system: 'SYS', log() {}, port: 1 }), far = other('done "far"'), both = either(L, far, () => {});
    const r = await both.ask('They asked: x', () => {}); out.none = { text: r.text, far: far.asked.length };
  }
  // in the pilot: the setting names it, it is loaded, and its lines are carried out as the other's are
  {
    const s = await mk(); const c = world({ settings: { pilotModel: 'local:m1' }, answers: ['defer "the far one was asked"'] }); c.J.pilotSeam.port = s.port;
    c.ask('press the Bold button'); await c.over(); out.inPilot = { ran: c.ran.map((a) => a[1]), far: c.prompts.length, said: c.said.slice(), chats: s.seen.chats.length }; s.srv.close();
  }
  // ---- the window read while he is still speaking ----
  {
    let c = world({ answers: [BOLD] }); c.J.pilot.prepare('press the Bold button'); await sleep(40); const early = c.lists || 0; c.ask('press the Bold button'); await c.over(); out.ready = { early, lists: c.lists, ran: c.ran.length };
    c = world({ answers: [BOLD] }); c.J.pilot.prepare('what is the weather'); await sleep(40); out.notFor = c.lists || 0;
    c = world({ answers: [BOLD] }); c.J.pilot.prepare('in Notepad, press the Bold button'); await sleep(40); out.withApp = c.lists || 0;
    c = world({ answers: [BOLD] }); c.J.pilot.prepare('press the Bold button'); await sleep(40); c.J.pilot.age(5000); c.ask('press the Bold button'); await c.over(); out.old = { lists: c.lists };
    c = world({ settings: { screenPilot: 'main' }, answers: [BOLD] }); c.J.pilot.prepare('press the Bold button'); await sleep(40); out.offNo = c.lists || 0;
  }
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    spec = importlib.util.spec_from_file_location("pilot_turns_world", os.path.join(HERE, "pilot_turns.py"))
    pt = importlib.util.module_from_spec(spec); spec.loader.exec_module(pt)
    head = pt.JS.split("const out = {}, pick =")[0]
    home = tempfile.mkdtemp(prefix="assistant-plans-")
    env = {**{k: v for k, v in os.environ.items() if k not in MARKS}, "NOTSKYNET_HOME": home}
    r = subprocess.run(["node", "-e", head + MINE, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=180, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "crashed" not in o, o["crashed"]
    except Exception as e:
        check("the world runs", False, (str(e) + r.stdout + r.stderr)[-1200:])
        return
    PRESS = ["press 'Bold'"]
    check("the first time the planner is asked", o["first"]["prompts"] == 1 and o["first"]["ran"] == PRESS, str(o["first"]))
    check("the second time too: once may be luck", o["second"]["prompts"] == 1 and o["second"]["ran"] == PRESS, str(o["second"]))
    check("the third time it is done with no planner asked, and he is told what he was told", o["third"]["prompts"] == 0 and o["third"]["ran"] == PRESS and o["third"]["said"] == ["Bold is on."] and o["third"]["sent"] == [], str(o["third"]))
    check("the guard judged it all the same", o["third"]["judged"] == 1, str(o["third"]))
    check("the log says it was from memory", any("from memory" in l for l in o["third"]["logs"]), str(o["third"]["logs"]))
    check("and the fourth", o["fourth"]["prompts"] == 0 and o["fourth"]["ran"] == PRESS, str(o["fourth"]))
    check('"pilotPlans": false: the planner is asked as before', o["off"]["prompts"] == 1, str(o["off"]))
    check("the thing is gone: nothing pressed from memory, the planner asked", o["gone"]["prompts"] >= 1 and o["gone"]["ran"] == [], str(o["gone"]))
    check("two of that name now: not from memory", o["twins"]["prompts"] >= 1 and o["twins"]["ran"] == [], str(o["twins"]))
    check("a box that stands as it did is pressed from memory", o["sameBox"]["prompts"] == 0 and o["sameBox"]["ran"] == ["press 'News'"], str(o["sameBox"]))
    check("a box that is ticked already is not pressed from memory", o["otherBox"]["prompts"] == 1 and o["otherBox"]["ran"] == [] and o["otherBox"]["said"] == ["It is on already."], str(o["otherBox"]))
    check("his own words are typed again", o["typed"]["prompts"] == 0 and len(o["typed"]["ran"]) == 1 and "type 'green tea'" in o["typed"]["ran"][0], str(o["typed"]))
    check("words a model made up are never kept", o["madeUp"]["prompts"] == 1 and not o["file"]["made"], str(o["madeUp"]))
    check('"press it again" is never kept', o["again"]["prompts"] == 1, str(o["again"]))
    check("a run with a miss in it is not kept", o["amiss"]["prompts"] >= 1, str(o["amiss"]))
    check("two windows one after the other, both from memory", o["two"]["prompts"] == 0 and o["two"]["ran"] == ["press 'File'", "press 'Save'"] and o["two"]["said"] == ["Saved."], str(o["two"]))
    check("the second window is another: the planner goes on from there", o["half"]["prompts"] == 1 and o["half"]["ran"] == ["press 'File'"] and o["half"]["said"] == ["Left it open."], str(o["half"]))
    check("and that memory is let go", o["after"]["prompts"] == 2, str(o["after"]))
    check("what waits for his yes waits for it from memory too", o["yes"]["asked"] and o["yes"]["ranBefore"] == 0 and o["yes"]["ran"] == 1 and o["yes"]["prompts"] == 0, str(o["yes"]))
    check("and a no leaves it", o["no"] == {"ran": 0, "prompts": 0}, str(o["no"]))
    check("no yes is in the file", o["file"]["n"] > 0 and "confirmed" not in o["file"]["text"] and "yes" not in o["file"]["text"].lower().replace("yes, go ahead", ""), str(o["file"]["n"]))
    f = o["fn"]
    check("the same words said another way are the same request", f["same"] and f["fit"], str(f))
    check("words that lean on what came before, and questions, are not kept", f["rel"] == [False] * 4 and not f["q"], str(f))
    k = o["keep"]
    check("a slider's number is kept when it is his", k["slide"] == [{"verb": "slide", "kind": "slider", "name": "Volume", "to": 70}] and k["other"] is None, str(k))
    check("no password field, nothing disabled, no point of a picture, no second of two", k["pw"] is None and k["off"] is None and k["point"] is None and k["nth"] is None, str(k))
    check("which setting names a local model", o["named"] == ["qwen3:14b", "qwen3:8b", "x/y:1", "", "", ""], str(o["named"]))
    n = o["near"]
    check("loaded: it is asked, its words come as they are written, the other is not", n["text"].startswith('press #4 "Bold"') and n["got"] == n["text"] and n["why"] == "" and n["far"] == 1, str(n))
    check("it is given the pilot's own rules, and does not think aloud", n["sys"] == {"role": "system", "content": "SYS"} and n["think"] is False, str(n))
    check("what was said in a task is carried into its next turn, and not into the next task", n["kept"] == 4 and n["fresh"] == 2, str(n))
    check("a picture goes to the other one", n["pic"] == 'done "far"', str(n))
    c = o["cold"]
    check("not loaded: the other one answers and the loading is started", c["text"] == 'done "far"' and c["chats"] == 0 and c["loads"] == 1 and c["far"] == 1, str(c))
    check("once loaded it answers", c["then"].startswith("press #4"), str(c))
    m = o["mute"]
    check("it says nothing in time: the other one is asked that same turn", m["text"] == 'done "far"' and m["ms"] < 1500 and m["far"] == 1 and m["logs"] == 1, str(m))
    check("no Ollama at all: the other one, at once", o["none"] == {"text": 'done "far"', "far": 1}, str(o["none"]))
    # 16 Dec 2026 (the window is read once,
    # at the pause in which his words so far are heard, so that it is known when his request is)
    check("the window is read while he is still speaking, and not again when he has spoken", o["ready"] == {"early": 1, "lists": 1, "ran": 1}, str(o["ready"]))
    check("not for words that are no order for the screen, nor with an app named, nor when it is off", o["notFor"] == 0 and o["withApp"] == 0 and o["offNo"] == 0, str([o["notFor"], o["withApp"], o["offNo"]]))
    check("a reading that is seconds old is not used", o["old"] == {"lists": 2}, str(o["old"]))
    p = o["inPilot"]
    check("in the pilot its lines are carried out as the other's are", p["ran"] == PRESS and p["far"] == 0 and p["said"] == ["Bold is on."] and p["chats"] == 1, str(p))
