// the Settings window's desk (engine/settings/settingsdesk.js), against stand-ins and made-up content: prints one JSON line
const path = require('path'), fs = require('fs'), os = require('os'), { EventEmitter } = require('events');
const ROOT = path.join(__dirname, '..', '..');
const home = fs.mkdtempSync(path.join(os.tmpdir(), 'desk-'));
process.env.NOTSKYNET_HOME = home;
const P = require(path.join(ROOT, 'app/core/engine/settings/paths.js'));
const D = require(path.join(ROOT, 'app/core/engine/settings/settingsdesk.js'));
const { TUNING } = require(path.join(ROOT, 'app/core/engine/settings/settings.js'));
fs.mkdirSync(P.CONFIG, { recursive: true });
fs.writeFileSync(path.join(P.CONFIG, 'keys.json'), JSON.stringify({ openrouter: 'sk-or-MADEUPSECRET' }));
fs.writeFileSync(P.data('profile.json'), JSON.stringify({ name: 'Sam Larkin', assistant: 'Mira', city: 'Larkhaven' }));

// what the file of a made-up person holds: their own choices, things only a hand may change, and things to keep unseen
const SECRET = ['sk-or-MADEUPSECRET', 'tts.larkhaven.example', 'C:\\Users\\you', 'Projects\\secret-plan', 'wss://hidden.example', 'Starfall'];
const settings = { wake: true, follow: true, talk: 'name', silence: 3, sensitivity: 0.35, volume: 1, speed: 1.05, maxChars: 1400, startTimeout: 8, followTimeout: 6, openMinutes: 5, nudgesPerDay: 3,
  turnModel: 1, harness: 'claude-code', 'claude-code': { provider: 'halden', personal: true, extraArgs: ['--one', '--two'], effort: 'medium' }, opencode: {},
  developer: true, takeBack: false, speaker: 0.45, clickMarker: true, secondLook: true, brain: { home: 'C:\\Users\\you\\not-skynet-brain\\wiki' },
  voiceEngine: 'server:https://tts.larkhaven.example/v1#m@v', hearingEngine: 'whisper', laneModel: 'openrouter:meta/llama', front: true, frontModel: 'haiku', projectsFolder: 'C:\\Users\\you\\Projects\\secret-plan',
  screenServer: 'wss://hidden.example', noticeOff: ['disk', 'nonsense'], downloadNotices: false, messageWatch: 40, resourceMode: 'game', dictationTidy: 'light', autoBriefing: true,
  abilities: { railtime: false }, local: { model: 'ollama/fennel-small' } };
const apps = [{ name: 'railtime', dir: 'C:\\Users\\you\\x\\railtime', own: false, on: false, missing: ['only for people in CH (country in config/profile.json)'], manifest: { description: 'Trains', nudges: [{}] } },
  { name: 'weather', dir: 'C:\\Users\\you\\x\\weather', own: false, on: true, missing: [], manifest: { description: 'The weather' } },
  { name: 'chatline', dir: 'C:\\Users\\you\\x\\chatline', own: false, on: false, missing: [], manifest: { description: 'Messages' } },
  { name: 'ferrymap', dir: 'C:\\Users\\you\\x\\ferrymap', own: false, on: false, missing: ['the program Ferrymap is not on this PC'], manifest: { description: 'Ferries' } },
  { name: 'ledger', dir: 'C:\\Users\\you\\x\\ledger', own: true, on: true, missing: [], learnt: '2026-12-02', manifest: { description: 'Their own ledger', watch: { run: ['ledger.py', 'unread'], what: 'Ledger' } } }];
// the connected accounts as the part that knows them lists them: one on, one left out, and the one that is never left out
let accounts = [{ name: 'claude_ai_Postbox', label: 'Postbox', on: true, fixed: false }, { name: 'claude_ai_Daybook', label: 'Daybook', on: false, fixed: false },
  { name: 'claude-in-chrome', label: 'The browser', on: true, fixed: true }];
// the health check as engine/run/doctor.py gives it: its words are for a voice ("him"), and a reason may hold a path or an address
const DOCTOR = { ok: false, say: 'x', rows: [{ part: 'voice', what: 'his Python environment', ok: true, why: '', fix: '', cure: '' }, { part: 'voice', what: 'room on the disk', ok: true, why: '', fix: '', cure: '' },
  { part: 'brain', what: 'the brain\'s history', ok: false, why: 'C:\\Users\\you\\not-skynet-brain\\wiki has no .git folder, and nothing is written there without one', fix: 'install git from https://git-scm.example/download, then restart him from the tray icon', cure: '' },
  { part: 'brain', what: 'the brain\'s own program', ok: false, why: 'it is not running, so nothing new is read', fix: 'nothing for you to do: he starts it himself', cure: 'brain-run' }, { part: 'x', what: 'not looked at', ok: null, why: 'skipped', fix: '', cure: '' }] };
