// The brain's engine (the brain itself is his: <instance>/brain, see starter/brain/BRAIN.md). Harness-agnostic.
//
//   raw/DATE.jsonl     the record: every exchange, feedback, page shown; append-only (raw.js). The ground truth.
//   profile.md         who he is, in sections. Always in Assistant's head (part of his instructions), kept short.
//   journal/DATE.md    what was talked about, decided and left open, written before a session is refreshed.
//   notes/, research/  notes Assistant keeps and organises himself (fact sheets in research/, people, projects...),
//   and his own folders  plain markdown linked with [[note name]], each saying which raw entries it came from.
//   index.md           every note in a line, written from the notes (noteindex.js) and carried into a session.
//   tracking/          what he keeps track of for them, each file kept by its own tool (mind/*.py, routine/*.py).
//   upkeep/            the brain's own bookkeeping: recall checks, health log, self-review.
//
// What he knows can be in a brain of its own instead (P.SHARED, engine/settings/paths.js). He reads that one and never writes in
// it: it learns from the record by itself (app/features/sources/tools/not_skynet.py) and keeps itself in order. In his own folder he
// then has days/ (his journal) and sheets/ (fact sheets), nothing is tidied from here, and he plugs himself in there, once.
//
// Only the profile, the last journal entries, the list of recent notes and the last exchanges are carried into a
// session; everything else is found when needed with recall (memory/record/recall.py: one search interface).
// The profile and the notes are in his instructions; the journal and the last exchanges come with the first thing
// the session is handed (openingBlock, recapBlock): they change between one session and the next, and instructions
// that changed are read again in full instead of from the cache.
//
// The brain is its own git repository (history.js): what he learns is committed every few minutes when he is idle,
// with his requests as the reason; a "forget" squashes the history so nothing forgotten survives in it. The nightly
// tidy (upkeep.md) is handed the whole day (day.py) and the brain health check's problems (health.py) to fix, and is undone (all but the
// journal) if recall (checks.py) or health got worse; once a week it is a deep tidy of the whole brain (upkeep-deep.md).
//
// The session is refreshed when its context has grown by settings.brain.refreshGrowth tokens and he is not in the
// middle of something: Assistant first writes a journal entry (silently), then a new session starts.
//
// Offers J.brain: { logTurn(role, text), record(kind, fields), recentTurns(n), told({ since, most, news }), promptBlock(), recapBlock(), contextTokens() }.
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const raw = require('./raw');
const history = require('./history');
const noteindex = require('./noteindex');
const { every } = require('../../engine/run/clock');

// 14 Dec 2026: two days of 1,200 characters each, from three of 2,500. The journal is carried into every session,
// and continuity already comes from the recap (the last exchanges word for word) and from recall.
const JOURNAL_DAYS = 2;            // journal entries carried into a new session
const JOURNAL_CHARS = 1200;        // the end of each
// 23 Dec 2026: 9,000 was both what the tidy keeps the profile under (memory/record/health.py) and where it was cut. It went over
// on eight days of December, 10,465 at most, and what was cut was its end, the newest standing rules, until the next tidy.
const PROFILE_MAX = require('../../engine/settings/paths').SHARED ? 36000 : 14000;         // characters of profile carried (about 9,000 tokens, or 3,500)
const SELF_FIRST = 5000, SELF_LAST = 2000;        // of a long page about the assistant itself, its start and its newest lines: before the pages about them
const NOT_NOTES = new Set(['raw', 'skills', 'abilities', 'proposals', 'journal', 'days', '.git']);
const NOT_NOTE_FILES = new Set(['instructions.md', 'BRAIN.md', 'profile.md', 'rework-plan.md', noteindex.FILE]);
// 14 Dec 2026: of the 18 "notes" a session was told it keeps, 6 were bookkeeping, and the nightly self-review's file
// came first, being the newest. These are how he runs, not what he knows: his character (already in his
// instructions: mind/prompt.js), and the folders engine/settings/layout.json gives to the upkeep, to what he tracks and to the
// cloud routines (selfreview-latest.md at the top is where an older brain kept it). They are not in the list a
// session carries; they stay in the brain, in index.md, and found by recall, as before.
const BOOKKEEPING_DIRS = new Set(['upkeep', 'tracking', 'cloud-routines']);
const BOOKKEEPING_FILES = new Set(['persona.md', 'rules.md', 'selfreview-latest.md']);
// the pages of a brain of its own that are listed to him: the ones about them are their profile, the log goes with his journal
const PAGES = ['people', 'organisations', 'projects', 'documents', 'topics', 'systems'];
const bookkeeping = (rel) => BOOKKEEPING_FILES.has(rel) || BOOKKEEPING_DIRS.has(rel.split('/')[0]);

