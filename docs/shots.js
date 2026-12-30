// The README's pictures, made again from the screen as it is now:    node docs/shots.js [brain page topic chart writing settings]
//
// It opens the real screen (app/features/screen/os/server.py) in a headless Chrome or Edge, on a brain of made-up pages
// (shots-brain.txt and more of the same), and tells it what to show as the app would. A made-up name, a throwaway home: nothing of
// a real assistant or a real brain is started, read or shown. Look at each before it is committed. Writes docs/brain.webp (moving; it
// needs Pillow, which is in his own venv), docs/screen-page.webp, docs/screen-topic.webp, docs/screen-chart.webp,
// docs/screen-writing.webp and docs/settings.webp.
'use strict';
const http = require('http'), fs = require('fs'), os = require('os'), path = require('path');
const { spawn, spawnSync } = require('child_process');
const { EventEmitter } = require('events');

const ROOT = path.join(__dirname, '..'), WEB = path.join(ROOT, 'app', 'features', 'screen', 'web'), OUT = __dirname;
const NAME = 'Friday', PORT = 8932, DEBUG = 9333;
const BROWSER = [process.env.NOTSKYNET_SHOTS_BROWSER, 'C:/Program Files/Google/Chrome/Application/chrome.exe', 'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe', 'C:/Program Files/Microsoft/Edge/Application/msedge.exe'].find((p) => p && fs.existsSync(p));
if (!BROWSER) { console.error('No Chrome or Edge was found (set NOTSKYNET_SHOTS_BROWSER to one).'); process.exit(1); }

// ---- a stand-in of the app: a throwaway home, and the settings as the real desk shows them for a made-up person ----
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'notskynet-shots-'));
process.env.NOTSKYNET_HOME = home;
const P = require(path.join(ROOT, 'app', 'core', 'engine', 'settings', 'paths.js'));
fs.mkdirSync(P.CONFIG, { recursive: true });
const { TUNING } = require(path.join(ROOT, 'app', 'core', 'engine', 'settings', 'settings.js'));
const settings = { harness: 'claude-code', wake: true, follow: true, popups: true, stage: true, popupSounds: true, resourceMode: 'auto' };
for (const k of Object.keys(TUNING)) settings[k] = TUNING[k][0];
const SHOWN = () => require(path.join(ROOT, 'app', 'core', 'engine', 'settings', 'settingsdesk.js')).view({ settings, name: NAME, you: 'Sam', city: 'Oslo', version: fs.readFileSync(path.join(ROOT, 'VERSION'), 'utf8').trim(),
  voices: ['af_heart', 'am_michael', 'bf_emma'], labels: { af_heart: 'Heart', am_michael: 'Michael', bf_emma: 'Emma' }, voice: 'af_heart', muted: false, quiet: 'off',
  apps: require(path.join(ROOT, 'app', 'core', 'engine', 'plugs', 'abilities.js')).list(), thinks: 'Claude Code', signin: { can: true, needs: '', yes: true }, voiceprint: true, leftOut: 0, keys: {}, accounts: [], pc: null, health: { well: 27, wrong: [] },
  runs: ['Morning briefing', 'Evening round', 'Reading for the brain'].map((name, i) => ({ id: `made-${i}`, name, when: `every day at ${['08:00', '19:00', '22:00'][i]}`, kind: 'at', on: true, last: 0, note: '', can: ['earlier', 'later'], erase: false })) });

