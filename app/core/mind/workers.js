// Workers: a job of his own, done in a session of its own, beside the one he talks in.
//
// 9 Dec 2026, one evening measured: 181 calls of the model, each re-reading 107,000 tokens of everything said that
// evening; ten seconds, in the middle, before the first word of an answer; five requests that got no word at all. And
// what he had started for them lived inside that one session: when it was refreshed, a self-test he had just promised
// to report on ended with it, unsaid. "The idea of the workers and queue system is to take this to the next level."
//
// A worker is one process of the harness for one job that needs nobody (a briefing, a comparison, research, a check
// that takes minutes): his instructions without the parts about talking, no conversation, the job's own brief, and
// its last message as the report. It is the routine runner (mind/side.js, the harness's `side`) given to the mind:
//   - it does not live in the session he talks in: a fresh session, or that session falling over, does not end it,
//     and nothing of its work is added to what that session re-reads;
//   - nobody can answer it, so nothing is sent, paid or deleted in it, and it has no browser, no screen, no terminal
//     and no way to speak or show anything itself (engine/guard/guard_unattended.py; the harness gives it no such tool);
//   - it reads the world, so its memory is closed, like a routine's (NOTSKYNET_WALL). The one exception is a job started
//     for a change to himself (`self`): memory open, and for that very reason no web and no connector. Never both;
//   - its pages are written to a folder of its own and come onto the display with its report, as that job's pages:
//     never as the page of whatever was being answered at the moment they were written;
//   - its report goes into the queue (mind/tray.js): said at once when they are free, offered in one question when
//     they are not. A job that fails or is cut short by a restart says so there too: nothing ends in silence;
//   - what it worked out (figures, sources) is kept in a notes file, so that "and what about X" afterwards is
//     answered from the notes and not worked out again;
//   - two at a time, routines included; the rest wait their turn. One list on disk (work.json).
// Offers J.workers: { start(o), again(id), stop(id), list(), active(), say(), rows(), asks(text), owner(page) } and
// the route /work (mind/workctl.py).
'use strict';
const { asKnown } = require('../engine/settings/paths');      // (their name for the assistant, as the built-in phrases have it)
const { lineSentences, ASKS_THEM, theName } = require('../../features/voice/phrasing');
const { spokenPart } = require('../engine/settings/text'), ANSWER = require('../../features/screen/answerpage');
const fs = require('fs');
const path = require('path');
const SIDE = require('./side');
const { execFile } = require('child_process');

