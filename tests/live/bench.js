// A live benchmark: asks the running Assistant a fixed list of harmless requests, one after the other, and prints how
// long each took from the line the app writes per request (app/core/mind/timing.js, state/logs/turns.jsonl).
// NOT part of the self-test (tests/selftest.py): it talks to a real, running Assistant and a real model session.
//
// Why (14 Dec 2026): he wants each round of work measured against the one before and against a modern voice
// assistant; the same eight requests, asked the same way, are what makes two rounds comparable.
//
//   node tests/live/bench.js --dry              the plan, and whether it could run (nothing is sent)
//   node tests/live/bench.js                    all of them
//   node tests/live/bench.js --only 4           the fourth only (or --only 1,4,6)
//   node tests/live/bench.js --file my.txt      requests of your own, one per line (# for a comment)
//   --pause 6   seconds between two requests       --timeout 180   seconds to wait for one turn's line
//
// A request the app answers itself (a plain sum, the time: mind/local-actions.js) never reaches the session and
// leaves no line in turns.jsonl. 15 Dec 2026: since sums are answered that way, request 3 waited out its whole 180 s
// and counted as failed. Muted, the app tells its windows nothing of such an answer (it is said, and nothing is said
// while muted), so it is known by what did not happen: no line, and nothing at work (the orb never told to think, no
// tool shown) for LOCAL_MS after it was asked. Reported as "local", with no time: there is none to read.
//
// It only runs while Assistant is muted (the file "muted" in his state folder, the speaker button of the window): then
// nothing is said aloud, so it can never make noise by accident. It unmutes nothing and changes no setting.
// Each request is sent as a tap ({t:'stageask'}, screen/display.js): recorded as tapped, never as his spoken word,
// so nothing it asks can count as a yes to anything, and marked (bench), so it is no part of his day or of recall. The requests read; none of them changes or sends anything.
// What muted does to the numbers: nothing is heard, so sound_ms is empty and the times are when a line was handed
// to the voice, not when its sound began (state/logs/voice.jsonl has how long the voice takes to start).
'use strict';
const fs = require('fs');
const path = require('path');
const P = require('../../app/core/engine/settings/paths');

// Generic and read-only, nothing of anyone's own in them: three that need no tool, five that need one local look.
const REQUESTS = [
  'Hello Assistant, how are you doing today?',
  'What is the capital of Australia? One sentence.',
  'What is seventeen times twenty-three?',
  'How much free disk space is left on the C drive?',
  'How long has this PC been running since its last restart?',
  'What is the name of the Wi-Fi or network this PC is connected to right now?',
  'What is the date today, and which week number of the year is it?',
  'How many files are in the Windows temp folder right now?',
];

const argv = process.argv.slice(2);
const flag = (n) => argv.includes(n);
const opt = (n, d) => { const i = argv.indexOf(n); return i >= 0 && argv[i + 1] !== undefined ? argv[i + 1] : d; };
const DRY = flag('--dry');
const PAUSE = Math.max(1, +opt('--pause', 6)) * 1000, TIMEOUT = Math.max(10, +opt('--timeout', 180)) * 1000;
const TURNS = P.data('logs', 'turns.jsonl'), MUTED = P.data('muted');
const words = (t) => String(t).trim().split(/\s+/).filter(Boolean).length;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const LOCAL_MS = 8000;
// what the app told this window since the request was sent: was the session ever at work on it?
function heard(st, m) {
  if (!m || typeof m !== 'object') return;
  if (m.t === 'think') { st.thinking = !!m.on; if (m.on) st.worked = true; }
  if (m.t === 'tools' && Array.isArray(m.tools) && m.tools.length) st.worked = true;
}
const isLocal = (waited, st) => waited >= LOCAL_MS && !st.worked && !st.thinking;
const die = (msg) => { console.error(`bench: ${msg}`); process.exit(2); };

