"""25 Dec 2026: "the settings tab need an entirely full rework". Settings is one window on the brain screen
(app/features/screen/os/web/settings.js): nine pages, each one column of rows (30 Dec 2026: two columns with tabs above them were hard
to read). A light, a slider or a word is pressed there and sends one key of the app's fixed list (engine/settings/settingsdesk.js). A
fact is a sentence. What only their own hand changes (what the brain reads, who
reads for it, what it thinks with, every safety setting) has no light: a word, and a door to where it is changed.
The real page runs here in node, on a made-up person (Sam, an assistant called Mira, an outside AI called Halden)."""
import json, os, re, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

JS = r"""
const D = require(process.env.SETTINGS_ROOT + '/app/core/engine/settings/settingsdesk.js');
const settings = { wake: true, follow: true, talk: 'name', silence: 3, sensitivity: 0.35, volume: 1, speed: 1.05, maxChars: 1400, startTimeout: 8, followTimeout: 6, openMinutes: 5, nudgesPerDay: 3,
  harness: 'claude-code', 'claude-code': { effort: 'medium', extraArgs: ['--one'] }, developer: true, takeBack: false, speaker: 0.45, noticeOff: ['disk'], messageWatch: 40, dictationTidy: 'light',
  abilities: { railtime: false, chatline: false }, local: { model: 'ollama/fennel-small' } };
const apps = [{ name: 'railtime', dir: 'x', own: false, on: false, missing: ['only for people in CH (country in self/settings/profile.json)'], manifest: { description: 'Trains', nudges: [{}] } },
  { name: 'weather', dir: 'x', own: false, on: true, missing: [], manifest: { description: 'The weather' } }, { name: 'chatline', dir: 'x', own: false, on: false, missing: [], manifest: { description: 'Messages' } },
  { name: 'ledger', dir: 'x', own: true, on: true, missing: [], learnt: '2026-12-02', manifest: { description: 'Their own ledger', watch: { run: ['ledger.py', 'unread'], what: 'Ledger' } } }];
const HEALTH = D.healthOf([...Array.from({ length: 40 }, () => ({ ok: true })), { what: 'room on the disk', ok: false, why: '1.2 GB free where his data is', fix: 'free at least 2 GB on that drive', cure: '' },
  { what: 'the brain\'s own program', ok: false, why: 'it is not running, so nothing new is read', fix: 'nothing for you to do: he starts it himself', cure: 'brain-run' }]);
const accounts = [{ name: 'claude_ai_Postbox', label: 'Postbox', on: true, fixed: false }, { name: 'claude_ai_Daybook', label: 'Daybook', on: false, fixed: false }, { name: 'browser-link', label: 'The browser', on: true, fixed: true }];
const made = (more = {}, other = {}) => D.view({ settings: { ...settings, ...more }, name: 'Mira', you: 'Sam', city: 'Larkhaven', version: '9.9.9', voices: ['lark', 'wren'], labels: { lark: 'Lark', wren: 'Wren' }, voice: 'lark',
  muted: false, quiet: 'off', apps, thinks: 'Halden Code', signin: { can: true, needs: 'a paid plan', yes: true }, voiceprint: true, leftOut: 4, keys: {}, accounts, pc: { idle: false, game: false, short: false, busy: false }, health: HEALTH, runs: [{ id: 'at:news', kind: 'at', name: 'Morning news', when: 'Monday to Friday at 07:30', last: 0, note: '', on: true, now: false, can: ['less', 'more', 'later'], erase: true }, { id: 'brain', kind: 'brain', name: 'The brain reads your day', when: 'Every day at 22:00', last: 0, note: 'missed today', on: true, now: false, can: [], erase: false }, { id: 'check:tide', kind: 'check', name: 'Tide check', when: 'Every hour', last: 0, note: '', on: false, now: false, can: ['more'], erase: true }], update: 'none', ...other });
const READS = { possible: true, barred: false, mode: 'nightly', running: true, waits: 0, of: 12, lines: 42, held: 6, aside: 2, once: 20, night: 10, reader: 'Halden', leaves: true };
// the brain's counts (brain counts): the last reading yesterday at 22:00, the next one tomorrow at 13:00
const hour = (days, h) => { const d = new Date(Date.now()); d.setDate(d.getDate() + days); d.setHours(h, 0, 0, 0); return Math.round(d / 1000); };
const COUNTS = { running: true, next: hour(1, 13), last: { at: hour(-1, 22), read: 3, pages: 5, tidied: 8 }, papers: { on: false, filed: 0, held: 0 }, looks: { on: false },
  reader: { name: 'Halden', leaves: true, meanwhile: false }, pages: { all: 312, personal: 18 }, check: { asked: 9, answered: 9 } };
const BRAIN = { '/api/reads': READS, '/api/counts': COUNTS };
const before = fetch; set('fetch', async (u) => (BRAIN[u] ? (net.asked.push(u), { ok: true, status: 200, headers: { get: () => '1' }, json: async () => BRAIN[u] }) : before(u)));

const text = (e) => e.textContent.replace(/\s+/g, ' ').trim(), has = (e, c) => e.classList.contains(c);
const W = () => ids.wins.children.find((e) => e.all().some((x) => has(x, 'parts'))), all = () => W().all(), part = () => all().find((e) => has(e, 'part'));
const button = (t, from = all()) => { const b = from.filter((e) => e.tagName === 'BUTTON'); return b.find((e) => text(e) === t) || b.find((e) => text(e).startsWith(t)); };
const click = async (t, from) => { const b = button(t, from); if (!b || b.disabled) return false; b.onclick({}); await rest(); return true; };
const ticks = () => part().all().filter((e) => has(e, 'tick') || has(e, 'opt')).map((e) => [text(e), e.role, e.ariaChecked]);
const lineOf = (t, kind) => part().all().find((e) => has(e, kind) && text(e).startsWith(t));
const told = () => sent.filter((m) => m.t === 'setting').map((m) => [m.key, m.value]), reads = () => net.asked.filter((u) => u === '/api/reads').length, counted = () => net.asked.filter((u) => u === '/api/counts').length;
const push = (more, v = made()) => app({ t: 'settings', v, ...more });

out.quietBefore = [sent.filter((m) => /^setting/.test(m.t)).length, reads()];
screenOf.openSettings('brain'); await rest();
out.asked = sent.filter((m) => m.t === 'settingsopen').length; out.title = [W().all().find((e) => e.tagName === 'H1').textContent, W().all().filter((e) => has(e, 'word')).map((e) => e.children[1].kids[0])];
// your brain: looked at once, never asked again by itself
await pass(60000); out.brain = { reads: reads(), counted: counted(), text: text(part()), ticks: ticks().length, lights: part().all().filter((e) => e.role === 'checkbox' || e.role === 'radio').length };
await click('How to change'); out.brain.how = text(part()).includes('\u201clooks\u201d');
await click('How to take something back'); out.brain.back = text(part()).includes('Say so in a conversation');
// a reading earlier today, papers and looks on, not every question answered, and another reader for now
Object.assign(COUNTS, { next: hour(0, 23), last: { at: hour(0, 12), read: 1, pages: 1, tidied: 0 }, papers: { on: true, filed: 4, held: 1 }, looks: { on: true }, reader: { name: 'fennel-small, on this PC', leaves: false, meanwhile: true }, check: { asked: 9, answered: 7 } });
Object.assign(READS, { reader: 'fennel-small, on this PC', leaves: false }); await click('Apps'); await click('Your brain'); out.brain.other = text(part()); Object.assign(READS, { reader: 'Halden', leaves: true });
Object.assign(COUNTS, { last: null }); await click('Apps'); await click('Your brain'); out.brain.never = text(part()).includes('It has not read yet.');
BRAIN['/api/counts'] = null; await click('Apps'); await click('Your brain'); out.brain.none = [text(part()).includes('What it holds'), text(part()).includes('Papers you drop in'), text(part()).includes('Documents')]; BRAIN['/api/counts'] = COUNTS;
await push(); out.sentence = text(all().find((e) => has(e, 'now')));
await click('Talking'); out.talking = { ticks: ticks(), text: text(part()), folded: !text(part()).includes('Pause ends a request') }; await click('Fine tuning'); out.talking.fine = text(part());
const was = reads(); await click('Your brain'); out.brain.again = [reads() - was, counted() - was]; await click('Talking');

// a light, a choice, a number: each one key of the list, and what it says is what the app answered
await click('Wake word'); await click('Open conversation');
const more = (t) => click('+', lineOf(t, 'measure').all()), less = (t) => click('\u2212', lineOf(t, 'measure').all());
await more('Pause ends a request'); await less('Waits for you to start'); await more('Wakes'); await click('Change', lineOf('Voice', 'plain').all()); await click('Wren'); await click('Stop talking'); await click('Tidied well');
out.notYet = ticks().find((t) => t[0].startsWith('Wake word'))[2];
await push({ key: 'talk', ok: false, why: 'Nobody\u2019s voice is known yet.' }); const open = lineOf('Open conversation', 'opt'), row = lineOf('When it listens', 'pick');
out.refused = [has(open, 'bad') && has(row, 'bad'), text(row).includes('Nobody\u2019s voice is known yet.'), open.ariaChecked, ticks().find((t) => t[0] === 'Listens on')[2]];
await push({ key: 'wake', ok: true, why: '' }, made({ wake: false })); out.landed = [has(lineOf('Wake word', 'tick'), 'lit'), lineOf('Wake word', 'tick').ariaChecked, has(lineOf('Open conversation', 'opt'), 'bad')];
await push({}, made({ silence: 10 })); const top = lineOf('Pause ends a request', 'measure'); out.limit = [text(top), button('+', top.all()).disabled, button('\u2212', top.all()).disabled, await more('Pause ends a request')];

// the slider: moved, it says the number it stands on and sends nothing; let go, it sends one. The one that wakes counts the other way
const slide = (t) => lineOf(t, 'measure').all().find((e) => e.tagName === 'INPUT'), n1 = told().length, sl = slide('Loudness');
out.slider = [[sl.type, sl.min, sl.max, sl.step, sl.value]]; sl.value = '0.5'; sl.oninput({ target: sl }); out.slider.push(text(lineOf('Loudness', 'measure')).includes('soft'), told().length - n1);
sl.onchange({ target: sl }); const wk = slide('Wakes'); out.slider.push(wk.value); wk.value = '0.9'; wk.oninput({ target: wk }); wk.onchange({ target: wk }); await rest(); out.slider.push(told().slice(n1)); const n2 = told().length;

// the two typed lines: plain words, kept through a redraw, sent on Enter and only when they differ
const field = (t) => lineOf(t, 'field').all().find((e) => e.tagName === 'INPUT');
const type = async (t, s, key) => { const f = field(t); f.value = s; f.oninput({ target: f }); if (key) f.onkeydown({ key, target: f }); await rest(); };
out.fields = part().all().filter((e) => e.tagName === 'INPUT' && e.type === 'text').map((e) => [e.type, e.value, e.maxLength]);
await type('It calls you', 'Robin'); await push({}, made({ silence: 10 })); out.kept = field('It calls you').value; await type('It calls you', ' Robin ', 'Enter'); await type('Where you are', 'Larkhaven', 'Enter');
await push({ key: 'you', ok: false, why: 'One word, letters only, 24 at most.' }, made({ silence: 10 })); out.fieldRefused = [has(lineOf('It calls you', 'field'), 'bad'), text(lineOf('It calls you', 'field')).includes('One word'), field('It calls you').value];
await push({ key: 'you', ok: true, why: '' }, made({}, { you: 'Robin' })); out.fieldLanded = [field('It calls you').value, has(lineOf('It calls you', 'field'), 'lit')];
await type('Where you are', '', 'Enter');

await click('Thinking'); out.thinking = { ticks: ticks(), text: text(part()) }; await click('High'); await click('Start it afresh');
Object.assign(READS, { names: { history: 'Browser history', mail: 'Mail' }, others: { history: 'nightly', mail: 'nightly' }, through: { mail: 'claude_ai_Postbox' } }); await click('Your brain'); out.accounts = { ticks: ticks(), text: text(part()) }; await click('Postbox');
await click('How to switch one on'); out.accounts.how = text(part()).includes('Tell Mira: \u201cswitch on\u201d and its name.'); delete READS.names; delete READS.others; delete READS.through; await click('Thinking');
// not signed in: said at the top and in its line, in red, with the word that opens the sign-in. Signed in, the word is gone
const sg = () => lineOf('Halden Code', 'plain'), away = { can: true, needs: 'a paid plan', yes: false };
await push({}, made({}, { signin: away })); out.signin = { top: text(all().find((e) => has(e, 'now'))), word: text(all().find((e) => has(e, 'word') && text(e).startsWith('Thinking'))), line: text(sg()), bad: has(sg(), 'bad') };
await click('Talking'); await click('Mira is not signed in'); out.signin.jumps = text(part()).includes('Thinks with');
out.signin.door = await click('Sign in'); out.signin.opening = text(part()).includes('Its own window is opening. Finish there.');
await push({ key: 'signin', ok: false, why: 'There is no sign-in to open.' }, made({}, { signin: away })); out.signin.refused = [text(part()).includes('There is no sign-in to open.'), text(part()).includes('Its own window is opening')];
await push({}, made({}, { signin: { can: false, needs: '', yes: false } })); out.signin.noDoor = !button('Sign in', part().all());
await push(); out.signin.signed = [text(sg()), has(sg(), 'bad'), !button('Sign in', part().all()), text(part()).includes('Its own window')];
await click('By itself'); out.itself = { ticks: ticks().map((t) => t[0] + ':' + t[2]), text: text(part()) }; await click('Battery'); await click('Offers help'); await click('30 min'); await more('Unasked work'); await click('Looks for new messages');
await push({}, made({}, { apps: apps.filter((a) => !a.manifest.watch) })); out.itself.unwatched = text(part()).includes('Looks for new messages'); await push();
const mayWord = () => text(all().find((e) => has(e, 'word') && text(e).startsWith('What it may do'))), mayRow = (t) => lineOf(t, 'pick'), asks = (t) => click('Asks first', mayRow(t).all());
await click('What it may do'); out.may = { word: mayWord(), text: text(part()), ticks: ticks(), buttons: part().all().filter((e) => e.tagName === 'BUTTON').length }; for (const t of ['Your calendar', 'Sorting mail', 'Playing things']) await asks(t);
await push({ key: 'mayMail', ok: true, why: '' }, made({}, { rows: { mail: 'ask' } })); out.may.one = [mayWord(), text(mayRow('Sorting mail')), text(mayRow('Your calendar'))]; await click('Just does it', mayRow('Sorting mail').all());
await push({ key: 'mayPlay', ok: false, why: 'Mend it first.' }, made({}, { rows: { mail: 'ask', play: 'ask' } })); out.may.two = [mayWord(), has(mayRow('Playing things'), 'bad'), text(mayRow('Playing things')).includes('Mend it first.')]; await push();
await click('Apps'); out.apps = { ticks: ticks(), railtime: [text(lineOf('Railtime', 'plain')), lineOf('Railtime', 'plain').all().some((e) => e.tagName === 'BUTTON')] }; await click('Weather'); await click('Chatline'); await click('Teach it an app');
await click('Safety'); out.safety = { folded: text(part()) }; const shut = part().all().filter((e) => e.tagName === 'BUTTON').map(text); await click('Show them all'); out.safety = { ...out.safety, shut, ticks: ticks().map((t) => t[0]), bad: part().all().filter((e) => has(e, 'plain') && has(e, 'bad')).map(text), plain: part().all().filter((e) => has(e, 'plain')).map(text), buttons: part().all().filter((e) => e.tagName === 'BUTTON').map(text) };
out.wants = text(all().find((e) => has(e, 'now'))); await click('This PC'); out.pc = { dim: has(lineOf('Pop-ups', 'tick'), 'dimmed'), ticks: ticks().map((t) => t[0] + ':' + t[2]), text: text(part()) };
await push({}, made({}, { pc: { idle: false, game: true, short: false, busy: true } })); out.pc.game = text(part()).includes('Now: a game is in front, Mira keeps out of its way.');
await push({}, made({}, { pc: null })); out.pc.none = text(part()).includes('Now:'); await push(); await more('Goes idle after'); await click('Low power'); await click('Show the brain');
await click('2 safety settings'); out.jump = text(part().children[0]);
out.told = told(); out.checked = told().map(([k, val]) => D.check(k, val, { voices: ['lark', 'wren'], apps: apps.map((a) => a.name), accounts: ['claude_ai_Postbox'] }));
out.keys = Object.keys(D.KEYS); out.hand = [...D.HAND];
out.inputs = all().filter((e) => ['INPUT', 'TEXTAREA', 'SELECT', 'FORM', 'IFRAME'].includes(e.tagName)).length;

// this PC: the health check first, and the word that runs it again
await click('This PC'); out.health = { text: text(part()), bad: part().all().filter((e) => has(e, 'plain') && has(e, 'bad')).map(text), word: text(all().find((e) => has(e, 'word') && text(e).startsWith('This PC'))) };
await click('Check again'); await push({}, made({}, { health: D.healthOf(Array.from({ length: 42 }, () => ({ ok: true }))) })); out.health.well = [text(part()).includes('All well. 42 checks.'), text(all().find((e) => has(e, 'word') && text(e).startsWith('This PC')))];
await push({}, made({}, { health: null })); out.health.none = text(part()).includes('Checking'); await push({}, made({ stage: false })); out.dim = has(lineOf('Pop-ups', 'tick'), 'dimmed');
await push({}, made({}, { update: 'ready' })); out.update = text(part()).includes('Version 9.9.9. A new version is ready: tell Mira \u201cupdate yourself\u201d.'); await push();
out.aboutHow = [await click('How to change'), text(part()).includes('settings.json')];
// what the file may hold and the window's limits do not: said as what it is, and a word never moves it the wrong way
await push({}, made({ idleAfter: 0 })); const idle = lineOf('Goes idle after', 'measure'); out.zero = [text(idle), button('\u2212', idle.all()).disabled, button('+', idle.all()).disabled]; await more('Goes idle after');
await push({}, made({ idleAfter: 240 })); const far = lineOf('Goes idle after', 'measure'); out.far = [button('+', far.all()).disabled, button('\u2212', far.all()).disabled]; await less('Goes idle after');
await click('By itself'); await push({}, made({ dailyBudget: 0, autoBriefing: false })); const cost = lineOf('Unasked work', 'measure');
out.zero.push(text(cost), button('\u2212', cost.all()).disabled, text(lineOf('Begins by itself', 'plain')), ticks().some((t) => t[0].startsWith('Begins by itself')));
await click('Routines'); out.daily = text(part()); out.unasked = text(part()).includes('Erase'); out.runs = [await click('Morning news'), await click('Change') && await click('Erase'), text(part()).includes('Yes, erase'), await click('Yes, erase'), text(part()).includes('Yes, erase'), await click('Change'), text(part()).includes('Less oftenMore oftenLaterErase'), await click('Less often')]; await push({}, made({}, { runsOff: true })); out.alloff = text(part()); await push();
// how hard it thinks: only where it is read
await click('Thinking'); await push({}, made({}, { effort: false })); out.noEffort = [text(part()).includes('How hard it thinks'), ticks().map((t) => t[0])]; await push();
// what it may see, switched off: a plain line and the way for their own hand, no light to switch it on
await click('Safety'); await push({}, made({ lookAtScreen: false })); out.seeOff = { ticks: ticks().map((t) => t[0]), line: text(lineOf('Looks at your screen', 'plain')) }; await push();
// the top sentence when all is well, with the brain's counts and without; and safety alone in it
BRAIN['/api/plugs'] = { plugs: [{ name: 'Halden Code', says: 'heard today' }], wrong: [], reads: 'Last read at 22:00, next tonight.' };
Object.assign(COUNTS, { last: { at: hour(-1, 22), read: 3, pages: 5, tidied: 8 }, pages: { all: 312, personal: 18, projects: 7 } });
const fine = made({ developer: false, takeBack: true }, { health: D.healthOf([{ ok: true }]) });
await click('Your brain'); await push({}, fine); out.well = [text(all().find((e) => has(e, 'now')))]; out.projects = text(part()).includes('It knows 7 projects.');
BRAIN['/api/counts'] = null; await click('Apps'); await click('Your brain'); out.well.push(text(all().find((e) => has(e, 'now')))); BRAIN['/api/counts'] = COUNTS; await click('Apps'); await click('Your brain');
await push({}, made({ developer: false, takeBack: true, wake: false }, { health: D.healthOf([{ ok: true }]) })); out.well.push(text(all().find((e) => has(e, 'now'))));
await push({}, made({}, { health: D.healthOf([{ ok: true }]) })); out.safetyAlone = text(all().find((e) => has(e, 'now')));
// a brain that is not running: the word that starts it, and what it says once the app has taken it
Object.assign(READS, { running: false }); await click('Apps'); await click('Your brain'); out.start = [text(part()).includes('Not running.'), await click('Start it')];
await push({ key: 'startbrain', ok: true, why: '' }); out.start.push(text(part()).includes('It is starting. Open this page again in a moment.'), !button('Start it', part().all()));
Object.assign(READS, { running: true }); delete BRAIN['/api/plugs']; await click('Apps'); await click('Your brain'); await push();
out.later = told().slice(out.told.length); out.checked = told().map(([k, val]) => D.check(k, val, { voices: ['lark', 'wren'], apps: apps.map((a) => a.name), accounts: ['claude_ai_Postbox'] }));

// the door to "Get to know me", and the assistant gone
await click('Your brain'); await click('Get to know me'); out.know = ids.wins.children.length;
await app({ t: 'down' }); out.gone = { brain: text(part()).includes('Halden reads for your brain'), sentence: text(all().find((e) => has(e, 'now'))) };
await click('Apps'); const n = told().length; out.gone.apps = [text(part()), ticks().length, told().length - n];
await app({ t: 'up', kit: { css: '', scss: '', js: '' } }); out.back = sent.filter((m) => m.t === 'settingsopen').length;
"""

