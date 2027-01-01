// Where everything in Assistant lives, in one place (notskynet_paths.py next to it is the same for the Python parts).
// The product (this repository) and the instance (one person's Assistant: ~/not-skynet-brain, or NOTSKYNET_HOME) never mix:
//   instance/config  settings and identity     instance/brain  what he knows      instance/state  throwaway
// Which instance file lives where is in layout.json; code asks for a file by name with data('settings.json').
'use strict';
const os = require('os');
const path = require('path');
const fs = require('fs');

const ROOT = process.env.NOTSKYNET_ROOT || path.resolve(__dirname, '..', '..', '..', '..');
// (20 Dec 2026: the folder had another name; one that could not be moved yet is still the instance: engine/run/moved.js)
// (29 Dec 2026: what is theirs is one folder, ~/not-skynet-brain, or ~/Brain while it is not brought over. His part of it is self,
// with his settings in self/settings, and state; wiki and learning there are the brain's (pages and settings, before). The newest
// that holds his settings is the one: what is made again at an older place later is not looked at. An instance of before that, or
// a given folder without a `self`, is config, brain and state. The same rule is in notskynet_paths.py and run/home.ps1.)
const same = (a, b) => path.resolve(a).toLowerCase() === path.resolve(b).toLowerCase();
const [HOME_REAL, HOME_OLD, HOME_NOW, HOME_WAS] = ['not-skynet-brain', 'Brain', '.notskynet', '.aissistant'].map((d) => path.join(os.homedir(), d));
// the pages in a folder that holds them and more (as app/core/memory/read/store.py has it)
const pagesIn = (d) => (d && ['wiki', 'pages'].map((n) => path.join(d, n)).find((p) => fs.existsSync(path.join(p, 'me')))) || d;
const lives = [HOME_REAL, HOME_OLD].find((d) => fs.existsSync(path.join(d, 'self', 'settings', 'instance.json')));
const stale = (d) => !!lives && [HOME_OLD, HOME_NOW].some((o) => o !== lives && same(d, o));      // (a program started before the move still says the old one)
const given = process.env.NOTSKYNET_HOME && !stale(process.env.NOTSKYNET_HOME) ? process.env.NOTSKYNET_HOME : '';
// (none yet: beside the pages that are there, by whichever name)
const HOME_DIR = given || lives || [HOME_NOW, HOME_WAS].find((d) => fs.existsSync(path.join(d, 'config')))
  || (pagesIn(HOME_REAL) !== HOME_REAL ? HOME_REAL : fs.existsSync(path.join(HOME_OLD, 'me')) ? HOME_NOW : pagesIn(HOME_OLD) !== HOME_OLD ? HOME_OLD : HOME_REAL);
const ONE = [HOME_REAL, HOME_OLD].some((d) => same(HOME_DIR, d)) || fs.existsSync(path.join(HOME_DIR, 'self'));
const REAL = [HOME_REAL, HOME_OLD, HOME_NOW].some((d) => same(HOME_DIR, d));      // the person's own, not a trial beside it
const BRAIN = path.join(HOME_DIR, ONE ? 'self' : 'brain');
const CONFIG = ONE ? path.join(BRAIN, 'settings') : path.join(HOME_DIR, 'config');
const STATE = path.join(HOME_DIR, 'state');
// 'config/x', 'brain/x', 'state/x', as layout.json and the lists of moves say it
const area = (rel) => { const [top, ...rest] = String(rel).split('/'); return path.join({ config: CONFIG, brain: BRAIN, state: STATE }[top] || path.join(HOME_DIR, top), ...rest); };

// The venv's python.exe is only a launcher that starts the real interpreter: on Windows that costs about a second
// each time. Scripts that need nothing but the standard library (the hooks Claude Code waits for on every tool
// call) run on the real one (pyvenv.cfg says where it is); everything else uses the venv.
function baseInterpreter(name) {
  try {
    const home = /^\s*home\s*=\s*(.+?)\s*$/m.exec(fs.readFileSync(path.join(ROOT, 'venv', 'pyvenv.cfg'), 'utf8'))[1];
    const f = path.join(home, name);
    if (fs.existsSync(f)) return f;
  } catch {}
  return path.join(ROOT, 'venv', 'Scripts', name);
}

let LAYOUT = {};
try { LAYOUT = JSON.parse(fs.readFileSync(process.env.NOTSKYNET_LAYOUT || path.join(__dirname, 'layout.json'), 'utf8')); } catch {}