function plan() {
  let list = REQUESTS;
  const file = opt('--file', '');
  if (file) {
    try { list = fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '').split(/\r?\n/).map((l) => l.trim()).filter((l) => l && !l.startsWith('#')); } catch (e) { die(`cannot read ${file}: ${e.message}`); }
    if (!list.length) die(`${file} has no request in it`);
  }
  let all = list.map((text, i) => ({ n: i + 1, text }));
  const only = opt('--only', '');
  if (only) {
    const want = String(only).split(',').map((x) => parseInt(x, 10));
    if (want.some((x) => !(x >= 1 && x <= all.length))) die(`--only ${only}: there are requests 1 to ${all.length}`);
    all = all.filter((r) => want.includes(r.n));
  }
  // (the app takes a tap with the same words as the one before, within eight seconds, for a double tap: display.js)
  for (let i = 1; i < all.length; i++) if (all[i].text === all[i - 1].text && PAUSE < 9000) die(`requests ${all[i - 1].n} and ${all[i].n} are the same: the app ignores the second within 8 s (use --pause 10)`);
  return all;
}

// Whether it could run: a Assistant that is up, and muted. -> { port, token } or the reason it cannot.
function ready() {
  const ep = P.readJson(P.ENDPOINT, null);
  if (!ep || !ep.port || !ep.token) return { why: `no running Assistant (${P.ENDPOINT} is not there)` };
  try { process.kill(ep.pid, 0); } catch (e) { if (e.code !== 'EPERM') return { why: `the Assistant of ${P.ENDPOINT} is not running any more (pid ${ep.pid})` }; }
  if (!fs.existsSync(MUTED)) return { why: `Assistant is not muted (${MUTED} is not there). Mute him first: this never runs with the voice on.` };
  return { port: ep.port, token: ep.token };
}

// the lines written to turns.jsonl after a point in the file
function linesFrom(offset) {
  let size = 0; try { size = fs.statSync(TURNS).size; } catch { return { lines: [], size: 0 }; }
  if (size < offset) offset = 0;                                     // (it was put aside as turns.old.jsonl and begun again)
  if (size === offset) return { lines: [], size };
  const fd = fs.openSync(TURNS, 'r'), buf = Buffer.alloc(size - offset);
  try { fs.readSync(fd, buf, 0, buf.length, offset); } finally { fs.closeSync(fd); }
  const lines = [];
  for (const l of buf.toString('utf8').split('\n')) { try { if (l.trim()) lines.push(JSON.parse(l)); } catch {} }
  return { lines, size };
}

const median = (xs) => { const a = xs.filter((x) => Number.isFinite(x)).sort((x, y) => x - y); if (!a.length) return null; const m = a.length >> 1; return a.length % 2 ? a[m] : Math.round((a[m - 1] + a[m]) / 2); };
const cell = (v, w) => String(v === null || v === undefined ? '-' : v).padStart(w);
function table(rows) {
  const head = `${'#'.padStart(2)}  ${'first word'.padStart(10)}  ${'first sentence'.padStart(18)}  ${'answer'.padStart(7)}  ${'end'.padStart(7)}  ${'steps'.padStart(5)}  ${'tools'.padStart(5)}  ${'tokens'.padStart(7)}  request`;
  console.log(head); console.log('-'.repeat(head.length + 12));
  for (const r of rows) {
    const t = r.line;
    if (!t) { console.log(`${String(r.n).padStart(2)}  ${r.local ? 'local: answered by the app itself, without the session (no line, so no time)' : r.note}   ${r.text.slice(0, 44)}`); continue; }
    const first = t.speech_ms === null ? '-' : `${t.speech_ms} ${t.speech_kind === 'narration' ? '(narr.)' : '(answer)'}`;
    console.log(`${String(r.n).padStart(2)}  ${cell(t.first_word ? `${t.first_word_ms}${t.first_word_early ? '*' : ''}` : null, 10)}  ${first.padStart(18)}  ${cell(t.answer_ms, 7)}  ${cell(t.end_ms, 7)}  ${cell(t.steps, 5)}  ${cell(t.tools, 5)}  ${cell(t.tokens, 7)}  ${r.text.slice(0, 44)}${t.tool ? `  [${t.tool}]` : ''}${t.cut || t.cancelled || t.lost ? '  (cut short)' : ''}`);
  }
  const got = rows.map((r) => r.line).filter((t) => t && !t.cut && !t.cancelled && !t.lost);
  const med = (f) => median(got.map(f));
  console.log('-'.repeat(head.length + 12));
  console.log(`${'md'.padStart(2)}  ${cell(med((t) => (t.first_word ? t.first_word_ms : NaN)), 10)}  ${cell(med((t) => t.speech_ms), 18)}  ${cell(med((t) => t.answer_ms), 7)}  ${cell(med((t) => t.end_ms), 7)}  ${cell(med((t) => t.steps), 5)}  ${cell(med((t) => t.tools), 5)}  ${cell(med((t) => t.tokens), 7)}  medians of ${got.length} of ${rows.length}`);
  const none = got.filter((t) => !t.tools), some = got.filter((t) => t.tools);
  const part = (name, xs) => (xs.length ? `${name} (${xs.length}): first sentence ${median(xs.map((t) => t.speech_ms))} ms, answer ${median(xs.map((t) => t.answer_ms))} ms, end ${median(xs.map((t) => t.end_ms))} ms` : '');
  for (const l of [part('no tool', none), part('with a tool', some)]) if (l) console.log(l);
  console.log(`first word said on ${got.filter((t) => t.first_word).length} of ${got.length} (* its line was ready before the request ended). All times in ms after the request was made; muted, so nothing was heard.`);
  const local = rows.filter((r) => !r.line && r.local).length;
  if (local) console.log(`answered by the app itself, without the session: ${local} of ${rows.length} (not in the medians).`);
}