const made = { settings, name: 'Mira', you: 'Sam', city: 'Larkhaven', version: '9.9.9', voices: ['lark', 'wren'], labels: { lark: 'Lark' }, voice: 'lark', muted: false, quiet: 'off', apps,
  thinks: 'Halden Code', signin: { can: true, needs: 'a paid plan', yes: true }, voiceprint: true, leftOut: 4, keys: { lane: true }, accounts, pc: { idle: false, game: true, short: false, busy: false },
  effort: true, health: D.healthOf(DOCTOR.rows), runs: [{ id: 'at:news', kind: 'at', name: 'Morning news', when: 'Monday to Friday at 07:30', last: 0, note: '', on: true, now: false, erase: true }, { id: 'brain', kind: 'brain', name: 'The brain reads your day', when: 'Every day at 22:00', last: 0, note: 'missed today', on: true, now: false, erase: false }, { id: 'check:tide', kind: 'check', name: 'Tide check', when: 'Every hour', last: 0, note: '', on: false, now: false, erase: true }], update: 'none' };

const out = {};
const v = D.view(made), text = JSON.stringify(v);
out.view = v;
out.leaks = SECRET.filter((s) => text.includes(s) || text.includes(JSON.stringify(s).slice(1, -1)));
out.setOutside = Object.keys(v.set).filter((k) => !Object.prototype.hasOwnProperty.call(D.KEYS, k));
out.handOutside = Object.keys(v.hand).filter((k) => !D.HAND.has(k));
out.keys = Object.keys(D.KEYS);
out.hand = [...D.HAND];
out.both = Object.keys(D.KEYS).filter((k) => D.HAND.has(k));

// the checks, with nothing behind them: '' is a yes, anything else is the reason
const c = { voices: made.voices, apps: apps.map((a) => a.name), accounts: ['claude_ai_Postbox'], barred: D.barred(apps), effort: true };
const why = (k, val) => D.check(k, val, c);
out.handRefused = Object.fromEntries([...D.HAND].map((k) => [k, [why(k, true), why(k, false), why(k, 0), why(k, 'x'), why(`${k}.home`, 'x')]]));
out.unknown = [why('nosuch', true), why('', true), why(undefined, true), why(null, 1), why({}, 1), why(['wake'], true), why('__proto__', true), why('constructor', true), why('toString', true),
  why('turnModel', 2), why('follow', true), why('abilities', { weather: false }), why('talkKey', 'ctrl+alt+k'), why('projectsFolder', 'x'), why('noticeJobs', ['x']), why('keys', 'x')];
out.limits = Object.fromEntries(Object.entries(D.KEYS).filter(([, r]) => r.kind === 'measure').map(([k, r]) => [k, { lim: r.lim, tuned: TUNING[k] ? TUNING[k].slice(1) : null,
  under: why(k, r.lim[0] - 0.01), over: why(k, r.lim[1] + 0.01), low: why(k, r.lim[0]), high: why(k, r.lim[1]), odd: [why(k, '3'), why(k, NaN), why(k, Infinity), why(k, null), why(k, true), why(k, [3])] }]));
out.noLimit = [why('dailyBudget', 0), why('dailyBudget', false), why('dailyBudget', null), why('dailyBudget', 1)];
out.watch = [why('messageWatch', false), why('messageWatch', 30), why('messageWatch', 5), why('messageWatch', true)];
out.flags = Object.fromEntries(Object.entries(D.KEYS).filter(([, r]) => r.kind === 'flag').map(([k]) => [k, [why(k, true), why(k, false), why(k, 1), why(k, 'true'), why(k, null), why(k, undefined)]]));
out.choices = Object.fromEntries(Object.entries(D.KEYS).filter(([, r]) => r.kind === 'choice').map(([k, r]) => [k, { all: (typeof r.of === 'function' ? r.of(c) : r.of).map((x) => why(k, x)),
  bad: [why(k, 'nosuch'), why(k, true), why(k, 1), why(k, ['name']), why(k, null)] }]));
