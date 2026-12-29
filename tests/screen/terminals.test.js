// node --test tests/screen/*.test.js      (a real PowerShell each, with a made-up command in place of Claude)
'use strict';
const assert = require('node:assert'), fs = require('node:fs'), os = require('node:os'), path = require('node:path'), { spawn, execFileSync } = require('node:child_process'), { describe, test } = require('node:test');
const { Terminal } = require('../../app/node_modules/@xterm/headless');
const { WebSocket, WebSocketServer } = require('../../app/node_modules/ws');
const ORIGIN = 'http://127.0.0.1:1', TOKEN = 'spare', APP = path.join(__dirname, '..', '..', 'app', 'features', 'screen', 'os');

async function service(claude = "Write-Host ('READY ' + [bool]$env:NOTSKYNET_SCREEN + [bool]$env:CLAUDECODE)", more = {}) {
  const p = spawn(process.execPath, [path.join(APP, 'terminals.js')], { env: { ...process.env, NOTSKYNET_SCREEN: JSON.stringify({ token: TOKEN, origins: [ORIGIN], claude, ...more }), CLAUDECODE: '1' }, stdio: ['pipe', 'pipe', 'inherit'] });
  const gone = new Promise((ok) => p.once('exit', ok)), port = await Promise.race([new Promise((ok) => p.stdout.once('data', (d) => ok(parseInt(d, 10)))), gone.then((code) => { throw new Error(`it did not start (${code})`); })]);
  return { p, url: `ws://127.0.0.1:${port}`, stop: () => { p.stdin.end(); return gone; } };
}
function page(url, { token = TOKEN, origin = ORIGIN, assistant = false } = {}) {
  const ws = new WebSocket(url, { origin }), got = [], waits = new Set();
  ws.on('message', (d) => { got.push(JSON.parse(d)); for (const w of waits) w(); }); ws.on('error', () => {}); ws.on('open', () => ws.send(JSON.stringify({ t: 'hello', token, assistant })));
  const until = (find, ms = 60000) => new Promise((ok, no) => { const late = setTimeout(() => { waits.delete(look); no(new Error(`waited: ${JSON.stringify(got).slice(-600)}`)); }, ms), look = () => { const r = find(got); if (r) { clearTimeout(late); waits.delete(look); ok(r); } }; waits.add(look); look(); });
  return { ws, got, until, send: (m) => ws.send(JSON.stringify(m)), closed: new Promise((ok) => ws.on('close', ok)), kind: (t) => until((g) => g.find((m) => m.t === t)), text: (id) => got.filter((m) => m.id === id && (m.t === 'out' || m.t === 'term')).map((m) => m.d || m.screen).join('') };
}
const opened = async (p, more = {}) => { await p.kind('all'); p.send({ t: 'open', ref: 1, cwd: APP, cols: 90, rows: 20, ...more }); return (await p.kind('opened')).id; };
const running = (pid) => execFileSync('tasklist', ['/FI', `PID eq ${pid}`, '/NH'], { encoding: 'utf8' }).includes(String(pid));

