"""23 Nov 2026: he spoke only once a whole answer had been written (the session's log gives a message when it is
complete). Claude Code can also be run as a streaming session (the same program, JSON lines in and out): every word
arrives as it is written, so he says the first sentence while the rest is still coming, and "stop" is answered at
once. Trialled the same day with hooks, skills, connectors and the Chrome tools. It is a mode of the Claude Code
harness ("stream": true), with the terminal session as the default and as the fallback. The fixture is a real
session recorded during the trial (tests/fixtures/stream-session.jsonl): a plain answer, then a tool call with narration."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def node(js, *args, env=None):
    r = subprocess.run(["node", "-e", js, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-400:]


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

    # ---- the session's messages become the events the app knows ----
    o, err = node(r"""const ST = require('./app/features/models/claude-code/stream'), fs = require('fs');
const m = new ST.StreamMapper(), ev = [];
for (const l of fs.readFileSync('tests/fixtures/stream-session.jsonl', 'utf8').split('\n').filter(Boolean)) ev.push(...m.feed(JSON.parse(l)));
const turns = [[]]; for (const e of ev) { turns[turns.length - 1].push(e); if (e.k === 'end') turns.push([]); }
const shape = (t) => t.filter((e) => e.k !== 'usage' && e.k !== 'writing').map((e) => e.k === 'text' ? (e.partial ? 'p' : e.final ? 'F' : 'n') : e.k === 'tool' ? 'T:' + e.name : e.k);
const t1 = turns[0], t2 = turns[1];
const parts1 = t1.filter((e) => e.partial), fin1 = t1.find((e) => e.k === 'text' && e.final);
console.log(JSON.stringify({ n: turns.length - 1, s1: shape(t1), s2: shape(t2), grows: parts1.every((p, i) => !i || p.text.startsWith(parts1[i - 1].text)),
  sameId: parts1.every((p) => p.id === fin1.id), finIsWhole: fin1.text.startsWith(parts1[parts1.length - 1].text.slice(0, 40)),
  usage: ev.filter((e) => e.k === 'usage').every((e) => e.tokens > 1000), tool: t2.find((e) => e.k === 'tool').input.command,
  helper: new ST.StreamMapper().feed({ type: 'assistant', parent_tool_use_id: 'x', message: { id: 'a', content: [{ type: 'text', text: 'a helper talking' }] } }).length,
  err: new ST.StreamMapper().feed({ type: 'result', subtype: 'error', is_error: true, result: 'credit balance too low' }) }));""")
    if o is None:
        check("the stream mapper ran", False, err)
    else:
        check("a plain answer: its text as it grows, then the whole of it as the answer, then the end",
              o["n"] == 2 and o["s1"][0] == "p" and o["s1"][-2:] == ["F", "end"] and set(o["s1"][:-2]) == {"p"}, str(o["s1"]))
        check("the growing text and the finished answer are one block (so nothing is said twice)", o["grows"] and o["sameId"] and o["finIsWhole"], "")
        check("a tool call: what he wrote before it is narration, the answer after it is final",
              "n" in o["s2"] and o["s2"].index("n") < len(o["s2"]) - 1 and o["s2"][-2:] == ["F", "end"] and o["s2"].count("T:Bash") == 2 and "echo" in o["tool"], str(o["s2"]))
        check("the session's size is reported with each call", o["usage"], "")
        check("a helper's own words are not his", o["helper"] == 0, "")
        check("a failed request is said like any API error", o["err"][0]["text"].startswith("API Error: credit balance") and o["err"][-1]["k"] == "end", str(o["err"]))

    # ---- he speaks sentence by sentence, and never twice ----
    home = tempfile.mkdtemp(prefix="assistant-stream-")
    o, err = node(r"""const fs = require('fs');