out.some = [why('noticeOff', []), why('noticeOff', ['disk', 'battery']), why('noticeOff', ['disk', 'disk']), why('noticeOff', ['nonsense']), why('noticeOff', 'disk'), why('noticeOff', [['disk']])];
out.app = [why('app', { name: 'weather', on: false }), why('app', { name: 'railtime', on: true }), why('app', { name: 'nosuch', on: true }), why('app', { name: 'weather' }), why('app', { name: 'weather', on: 'yes' }),
  why('app', 'weather'), why('app', null), why('app', { name: '__proto__', on: true })];
// an app that cannot work here (not for their country, its program is not on this PC) is not switched on from the window; off stays theirs
out.barred = { map: D.barred(apps), on: [why('app', { name: 'railtime', on: true }), why('app', { name: 'ferrymap', on: true })], off: [why('app', { name: 'railtime', on: false }), why('app', { name: 'chatline', on: true })] };
// what widens is not a press: what it may see goes off here and never on; how hard it thinks only where that is read
out.oneWay = { see: [why('lookAtScreen', false), why('lookAtScreen', true), why('pointing', false), why('pointing', true)], effort: [why('effort', 'high'), D.check('effort', 'high', { ...c, effort: false })],
  anyHour: [why('autoBriefing', true), D.check('autoBriefing', true, { ...c, anyHour: true }), D.check('autoBriefing', false, { ...c, anyHour: true })] };
out.account = [why('account', 'claude_ai_Postbox'), why('account', 'claude_ai_Daybook'), why('account', 'claude-in-chrome'), why('account', 'nosuch'), why('account', { name: 'claude_ai_Postbox' }), why('account', true)];
out.text = { you: [why('you', 'Robin'), why('you', 'Zo\u00eb'), why('you', 'Robin Lee'), why('you', ''), why('you', 'R'.repeat(25)), why('you', '<b>'), why('you', 5), why('you', 'Robin\n')],
  city: [why('city', 'Port Elm'), why('city', ''), why('city', 'St. Anne-sur-Mer'), why('city', 'http://x.example'), why('city', 'P'.repeat(41)), why('city', ['Port Elm']), why('city', 'C:\\x')] };
// which accounts ride along, from what the sessions' logs said (features/models/claude-code/connectors.js)
const CN = require(path.join(ROOT, 'app/features/models/claude-code/connectors.js')), t0 = Date.now();
out.accountList = CN.shown({ seen: { claude_ai_Postbox: 0, claude_ai_Daybook: 0, 'claude-in-chrome': 0, claude_ai_Ledgerline: 0 }, used: { claude_ai_Postbox: t0 - 86400e3, claude_ai_Ledgerline: t0 - 86400e3 }, tools: {} },
  { off: ['Ledgerline'] }, t0);
// what they switched off themselves: the brain goes by that, and not by what is only unused
out.ownerOff = [CN.ownerOff({ seen: { claude_ai_Postbox: 0, claude_ai_Daybook: 0, 'claude-in-chrome': 0, claude_ai_Ledgerline: 0 }, used: {}, tools: {} }, { off: ['Ledgerline', 'claude-in-chrome', 'claude_ai_Unseen'] }), CN.ownerOff({ seen: { claude_ai_Postbox: 0 } }, undefined), CN.ownerOff({ seen: { claude_ai_Postbox: 0 } }, CN.choose({ off: ['claude_ai_Postbox'] }, 'claude_ai_Postbox', true))];
out.voice = [why('voice', 'wren'), why('voice', 'server:https://tts.larkhaven.example/v1#m@v'), why('voice', 'chatterbox')];