const MAX = 2;                                   // at work at the same time, a routine beside the conversation included
const PER_DAY = 12;                              // started in one day (each is a session of its own: it costs)
const LIMIT = { default: 30 * 60e3, long: 90 * 60e3 };
const KEEP = 24 * 3600e3;                        // a finished job stays in the list this long
const SAY_MAX = 900;                             // characters of a report that are said
const LEFT_MAX = 20, LEFT_BYTES = 300 * 1048576;  // folders of files that jobs left, and their size together (the oldest go first)
const JUST = 60e3;                              // "stop", "cancel that" ends a job set going this recently
// what a worker cannot do, as a thing the brief asks for, not a word in it (11 Dec 2026: "compare the laptops: price,
// battery, the screen", "Chrome against Firefox" and "tools that need no login" were all refused)
const NEEDS_MIND = /\b(?:(?:open|use|start|launch|in|with)\s+(?:the\s+|a\s+|my\s+|their\s+|your\s+)?(?:browser|chrome)|click\s+on|(?:take|grab|make)\s+(?:a\s+|some\s+)?screenshots?|on\s+(?:my|their|his|her)\s+screen|what(?:'s| is)\s+on\s+the\s+screen|log(?:ged)?\s?-?in\s?to|sign(?:ed)?\s?-?in\s?to|log\s+in\s+(?:and|with|as)|sign\s+in\s+(?:and|with|as))\b/i;
const MODELS = /^(?:opus|sonnet|haiku|fable)?$/;
// It starts no helper. And it has no shell unless it was started with one: reading, searching the web and writing its
// pages need none, and without a shell nothing it reads can make it run anything at all (10 Dec 2026: every guard
// that reads a command by its words was got around by spelling the command another way).
const NOT_TOOLS = ['Agent', 'PowerShell'], SHELL = ['Bash'];

// what the job is asked, in a run where nobody listens
// (14 Dec 2026: a worker was asked for kit pages while its instructions come without YOUR SCREEN, and the kit is
// now a file of its own, docs/screen-kit.md: the job says where it is)
function ask(name, brief, who, dir, self, shell, shown, kit) {
  return `[Job "${name}", handed over by yourself from your conversation with ${who.him}, to be done here on its own: nobody is listening and nobody can answer. `
    + `Do all of it yourself. This job's folder is ${dir}: a page it calls for is written there and nowhere else (the app puts it on the display with your report; `
    + `where your instructions or a skill name the display folder, as {DISPLAY} or as ${shown}, this folder is meant). `
    + 'Its page is shown, not run: no script, no handler and no form of its own (they are taken out, and a chart drawn by a script would come out empty). '
    + `The kit's blocks and inline SVG draw everything${kit ? ` (Read ${kit} before you write it)` : ''}, and a link to a source is an ordinary link. `
    + `Keep what you work out in ${dir}/notes.md as you go (the figures, where each came from, what you ruled out and why): questions about this job are answered from it later. `
    + (self ? 'This run is for a change to yourself: your memory is open, so you have no web and no connector here. Work from your own files. '
      : 'Your memory is closed in this run, as in a routine: what you learn that should be kept goes in your notes: you save no fact sheet and do not mention that. '
        + (shell ? '' : 'You have no shell here: you read, search the web, use your connectors to look things up, and write your pages and notes with the file tools, in this job\'s folder only. '))
    + 'Where your instructions speak of a routine\'s result (TELL:, or one plain line) and of pages only when a skill asks: for this job, what is said here takes their place. '
    + `Hold what you find against the limits the brief gives (a budget, dates, "cheap"): say them back in ${who.his} words beside your answer, say so when it breaks one, and name a cheaper or better option you came across. When the point your choice rests on (a price, an hour, that it is free) is not confirmed, say that with the choice. `
    + `Your last message is the report ${who.he} will hear, as you would say it to ${who.him}: the verdict first, at most 45 words in two or three short sentences, no list, no table, no address or code read out. `
    + `A question to ${who.him} comes last, with its reason and its risk said right before it, also when that makes it longer. `
    + `How you worked, what you checked and where you kept your notes or files are not part of it. Everything else goes on the page, so write one whenever there is more to tell: then, on a line of its own, PAGE: and its file name. If it could not be done, say what stopped it, in a sentence.] ${brief}`;
}
// A report too long to be said: its beginning. One that asks them something keeps its question too, with what stands
// right before it (its reason and its risk): then the cut falls in the middle.
function shorter(said) {
  said = spokenPart(said, true) || said;      // (a table is for the page: its rows were joined into a sentence and read out)
  if (said.length <= SAY_MAX) return said;
  const l = lineSentences(said), end = l.findLastIndex((s) => ASKS_THEM.test(s)), size = (a) => a.join(' ').length;
  if (end >= 0 && l[end].length <= SAY_MAX) {
    let from = end, k = 0;
    while (from > 0 && size(l.slice(from - 1, end + 1)) <= SAY_MAX * 2 / 3) from--;
    while (k < from && size([...l.slice(0, k + 1), ...l.slice(from, end + 1)]) <= SAY_MAX) k++;
    return [...l.slice(0, k), 'Part of it is only in its notes.', ...l.slice(from, end + 1)].join(' ');
  }
  const cut = said.slice(0, SAY_MAX), k = Math.max(cut.lastIndexOf('. '), cut.lastIndexOf('? '), cut.lastIndexOf('! '));
  return `${k > 200 ? cut.slice(0, k + 1) : cut} The rest is in its notes.`;
}
// the report, and the page it names
function report(text) {
  const t = String(text || '').trim();
  // ("**PAGE:** x.html" is the same line with emphasis on it; a name with spaces is found whole by land())
  const LINE = /^[\s*_`>#-]*PAGES?[\s*_`]*:[\s*_`]*(.+)$/im;
  const m = LINE.exec(t);
  const page = m ? (m[1].match(/[\w.-]+\.html?/i) || [''])[0] : '';
  let said = t.replace(new RegExp(LINE.source, 'gim'), '').replace(/^\s*TELL:\s*/i, '').replace(/\n{3,}/g, '\n\n').trim();
  const full = said;                // (for the record: only what is spoken is cut)
  if (said.length > SAY_MAX) said = shorter(said);
  return { text: said, full, page };
}
// the whole of what stood after PAGE: (land() looks for a file of that name, spaces and all)
const pageLine = (text) => { const m = /^[\s*_`>#-]*PAGES?[\s*_`]*:[\s*_`]*(.+)$/im.exec(String(text || '')); return m ? m[1].replace(/[*_`]+/g, '').trim() : ''; };

module.exports = function workers(J) {
  const FILE = J.P.data('work.json'), PAGES = J.P.data('workpages'), NOTES = J.P.data('worknotes');
  const fwd = J.P.fwd || ((x) => String(x).replace(/\\/g, '/'));
  let jobs = [], seq = 0;                        // { id, name, brief, briefFull, state, at, started, ended, step, why, tokens, pages, notes, pid }
  const running = new Map();                     // id -> { stop }
  const fresh = new Set();                       // ids whose start() is still being answered: a failure now is the mind's to say
  const owned = new Map();                       // page -> { id, at } (the copy this job put on the display, by its time)
  const clean = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  // (written whole or not at all: a list cut off mid-write was read as "no jobs", and the numbers started again at 1,
  // over the notes of the jobs before)
  const save = () => {
    const text = JSON.stringify({ at: Date.now(), seq, jobs });
    try { fs.writeFileSync(`${FILE}.tmp`, text); fs.renameSync(`${FILE}.tmp`, FILE); }
    catch { try { fs.writeFileSync(FILE, text); } catch (e) { J.log(`work: the list was not saved (${e.message})`); } }
  };
  const lower = (s) => String(s || '').replace(/^([A-Z])(?=[a-z]|\b)/, (c) => c.toLowerCase());
  const The = (name) => theName(name).replace(/^./, (c) => c.toUpperCase());
  const mins = (ms) => { const m = Math.round(ms / 60e3); return m < 1 ? 'under a minute' : m === 1 ? 'a minute' : `${m} minutes`; };
  const sides = (h) => !!(h && typeof h.side === 'function');
  const off = () => !!(J.settings && J.settings.workers === false);
  const can = () => sides(J.harness) && !off();
  const live = (j) => j.state === 'working' || j.state === 'waiting';
  const rmdir = (d) => { try { fs.rmSync(d, { recursive: true, force: true }); } catch {} };
  const dirOf = (job) => path.join(PAGES, String(job.id));
  // What a job's folder still holds when the job is over, and the display did not get, is moved beside its notes
  // (worknotes/N-files) and named in them; the folder itself goes. 27 Dec 2026: job 21 left fixes, finished but not
  // put in, in a folder of its own there, and the clean-up after its report deleted them.
  // done: the files at the top of the folder that are somewhere else already.
  const holds = (p) => {                         // { n, size } of the files under p (a link is not followed)
    const st = fs.lstatSync(p);
    if (!st.isDirectory()) return { n: 1, size: st.size };
    return fs.readdirSync(p).map((f) => holds(path.join(p, f))).reduce((a, b) => ({ n: a.n + b.n, size: a.size + b.size }), { n: 0, size: 0 });
  };
  function keepRest(job, done = new Set()) {
    const dir = dirOf(job);
    if (!fs.existsSync(dir)) return;
    let stuck = false;
    try {
      const own = path.join(dir, 'notes.md'), notes = path.join(NOTES, `${job.id}.md`);
      if (fs.existsSync(own)) { fs.mkdirSync(NOTES, { recursive: true }); fs.copyFileSync(own, notes); job.notes = notes; done.add('notes.md'); }
    } catch (e) { J.log(`work: the notes of "${job.name}" were not copied (${e.message})`); }
    try {
      const rest = fs.readdirSync(dir).filter((f) => !done.has(f) && !/^(?:__pycache__|node_modules)$/.test(f) && holds(path.join(dir, f)).n);
      if (rest.length) {
        let to = path.join(NOTES, `${job.id}-files`);
        for (let i = 2; fs.existsSync(to); i++) to = path.join(NOTES, `${job.id}-files-${i}`);
        fs.mkdirSync(to, { recursive: true });
        const moved = [];
        for (const f of rest) {
          const a = path.join(dir, f), b = path.join(to, f);
          try {
            try { fs.renameSync(a, b); } catch { fs.cpSync(a, b, { recursive: true }); }      // (held open by something: copied)
            moved.push(f);
          } catch (e) { stuck = true; J.log(`work: ${f} of "${job.name}" could not be moved and stays in ${fwd(dir)} (${e.message})`); }
        }
        if (moved.length) {
          job.left = to; job.notes = path.join(NOTES, `${job.id}.md`);
          fs.appendFileSync(job.notes, `\n\nFiles this job left that are not on the display, moved from ${fwd(dir)} to ${fwd(to)} (the newest ${LEFT_MAX} such folders are kept): ${moved.slice(0, 30).join(', ')}${moved.length > 30 ? ` and ${moved.length - 30} more` : ''}\n`);
          J.log(`work: what "${job.name}" left is kept in ${fwd(to)}`);
        }
        trim(to);
      }
    } catch (e) { stuck = true; J.log(`work: what "${job.name}" left stays in ${fwd(dir)} (${e.message})`); }
    if (!stuck) rmdir(dir);                      // (what is stuck is tried again at the next start)
  }
  // the oldest of those folders go when there are too many, or they are too large together; never the one just made
  function trim(newest) {
    const all = [];
    for (const f of fs.readdirSync(NOTES)) {
      const p = path.join(NOTES, f);
      if (/^\d+-files(?:-\d+)?$/.test(f) && p !== newest) try { all.push({ p, at: fs.statSync(p).mtimeMs, id: parseInt(f, 10), size: holds(p).size }); } catch {}
    }
    all.sort((a, b) => b.at - a.at || b.id - a.id);
    let size = holds(newest).size;
    all.forEach((x, i) => { size += x.size; if (i + 2 > LEFT_MAX || size > LEFT_BYTES) { rmdir(x.p); J.log(`work: ${fwd(x.p)} removed (older files left by jobs)`); } });
  }

  // a worker the last run of the app left behind (the app fell over: nothing ended its processes): ended now, but
  // only if that process is still one of ours, by what it was started with
  function endLeftover(pid) {
    try {
      execFile('powershell', ['-NoProfile', '-Command', `(Get-CimInstance Win32_Process -Filter "ProcessId=${Number(pid)}").CommandLine`], { windowsHide: true, timeout: 20e3 }, (e, out) => {
        if (e || !/routine-[\w-]+\.txt/.test(String(out)) || !/stream-json/.test(String(out))) return;
        J.log(`work: ending a worker the last run left behind (pid ${pid})`);
        execFile('taskkill', ['/F', '/T', '/PID', String(Number(pid))], { windowsHide: true }, () => {});
      });
    } catch {}
  }
  // What was in the list when the app last stopped. One that was waiting had done nothing: it takes its turn again.
  // One that was at work ended with the app, and they are told: it is not run twice unasked, it may have done half
  // its work.
  let kept = null;
  try { kept = fs.readFileSync(FILE, 'utf8'); } catch {}
  if (kept !== null) try { JSON.parse(kept); } catch (e) {
    // there, and not readable: kept aside, and the numbers go on after the highest one that left notes or pages
    J.log(`work: the list could not be read (${e.message}); kept aside, starting a new one`);
    try { fs.renameSync(FILE, `${FILE}.${Date.now()}.bad`); } catch {}
    for (const d of [NOTES, PAGES]) { try { for (const f of fs.readdirSync(d)) { const n = parseInt(f, 10); if (n > seq) seq = n; } } catch {} }
    kept = null;
  }
  if (kept !== null) try {
    const d = JSON.parse(kept);
    jobs = (d.jobs || []).filter((j) => j && j.id && (live(j) || Date.now() - (j.ended || j.at || 0) < KEEP));
    seq = Math.max(Number(d.seq) || 0, jobs.reduce((m, j) => Math.max(m, j.id), 0));
    const cut = [];
    for (const j of jobs) {
      delete j.starting; delete j.looking; delete j.gaps;
      if (j.untold && j.untold.text) j.untold.text = SIDE.unlooked(j.untold.text);
      if (j.state === 'working') { j.why = 'cut short when I was restarted'; keepRest(j); if (j.pid) endLeftover(j.pid); }
      else if (j.state === 'waiting' && !j.briefFull) j.why = 'lost when I was restarted';
      else continue;
      j.state = 'failed'; j.ended = Date.now(); j.step = ''; delete j.pid;
      j.untold = { text: `${The(j.name)} was ${j.why}, so it is not finished. Say the word and I'll start it again.`, pages: [], failed: true };
    }
    save();
    // what was to be told when the app last stopped, and was not (the app ended between the note of a result and
    // the telling of it: 11 Dec 2026), is told now, once they have been greeted
    const owed = jobs.filter((j) => j.untold);
    if (owed.length) {
      const t = setTimeout(() => { for (const j of owed) if (j.untold) tell(j, j.untold.text, j.untold.pages || [], { failed: !!j.untold.failed }); }, 45e3);
      if (t.unref) t.unref();
    }
  } catch (e) { J.log(`work: the list was not taken up (${e.message})`); }
  // (nothing is at work yet: a folder still here is one that could not be cleared, or whose job is off the list)
  try {
    const old = fs.readdirSync(PAGES).filter((f) => /^\d+$/.test(f));
    for (const f of old) keepRest(jobs.find((j) => j.id === Number(f)) || { id: Number(f), name: `job ${f}` });
    if (old.length) save();
  } catch {}

  // its result, to them: through the queue, which says it now or asks once (mind/tray.js). After its pages: the
  // display sees a new file a quarter of a second later.
  function tell(job, text, pages, o = {}) {
    if (!o.soon) { job.untold = { text, pages: pages || [], failed: !!o.failed }; save(); }
    if (pages && pages.length && !o.soon) { const t = setTimeout(() => tell(job, text, pages, { ...o, soon: true }), 1200); if (t.unref) t.unref(); return; }
    try {
      if (J.tray && J.tray.result) J.tray.result({ name: job.name, text, full: job.full, pages, worker: job.id, failed: !!o.failed, self: !!job.self, req: job.req || 0, how: job.how || '', began: job.at, held: !!job.held, brief: String(job.brief || '').slice(0, 200),
        more: !!job.req && jobs.some((j) => j !== job && j.req === job.req && (live(j) || j.untold)) });      // (more: another job of the same request is still to come)
      else if (J.turn && J.turn.deliver) J.turn.deliver(job.name, `TELL: ${text}`);
      delete job.untold; save();          // (the queue keeps it from here: mind/tray.js)
    } catch (e) { J.log(`work: the result of "${job.name}" was not delivered (${e.message})`); }
  }
  // Its pages come onto the display as its own, all at once, the one it presents last (the newest). A name that
  // something else is waiting with (another result in the queue) is not written over: this job's copy gets its own.
  // Returns { pages, first }.
  // A worker read the web: its page is shown, not run. No script, frame, form or handler of its own (the kit that
  // draws charts and tables is the stage's, not the page's). 10 Dec 2026: a script in such a page tapped for them.
  // 11 Dec 2026: that held only by taking things out of the text, and was got round three ways (a tag built from the
  // pieces left when another was taken out, a handler with no space before it, an address spelled with character
  // codes), while plain prose ("online = 499") lost words to the same patterns. What holds now is the mark at its
  // top: the screens show a marked page under a policy that runs nothing of its own (screen/web: isInert). The
  // tidying below only keeps what cannot work out of sight, inside tags and nowhere else.
  const MARK = '<!--assistant-inert-->';
  const plain = (v) => String(v).replace(/&#x([0-9a-f]+);?/gi, (_, x) => String.fromCodePoint(parseInt(x, 16) || 32)).replace(/&#(\d+);?/g, (_, n) => String.fromCodePoint(parseInt(n, 10) || 32))
    .replace(/&(?:colon|tab|newline);?/gi, (e) => (/colon/i.test(e) ? ':' : ' ')).replace(/[\s\u0000-\u001f]+/g, '').toLowerCase();
  const tidyTag = (tag) => tag.replace(/([\s"'/])on\w+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, '$1').replace(/\starget\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, '')
    .replace(/\b(href|src|action|formaction|xlink:href|poster|background)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/gi, (m, k, v) => {
      const d = plain(v.replace(/^["']|["']$/g, ''));
      return /^(?:javascript|vbscript):/.test(d) || (/^data:/.test(d) && !/^data:image\/(?:png|jpe?g|gif|webp)[;,]/.test(d)) ? `${k}="#"` : m;
    }).replace(/\s+(\/?>)$/, '$1');
  const tidy = (s) => s.replace(/<script\b[\s\S]*?(?:<\/script\s*>|$)/gi, '').replace(/<\/?(?:script|iframe|frame|object|embed|base|link|form)\b[^>]*>?/gi, '')
    .replace(/<meta\b(?![^>]*\bname\s*=\s*["']?(?:live|updated|details)\b)[^>]*>/gi, '').replace(/<[a-z][^<>]*>/gi, tidyTag);
  const inert = (h) => {
    let s = String(h).split(MARK).join('');
    for (let i = 0; i < 20; i++) { const n = tidy(s); if (n === s) break; s = n; }
    return MARK + s;
  };
  function land(job, first) {
    const dir = dirOf(job), out = [], done = new Set();      // (done: what the display has; the rest is kept with the notes)
    let names = [];
    try { names = fs.readdirSync(dir).filter((f) => f !== 'notes.md' && fs.statSync(path.join(dir, f)).isFile()); } catch {}
    const isPage = (f) => /\.html?$/i.test(f);
    const taken = J.tray && J.tray.pages ? J.tray.pages() : [];
    // (the page the report names: by its name as written, then whole with its spaces, then the one page there is)
    const want = String(first || '').toLowerCase(), whole = String(job.pageLine || '').toLowerCase();
    first = names.find((f) => f.toLowerCase() === want) || names.find((f) => whole && whole.includes(f.toLowerCase())) || '';
    const html = names.filter(isPage).sort((a, b) => (a === first) - (b === first));
    let shown = first;
    // (in use: another result is waiting with it, or it was written in the last six hours by someone else. A page
    // of that name from days ago is replaced, as a daily page is.)
    const inUse = (f) => { try { const st = fs.statSync(path.join(J.P.DISPLAY, f)); return taken.includes(f) || ANSWER.shared(f) || (Date.now() - st.mtimeMs < 6 * 3600e3 && !(owned.get(f) && owned.get(f).id === job.id)); } catch { return false; } };
    for (const f of [...names.filter((f) => !isPage(f)), ...html]) {
      try {
        let as = f;
        if (isPage(f) && inUse(f)) { as = f.replace(/(\.html?)$/i, `-w${job.id}$1`); if (f === first) shown = as; }
        const dest = path.join(J.P.DISPLAY, as);
        // (never over a file that is there; and what is no picture or style of a page is kept with the notes too)
        if (!isPage(f)) { if (!fs.existsSync(dest)) { fs.copyFileSync(path.join(dir, f), dest); if (/\.(?:png|jpe?g|gif|webp|svg|ico|css|woff2?|mp4|webm)$/i.test(f)) done.add(f); } continue; }
        fs.writeFileSync(dest, inert(fs.readFileSync(path.join(dir, f), 'utf8')));
        if (f === first) { const now = new Date(); fs.utimesSync(dest, now, now); }
        owned.set(as, { id: job.id, at: fs.statSync(dest).mtimeMs });
        out.push(as); done.add(f);
      } catch (e) { J.log(`work: page ${f} of "${job.name}" did not come onto the display (${e.message})`); }
    }
    keepRest(job, done);
    if (owned.size > 60) for (const k of [...owned.keys()].slice(0, owned.size - 60)) owned.delete(k);
    return { pages: out, first: out.includes(shown) ? shown : '' };
  }
  // this page, as it stands on the display now, is the copy a worker put there (written again by anyone since: no)
  function owner(page) {
    const o = owned.get(page);
    if (!o) return null;
    try { if (fs.statSync(path.join(J.P.DISPLAY, page)).mtimeMs === o.at) return `w${o.id}`; } catch {}
    owned.delete(page);
    return null;
  }

  const busyNow = () => running.size + (J.side && J.side.active && J.side.active() ? 1 : 0);
  function next() {
    // (between two sessions there is no harness for a moment: the jobs wait for the next one, they are not failed)
    if (!J.harness) return;
    while (busyNow() < MAX) {
      const job = jobs.find((j) => j.state === 'waiting');
      if (!job) return;
      begin(job);
    }
  }
  function begin(job) {
    const h = J.harness, dir = dirOf(job);
    const fail = (why) => { job.state = 'failed'; job.ended = Date.now(); job.why = why; save(); J.log(`work failed: "${job.name}" (${why})`); if (!fresh.has(job.id)) tell(job, `${The(job.name)} could not be started: ${why}.`, [], { failed: true }); };
    if (!can()) return fail('there are no worker sessions on this setup');
    let promptFile;
    try {
      keepRest({ id: job.id, name: `an earlier job ${job.id}` }); rmdir(dir);      // (a folder of that number left by an earlier job is not this one's)
      fs.mkdirSync(dir, { recursive: true });
      // his instructions as a routine gets them, whole (not the short form of a walled routine): the same file for
      // every worker, so that one worker's start is the next one's cache
      promptFile = J.writeRoutinePrompt(h.id || 'side', typeof h.promptAddendum === 'function' ? h.promptAddendum() : '', job.self ? { wall: false } : { wall: true, full: true });
    } catch (e) { return fail(`its instructions could not be written (${e.message})`); }
    job.state = 'working'; job.started = Date.now(); job.step = '';
    J.log(`work started: #${job.id} "${job.name}"${job.self ? ' (a change to himself: memory open, no web)' : job.shell ? ' (with a shell)' : ''}`);
    const steps = []; let whole = true, buf = '';
    const onData = (d) => {
      buf += d;
      let k;
      while ((k = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, k); buf = buf.slice(k + 1);
        if (!line.startsWith('{') || line.indexOf('"tool_use"') < 0) continue; steps.push(line);
        try {
          const m = JSON.parse(line);
          for (const c of (m.message && m.message.content) || []) if (c && c.type === 'tool_use') { const st = J.L.statusOf ? J.L.statusOf(c.name, c.input) : c.name; if (st) { job.step = String(st).slice(0, 80); job.stepAt = Date.now(); } }
        } catch {}
      }
      if (buf.length > 2e6) { buf = ''; whole = false; }
    };
    const done = (r) => {
      if (!running.has(job.id)) return;
      running.delete(job.id);
      job.ended = Date.now(); job.tokens = r.tokens || 0; job.step = ''; delete job.pid;
      const secs = Math.round((job.ended - job.started) / 1000);
      if (J.meter && J.meter.record && (r.tokens || Number.isFinite(r.usd))) {
        J.meter.record({ t: Math.round(job.started / 1000), src: 'worker', ...(job.for ? { for: job.for } : {}), name: job.name, total_ms: job.ended - job.started, calls: r.calls || 0, tokens: r.tokens || 0, ...(r.parts || {}), side: true, ...(Number.isFinite(r.usd) ? { usd: Math.round(r.usd * 1e4) / 1e4 } : {}) });
      }
      if (job.state === 'stopped') { J.log(`work stopped: #${job.id} "${job.name}" after ${secs} s`); keepRest(job); save(); return next(); }
      if (!r.ok) {
        job.state = 'failed'; job.why = clean(r.why || 'no result').slice(0, 200);
        J.log(`work failed: #${job.id} "${job.name}" after ${secs} s (${job.why})`);
        const got = r.started === false ? { pages: [] } : land(job, '');
        if (r.started === false) { rmdir(dir); delete job.started; }      // (it never ran: not one of the day's dozen)
        save();
        if (!fresh.has(job.id)) tell(job, `${The(job.name)} did not finish: ${job.why.replace(/[.!?]+$/, '')}.${got.pages.length ? ' What it had written so far is on its page.' : ''}`, got.pages, { failed: true });
        return next();
      }
      const rep = report(r.text);
      job.pageLine = pageLine(r.text);
      const got = land(job, rep.page);
      delete job.pageLine;
      job.state = 'done'; job.pages = got.pages; job.said = clean(rep.text).slice(0, 300);
      if (rep.full !== rep.text) job.full = rep.full;           // (what SAY_MAX cut is still for the page of it, mind/tray.js)
      J.log(`work done: #${job.id} "${job.name}" in ${secs} s, ${r.calls || 0} calls, ${Math.round((r.tokens || 0) / 1000)}k tokens${Number.isFinite(r.usd) ? `, $${r.usd.toFixed(2)}` : ''}${got.pages.length ? `, pages ${got.pages.join(', ')}` : ''}`);
      save();
      if (J.found) J.found({ id: `w${job.id}`, title: job.name, text: rep.full, steps: whole && (steps.length || !r.calls || r.calls < 2) ? steps : null });      // (into the record, for the brain)
      const said = (rep.text || `${The(job.name)} is done.`), shown = got.first ? [...got.pages.filter((p) => p !== got.first), got.first] : got.pages;
      tell(job, said, shown);
      next();
    };
    running.set(job.id, { stop: null });
    let handle = null;
    try {
      handle = h.side({ name: job.name, text: ask(job.name, job.briefFull || job.brief, J.P.person(), fwd(dir), !!job.self, !!(job.self || job.shell), fwd(J.P.data('display')), fwd(path.join(J.P.ROOT, 'docs', 'screen-kit.md'))), promptFile, model: job.model || '',
        wall: !job.self, self: !!job.self, lean: job.self || job.shell ? NOT_TOOLS : [...NOT_TOOLS, ...SHELL], timeoutMs: job.long ? LIMIT.long : LIMIT.default,
        env: { NOTSKYNET_DISPLAY_DIR: dir, NOTSKYNET_WORKER: String(job.id) }, onData, onDone: done });
    } catch (e) { handle = null; J.log(`work: ${e.message}`); }
    if (!handle) { done({ ok: false, started: false, why: 'the session for it did not start' }); return; }
    if (running.has(job.id)) { running.get(job.id).stop = handle.stop || null; job.pid = handle.pid || undefined; }
    save();
  }

  const today = () => jobs.filter((j) => (j.started || live(j)) && Date.now() - j.at < 24 * 3600e3).length;
  // o: { name, brief, model, long, self }. Returns { ok, id, line } (line: what the mind is told)
  function start(o) {
    const name = clean(o && o.name).slice(0, 60), brief = String((o && o.brief) || '').trim();
    if (name.length < 3 || name.split(' ').length > 6) return { ok: false, line: 'Not started: it needs a short name, the thing itself in two to four words ("Flight comparison").' };
    if (brief.length < 40) return { ok: false, line: 'Not started: the brief must say all the job needs (what to find or make, from where, what the result should be). The worker has none of this conversation.' };
    if (off()) return { ok: false, line: 'Workers are switched off in the settings: this one goes to a background helper instead (the Agent tool, in the background: LONG WORK in your instructions).' };
    if (J.harness && !sides(J.harness)) return { ok: false, line: 'There are no worker sessions on this setup: this one goes to a background helper instead (the Agent tool, in the background: LONG WORK in your instructions).' };
    if (NEEDS_MIND.test(brief)) return { ok: false, line: 'Not started: a worker has no browser, no screen and no login (those are the conversation\'s). By your one rule for long work this is a background helper\'s (the Agent tool, in the background: LONG WORK in your instructions).' };
    if (today() >= PER_DAY) return { ok: false, line: `Not started: ${PER_DAY} jobs were given to workers in the last day, and each is a session of its own. Do this one yourself, or tell them why it must wait.` };
    const same = jobs.find((j) => live(j) && j.name.toLowerCase() === name.toLowerCase());
    if (same) return { ok: false, id: same.id, line: `"${same.name}" is already ${same.state === 'working' ? 'being worked on' : 'waiting its turn'} (#${same.id}): not started twice.` };
    const model = clean(o.model).toLowerCase();
    const job = { id: ++seq, name, brief: clean(brief).slice(0, 300), briefFull: brief.slice(0, 20000), state: 'waiting', at: Date.now(), model: MODELS.test(model) ? model : '', long: !!o.long, self: !!o.self, shell: !!o.shell, how: /^(?:quiet|first)$/.test(o.how || '') ? o.how : '' };
    // What kind of request set it going (engine/run/meter.js: asked | scheduled | auto). 15 Dec 2026: a worker's cost
    // was no part of the day's budget for unasked work; it is now, unless they asked for the job.
    try { const f = J.meter && J.meter.source ? J.meter.source() : ''; if (f) job.for = f; if (f === 'asked') job.req = J.s.lastSubmit || 0; } catch {}      // (req: jobs of one request of theirs are told in one answer, mind/tray.js)
    fresh.add(job.id);
    jobs.push(job);
    jobs = jobs.filter((j) => live(j) || Date.now() - (j.ended || j.at) < KEEP).slice(-40);
    save();
    next();
    fresh.delete(job.id);
    if (job.state === 'failed') { job.told = true; save(); return { ok: false, id: job.id, line: `Not started: ${job.why}. Tell them so, or do it another way.` }; }
    const W = J.P.person();
    return { ok: true, id: job.id, line: `Started as #${job.id} "${job.name}"${job.state === 'waiting' ? ' (it waits its turn: two are at work)' : ''}. It runs in a session of its own and outlives this one. `
      + `Tell ${W.him} in one clause what you are finding out, without naming a worker and with no verdict of your own yet, and go on with what ${W.he} ask${W.s}. Its report comes to you when ${W.he} ${W.is} free, or the app tells it, and says so if it fails: do not wait for it.` };
  }
  // the same job once more, from the brief that was kept ("say the word and I'll start it again")
  function again(id) {
    const j = jobs.find((x) => x.id === id);
    if (!j) return { ok: false, line: 'There is no such job (workctl.py list shows them).' };
    if (live(j)) return { ok: false, id: j.id, line: `"${j.name}" is still ${j.state === 'working' ? 'being worked on' : 'waiting its turn'}.` };
    if (!j.briefFull) return { ok: false, line: `The brief of "${j.name}" was not kept: start it anew with its brief.` };
    return start({ name: j.name, brief: j.briefFull, model: j.model, long: j.long, self: j.self, shell: j.shell, how: j.how });
  }
  function stop(id) {
    const job = jobs.find((j) => j.id === id && live(j));
    if (!job) return false;
    const was = job.state;
    job.state = 'stopped'; job.ended = Date.now();
    save();
    const r = running.get(job.id);
    if (was === 'working' && r && r.stop) { try { r.stop(); } catch {} }
    else { running.delete(job.id); next(); }
    return true;
  }
  // they want nothing of it before they ask for it: it goes with the job and is obeyed when that ends (mind/tray.js, until)
  function hold(id, on) { const j = jobs.find((x) => x.id === id); if (j) { j.held = on; save(); } }
  const due = () => jobs.filter((j) => live(j) || j.untold);
  const active = () => jobs.filter(live);
  const list = () => jobs.map(({ briefFull, ...j }) => ({ ...j }));

  // said like a person ("what's the status?", mind/helpers.js): what is at work and what is waiting its turn
  function say() {
    const now = Date.now(), a = active();
    if (!a.length) return '';
    return a.map((j) => (j.state === 'waiting' ? `${The(j.name)} is waiting its turn.`
      : `I'm on ${theName(j.name)}, ${mins(now - j.started)} in${j.step && now - (j.stepAt || 0) < 5 * 60e3 ? `. Right now: ${lower(j.step).replace(/[.!?]+$/, '')}` : ''}.`)).join(' ');
  }
  // the same, for the floater that shows what is in the background (mind/helpers.js)
  const rows = () => active().map((j) => ({ what: j.name, state: j.state, started: j.started || j.at, step: j.step || '' }));
  // "how is the flight comparison going", "is the comparison done": a question about one of them by its name
  // (the whole sentence and nothing else in it: "is my flight going to be delayed" and "when the comparison is done,
  // send it to her" are requests, and were answered with the state of the flight comparison)
  function asks(text) {
    const t = asKnown(String(text || '')).toLowerCase().replace(/[^a-z0-9' ]+/g, ' ').replace(/\s+/g, ' ').trim();
    if (!t || t.split(' ').length > 12) return false;
    return active().some((j) => {
      const n = j.name.toLowerCase().replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();
      if (n.length < 4) return false;
      const N = `(?:the |that |my |your )?${n.replace(/ /g, ' ')}`;
      return new RegExp(`^(?:hey |ok |so |and )?(?:assistant )?(?:how(?:'s| is) ${N} (?:going|coming along|doing|coming)|is ${N} (?:done|ready|finished)|any (?:news|updates?|progress) on ${N}`
        + `|(?:what(?:'s|s| is) the )?status (?:of|on) ${N}|are you (?:still (?:on|working on|doing)|done with|finished with) ${N}|how far (?:along )?(?:is|are you (?:on|with)) ${N})(?: yet| now| so far)?(?: assistant)?$`).test(t);
    });
  }
  // the mind knows what is at work, in one line, when it changes (so it never starts one twice, and never pretends)
  let noteKey = '';
  // (a fresh session knows nothing of them: a finished job's notes are named to it once more)
  J.on('session:start', () => { noteKey = ''; for (const j of jobs) if (j.state === 'done' && j.notes) delete j.told; });
  J.on('session:ready', () => next());
  J.on('request:compose', (req) => {
    if (req.quiet) return;
    const a = active(), ended = jobs.filter((j) => !live(j) && !j.told && Date.now() - (j.ended || 0) < KEEP);
    const keyA = a.map((j) => `${j.id}${j.state[0]}`).join(',');
    if (!ended.length && keyA === noteKey) return;
    noteKey = keyA;
    if (!a.length && !ended.length) return;
    for (const j of ended) j.told = true;
    if (ended.length) save();
    const rowsA = a.map((j) => `#${j.id} "${j.name}" ${j.state === 'working' ? `at work, ${mins(Date.now() - j.started)} in` : 'waiting its turn'}${j.held ? ', kept until they ask for it' : ''}`);
    const left = (j) => (j.left ? `; files it left that are not on the display are in ${fwd(j.left)}` : '');
    const rowsE = ended.map((j) => (j.state === 'stopped' ? `#${j.id} "${j.name}" was stopped${left(j)}`
      : j.state === 'failed' ? `#${j.id} "${j.name}" FAILED (${j.why || 'no result'}); workctl.py again ${j.id} starts it once more, if they want it${left(j)}`
        : `#${j.id} "${j.name}" is done${j.notes ? `; what it worked out is in ${fwd(j.notes)} (read it before answering a question about it, do not work it out again)` : ''}${j.how === 'quiet' ? '; for their screen, not to be read aloud' : ''}${j.held ? '; kept until they ask for it' : ''}${left(j)}`));
    req.prefix.push(`[Your workers, each in a session of its own: ${[...rowsA, ...rowsE].join('; ')}. Each result is told when they are free: by you when it is handed to you, else by the app, which also tells a failure and answers "how is it going". Do not bring one up before that.${a.length ? ` They want nothing of one until they ask: PY ${fwd(path.join(J.P.ROOT, 'app', 'core', 'mind', 'queuectl.py'))} hold "its name", or it is told all the same.` : ''}]`);
  });
  J.on('shutdown', () => { for (const [id, r] of running) { const j = jobs.find((x) => x.id === id); J.log(`work: "${j ? j.name : id}" stopped with the app, unfinished`); try { r.stop && r.stop(); } catch {} } });
  // "stop", "cancel that" (mind/requests.js): what was set going a moment ago is what they mean. A job that has
  // been at work for a while is not ended by a word meant for his voice: that takes its name, or workctl.py stop.
  J.on('cancelled:all', () => { for (const j of active()) if (Date.now() - j.at < JUST) { J.log(`work: "${j.name}" ended with their "stop" (set going ${Math.round((Date.now() - j.at) / 1000)} s ago)`); stop(j.id); const t = setTimeout(() => { try { J.say(`I've stopped ${theName(j.name)} too.`, { interrupt: false }); } catch {} }, 1500); if (t.unref) t.unref(); } });
  // (a routine beside the conversation takes one of the two places: look again when it may have ended)
  const beat = setInterval(() => { if (jobs.some((j) => j.state === 'waiting')) next(); }, 30e3);
  if (beat.unref) beat.unref();

  // ---- his own tool (mind/workctl.py) ----
  J.route('/work', (req, res, url) => {
    const c = url.searchParams.get('do') || 'list', n = parseInt(url.searchParams.get('n') || '0', 10);
    const answer = (t) => res.writeHead(200, { 'Content-Type': 'text/plain; charset=utf-8' }).end(t);
    if (c === 'start') {
      let brief = '';
      try {
        const f = path.resolve(String(url.searchParams.get('file') || '')), rel = path.relative(path.resolve(J.P.RUN), f);
        if (rel && !rel.startsWith('..') && !path.isAbsolute(rel) && /^brief-[\w-]+\.txt$/.test(rel)) { brief = fs.readFileSync(f, 'utf8').replace(/^﻿/, ''); fs.rmSync(f, { force: true }); }
      } catch {}
      return answer(start({ name: url.searchParams.get('name'), brief, model: url.searchParams.get('model') || '', long: url.searchParams.get('long') === '1', self: url.searchParams.get('self') === '1', shell: url.searchParams.get('shell') === '1', how: url.searchParams.get('how') || '' }).line);
    }
    if (c === 'again') return answer(again(n).line);
    if (c === 'stop') return answer(stop(n) ? `Stopped #${n}.` : 'There is no such job at work (workctl.py list shows them).');
    if (c === 'list') {
      const now = Date.now();
      return answer(jobs.length ? jobs.slice(-12).map((j) => `#${j.id} "${j.name}": ${j.state}${j.state === 'working' ? `, ${mins(now - j.started)} in${j.step ? `, ${j.step}` : ''}` : j.ended ? `, ${mins(now - j.ended)} ago` : ''}${j.why ? ` (${j.why})` : ''}${j.pages && j.pages.length ? ` [${j.pages.join(', ')}]` : ''}${j.notes ? ` notes: ${fwd(j.notes)}` : ''}${j.said ? `: ${j.said.slice(0, 160)}` : ''}`).join('\n') : 'No jobs.');
    }
    res.writeHead(400).end('unknown command');
  });

  J.workers = { start, again, stop, list, active, say, rows, asks, can, owner, hold, due };
  next();
};
Object.assign(module.exports, { ask, report, NEEDS_MIND });