HIS = re.compile(r"\b(he|him|his)\b", re.I)


def run(check):
    rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        o, err = page(JS, SETTINGS_ROOT=ROOT.replace("\\", "/"), NOTSKYNET_HOME=home)
    if not o:
        check("the Settings window opens on the brain screen", False, err); return
    check("nothing about settings is said or fetched before the window is opened", o["quietBefore"] == [0, 0], str(o["quietBefore"]))
    check("opened, it asks the app once how things stand", o["asked"] == 1, str(o["asked"]))
    check("it is called Settings, and its nine pages stand side by side: none is behind a tab", o["title"] == ["Settings", ["Talking", "Thinking", "By itself", "What it may do", "Routines", "Apps", "Your brain", "Safety", "This PC"]], str(o["title"]))

    b = o["brain"]
    check("your brain: what it reads, who reads, what is plugged in, as the brain itself says", all(t in b["text"] for t in ("Running.", "Documents", "every night", "42 facts kept", "Get to know me",
          "Halden reads for your brain. The first pages of each paper go to it.", "Claude Code", "Other", "not heard", "Only your own hand changes what it reads")), b["text"])
    check("your brain, in the brain's own counts: the last reading and the next, what else it may read, what it holds",
          all(t in b["text"] for t in ("Last night it read 3 conversations, wrote on 5 pages and tidied 8.", "Next reading: tomorrow, 13:00.", "42 facts kept \u00b7 6 held back as private \u00b7 2 not understood",
                                       "Papers you drop inoff", "Looks at this PCYour projects, programs and document names, never what is in themoff",
                                       "312 pages, 18 of them personal. All 9 memory questions answered.")) and "for now" not in b["text"], b["text"])
    check("...and as they change: a reading today, papers and looks on, a question not answered, another reader for now",
          all(t in b["other"] for t in ("Last time it read 1 conversation and wrote on 1 page.", "Next reading: tonight, 23:00.", "Papers you drop in4 read \u00b7 1 held back as privateon", "Looks at this PCYour projects, programs and document names, never what is in themon",
                                        "fennel-small, on this PC reads for your brain for now. Nothing leaves this PC.", "312 pages, 18 of them personal. 7 of 9 memory questions answered.")) and b["never"] is True, b["other"])
    check("a brain that gives no counts: those lines are left out and the rest stands", b["none"] == [False, False, True], str(b["none"]))
    check("\"How to take something back\" unfolds where it is", b["back"] is True)
    check("your brain holds no light but the accounts': what the brain may read is not pressed here", b["ticks"] == 0 and b["lights"] == 0, str(b))      # (the accounts are the assistant's to tell: not here yet)
    check("the brain is looked at once when the window opens, not again by itself in a minute, and once more when its part is opened", (b["reads"], b["counted"]) == (1, 1) and b["again"] == [1, 1], str((b["reads"], b["counted"], b["again"])))
    check("\"How to change\" unfolds where it is, with the name in the brain's own file", b["how"] is True)

    t = o["talking"]
    lights = {x[0].split("Say \u201c")[0]: x[1:] for x in t["ticks"]}
    check("talking: the lights say what the made-up state says", lights.get("Wake word") == ["checkbox", "true"] and lights.get("Speaks its replies") == ["checkbox", "true"]
          and lights.get("By name each time") == ["radio", "false"] and lights.get("Listens on") == ["radio", "true"] and lights.get("Open conversation") == ["radio", "false"]
          and lights.get("Tidied") == ["radio", "true"] and lights.get("As heard") == ["radio", "false"], str(t["ticks"]))
    check("talking: names and numbers in words", all(x in t["text"] for x in ("Its nameMira", "Say \u201cHey Mira\u201d. Ctrl+Alt+J always works too.", "It calls you", "Where you areFor weather and trains", "wakes for nothingeasily", "VoiceLark", "Loudnessnormal", "Speeda little quick",
          "When it listensAfter each reply you can go on without its name.")), t["text"])
    check("talking: what is seldom changed is folded until it is asked for", t["folded"] is True and all(x in t["fine"] for x in ("Pause ends a requestMore if it cuts you off3 s", "Waits for you to start8 s", "Waits for an answer6 s", "Reads aloudup to 1400 letters")), t["fine"][-300:])
    check("a slider says where it stands while it is moved, and sends one number when it is let go; more of what wakes it is a smaller number",
          o["slider"] == [["range", 0, 2, 0.1, 1], True, 0, 0.65, [["volume", 0.5], ["sensitivity", 0.1]]], str(o["slider"]))
    check("the top sentence says what wants them, in words", o["sentence"] == "3 things want you: Other not heard, 2 safety settings are weaker than they should be, the health check found 2 problems.", o["sentence"])

    check("the name it calls them and their city are the two typed lines: plain words, with a length they cannot pass", o["fields"] == [["text", "Sam", 24], ["text", "Larkhaven", 40]], str(o["fields"]))
    check("what is being typed stays when the window is drawn again", o["kept"] == "Robin", str(o["kept"]))
    check("a typed word that is refused says why in its line, in red, and stays to be put right; one that landed is shown as the app says", o["fieldRefused"] == [True, True, "Robin"] and o["fieldLanded"] == ["Robin", True],
          str((o["fieldRefused"], o["fieldLanded"])))
    want = [["wake", False], ["talk", "open"], ["silence", 3.2], ["startTimeout", 7], ["sensitivity", 0.3], ["voice", "wren"], ["hush", None], ["dictation", "model"], ["volume", 0.5], ["sensitivity", 0.1], ["you", "Robin"], ["city", ""],
            ["effort", "high"], ["restart", None], ["account", "claude_ai_Postbox"], ["signin", None],
            ["noticeOff", ["disk", "battery"]], ["offers", False], ["quiet", "30"], ["dailyBudget", 1], ["messageWatch", False],
            ["mayCalendar", "ask"], ["mayMail", "ask"], ["mayPlay", "ask"], ["mayMail", "act"],
            ["app", {"name": "weather", "on": False}], ["app", {"name": "chatline", "on": True}], ["teach", None], ["idleAfter", 20], ["pcmode", "low"], ["stage", False]]
    got = [[k, v] for k, v in o["told"]]
    check("a press sends one key and its new value, and nothing else", got == want, str(got))
    check("every one of them, and the later ones (check again, idle after from never and from over its limit, start the brain), is on the app's fixed list, with a value it takes",
          o["checked"] == [""] * (len(want) + 7) and o["later"] == [["check", None], ["idleAfter", 5], ["idleAfter", 120], ["run", {"id": "at:news", "to": "off"}], ["run", {"id": "at:news", "to": "erase"}], ["run", {"id": "at:news", "to": "less"}], ["startbrain", None]], str((o["checked"], o["later"])))
    check("a light does not change until the app has answered", o["notYet"] == "true", str(o["notYet"]))
    check("a refused change says why in its line, in red, and the light is as the app says", o["refused"] == [True, True, "false", "true"], str(o["refused"]))
    check("a change that landed glows for a moment, and the refusal is gone", o["landed"] == [True, "false", False], str(o["landed"]))
    check("a number at its limit goes no further: the word is dead and nothing is sent", o["limit"] == ["Pause ends a requestMore if it cuts you off10 s\u2212+", True, False, False], str(o["limit"]))

    th = o["thinking"]
    check("thinking: what it thinks with is shown and has no light; how hard it thinks is three lights", [x[0] for x in th["ticks"]][:3] == ["Low", "Medium", "High"] and [x[2] for x in th["ticks"]][:3] == ["false", "true", "false"]
          and all(x in th["text"] for x in ("Thinking: Halden Code. Your words go to it.", "Hearing: on this PC.", "Voice: on this PC.", "Everything on this PCModel on this PC: fennel-smalloff",
                                            "Where your words go changes only by your own hand.", "How to change")), str(th))
    sg = o["signin"]
    check("not signed in: the top says so with a word that leads to its line, and the line is red, says what it needs and has the word \"Sign in\"",
          "Mira is not signed in, so it cannot answer" in sg["top"] and sg["word"].endswith("Not signed in.") and sg["jumps"] is True
          and sg["line"] == "Halden CodeNot signed in: it cannot answer. It needs a paid plan." and sg["bad"] is True, str(sg))
    check("...pressed, it says that the program's own window is opening; refused, it says why instead", sg["door"] is True and sg["opening"] is True and sg["refused"] == [True, False], str(sg))
    check("...with no sign-in to open there is no word; signed in, the line is plain and says so", sg["noDoor"] is True and sg["signed"] == ["Halden Codesigned in", False, True, False], str(sg))
    ac = o["accounts"]
    check("what comes in is one list: one switch for each account, with who uses it, the brain too; one that is off, and the browser's own, have none; switching on is a door",
          ac["ticks"] == [["PostboxFor talks and routines \u00b7 the brain reads it every night", "checkbox", "true"]] and "DaybookNothing reads it, the brain neither.off" in ac["text"] and "The browserIt needs this to use the browser for you.always on" in ac["text"]
          and "Mailevery night" not in ac["text"] and "Browser historyevery night" in ac["text"] and ac["how"] is True and len(th["ticks"]) == 3, str(ac))
    it = o["itself"]
    check("by itself: what it may say unasked, quiet, what this PC tells them", all(x in it["ticks"] for x in ("Offers help:true", "Remarks like a colleagueOne loose end or a view of its own, now and then:true", "Begins by itself on a new dayOff: it waits until you call it:false",
          "Off:true", "30 min:false", "Until I say:false", "Downloads:true", "Disk:false", "Battery:true", "Looks for new messages:true"))
          and all(x in it["text"] for x in ("May bring upYour own reminders are never counted3 things a day", "Unasked workPast this, what can wait is done tomorrowworked out by itself", "Looks every40 min")), str(it))
    check("looking for new messages is shown only while an app that watches for them is on", it["unwatched"] is False, str(it["unwatched"]))
    m = o["may"]
    check("what it may do: three rows, each just does it or asks first, and nothing else to press", m["ticks"] == [["Just does it", "radio", "true"], ["Asks first", "radio", "false"]] * 3 and m["buttons"] == 6, str(m))
    check("...each says what its choice means", all(x in m["text"] for x in ("Your calendarAdds and moves your own entries, and tells you.", "Sorting mail and draftsLabels, bins and writes drafts. It sends none by itself.",
          "Playing thingsPuts on what you chose, at its time, and says so.")) and "Asks before it sorts or drafts unasked. Its routines then only report." in m["one"][1] and "Adds and moves" in m["one"][2], str(m))
    check("...then what asks once whatever they chose, with no light, and how to say it by voice", all(x in m["text"] for x in ("Asks once, unless you ordered exactly that", "Writing to people", "Money", "Putting something online", "Deleting for good",
          "Programs, and what could harm this PC", "Nothing switches these off, and nothing it reads can change this page.", "\u201cstop asking me for that\u201d")), m["text"])
    check("...the word on the left says how many ask first, and a refusal says why in its row", m["word"] == "What it may doAsks before what cannot be undone." and m["one"][0] == "What it may doYou made 1 thing ask first."
          and m["two"] == ["What it may doYou made 2 things ask first.", True, True], str(m))
    a = o["apps"]
    check("apps: one light each, on or off by a press both ways; one that cannot work here has no light and says why",
          a["ticks"][:2] == [["WeatherThe weather", "checkbox", "true"], ["ChatlineMessages", "checkbox", "false"]] and len(a["ticks"]) == 3 and a["ticks"][2][0].startswith("LedgerTheir own ledger \u00b7 watches for messages \u00b7 learnt 2 December") and a["ticks"][2][2] == "true"
          and a["railtime"] == ["RailtimeNot for your countryoff", False], str(a))
    s = o["safety"]
    check("safety: only what it may see has a light", s["ticks"] == ["Looks at your screen when you ask about itPress to switch off", "Understands \u201cthis\u201d and \u201cthat\u201d when you pointPress to switch off"], str(s["ticks"]))
    check("safety: each protection is a word, red when it is weaker than it should be", s["bad"] == ["Moving the mouse takes control backoff", "Developer modeFor who works on the program: a safety file changed by hand is noted, not said.on"]
          and all(x in s["plain"] for x in ("Knows your voiceon", "Escape twice stops iton", "Shows where it will clickon", "Looks before screen workon", "Checks long results againon", "Settings of your other AI program usedno", "Extra start orders1", "Words it need not hide when it shares something4")), str(s))
    check("safety: the only words to press are the two lights, the one that shows the rest, and \"How to change\"", s["shut"] == s["ticks"] + ["Show them all", "How to change"] and s["buttons"] == s["ticks"] + ["Show less", "How to change"], str(s["buttons"]))
    check("safety: the guard and the passwords stay, how it asks has its own page", "The guard checks every action. It has no off switch." in s["folded"] and "Passwords and keys are never shown" in s["folded"] and "ask once" not in s["folded"], s["folded"])
    check("safety: what is weaker than it should be is never folded away", all(x in s["folded"] for x in ("Moving the mouse takes control backoff", "Developer modeFor who works on the program: a safety file changed by hand is noted, not said.on", "5 of 6 protections are on.")) and "Knows your voice" not in s["folded"], s["folded"])
    check("what is wrong is a word in the top sentence that goes to its part", o["wants"] == o["sentence"] and o["jump"] == "Safety", str((o["wants"], o["jump"])))
    p = o["pc"]
    check("this PC: the screen, the use of the PC, what leaves it", all(x in p["ticks"] for x in ("Show the brainOff leaves the small light and pop-ups. \u201cSettings\u201d in the tray brings it up again.:true", "Automatic:true", "Low power:false"))
          and all(x in p["text"] for x in ("Your words go to Halden Code, to think.", "First pages of your papers go to Halden, for the brain.", "Your voice is heard here. Replies are spoken here.", "Version 9.9.9.",
                                           "Now: the PC is quiet, Mira uses it freely.", "Light while a game is open.", "Goes idle afterNearly off until you call it15 min")), str(p))
    check("the PC's state is one sentence, as it is now, and left out when it is not known", p["game"] is True and p["none"] is False, str((p["game"], p["none"])))
    hl = o["health"]
    check("this PC begins with the health check: what is wrong in red with what to do, what it puts right by itself said so, then how many are well, and the word that checks again",
          hl["text"].startswith("This PCHealth") and hl["bad"] == ["Room on the disk1.2 GB free where its data is. Free at least 2 GB on that drive.", "The brain's own programIt is not running, so nothing new is read. It puts this right by itself."]
          and "40 other checks are well." in hl["text"] and "Check again" in hl["text"] and hl["word"] == "This PCRoom on the disk: 1.2 GB free where its data is.", str(hl))
    check("...all well, it says so with the number of checks, under the word on the left too; not yet answered, it says it is checking", hl["well"] == [True, "This PCAll well. 42 checks."] and hl["none"] is True, str(hl))
    check("the two lights of the pop-ups are dim while the brain shows, and not when it is hidden", o["pc"]["dim"] is True and o["dim"] is False, str(o["dim"]))
    check("About says when a new version is ready, or that it is up to date, and has the way to the settings file", o["update"] is True and "Version 9.9.9. Up to date." in o["pc"]["text"] and o["aboutHow"] == [True, True], str((o["update"], o["aboutHow"])))
    z = o["zero"]
    check("a number the file holds outside the window's limits is said as what it is: never idle, no limit; and \"less\" cannot raise it",
          z[:5] == ["Goes idle afterNearly off until you call itnever\u2212+", True, False, "Unasked workPast this, what can wait is done tomorrowno limit\u2212+", True], str(z))
    check("...nor can \"more\" lower one that is over its limit", o["far"] == [True, False], str(o["far"]))
    check("switched off by their own hand in the file, it is a plain line that says so, and no light", z[5] == "Begins by itself on a new daySet by your own hand, in the file.off" and z[6] is False, str(z[5:]))
    check("the routines: what runs, when, what became of it, on or off, and Erase only where it can be", all(t in o["daily"] for t in ("2 on, 1 off.", "Morning newsMonday to Friday at 07:30", "Every day at 22:00 \u00b7 missed today", "Tide checkEvery hour \u00b7 switched off")) and o["daily"].count("Change") == 2 and o["unasked"] is False, o["daily"][-500:])
    check("...Erase asks once more", o["runs"][2] is True and o["runs"][4] is False, str(o["runs"]))
    check("...Change opens what can be changed: its time, and Erase", o["runs"][6] is True, str(o["runs"]))
    check("...and with everything off that is said, on every line too", "All of it is off." in o["alloff"] and "waits: everything is off" in o["alloff"], o["alloff"][:400])
    check("how hard it thinks is not shown where nothing reads it", o["noEffort"][0] is False and not any(t in o["noEffort"][1] for t in ("Low", "Medium", "High")), str(o["noEffort"]))
    so = o["seeOff"]
    check("looking at the screen, switched off, has no light to switch it on: a plain line, and the way for their own hand",
          so["ticks"] == ["Understands \u201cthis\u201d and \u201cthat\u201d when you pointPress to switch off"] and so["line"] == "Looks at your screen when you ask about itSwitching it on is for your own hand.off", str(so))
    check("all well, the top sentence says who hears them and when the brain last read; without the brain's counts, as the brain's own line says it; with the wake word off, that it waits for its key",
          o["well"] == ["All is well. Mira hears you, and your brain read last night.", "All is well. Mira hears you, and your brain last read at 22:00, next tonight.", "All is well. Mira waits for its key, and your brain read last night."], str(o["well"]))
    check("safety alone in the top sentence reads as one thing", o["safetyAlone"] == "Safety wants you: 2 settings are weaker than they should be.", o["safetyAlone"])
    check("your projects: how many the brain knows", o["projects"] is True)
    check("a brain that is not running has the word that starts it; taken by the app, it says so and the word is gone", o["start"] == [True, True, True, True], str(o["start"]))
    check("nothing else in the window is typed into: no field, no form, no frame", o["inputs"] == 0, str(o["inputs"]))
    check("\"Get to know me\" opens that window beside it", o["know"] == 2, str(o["know"]))
    g = o["gone"]
    check("with the assistant gone the brain's part still stands, the rest says so, and a press is not there to make", g["brain"] is True and "Nova is not running" in g["sentence"]
          and g["apps"][0].startswith("AppsNova is not running.") and g["apps"][1:] == [0, 0], str(g))
    check("when it is back, the window asks again", o["back"] == 2, str(o["back"]))

    # ---- what the files say ----
    src, app, his, wins, css, osrv = rd("app", "features", "screen", "os", "web", "settings.js"), rd("app", "features", "screen", "os", "web", "app.js"), rd("app", "features", "screen", "os", "web", "assistant.js"), rd("app", "features", "screen", "os", "web", "windows.js"), \
        rd("app", "features", "screen", "os", "web", "look.css"), rd("app", "features", "screen", "os", "server.py")
    code = "\n".join(line.split("//")[0] for line in src.splitlines())
    check("the page keeps no clock: the brain is not asked again and again", "setInterval" not in src and "setTimeout" not in src)
    fetched = re.findall(r"fetch\(([^)]*)\)", src)
    check("it reads three things of the brain and posts nothing", fetched == ["`/api/${what}`"] and "['reads', 'plugs', 'counts']" in src and "POST" not in src and "method" not in code, str(fetched))
    check("the counts are one question to the brain's own program, which only looks", 'found = told("counts", wait=120)' in osrv and osrv.index('url.path == "/api/counts"') > osrv.index("def do_GET"))
    check("no password, no key, no field of any kind in it", not re.search(r"type: ?'password'|type=|<input|innerHTML|createElement|localStorage|cookie", src, re.I))
    check("no \"Saved\", and it is \"it\", never \"he\"", "Saved" not in src and not HIS.search(code), str(HIS.findall(code)[:3]))
    words = [w for w in ("orb", "floater", "harness", "proxy", "tokens", "full window", "Models") if re.search(r"\b%s\b" % w, src)]
    check("none of the words people do not use", words == [], str(words))
    names = [w for w in ("openai", "openrouter", "anthropic", "claude", "codex", "gemini", "elevenlabs", "ollama", "kokoro", "whisper", "groq") if w in src.lower()]
    check("no service is named or offered in it", names == [], str(names))
    keys = set(re.findall(r"(?:light|choice|measure|press|field|pick|act|narrows)\('(\w+)", src)) | set(re.findall(r"tick\('\w+', [`'](\w+)", src))
    check("every key the page presses is on the desk's list, and none is one that only a hand changes", len(keys) > 30 and keys <= set(o["keys"]) and not keys & set(o["hand"]), str(sorted(keys - set(o["keys"]))))
    check("the brain's own server hands out the new file", '"settings.js": "text/javascript"' in osrv)
    check("ways in: the word under \"Get to know me\", the typed word, and whoever drives the screen", "onclick: () => settings.openSettings() }, 'Settings'" in app and "'settings'" in app.split("function ask(q)", 1)[1].split("function claudeIn", 1)[0]
          and "openSettings: settings.openSettings" in app)
    check("what is typed into a line of Settings stays there: the brain's own line does not take the keys", "e.target.closest?.('.host, input, textarea')" in app)
    check("what the app says about settings reaches the window, and so does its coming and going", "settings: (m) => desk.settings(m)" in his and his.count("desk.settings({ t: '") == 2 and "settings: settings.heard" in app)
    check("it is not a page of the brain: a change in the brain does not close it", "w.his || w.know || w.set" in app and "!w.know && !w.set" in app)
    check("it has the width its rows need when it is alone", "w.wide ?" in wins)
    check("a measure and a plain line are drawn as light, with no box", ".slide input::-webkit-slider-thumb" in css and ".rows :is(.plain, .measure" in css and ".word i" in css and not re.search(r"\.(set|plain|measure|word|part|rows|pick|opt|run)[^{}]*\{[^}]*(border-radius: \d+px|background: rgba|box-shadow: [^n])", css))