// the desk itself, with stand-ins for the parts it hands a change to
const sent = [], logs = [], handled = [], offed = [], submitted = [];
let harnessNow = 'claude-code', doctorRuns = 0, healed = [], saves = 0, quiet = null, talkOk = true, quietTakes = true, pcState = { res: null, idle: false }, sign = { can: true, needs: 'a paid plan', yes: false }, looks = 0, opened = 0;
const J = Object.assign(new EventEmitter(), { P, settings: JSON.parse(JSON.stringify(settings)), log: (m) => logs.push(m), save: () => { saves++; for (const fn of J.saved) fn(); }, saved: [],
  onSave: (fn) => J.saved.push(fn), of: (n) => (J.settings[n] = J.settings[n] || {}), sendTo: (role, m) => sent.push([role, m]), hasRole: () => true, handlers: {}, onMessage: (t, fn) => { J.handlers[t] = fn; },
  handle: (m, ws) => handled.push([m, ws && ws.role]), abilities: { list: () => apps }, voiceChoices: () => made.voices, voiceLabels: () => made.labels, chosenVoice: () => 'lark', isMuted: () => false,
  setVoice: (n) => n === 'wren', setTalk: (how) => (talkOk ? { ok: true, say: '' } : { ok: false, say: 'I need to know your voice first. Say "learn my voice", then ask me again.' }), harnessDescribe: () => 'Halden Code',
  L: { isQuiet: () => quiet !== null, setQuiet: (on, min) => { if (quietTakes) quiet = on ? min : null; } }, models: { state: () => [{ part: 'lane', key: true }] }, s: {}, submit: (t) => submitted.push(t), pcmode: { state: () => pcState }, signin: { state: () => sign, look: () => { looks++; }, open: () => { opened++; } },
  harnessChosen: () => harnessNow, doctor: { run: (cb) => { doctorRuns++; cb(DOCTOR); } }, cure: { heal: (rows) => { healed.push(rows.map((r) => r.cure)); return rows.map((r) => r.cure); } }, newversion: { state: () => 'ready' },
  harness: { accounts: () => accounts, accountOff: (n) => { offed.push(n); accounts = accounts.map((a) => (a.name === n ? { ...a, on: false } : a)); return true; } } });
require(path.join(ROOT, 'app/core/engine/settings/settingsdesk.js'))(J);
fs.writeFileSync(P.data('schedule.json'), '\uFEFF' + JSON.stringify([{ name: 'Morning news', at: ['07:30', '12:30'], days: 'weekdays', prompt: 'x' }, { name: 'Once', at: '10:00', on: '2026-12-30', prompt: 'x' }]));
const ranged = []; J.runs = { allOff: () => false, list: () => made.runs, change: (id, to) => { ranged.push([id, to]); return id === 'brain' && to === 'erase' ? 'This one can only be switched off.' : ''; } };
const stage = { role: 'stage' }, main = { role: 'main' };
const press = (key, value, ws = stage) => { const s0 = saves, before = JSON.stringify(J.settings), h0 = handled.length, n0 = sent.length; J.handlers.setting({ t: 'setting', key, value }, ws);
  const m = sent.length > n0 ? sent[sent.length - 1] : null;
  return { told: m && m[0] === 'stage' ? { t: m[1].t, key: m[1].key, ok: m[1].ok, why: m[1].why, view: !!m[1].v } : null, saved: saves - s0, same: JSON.stringify(J.settings) === before, handed: handled.slice(h0) }; };

J.handlers.settingsopen({ t: 'settingsopen' }, main);
out.notTheStage = { open: sent.length, press: press('colleague', false, main) };
J.handlers.settingsopen({ t: 'settingsopen' }, stage);
out.opened = sent.map(([role, m]) => [role, m.t, Object.keys(m).sort().join(',')]);
out.looked = looks;      // (whether they are signed in is asked as the window opens, of the part that knows)
out.refused = { developer: press('developer', false), takeBack: press('takeBack', true), brain: press('brain', { home: 'x' }), harness: press('harness', 'opencode'), voiceEngine: press('voiceEngine', 'kokoro'),
  local: press('local', { model: 'x' }), nosuch: press('nosuch', 1), over: press('silence', 99), noLimit: press('dailyBudget', 0), app: press('app', { name: 'nosuch', on: true }),
  voice: press('voice', 'server:https://tts.larkhaven.example/v1#m@v'), barred: press('app', { name: 'railtime', on: true }), seeOn: press('lookAtScreen', true), pointOn: press('pointing', true), nested: press('claude-code', { provider: 'x' }), proto: press('__proto__', { developer: true }) };
// (the health check answers after the window was told how things stand: it is in what the window is told next)
out.health = { runs: doctorRuns, shown: sent[sent.length - 1][1].v.health, runs2: sent[sent.length - 1][1].v.runs, update: sent[sent.length - 1][1].v.update, effort: sent[sent.length - 1][1].v.effort,
  leak: /Users|\\\\|:\/\/|\bhim\b|\bhis\b|\bhe\b/.test(JSON.stringify(sent[sent.length - 1][1].v.health)) };