const ST = require('./app/features/models/claude-code/stream');
function make(extra) {
  const h = {}, said = [], record = [], parts = [];
  const J = { L: require('./app/core/engine/run/local'), settings: {}, s: { thinking: true, turnOpen: true, lastUserText: 'why is the sky blue' },
    P: { person: () => ({ He: 'They', s: '' }) }, log: () => {}, send: () => {}, setStatus: () => {}, setThinking: () => {}, hush: () => {}, tellEar: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { if (e === 'said') record.push(a.text); if (e === 'reply:part') parts.push(a); (h[e] || []).forEach((f) => f(a)); },
    say: (t, o) => { said.push([t, o && o.part ? 'part' : 'whole']); if (!(o && o.part)) record.push(t); },
    harness: { handleError: () => false }, lastRequest: () => ({}), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null, ...extra };
  require('./app/core/mind/replies')(J);
  return { J, h, said, record, parts, feed: (ev) => h.harness.forEach((f) => f(ev)) };
}
const lines = fs.readFileSync('tests/fixtures/stream-session.jsonl', 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l));
const A = make({}); const m = new ST.StreamMapper(); let firstSaidBeforeFinal = false, finalSeen = false;
A.h.request.forEach((f) => f({ text: 'x' }));
for (const l of lines) for (const ev of m.feed(l)) {
  if (ev.k === 'text' && ev.final && !finalSeen) { finalSeen = true; firstSaidBeforeFinal = A.said.length > 0; }
  A.feed(ev); if (ev.k === 'end') { A.h['turn:end'].forEach((f) => f()); }
}
const text1 = lines.filter((l) => l.type === 'assistant' && l.message.content[0].type === 'text')[0].message.content[0].text;
// an overview is waiting to present the answer: nothing is said early
const B = make({ heldOverview: () => true }); const m2 = new ST.StreamMapper(); let early = 0;
B.h.request.forEach((f) => f({ text: 'x' }));
for (const l of lines.slice(0, 40)) for (const ev of m2.feed(l)) { if (ev.partial) { B.feed(ev); early = B.said.length; } }
// he cut in: nothing more is said
const C = make({}); const m3 = new ST.StreamMapper(); C.h.request.forEach((f) => f({ text: 'x' })); let n = 0, afterCut = 0;
let cutTurnTotal = null;
for (const l of lines) for (const ev of m3.feed(l)) { C.feed(ev); if (ev.partial && ++n === 1) { C.h.addressed.forEach((f) => f({ barge: true })); afterCut = C.said.length; } if (ev.k === 'end' && cutTurnTotal === null) cutTurnTotal = C.said.length; }
// what the swarm found (23 Nov 2026): streamed, he must say exactly what he would say of the finished answer
const feedAll = (X, text, final, id, step = 7) => { for (let i = step; i < text.length; i += step) X.feed({ k: 'text', text: text.slice(0, i), final: false, partial: true, id }); X.feed({ k: 'text', text, final, id }); };
const plainOf = (text, final, user) => { const X = make({}); X.J.s.lastUserText = user; X.h.request.forEach((f) => f({ text: user })); X.feed({ k: 'text', text, final, id: 'p' }); return X.said.map((x) => x[0]).join(' '); };
const streamOf = (text, final, user) => { const X = make({}); X.J.s.lastUserText = user; X.h.request.forEach((f) => f({ text: user })); feedAll(X, text, final, 's'); return X.said.map((x) => x[0]).join(' '); };
const T1 = 'Arsenal won two nil at home. Chelsea won two nil at home. Spurs lost.';
const like = { plain: plainOf(T1, true, 'how did they do'), stream: streamOf(T1, true, 'how did they do') };
const T2 = Array.from({ length: 20 }, (_, i) => `Point number ${i + 1} is about a different thing called topic${i} and it goes on for a good few words here.`).join(' ');
const long = { plain: plainOf(T2, true, 'why is the sky blue'), stream: streamOf(T2, true, 'why is the sky blue'), routinePlain: plainOf(T2, true, 'open spotify'), routineStream: streamOf(T2, true, 'open spotify') };
const T3 = 'Here are the scores.\n\n| Team | Pts |\n|---|---|\n| A | 3 |\n\nArsenal lead by two. City play tomorrow.';
const T4 = 'Checking the fixtures now.\n\nPlan:\n1. Read the config.\n2. Check the logs.';
const narr = { tablePlain: plainOf(T3, false, 'scores'), tableStream: streamOf(T3, false, 'scores'), planPlain: plainOf(T4, false, 'x'), planStream: streamOf(T4, false, 'x') };
const T5 = 'Run this command now.\n\n`git commit -m "fix. it. now" file.js`\n\nThen push it. Done.';
const code = { plain: plainOf(T5, true, 'how do i commit'), stream: streamOf(T5, true, 'how do i commit') };
// "stop": the half-written rest is not said, by the app or by the session's mapper; the next request speaks again
const E = make({}); E.h.request.forEach((f) => f({ text: 'a story' }));
E.feed({ k: 'text', text: 'Once there was a keeper. He lit the lamp every night. And then', final: false, partial: true, id: 's1' });
const beforeStop = E.said.length; E.h.cancelled.forEach((f) => f());
E.feed({ k: 'text', text: 'Once there was a keeper. He lit the lamp every night. And then one evening a storm came.', final: true, id: 's1' });
const afterStop = E.said.length; E.h.request.forEach((f) => f({ text: 'next' })); E.feed({ k: 'text', text: 'Back.', final: true, id: 's2' });
const m4 = new ST.StreamMapper(); m4.feed({ type: 'stream_event', event: { type: 'message_start', message: { id: 'x' } } });
m4.feed({ type: 'stream_event', event: { type: 'content_block_start', index: 0, content_block: { type: 'text' } } });
m4.feed({ type: 'stream_event', event: { type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'Half a sentence that was' } } });
m4.feed({ type: 'assistant', message: { id: 'x', content: [{ type: 'text', text: 'Half a sentence that was' }] } });
const stopped = m4.feed({ type: 'result', subtype: 'error_during_execution', is_error: true }).map((e) => e.k);
const stop = { beforeStop, afterStop, again: E.said.length, stopped };
// an answer that is only a number is still an answer (23 Nov 2026: "81." was never said)
const D = make({}); D.h.request.forEach((f) => f({ text: 'how many' })); D.feed({ k: 'text', text: '81.', final: true, id: 'n1' });
console.log(JSON.stringify({ said: A.said, record: A.record, firstSaidBeforeFinal, text1, parts: A.parts.length, early, afterCut, cutTotal: cutTurnTotal, nextTurnSpoke: C.said.length > cutTurnTotal, number: D.said, stop, like, long, narr, code }));""",
                  env={**os.environ, "NOTSKYNET_HOME": home})
    if o is None:
        check("streamed speech ran", False, err)
        return
    said = [t for t, _ in o["said"]]
    words = lambda s: [w.strip(".,`'\"").lower() for w in s.split() if w.strip(".,`'\"")]
    first_answer = " ".join(t for t, _ in o["said"]).lower()
    check("he starts speaking before the answer is finished", o["firstSaidBeforeFinal"] and o["said"][0][1] == "part", str(o["said"][:2]))
    spoken1, n1 = [], 0
    for t in said:                                   # the sentences of the first answer, in order
        if n1 < len(words(o["text1"])):
            spoken1.append(t); n1 += len(words(t))
    check("every sentence of the answer is said, once and in order", words(" ".join(spoken1)) == words(o["text1"]), f"{spoken1} | {o['text1']}")
    check("nothing is said twice across the whole exchange", len(said) == len(set(s.lower() for s in said)), str(said))
    check("the record gets an answer as one line, not a line per sentence", any(len(r.split()) > 12 for r in o["record"]) and len(o["record"]) <= len(said), str(o["record"]))
    check("when an overview or a walkthrough will present the answer, nothing is said early", o["early"] == 0, "")
    check("after he cuts in, nothing more of that answer is said", o["cutTotal"] == o["afterCut"], f"{o['afterCut']} -> {o['cutTotal']}")
    check("an answer that is only a number is said", o["number"] == [["81.", "whole"]], str(o["number"]))
    check("and the next request speaks again", o["nextTurnSpoke"] is True, "")
    check("two similar sentences of one answer are both said, streamed as when spoken whole", o["like"]["stream"] == o["like"]["plain"] and "Chelsea" in o["like"]["stream"], str(o["like"]))
    check("a streamed answer stops where the finished one would be cut (the length that fits the question)",
          o["long"]["stream"] == o["long"]["plain"] and o["long"]["routineStream"] == o["long"]["routinePlain"], f'{len(o["long"]["stream"])} vs {len(o["long"]["plain"])}; {len(o["long"]["routineStream"])} vs {len(o["long"]["routinePlain"])}')
    check("of a narration only its first paragraph is said, streamed or not (never the table or the plan after it)",
          o["narr"]["tableStream"] == o["narr"]["tablePlain"] == "Here are the scores." and o["narr"]["planStream"] == o["narr"]["planPlain"] == "Checking the fixtures now.", str(o["narr"]))
    check("code in the answer is not read out while it is still being written", o["code"]["stream"] == o["code"]["plain"], str(o["code"]))
    st = o["stop"]
    check("after \"stop\" nothing more of that answer is said (the session's interrupted rest included), and the next request speaks",
          st["beforeStop"] == 2 and st["afterStop"] == 2 and st["again"] == 3 and st["stopped"] == ["end"], str(st))

    # ---- the session itself: requests in, "stop" as a message, the terminal session as the fallback ----
    o, err = node(r"""const ST = require('./app/features/models/claude-code/stream'); const { EventEmitter } = require('events');