// (the screen fetches the display kit from the app before it joins it: screen/os/bridge.js)
const TYPES = { '.css': 'text/css', '.js': 'text/javascript' };
const srv = http.createServer((req, res) => {
  if (req.url.startsWith('/stagehome')) { res.writeHead(200, { 'content-type': 'application/json' }).end(JSON.stringify(HOME_CARDS)); return; }
  const f = path.join(WEB, path.basename(new URL(req.url, 'http://x').pathname));
  if (!TYPES[path.extname(f)] || !fs.existsSync(f)) { res.writeHead(404).end(); return; }
  res.writeHead(200, { 'content-type': TYPES[path.extname(f)] }); res.end(fs.readFileSync(f, 'utf8').split('%ASSISTANT%').join(NAME));
});
const { WebSocketServer } = require(path.join(ROOT, 'app', 'node_modules', 'ws'));
let stage = null;
// the screen is the only window: when its Settings window asks how the settings stand, it is answered as the desk would
new WebSocketServer({ server: srv }).on('connection', (ws, req) => {
  if (!/role=stage/.test(req.url)) return;
  stage = ws;
  ws.on('message', (d) => { let m = {}; try { m = JSON.parse(d); } catch {} if (m.t === 'settingsopen') ws.send(JSON.stringify({ t: 'settings', v: SHOWN() })); });
});

// ---- the screen: its real program, on a brain of made-up pages, and a briefing as the app would send it ----
const slug = (t) => t.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''), brain = path.join(home, 'brain'), day = (ago) => new Date(Date.now() - ago * 864e5).toISOString().slice(0, 10);
const SHED = ['The roof goes on in the second week of March, before the rain. [[robin]] is good with roofs and has offered a weekend.', 'Larch boards are ordered, four metres long: [[timber-order]].',
  'Two thirds of the money is spent, roof included: [[shed-budget]].', 'It is painted green. Blue fades on the lake side: [[paint-colours]].', '[[uncle-theo]] built the first one himself in 1978, and wants to see this one before it is painted.',
  'Every tool gets an outline on the back wall: [[tool-wall]].'];
const TYPE = { projects: 'project', people: 'person', topics: 'topic', documents: 'document', organisations: 'organisation', systems: 'system', me: 'me' };
const pages = fs.readFileSync(path.join(OUT, 'shots-brain.txt'), 'utf8').split(/\r?\n/).filter((l) => l && l[0] !== '#');
// (forty pages are written by hand; a brain that has been used for some months has more, so there are smaller ones around them)
const hubs = pages.map((l) => l.split('|')), about = ['notes', 'costs', 'first try', 'plan', 'questions'];
hubs.forEach(([folder, title], i) => { for (let k = 0; k < 2 + (i * 7) % 3; k++) pages.push(`${folder === 'people' ? 'topics' : folder}|${title}, ${about[(i + k) % 5]}|Kept from a talk about it.|${1 + (i + k) % 3}|${title}${k ? '' : `,${hubs[(i * 5 + 3) % hubs.length][1]}`}`); });
pages.forEach((l, i) => {
  const [folder, title, line, n, links] = l.split('|'), facts = [`- ${line} (${day(i % 23)})`];
  for (const to of links.split(',').filter(Boolean)) facts.push(`- See [[${slug(to)}]]. (${day(i % 23 + 2)})`);
  while (facts.length < +n) facts.push(`- One more made-up fact about it. (${day(i % 23 + facts.length)})`);
  if (title === 'Boat shed') facts.splice(0, facts.length, ...SHED.map((t, k) => `- ${t} (${day(k * 2 + 1)})`));
  fs.mkdirSync(path.join(brain, folder), { recursive: true });
  fs.writeFileSync(path.join(brain, folder, `${slug(title)}.md`), `---\ntype: ${TYPE[folder]}\nsummary: ${line}\nupdated: ${day(i % 23)}\nfrom: [example]\n---\n# ${title}\n\n${facts.join('\n')}\n`);
});
fs.writeFileSync(path.join(P.CONFIG, 'profile.json'), JSON.stringify({ name: 'Sam', assistant: NAME }));
fs.mkdirSync(path.dirname(P.ENDPOINT), { recursive: true }); fs.writeFileSync(P.ENDPOINT, JSON.stringify({ port: PORT, token: 'x' }));
const HOME_CARDS = { weather: { now: '8°', sky: 'light rain', where: 'Oslo', today: 'rain, 6 to 10°' }, reminders: [{ when: '07:30', text: 'Parcel from the bookshop' }, { when: 'Sat 10:00', text: 'Pick up the shoes' }],
  playing: { song: 'Clair de Lune', artist: 'Debussy' }, markets: [{ name: 'S&P 500', value: '6,910', change: '-3.70%' }, { name: 'NASDAQ', value: '22,618', change: '-5.28%' }] };