async function main() {
  const reqs = plan();
  const ok = ready();
  console.log(`instance: ${P.INSTANCE}`);
  console.log(`turns:    ${TURNS}`);
  console.log(`requests: ${reqs.length}, ${PAUSE / 1000} s apart, up to ${TIMEOUT / 1000} s each`);
  for (const r of reqs) console.log(`  ${String(r.n).padStart(2)}. ${r.text}`);
  if (ok.why) die(ok.why);
  console.log(`Assistant is up (port ${ok.port}) and muted.`);
  if (DRY) { console.log('dry run: nothing was sent.'); return; }

  // connected the way a window is (engine/run/server.js: the token, and the app's own origin), as the orb: it is not the
  // main window or the stage, so no window of his is closed and no page is sent here instead of to him
  const WebSocket = require(path.join(P.APP, 'node_modules', 'ws'));
  const ws = new WebSocket(`ws://127.0.0.1:${ok.port}/?t=${ok.token}&role=orb`, { origin: `http://127.0.0.1:${ok.port}` });
  let hello = null; const state = { thinking: false, worked: false };
  ws.on('message', (raw) => { let m; try { m = JSON.parse(raw); } catch { return; } if (m && m.t === 'hello') hello = m; heard(state, m); });
  await new Promise((res) => { ws.on('open', res); ws.on('error', (e) => die(`cannot connect to the app: ${e.message}`)); });
  for (let i = 0; i < 30 && !hello; i++) await sleep(100);
  if (!hello || !fs.existsSync(MUTED)) { ws.close(); die('the app did not greet, or he is not muted any more: nothing was sent'); }     // (the file is what he goes by himself, voice/speech.js)

  const rows = [];
  for (const r of reqs) {
    if (!fs.existsSync(MUTED)) { console.log('Assistant was unmuted: stopping here.'); break; }
    // (a request made while he is still at work is taken for an addition to it: wait until he is not)
    for (let i = 0; i < 120 && state.thinking; i++) await sleep(500);
    let from = 0; try { from = fs.statSync(TURNS).size; } catch {}
    const sent = Date.now(), n = words(r.text);
    state.worked = false;
    ws.send(JSON.stringify({ t: 'stageask', text: r.text, bench: true }));
    process.stdout.write(`  ${String(r.n).padStart(2)} asked ... `);
    let line = null, local = false;
    while (!line && !local && Date.now() - sent < TIMEOUT) {
      await sleep(250);
      line = linesFrom(from).lines.find((t) => t.how === 'tap' && t.words === n && t.tms >= sent - 2000) || null;
      local = !line && isLocal(Date.now() - sent, state);
    }
    console.log(line ? `${line.end_ms} ms` : local ? 'local' : 'no line');
    rows.push({ ...r, line, local, note: 'no line in time (taken for an addition, or still at work)' });
    if (r !== reqs[reqs.length - 1]) await sleep(PAUSE);
  }
  ws.close();
  console.log('');
  table(rows);
  process.exit(rows.some((r) => !r.line && !r.local) ? 1 : 0);
}

if (require.main === module) main().catch((e) => die(e && e.stack ? e.stack : String(e)));
else module.exports = { heard, isLocal, table, LOCAL_MS, REQUESTS };