const wrote = []; const fake = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.stdin = { write: (s) => wrote.push(JSON.parse(s)), end: () => {} }; p.pid = 0; return p; };
let child; const events = []; let exited = null;
const s = new ST.StreamSession({ exe: 'x', args: [], env: {}, cwd: '.', log: () => {}, onEvent: (e) => events.push(e.k), onExit: (c) => { exited = c; }, spawn: () => (child = fake()) });
s.start(); s.send('line one\nline two'); s.interrupt();
child.stdout.emit('data', '{"type":"system","subtype":"init","session_id":"abc"}\n{"type":"result","subtype":"success"}\n');
const alive = s.alive(); child.emit('exit', 3);
console.log(JSON.stringify({ wrote, events, sid: s.sid, alive, after: s.alive(), exited, args: ST.STREAM_ARGS }));""")
    if o is None:
        check("the stream session ran", False, err)
    else:
        check("a request is handed over whole (its lines kept), and 'stop' is a message to the session",
              o["wrote"][0]["message"]["content"] == "line one\nline two" and o["wrote"][1]["request"]["subtype"] == "interrupt", str(o["wrote"]))
        check("the app hears the request, its end, and the session ending", o["events"] == ["user", "end"] and o["sid"] == "abc" and o["alive"] and not o["after"] and o["exited"] == 3, str(o))
        check("it is the same program in its streaming mode, with the Chrome tools", all(a in o["args"] for a in ("-p", "stream-json", "--include-partial-messages", "--chrome")), str(o["args"]))
    ix = src("app", "features", "models", "claude-code", "index.js")
    check("it is chosen by setting, and falls back to the terminal session if it will not stay up",
          "opts().stream === true && !run(J).noStream" in ix and "++run(J).streamFails >= 2" in ix and "back to the terminal session" in ix and "[...ST.STREAM_ARGS, ...args]" in ix, "")
    check("stop and the request go to whichever session is running", "if (stream) stream.interrupt(stop); else if (term) term.write('\\x1b')" in ix and "if (!stream.send(text, words)) { J.queueRequest(text); J.restartHarness(" in ix, "")
    o, err = node(r"""const ST = require('./app/features/models/claude-code/stream'); const { EventEmitter } = require('events');