out.lands = { colleague: press('colleague', false), colleagueNow: J.settings.colleague, budget: press('dailyBudget', 2.5), budgetNow: J.settings.dailyBudget,
  briefingOff: press('autoBriefing', false), briefingGone: !('autoBriefing' in J.settings), effort: press('effort', 'high'), effortNow: J.settings['claude-code'].effort, providerKept: J.settings['claude-code'].provider,
  appOff: press('app', { name: 'weather', on: false }), appOn: press('app', { name: 'chatline', on: true }), abilities: J.settings.abilities,
  notices: press('noticeOff', ['battery']), noticesNow: [J.settings.noticeOff, 'downloadNotices' in J.settings], watchOff: press('messageWatch', false), watchNow: J.settings.messageWatch,
  quiet: press('quiet', '30'), quietNow: quiet, quietOff: press('quiet', 'off'), quietThen: quiet };
out.routed = { wake: press('wake', false), silence: press('silence', 3.5), speaks: press('speaks', false), dictation: press('dictation', 'model'), pcmode: press('pcmode', 'low'), stage: press('stage', false),
  hush: press('hush'), restart: press('restart'), voice: press('voice', 'wren'), talk: press('talk', 'follow') };
// the new rows: each lands where it belongs, and a bad one changes nothing
const profile = () => JSON.parse(fs.readFileSync(P.data('profile.json'), 'utf8')), shown = () => sent[sent.length - 1][1].v;
out.profile = { you: press('you', 'Robin'), city: press('city', 'Port Elm'), now: profile(), shown: [shown().you, shown().city], none: press('city', ''), then: profile(), bad: press('you', 'Robin Lee'), after: profile() };
// a profile that cannot be read as it is (half written, a wrong comma) is never written over
const whole = fs.readFileSync(P.data('profile.json'), 'utf8'), half = '{ "name": "Sam Larkin", "assistant": "Mira", "country": "CH", ';
fs.writeFileSync(P.data('profile.json'), half); out.broken = { you: press('you', 'Alder'), city: press('city', 'Tarnwick'), file: fs.readFileSync(P.data('profile.json'), 'utf8') === half };
fs.writeFileSync(P.data('profile.json'), '[1]'); out.broken.list = [press('you', 'Alder').told.ok, fs.readFileSync(P.data('profile.json'), 'utf8')];
fs.rmSync(P.data('profile.json')); out.broken.none = [press('you', 'Alder').told.ok, profile()]; fs.writeFileSync(P.data('profile.json'), whole);
// "What it may do": three rows, both ways, each its own line of trust.json and the rest of that file kept
const TRUST = P.data('tracking', 'trust.json'), trust = () => JSON.parse(fs.readFileSync(TRUST, 'utf8')), three = () => ['mayCalendar', 'mayMail', 'mayPlay'].map((k) => shown().set[k]);
out.may = { missing: press('mayMail', 'ask'), made: trust() };
const other = { kinds: { 'files: tidy kites': { level: 'ask', yes: 2 } }, seen: 7 }; fs.writeFileSync(TRUST, '\uFEFF' + JSON.stringify({ ...other, rows: { mail: 'ask', lamps: 'ask' } }));
out.may.ways = [['mayCalendar', 'calendar'], ['mayMail', 'mail'], ['mayPlay', 'play']].map(([k, row]) => { const ask = press(k, 'ask'), a = [trust().rows[row], shown().set[k]], act = press(k, 'act'); return [ask.told.ok, ...a, act.told.ok, row in trust().rows, shown().set[k], ask.saved + act.saved]; });
out.may.kept = trust(); out.may.other = { ...other, rows: { lamps: 'ask' } };
fs.writeFileSync(TRUST, '{ "rows": { "play": '); out.may.broken = [press('mayPlay', 'act').told, press('mayMail', 'ask').told, fs.readFileSync(TRUST, 'utf8'), three()];
fs.writeFileSync(TRUST, '[1]'); out.may.list = [press('mayMail', 'ask').told.ok, fs.readFileSync(TRUST, 'utf8')];
fs.writeFileSync(TRUST, '{"rows":["mail"],"seen":7}'); out.may.odd = [press('mayCalendar', 'ask').told.ok, three(), trust()];
fs.writeFileSync(TRUST, '{"rows":{"calendar":null,"mail":"","play":"act"}}'); press('mayPlay', 'act'); out.may.blank = three(); fs.rmSync(TRUST);
out.accounts = { off: press('account', 'claude_ai_Postbox'), offed: offed.slice(), shown: shown().accounts, again: press('account', 'claude_ai_Postbox'), on: press('account', 'claude_ai_Daybook'),
  fixed: press('account', 'claude-in-chrome'), offedAfter: offed.slice() };