// (each is a PowerShell that starts: on a small PC all at once would only wait for one another)
describe('terminals', { concurrency: Math.max(2, Math.floor(os.cpus().length / 2)), timeout: 240000 }, () => {
test('only the page of this run gets in', async () => {
  const s = await service();
  for (const wrong of [{ token: 'x' }, { origin: 'http://evil.example' }, { origin: undefined }]) { const p = page(s.url, { token: TOKEN, origin: ORIGIN, ...wrong }); if ('origin' in wrong && !wrong.origin) { p.ws.terminate(); continue; } await p.closed; assert.deepEqual(p.got, []); }
  const bare = new WebSocket(s.url); await new Promise((ok) => bare.on('error', ok)); await s.stop();
});

test('typed, shown, sized, found again, ended', async () => {
  const s = await service(), p = page(s.url), id = await opened(p);
  await p.until(() => /READY FalseFalse/.test(p.text(id)) && /PS .*>/.test(p.text(id)));            // neither our token nor the Claude it was started from
  p.send({ t: 'in', id, d: 'Write-Host ("P" + "ID=$PID é漢")\r' }); await p.until(() => /PID=\d+ é漢/.test(p.text(id))); const pid = +p.text(id).match(/PID=(\d+)/)[1];
  p.send({ t: 'size', id, cols: 61, rows: 17 }); await new Promise((ok) => setTimeout(ok, 800));
  for (const cols of [70, 61]) { p.send({ t: 'size', id, cols, rows: 17 }); await new Promise((ok) => setTimeout(ok, 15)); } await new Promise((ok) => setTimeout(ok, 800));      // there and back at once
  p.send({ t: 'in', id, d: '"W" + "=" + [Console]::WindowWidth\r' }); await p.until(() => /W=61/.test(p.text(id)));
  // another page takes it over, while more is printed: each line comes once
  p.send({ t: 'in', id, d: '1..400 | % { "n$_;"; if ($_ % 20 -eq 0) { sleep -m 15 } }\r' }); await p.until(() => /n40;/.test(p.text(id)));
  const q = page(s.url); await q.until(() => /n400;/.test(q.text(id))); await p.kind('taken'); await p.closed;
  const seen = q.text(id); for (const n of [1, 40, 200, 399]) assert.equal(seen.split(`n${n};`).length - 1, 1, `n${n}`); assert.equal(q.got.find((m) => m.t === 'term').cols, 61);
  assert.ok(running(pid)); q.send({ t: 'close', id }); for (let i = 0; i < 50 && running(pid); i++) await new Promise((ok) => setTimeout(ok, 100)); assert.ok(!running(pid)); await s.stop();
});

test('a shell that ends says so, a folder that is gone too', async () => {
  const s = await service(), p = page(s.url), id = await opened(p); await p.until(() => /PS .*>/.test(p.text(id)));
  p.send({ t: 'in', id, d: 'exit\r' }); assert.equal((await p.kind('ended')).id, id); p.send({ t: 'open', ref: 2, cwd: 'C:/not/there' }); assert.equal((await p.kind('failed')).ref, 2);
  p.send({ t: 'in', id, d: 'x' }); p.send({ t: 'constructor' }); p.ws.send('not json'); p.ws.send('null'); p.send({ t: 'open', ref: 3, cwd: APP, cols: 'x', rows: -4 }); await p.until((g) => g.find((m) => m.ref === 3 && m.t === 'opened')); await s.stop();
});

test('his screen stays his, and he reads whole lines of the terminal in hand', async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'screen-')), got = []; const http = require('node:http').createServer((q, r) => r.end('kit')), wss = new WebSocketServer({ server: http }); wss.on('connection', (w) => w.on('message', (d) => got.push(JSON.parse(d))));
  await new Promise((ok) => http.listen(0, '127.0.0.1', ok)); fs.writeFileSync(path.join(dir, 'e.json'), JSON.stringify({ port: http.address().port, token: 'x' }));
  const s = await service('Write-Host ready', { assistant: path.join(dir, 'e.json') }), p = page(s.url, { assistant: true }), id = await opened(p, { cols: 40 }); await p.until(() => /ready/.test(p.text(id)));
  const q = page(s.url); assert.equal((await q.kind('taken')).his, true); await q.closed; assert.equal(p.ws.readyState, 1);
  p.send({ t: 'front', id }); p.send({ t: 'type', id, text: '"<" + "ab" * 45 + ">"\x1b', enter: true });
  for (let i = 0; i < 100 && !got.some((m) => m.t === 'screenlines' && m.lines.some((l) => l === `<${'ab'.repeat(45)}>`)); i++) await new Promise((ok) => setTimeout(ok, 100));
  assert.ok(got.at(-1).lines.some((l) => l === `<${'ab'.repeat(45)}>`), JSON.stringify(got.at(-1))); p.send({ t: 'close', id });
  for (let i = 0; i < 40 && got.at(-1).lines.length; i++) await new Promise((ok) => setTimeout(ok, 100)); assert.deepEqual(got.at(-1).lines, []); await s.stop(); wss.close(); http.close();
});

test('nothing is left when it goes, even all at once', async () => {
  const s = await service('Write-Host "PID=$PID"'), p = page(s.url), id = await opened(p); await p.until(() => /PID=\d+/.test(p.text(id))); const pid = +p.text(id).match(/PID=(\d+)/)[1];
  s.p.kill('SIGKILL'); for (let i = 0; i < 50 && running(pid); i++) await new Promise((ok) => setTimeout(ok, 100)); assert.ok(!running(pid));
});

test('it says so while a Claude is at work, and only then', async () => {
  const s = await service('Write-Host ready'), p = page(s.url), id = await opened(p); let said = 0; s.p.stdout.on('data', (d) => { said += String(d).split('at work').length - 1; }); await p.until(() => /PS .*>/.test(p.text(id)));
  p.send({ t: 'in', id, d: '1..14 | % { "tick $_"; sleep -m 500 }\r' }); await new Promise((ok) => setTimeout(ok, 6500)); assert.equal(said, 0);
  p.send({ t: 'in', id, d: '$Host.UI.RawUI.WindowTitle = [char]0x25d0 + " busy"\r' }); for (let i = 0; i < 300 && !said; i++) await new Promise((ok) => setTimeout(ok, 100)); assert.ok(said > 0); await s.stop();
});