const OVERVIEW = `<h1 data-view="small">Sunday evening</h1><nav class="k-topics"><button class="k-topic on seen" data-open="money">Money</button><button class="k-topic" data-open="positions">Positions</button><button class="k-topic" data-open="week">This week</button><button class="k-topic" data-open="football">Football</button></nav>`;
const CHART = `<h1 data-view="small">Where the shed money goes</h1><p class="muted">Spent each month, and what is left</p>
<div class="stats"><div class="stat" data-label="Spent" data-value="2,010" data-note="of 3,000"></div><div class="stat" data-label="Largest" data-value="Roof" data-note="840 in all"></div><div class="stat" data-label="Left" data-value="990" data-note="Boards and paint"></div></div>
<div class="charts"><div class="chart" data-3d data-type="bar" data-title="By month" data-labels="Aug,Sep,Oct,Nov,Dec,Jan" data-values="180,260,540,310,420,300"></div>
<div class="chart" data-3d data-type="donut" data-title="By part" data-labels="Roof,Timber,Tools,Paint" data-values="840,620,390,160"></div></div>`;
const MONEY = `<p class="muted k-deck">Sunday evening · Money</p><h2 style="margin-top:6px;font-size:40px">Friday cost about two hundred, mostly Acme</h2>
<div class="stats"><div class="stat" data-label="Account" data-value="$12,480" data-focus></div><div class="stat" data-label="Friday" data-value="−180"></div><div class="stat" data-label="Cash" data-value="1,900"></div></div>
<div class="chart" data-type="area" data-title="Last 30 days" data-labels="1,5,10,15,20,25,30" data-values="11.9,12.1,12.2,12.4,12.5,12.66,12.48"></div>
<table><tr><th>Position</th><th>Friday</th><th>View</th></tr><tr><td><b>ACME</b></td><td class="num">−11.0%</td><td>Hold. Headlines, not earnings: no adds before Monday</td></tr>
<tr><td><b>ORO</b></td><td class="num">−3.1%</td><td>Oversold, RSI 24</td></tr><tr><td><b>SOFT</b></td><td class="num">+0.4%</td><td>Steady</td></tr></table>`;
const tell = (m) => stage.send(JSON.stringify(m)), pane = (name, id, html) => tell({ t: 'stage', pane: name, open: true, id: `b#${id}`, html });
const state = (o) => tell({ t: 'state', d: { ear: 'standby', ...o } });
function screen() {
  const free = path.join(home, 'state', 'screen.json'), env = { ...process.env, BRAIN_HOME: brain };
  const p = spawn('python', [path.join(ROOT, 'app', 'features', 'screen', 'os', 'server.py'), '--home', home, '--brain', brain, '--port', '8933'], { env, stdio: 'ignore' });
  return { p, at: async () => { for (let i = 0; i < 60; i++) { try { const a = JSON.parse(fs.readFileSync(free, 'utf8')); return `http://127.0.0.1:${a.port}/?k=${a.key}&assistant`; } catch { await sleep(250); } } throw new Error('the screen did not come up'); } };
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const getJson = (u) => new Promise((ok, no) => http.get(u, (r) => { let b = ''; r.on('data', (c) => (b += c)); r.on('end', () => { try { ok(JSON.parse(b)); } catch (e) { no(e); } }); }).on('error', no));

srv.listen(PORT, '127.0.0.1', async () => {
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'notskynet-shots-browser-'));
  const br = spawn(BROWSER, ['--headless=new', '--hide-scrollbars', `--remote-debugging-port=${DEBUG}`, `--user-data-dir=${prof}`, '--force-device-scale-factor=1.5', '--window-size=1600,900', 'about:blank'], { stdio: 'ignore' });
  const shown = screen();
  let code = 0;
  try {
    let tabs = null;
    for (let i = 0; i < 60 && !tabs; i++) { await sleep(250); try { tabs = await getJson(`http://127.0.0.1:${DEBUG}/json`); } catch {} }
    if (!tabs) throw new Error('the browser did not come up');
    const ws = new WebSocket(tabs.find((t) => t.type === 'page').webSocketDebuggerUrl);
    await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('the browser could not be reached')); });
    let n = 0; const waiting = new Map();
    ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && waiting.has(m.id)) { waiting.get(m.id)(m.result || {}); waiting.delete(m.id); } };
    const cdp = (method, params = {}) => new Promise((r) => { const id = ++n; waiting.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
    // (sharp because the browser itself runs at 150%, as a monitor can be set: told to only here, the pages inside the windows are cut off)
    const size = (width, height) => cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 0, mobile: false });
    const snap = async (name) => { const r = await cdp('Page.captureScreenshot', { format: 'webp', quality: 88 }); fs.writeFileSync(path.join(OUT, name), Buffer.from(r.data, 'base64')); console.log(`docs/${name}  ${Math.round(r.data.length * 0.75 / 1024)} KB`); };
    const run = (expression) => cdp('Runtime.evaluate', { expression, awaitPromise: true });
    const only = process.argv.slice(2), shot = async (name, make) => { if (only.length && !only.includes(name)) return; await run('screenOf.clear && screenOf.clear()'); for (const p of ['over', 'detail']) tell({ t: 'stage', pane: p, open: false }); state({ cap: { you: '', said: '' } }); await sleep(3500); await make(); };

    // (the brain's own program is not started for a picture, so how the brain stands is made up here, as the app is: without this
    // the screen rightly says in red that nothing is read, with the folder's path)
    const at = (days, hour) => { const d = new Date(); d.setDate(d.getDate() + days); d.setHours(hour, 0, 0, 0); return Math.round(d / 1000); };
    const BRAIN = { '/api/reads': { possible: true, barred: false, mode: 'nightly', running: true, waits: 0, of: 12, lines: 42, held: 6, aside: 2, reader: 'Claude Code', leaves: true },
      '/api/plugs': { plugs: [{ name: 'Claude Code', wrong: '', says: 'heard today \u00b7 looked 2 hours ago' }], reads: 'Your brain read last night', wrong: [] },
      '/api/counts': { running: true, next: at(1, 22), last: { at: at(-1, 22), read: 3, pages: 5, tidied: 8 }, papers: { on: false, filed: 0, held: 0 }, looks: { on: false },
        reader: { name: 'Claude Code', leaves: true, meanwhile: false }, pages: { all: 162, personal: 9 }, check: { asked: 9, answered: 9 } } };
    await cdp('Page.enable');
    await cdp('Page.addScriptToEvaluateOnNewDocument', { source: `(() => { const made = ${JSON.stringify(BRAIN)}, real = window.fetch;
      window.fetch = (u, o) => (made[u] ? Promise.resolve(new Response(JSON.stringify(made[u]), { headers: { 'content-type': 'application/json' } })) : real(u, o)); })()` });
    await size(1600, 900);
    await cdp('Page.navigate', { url: await shown.at() });
    for (let i = 0; i < 80 && !stage; i++) await sleep(250);
    if (!stage) throw new Error('the page did not ask for the assistant');
    state({}); await sleep(6000);

    // the brain, moving: he is asked something, thinks, and answers
    await shot('brain', async () => {
      await size(1280, 720); await run('screenOf.ui.zoom = 1.2; screenOf.arrange && screenOf.arrange()'); await sleep(3000);
      const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'notskynet-frames-')), marks = []; let going = true;
      const film = (async () => { while (going) { const t = Date.now(), r = await cdp('Page.captureScreenshot', { format: 'jpeg', quality: 92 }); fs.writeFileSync(path.join(dir, `${String(marks.length).padStart(4, '0')}.jpg`), Buffer.from(r.data, 'base64')); marks.push(t); await sleep(Math.max(0, 80 - (Date.now() - t))); } })();
      const you = 'When does the roof go on?', live = async (ms, make) => { for (const end = Date.now() + ms; Date.now() < end; await sleep(90)) state(make(Math.abs(Math.sin(Date.now() / 170)))); };
      await sleep(1200); await live(2000, (v) => ({ ear: 'listening', level: .1 + .2 * v, cap: { you: '', said: '' } })); await live(1800, () => ({ thinking: true, cap: { you, said: '' } }));
      await live(4200, (v) => ({ speaking: true, vlev: .2 + .5 * v, cap: { you, said: 'The second week of March, before the rain. Robin has offered to help.' } }));
      going = false; await film; fs.writeFileSync(path.join(dir, 'marks.json'), JSON.stringify(marks));
      const py = [process.env.NOTSKYNET_PYTHON, path.join(ROOT, 'venv', 'Scripts', 'python.exe'), 'python'].find((x) => x && (x === 'python' || fs.existsSync(x)));
      const made = spawnSync(py, ['-c', `import json,glob,sys,os
from PIL import Image
d,out=sys.argv[1:]; m=json.load(open(os.path.join(d,'marks.json'))); f=[Image.open(x).convert('RGB').resize((1120,630),Image.LANCZOS) for x in sorted(glob.glob(os.path.join(d,'*.jpg')))]
f[0].save(out,save_all=True,append_images=f[1:],duration=[max(20,b-a) for a,b in zip(m,m[1:]+[m[-1]+1500])],loop=0,quality=62,method=4)
print(len(f),'pictures',os.path.getsize(out)//1024,'KB')`, dir, path.join(OUT, 'brain.webp')], { encoding: 'utf8' });
      console.log(`docs/brain.webp  ${made.stdout || made.stderr}`); fs.rmSync(dir, { recursive: true, force: true });
      if (made.status !== 0) throw new Error('the moving picture could not be put together (is Pillow there?)');
      await run('screenOf.ui.zoom = 1'); await size(1600, 900);
    });
    await shot('page', async () => { await run("screenOf.openPage('boat-shed')"); await sleep(6000); await snap('screen-page.webp'); });
    await shot('topic', async () => {
      pane('over', 'overview', OVERVIEW); pane('detail', 'money', MONEY);
      state({ speaking: true, vlev: .5, cap: { you: 'Money.', said: 'Friday cost you about two hundred dollars, mostly Acme. Cash is fine, so I would add nothing before Monday.' } });
      await sleep(9000); await snap('screen-topic.webp');
    });
    await shot('chart', async () => {
      pane('over', 'chart', CHART); state({ speaking: true, vlev: .5, cap: { you: 'Show me the shed budget in 3D.', said: 'You have spent about two thousand of the three. The roof was the largest part.' } });
      await sleep(9000); await snap('screen-chart.webp');
    });
    await shot('writing', async () => {
      await run('screenOf.openWriting()'); await sleep(1500);
      const now = Math.round(Date.now() / 1000), said = [['you', 'What is still open for the boat shed?'], ['him', 'Three things: the larch boards arrive on Friday, the paint is not ordered, and the roof waits for a dry weekend.'],
        ['you', 'Order of work?'], ['him', 'Boards first, then the roof, then paint. Robin is free on the 14th, and the forecast is dry until the 16th.'], ['you', 'Remind me on Thursday to clear the driveway for the delivery.'], ['him', 'I will, on Thursday at six in the evening.']];
      tell({ t: 'talk', all: true, quiet: true, fixed: false, busy: false, lines: said.map(([who, text], i) => ({ who, text, at: now - (6 - i) * 25 })) });
      state({ muted: false, cap: { you: '', said: '' } }); await sleep(5000); await snap('screen-writing.webp');
    });
    await shot('settings', async () => { await run("screenOf.openSettings('talking')"); await sleep(6000); await snap('settings.webp'); });
    ws.close();
  } catch (e) { console.error(`Not made: ${e.message}`); code = 1; }
  br.kill(); shown.p.kill(); srv.close();
  await sleep(600);
  for (const d of [prof, home]) { try { fs.rmSync(d, { recursive: true, force: true }); } catch {} }
  process.exit(code);
});