// the folders the layout names exist before anything is written into them (an instance that exists already; a new
// one is made by instance.js)
try {
  if (fs.existsSync(ONE ? CONFIG : HOME_DIR)) {
    // (what stands in state/live is a file, with an ending or without. "quiet" and "asleep" were made folders here, so quiet mode and his sleep
    // over a restart were never kept, without a word: an empty folder of that name goes)
    const FILES = Object.values(LAYOUT).filter((v) => /^state\/live\/[^./]+$/.test(v));
    for (const v of FILES) try { fs.rmdirSync(area(v)); } catch {}
    for (const d of new Set(Object.entries(LAYOUT).filter(([k, v]) => k !== '_' && /^(state|brain)\//.test(v)).map(([k, v]) => (/\.[a-z0-9]+$/i.test(k) || FILES.includes(v) ? path.dirname(v) : v)))) {
      if (/^(state\/|brain\/(tracking|upkeep)$)/.test(d)) fs.mkdirSync(area(d), { recursive: true });
    }
  }
} catch {}

// data('settings.json') -> <instance>/config/settings.json; data('logs', 'x.log') -> <instance>/state/logs/x.log
function data(...p) {
  if (!p.length) return STATE;
  const where = LAYOUT[p[0]];
  return where ? path.join(area(where), ...p.slice(1)) : path.join(STATE, ...p);
}

// one way to read an instance file: a JSON file (a byte-order mark is fine), or the default
function readJson(f, dflt = null) {
  try { return JSON.parse(fs.readFileSync(f, 'utf8').replace(/^\uFEFF/, '')); } catch { return dflt; }
}
// ...the same, where only an object will do: anything else (a list, a number, nothing) is {}
function readObject(f) { const o = readJson(f, null); return o && typeof o === 'object' && !Array.isArray(o) ? o : {}; }
// one way to write one: whole or not at all (under a temporary name, then swapped in), its folder made if need be.
// true when it was written; it never throws. (16 Dec 2026: this was written out by hand in nine places.)
function writeJson(f, value, indent) {
  try { fs.mkdirSync(path.dirname(f), { recursive: true }); fs.writeFileSync(`${f}.tmp`, JSON.stringify(value, null, indent)); fs.renameSync(`${f}.tmp`, f); return true; } catch { return false; }
}
// What he knows can live in a brain of its own, which other AIs use too: settings.json "brain": { "home": its pages,
// "code": another copy of its library than the product's own, WIKI/brain }. He only reads there: that brain learns from the record by itself (app/features/sources/tools/not_skynet.py).
// His own folder (BRAIN) keeps what is his: how he works, his tools, the record, his days and fact sheets.
// Without that setting, or while that brain cannot be reached (SHARED_LOST names it), KNOWLEDGE is BRAIN, as ever.
// (WIKI: the folder `python -m brain` is found in, the program of the pages; it was app/wiki until 29 Dec 2026)
const WIKI = path.join(ROOT, 'app', 'core', 'memory');
// the brain's program is one package in several folders (app/core/memory/brain/__init__.py): these beside WIKI/brain
const WIKI_PARTS = [['core', 'memory', 'read'], ['core', 'memory', 'learn'], ['core', 'memory', 'write'], ['features', 'sources'], ['gateway', 'read'], ['gateway', 'act']].map((d) => path.join(ROOT, 'app', ...d));
const own = readObject(data('settings.json')).brain || {};
const named = typeof own.home === 'string' && own.home.trim() ? path.resolve(own.home.trim().replace(/^~(?=[\\/])/, os.homedir())) : '';
const wanted = pagesIn(named);      // (the setting may name the folder that holds them)
const code = !wanted ? '' : String(own.code || '').trim() ? path.resolve(String(own.code || '').trim().replace(/^~(?=[\\/])/, os.homedir())) : WIKI;
const SHARED = !!code && fs.existsSync(path.join(wanted, 'me')) && fs.existsSync(path.join(code, 'brain', '__main__.py'));
const KNOWLEDGE = SHARED ? wanted : BRAIN;
// that brain's settings: learning beside its wiki, or settings, its name before; ~/.brain where the pages are in a folder of
// another name (app/core/memory/read/settings.py). Looked up each time: it may be moved while he runs
const brainSettings = (home = named) => {
  const at = pagesIn(home) || '', name = path.basename(at).toLowerCase();
  if (process.env.BRAIN_SETTINGS) return process.env.BRAIN_SETTINGS;
  if (!['wiki', 'pages'].includes(name)) return path.join(os.homedir(), '.brain');
  const sets = ['learning', 'settings'].map((n) => path.join(path.dirname(at), n));
  // (a folder of their own that happens to be called wiki: its settings are where they were)
  if (name === 'wiki' && !/^(?:not-skynet-)?brain$/i.test(path.basename(path.dirname(at)))) sets.push(path.join(os.homedir(), '.brain'));
  return sets.find((d) => fs.existsSync(d)) || sets[name === 'wiki' ? 0 : 1];
};

// forward slashes, the way instructions and prompts name files on every system
const fwd = (p) => String(p).split(path.sep).join('/');

const down = (old, ...now) => (fs.existsSync(old) ? old : path.join(ROOT, 'downloads', ...now));
module.exports = {
  HOME: os.homedir(),
  HOME_REAL,
  HOME_OLD,
  pagesIn,
  brainSettings,
  ROOT,
  // the parts (see docs/ARCHITECTURE.md): the core, with the program of the pages in its memory, the features, the gateway
  APP: path.join(ROOT, 'app'),
  CORE: path.join(ROOT, 'app', 'core'),
  WIKI_PARTS,
  WIKI,                                           // `python -m brain` is run from here
  FEATURES: path.join(ROOT, 'app', 'features'),
  EARS: path.join(ROOT, 'app', 'features', 'ears'),
  VOICE: path.join(ROOT, 'app', 'features', 'voice'),
  SCREEN: path.join(ROOT, 'app', 'features', 'screen'),
  DESKTOP: path.join(ROOT, 'app', 'features', 'screen'),        // old name
  WEB: path.join(ROOT, 'app', 'features', 'screen', 'web'),
  MIND: path.join(ROOT, 'app', 'core', 'mind'),
  // the engine (app/core/engine): what runs, what guards, what plugs in, what is set
  RUNS: path.join(ROOT, 'app', 'core', 'engine', 'run'),
  GUARD: path.join(ROOT, 'app', 'core', 'engine', 'guard'),
  PLUGS: path.join(ROOT, 'app', 'core', 'engine', 'plugs'),
  SETUP: __dirname,
  EVOLVE: path.join(ROOT, 'app', 'core', 'evolve'),
  RECORD: path.join(ROOT, 'app', 'core', 'memory', 'record'),
  MODELS: path.join(ROOT, 'app', 'features', 'models'),         // what he can think with: each a folder with an index.js
  PRESENCE: path.join(ROOT, 'app', 'features', 'presence'),
  REMINDERS: path.join(ROOT, 'app', 'features', 'reminders'),
  APPS: path.join(ROOT, 'app', 'features', 'abilities', 'apps'),
  ACT: path.join(ROOT, 'app', 'gateway', 'act'),
  ABILITIES: path.join(ROOT, 'app', 'features', 'abilities'),
  STARTER: path.join(ROOT, 'starter'),
  // what was downloaded for him: in <product>/downloads, or where it lay until 29 Dec 2026 while it is still there (run/moved.js)
  MODEL: down(path.join(ROOT, 'model'), 'model'),
  CHATTERBOX: down(path.join(STATE, 'voice-engines', 'chatterbox'), 'voice-engines', 'chatterbox'),
  PY: path.join(ROOT, 'venv', 'Scripts', 'python.exe'),
  PYW: path.join(ROOT, 'venv', 'Scripts', 'pythonw.exe'),
  PY_STDLIB: baseInterpreter('python.exe'),       // for standard-library-only scripts (hooks): starts much faster
  PYW_STDLIB: baseInterpreter('pythonw.exe'),
  INSTANCE: HOME_DIR,
  REAL,
  area,
  CONFIG,
  STATE,
  DATA: STATE,                                    // old name: anything unnamed is state
  DISPLAY: process.env.NOTSKYNET_DISPLAY_DIR || data('display'),
  LOGS: data('logs'),
  LOG: data('logs', 'assistant.log'),
  LOG_OLD: data('logs', 'assistant.old.log'),
  ENDPOINT: data('endpoint.json'),
  SETTINGS: data('settings.json'),
  RUN: data('run'),                               // files generated for the current run (prompts, harness configs)
  PROMPT: data('voice-prompt.txt'),               // his instructions (brain/instructions.md, harness-agnostic)
  SKILLS: data('skills'),                         // his skills (each harness exposes them its own way)
  BRAIN,
  KNOWLEDGE,                                      // where what he knows is: BRAIN, or a brain of its own
  SHARED,
  SHARED_CODE: SHARED ? code : '',
  SHARED_LOST: wanted && !SHARED ? wanted : '',
  PROFILE: SHARED ? path.join(KNOWLEDGE, 'me') : path.join(BRAIN, 'profile.md'),      // (a page per subject there)
  // (with a brain of its own he writes nothing there: his days and his fact sheets are in his folder, under names of
  // their own, so that what an older one left in journal/ and research/ does not come back)
  JOURNAL: path.join(BRAIN, wanted ? 'days' : 'journal'),
  RESEARCH: path.join(BRAIN, wanted ? 'sheets' : 'research'),
  RAW: path.join(BRAIN, 'raw'),                    // the record: one file per day, append-only (memory/record/raw.js)
  CHECKS: SHARED ? path.join(KNOWLEDGE, 'checks.jsonl') : data('checks.jsonl'),                      // "do you remember...?" questions recall must keep answering
  INDEX: data('index'),                           // search indexes: derived from the brain, rebuilt at any time
  LAYOUT,
  data,
  readJson, readObject, writeJson,
  fwd,
  settingsFile: () => readJson(data('settings.json'), {}) || {},
  // where their code lives (the terminal on the stage starts there): settings "projectsFolder", else the first of
  // ~/Code Projects, ~/Projects, ~/source/repos, ~/code that exists, else the home folder
  projects: () => {
    const s = String((readJson(data('settings.json'), {}) || {}).projectsFolder || '').trim();
    const home = os.homedir();
    for (const d of [s, path.join(home, 'Code Projects'), path.join(home, 'Projects'), path.join(home, 'source', 'repos'), path.join(home, 'code')]) {
      try { if (d && fs.statSync(d).isDirectory()) return d; } catch {}
    }
    return home;
  },
  profile: () => readJson(data('profile.json'), {}) || {},     // name, city, watchlist, chrome_profile
  // the pages about him in a brain of its own, how they want him to be: under the name he is plugged in by, and theirs for him:
  // where the brain says that page is (app/core/memory/write/named.py: it follows a new name a little later), else by his name
  selfPages: () => {
    const at = (n) => path.join(KNOWLEDGE, 'systems', `${n}.md`), own = SHARED && (readJson(path.join(brainSettings(), 'named.json'), {}) || {}).page;
    return [...new Set(['not-skynet', own && fs.existsSync(at(own)) ? own : module.exports.assistant().toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '-')])].map(at);
  },
  personal: () => readJson(data('personal.json'), {}) || {},   // his hot words, sites, what each connector is
  firstName: () => String((readJson(data('profile.json'), {}) || {}).name || '').trim().split(/\s+/)[0],
  // how they like to be addressed, when they asked for it (profile.json "title": "boss"): a word or two, else nothing
  title: () => (/^\p{L}[\p{L} .'-]{0,19}$/u.exec(String((readJson(data('profile.json'), {}) || {}).title || '').trim()) || [''])[0],
  // What the assistant is called (18 Dec 2026: it was written into the program). The person's own choice
  // (profile.json "assistant"), else the product's default (engine/settings/product.json). A name is a word or two: letters
  // first, then letters, digits, spaces or dashes, at most 24 characters; anything else is not a name and the default stands (the name goes into
  // the prompt and into the pattern the ear wakes on).
  product: () => readJson(path.join(__dirname, 'product.json'), {}) || {},
  assistant: () => {
    const own = String((readJson(data('profile.json'), {}) || {}).assistant || '').trim();
    return /^\p{L}[\p{L}\p{N} -]{1,23}$/u.test(own) ? own : String((readJson(path.join(__dirname, 'product.json'), {}) || {}).assistant || 'Assistant');
  },
  // The pattern of that name as a recogniser may write it: with its accents or without ("Zoe" for "Zoë": ears/wakename.py,
  // plain), and with a space, a dash or nothing between two words
  heardName: () => {
    const own = module.exports.assistant(), PLAIN = { ł: 'l', ø: 'o', đ: 'd', ð: 'd', ı: 'i', ß: 'ss', æ: 'ae', œ: 'oe', þ: 'th' };
    const plain = own.toLowerCase().replace(/[łøđðıßæœþ]/g, (c) => PLAIN[c]).normalize('NFD').replace(/\p{M}/gu, '');
    return `(?:${[...new Set([own, plain])].map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/[ -]+/g, '[ -]?')).join('|')})`;
  },
  // What they said, for the built-in phrases only: the assistant's name, where they address it, read as the plain word
  // "assistant", the one name those patterns are written with: at the start ("Nova, wait", "hey Nova open my mail") or
  // at the end after a pause ("yes, Nova"). The same word anywhere else in a sentence is left. opening: only the start
  // (words that are typed or searched for keep their end as said).
  // (18 Dec 2026: the ear did this to everything it heard, with the product's default name. 27 Dec 2026: so the
  // record, the screen and the mind were given a name nobody had said, and since that default had changed no pattern
  // knew it either: "<name>, stop" stopped nothing. Now what they said goes on as they said it, and whoever compares
  // it with a built-in phrase reads it through this. Never log, show, record or send on what this returns.)
  asKnown: (text, opening) => {
    const own = module.exports.assistant();
    if (typeof text !== 'string' || own.toLowerCase() === 'assistant') return text;
    const n = module.exports.heardName();
    const t = text.replace(new RegExp(`^(\\W*(?:(?:hey|hi|ok|okay|oh|ah|eh|a|yes|yeah|no|and|so|well)\\b[\\s,.!?-]*)*)${n}(?![\\p{L}\\p{N}])`, 'iu'), '$1assistant');
    // at the end only after a pause or a single word ("yes, Nova", "thanks Nova"): "play Bossa Nova" is not calling it
    return opening ? t : t.replace(new RegExp(`(^\\W*[\\p{L}']+\\s+|[,.!?;:]\\s*)${n}(\\W*)$`, 'iu'), '$1assistant$2');
  },
  // how to refer to the person in what the app tells the model: profile.json "pronouns" (he / she), else "they"
  // ({He} {is} in Chrome / {They} {are}...; {s} for verbs: "{he} prefer{s}"); label: their first name for recaps
  person: () => {
    const pr = String((readJson(data('profile.json'), {}) || {}).pronouns || '').toLowerCase();
    const w = /^\s*(he|him|his)\b/.test(pr) ? { he: 'he', him: 'him', his: 'his', himself: 'himself', is: 'is', s: 's' }
      : /^\s*(she|her)\b/.test(pr) ? { he: 'she', him: 'her', his: 'her', himself: 'herself', is: 'is', s: 's' }
        : { he: 'they', him: 'them', his: 'their', himself: 'themselves', is: 'are', s: '' };
    const cap = (x) => x[0].toUpperCase() + x.slice(1);
    const first = String((readJson(data('profile.json'), {}) || {}).name || '').trim().split(/\s+/)[0];
    return { ...w, He: cap(w.he), His: cap(w.his), label: first || 'Them' };
  },
  // what child processes (hooks, Python parts, the harness) need to find the same places
  // PYTHONPATH: every Python part imports notskynet_paths from app/core/engine/settings, and that finds the rest of the engine; an ability begins with `import appkit` (also for the real interpreter the hooks use)
  env: () => ({ NOTSKYNET_ROOT: ROOT, NOTSKYNET_HOME: HOME_DIR, NOTSKYNET_STATE: STATE, NOTSKYNET_CONFIG: CONFIG, NOTSKYNET_PY_STDLIB: baseInterpreter('python.exe'),
    PYTHONPATH: [__dirname, path.join(ROOT, 'app', 'features', 'abilities', 'apps'), process.env.PYTHONPATH].filter(Boolean).join(path.delimiter) }),
  // the venv finds notskynet_paths from anywhere (a notskynet.pth in its site-packages), so a tool run by hand works too
  installPython: () => {
    const sp = path.join(ROOT, 'venv', 'Lib', 'site-packages'), f = path.join(sp, 'notskynet.pth'), want = `${__dirname}\n${path.join(ROOT, 'app', 'features', 'abilities', 'apps')}\n${WIKI}\n`;       // (as install() in notskynet_paths.py writes it)
    try { if (fs.realpathSync(path.join(ROOT, 'venv')).toLowerCase() !== path.join(ROOT, 'venv').toLowerCase()) return; } catch { return; }   // a worktree's borrowed venv
    try { if (fs.existsSync(sp) && (!fs.existsSync(f) || fs.readFileSync(f, 'utf8').replace(/\r\n/g, '\n') !== want)) fs.writeFileSync(f, want); } catch {}
  },
};
