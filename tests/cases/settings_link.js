// the way from the brain screen's Settings window to the app and back, as it really runs: the page's side of the bridge
// (screen/os/bridge.js), the app's server (engine/run/server.js), the desk (engine/settings/settingsdesk.js). Made-up content; prints one JSON line.
const path = require('path'), fs = require('fs'), os = require('os');
const ROOT = path.join(__dirname, '..', '..');
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'link-'));
process.env.NOTSKYNET_HOME = home;
const P = require(path.join(ROOT, 'app/core/engine/settings/paths.js'));
fs.mkdirSync(P.CONFIG, { recursive: true });
fs.writeFileSync(P.SETTINGS, JSON.stringify({ developer: true, takeBack: true, harness: 'claude-code', brain: { home: 'C:\\Users\\you\\not-skynet-brain\\wiki' }, colleague: true }));
fs.writeFileSync(P.data('profile.json'), JSON.stringify({ name: 'Sam Larkin', assistant: 'Mira', city: 'Larkhaven' }));
const { WebSocket } = require(path.join(ROOT, 'app/node_modules/ws'));
const J = require(path.join(ROOT, 'app/core/engine/run/context.js')).create();
const onDisk = () => JSON.parse(fs.readFileSync(P.SETTINGS, 'utf8'));
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

// (engine/settings/paths.js makes a folder of every layout name without an ending, in an instance that exists: "quiet" is a file,
// and as a folder it can never be set. Reported on 25 Dec 2026; here the way is what is tested, so the folder goes.)
try { fs.rmdirSync(P.data('quiet')); } catch {}
require(path.join(ROOT, 'app/core/engine/run/server.js'))(J);
// stand-ins for the parts the desk reads and hands to; the old windows' own messages are recorded, to see none arrives
const old = [], muted = () => fs.existsSync(P.data('muted'));
Object.assign(J, { abilities: require(path.join(ROOT, 'app/core/engine/plugs/abilities.js')), L: require(path.join(ROOT, 'app/core/mind/intents.js')), voiceChoices: () => ['lark'], voiceLabels: () => ({ lark: 'Lark' }),
  chosenVoice: () => 'lark', isMuted: muted, setVoice: () => true, setTalk: () => ({ ok: true, say: '' }), harnessDescribe: () => 'Halden Code', harnessChosen: () => 'claude-code', models: { state: () => [] } });
J.onMessage('tune', (m) => { J.settings[m.key] = m.value; J.save(); }, 'inner');
for (const t of ['set', 'model', 'key', 'keysfile', 'agent', 'local', 'localmodel', 'name', 'mute', 'voice', 'restart', 'in']) J.onMessage(t, (m, ws) => old.push([t, ws && ws.role]));
require(path.join(ROOT, 'app/core/engine/settings/settingsdesk.js'))(J);