out.run = { bad: [why('run', 'x'), why('run', { id: 'at:news' }), why('run', { id: 'at:news', to: 'delete' })].every(Boolean), off: press('run', { id: 'at:news', to: 'off' }).told.ok, no: press('run', { id: 'brain', to: 'erase' }).told, ranged };
out.teach = { press: press('teach'), said: submitted.slice(), tap: Date.now() - J.s.viaTap < 5000 };
// the sign-in: the word hands it to the part that opens that program's own window; where there is none to open it is refused
sign = { can: false, needs: '', yes: null }; out.signin = { none: press('signin'), openedNone: opened, shownNone: shown().thinks };
sign = { can: true, needs: 'a paid plan', yes: false }; Object.assign(out.signin, { press: press('signin'), opened, looks, shown: shown().thinks });
out.lights = Object.fromEntries(['offers', 'homecoming', 'closeDay', 'getReady', 'updateNotice', 'notice', 'lookAtScreen', 'pointing'].map((k) => { const p = press(k, false); return [k, [p.told.ok, p.saved, J.settings[k], shown().set[k]]]; }));
out.numbers = { idle: press('idleAfter', 20), idleNow: J.settings.idleAfter, nudges: press('nudgesPerDay', 2), watch: press('messageWatch', 30), watchNow: J.settings.messageWatch,
  briefing: press('autoBriefing', true), briefingNow: J.settings.autoBriefing };
// the two words that do one thing for the health: check again, and start the brain's own program (the doctor's cure)
out.acts = { check: press('check'), runs: doctorRuns, start: press('startbrain'), healed: healed.slice() };
// how hard it thinks is read by one program only: with another, it is not shown as a choice and a press is refused
harnessNow = 'opencode'; out.effortOther = { press: press('effort', 'low'), shown: shown().effort, now: J.settings['claude-code'].effort }; harnessNow = 'claude-code';
// "autoBriefing": false in the file is a third thing (it offers one at any hour): not a light, and not changed by a press
J.settings.autoBriefing = false; out.anyHour = { press: press('autoBriefing', true), shown: [shown().anyHour, shown().set.autoBriefing], now: J.settings.autoBriefing }; delete J.settings.autoBriefing;
talkOk = false;
out.talkRefused = press('talk', 'open');
quietTakes = false;
out.quietNotTaken = press('quiet', 'until');
out.safeAfter = { developer: J.settings.developer, takeBack: J.settings.takeBack, brain: J.settings.brain, harness: J.settings.harness, voiceEngine: J.settings.voiceEngine };

// a change made elsewhere (by voice, the tray, the file) is told again, once, and only when something shown changed
(async () => {
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  let n = sent.length;
  J.settings.popups = false; J.save(); J.save();
  await wait(700);
  out.pushed = { n: sent.length - n, popups: sent.length > n ? sent[sent.length - 1][1].v.set.popups : null, role: sent.length > n ? sent[sent.length - 1][0] : null };
  n = sent.length; J.settings.workers = false; J.save();
  await wait(700);
  out.notShownNotPushed = sent.length - n;
  // the PC's state changes: told once, as words that hold no program's name
  n = sent.length; pcState = { res: { game: 'Starfall.exe', level: 1, ram_short: false }, idle: false }; J.emit('pc:resources', pcState.res); J.emit('pc:resources', pcState.res);
  await wait(700);
  out.pcPushed = { n: sent.length - n, pc: sent.length > n ? sent[sent.length - 1][1].v.pc : null, leak: JSON.stringify(sent[sent.length - 1][1]).includes('Starfall') };
  n = sent.length; J.emit('pc:resources', pcState.res); await wait(700);
  out.pcSame = sent.length - n;
  // the voice wrote one of the three rows: told once
  n = sent.length; fs.writeFileSync(`${TRUST}.x`, '{"rows":{"play":"ask"}}'); fs.renameSync(`${TRUST}.x`, TRUST); await wait(700);
  out.may.pushed = [sent.length - n, sent[sent.length - 1][1].v.set.mayPlay];
  out.logLeaks = SECRET.filter((s) => logs.join('\n').includes(s)).concat(['Robin', 'Port Elm'].filter((s) => logs.join('\n').includes(s)));
  console.log(JSON.stringify(out));
  fs.rmSync(home, { recursive: true, force: true });
  process.exit(0);
})();