const ev = (m) => new ST.StreamMapper();
const feed = (lines) => { const m = new ST.StreamMapper(), out = []; for (const l of lines) out.push(...m.feed(l)); return out.filter((e) => e.k !== 'usage' && e.k !== 'writing').map((e) => e.k === 'text' ? [e.final ? 'F' : e.partial ? 'p' : 'n', e.text] : [e.k]); };
const S = (e) => ({ type: 'stream_event', event: e });
const two = feed([S({ type: 'message_start', message: { id: 'm' } }), S({ type: 'content_block_start', index: 0, content_block: { type: 'text' } }),
  S({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'First part' } }), S({ type: 'content_block_stop', index: 0 }),
  S({ type: 'content_block_start', index: 2, content_block: { type: 'text' } }), S({ type: 'content_block_delta', index: 2, delta: { type: 'text_delta', text: 'Second part' } }),
  S({ type: 'content_block_stop', index: 2 }), S({ type: 'message_delta', delta: { stop_reason: 'end_turn' } }), { type: 'result', subtype: 'success' }]);
const errAfter = feed([{ type: 'assistant', message: { id: 'a', content: [{ type: 'text', text: 'Let me check.' }, { type: 'tool_use', id: 't', name: 'Bash', input: {} }] } },
  { type: 'result', subtype: 'error_max_turns', is_error: true, result: 'usage limit reached' }]);
