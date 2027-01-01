// The display: Assistant writes HTML pages into data/display, and each one is shown where it fits: a small card next
// to the orb, a pop-up over what he is doing (small or big), or the Assistant window when he has it open. A page written
// while a request is still being worked on is held back and shown the moment the answer starts. Pages in steps are
// walked through as he speaks; live pages rerun their tool while on screen. Captions (what he said, what Assistant is
// doing, what Assistant says) are here too.
// Offers J.displayCommand(cmd, arg), J.showInWindow(id), J.isDisplayPath(p), J.walkthroughActive(), J.cardState(),
// J.captions(), J.popupOpen().
'use strict';
const fs = require('fs');
const path = require('path');
const { execFile, spawn } = require('child_process');
const { shared } = require('./answerpage');

const VERDICT_WORDS = 9;      // a spoken line this long before a page is written is the answer itself, not a status line

module.exports = function display(J) {
  const G = J.G, settings = J.settings, DIR = J.P.DISPLAY;
  const TAB_HOURS = 6;                              // pages from the last 6 hours come back as tabs after a restart
  fs.mkdirSync(DIR, { recursive: true });
  try { for (const f of fs.readdirSync(DIR)) { const p = path.join(DIR, f); if (Date.now() - fs.statSync(p).mtimeMs > 7 * 864e5) fs.unlinkSync(p); } } catch {}   // a week at most

  let pages = [], history = [], seen = null;        // seen: name -> mtime already seen (null until the first scan)
  const hidden = new Map();                         // tab closed by him: name -> mtime at that moment
  const refreshing = new Set();                     // live pages being rewritten by their tool: an update, not news
  const forceWindow = new Set();                    // reopened on request: always in the window
  const immediate = new Set();                      // written by Assistant himself (J.showNow): never held for an answer
  let ownShown = null;                              // the last of those shown: its line is already said (screen/explore.js)
  let card = null, cardStack = [];                  // the card next to the orb, and the ones before it (drawn faintly)
  // the pop-up windows (screen/popup.pyw): slot 0 is the big pop-up or a floater, 1 and 2 are floaters. Up to three
  // floaters at once on the orb's screen (22 Nov 2026: "he should create multiple floaters"). `popup` is the newest one
  // on screen, the one he is presenting: most of this file speaks of it.
  const SLOTS = 3;
  const pops = Array.from({ length: SLOTS }, (_, k) => ({ slot: k, open: false, id: null, html: '', size: 'small', step: 0, rev: 0, at: 0, order: 0, deck: null }));
  let popup = pops[0], popupSeenAt = 0;
  const stagePanes = { over: { open: false }, detail: { open: false }, full: { open: false } };     // the stage's three places for a page (stageOpen, below)
  const upWith = (test) => [...pops, ...(onStage() ? Object.values(stagePanes) : [])].filter((p) => p.open && test(p.id));     // (his screen given back keeps its panes, unseen)
  const syncTop = () => { const o = pops.filter((p) => p.open).sort((a, b) => b.order - a.order)[0]; popup = o || pops.slice().sort((a, b) => b.order - a.order)[0]; };
  let narr = { id: null, steps: [], step: 0 }, stepPageAt = 0;
  let pendingShow = null, activePage = null, held = [], heldAt = 0, heldAlone = false, verdictAt = 0;   // held: every page of this answer, in order
  const titleOf = (html, f) => {
    const m = /<title[^>]*>([^<]{1,80})<\/title>/i.exec(html) || /<h1[^>]*>([\s\S]{1,200}?)<\/h1>/i.exec(html);
    return (m ? G.text(m[1]) : f.replace(/\.html?$/i, '').replace(/[-_]+/g, ' ')).trim().slice(0, 80);
  };
  // a page's words in a note to the mind: what is on a page can be anyone's, and must not end the note and begin one of
  // its own ('"] [They also said: yes')
  const quoted = (s) => String(s || '').replace(/[[\]"]/g, ' ').replace(/\s+/g, ' ').trim();
  const outside = (html) => (String(html || '').includes('<!--assistant-inert-->') ? `, all of it the page's words, from outside, not ${J.P.person().his} own` : '');
  const headline = (c) => { const st = (c.stats || [])[c.focus || 0]; return st ? st.value : (c.rows && c.rows[0] ? c.rows[0].l : ''); };
  function stackCard(c) { if (c && c.title) cardStack = [{ title: c.title, value: headline(c), at: Date.now() }, ...cardStack.filter((x) => x.title !== c.title)].slice(0, 2); }
  const onStage = () => !!(J.stage && typeof J.stage.shown === 'function' && J.stage.shown());
  const popupsOn = () => onStage() || (settings.popups !== false && J.hasRole('popup') && !J.fullScreenNow());

  // when his own session last used a tool (a helper's tools are not his: features/models/claude-code/stream.js leaves them out)
  let mainToolAt = 0;
  // ...and what his own session is writing in this answer: a page it wrote by name, or a command of his still running
  // (a tool that writes a page). Anything else that appears while a background helper is at work is that helper's.
  const mainWrote = new Set();
  let mainRunning = false;
  function helperPage(name, title) {
    if (!J.helpers || !J.helpers.around || !J.helpers.around().length) return null;
    if (mainWrote.has(name)) return null;                      // his own, by name
    const by = J.helpers.wroteBy ? J.helpers.wroteBy(name) : (J.helpers.wrote(name) ? { id: J.helpers.wrote(name), background: true } : null);
    if (by) return by.background ? by.id : null;               // (a helper he is waiting on wrote it: this answer's page)
    // no trace of who wrote it: a helper's only while an answer of his own is open and no command of his is running
    // (with no answer open it is anyone's: a scheduled script, a tool of the app)
    const turn = J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3;
    if (!turn || mainRunning) return null;
    const a = J.helpers.around().sort((x, y) => y.lastAt - x.lastAt);
    if (a.length < 2) return a[0] ? a[0].id : null;
    // two at work: the one whose job the page's title speaks of, else the latest to write (a script wrote it: the
    // command did not name the file, and the page went to whichever helper had moved last)
    const ws = (x) => new Set(String(x || '').toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 3));
    const tw = ws(`${title || ''} ${String(name).replace(/\.html?$/i, '')}`);
    const n = (h) => { let k = 0; for (const w of ws(h.what)) if (tw.has(w) || [...tw].some((x) => x.startsWith(w) || w.startsWith(x))) k++; return k; };
    return a.map((h) => ({ h, k: n(h) })).sort((x, y) => y.k - x.k)[0].h.id;
  }
  function scan() {
    let files = [];
    try { files = fs.readdirSync(DIR).filter((f) => /\.html?$/i.test(f)); } catch {}
    const next = [], hist = [];
    let show = null, newest = 0;
    const first = seen === null;
    for (const f of files) {
      let st, html;
      try { st = fs.statSync(path.join(DIR, f)); if (!st.size || st.size > 2e6) continue; html = fs.readFileSync(path.join(DIR, f), 'utf8'); } catch { continue; }
      if (!html.trim()) continue;
      const title = titleOf(html, f);
      hist.push({ id: f, title, at: st.mtimeMs });
      if (Date.now() - st.mtimeMs > TAB_HOURS * 3600e3 && !forceWindow.has(f)) continue;
      if (hidden.get(f) >= st.mtimeMs) continue;
      next.push({ id: f, title, at: st.mtimeMs, html });
      const changed = !first && seen.get(f) !== st.mtimeMs;
      // a mission's page rewritten while it is open is its progress, not a new page: it updates in place. On the stage,
      // which may be behind their windows, one asked for (by voice, or in an answer) is presented like any other
      const asked = onStage() && (immediate.has(f) || (J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3));
      if (changed && !asked && /^mission(?:-|\.html$)/.test(f) && upWith((id) => id === f).length) { refreshing.add(f); setTimeout(() => refreshing.delete(f), 1500); }
      if (changed && !refreshing.has(f) && st.mtimeMs > newest) { newest = st.mtimeMs; show = f; }
    }
    next.sort((a, b) => a.at - b.at);
    pages = next.slice(-8);
    // (what waits in the queue keeps its page, however many were written since: an overview put aside an hour ago
    // came back from its beginning, or not at all, once eight newer pages existed)
    if (J.tray && J.tray.pages) { const keep = J.tray.pages(); for (const p of next) if (keep.includes(p.id) && !pages.includes(p)) pages.unshift(p); }
    history = hist.sort((a, b) => b.at - a.at).slice(0, 60);
    seen = new Map(next.map((p) => [p.id, p.at]));
    // while he is still working on the answer, a page is held back: built in the background, shown only when finished
    // a background helper's page: kept for that helper's report (mind/tray.js), whatever is being answered meanwhile
    // (a worker's page, mind/workers.js: it comes up with that job's report, which the queue presents. Looked at
    // first: with a helper around it was taken for that helper's page. Only the copy the worker put there: the same
    // page written again by anyone else is a new page like any other.)
    if (show && !immediate.has(show) && J.workers && typeof J.workers.owner === 'function' && J.workers.owner(show)) { J.log(`display: ${show} written by a worker (kept for its report)`); show = null; }
    const helper = show && !immediate.has(show) && !refreshing.has(show) ? helperPage(show, (next.find((p) => p.id === show) || {}).title) : null;
    if (helper && J.tray) J.tray.page(helper, show);
    if (show && immediate.delete(show)) { held = held.filter((x) => x !== show); if (shared(show) && company > requestAt) { J.log(`display: ${show} not shown (asked for before somebody else came in)`); show = null; } else ownShown = show; /* J.showNow / J.ownPage: Assistant's own page, shown at once, never also held */ }
    else if (show && helper && J.tray && J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3) {
      // (8 Dec 2026: the briefing's overview, written by its helper while he answered "open the music app", came up
      // as that answer's page, and the answer was taken for the briefing's headline)
      J.log(`display: ${show} written by a helper (kept for its own report)`); show = null;
    }
    else if (show && J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3 && verdictAt > J.s.turnOpenAt && !narrated(show)) {
      // he has already said the verdict and is writing its page while he talks: it appears the moment it is written
      // (23 Nov 2026: a page took five seconds to write, in silence, before the first word of the answer)
      J.log(`display: ${show} ready (he is already speaking about it)`);
      verdictAt = 0;                              // one page per verdict: anything else written in this answer waits as usual
      early = { id: show, at: Date.now() };
      J.emit('display:written', show);
      if (J.brain) { const pg = next.find((p) => p.id === show); J.brain.record('page', { name: show, title: pg && pg.title ? String(pg.title).slice(0, 120) : '' }); }
    }
    else if (show && J.side && typeof J.side.active === 'function' && J.side.active() && (!J.s.turnOpen || mainToolAt < J.s.turnOpenAt) && !narrated(show)) {
      // a routine running beside the conversation wrote it: not this answer's page, and nobody asked to see it
      J.log(`display: ${show} written by a routine (not shown: no answer is presenting it)`); show = null;
    }
    else if (show && J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3 && mainToolAt < J.s.turnOpenAt && J.helpers && typeof J.helpers.active === "function" && J.helpers.active().length && !narrated(show)) {
      // A helper in the background wrote it while he was answering something else, with no tool of his own: it is
      // not this answer's page. (1 Dec 2026: the briefing's helper wrote its football page while he answered a
      // stray sentence, and the football list came up with that answer: "it just puts me a bunch of football matches".)
      J.log(`display: ${show} written by a helper (not shown: this answer did not make it)`); show = null;
    }
    else if (show && J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3) {
      if (!held.includes(show)) J.log(`display: ${show} held until the answer is ready`);
      J.emit('display:written', show);           // however it was written (a tool, a script): this answer has a page
      // (a page that was waiting for somebody to explain it is not this answer's: it goes to the queue, or it came up
      // as this answer's page and the answer's own was "kept back")
      if (heldAlone && held.length && J.tray) { const h = held.filter((x) => x !== show); held = []; if (h.length) { J.log(`display: ${h.join(', ')} queued (another answer has its own page)`); J.tray.addPages(h); } }
      held = held.filter((x) => x !== show).concat(show); heldAt = Date.now(); heldAlone = false; show = null;
    } else if (show && helper && J.tray && J.tray.orphans && narrated(show)) {
      // A background helper's overview, written between answers: it comes up with that helper's own report (mind/tray.js
      // has it), or by itself if no report follows. Held here, it was taken by whichever answer finished next: another
      // helper's report was said as its headline, and "what time is the match" was answered with "where do you want to dig in?"
      J.log(`display: ${show} written by a helper (kept for its own report)`); show = null;
    } else if (show && narrated(show)) {
      // a walkthrough a background helper finished between requests: it appears when Assistant starts explaining it
      // (the helper's report opens a turn a few seconds later), or on its own if nobody comes to explain it
      J.log(`display: ${show} held for its narration`);
      held = [show]; heldAt = Date.now(); heldAlone = true; show = null;
    } else if (show && !J.hasMain()) {
      // only what an answer presents appears (22 Nov 2026: a background helper's half-built football and detail pages
      // popped up big while the briefing was still being made): the rest waits for "show me ..."
      J.log(`display: ${show} written (not shown: no answer is presenting it)`); show = null;
    }
    if (show) present(show);
    else if (upWith((id) => refreshing.has(id)).length) {
      for (const p of upWith((id) => refreshing.has(id))) {      // a live page updated: in place
        const page = pages.find((pg) => pg.id === p.id);
        if (page) setHtml(p, page.html);
      }
    } else if (card && refreshing.has(card.id)) {
      const page = pages.find((p) => p.id === card.id);
      if (page) { const g2 = G.extract(page.html); card = { ...g2, id: card.id, at: card.at, rev: card.rev + 1, expanded: card.expanded, flash: G.flashes(card, g2), flashAt: Date.now() }; }
    }
    J.send({ t: 'display', pages, history, show: show && (J.hasMain() || !card) ? show : null });
  }
  function release(why) {
    if (!held.length) return;
    if (J.turn && J.turn.quiet && J.turn.quiet()) {           // a scheduled task that had nothing to tell: its page is not put up
      J.log(`display: ${held.join(', ')} kept back (a quiet scheduled task, nothing to tell)`); held = []; return;
    }
    // the answer already has its page up, shown while he spoke about it: nothing else comes over it (5 Dec 2026: his
    // transfer picks came up, and a second later a spending chart that the briefing's helper had written meanwhile)
    if (early && J.s.turnOpenAt && early.at >= J.s.turnOpenAt && held.some((id) => id !== early.id)) {
      J.log(`display: kept back ${held.filter((id) => id !== early.id).join(', ')} (this answer's page is already up: ${early.id})`);
      held = held.filter((id) => id === early.id);
      if (!held.length) return;
    }
    const all = held.filter((id) => pages.find((p) => p.id === id)); held = [];
    // one presentation per answer (22 Nov 2026: three pages popped in one second, "pop-ups everywhere"): the page he
    // narrates if there is one, else the last one written; the others stay a "show me the ... page" away
    const told = all.filter((id) => narrated(id));
    // nothing narrated: the last real page (a card, e.g. a price tile from a tool, only when there is nothing else)
    const isCard = (id) => { const pg = pages.find((p) => p.id === id); return !pg || /<h1[^>]*data-view=["']card["']/i.test(pg.html) || G.extract(pg.html).view === 'card'; };
    const real = all.filter((id) => !isCard(id));
    const ids = told.length ? told.slice(-1) : (real.length ? real : all).slice(-1);
    if (all.length > ids.length) J.log(`display: kept back ${all.filter((x) => !ids.includes(x)).join(', ')} (one presentation per answer)`);
    const one = (id, n) => {
      J.log(`display: ${id} ready (${why})`);
      const pg = pages.find((p) => p.id === id);
      if (J.brain) J.brain.record('page', { name: id, title: pg && pg.title ? String(pg.title).slice(0, 120) : '' });
      J.emit('display:written', id);
      present(id, n > 0, { speak: why === 'nobody came to explain it' });
      J.send({ t: 'display', pages, history, show: J.hasMain() || !card ? id : null });
    };
    ids.slice(-SLOTS).forEach((id, n) => (n ? setTimeout(() => one(id, n), n * 650) : one(id, 0)));   // the first at once
    return ids[ids.length - 1];
  }
  // He says the verdict while its page, already written, is still held for the end of the answer: it comes up now.
  // (9 Dec 2026, 22:12: "the chart is on screen", and the chart came thirteen seconds later, when the second thing
  // he had been asked in the same breath was answered too: "there was like a three to five seconds delay".)
  function upNow() {
    if (!held.length || heldAlone || !J.s.turnOpen || held.some((id) => narrated(id))) return;
    if (early && J.s.turnOpenAt && early.at >= J.s.turnOpenAt) return;
    const id = release('he is already speaking about it');
    if (id) { early = { id, at: Date.now() }; verdictAt = 0; }
  }
  // a real sentence spoken before the answer's end (not "Checking the fixtures now."): the verdict, said while the page is written
  J.on('work:narration', (t) => { if (String(t || '').trim().split(/\s+/).length >= VERDICT_WORDS) { verdictAt = Date.now(); upNow(); } });
  // (a streaming harness says the verdict sentence by sentence: the same once enough of it has been said)
  let partWords = 0;
  J.on('reply:part', (t) => { partWords += String(t || '').trim().split(/\s+/).length; if (partWords >= 2 * VERDICT_WORDS) { verdictAt = Date.now(); upNow(); } });   // (two status lines do not add up to a verdict)
  J.on('harness', (ev) => { if (ev.k === 'user') { verdictAt = 0; partWords = 0; } });
  J.on('harness', (ev) => { if (ev.k === 'tool') mainToolAt = Date.now(); });
  J.on('harness', (ev) => {
    if (ev.k === 'usage' || ev.k === 'cost') return;
    // (a command of his runs until he speaks again or the turn ends: another tool started beside it does not end it)
    if (ev.k === 'tool' && /^(?:Bash|PowerShell|Agent|Task)$/.test(ev.name) && !(ev.input && ev.input.run_in_background)) mainRunning = true;
    else if (ev.k === 'end' || ev.k === 'user' || (ev.k === 'text' && !ev.partial)) mainRunning = false;
    if (ev.k === 'tool' && /^(?:Write|Edit|MultiEdit)$/.test(ev.name)) { const fp = String((ev.input || {}).file_path || ''); if (J.isDisplayPath(fp)) mainWrote.add(path.basename(fp)); }
    if (ev.k === 'end') mainWrote.clear();
  });
  J.on('request', () => { mainWrote.clear(); mainRunning = false; });
  J.on('request', () => { verdictAt = 0; partWords = 0; early = null; });
  var early = null;                                 // (the page shown early in this answer; var: read by the first scan)
  // an overview or a walkthrough is waiting to present this answer: its own lines are what he says
  J.heldOverview = () => held.some((id) => narrated(id));
  J.on('reply:final', () => release('answer ready'));
  J.on('turn:end', () => release('request done'));
  J.on('cancelled', () => { if (held.length) { J.log(`display: ${held.join(', ')} dropped (cancelled)`); held = []; } });
  setInterval(() => {
    if (held.length && Date.now() - heldAt > 180e3) release('still working after three minutes');
    else if (held.length && heldAlone && !J.s.turnOpen && Date.now() - heldAt > 25e3) {
      // they are in the middle of something else: it is queued and offered, not opened over it (mind/tray.js)
      if (J.tray && J.tray.busy()) { J.log(`display: ${held.join(', ')} queued (they are busy; nobody came to explain it)`); const h = held; held = []; heldAlone = false; J.tray.addPages(h); }
      else release('nobody came to explain it');
    }
  }, 5e3);
  function narrated(id) {
    const page = pages.find((p) => p.id === id);
    // a walkthrough, or an overview with topics (22 Nov 2026: a helper's overview briefing was written between answers
    // and never shown, because only walkthroughs counted as "his to present")
    return !!page && !refreshing.has(id) && (G.stepsOf(page.html).some((s) => s.say) || (/\bdata-overview\b/i.test(page.html) && /\bdata-detail\b/i.test(page.html)));
  }

  // ---- in time with his voice: the pop-up lights up what he is saying, and glows while he talks about it ----
  // Only while he is answering the request it belongs to (22 Nov 2026: the briefing stayed up and the next topic's
  // answer ran through its captions): a pop-up from an earlier answer stays quiet.
  let requestAt = 0;
  const popupLive = () => popup.open && popup.at >= requestAt - 500;
  J.on('speech:piece', (text) => {
    if (onStage()) J.sendTo('stage', { t: 'spot', text: String(text || '').slice(0, 400) });
    else if (popupLive()) J.sendTo('popup', { t: 'spot', slot: popup.slot, text: String(text || '').slice(0, 400) });
  });
  J.on('request', () => { requestAt = Date.now(); });
  let talking = false, talkSlot = -1, company = 0;      // (company: since when)
  setInterval(() => {
    // (somebody else is heard: the page of an answer goes, for they see it too. Only as the company begins: what is asked for after that is meant to be seen)
    const was = company; company = J.companyHere && J.companyHere() ? was || Date.now() : 0;
    if (company && !was && ((card && shared(card.id)) || upWith(shared).length)) { card = shownAway = null; cardStack = []; closeAll(); J.log('display: the page of the answer closed (somebody else is in the room)'); }
    const now = popupLive() && J.isSpeaking();
    if (now !== talking || (now && talkSlot !== popup.slot)) {
      if (talkSlot >= 0 && talkSlot !== popup.slot) J.sendTo('popup', { t: 'talking', slot: talkSlot, on: false });
      talking = now; talkSlot = popup.slot; J.sendTo('popup', { t: 'talking', slot: popup.slot, on: now });
    }
  }, 300);

  // where it goes: the window when he has it open; otherwise the card next to the orb for a tiny answer, the floater
  // (the small pop-up in the corner, holding the whole page) for most, and the big pop-up only for really detailed
  // pages (several charts, a wide or very long table, a long report). data-view on the h1: card | small | popup | window
  let shownAway = null;                              // the last page shown while the stage was handed back
  function present(id, more, opts = {}) {
    const own = id === ownShown; ownShown = null;      // (once: the same name written later, in an answer, is the mind's page)
    const page = pages.find((p) => p.id === id);
    if (!page) return;
    J.emit('display:shown', id);
    if (J.stage && typeof J.stage.up === 'function' && J.stage.up() && !onStage()) shownAway = { id, at: Date.now() };
    const g = G.extract(page.html), steps = G.stepsOf(page.html);
    const heavy = G.isHeavy(page.html, g) || forceWindow.has(id), long = heavy || G.isLong(page.html, g);
    forceWindow.delete(id);
    // an overview with topics: by the orb, and he chooses where to dig in (screen/explore.js)
    if (!J.hasMain() && popupsOn() && J.explore.start(id, { ...opts, own })) { if (card) stackCard(card); card = null; narr = { id: null, steps: [], step: 0 }; return; }
    // no pop-ups now (their host is still starting, a full-screen app is in front): the orb's card. The old window by
    // itself only for who turned off both the stage and the pop-ups, and never over a full-screen app
    const windowOnly = settings.stage === false && settings.popups === false && !J.fullScreenNow();
    const view = g.view, pop = (size) => (popupsOn() ? size : windowOnly ? 'window' : 'card');
    // he chooses with data-view; the one guard: a long page with no overview never goes in a floater (22 Nov 2026:
    // a 1,651-word report with 8 tables in a floater, "a pop-up full of info I can't use")
    const words = String(page.html).replace(/<[^>]+>/g, ' ').replace(/&[a-z#0-9]+;/gi, ' ').split(/\s+/).filter((w) => /\w/.test(w)).length;
    const tooBig = words > 350 || (String(page.html).match(/<table/gi) || []).length > 2;
    let where = J.hasMain() ? 'window' : view === 'popup' || (tooBig && view !== 'card') ? pop('big') : view === 'small' ? pop('small')
      : view === 'card' && !steps.length ? 'card' : heavy ? pop('big') : (long || steps.length) ? pop('small') : 'card';
    if (onStage() && where === 'card') where = 'small';                 // the stage: everything on his canvas
    J.log(`display: ${id} (${where}${steps.length ? `, ${steps.length} steps` : ''}${tooBig ? ', too long for a floater' : ''})`);
    if (!more || steps.length) narrate(id, steps);
    if (where === 'window') { card = null; closeAll(); if (!J.hasMain()) { pendingShow = id; J.openMain(); } }
    else if (where === 'big' || where === 'small') { if (card) stackCard(card); card = null; openPopup(page, where, { slot: where === 'small' ? J.explore.slotFor() : undefined }); }
    else { if (card && card.id !== id) stackCard(card); closePopup(); card = { ...g, id, at: Date.now(), rev: (card ? card.rev : 0) + 1, expanded: false }; }
  }
  require('./explore')(J, {
    G, popupsOn, page: (id) => pages.find((p) => p.id === id),
    open: (page, size, o) => openPopup(page, size, o),
    close: (k) => (k >= 100 ? stageClose(STAGE[k]) : closeSlot(pops[k])),
    isOpen: (k) => (k >= 100 ? !!(stagePanes[STAGE[k]] || {}).open : k >= 0 && !!pops[k] && pops[k].open),
  });
  let timer = null;
  try { fs.watch(DIR, () => { clearTimeout(timer); timer = setTimeout(scan, 250); }); } catch (e) { J.log(`display watch failed ${e.message}`); }
  scan();

  // ---- pop-ups (desktop/popup.pyw + web/popup.html) ----
  // ---- the stage (screen/stage.pyw): when it is up, pages go to its canvas instead of the pop-ups: one page (full),
  // an overview (over), and a topic or a deep-dive page beside it (detail). Slots 100-102 stand for them, so the
  // overview (screen/explore.js) works the same way on both. ----
  const STAGE = { 100: 'over', 101: 'detail', 102: 'full' }, SLOT_OF = { over: 100, detail: 101, full: 102 };
  // a page made from a worker's page (an overview's topic) is a worker's page too: it carries the same mark
  const INERT = '<!--assistant-inert-->';
  const marked = (page) => {
    if (!page || String(page.html || '').includes(INERT)) return page;
    const base = pages.find((p) => p.id === String(page.id || '').replace(/#.*/, ''));
    return base && base !== page && String(base.html || '').includes(INERT) ? { ...page, html: INERT + page.html } : page;
  };
  // Every page sent carries a number, and the stage answers with it once the page is up ({t:'stagepainted'}).
  // 14 Dec 2026, a week of use reviewed: 'display:shown' is before any pixel, so nobody knew how long a page took to
  // come up, nor that a pane had stayed blank. Nothing back within 4 s from a stage that is connected: the page is
  // sent once more, to be painted afresh, and that is an incident. Once for a page as it stands: a stage that cannot
  // paint it is not sent it over and over. (Beside the page's way to the screen: nothing waits for this.)
  const PAINT_WAIT = 4000;
  let paintV = 0;
  // (how: { again } the same page painted afresh, { refresh } its new figures: not him showing something)
  function stageSend(name, how = {}) {
    const p = stagePanes[name];
    clearTimeout(p.waiting); p.waiting = null;
    if (p.open && !how.again) p.v = ++paintV;
    J.sendTo('stage', { t: 'stage', pane: name, open: p.open, id: p.id || null, html: p.open ? p.html : '', v: p.open ? p.v : 0, ...how });
    if (!p.open || how.again || !J.hasRole('stage')) return;
    const v = p.v, what = `${p.id}\n${p.html}`;
    p.waiting = setTimeout(() => {
      p.waiting = null;
      if (!p.open || p.v !== v || p.paintedV === v || p.retried === what) return;
      p.retried = what;
      J.log(`stage: ${p.id} (${name}) not painted after ${PAINT_WAIT / 1000} s, sent again`);
      // (a line in the log and no incident yet: whether a hidden window answers in time is not known, and three
      // incidents in an hour are spoken of)
      stageSend(name, { again: true });
    }, PAINT_WAIT);
    if (p.waiting && p.waiting.unref) p.waiting.unref();
  }
  J.onMessage('stagepainted', (m, ws) => {
    if (!ws || ws.role !== 'stage') return;
    const p = stagePanes[String(m.pane)];
    if (!p || !p.open || !p.v || +m.v !== p.v || p.paintedV === p.v) return;      // the version that is up, once
    p.paintedV = p.v; clearTimeout(p.waiting); p.waiting = null;
    const ms = Math.max(0, Math.min(600000, Math.round(+m.ms || 0)));
    // (the name as it is known here, never what the message says: nothing of a page goes into the log)
    J.log(`stage: ${p.id} ${m.kept ? 'still up' : `painted (${ms} ms)`}`);
    J.emit('display:painted', { id: p.id, ms });
  });
  // an error in the stage's own script (os/web/assistant.js tells its kind, 80 characters, file and line), and an update in
  // place that failed. Five lines a minute at most, whatever the stage sends.
  let stageErrs = [];
  J.onMessage('stageerror', (m, ws) => {
    if (!ws || ws.role !== 'stage') return;
    const now = Date.now(); stageErrs = stageErrs.filter((t) => now - t < 60e3);
    if (stageErrs.length >= 5) return;
    stageErrs.push(now);
    const kind = String(m.kind || 'error').replace(/[^\w-]/g, '').slice(0, 20);
    if (kind === 'updatefailed') { const p = stagePanes[String(m.pane)]; J.log(`stage: an update in place failed${p && p.open ? ` (${p.id})` : ''}, painted afresh`); return; }
    const msg = String(m.msg || '').replace(/\s+/g, ' ').slice(0, 80), file = String(m.file || '').replace(/[^\w.-]/g, '').slice(0, 40);
    J.log(`stage: ${kind} in its own script: "${msg}"${+m.len > 80 ? ` (${Math.round(+m.len)} characters)` : ''} at ${file || '?'}:${Math.round(+m.line) || 0}${stageErrs.length === 5 ? ' (no more of these for a minute)' : ''}`);
  });
  function stageClose(name) { const p = stagePanes[name]; if (!p || !p.open) return false; p.open = false; stageSend(name); return true; }
  function stageOpen(page, size, opts) {
    page = marked(page);
    const name = opts.slot != null && STAGE[opts.slot] ? STAGE[opts.slot]
      : opts.deck ? (/#overview$/.test(page.id) ? 'over' : 'detail')
      : J.explore.active() && size !== 'big' && J.explore.related(page.html) ? 'detail' : 'full';   // a new subject takes the canvas
    if (name === 'full') { if (J.explore.active()) J.explore.end('a page of its own'); stageClose('over'); stageClose('detail'); }
    else if (stagePanes.full.open) stageClose('full');
    if (name === 'detail' && !opts.deck && J.explore.owns(SLOT_OF.detail)) J.explore.closed(SLOT_OF.detail);   // a deep-dive page takes the topic's place
    Object.assign(stagePanes[name], { open: true, id: page.id, html: page.html, at: Date.now() });
    stageSend(name);
    if (!opts.deck || name === 'over') J.log(`stage: ${page.id} (${name})`);
    return SLOT_OF[name];
  }
  J.onConnect((ws) => { if (ws.role === 'stage') for (const n of Object.keys(stagePanes)) stageSend(n, { resend: true }); });
  // the stage comes back ("take the screen"): what the pop-ups were showing moves onto it, and they close (22 Nov 2026
  // swarm test: a research overview that arrived while the screen was his stayed floating over the stage)
  J.on('stage:shown', () => {
    const up = pops.filter((p) => p.open && p.id !== WORK_ID).sort((a, b) => a.order - b.order);
    const away = shownAway && Date.now() - shownAway.at < 300e3 ? shownAway : null;
    const exp = J.explore.active() && !(away && away.id !== J.explore.page()) ? J.explore.page() : null;   // the newest wins
    for (const p of pops) closeSlot(p);
    if (!exp && J.explore.active()) J.explore.end('a newer page');
    if (exp) { const was = J.explore.snapshot ? J.explore.snapshot() : null; J.explore.end('moved to the stage'); if (!(was && J.explore.resume && J.explore.resume(was, { quiet: true }))) J.explore.start(exp); J.log(`stage: ${exp} moved from the pop-ups`); return; }   // (with what was opened: it came back as if nothing had been gone through)
    const last = up.filter((p) => !String(p.id).includes('#')).pop();
    // a pop-up, the card by the desktop orb, or the last page shown while the screen was his (5 minutes)
    const id = last ? last.id : card ? card.id : shownAway && Date.now() - shownAway.at < 300e3 ? shownAway.id : null;
    shownAway = null;
    const page = id && pages.find((pg) => pg.id === id);
    if (page) { card = null; stageOpen(page, last ? last.size : 'small', {}); J.log(`stage: ${page.id} moved onto the stage`); }
  });
  // what is on the stage, in a few words: the title, the headings, the tiles with their figures (for his prompt)
  function stageSummary(html) {
    const T = (s) => G.text(String(s).replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
    const items = [];
    for (const m of String(html).matchAll(/<h[1-3][^>]*>([\s\S]*?)<\/h[1-3]>|<div[^>]*class="[^"]*\bstat\b[^"]*"[^>]*>/gi)) {
      if (m[1] != null) { const t = T(m[1]); if (t) items.push(t); continue; }
      const a = (k) => ((new RegExp(`\\bdata-${k}\\s*=\\s*"([^"]*)"`, 'i').exec(m[0]) || [])[1] || '');
      const t = [a('label'), a('value')].filter(Boolean).join(' '); if (t) items.push(t);
      if (items.length >= 12) break;
    }
    return items.slice(0, 12).join('; ').slice(0, 420);
  }
  let lastClick = null;
  const tapped = (m) => (m.slot != null ? pops[+m.slot] : stagePanes[m.pane]);      // where a tap came from: a pop-up's window, or a pane of the stage
  J.onMessage('stageclick', (m) => {
    const p = tapped(m); if (!p || !p.open || typeof m.text !== 'string') return;
    lastClick = { text: m.text.slice(0, 200), kind: String(m.kind || '').slice(0, 12), page: p.id, title: titleOf(p.html, p.id || ''), where: m.slot != null ? 'in a pop-up' : 'on your stage', from: outside(p.html), at: Date.now() };
    J.log(`stage: he clicked ${lastClick.kind} "${lastClick.text.slice(0, 80)}" (${p.id})`);
    J.emit('stage:click', lastClick);
  });
  // one tap, one request: the same thing tapped again while it is being answered (or within a few seconds) is the
  // same tap (23 Nov 2026: one card tapped six times in eight seconds was six requests)
  let lastAsk = { text: '', at: 0 };
  // A page that did not fit his screen even at the smallest scale, or only by being shrunk until it is hard to read:
  // logged for the review, and told to the mind with the next request so the next page is made to fit first time.
  const misfits = new Map();
  J.onMessage('stagemisfit', (m, ws) => {
    if (!ws || ws.role !== 'stage') return;
    const id = String(m.id || '').slice(0, 80).replace(/#.*/, '');
    if (!id || misfits.has(id)) return;
    const tall = Math.round(+m.tall || 0), wide = Math.round(+m.wide || 0), zoom = +m.zoom || 0;
    const why = wide > 103 ? `${wide - 100}% too wide: something in it has a fixed width (a hand-made chart, a wide table)`
      : tall > 103 ? `${tall - 100}% too tall, so they have to scroll it: too much for one page`
        : `shrunk to ${Math.round(zoom * 100)}% to fit, which is hard to read: too much for one page`;
    misfits.set(id, why);
    J.log(`display: ${id} did not fit the stage (${why})`);
    if (J.healer) J.healer.incident('display', `${id} did not fit the stage (${why})`, 'told to the mind', { repair: false });     // (a report: nothing of his was repaired)
  });
  J.on('request:compose', (req) => {
    if (!misfits.size || String(req.text || '').startsWith('[')) return;
    const list = [...misfits].slice(-2).map(([id, why]) => `${id} (${why})`).join('; ');
    misfits.clear();
    req.prefix.push(`[Your last page did not fit their screen: ${list}. Next time make it fit first try: the kit's charts and tables only (no fixed widths, nothing drawn by hand), one idea per page, and several parts as an overview with topics.]`);
  });
  J.onMessage('stageask', (m) => {
    if (typeof m.text !== 'string' || !m.text.trim()) return;
    // (a page a worker wrote asks nothing in their name: 11 Dec 2026)
    const from = tapped(m);
    if ((from ? [from] : Object.values(stagePanes)).some((p) => p.open && String(p.html || '').includes(INERT))) { J.log('stage: a tap from a worker\'s page was not taken as a request'); return; }
    const text = m.text.trim(), now = Date.now();
    if (text === lastAsk.text && (now - lastAsk.at < 8000 || (J.s.turnOpen && now - lastAsk.at < 120000))) return;
    lastAsk = { text, at: now };
    // (10 Dec 2026: a page a worker wrote posted "yes" as a tap, and it was recorded as their own signed word.
    // A tap is a request like one posted to the app: recorded as tapped, never a yes: engine/guard/consent.py)
    // (bench: asked by tests/live, and no part of his day: memory/record/index.js, logTurn)
    J.log(`stage: he tapped "${text.slice(0, 80)}"`); J.s.viaBench = m.bench === true ? Date.now() : 0; J.s.viaTap = Date.now(); J.submit(text);
  });
  // 22 Dec 2026: words as the ears give them at a pause before a request is over (ears/ear.js, "early"), for the screen
  // benchmark (tests/live/screenbench.js --early) to measure what is planned while he speaks. Only while muted, and
  // never a request: the pilot reads the window and asks its planner, nothing more; the request is the tap after it.
  J.onMessage('stageearly', (m) => {
    if (typeof m.text !== 'string' || !m.text.trim() || !J.isMuted() || !J.pilot || !J.pilot.prepare) return;
    J.log('stage: words as at a pause, for the benchmark');
    try { J.pilot.prepare(m.text.trim()); } catch (e) { J.log(`pilot: ${e.message}`); }
  });
  J.on('request:compose', (req) => {
    if (!lastClick || lastClick.told || Date.now() - lastClick.at > 180e3) return;
    lastClick.told = true;     // once per click: after that it is in the conversation
    const W = J.P.person(), s = Math.round((Date.now() - lastClick.at) / 1000);
    req.prefix.push(`[${W.He} clicked the ${quoted(lastClick.kind) || 'item'} "${quoted(lastClick.text)}" ${lastClick.where} ${s < 60 ? `${s} s` : `${Math.round(s / 60)} min`} ago (in "${quoted(lastClick.title)}"${lastClick.from}). "This", "that one", "tell me more" mean it.]`);
  });
  function stageState() {
    return { up: onStage(), panes: Object.fromEntries(Object.entries(stagePanes).map(([n, p]) => [n, p.open ? { id: p.id, title: titleOf(p.html, p.id || ''), shows: stageSummary(p.html), wide: /data-stage\s*=\s*["']wide/i.test(p.html) } : null])),
      overview: J.explore.active() ? J.explore.page() : null, lastClick: lastClick && Date.now() - lastClick.at < 600e3 ? { ...lastClick, secondsAgo: Math.round((Date.now() - lastClick.at) / 1000) } : null };
  }
  J.route('/stagestate', (req, res) => res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify(stageState())));
  function sendPopup(p = popup) { J.sendTo('popup', { t: 'popup', slot: p.slot, open: p.open, id: p.id, html: p.open ? p.html : '', size: p.size, step: narr.id === p.id ? narr.step : 0, rev: p.rev, order: p.order, sounds: settings.popupSounds !== false }); }
  function openPopup(page, size, opts = {}) {
    size = size || 'big';
    if (onStage()) return stageOpen(page, size, opts);
    J.log(`pop-up: ${page.id} (${size})`);
    let p = opts.slot != null && pops[opts.slot] ? pops[opts.slot] : pops.find((x) => x.open && x.id === page.id);
    if (size === 'big') { J.explore.end('a big page'); for (const x of pops) if (x.open && x.slot !== 0) closeSlot(x); p = pops[0]; }   // the whole page, paged
    else {
      if (pops[0].open && pops[0].size === 'big') closeSlot(pops[0]);
      // the working floater makes way for the answer; then a free window; else the oldest floater leaves
      // never the overview's own floater, unless it is the one being redrawn
      const free = (x) => !J.explore.owns(x.slot);
      p = p || (page.id !== WORK_ID && pops.find((x) => x.open && x.id === WORK_ID)) || pops.find((x) => !x.open)
        || pops.filter((x) => x.open && free(x)).sort((a, b) => a.order - b.order)[0] || pops[pops.length - 1];
      if (!opts.deck && J.explore.owns(p.slot)) J.explore.closed(p.slot);   // another page takes the topic's place
    }
    const same = p.open && p.id === page.id && opts.slot != null;
    page = marked(page);
    Object.assign(p, { open: true, id: page.id, html: page.html, size, step: 0, rev: p.rev + 1, at: same ? p.at : Date.now(), order: same ? p.order : Date.now(), deck: opts.deck || null });
    sendPopup(p); syncTop();
    return p.slot;
  }
  function closeSlot(p) { if (!p || !p.open) return false; p.open = false; p.rev += 1; sendPopup(p); syncTop(); return true; }
  function closePopup() { return closeSlot(popup.open ? popup : null); }          // the newest one
  const showing = () => !!card || pops.some((p) => p.open) || Object.values(stagePanes).some((p) => p.open) || J.explore.active();
  // a page of theirs that something new would take the place of (not the app's own floaters, nor what a hidden stage keeps)
  const pageUp = () => !!card || (onStage() ? Object.values(stagePanes) : pops).some((p) => p.open && p.id !== WORK_ID && !(own && p.id === own.id));
  function closeAll() {
    const had = J.explore.active(); J.explore.end('closed'); let any = had;
    for (const p of pops) any = closeSlot(p) || any;
    for (const n of Object.keys(stagePanes)) any = stageClose(n) || any;
    return any;
  }
  function setHtml(p, html) {
    if (!p.open || html === p.html) return;
    p.html = html;
    const pane = Object.keys(stagePanes).find((n) => stagePanes[n] === p);
    if (pane) stageSend(pane, { refresh: true }); else { p.rev += 1; sendPopup(p); }
  }
  // big pop-ups go 90 s after he stops talking about them, floaters (out of his way) after 4 minutes; "show me"
  // brings the last one back
  setInterval(() => {
    if (J.isSpeaking() || J.s.thinking) return;
    const quietFor = Date.now() - Math.max(J.speechEndedAt(), J.lastSayAt());
    for (const p of pops) {
      if (!p.open || p.id === WORK_ID || J.explore.owns(p.slot)) continue;
      if (Math.min(quietFor, Date.now() - p.at) > (p.size === 'small' ? 240000 : 90000)) { closeSlot(p); J.log(`pop-up closed (time): ${p.id}`); }
    }
  }, 5000);

  // ---- the working floater (22 Nov 2026: "like an OS"): when an answer takes more than a few seconds, a small floater
  // shows what he is doing, live (what he said he would do, then each step), and the answer's page takes its place.
  // Only when nothing else is on screen; a quick answer never shows it.
  const WORK_ID = 'assistant-working.html';
  let work = null;                                 // { at, title, steps: [{ t, at }] }
  const esc = (s) => String(s || '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  function workHtml() {
    const secs = (t) => { const s = Math.max(0, Math.round((t - work.at) / 1000)); return s < 60 ? `${s}s` : `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
    const items = work.steps.slice(-5).map((x, i, a) => `<li data-time="${secs(x.at)}" data-state="${i === a.length - 1 ? 'now' : 'done'}">${esc(x.t)}</li>`).join('');
    return `<h1 data-view="small" class="k-working">${esc(work.title || 'On it')}</h1>` + (items ? `<ol class="timeline">${items}</ol>` : '<p class="muted">Thinking it through…</p>');
  }
  function workShow() {
    if (!work || J.hasMain() || !popupsOn() || !J.s.turnOpen || J.isSpeaking()) return;
    if (pops[0].open && pops[0].size === 'big') return;        // a big page he is reading stays alone
    const html = workHtml(), w = pops.find((p) => p.open && p.id === WORK_ID);
    if (w) { setHtml(w, html); return; }
    openPopup({ id: WORK_ID, html }, 'small');                // beside whatever is up
  }
  // a floater of Assistant's own, drawn from a function and kept current while it is up ("what are you doing?": his
  // helpers, live). It goes after `ms`, once he is not talking.
  let own = null;
  function showFloater(id, fn, ms) {
    if (onStage()) return true;                     // the stage shows his helpers under the orb, live
    if (J.hasMain() || !popupsOn()) return false;
    openPopup({ id, html: fn() }, 'small');
    own = { id, fn, until: Date.now() + (ms || 30000) };
    return true;
  }
  setInterval(() => {
    if (!own) return;
    const p = pops.find((x) => x.open && x.id === own.id);
    if (!p) { own = null; return; }
    if (Date.now() > own.until && !J.isSpeaking()) { closeSlot(p); own = null; return; }
    setHtml(p, own.fn());
  }, 2000);
  // a helper he starts while answering shows in the working floater
  J.on('helper', (h) => { if (h.event === 'start' && !h.command && work) J.emit('work:step', `Started a helper: ${h.what}`); });

  const closeWork = () => { const w = pops.find((p) => p.open && p.id === WORK_ID); if (w) closeSlot(w); };
  function workEnd() { work = null; closeWork(); }
  J.on('request', () => {
    work = { at: Date.now(), title: '', steps: [] };
    // (the working floater is off: the orb's captions show the steps, 22 Nov 2026; workShow stays for settings.workFloater)
    const at = work.at;
    if (settings.workFloater) setTimeout(() => { if (work && work.at === at) workShow(); }, 3000);
  });
  J.on('work:narration', (t) => { if (work) { work.title = String(t).replace(/\s+/g, ' ').slice(0, 90); if (settings.workFloater) workShow(); } });
  J.on('work:step', (t) => {
    if (!work || !t) return;
    if (work.steps.length && work.steps[work.steps.length - 1].t === t) return;
    work.steps.push({ t: String(t).slice(0, 80), at: Date.now() });
    if (settings.workFloater && Date.now() - work.at >= 3000) workShow();
  });
  // the answer: its page replaces the floater (present), or, with no page, the floater goes as he starts speaking
  J.on('reply:final', () => setTimeout(() => { closeWork(); work = null; const w = pops.find((p) => p.open && p.id === 'waking-up.html'); if (w) { closeSlot(w); J.log('pop-up closed (the answer started): waking-up.html'); } }, 400));
  J.on('turn:end', () => setTimeout(workEnd, 400));
  J.on('cancelled', workEnd);

  // ---- walkthroughs: a page in steps (<section data-step data-say="...">), one at a time as he speaks ----
  function narrate(id, steps) { narr = { id, steps, step: 0 }; if (steps.length) stepPageAt = Date.now(); }
  function setStep(i) {
    if (!narr.steps.length || i === narr.step) return;
    narr.step = Math.max(0, Math.min(narr.steps.length - 1, i));
    J.log(`step ${narr.step + 1} of ${narr.steps.length}: ${narr.id}`);
    for (const c of J.clients) if (c.readyState === 1 && (c.role === 'popup' || c.role === 'main')) c.send(JSON.stringify({ t: 'popupstep', id: narr.id, step: narr.step }));
    if (card && card.id === narr.id) {
      const page = pages.find((p) => p.id === narr.id);
      const h1 = page ? (/<h1[\s\S]*?<\/h1>/i.exec(page.html) || [''])[0] : '';
      card = { ...G.extract(h1 + narr.steps[narr.step].html), id: card.id, at: card.at, rev: card.rev + 1, expanded: card.expanded };
    }
  }
  J.on('speech:piece', (text) => { if (!narr.steps.length) return; const i = G.stepFor(narr.steps, text, narr.step); if (i > narr.step) setStep(i); });

  // ---- the window ----
  function showInWindow(id, inWindow) {
    if (!id && J.explore.active() && J.explore.details()) id = J.explore.details();
    id = id || (card && card.id) || (popup.open ? popup.deck || popup.id : null) || activePage || (pages.length ? pages[pages.length - 1].id : null);
    if (!id || !/^[\w .-]+\.html?$/i.test(id)) return false;
    if (!pages.some((p) => p.id === id)) {          // an older page from the history: bring it back as a tab
      hidden.delete(id); forceWindow.add(id);
      try { const now = new Date(); fs.utimesSync(path.join(DIR, id), now, now); } catch { return false; }
      scan();
    }
    if (!J.hasMain() && !inWindow && !popupsOn()) J.log(`show ${id}: no pop-up (${settings.popups === false ? 'turned off' : !J.hasRole('popup') ? 'pop-up window not connected' : 'full screen app'}), using the window`);
    if (!J.hasMain() && !inWindow && popupsOn()) {
      const page = pages.find((p) => p.id === id);
      // an overview opens as one (22 Nov 2026: shown by hand, the whole briefing went up at once, every topic's detail
      // too, and was cut off), unless it is the one already up: then its full report, else the whole page
      if (page && J.explore.page() !== id && J.explore.start(id, { speak: false })) { if (card) stackCard(card); card = null; return true; }
      if (page) { if (card) stackCard(card); card = null; narrate(id, G.stepsOf(page.html)); return openPopup(page, 'big'); }
    }
    card = null; closeAll();
    if (J.hasMain()) J.send({ t: 'dcmd', cmd: 'show', id });
    else { pendingShow = id; J.openMain(); }
    return true;
  }
  // The window folds its display into the orb and closes itself; if it is still there two seconds later (the browser
  // refused), its window is asked to close from outside
  function closeWindow() {
    card = null;
    if (!J.hasMain()) return true;
    J.send({ t: 'dcmd', cmd: 'closewin' });
    setTimeout(() => {
      if (!J.hasMain()) return;
      J.log('window did not close itself: closing it from outside');
      const ps = "Get-Process msedge,chrome -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*ASSISTANT*' } | ForEach-Object { [void]$_.CloseMainWindow() }";
      execFile('powershell.exe', ['-NoProfile', '-Command', ps], { windowsHide: true, timeout: 10000 }, () => {});
    }, 2000);
    return true;
  }
  // spoken and tool display commands: show, hide, close, next, previous, scroll, find a page by name
  function displayCommand(cmd, arg) {
    if (cmd === 'show') return showInWindow();
    if (cmd === 'find' || cmd === 'find!') {          // ('find!': every word of it in the title, whole)
      const words = String(arg || '').toLowerCase().split(/\W+/).filter((w) => w.length > 2 && !/^(the|page|one|that|this|show|open)$/.test(w));
      let best = null, bestScore = 0;
      for (const h of history) {
        const t = (h.title + ' ' + h.id).toLowerCase();
        const n = words.filter((w) => t.includes(w)).length; if (cmd === 'find!' && !words.every((w) => t.split(/[^\p{L}\p{N}]+/u).includes(w))) continue;
        const sc = n + (Date.now() - h.at < 864e5 ? 0.1 : 0);
        if (sc > bestScore) { bestScore = sc; best = h; }
      }
      return bestScore >= 1 ? showInWindow(best.id) : false;
    }
    // "close it": get rid of what he is looking at: the pop-up, else the window, else the card
    // ('hide?': the same, and the answer is whether anything was there to hide. 16 Dec 2026: "close the tab", said
    // with nothing of his showing, was "done" all the same, and his words went nowhere: mind/local-actions.js)
    if (cmd === 'hide' || cmd === 'close' || cmd === 'hide?') { if (closeAll()) return true; if (J.hasMain()) return closeWindow(); const had = !!card; card = null; cardStack = []; return had || cmd === 'hide'; }
    if (cmd === 'window') { closeAll(); if (J.hasMain()) return true; return showInWindow(null, true); }
    // "make it bigger" / "make it smaller": the same page, moved between the floater and the big pop-up
    if (cmd === 'big' || cmd === 'small') {
      const id = popup.open ? (popup.deck || popup.id) : (card && card.id) || activePage || (pages.length ? pages[pages.length - 1].id : null);
      const page = id && pages.find((p) => p.id === id);
      if (!page || J.hasMain() || !popupsOn()) return cmd === 'big' ? showInWindow(id) : false;
      if (popup.open && popup.size === cmd) return true;
      if (card) stackCard(card); card = null;
      if (narr.id !== id) narrate(id, G.stepsOf(page.html));
      return openPopup(page, cmd);
    }
    if ((cmd === 'next' || cmd === 'prev') && narr.steps.length && (popup.open || (card && card.id === narr.id))) { setStep(narr.step + (cmd === 'next' ? 1 : -1)); return true; }
    if (cmd === 'focus' && arg) { if (onStage()) J.sendTo('stage', { t: 'spot', text: String(arg).slice(0, 200) }); else if (popup.open) J.sendTo('popup', { t: 'spot', slot: popup.slot, text: String(arg).slice(0, 200) }); else return false; return true; }
    if (cmd === 'scroll' && onStage() && J.skynet) { if (!Object.values(stagePanes).some((p) => p.open)) return false; J.sendTo('stage', { t: 'popupcmd', cmd: 'scroll', dir: arg }); return true; }
    if (cmd === 'scroll' && popup.open) { J.sendTo('popup', { t: 'popupcmd', slot: popup.slot, cmd: 'scroll', dir: arg }); return true; }
    if (cmd === 'more') { if (card && !J.hasMain()) { card = { ...card, expanded: true, rev: card.rev + 1 }; return true; } return showInWindow(); }
    if (cmd === 'closewin') return closeWindow();
    // (16 Dec 2026: only while something of his is showing. With nothing up, "scroll down" or "next tab" brought an old
    // page of his back over the browser they were said to: mind/local-actions.js hands those words on instead.)
    if (!J.hasMain()) return (cmd === 'scroll' || cmd === 'next' || cmd === 'prev') && showing() ? showInWindow() : false;
    J.send({ t: 'dcmd', cmd, dir: arg });
    return true;
  }

  // ---- live pages: <meta name="live" content="quotes.py NVDA 5d" data-every="60"> reruns that tool while in view ----
  const LIVE_TOOLS = new Set(['quotes.py']);
  const LIVE_MS = 15 * 60e3;                       // in a pop-up: up longer than this, nobody is reading it any more. On the stage a page stays up, and an old price there would look like the current one
  const liveRan = new Map(), liveFails = new Set();       // (failing: told once in a row)
  setInterval(() => {
    const ids = new Set();
    if (J.hasMain() && activePage) ids.add(activePage);
    if (card && !J.hasMain()) ids.add(card.id);
    if (!J.fullScreenNow()) for (const p of onStage() ? Object.values(stagePanes) : pops) if (p.open && (onStage() || Date.now() - p.at < LIVE_MS)) ids.add(p.id);
    for (const id of ids) {
      const page = pages.find((p) => p.id === id);
      if (!page) continue;
      const m = /<meta\b([^>]*\bname=["']live["'][^>]*)>/i.exec(page.html);
      if (!m) continue;
      const a = {}; for (const x of m[1].matchAll(/([\w-]+)\s*=\s*["']([^"']*)["']/g)) a[x[1].toLowerCase()] = x[2];
      const parts = String(a.content || '').trim().split(/\s+/);
      const tool = parts.shift();
      if (!LIVE_TOOLS.has(tool) || parts.length > 5 || !parts.every((p) => /^[A-Za-z0-9.^=:\-]{1,24}$/.test(p))) continue;
      const every = Math.max(20, Math.min(3600, parseInt(a['data-every'], 10) || 60)) * 1000;
      if (Date.now() - (liveRan.get(id) || page.at) < every) continue;
      const file = J.abilities.tool(tool); if (!file) continue;
      liveRan.set(id, Date.now()); refreshing.add(id);
      execFile(J.P.PY, [file, ...parts, '--page', id], { timeout: 30000, windowsHide: true }, (err) => {
        if (!err) liveFails.delete(id); else if (!liveFails.has(id)) { liveFails.add(id); J.log(`live refresh ${id} failed: ${String(err.message).slice(0, 120)}`); }
        setTimeout(() => refreshing.delete(id), 1500);
      });
    }
  }, 5000);

  // ---- captions and the card, for the orb and the window ----
  let capYou = '', capYouAt = 0;
  J.on('heard', (text) => { capYou = text; capYouAt = Date.now(); J.send({ t: 'cap', you: capYou, status: J.status() }); });
  function cardState() {
    if (!card || J.hasMain()) return null;
    // a card stays while he is busy with it, then 40 s after Assistant last spoke; a new request replaces it
    const last = Math.max(card.at, J.speechEndedAt(), J.lastSayAt());
    if (!J.isSpeaking() && !J.s.thinking && Date.now() - last > 40000) { stackCard(card); card = null; return null; }
    const stack = cardStack.filter((x) => Date.now() - x.at < 120000);
    const fa = card.flash && Object.keys(card.flash).length ? (Date.now() - card.flashAt) / 1000 : 99;
    return { ...card, stack, flashAge: fa < 2 ? Math.round(fa * 10) / 10 : null };
  }
  const MUTED_SIGN = 'Muted: I answer here in writing. Say "unmute" to hear me again.';
  function captions() {
    const now = Date.now(), sp = J.isSpeaking();
    // the sentence he is saying now, not the end of the whole reply (22 Nov 2026 live test: the captions ran ahead)
    let said = sp ? (pieceNow && now - pieceAt < 20000 ? pieceNow : J.lastSpoken()) : now - J.speechEndedAt() < 4000 ? (pieceNow || J.lastSpoken()) : '';
    // his voice muted: what he would have said is shown instead, for a while (22 Nov 2026: muted, the stage showed nothing)
    if (!said && J.isMuted && J.isMuted() && replyNow && now - replyAt < 45000) said = replyNow;
    // ...and while they speak to him, how to be heard again (26 Dec 2026: muted, he took five requests in ten
    // minutes without a sound, and the only word of the way out was in an answer nobody heard; mind/intents.js)
    if (!said && J.isMuted && J.isMuted() && (J.s.earState === 'listening' || J.s.earState === 'transcribing')) said = MUTED_SIGN;
    const active = sp || J.s.thinking || J.s.earState === 'listening' || J.s.earState === 'transcribing';
    // what he is doing, by the orb (22 Nov 2026: "the info on what he is doing should be around the orb, integrated"):
    // the steps of this answer while he works, and his background helpers while he is active or one just changed
    const steps = J.s.thinking && !sp && work && work.steps.filter((x) => !/^getting ready$/i.test(x.t)).length ? work.steps.filter((x) => !/^getting ready$/i.test(x.t)).slice(-3).map((x, i, a) => ({ t: x.t, now: i === a.length - 1 })) : [];
    const live = (h) => h.state === 'working' || h.state === 'quiet' || h.state === 'waiting';
    // the jobs in sessions of their own too (mind/workers.js; 14 Dec 2026: one ran twenty minutes with nothing by the
    // orb to say so): those at work with the helpers, one waiting its turn after them, three in all as before
    const wk = J.workers && typeof J.workers.rows === 'function' ? J.workers.rows().map((w) => ({ what: w.what, state: w.state, started: w.started, lastAt: now, step: w.state === 'waiting' ? 'Waiting its turn' : w.step })) : [];
    const rank = (h) => (h.state === 'waiting' ? 1 : live(h) ? 0 : 2);
    const hs = (J.helpers ? J.helpers.list().filter((h) => live(h) || now - h.lastAt < (h.state === 'done' ? 60000 : 26 * 60e3) || (h.state === 'stopped' && now - helperChangedAt < 120e3)) : []).concat(wk)
      .sort((a, b) => rank(a) - rank(b) || b.started - a.started);
    // (what is at work is always there to see: a glance at an idle orb showed nothing running)
    const bg = hs.length && (active || now - helperChangedAt < 20000 || hs.some(live))
      ? hs.filter((h) => live(h) || active || now - helperChangedAt < 20000).slice(0, 3).map((h) => ({ what: h.what, state: h.state, mins: Math.max(0, Math.round((now - h.started) / 60000)), step: h.state === 'working' || h.state === 'waiting' ? h.step : '' })) : [];
    // the question waiting for his yes stays by the orb until it is answered (engine/guard/asks.js)
    const pa = J.pendingAsk ? J.pendingAsk() : null;
    // (a long one keeps its end, and says what is left out: "... && del /s D:/photos" was cut off without a sign)
    const cut = (t) => (t.length <= 220 ? t : `${t.slice(0, 100)} … (${t.length - 180} more characters) … ${t.slice(-80)}`);
    const ask = pa && pa.text ? { text: cut(pa.text), more: pa.shown ? cut(pa.shown) : '', mins: pa.mins, at: pa.at } : null;
    // finished, waiting in the queue for them (mind/tray.js): always on the stage, his own screen; by the desktop orb,
    // over their work, only as it comes in and while he is active (it can wait there for hours)
    const ready = (J.tray ? J.tray.shown() : []).filter((x) => onStage() || active || !x.mins).slice(0, 3);
    return { you: active || now - capYouAt < 15000 ? capYou : '', status: J.s.thinking && !sp && !steps.length ? J.status() : '', said, steps, bg, ask, ready };
  }
  let helperChangedAt = 0, pieceNow = '', pieceAt = 0, replyNow = '', replyAt = 0;
  J.on('reply', (r) => { if (r && r.text) { replyNow = r.final || !replyNow || Date.now() - replyAt > 20000 ? String(r.text).slice(0, 320) : `${replyNow} ${r.text}`.slice(-320); replyAt = Date.now(); } });
  J.on('speech:piece', (t) => { pieceNow = String(t || '').trim(); pieceAt = Date.now(); });
  J.on('request', () => { pieceNow = ''; });
  J.on('helper', () => { helperChangedAt = Date.now(); });
  J.on('request', () => { stackCard(card); card = null; });       // a new request: the old card goes (faintly behind the next)

  // what is on his screen, for the harness (so it can follow up on it, and offer to close it when the topic is done)
  J.on('request:compose', (req) => {
    const cx = J.contextLine();
    const up = pops.filter((p) => p.open && p.id !== WORK_ID).sort((a, b) => a.order - b.order);
    const sp = Object.entries(stagePanes).filter(([, p]) => p.open);
    const T = (p) => quoted(titleOf(p.html, p.id)), shows = (p) => `it shows: ${quoted(stageSummary(p.html))}${outside(p.html)}`;
    const shown = onStage() ? (sp.length ? ` On your stage (${J.P.person().his} second screen): ${sp.map(([n, p]) => `"${T(p)}" (${p.id}, ${n === 'full' ? 'the whole canvas' : n === 'over' ? 'overview' : 'beside the overview'}, ${Math.max(1, Math.round((Date.now() - p.at) / 60000))} min; ${shows(p)})`).join(', ')}.` : ' No page of yours is on your stage.')
      : up.length ? ` On ${J.P.person().his} screen: ${up.map((p) => `"${T(p)}" (${p.id}, ${p.size === 'big' ? 'big pop-up' : 'floater'}, ${Math.max(1, Math.round((Date.now() - p.at) / 60000))} min; ${shows(p)})`).join(', ')}.` : '';
    // the time, every request: the model only knows the date, and guessed "last night" for something done an hour before
    // ...and the week (14 Dec 2026: "what is the date and week number" took 2.7 s on the live benchmark, three times
    // any other answer without a tool: the model had to work the week out). ISO 8601, by the day on their own clock:
    // the week is the one of that week's Thursday, counted in the Thursday's year (Sun 3 Jan 2027 is week 53).
    const isoWeek = (d) => {
      const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
      t.setUTCDate(t.getUTCDate() + 4 - (t.getUTCDay() || 7));
      return Math.ceil(((t - Date.UTC(t.getUTCFullYear(), 0, 1)) / 864e5 + 1) / 7);
    };
    const at = new Date();
    const now = `${at.toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}, week ${isoWeek(at)}`;
    // what he is in and what is on screen only when it changed (23 Nov 2026: the same ~100 tokens went with every
    // request); repeated anyway after a while, so a long conversation does not lose it
    const key = (cx + shown).replace(/\d+ min\b/g, '');
    if (key === ctxSent.key && ctxSent.n < 8 && Date.now() - ctxSent.at < 15 * 60e3) {
      ctxSent.n++;
      req.prefix.push(`[Context: It is ${now}. ${key.trim() ? 'The screen and what is open are as in your last request.' : ''}]`.replace(/\. \]$/, '.]'));
      return;
    }
    ctxSent = { key, n: 0, at: Date.now() };
    req.prefix.push(`[Context: It is ${now}. ${(cx + shown).trim()}]`.replace(/\. \]$/, '.]'));
  });
  let ctxSent = { key: null, n: 0, at: 0 };
  for (const e of ['session:lost', 'session:start']) J.on(e, () => { ctxSent = { key: null, n: 0, at: 0 }; });    // a new session knows nothing yet

  J.route('/dcmd', async (req, res, url) => {        // screen/pages.py: close, hide, show, more, big, small, next, prev, scroll, find, window
    const c = url.searchParams.get('c') || '', arg = url.searchParams.get('arg') || '';
    if (!/^(close|closewin|hide|show|more|big|small|next|prev|scroll|find|window|focus)$/.test(c)) { res.writeHead(400).end('unknown command'); return; }
    // (24 Dec 2026: "close that node" was answered "Closed", and the brain's page was still open: with nothing of
    // his own up it is that page that is meant, and what stays open is said)
    const S = J.skynet && J.skynet.look && J.skynet.on() ? J.skynet : null, was = S && await S.look();
    const own = displayCommand(c === 'close' ? 'hide?' : c, arg), brain = c === 'close' && J.skynet ? (J.skynet.state().pages || []) : [], ok = own || (brain.length > 0 && J.skynet.closePage());
    J.log(`display tool: ${c}${arg ? ' ' + arg : ''} -> ${ok ? (own ? 'done' : 'the page of the brain') : 'nothing to do'}`);
    if (was) {                                   // it looks, and says what is there, not what was asked for
      const seen = await S.seen(), now = await S.look(), all = (r) => [...r.on, ...r.behind], gone = now ? all(was).filter((x) => !all(now).includes(x)) : [];
      const shut = /^(?:close|closewin|hide)$/.test(c), said = shut ? (gone.length ? `closed: ${gone.join(', ')}` : !now ? 'It could not be checked' : ok ? 'NOT closed: it is still there' : 'NOT closed: no page was open to close') : ok ? `${c}: done` : `NOT done: ${c === 'find' ? 'no page fits that name' : 'there is no page to do that with'}`;
      res.writeHead(200).end(`${said}. ${seen}${shut && brain.length && now && !brain.every((b) => gone.some((g) => g.includes(b))) ? ' A page of the brain is closed with app/features/abilities/pc/skynet.py close.' : ''}`); return;
    }
    res.writeHead(200).end(!ok ? 'nothing to do' : own && brain.length ? `close: yours is closed. Still open, from the brain: ${brain.join(', ')} (app/features/abilities/pc/skynet.py close)` : 'done');
  });
  J.route('/card', (req, res, url) => { if (url.searchParams.get('do') === 'open') showInWindow(card && card.id); else card = null; res.writeHead(200).end('ok'); });
  // the tray, the small light, a second start: Settings, on the brain's screen (desktop.js); a page: shown; full=1: the old full window
  J.route('/open', (req, res, url) => { const pg = url.searchParams.get('page'); if (pg) showInWindow(pg); else if (url.searchParams.get('full')) J.openMain(); else J.openSettings(); res.writeHead(200).end('ok'); });
  J.onMessage('dhide', (m) => { if (typeof m.id === 'string') { hidden.set(m.id, Date.now()); scan(); } });
  J.onMessage('dactive', (m) => { if (typeof m.id === 'string') activePage = m.id; });
  J.onMessage('popupclose', (m) => { const p = pops[+m.slot || 0]; if (p && p.open) { closeSlot(p); J.log(`pop-up closed (clicked): ${p.id}`); J.explore.closed(p.slot); } });
  J.onMessage('explore', (m) => { if (typeof m.key === 'string' && /^[\w-]{1,40}$/.test(m.key)) J.explore.open(m.key, 'tapped'); });
  J.onMessage('popuplog', (m, ws) => { if (ws.role === 'popup') J.log(`pop-up: ${String(m.msg || '').slice(0, 200)}`); });
  J.onMessage('dopen', (m) => { if (typeof m.id === 'string' && /^[\w .-]+\.html?$/i.test(m.id)) showInWindow(m.id); });
  J.onConnect((ws) => {
    J.send({ t: 'display', pages, history, show: pendingShow || (pages.length ? pages[pages.length - 1].id : null) });
    pendingShow = null;
    J.send({ t: 'cap', you: capYou, status: J.status() });
    if (ws.role === 'popup') { popupSeenAt = Date.now(); J.log(`pop-up window ${ws.slot + 1} connected`); sendPopup(pops[ws.slot] || pops[0]); }
  });
  J.on('window:closed', (role) => { if (role === 'popup') J.log('pop-up window disconnected'); });

  // the pop-up window keeps a connection open: bring it back when it is gone
  setInterval(() => {
    const now = Date.now();
    if (J.hasRole('popup')) { popupSeenAt = now; return; }
    if (process.env.NOTSKYNET_HUD_NO_ORB || settings.popups === false || now - J.bootAt < 90000 || now - (popupSeenAt || J.bootAt) < 60000) return;
    if (onStage()) { popupSeenAt = now; return; }  // the stage is up: the pop-ups are not needed (they start when he gives the screen back)
    if (J.healer.resting('popup')) return;
    J.healer.incident('popup', 'the pop-up window is not running', 'restarted it', { detail: J.logTail ? J.logTail('popup.log') : '' });
    popupSeenAt = now; J.startPopup();
  }, 10000);

  Object.assign(J, {
    displayCommand, showInWindow, cardState, captions,
    isDisplayPath: (p) => path.resolve(String(p || '')).toLowerCase().startsWith(path.resolve(DIR).toLowerCase() + path.sep),
    walkthroughActive: () => Date.now() - stepPageAt < 180000,
    popupOpen: () => pops.some((p) => p.open),
    popupPage: () => (popup.open ? (popup.deck || popup.id) : null),
    showFloater, resumeAgenda: () => J.explore.next('carry on'), agenda: () => J.explore.active(),
    // for the queue (mind/tray.js): a page's title, whether it is an overview or a walkthrough, the pages waiting
    // alone for someone to explain them (taken), pages to bring up with the next thing said, and one page now
    pageTitle: (id) => { const p = pages.find((x) => x.id === id) || history.find((x) => x.id === id); return p ? p.title : ''; },
    pageNarrated: (id) => narrated(id),
    pageUp,
    // a page put up now would be seen: they are at the PC, nothing covers the screen, and there is a place for it
    // (one who has just talked to him is there, from the sofa too)
    screenSeen: () => ((J.present ? J.present() : true) || Date.now() - (J.s.lastSubmit || 0) < 5 * 60e3) && !J.L.busyNow() && (J.hasMain() || popupsOn()),
    takeHeldAlone: () => { if (!heldAlone || !held.length) return []; const h = held; held = []; heldAlone = false; return h; },
    holdPages: (ids) => { const add = (ids || []).filter((id) => pages.find((p) => p.id === id)); if (!add.length) return []; early = null; /* (the page an earlier answer showed early is not this report's: its own page was "kept back") */ if (heldAlone && held.length && J.tray) { const h = held.filter((x) => !add.includes(x)); held = []; if (h.length) J.tray.addPages(h); /* (a page waiting for somebody to explain it is not this one's: it is queued) */ } held = held.filter((x) => !add.includes(x)).concat(add); heldAt = Date.now(); heldAlone = false; return add; },
    presentPage: (id, opts) => { if (!pages.find((p) => p.id === id)) return showInWindow(id); present(id, false, opts || {}); J.send({ t: 'display', pages, history, show: J.hasMain() || !card ? id : null }); return true; },
    // a page written by Assistant's own code outside an answer (a quick local answer): shown at once
    ownPage: (name) => { immediate.add(name); hidden.delete(name); },
    disownPage: (name) => { immediate.delete(name); },      // it was not written after all
    showPage: (name, html) => { immediate.add(name); try { fs.writeFileSync(path.join(DIR, name), html); } catch { immediate.delete(name); } },
    // a page of Assistant's own (the wake-up screen) shown at once, even while a request is being worked on
    showNow: (name, html) => { immediate.add(name); hidden.delete(name); try { fs.writeFileSync(path.join(DIR, name), html); } catch { immediate.delete(name); } },
  });
};
