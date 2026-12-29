// The way to the assistant, with a made-up app in its place.
'use strict';
const assert = require('node:assert'), fs = require('node:fs'), os = require('node:os'), path = require('node:path'), http = require('node:http'), { test } = require('node:test');
const { WebSocketServer } = require('../../app/node_modules/ws');
const bridge = require('../../app/features/screen/os/bridge');
const until = async (f) => { for (let i = 0; i < 100; i++) { if (f()) return; await new Promise((ok) => setTimeout(ok, 50)); } throw new Error('waited'); };

async function app(file, token) {
  const got = [], server = http.createServer((q, r) => r.end(q.url.startsWith('/stagehome') ? JSON.stringify({ ok: q.url.endsWith(token) }) : 'kit')), wss = new WebSocketServer({ server }); let ws = null, asked = null;
  wss.on('connection', (s, q) => { ws = s; asked = { url: q.url, origin: q.headers.origin }; s.on('message', (d) => got.push(JSON.parse(d))); });
  await new Promise((ok) => server.listen(0, '127.0.0.1', ok)); const { port } = server.address(); fs.writeFileSync(file, JSON.stringify({ port, token }));
  return { got, port, send: (m) => ws.send(JSON.stringify(m)), get asked() { return asked; }, get on() { return ws?.readyState === 1; }, stop: () => { fs.rmSync(file); wss.clients.forEach((c) => c.terminate()); server.close(); } };
}

test('what passes, what does not, and a new start of his app', async () => {
  let ups = 0; const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'screen-')), 'endpoint.json'), told = [], him = bridge(file, (m) => told.push(m.m), () => { ups++; });
  let a = await app(file, 'secret-1'); await new Promise((ok) => setTimeout(ok, 200)); assert.ok(!a.on);          // nobody asked for him yet
  him.start(); await until(() => told.some((m) => m.t === 'up')); assert.match(a.asked.url, /role=stage/); assert.equal(a.asked.origin, `http://127.0.0.1:${a.port}`);
  a.send({ t: 'state', d: {} }); await until(() => told.some((m) => m.t === 'state'));
  for (const m of [{ t: 'text', text: 'pay' }, { t: 'screenlines', lines: ['made up'] }, null, 'x', { t: 'stageclose' }]) him.heard(m); await until(() => a.got.length); assert.deepEqual(a.got, [{ t: 'stageclose' }]);
  await him.heard({ t: 'home' }); assert.deepEqual(told.at(-1), { t: 'home', h: { ok: true } });
  a.stop(); await until(() => told.some((m) => m.t === 'down')); a = await app(file, 'secret-2'); await until(() => told.filter((m) => m.t === 'up').length === 2);
  assert.equal(ups, 2); assert.ok(!JSON.stringify(told).includes('secret')); him.stop(); await until(() => !a.on); a.stop();
});