// a stopped turn's end arriving after the next request was sent ends nothing
const wrote = []; const fake = () => { const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stdout.setEncoding = () => {}; p.stderr = new EventEmitter(); p.stdin = { write: (s) => wrote.push(s), end: () => {}, writable: true }; p.pid = 0; return p; };
let child; const evs = [];
const s = new ST.StreamSession({ exe: 'x', args: [], env: {}, cwd: '.', log: () => {}, onEvent: (e) => evs.push(e.k), onExit: () => {}, spawn: () => (child = fake()) });
s.start(); s.send('a story'); s.interrupt(); s.send('what time is it');
child.stdout.emit('data', '{"type":"result","subtype":"error_during_execution","is_error":true}\n');
const afterLate = evs.slice();
child.stdout.emit('data', 'null\n{"type":"result","subtype":"success"}\n');
// a character split across two chunks; a closed input; output after stop
const s2 = new ST.StreamSession({ exe: 'x', args: [], env: {}, cwd: '.', log: () => {}, onEvent: () => {}, onExit: () => {}, spawn: () => { const p = fake(); p.stdin.writable = false; return p; } });
s2.start(); const closed = s2.send('x');
s.stop(); const n = evs.length; child.stdout.emit('data', '{"type":"result","subtype":"success"}\n');
console.log(JSON.stringify({ two, errAfter, afterLate, final: evs.slice(0, n), closed, afterStop: evs.length - n }));""")
    if o is None:
        check("the stream edge cases ran", False, err)
    else:
        check("two text blocks in one message: the first is narration, the second the answer (the first used to vanish)",
              [x for x in o["two"] if x[0] != "p"] == [["n", "First part"], ["F", "Second part"], ["end"]], str(o["two"]))
        # (14 Dec 2026: a block that ends is handed over whole once more as growing text, tests/cases/first_sentence_sooner.py)
        check("...and the second block's text never comes ahead of the first as narration", [x[1] for x in o["two"][:-1]] == ["First part", "First part", "Second part", "Second part"], str(o["two"]))
        check("an error after a line of narration is still said", any(x[0] == "F" and x[1].startswith("API Error: usage limit") for x in o["errAfter"]), str(o["errAfter"]))
        check("the end of a turn he stopped, arriving after his next request, ends nothing; that request's own end does",
              o["afterLate"] == ["user", "user"] and o["final"] == ["user", "user", "end"], str(o))
        check("a request the session cannot take is reported, not announced; output after stop is nobody's", o["closed"] is False and o["afterStop"] == 0, str(o))
    # ---- words handed over while a turn runs: the session says when it has read them ----
    o, err = node(r"""const ST = require('./app/features/models/claude-code/stream'); const { EventEmitter } = require('events');
const mk = (args) => { const w = { wrote: [], evs: [] }; const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.stdin = { write: (s) => { const m = JSON.parse(s); if (m.type === 'user') w.wrote.push(m); }, end: () => {}, writable: true }; p.pid = 0;
  w.s = new ST.StreamSession({ exe: 'x', args, env: {}, cwd: '.', log: () => {}, onEvent: (e) => w.evs.push(e.k + (e.queued ? ' queued' : '') + (e.more ? ' more' : '') + (e.k === 'text' ? ` ${e.text}` : '')), onExit: () => {}, spawn: () => p }); w.s.start();
  w.line = (m) => p.stdout.emit('data', JSON.stringify(m) + '\n'); w.echo = (i) => w.line({ type: 'user', isReplay: true, uuid: w.wrote[i].uuid }); w.end = (how) => w.line({ type: 'result', subtype: how || 'success' }); return w; };
