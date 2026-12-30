"""15 Dec 2026: the screen pilot at work (app/core/mind/pilot.js), with the real requests.js, timing.js, lane.js, asks.js and guard.py,
a planner that is not a model and tools that touch nothing. Its first line is carried out while its second is still
being written; what sends waits for his spoken yes to the question the app puts, and a tap is none; stop, the
mouse taken back and anything else he says end it; what it cannot do goes to the conversation with a note of what was
done and never of what was typed. Off, nothing of it exists."""
import json, os, subprocess, sys, tempfile

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB", "NOTSKYNET_STATE", "NOTSKYNET_CONFIG")

JS = spoken.JS + r"""const path = require('path'), { EventEmitter } = require('events'), root = process.argv[1], fs = require('fs');
const P = require(path.join(root, 'app/core/engine/settings/paths.js')), raw = require(path.join(root, 'app/core/memory/record/raw.js'));
fs.mkdirSync(P.data('logs'), { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (f, ms = 6000) => { const t = Date.now(); while (!f() && Date.now() - t < ms) await sleep(10); return !!f(); };
const WIN = (t, ...rows) => `Notepad - ${t}\n` + rows.map((r, i) => `${i + 1} ${r}`).join('\n');
const CHAT = 'WhatsApp - Sam\n1 menu "File" closed\n2 edit "Search"';
const LIST = WIN('Untitled', 'menu "File" closed', 'edit "Search"', 'button "Send"', 'button "Bold"');
// o: { answers: [[piece, ms], ...] per turn, or text; run(argv) -> {code, out}; judge; settings }
function world(o = {}) {
  const hs = {}, c = { said: [], sent: [], turns: [], lines: [], logs: [], ran: [], judged: [], prompts: [], at: [], made: 0 };
  let turn = 0, wrote = 0;
  const spawn = (exe, args) => { c.made++; c.args = args;
    const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; let cut = false;
    const put = (m) => p.stdout.emit('data', JSON.stringify(m) + '\n');
    p.stdin = { writable: true, destroyed: false, end() { cut = true; }, write(l) {
      const m = JSON.parse(l);
      if (m.type === 'control_request') { if (!cut) { cut = true; c.interrupts = (c.interrupts || 0) + 1; setTimeout(() => put({ type: 'result', subtype: 'error_during_execution' }), 5); } return true; }
      c.prompts.push(m.message.content); cut = false;
      const a = (o.answers || [])[turn++]; const pieces = Array.isArray(a) ? a : [[a === undefined ? 'defer "no more"' : a, 5]];
      (async () => {
        // (19 Dec 2026: what is left of an answer that was cut short belongs to its own turn. It ended the NEXT turn
        // with nothing written when that one was asked within its last 60 ms: seen once on a slow test machine.)
        const id = 'm' + turn, mine = turn; let full = '';
        put({ type: 'stream_event', event: { type: 'message_start', message: { id } } }); put({ type: 'stream_event', event: { type: 'content_block_start', index: 0, content_block: { type: 'text' } } });
        for (const [t, ms] of pieces) { await sleep(ms); if (cut || mine !== turn) return; full += t; wrote = full.length; put({ type: 'stream_event', event: { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: t } } }); }
        put({ type: 'stream_event', event: { type: 'content_block_stop', index: 0 } }); put({ type: 'stream_event', event: { type: 'message_delta', delta: { stop_reason: 'end_turn' } } }); await sleep(60); if (mine !== turn) return; if (!cut) put({ type: 'result', subtype: 'success' });
        cut = true; c.wroteAll = full;
      })();
      return true; } };
    if (o.dead === c.made) setTimeout(() => p.emit('exit', 1), 0);       // (o.dead: that session ends at once, as one that failed)
    return p; };
  const J = { L: require(path.join(root, 'app/core/engine/run/local.js')), P, settings: { pilotPlans: false, ...(o.settings || {}) }, abilities: { tool: (f) => `${P.fwd(root)}/app/features/abilities/pc/${f}` },
    s: { earState: 'standby', turnOpen: false, turnOpenAt: 0, thinking: false, lastUserText: '', lastSubmit: 0, lastOut: 0 },
    log: (m) => c.logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); }, emit: (e, a) => { (hs[e] || []).slice().forEach((f) => f(a)); },
    say: (t) => { c.said.push(t); J.emit('spoken', { text: t }); return true; }, isSpeaking: () => false, isMuted: () => true, lastSayAt: () => 0, lastSpokenEnd: () => '', route: () => {}, send: () => {}, harness: { interrupt() {}, id: 'claude-code' }, hush() {},
    sessionUp: () => true, sessionReady: () => true, sendToHarness: (t) => { c.sent.push(t); J.emit('harness', { k: 'user', text: t }); }, recentSaid: () => [], queueRequest() {}, readBody() {}, runLocal() {},
    brain: { record() {}, recentTurns: () => [], logTurn: (role, text, { mark } = {}) => { const tap = J.s.viaTap && Date.now() - J.s.viaTap < 3000; c.turns.push([role, text, tap ? 'tap' : '']); if (mark) text = `[${mark}] ${text}`; const when = new Date();
      raw.append('turn', tap ? { role, text, via: 'tap' } : role === 'user' ? { role, text, sig: signTurn(Math.round(when.getTime() / 1000), text) } : { role, text }, when); } },
    turn: { currentTool: () => null, silence() {}, takeCutOff: () => '', hushed() {} } };
  J.L.isQuiet = () => false;
  const run = async (argv, onChild) => {
    const ch = { kill() { c.killed = true; } }; onChild(ch);
    if (argv[1] === 'list') { c.lists = (c.lists || 0) + 1; return { code: 0, out: (o.lists || [])[c.lists - 1] || LIST }; }
    if (argv[1] === 'look') { c.looks = (c.looks || 0) + 1; return o.pic ? { code: 0, out: o.pic } : { code: 1, out: 'No picture of this window' }; }
    c.ran.push(argv.slice(1).filter((x, i, a) => argv[1] !== 'do' || (x !== '--look' && x !== '--values' && x !== '--max' && a[i - 1] !== '--max'))); c.at.push(wrote);
    if (o.run) return o.run(argv, c);
    const n = argv[1] === 'do' ? argv[2].split('; ').length : 1;
    return { code: 0, out: Array.from({ length: n }, (_, i) => `${i + 1} done: did it`).join('\n') + '\n\n' + LIST };
  };
  J.pilotSeam = { exe: 'not-real', spawn, run, ...(o.real ? {} : { judge: async (cmd) => { c.judged.push(cmd); return (o.judge || (() => ({ ok: true })))(cmd); } }) };
  for (const f of ['requests', 'lane', 'pilot', 'timing']) require(path.join(root, `app/core/mind/${f}.js`))(J);
  if (o.real) { const every = global.setInterval; global.setInterval = () => ({}); require(path.join(root, 'app/core/engine/guard/asks.js'))(J); global.setInterval = every; }      // (a world that is over must not look for the next one's question)
  J.on('turn:timed', (l) => c.lines.push(l)); J.on('request', () => { J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); });
  c.J = J; c.ask = (t, tap) => { J.emit('heard', t); if (tap) J.s.viaTap = Date.now(); else J.s.viaTap = 0; J.submit(t); };
  c.hear = (t) => J.asking.hear(t, { score: 0.6, bar: 0.45, enrolled: true, trigger: 'followup', after: 5 });      // (ears/ear.js)
  c.over = () => until(() => !J.pilot.active());
  return c;
}
const out = {}, pick = (c) => ({ ran: c.ran, said: c.said, sent: c.sent, timed: c.lines[0], judged: c.judged, at: c.at, prompts: c.prompts.length, turns: c.turns, logs: c.logs.filter((l) => /^pilot/.test(l)) });
(async () => {
  let c = world({ settings: { screenPilot: 'main' } }); c.ask('press the Bold button'); await sleep(50); out.off = { made: c.made, sent: c.sent };
  c = world({ settings: { screenPilot: undefined }, answers: ['press #4 "Bold"\ndone "Bold is on."'] }); c.ask('press the Bold button'); await c.over(); out.unset = { ran: c.ran.length, sent: c.sent };
  c = world({ answers: [[['press #4 "Bold"\npre', 5], ['ss #2 "Search"\n', 250], ['done "Bold is on."\n', 250]]] }); c.ask('press the Bold button'); await c.over(); out.stream = { ...pick(c), args: c.args, prompt: c.prompts[0] };
  const stages = () => { try { return fs.readFileSync(P.data('logs', 'pilot-stages.jsonl'), 'utf8').trim().split('\n').map((l) => JSON.parse(l)); } catch { return []; } };
  out.stream.stages = stages().slice(-1)[0] || null;
  c = world({ answers: ['press #2 "Search"\ntype "secret words"\nkey tab\ndone "Typed it."'] }); c.ask('type secret words in the search box'); await c.over(); out.type = pick(c); c.J.s.lastSubmit = 0; c.ask('what did you do'); await sleep(30); out.type.next = c.sent[0];
  c = world({ lists: [CHAT], answers: ['press #2 "Search"\ntype "abc"', 'key enter'], run: () => ({ code: 0, out: '1 done: x\n2 done: x\n\n' + CHAT }) }); c.ask('type abc in the search box'); await c.over(); out.late = pick(c);
  c = world({ answers: ['press #2 "Search"\ntype "abc"', 'key enter\ndone "Searched."'] }); c.ask('type abc in the search box'); await c.over(); out.lateElsewhere = pick(c);
  // another window came up: the lines written for the old list are not carried out, and the new list is the next turn's
  c = world({ answers: [[['press #1 "File"\n', 5], ['press #3 "Send"\npress #4 "Bold"\n', 200]], 'press #1 "Save"\ndone "Saved."'], run: (a, c) => ({ code: 0, out: '1 done: x\n\n' + (c.ran.length === 1 ? WIN('Save as', 'button "Save"') : LIST) }) }); c.ask('press file and then save'); await c.over(); out.moved = { ...pick(c), lists: c.lists };
  c = world({ answers: ['press #1 "File"', 'press #1 "File"'], run: () => ({ code: 1, out: '1 failed: nothing named "File" in Notepad\n\n' + LIST }) }); c.ask('press file'); await c.over(); out.missed = pick(c);
  c = world({ answers: ['press #4 "Bold"\npress #1 "File"'], run: () => ({ code: 3, out: '1 stopped: you took the mouse back. Nothing more' }) }); c.ask('press bold'); await c.over(); out.hands = pick(c);
  c = world({ answers: ['defer "needs the web"'] }); c.ask('press bold'); await c.over(); out.defer = pick(c); c.J.emit('harness', { k: 'end' }); out.defer.timed = c.lines[0];
  c = world({ answers: ['done "I sent it."'] }); c.ask('press bold'); await c.over(); out.claim = pick(c);
  c = world({ answers: ['press #4 "Bold"'], judge: () => ({ ok: false, why: 'broken' }) }); c.ask('press bold'); await c.over(); out.guard = pick(c);
  c = world({ answers: Array.from({ length: 12 }, (_, i) => (i % 2 ? 'press #4 "Bold"' : 'press #1 "File"')) }); c.ask('press file'); await c.over(); out.limit = pick(c);
  c = world({ answers: Array(8).fill('press #1 "File"') }); c.ask('press file'); await c.over(); out.again = { ...pick(c), third: c.prompts[2] };
  // a window that tells only of its frame: a picture, and a click at a point of it, by name
  const BARE = 'Game - Chess (3 of 3)\n1 button "Minimize"\n2 button "Maximize"\n3 button "Close"', pic = P.data('p.jpg'), PIC = () => { fs.writeFileSync(pic, 'JPG'); return 'Game - Chess\npicture: ' + pic + ' 1000x700'; };
  c = world({ lists: [BARE], get pic() { return PIC(); }, answers: ['click 100 200 "Play"\ndone "Playing."'], run: () => ({ code: 0, out: '1 done: clicked "Play"\n\n' + BARE + '\n' + PIC() }) }); c.ask('click the play button'); await c.over(); await sleep(50); out.pic = { ...pick(c), first: c.prompts[0], left: fs.existsSync(pic) }; try { fs.unlinkSync(pic); } catch {}
  c = world({ lists: [BARE], get pic() { return PIC(); }, answers: ['click 100 200 "Play"\ndone "Playing."', 'defer "it does not react"'], run: () => ({ code: 0, out: '1 done: clicked "Play" (nothing in the window looks different)\n\n' + BARE + '\n' + PIC() }) }); c.ask('click the play button'); await c.over(); out.dead = { ...pick(c), second: c.prompts[1] };
  c = world({ answers: ['look', 'click 100 200 "Play"\ndone "Playing."'], get pic() { return PIC(); }, run: () => ({ code: 0, out: '1 done: clicked "Play"\n\n' + LIST }) }); c.ask('click the play button'); await c.over(); out.asksStages = stages().slice(-1)[0] || null; out.asks = { ...pick(c), looks: c.looks };
  // the app he names is put in front before the planner is asked; one that has no window is opened, and waited for
  const front = (has) => (a, c) => (a[1] === 'front' ? (has || a.includes('--wait') ? { code: 0, out: WIN('Calc', 'button "Seven"') } : { code: 1, out: 'No window of it is open.' }) : a[1] === 'open' ? { code: 0, out: 'opened' } : { code: 0, out: '1 done: x\n\n' + WIN('Calc', 'button "Seven"') });
  c = world({ answers: ['press #1 "Seven"\ndone "Seven it is."'], run: front(true) }); c.ask('In the Calculator app, press 7'); await c.over(); out.place = { ...pick(c), lists: c.lists || 0 };
  c = world({ answers: ['open "Calculator"', 'press #1 "Seven"\ndone "Seven it is."'], run: front(false) }); c.ask('In the Calculator app, press 7'); await c.over(); out.unopened = { ...pick(c), first: c.prompts[0] };
  c = world({ answers: ['press #1 "Seven"\ndone "Seven it is."'], run: front(false) }); c.ask('open Calculator and press 7'); await c.over(); out.opens = pick(c);
  c = world({ answers: ['press #1 "File"\ndone "Opened."'] }); c.ask('open the File menu and then close it'); await c.over(); out.menuOpen = pick(c);
  c = world({ answers: ['key escape\ndone "Closed."'], run: () => ({ code: 1, out: 'No window with the title "Untitled" is open. Windows now: Notepad - Other' }) }); c.ask('press escape in the menu'); await c.over(); out.refused = pick(c);
  // a field that does not hold what was typed into it: no "done", another look
  const BOX = (v) => 'Chrome - Page (2 of 2)\n1 edit "City" = "' + v + '"\n2 button "Go"'; let tries = 0;
  c = world({ lists: [BOX('Oslo'), BOX('Oslo')], answers: ['fill #1 "City" = "Rome"\ndone "City is Rome now."', 'fill #1 "City" = "Rome"\ndone "Now it is Rome."'], run: () => ({ code: 0, out: '1 done: x\n2 done: x\n3 done: x\n\n' + BOX(++tries > 1 ? 'Rome' : 'Oslo') }) }); c.ask('put Rome in the City field'); await c.over(); out.filled = pick(c);
  // a figure it could not have seen is not told: the window is looked at again first
  const SUM = (d) => 'Calc - Calc (1 of 1)\n1 button "Equals"\nIts headings: "Display is ' + d + '"';
  c = world({ lists: [SUM('0')], answers: ['press #1 "Equals"\ndone "That makes 72."', 'done "That makes 45."'], run: () => ({ code: 0, out: '1 done: x\n\n' + SUM('45') }) }); c.ask('press the equals button'); await c.over(); out.sum = pick(c);
  // one key: no planner asked
  c = world({ answers: [], run: () => ({ code: 0, out: '1 done: pressed ctrl+plus' }) }); c.ask('zoom in'); await c.over(); out.key = pick(c);
  // a press the tool holds (it saw the dialog): asked, once, and not done without the yes
  let held = false; c = world({ answers: ['press "OK"'], run: () => { held = true; return { code: 2, out: '1 failed: button "OK" would delete, and that waits for their spoken yes. Say ...' }; } }); c.ask('press ok'); await c.over(); out.dialog = pick(c);
  // stop, and something else said, while it works
  let hold; c = world({ answers: ['press #4 "Bold"\npress #1 "File"\npress #2 "Search"'], run: (a, c) => new Promise((r) => { hold = () => r({ code: -1, out: '' }); }) }); c.ask('press bold'); await until(() => c.ran.length); c.ask('stop'); out.stop = { active: c.J.pilot.active(), killed: c.killed }; hold(); await sleep(50); Object.assign(out.stop, pick(c));
  c = world({ answers: ['press #4 "Bold"'], run: () => new Promise((r) => { hold = () => r({ code: -1, out: '' }); }) }); c.ask('press bold'); await until(() => c.ran.length); c.J.s.lastSubmit = 0; c.ask('tell me about the weather today'); hold(); await sleep(50); out.other = pick(c);
  c = world({ answers: ['press #4 "Bold"'] }); c.J.s.viaApi = Date.now(); c.J.submit('press the Bold button'); await sleep(30); out.api = { made: c.made, sent: c.sent.length };
  // ---- the real guard: "Send" waits for a yes he SAID ----
  const R = { real: true, answers: ['press #3 "Send"\ndone "Sent."'] };
  const wait = (c) => until(() => c.J.pilot.waiting(), 8000);
  c = world(R); c.ask('press the send button'); await wait(c); out.held = { waiting: c.J.pilot.waiting(), ran: c.ran.length, said: c.said.slice() }; c.J.s.lastSubmit = 0; c.ask('yes', true); await c.over(); await sleep(50); out.tapped = pick(c);
  c = world(R); c.ask('press the send button'); await wait(c); c.J.s.lastSubmit = 0; const no = c.hear('what is the time in Tokyo'); c.ask('what is the time in Tokyo'); await sleep(50); out.else_ = { ...pick(c), took: no, active: c.J.pilot.active() };
  c = world(R); c.ask('press the send button'); await wait(c); const yes = c.hear('yes, go ahead'); await c.over(); out.yes = { ...pick(c), took: yes };
  c = world(R); c.ask('press the send button'); await wait(c); c.hear('no thanks'); await c.over(); await sleep(30); out.no = pick(c);
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ crashed: String(e && e.stack || e) })); process.exit(0); });
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-pilot-")
    env = {**{k: v for k, v in os.environ.items() if k not in MARKS}, "NOTSKYNET_HOME": home, "NOTSKYNET_SIGN_PUB": spoken.PUB}
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=180, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
        assert "crashed" not in o, o["crashed"]
    except Exception as e:
        check("the pilot runs", False, (str(e) + r.stdout + r.stderr)[-900:])
        return
    W = ["--window", "Untitled", "--app", "Notepad"]
    check("switched off (\"screenPilot\": \"main\"): no session of it, and the request goes to the conversation", o["off"] == {"made": 0, "sent": ["press the Bold button"]}, str(o["off"]))
    # 16 Dec 2026: he asked for one way of working on the screen, not two: the pilot is it unless it is switched off
    check("with nothing set, the pilot takes the order: it is the way the screen is worked on", o["unset"]["ran"] >= 1 and o["unset"]["sent"] == [], str(o["unset"]))
    s = o["stream"]
    check("the first line is carried out while the second is still being written", s["ran"][0] == ["do", "press 'Bold'", *W] and s["at"][0] < 25, str([s["ran"], s["at"]]))
    check("...and the rest in order, then one line is said and the conversation is not troubled", s["ran"][1][1] == "focus 'Search'" and s["said"] == ["Bold is on."] and s["sent"] == [], str(s))
    check("the session has no tool and is told only of the window", s["args"][s["args"].index("--tools") + 1] == "" and s["args"][s["args"].index("--model") + 1] == "haiku" and 'button "Bold"' in s["prompt"] and len(s["prompt"]) < 600, str(s["prompt"]))
    t = s["timed"] or {}
    check("the request's line of times has the pilot's", t.get("pilot") is True and t.get("pilot_turns") == 1 and t.get("pilot_steps") == 2 and t.get("handed_back") is False and isinstance(t.get("first_action_ms"), int) and t["end_ms"] >= t["first_action_ms"], str(t))
    # 21 Dec 2026: to make the screen pilot faster it must be known where its time goes; a request's line of times had
    # its first action and its end, and nothing of what lay between (the trace is off by default: it holds names)
    sg = s.get("stages") or {}
    check("each pilot request leaves one line of where its time went", sg.get("turns") == 1 and sg.get("steps") == 2 and sg.get("list_n") == 1 and sg.get("plan_n") == 1 and sg.get("guard_n") == 2 and (sg.get("run") or {}).get("do", {}).get("n") == 2, str(sg))
    check("...whose parts are in order and add up to no more than the whole", isinstance(sg.get("plan_line_ms"), int) and 0 <= sg["plan_first_ms"] <= sg["plan_line_ms"] <= sg["plan_ms"] and sg["total_ms"] >= sg["first_action_ms"] >= 0 and sg["list_ms"] + sg["plan_ms"] + sg["guard_ms"] <= sg["total_ms"] + 5, str(sg))
    check("...in numbers and kinds only: no name, no words", not any(w in json.dumps(sg) for w in ("Bold", "Search", "Notepad", "Untitled")), str(sg))
    ak = o.get("asksStages") or {}
    check("...and a picture is counted apart", ak.get("look_n") == 1 and ak.get("eyes") is True and ak.get("plan_n") == 2, str(ak))
    check("every command that acted was judged first", all(len(o[k]["judged"]) >= len(o[k]["ran"]) for k in ("stream", "type", "late", "moved", "missed", "hands", "limit")), "")
    ty = o["type"]
    check("typed text goes in one batch with what follows it", [x[1] for x in ty["ran"]][-1].endswith("type 'secret words'; key tab"), str(ty["ran"]))
    check("...and is in no note, log or line of times", "secret words" not in json.dumps([ty["logs"], ty["timed"]]) and ty["next"].count("secret words") == 1 and "typed 12 characters" in ty["next"] and ty["next"].endswith("what did you do"), ty["next"])
    check("where Enter sends, one that comes after the text's own batch is not pressed: handed back", not any("enter" in x[1] for x in o["late"]["ran"]) and len(o["late"]["sent"]) == 1 and "Enter" in o["late"]["sent"][0], str(o["late"]))
    check("...in any other window it is a key like the rest", o["lateElsewhere"]["ran"][-1][1] == "key enter" and o["lateElsewhere"]["said"] == ["Searched."], str(o["lateElsewhere"]))
    m = o["moved"]
    check("another window came up: nothing written for the old list is done there", [x[1] for x in m["ran"]] == ["press 'File'", "press 'Save'"] and m["ran"][1][3] == "Save as" and m["said"] == ["Saved."], str(m["ran"]))
    check("...and the list the batch brought back is used, with no second look", m["lists"] == 1, str(m["lists"]))
    check("not found twice: handed back, with the words he said", len(o["missed"]["ran"]) == 2 and len(o["missed"]["sent"]) == 1 and o["missed"]["sent"][0].startswith("press file"), str(o["missed"]))
    h = o["hands"]
    check("the mouse taken back: it stops there, says so, and nothing goes on elsewhere", len(h["ran"]) == 1 and h["said"] == ["Stopped, you have the mouse."] and h["sent"] == [], str(h))
    d = o["defer"]
    check("what is not for it goes to the conversation with a word to look before it answers", d["ran"] == [] and len(d["sent"]) == 1 and d["sent"][0].startswith("press bold [This is about their screen as it is now.") and "look before you say" in d["sent"][0] and not any("needs the web" in x for x in d["said"]), str(d))
    check("...on one line of times, whose clock began when he asked", (d["timed"] or {}).get("handed_back") is True and d["timed"]["how"] == "voice" and d["timed"]["session_ms"] >= 5, str(d["timed"]))
    check("a 'done' with nothing done is not said", not any("sent" in x for x in o["claim"]["said"]) and len(o["claim"]["sent"]) == 1, str(o["claim"]))
    check("a guard that does not clearly say yes is a no", o["guard"]["ran"] == [] and o["guard"]["sent"] == [] and len(o["guard"]["said"]) == 1, str(o["guard"]))
    # (16 Dec 2026: ten, where there were six; real tasks ran out of turns at six)
    check("ten turns and no more", len(o["limit"]["ran"]) == 10 and len(o["limit"]["sent"]) == 1 and "pressed menu File" in o["limit"]["sent"][0], str(o["limit"]))
    ag = o["again"]
    check("the same answer to the same window: told once, handed over at the third", len(ag["ran"]) == 3 and len(ag["sent"]) == 1 and "changed nothing" in ag["sent"][0] and "do something else" in ag["third"], str(ag))
    pc = o["pic"]
    img = pc["first"][0] if isinstance(pc["first"], list) else {}
    check("a window that tells only of its frame is shown as a picture, once, and its file is removed", img.get("type") == "image" and img["source"]["data"] == "SlBH" and not pc["left"], str(pc["first"])[:300])
    check("...and what is there is clicked at its point, by name", pc["ran"][0][1] == "click 100,200 'Play'" and pc["said"] == ["Playing."] and pc["sent"] == [], str(pc["ran"]))
    dd = o["dead"]
    check("a click that changed nothing is not called done", "Playing." not in dd["said"] and len(dd["sent"]) == 1 and "looks different" in json.dumps(dd["second"]), str(dd))
    check("the planner may ask for the picture", o["asks"]["looks"] == 1 and o["asks"]["ran"][0][1] == "click 100,200 'Play'", str(o["asks"]))
    pl, op = o["place"], o["opens"]
    check("the app he names is in front before the planner is asked: one answer, no second look", [x[0] for x in pl["ran"]] == ["front", "do"] and pl["prompts"] == 1 and pl["lists"] == 0 and pl["said"] == ["Seven it is."], str(pl))
    check("an app with no window is opened, its window waited for, and every one of those commands judged", [x[0] for x in op["ran"]] == ["front", "open", "front", "do"] and "--wait" in op["ran"][2] and len(op["judged"]) == 4 and op["said"] == ["Seven it is."], str(op))
    # 21 Dec 2026: "Open Notepad and type ..." spent a whole answer of the planner's (about a second) on writing open "Notepad":
    # an app they say to open is opened before the planner is asked, as "In Notepad, ..." was brought to the front
    check("'open Calculator and ...': opened before the planner is asked, so one answer does it all", op["prompts"] == 1, str(op))
    mo = o["menuOpen"]
    check("...but 'open the File menu and ...' is no app: nothing is brought or opened for it", [x[0] for x in mo["ran"]] == ["do"] and mo["said"] == ["Opened."], str(mo))
    # 21 Dec 2026: twice in the benchmark a lone key or typed text came back from the tool with no step reported, and the
    # conversation was told only "the tool refused it", so neither it nor the log said why
    rf = o["refused"]
    check("a command the tool turned down is handed back with what the tool said", len(rf["sent"]) == 1 and "No window with the title" in rf["sent"][0], str(rf))
    un = o["unopened"]
    check("an app he names that is not open: the planner is told so, opens it and goes on", "Calculator has no window" in un["first"] and [x[0] for x in un["ran"]] == ["front", "front", "open", "front", "do"] and un["said"] == ["Seven it is."], str(un))
    fl = o["filled"]
    check("a field that does not hold the text is not called done: it is tried again, and then said", len(fl["ran"]) == 2 and fl["said"] == ["Now it is Rome."], str(fl))
    check("a result it could not have seen is not told", o["sum"]["said"] == ["That makes 45."] and len(o["sum"]["ran"]) == 1, str(o["sum"]))
    k = o["key"]
    check("what one key does is done without asking the planner", k["prompts"] == 0 and k["ran"] == [["do", "key ctrl+plus"]] and len(k["judged"]) == 1 and k["said"] == ["Done."], str(k))
    dg = o["dialog"]
    check("a press the tool holds is judged once more and tried once more at most", len(dg["ran"]) == 2 and len(dg["judged"]) == 2 and "Done." not in dg["said"], str(dg))
    st = o["stop"]
    check("'stop' ends it at once, the tool at work too, and nothing follows", st["active"] is False and st["killed"] is True and len(st["ran"]) == 1 and st["said"] == [] and st["sent"] == [], str(st))
    check("something else said: it ends and the mind gets his words", len(o["other"]["ran"]) == 1 and len(o["other"]["sent"]) == 1 and o["other"]["sent"][0].endswith("tell me about the weather today"), str(o["other"]))
    check("what is posted to the app is not for it", o["api"] == {"made": 0, "sent": 1}, str(o["api"]))
    check("the real guard holds Send: nothing is pressed, and the app asks, once", o["held"]["waiting"] is True and o["held"]["ran"] == 0 and len(o["held"]["said"]) == 1 and o["held"]["said"][0].startswith("Press Send"), str(o["held"]))
    check("a TAPPED yes presses nothing", o["tapped"]["ran"] == [] and ["user", "yes", "tap"] in o["tapped"]["turns"] and "Sent." not in o["tapped"]["said"], str(o["tapped"]))
    check("a no presses nothing, and is in the record as his word", o["no"]["ran"] == [] and ["user", "no thanks", ""] in o["no"]["turns"] and o["no"]["sent"] == [], str(o["no"]))
    check("anything else is a new request, and the press is dropped", o["else_"]["ran"] == [] and o["else_"]["took"] is False and o["else_"]["active"] is False and len(o["else_"]["sent"]) == 1, str(o["else_"]))
    y = o["yes"]
    check("a yes he SAID lets that one command through", y["took"] is True and [x[1] for x in y["ran"]] == ["press 'Send'"] and y["said"][-1] == "Sent." and y["sent"] == [], str(y))
    g = subprocess.run([sys.executable, "-c", "import notskynet_paths; import screenrisk as R; g = R.grant(); print(bool(g), bool(g and g.covers('Send')), bool(g and g.covers('Pay')))"], capture_output=True, text=True, timeout=30,
                       env={**env, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")})
    check("...and the tool itself finds that same yes, for Send and nothing else", g.stdout.split() == ["True", "True", "False"], g.stdout + g.stderr[-300:])
    src = open(os.path.join(ROOT, "app", "core", "mind", "pilot.js"), encoding="utf-8").read()
    act, alone = src.split("async act(steps, table, again)")[1], src.split("async judged(argv)")[1].split("async bring(")[0]
    check("two places start a tool that acts, and each asks the guard before", src.count("this.io.run(") == 2 and act.index("this.io.judge(") < act.index("this.io.run(c.argv") and alone.index("this.io.judge(") < alone.index("this.io.run(argv"), "")
    main = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8-sig").read().replace("\r\n", "\n")
    check("it is part of the app", "'../../mind/lane',\n  '../../mind/pilot'," in main, "")