J.server.listen(0, '127.0.0.1', async () => {
  const out = {}, port = J.server.address().port, file = path.join(home, 'endpoint.json');
  fs.writeFileSync(file, JSON.stringify({ port, token: J.TOKEN }));
  // the page's side: what the app sends arrives as { t: 'assistant', m }
  const got = [];
  let isUp = null; const up = new Promise((r) => { isUp = r; });
  const B = require(path.join(ROOT, 'app/features/screen/os/bridge.js'))(file, (m) => got.push(m.m), isUp);
  B.start();
  await Promise.race([up, wait(8000)]);
  out.up = B.on();
  const settled = async (n, ms = 3000) => { const t0 = Date.now(); while (got.filter((m) => m.t === 'settings').length < n && Date.now() - t0 < ms) await wait(30); return got.filter((m) => m.t === 'settings'); };
  const count = () => got.filter((m) => m.t === 'settings').length;
  const press = async (key, value) => { const n = count(); await B.heard({ t: 'setting', key, value }); const all = await settled(n + 1); const m = all[n]; return m ? { key: m.key, ok: m.ok, why: m.why, view: !!m.v } : null; };

  out.quietBefore = count();                                    // nothing is sent before the window asks
  await B.heard({ t: 'settingsopen' });
  const first = (await settled(1))[0];
  out.open = first ? { keys: Object.keys(first).sort(), name: first.v.name, city: first.v.city, developer: first.v.hand.developer, colleague: first.v.set.colleague } : null;
  out.text = JSON.stringify(first || {});

  out.refused = { developer: await press('developer', false), takeBack: await press('takeBack', false), brain: await press('brain', { home: 'x' }), harness: await press('harness', 'opencode'),
    over: await press('silence', 99), unknown: await press('workers', false) };
  out.diskAfterRefused = onDisk();
  out.lands = { colleague: await press('colleague', false), silence: await press('silence', 4) };
  out.diskAfterLands = { colleague: onDisk().colleague, silence: onDisk().silence, developer: onDisk().developer, takeBack: onDisk().takeBack, brain: onDisk().brain, harness: onDisk().harness };

  // what the page may not say: the old windows' messages are not let up, whatever the page sends
  const n0 = count();
  for (const m of [{ t: 'set', key: 'wake', value: false }, { t: 'model', part: 'front', value: 'openrouter:x' }, { t: 'key', part: 'front', value: 'sk-or-MADEUP' }, { t: 'agent', name: 'opencode' },
    { t: 'local', on: true }, { t: 'name', value: 'Nova' }, { t: 'tune', key: 'turnModel', value: 2 }, { t: 'mute', on: true }, { t: 'restart' }, { t: 'in', d: 'rm -rf x\r' }, { t: 'keysfile' }]) await B.heard(m);
  await wait(400);
  out.notLetUp = { old: old.slice(), turnModel: J.settings.turnModel, answers: count() - n0 };

  // another window of the app is not the brain screen: its press is not taken
  const other = (role) => new Promise((done) => {
    const ws = new WebSocket(`ws://127.0.0.1:${port}/?t=${J.TOKEN}&role=${role}`, { origin: `http://127.0.0.1:${port}` }), heard = [];
    ws.on('message', (d) => { try { heard.push(JSON.parse(d).t); } catch {} });
    ws.on('open', async () => { ws.send(JSON.stringify({ t: 'settingsopen' })); ws.send(JSON.stringify({ t: 'setting', key: 'colleague', value: true })); await wait(500); ws.close(); done(heard.filter((t) => t === 'settings').length); });
    ws.on('error', () => done(-1));
  });
  out.others = { main: await other('main'), settings: await other('settings'), popup: await other('popup'), colleague: J.settings.colleague };
  await wait(400);      // (a press by another window is not taken, so nothing is pushed for it either)

  // told again: by voice (a part of the app saves), by the tray (a file), by their own hand (the profile)
  let n = count();
  J.settings.popups = false; J.save();
  let all = await settled(n + 1);
  out.byVoice = all[n] ? { popups: all[n].v.set.popups, key: 'key' in all[n] } : null;
  n = count(); fs.mkdirSync(path.dirname(P.data('muted')), { recursive: true }); fs.writeFileSync(P.data('muted'), '');
  all = await settled(n + 1);
  out.byTray = all[n] ? { speaks: all[n].v.set.speaks } : null;
  n = count(); J.L.setQuiet(true, 0);
  all = await settled(n + 1);
  out.quiet = all[n] ? all[n].v.set.quiet : null;
  n = count(); fs.writeFileSync(P.data('profile.json'), JSON.stringify({ name: 'Sam Larkin', assistant: 'Mira', city: 'Tarnwick' }));
  all = await settled(n + 1);
  out.byHand = all[n] ? all[n].v.city : null;
  n = count(); J.settings.workers = false; J.save(); await wait(800);
  out.nothingShownNothingSent = count() - n;

  // the window gone: nothing more is sent
  B.stop(); await wait(300);
  n = count(); J.settings.popups = true; J.save(); await wait(700);
  out.afterClose = count() - n;
  console.log(JSON.stringify(out));
  await J.logFlush();
  try { fs.rmSync(home, { recursive: true, force: true }); } catch {}
  process.exit(0);
});