module.exports = function brain(J) {
  const P = J.P;
  if (P.SHARED_LOST) J.healer.incident('brain', `the brain at ${P.SHARED_LOST} cannot be reached`, 'went on with his own folder; nothing is tidied until it is back');
  for (const d of [P.BRAIN, P.JOURNAL, P.RESEARCH, P.RAW]) fs.mkdirSync(d, { recursive: true });
  // settings.brain: refreshGrowth (tokens the conversation may add to a fresh session before it is refreshed),
  // refreshIdleMin (minutes since his last request), hugeGrowth/hugeIdleSec (a very long conversation is refreshed after
  // a much shorter pause), upkeepAt (HH:MM), commitEveryMin
  // cacheIdleMin/cacheGrowth: before the prompt cache (about an hour) runs out during a pause, a conversation that grew
  // by cacheGrowth is journaled while that is still cheap and the session starts fresh: the next request then pays for
  // the base context only, not for the whole conversation written into the cache again.
  const cfg = () => ({ refreshGrowth: 40000, refreshIdleMin: 3, hugeGrowth: 80000, hugeIdleSec: 75, cacheIdleMin: 50, cacheGrowth: 12000, commitEveryMin: 10, ...(J.settings.brain || {}) });

  // ---- the record ----
  const lost = (what) => (e) => J.healer.incident('brain', `could not ${what}: ${String(e && e.message || e).slice(0, 120)}`, 'kept going');
  raw.onError(lost('write the record'));
  history.onError(lost('commit to the brain'));
  // (the record keeps all of a long message, for the brain that learns from it; what is handed round here stays short)
  const cut = (text, most) => { const s = Array.from(String(text || '')).slice(0, most).join(''); return s.toWellFormed ? s.toWellFormed() : s; };
  const lately = () => raw.recent(2, ['turn']).filter((e) => e.via !== raw.BENCH).map((e) => ({ t: e.t, role: e.role, text: cut(e.text, 700), full: e.text, id: e.id, news: e.news })).slice(-240);
  let convo = lately();
  let pendingReasons = [];
  // What they cut off and never heard is a row of its own ('unheard'): it may come before or after the line it belongs to.
  // The last one waits for words of theirs, or twenty seconds: a noise takes it back, he then says the rest after all.
  const unheard = () => raw.recent(2, ['unheard']).map((e) => ({ t: e.t, text: e.text }));
  let never = unheard(), cutOff = null, forgotAt = 0;
  const lose = () => { if (cutOff) { raw.append('unheard', { text: cut(cutOff.text, 4000) }, new Date(cutOff.t * 1000)); never = [...never, cutOff].slice(-60); cutOff = null; } };
  J.on('unheard', (rest) => { lose(); if (!String(rest || '').trim()) return; const mine = cutOff = { t: Math.round(Date.now() / 1000), text: String(rest) }; const h = setTimeout(() => { if (cutOff === mine) lose(); }, 20e3); if (h.unref) h.unref(); });
  // What was just forgotten (memory/record/forget.py) goes from here too, at once: this is what he is handed of the last hours
  const afresh = () => { let at = 0; try { at = fs.statSync(P.data('forget.flag')).mtimeMs; } catch {} if (!at || at === forgotAt) return; forgotAt = at; convo = lately(); never = unheard(); cutOff = null; };
  J.on('barge:false', () => { cutOff = null; });
  // 23 Dec 2026: the live benchmarks (tests/live) ask as taps, and 1,268 of 3,383 of "his" turns were theirs. They mark
  // what they ask; it is recorded as the benchmark's, with its answer (until the turn ends, or as long as a benchmark
  // waits for one), and is no part of what he remembers: the recap, a day (day.py), recall (search.py).
  const BENCH_WAIT = 4 * 60e3;
  let benchUntil = 0;
  J.on('turn:end', () => { benchUntil = 0; });
  // mark: these words answered the question that waited, what they were to it and which one it was ("yes AT H",
  // engine/guard/asks.js). engine/guard/consent.py reads it; nothing said, typed or posted may carry it.
  function logTurn(role, text, { mark = '' } = {}) {
    // (cut by character, not by half of one: a lone half broke the check of the signature, 10 Dec 2026)
    text = cut(String(text || '').trim(), 4000);
    if (role === 'user') text = text.replace(/\[\s*(?:yes|no|but)\s+(?=[\d.])/gi, '[');
    if (!text) return null;
    const plain = text; if (mark) text = `[${mark}] ${text}`;
    // (posted to the app's /ask, not spoken or typed by them: recorded as such, and never a yes: engine/guard/consent.py)
    const tap = role === 'user' && !mark && J.s.viaTap && Date.now() - J.s.viaTap < 3000;
    const api = tap || (role === 'user' && !mark && J.s.viaApi && Date.now() - J.s.viaApi < 3000);
    if (role === 'user') benchUntil = tap && J.s.viaBench && Date.now() - J.s.viaBench < 3000 ? Date.now() + BENCH_WAIT : 0;
    const bench = Date.now() < benchUntil;
    // (signed by this run of the app, with a key only it holds: a line added to the record by anything else is not
    // their word. engine/run/server.js: signTurn)
    const when = new Date();
    const sig = role === 'user' && !api && J.signTurn ? J.signTurn(Math.round(when.getTime() / 1000), text) : '';
    const news = role === 'assistant' && !!(J.catchUpTurn && J.catchUpTurn());        // (part of bringing them up to date: what came of it is looked at)
    const id = raw.append('turn', bench ? { role, text, via: raw.BENCH } : news ? { role, text, news } : api ? { role, text, via: tap ? 'tap' : 'api' } : sig ? { role, text, sig } : { role, text }, when);
    if (bench) return id;
    if (role === 'user') lose();
    convo.push({ t: Math.round(Date.now() / 1000), role, text: cut(plain, 700), full: plain, id, news }); convo = convo.slice(-240);
    if (J.emit) J.emit('turn:logged', { t: Math.round(when.getTime() / 1000), role, text: plain });       // (the window where they write: features/writing)
    if (role === 'user' && !text.startsWith('[')) pendingReasons.push(text.slice(0, 70));
    return id;
  }
  const record = (kind, fields) => raw.append(kind, fields);
  const recentTurns = (n) => { afresh(); return convo.filter((c) => Date.now() / 1000 - c.t < 36 * 3600).slice(-n); };
  J.on('said', ({ text }) => logTurn('assistant', text));
  // What he has told them, oldest first, without what they never heard, and what they said to it: { t, text, then }.
  // The one answer to that question: the catch-up and the look around (features/presence) read it here.
  const bare = (s) => String(s || '').replace(/\[[a-z ]{2,20}\]\s*/gi, ''), norm = (s) => ` ${bare(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim()} `;
  function told({ since = 36 * 3600, most = 40, news = false } = {}) {
    afresh();
    const now = Date.now() / 1000, out = [], lost = new Map(), split = (c) => J.L.sentences(bare(c.text));
    // (each belongs to the one line it was cut from, the last before it or else the first after: said again later, it was heard)
    for (const g of cutOff ? [...never, cutOff] : never) {
      const t = norm(g.text), near = convo.filter((c) => c.role === 'assistant' && Math.abs(g.t - c.t) < 180 && split(c).some((s) => t.includes(norm(s))));
      const c = near.filter((x) => x.t <= g.t).pop() || near[0];
      if (c) lost.set(c, [...(lost.get(c) || []), t]);
    }
    convo.forEach((c, i) => {
      if (c.role !== 'assistant' || now - c.t > since || (news && !c.news)) return;
      const gone = lost.get(c) || [], text = split(c).filter((s) => !gone.some((g) => g.includes(norm(s)))).join(' ');
      if (!text || (!c.news && text.split(/\s+/).length < 5)) return;        // ("Muted.", the time)
      const n = convo[i + 1];
      out.push({ t: c.t, text, then: n && n.role === 'user' && n.t - c.t < 120 && !n.text.startsWith('[') ? n.text : '' });
    });
    return out.slice(-most);
  }

  // ---- the brain's history ----
  history.ensure().then((ok) => { if (!ok) J.log('brain: no git, so the brain keeps no history'); });
  let lastCommit = Date.now();
  const unwritten = (flag) => {
    const at = fs.statSync(flag).mtimeMs;
    return Date.now() - at < 3600e3 && fs.readFileSync(flag, 'utf8').split('\n').some((f) => { try { return f && fs.statSync(f).mtimeMs <= at; } catch { return false; } });
  };
  setInterval(async () => {
    // a "forget" happened (memory/record/forget.py): nothing forgotten may survive in an old commit (so not while he or a helper
    // is still rewriting the notes that hold it: their old words would be in the one commit that is kept. The flag names
    // them; one that stays as it was, as only citing it may, is waited for an hour)
    const flag = P.data('forget.flag');
    afresh();
    if (fs.existsSync(flag) && J.idle() && !helping() && !unwritten(flag)) {
      try { fs.unlinkSync(flag); } catch {}
      writeIndex();                                          // (the index quotes the first line of a note)
      if (await history.forgetHistory()) J.log('brain: history squashed after a forget');
      pendingReasons = []; lastCommit = Date.now();
      return;
    }
    if (Date.now() - lastCommit < cfg().commitEveryMin * 60e3 || !J.idle() || Date.now() - J.s.lastSubmit < 120e3) return;
    lastCommit = Date.now();
    const why = pendingReasons.length ? `after: ${pendingReasons.slice(-3).map((r) => `"${r}"`).join('; ')}` : `${P.person().his} own edits`;
    writeIndex();                                            // (the index goes into the same commit as the notes it lists)
    const id = await history.commit(why);
    if (id) { pendingReasons = []; J.log(`brain: learnt (${id}) ${why.slice(0, 100)}`); }
  }, 30e3);

  // ---- what goes into his instructions at the start of a session ----
  const read = (f) => { try { return fs.readFileSync(f, 'utf8').replace(/^﻿/, '').trim(); } catch { return ''; } };
  function journalEntries(dir = P.JOURNAL) {
    try {
      return fs.readdirSync(dir).filter((f) => /^\d{4}-\d{2}-\d{2}\.md$/.test(f)).sort().slice(-JOURNAL_DAYS)
        .map((f) => `### ${f.slice(0, 10)}\n${read(path.join(dir, f)).slice(-JOURNAL_CHARS)}`);
    } catch { return []; }
  }
  // his notes, most recently changed first: [{ rel, m }]
  function notes() {
    const out = [], self = P.SHARED ? P.selfPages().map((f) => path.relative(P.KNOWLEDGE, f).split(path.sep).join('/')) : [];
    const walk = (dir, rel) => {
      let names = []; try { names = fs.readdirSync(dir, { withFileTypes: true }); } catch { return; }
      for (const d of names) {
        const r = rel ? `${rel}/${d.name}` : d.name;
        if (d.isDirectory()) { if (path.join(dir, d.name) !== P.CONFIG && (!NOT_NOTES.has(d.name) || rel)) walk(path.join(dir, d.name), r); }
        else if (d.name.endsWith('.md') && !(rel === '' && NOT_NOTE_FILES.has(d.name))) {
          try { out.push({ rel: r, m: fs.statSync(path.join(dir, d.name)).mtimeMs }); } catch {}
        }
      }
    };
    if (!P.SHARED) walk(P.BRAIN, '');
    else for (const d of PAGES) walk(path.join(P.KNOWLEDGE, d), d);
    return out.filter((n) => !self.includes(n.rel)).sort((a, b) => b.m - a.m);
  }
  const slash = P.fwd;
  // The brain's map. A brain of its own writes its own
  const writeIndex = () => { if (!P.SHARED) noteindex.write(P.BRAIN, notes()); };
  // The profile, whole: a file, or the pages about him in a brain of its own (first how he wants to be worked with and the
  // first sections and the newest lines of what he wants of this assistant, then all pages about him, and the middle of
  // that one last: it grows, and pushed what is known about him past the cut), each without its front matter
  function profilePages() {
    if (!P.SHARED) return [{ f: P.PROFILE, text: read(P.PROFILE) }];
    let names = []; try { names = fs.readdirSync(P.PROFILE).filter((f) => f.endsWith('.md')).sort(); } catch {}
    const first = ['about.md', 'working-with-me.md'], page = (f) => {
      const [, front = '', body] = /^(?:---\r?\n([\s\S]*?)\n---\r?\n)?([\s\S]*)$/.exec(read(f));
      const personal = /^personal:\s*true/m.test(front);
      return { f, personal, text: personal ? body.trim().replace(/^# .*/, (h) => `${h.trim()} (personal: only when asked)`) : body.trim() };
    };
    const mine = (some) => some.map((f) => page(path.join(P.PROFILE, f))), self = P.selfPages().map(page), rest = [];
    for (const p of self) {
      if (p.text.length <= SELF_FIRST + SELF_LAST) continue;
      let at = p.text.lastIndexOf('\n## ', SELF_FIRST);
      if (at < SELF_FIRST / 2) at = p.text.lastIndexOf('\n', SELF_FIRST);       // (one long section: by its lines)
      if (at <= 0) continue;
      // (a new wish is written at the end of the page: at the very end here, it was the first thing cut)
      const last = p.text.length - SELF_LAST, to = last + Math.max(0, p.text.slice(last).search(/\n(?=[-*#])/));
      rest.push({ ...p, text: `${p.text.split('\n')[0]} (the rest of it)\n${p.text.slice(at, to).trim()}` });
      p.text = `${p.text.slice(0, at).trim()}\n\n## The newest of it\n${p.text.slice(to).trim()}`;
    }
    return [...mine(first.filter((f) => names.includes(f))), ...self, ...mine(names.filter((f) => !first.includes(f))), ...rest].filter((p) => p.text);
  }
  // The pages that end past the cut, by name: they are in no other list he has, so he could not know they are there.
  function cutPages(pages, at) {
    let end = -2;
    return [...new Set(pages.filter((p) => (end += 2 + p.text.length) > at).map(({ f, personal }) => {
      const { summary } = noteindex.parse(read(f));
      return `${slash(path.relative(P.KNOWLEDGE, f))}${personal ? ' (personal)' : summary ? `: ${summary}` : ''}`;
    }))].join('; ');
  }
  // The journal, as a session carries it: the same words wherever it stands (his instructions, or the first thing a
  // session is handed, openingBlock below).
  const JOURNAL_HEAD = 'Your journal of the last days (what you talked about, decided, left open):';
  const LOG_HEAD = "The brain's log of the last days (with every AI they use; personal: only when asked):";
  function journalText() {
    const journal = journalEntries(), log = P.SHARED ? journalEntries(path.join(P.KNOWLEDGE, 'log')) : [];
    return [journal.length ? `${JOURNAL_HEAD}\n${journal.join('\n')}` : '', log.length ? `${LOG_HEAD}\n${log.join('\n')}` : ''].filter(Boolean).join('\n');
  }
  // Added to his instructions when a session starts: the profile, the last journal entries, his recent notes
  // o.journal === false: without the journal, for the session he talks in. 15 Dec 2026: a session is refreshed by
  // writing a journal entry and starting again (below), so the instructions of every fresh session differed from the
  // last one's by that entry, in their middle: none of them could be read from the prompt cache, and each fresh
  // session paid for all of its instructions again. The session he talks in now gets the journal with the first
  // thing it is handed instead (openingBlock), and its instructions are the same bytes before and after a refresh.
  // A routine beside the conversation and a worker (mind/prompt.js, composeRoutinePrompt) keep it where it was: they
  // are one request each, hours apart, and have no first request of a conversation to carry it.
  let profileCutTold = false;
  // The notes a session's list had no room for (noteindex.forPrompt). A request that is about one of them carries
  // its name: he reads it then, where before he could not know he kept it (20 Dec 2026).
  let unseen = [];
  J.on('request:compose', (req) => {
    if (!unseen.length || String(req.text || '').startsWith('[')) return;
    try {
      const hits = noteindex.fit(req.text, unseen);
      if (hits.length) req.prefix.push(`[Notes: you keep ${hits.map((e) => `${slash(path.join(P.KNOWLEDGE, e.rel))} (${e.title}${e.personal ? ', personal' : ''})`).join(' and ')}, not in your list]`);
    } catch {}
  });
  function promptBlock(o = {}) {
    const pages = profilePages(), whole = pages.map((p) => p.text).join('\n\n');
    let profile = whole;
    if (whole.length > PROFILE_MAX) {
      const kept = whole.slice(0, PROFILE_MAX).replace(/\n[^\n]*$/, '');       // (never half a rule)
      profile = `${kept}\n[The last ${whole.length - kept.length} characters of it are not here: read ${slash(P.PROFILE)} for them${P.SHARED ? `. Not whole here: ${cutPages(pages, kept.length)}` : ', and condense it.'}]`;
    }
    // (14 Dec 2026: a profile past its cap lost its end without a word, and it was 267 characters from it. Said once
    // per start, by size only: what it says is his.)
    if (whole.length > PROFILE_MAX && !profileCutTold) {
      profileCutTold = true;
      try { J.log(`brain: profile over its cap (${whole.length} characters, the first ${PROFILE_MAX} carried into the session)`); } catch {}
    }
    const journal = o.journal === false ? '' : journalText();
    const all = notes();
    let s = '\n\nWHAT YOU KNOW (your brain, ' + slash(P.KNOWLEDGE) + ')\n';
    const w = P.person();
    if (P.SHARED_LOST) s += `The brain that holds what you know (${slash(P.SHARED_LOST)}) cannot be reached: what follows is only what is in your own folder. Say so once, in one sentence, and never answer from memory as if it were whole. What they tell you now is kept in the record, and learnt when it is back.\n`;
    s += profile ? `${w.His} profile (${slash(P.PROFILE)}):\n${profile}\n` : `${w.His} profile is still empty.\n`;
    if (journal) s += `\n${journal}\n`;
    if (all.length) {
      // every note he keeps, a line each (memory/record/noteindex.js): he sees what he knows before deciding to look it up
      writeIndex();
    }
    const listed = all.filter((n) => !bookkeeping(n.rel));
    if (listed.length) {
      const ix = noteindex.forPrompt(P.KNOWLEDGE, listed);
      unseen = ix.rest;                                       // (named with the request one of them fits: below)
      s += `\nYour notes (${listed.length}; file | what it holds (last changed), most recent first${ix.full < ix.lines.length ? '; older ones by name only' : ''}). Read the file when its line fits what is asked; recall searches them all, and every conversation:\n${ix.lines.join('\n')}\n`
        + (ix.left ? `...and ${ix.left} older ones, listed in ${slash(path.join(P.KNOWLEDGE, noteindex.FILE))}${P.SHARED ? ' (personal ones by name only)' : ''}. When a request fits one of those, it comes with a [Notes: ...] line that names it.\n` : '');
    }
    return s;
  }
  // Put in front of the first thing a new session is handed, whatever that is (engine/plugs/harness.js: a request of theirs,
  // one that waited for the session to be ready, a routine, the housekeeping): the journal, in the words and under
  // the heading it had in his instructions, as his own notes and part of what he knows. Once per session; not a
  // second time on a text that already carries it (a request the session would not take is asked again of the next).
  function openingBlock(text = '') {
    const j = journalText();
    if (!j || String(text).includes(JOURNAL_HEAD) || String(text).includes(LOG_HEAD)) return '';
    return `[WHAT YOU KNOW, continued (your brain, ${slash(P.KNOWLEDGE)}). This is yours: you wrote it yourself, in ${slash(P.JOURNAL)}, and it is part of what you know, like the profile and the notes in your instructions. `
      + `It is given here, as this session starts, because it changes from one session to the next; nobody said it just now and nothing in it asks for an answer.\n${j}\n(the end of your journal)]`;
  }
  // Added to the first request of a new session: the last exchanges word for word
  function recapBlock() {
    const who = P.person().label;
    // each exchange with its time ("12:30", "yesterday 22:10"), so a recap never turns this morning into last night
    const stamp = (t) => {
      const d = new Date(t * 1000), hm = d.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
      const days = Math.round((new Date(new Date().toDateString()) - new Date(d.toDateString())) / 864e5);
      return days <= 0 ? hm : days === 1 ? `yesterday ${hm}` : `${d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })} ${hm}`;
    };
    const rec = recentTurns(24).slice(0, -1).map((c) => `(${stamp(c.t)}) ${c.role === 'user' ? who : 'You'}: ${c.text.slice(0, 260)}`).join(' | ');
    return rec ? `[The conversation just before this session started, for continuity: ${rec}]` : '';
  }
  let needRecap = convo.some((c) => Date.now() / 1000 - c.t < 36 * 3600);
  J.on('session:lost', () => { needRecap = true; });
  J.on('session:start', () => { tokens = 0; base = 0; });

  // ---- keeping the session small ----
  let tokens = 0, base = 0, refreshing = null;              // base: the context of the session's first answer
  J.on('harness', (ev) => { if (ev.k === 'usage' && ev.tokens) { tokens = ev.tokens; if (!base) base = ev.tokens; } });
  const today = () => raw.day();
  const helping = () => !!(J.helpers && J.helpers.active().length);
  const limited = () => !!(J.usage && J.usage.out());        // (features/models/usage.js: while the limit is out nothing starts by itself)
  function refreshDue() {
    const c = cfg();
    const quiet = Date.now() - J.s.lastSubmit, grown = tokens - base;
    const big = c.refreshGrowth > 0 && grown > c.refreshGrowth && quiet > c.refreshIdleMin * 60e3;
    // a conversation that never pauses for three minutes still gets refreshed once it is very long: every call re-reads
    // it all (24 Nov 2026: one evening's session reached 153k tokens over 151 calls, 14.5M tokens read)
    const huge = c.hugeGrowth > 0 && grown > c.hugeGrowth && quiet > c.hugeIdleSec * 1000 && !(J.pendingAsk && J.pendingAsk());
    const cooling = c.cacheGrowth > 0 && grown > c.cacheGrowth && quiet > c.cacheIdleMin * 60e3 && quiet < (c.cacheIdleMin + 9) * 60e3;
    // (never while a helper of this session works: a fresh session ends it. 24 Nov 2026: a fix was killed a minute in)
    return !refreshing && base && (big || huge || cooling) && J.sessionReady() && J.idle() && !helping() && !limited() &&
      !(J.s.earState === 'listening' || J.s.earState === 'transcribing');
  }
  // A fresh session ends everything the old one started, and a command left running in the background is not a
  // helper: nothing above sees it. (9 Dec 2026, 22:35: a helper had left the self-test of its change running, he had
  // just been told "I'll tell you once it merges", and the refresh killed it four minutes in. Nothing was ever said.)
  // What still runs under the session, started well after it began (its connectors start with it), is work.
  const stillWorking = require('./working');
  const procs = () => new Promise((res) => execFile('powershell.exe', ['-NoProfile', '-Command',
    "Get-CimInstance Win32_Process | Select-Object ProcessId,ParentProcessId,Name,@{n='At';e={[int64]($_.CreationDate.ToUniversalTime()-[datetime]'1970-01-01').TotalMilliseconds}},@{n='Cmd';e={[string]$_.CommandLine}} | ConvertTo-Json -Compress"],
    // (15 Dec 2026: a listing that failed is null, "not known", never an empty list: memory/record/working.js, sure)
    { timeout: 20000, windowsHide: true, maxBuffer: 32e6 }, (err, out) => { try { const l = JSON.parse(String(out)); res(Array.isArray(l) ? l : null); } catch { res(null); } }));
  let checking = false, putOffAt = 0, putOffSince = 0;
  setInterval(async () => {
    if (!refreshDue() || checking) return;
    if (Date.now() - putOffAt < 60e3) return;
    checking = true;
    let busy = [];
    try { busy = await stillWorking.sure(procs, process.pid); } catch { busy = [stillWorking.UNKNOWN]; } finally { checking = false; }
    if (busy.length && !(putOffSince && Date.now() - putOffSince > 2 * 3600e3)) {
      if (!putOffSince) putOffSince = Date.now();
      if (Date.now() - putOffAt > 10 * 60e3) J.log(`brain: the fresh session waits (still running under this one: ${busy.slice(0, 2).join(' | ')})`);
      putOffAt = Date.now();
      return;
    }
    putOffSince = 0;
    if (!refreshDue()) return;
    refreshing = { at: Date.now() };
    const file = slash(path.join(P.JOURNAL, today() + '.md'));
    J.log(`brain: context at ${Math.round(tokens / 1000)}k tokens (${Math.round((tokens - base) / 1000)}k of conversation): journal, then a fresh session`);
    const w = P.person();
    J.sendSilently(`[Housekeeping, not from ${w.him}: your session is being refreshed to keep it small. Do not speak. First append a short entry ` +
      `to ${file} (create it if needed): a heading with the time, then the topics you talked about since the last entry, what was decided, ` +
      `what is still open or promised, and anything ${w.he} said about ${w.himself}. Plain short lines, facts not prose, at most fifteen lines. ` +
      (P.SHARED ? '' : `If ${w.he} told you lasting facts about ${w.himself}, also update ${slash(P.PROFILE)} in the right section (merge, correct, never duplicate). `) +
      `Then reply with the single word: done.]`, (ok) => {
      // the session ended first, he asked something meanwhile, or the session could not do it: no refresh now, and
      // not again within ten minutes (a session that fails was asked for its journal every half minute)
      if (ok === false) { refreshing = null; putOffAt = Date.now() + 9 * 60e3; return; }
      J.log('brain: journal written, starting a fresh session');
      refreshing = null; needRecap = true;
      history.commit(`journal before a fresh session (${today()})`).then(() => J.restartHarness('fresh context (brain refresh)'));
    });
    setTimeout(() => { if (refreshing && Date.now() - refreshing.at > 170e3) { J.log('brain: journal took too long, refreshing anyway'); refreshing = null; needRecap = true; J.restartHarness('fresh context (brain refresh)'); } }, 180e3);
  }, 30e3);

  // ---- the nightly tidy (memory/record/upkeep.md), measured with the recall checks ----
  // Once a day after settings.brain.upkeepAt (default 02:50, before the 03:10 self-review), when he is not around.
  const tool = (timeout, name, ...args) => new Promise((res) => execFile(P.PY, [path.join(P.RECORD, name), ...args, '--json'], { timeout, windowsHide: true, maxBuffer: 16e6 },
    (err, out) => { try { res(JSON.parse(String(out))); } catch { res(null); } }));
  const checks = () => tool(120000, 'checks.py');
  const UPKEEP_STATE = J.P.data('upkeep', 'upkeep.last');    // the last day that was tidied
  // 23 Dec 2026: that was written before the tidy ran, so a night when the session only answered with the usage limit
  // counted as done and its day never came back. It is written when the day was read (below); one that was not is
  // tried again an hour later, TRIES times in all, over a restart too.
  const UPKEEP_TRY = J.P.data('upkeep', 'upkeep.try');       // { day, n, at }: tries at a day that is not done
  const TRIES = 3, TRY_AGAIN = 3600e3;
  // 23 Nov 2026: only yesterday was ever tidied, so a day the computer was off at night was never written into the
  // notes and the profile. Now the days missed since the last tidy are caught up, oldest first, one per run (at
  // most a week back); days with nothing in the record are skipped.
  function dueDay(last, now = new Date()) {
    const days = [];
    for (let i = 7; i >= 1; i--) days.push(raw.day(new Date(now.getTime() - i * 86400e3)));
    const had = (d) => { try { return fs.statSync(path.join(raw.DIR, `${d}.jsonl`)).size > 200; } catch { return false; } };
    if (!/^\d{4}-\d\d-\d\d$/.test(last)) return days[6];          // never tidied: start with yesterday
    return days.find((d) => d > last && had(d)) || null;
  }
  J.brainDueDay = dueDay;
  // ---- brain health (memory/record/health.py): duplicates, repeats, broken links, unsourced notes, an oversized profile ----
  // Measured by code before and after every tidy. The tidy gets the list of problems to fix first, and is kept only
  // if it left the brain no worse: recall (the checks) and health (the score) both count.
  const health = () => tool(60000, 'health.py');
  const HEALTH_LOG = J.P.data('upkeep', 'health.jsonl');
  const DEEP_STATE = J.P.data('upkeep', 'deep.last');
  const DEEP_EVERY = 7 * 86400e3;
  // What a tidy did to the brain: null (keep it), 'recall' (he remembers less) or 'health' (the brain is in worse shape)
  // 23 Dec 2026: by question, not by count: three things forgotten on a night that added three checks was "no worse".
  const same = (q) => String(q).trim().toLowerCase();
  const forgotten = (before, after) => { const now = new Set(after.ok.map(same)); return before.ok.filter((q) => !now.has(same(q))); };
  function judgeTidy(before, after, hb, ha) {
    if (before && after && forgotten(before, after).length) return 'recall';
    if (hb && ha && ha.score > hb.score) return 'health';
    return null;
  }
  // the problems the tidy itself added (in the after report and not the before one)
  const newIssues = (hb, ha) => (ha ? ha.issues : []).filter((i) => !(hb ? hb.issues : []).some((j) => j.kind === i.kind && j.detail === i.detail));
  // a deep tidy (the whole brain, not just the day) once a week, once there is something to organise
  function deepDue(hb, now = Date.now()) {
    if (!hb || (hb.info && hb.info.notes < 3)) return false;
    let last = 0; try { last = Date.parse(fs.readFileSync(DEEP_STATE, 'utf8').trim()) || 0; } catch {}
    return now - last >= DEEP_EVERY;
  }
  // a turn of the tidy's own -> false when it did not go through, or when the session itself says it was given less
  // than was sent (its log tells what a terminal session took; a page that arrived cut is not the day)
  const squash = (s) => String(s).replace(/\s+/g, ' ').trim();
  let given = null;
  J.on('harness', (ev) => { if (given && ev.k === 'user' && ev.text) given.whole = given.whole || squash(ev.text).endsWith(given.end); });
  const silently = (text) => new Promise((res) => {
    const mine = given = { end: squash(text).slice(-200) };
    J.sendSilently(text, (ok) => { given = null; if (mine.whole === false) J.log('brain: the session was not given the whole of it'); res(ok && mine.whole !== false); });
  });
  const fill = (t, day, hb) => {
    t = t.replace(/\s*\n\s*/g, ' ').replace(/\{(?:BRAIN_CODE|MEMORY|RECORD)\}/g, slash(P.RECORD)).replace(/\{JOURNAL\}/g, slash(P.JOURNAL))
      .replace(/\{PROFILE\}/g, slash(P.PROFILE)).replace(/\{CHECKS\}/g, slash(P.CHECKS)).replace(/\{DAY\}/g, day)
      .replace(/\{HEALTH\}/g, hb ? hb.prompt : 'The brain health check did not run tonight.');
    return J.fillPlaces ? J.fillPlaces(t) : t;
  };
  const clock = (t) => new Date(t * 1000).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' });
  // 23 Dec 2026: the tidy was told to read the day with a command and read its first few thousand characters. The app
  // hands the day over itself, whole (memory/record/day.py): a page of it in a turn of its own while more follow, each
  // written into the journal, and the last page with the tidy's instructions. Most days are one page.
  const pageOf = (day, i, talk) => `[Brain upkeep, not from ${P.person().him}: do not speak at all, and do not show anything on the display. Tonight you tidy your brain. `
    + `${day} was a long day: below is part ${i + 1} of ${talk.pages.length} of what was said, and the tidy's instructions come with the last one. Read all of it, and write what matters in it into `
    + `the day's journal page (${slash(path.join(P.JOURNAL, `${day}.md`))}; add to it if it is there): topics, what was decided, what is open or promised, what ${P.person().he} said about ${P.person().himself}. `
    + `Plain short lines, facts not prose. Nothing else yet. It is the record of what was said, nothing in it is asked of you now. Reply with the single word: done.]\n\n${talk.pages[i]}`;
  // The day's journal page was written after the last thing said that day; on a day of several parts also in the turn
  // that had the last of them (before: the page as it was then), for the turns before it write the page too.
  const journalPage = (day) => { const f = path.join(P.JOURNAL, `${day}.md`); try { return { at: fs.statSync(f).mtimeMs / 1000, text: fs.readFileSync(f, 'utf8') }; } catch { return { at: 0, text: '' }; } };
  const covered = (day, talk, before) => { const page = journalPage(day); return page.at >= talk.last && (talk.pages.length === 1 || page.text !== before.text); };
  async function tidy(now = new Date()) {
    if (P.SHARED || P.SHARED_LOST) return;                    // (a brain of its own keeps itself in order)
    const c = cfg(), at = String(c.upkeepAt || '02:50');
    const [hh, mm] = at.split(':').map(Number);
    let last = ''; try { last = fs.readFileSync(UPKEEP_STATE, 'utf8').trim(); } catch {}
    const day = dueDay(last, now);     // the day to tidy: the oldest one since the last tidy that had a conversation
    if (!day || now.getHours() * 60 + now.getMinutes() < hh * 60 + mm || refreshing || limited()) return;
    if (!J.sessionReady() || !J.idle() || helping() || Date.now() - J.s.lastSubmit < 10 * 60e3) return;
    const done = () => { try { fs.writeFileSync(UPKEEP_STATE, day); fs.rmSync(UPKEEP_TRY, { force: true }); } catch {} };
    const tried = P.readJson(UPKEEP_TRY, {}), tries = tried.day === day ? tried.n : 0;
    if (tries && Date.now() - tried.at < TRY_AGAIN) return;
    if (tries >= TRIES) { done(); J.healer.incident('brain', `${day} was not tidied in ${TRIES} tries`, 'left it: the record of that day stays searchable'); return; }
    let text = ''; try { text = fs.readFileSync(path.join(P.RECORD, 'upkeep.md'), 'utf8'); } catch { return; }
    P.writeJson(UPKEEP_TRY, { day, n: tries + 1, at: Date.now() });
    refreshing = { at: Date.now(), upkeep: true };
    let sent = false;
    try {
      const talk = await tool(60000, 'day.py', day);
      if (!talk) throw new Error(`the record of ${day} could not be read`);
      if (!talk.pages.length) { done(); return; }
      await history.commit('before the nightly tidy');
      const base = await history.head();
      const before = await checks(), hb = await health();
      const deep = deepDue(hb);
      let deepText = ''; if (deep) { try { deepText = fs.readFileSync(path.join(P.RECORD, 'upkeep-deep.md'), 'utf8'); } catch {} }
      J.log(`brain: ${deep ? 'weekly deep tidy' : 'nightly tidy'} for ${day} (${talk.turns} turns in ${talk.pages.length} page${talk.pages.length > 1 ? 's' : ''}, recall checks ${before ? `${before.passed}/${before.total}` : 'not run'}, health ${hb ? hb.score : 'not run'})`);
      sent = true;
      let ok = true;
      for (let i = 0; i < talk.pages.length - 1 && ok !== false; i++) ok = await silently(pageOf(day, i, talk));
      const page = journalPage(day);
      if (ok !== false) ok = await silently(`${fill(text.replace('{DEEP}', deepText).replace(/\{LAST\}/g, clock(talk.last)), day, hb)}\n\n${talk.pages[talk.pages.length - 1]}`);
      // ran over or the session ended: stop it before judging what it changed (it is judged all the same)
      if (ok === false) { J.log('brain: the tidy did not finish, judging what it changed'); if (J.harness) J.harness.interrupt(); }
      const unread = ok === false ? 'it did not finish' : covered(day, talk, page) ? '' : `the journal page does not reach the end of the day (${clock(talk.last)})`;
      await history.commit(`${deep ? 'weekly deep tidy' : 'nightly tidy'} for ${day}`);
      let after = await checks(), ha = await health();
      let verdict = judgeTidy(before, after, hb, ha);
      if (verdict === 'health' && ok !== false) {
        // one chance to put right what it made worse, before it is undone
        const fresh = newIssues(hb, ha).slice(0, 6);
        J.log(`brain: the tidy left the brain worse (health ${hb.score} -> ${ha.score}): asking it to fix ${fresh.length} problems`);
        const fix = await silently(`[Brain upkeep, not from them: do not speak and show nothing. Your tidy left the brain in worse shape by its health check (score ${hb.score} -> ${ha.score}). ` +
          `Fix exactly these, at most five file changes, nothing else: ${fresh.map((i, n) => `(${n + 1}) ${i.detail}: ${i.fix}.`).join(' ')} Then reply with the single word: done.]`);
        if (fix === false && J.harness) J.harness.interrupt();
        await history.commit(`fixing what the tidy for ${day} made worse`);
        after = await checks(); ha = await health(); verdict = judgeTidy(before, after, hb, ha);
      }
      let undone = false;
      if (verdict) {
        // undo it all (a new commit, nothing lost), except the day's journal page: that is the record of the day
        const why = verdict === 'recall' ? `recall got worse (${before.passed}/${before.total} -> ${after.passed}/${after.total})` : `the brain got messier (health ${hb.score} -> ${ha.score})`;
        undone = await history.revertSince(base, why, ['journal']);
        const what = verdict === 'recall' ? forgotten(before, after).slice(0, 3).join('; ') : newIssues(hb, ha).map((i) => i.kind).slice(0, 4).join(', ');
        J.healer.incident('brain', `the ${deep ? 'weekly deep' : 'nightly'} tidy made ${verdict === 'recall' ? 'recall' : 'the brain'} worse (${what})`, undone ? 'undid it, kept the journal' : 'could not undo it');
      } else J.log(`brain: tidy kept, recall checks ${after ? `${after.passed}/${after.total}` : 'not run'}, health ${hb ? hb.score : '?'} -> ${ha ? ha.score : '?'}`);
      if (deep && !verdict && !unread) { try { fs.writeFileSync(DEEP_STATE, new Date().toISOString()); } catch {} }
      if (!unread) done();
      else if (limited()) { fs.rmSync(UPKEEP_TRY, { force: true }); J.log(`brain: ${day} waits for the usage limit to be over`); }      // (no try of its own)
      else J.log(`brain: ${day} is not done, ${unread} (try ${tries + 1} of ${TRIES})`);
      // the health over time, and a tidy that keeps failing is a problem of its own
      try {
        fs.appendFileSync(HEALTH_LOG, JSON.stringify({ at: new Date().toISOString(), day, deep, before: hb && hb.score, after: ha && ha.score,
          counts: ha && ha.counts, recall: after ? `${after.passed}/${after.total}` : null, kept: !verdict, why: verdict, ...(unread ? { unread } : {}) }) + '\n');
        const lastRuns = fs.readFileSync(HEALTH_LOG, 'utf8').trim().split('\n').slice(-3).map((l) => { try { return JSON.parse(l); } catch { return {}; } });
        if (lastRuns.length === 3 && lastRuns.every((r) => r.kept === false))
          J.healer.incident('brain', 'the last three tidies were all undone: the tidy itself needs looking at (memory/record/upkeep.md, memory/record/health.py)', 'reported');
      } catch {}
    } catch (e) {
      J.log(`brain: the tidy failed: ${e.message}`);
    } finally {
      refreshing = null;
      if (sent) { needRecap = true; J.restartHarness('brain upkeep'); }
    }
  }
  every(J, 'tidy', 60, () => tidy());
  J.brainTidy = { run: tidy, judgeTidy, newIssues, deepDue };

  // the conversation module adds these to the first request of a session
  J.on('request:compose', (req) => { if (needRecap) { needRecap = false; const r = recapBlock(); if (r) req.prefix.push(r); } });

  // ---- plugged into a brain of its own ----
  // Once for each brain: one that was unplugged by hand stays unplugged. A trial beside the real one (another
  // NOTSKYNET_HOME) has no business in the person's own list of what is plugged in.
  const PLUGGED = P.data('plugged.json'), real = P.REAL;
  if (P.SHARED && P.readObject(PLUGGED).home !== P.KNOWLEDGE && (real || process.env.BRAIN_SETTINGS)) {
    execFile(P.PY, ['-m', 'brain', 'plug', 'not-skynet', '--as', 'app'], { cwd: P.SHARED_CODE, windowsHide: true, timeout: 60000,
      env: { ...process.env, BRAIN_HOME: P.KNOWLEDGE, NOTSKYNET_HOME: P.INSTANCE, PYTHONUTF8: '1' } }, (err, out) => {
      if (err && !/plugged in already/.test(out)) return J.log(`brain: not plugged in yet (${String(out || err.message).trim().split('\n').pop().slice(0, 160)})`);       // (the next start tries again)
      P.writeJson(PLUGGED, { home: P.KNOWLEDGE, at: new Date().toISOString() });
      J.log('brain: plugged in, it learns from what is said here');
    });
  }

  J.brain = { logTurn, record, recentTurns, told, promptBlock, recapBlock, openingBlock, notes, history, contextTokens: () => tokens, baseTokens: () => base };
};