const A = ST.STREAM_ARGS, out = {}; let w;
w = mk(A); w.s.send('one'); w.echo(0); w.end(); w.s.send('two'); w.echo(1); w.end(); out.plain = w.evs;
w = mk(A); w.s.send('one'); w.echo(0); w.s.send('two'); w.s.send('three'); w.echo(1); w.echo(2); w.end(); out.mid = [w.evs, w.s.busy];
w = mk(A); w.s.send('one'); w.echo(0); w.s.send('two'); w.end(); const busy = w.s.busy; w.echo(1); w.end(); out.after = [w.evs, busy, w.s.busy];
w = mk(A); w.s.send('one'); w.s.send('two'); w.end(); out.none = [w.evs, w.s.busy];
w = mk([]); w.s.send('one'); w.s.send('two'); w.end(); out.off = [w.evs, w.s.busy, w.wrote.some((m) => m.uuid)];
const S = (event) => w.line({ type: 'stream_event', event });
w = mk(A); w.s.send('one'); w.echo(0); S({ type: 'message_start', message: { id: 'm' } }); S({ type: 'content_block_start', index: 0, content_block: { type: 'text' } }); S({ type: 'content_block_delta', index: 0, delta: { type: 'text_delta', text: 'old words' } }); S({ type: 'content_block_stop', index: 0 });
w.s.interrupt(); w.s.send('two'); w.end('error_during_execution'); w.echo(1); const n = w.evs.length;
w.line({ type: 'assistant', message: { id: 'k', content: [{ type: 'tool_use', id: 't', name: 'Bash', input: {} }] } }); w.end(); out.stopped = w.evs.slice(n);
console.log(JSON.stringify(out));""")
    if o is None:
        check("the queued words ran", False, err)
    else:
        check("a request made when nothing runs is simply a request", o["plain"] == ["user", "end", "user", "end"], str(o["plain"]))
        check("words handed over while a turn runs: told when the last of them was read", o["mid"] == [["user", "user queued", "user queued", "read", "end"], False], str(o["mid"]))
        check("...and when the turn ends first, that theirs is next", o["after"] == [["user", "user queued", "end more", "read", "end"], True, False], str(o["after"]))
        check("a session that echoes nothing, or was not asked to, is never waited for", o["none"] == [["user", "user", "end"], False] and o["off"] == [["user", "user", "end"], False, False], str([o["none"], o["off"]]))
        check("what a stopped turn had half written is not said at the start of the next", o["stopped"] == ["tool", "end"], str(o["stopped"]))
    # ---- the panel shows what was asked, and never the notes in front of it: one may hold what was said to somebody else ----
    o, err = node(r"""const { StreamSession } = require('./app/features/models/claude-code/stream'), { EventEmitter } = require('events');
const shown = [], sent = [], p = Object.assign(new EventEmitter(), { stdout: new EventEmitter(), stderr: new EventEmitter(), stdin: { writable: true, write: (s) => sent.push(JSON.parse(s).message.content), end() {} }, pid: 0 });
const s = new StreamSession({ exe: 'x', args: [], env: {}, cwd: '.', log() {}, onEvent() {}, onExit() {}, onOut: (t) => shown.push(t.replace(/\x1b\[\d*m/g, '').trim()), spawn: () => p }); s.start();
s.send('[It was not taken for you: "the key is under the mat".] did you hear me?', 'did you hear me?'); s.send('[They asked what is new.]\nMAIL from Robin: the key is under the mat', ''); s.send('[A note.] the mat');
console.log(JSON.stringify({ shown, whole: sent.every((t) => t.includes('the mat')) }));""")
    check("the panel shows their words as they were handed beside the request, and of the app's own no word, wherever it stands; the session gets it all", o == {"shown": ["> did you hear me?", "> (a note of the app)", "> (a note of the app)"], "whole": True}, str(o) + err)
    sp = src("app", "features", "voice", "speech.js")
    check("a streamed sentence is spoken without its own line in the record", "if (!o.part && !o.wait) J.emit('said', { text })" in sp and sp.count("J.emit('said'") == 1, "")