test('a paste cut short by closing does not take the others along', async () => {
  const s = await service('node -e "process.stdin.setRawMode(true);setInterval(()=>{},1e3);console.log(\'raw\')"'), p = page(s.url), a = await opened(p); p.send({ t: 'open', ref: 2, cwd: APP, cols: 80, rows: 20 });
  const b = (await p.until((g) => g.find((m) => m.t === 'opened' && m.ref === 2))).id; await p.until(() => /raw/.test(p.text(a)) && /raw/.test(p.text(b)));
  p.send({ t: 'in', id: a, d: 'x'.repeat(2e6) }); await new Promise((ok) => setTimeout(ok, 500)); p.send({ t: 'close', id: a }); await new Promise((ok) => setTimeout(ok, 1500)); assert.equal(s.p.exitCode, null);
  p.send({ t: 'in', id: b, d: '\x03' }); p.send({ t: 'open', ref: 3, cwd: APP }); await p.until((g) => g.find((m) => m.ref === 3 && m.t === 'opened')); await s.stop();
});

test('what ended by itself is let go of', async () => {
  const s = await service('exit'), p = page(s.url); await p.kind('all'); for (let i = 0; i < 6; i++) p.send({ t: 'open', ref: i, cwd: APP }); await p.until((g) => g.filter((m) => m.t === 'ended').length === 6);
  const kept = () => execFileSync('powershell.exe', ['-NoProfile', '-Command', `@(Get-CimInstance Win32_Process -Filter "ParentProcessId=${s.p.pid}").Count`], { encoding: 'utf8' }).trim();
  let left; for (let i = 0; i < 8 && (left = kept()) !== '0'; i++) await new Promise((ok) => setTimeout(ok, 300)); assert.equal(left, '0'); await s.stop();
});

test('one that crashes is gone, the others are not', async () => {
  const s = await service('Write-Host ready'), p = page(s.url), a = await opened(p); p.send({ t: 'open', ref: 2, cwd: APP }); const b = (await p.until((g) => g.find((m) => m.t === 'opened' && m.ref === 2))).id; await p.until(() => /PS .*>/.test(p.text(a)) && /PS .*>/.test(p.text(b)));
  p.send({ t: 'in', id: a, d: '"P" + "ID=" + (Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId\r' }); await p.until(() => /PID=\d+/.test(p.text(a))); process.kill(+p.text(a).match(/PID=(\d+)/)[1], 'SIGKILL');
  assert.equal((await p.kind('ended')).id, a); p.send({ t: 'in', id: b, d: '"st" + "ill here"\r' }); await p.until(() => /still here/.test(p.text(b))); await s.stop();
});

test('a taller window loses no lines, and one that comes back knows cursor and mouse', async () => {
  const s = await service('Write-Host ready'), p = page(s.url), id = await opened(p, { rows: 15 }); await p.until(() => /PS .*>/.test(p.text(id)));
  p.send({ t: 'in', id, d: '1..60 | % { "n$_;" }\r' }); await p.until(() => /n60;/.test(p.text(id))); p.send({ t: 'size', id, cols: 90, rows: 40 }); await new Promise((ok) => setTimeout(ok, 700));
  p.send({ t: 'in', id, d: 'Write-Host "$([char]27)[?25l$([char]27)[?1002h$([char]27)[?1006hmodes"\r' }); await p.until(() => /\?1006h[\s\S]*modes/.test(p.text(id)));
  const q = page(s.url), { screen } = await q.kind('term'); for (let n = 1; n <= 60; n++) assert.ok(screen.includes(`n${n};`), `n${n}`);
  assert.match(screen, /\?25l/); assert.match(screen, /\?1006h/); await s.stop();
});

test('columns are counted as Claude counts them', async () => {
  const { measure } = await import('../../app/features/screen/os/web/widths.mjs'), t = new Terminal({ cols: 80, rows: 30, allowProposedApi: true }); measure(t);
  for (const [text, wide] of [['✅', 2], ['⚠️', 2], ['⚠', 1], ['👨‍👩‍👧', 2], ['🇵🇹🇫🇷', 4], ['1️⃣', 2], ['👍🏽x✅y', 6], ['✳', 1], ['e\u0301', 1], ['漢', 2], ['│─', 2]]) { await new Promise((ok) => t.write(`\r\n${text}`, ok)); assert.equal(t.buffer.active.cursorX, wide, text); }
});
});
