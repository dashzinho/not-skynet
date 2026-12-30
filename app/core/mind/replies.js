// What the harness does with a request ('harness' events, see harnesses/README.md), turned into what he hears and
// sees: narration lines before tool calls, the answer (shortened to what the question deserves), errors said like a
// person, the tools orbiting the orb, and nothing at all when he cut in or for housekeeping requests.
// Offers J.turn: { reset(), dropped(), takeCutOff(), currentTool(), silence(on) }, J.unsaid(text), J.toolsNow().
'use strict';
const { cleanForSpeech, sameSentence, spokenPart, noTags, hasTags } = require('../engine/settings/text');
const SIDE = require('./side');
const ANSWER = require('../../features/screen/answerpage');

// Is there anybody to say it to? '' when there is, otherwise why not: night | quiet | busy | away | muted | talking.
// (15 Dec 2026, a week of logs: what a routine found, a watch that came true, "I missed ..." and "my login has
// expired" were each said the moment they arose, each by its own rule, and none of the four asked whether he was in
// the room: the line went into an empty room and was filed as said; the login line had no night either, so a failure
// at ten past three was spoken at ten past three.) One rule for everything Assistant says without being asked; a line it
// stops takes the way such a line always took when it could not be said: kept, and on his phone meanwhile.
//   there: something typed or moved in the last five minutes (features/presence/notify.js), or a request of his in that time
//          (he talks from across the room and touches nothing)
//   late:  a line he is waiting for (a watch he set) may still be said at night if he talked to Assistant in the last
//          half hour
//   talking: a question of his waits for their yes (engine/guard/asks.js), he is speaking, or he stopped less than five
//          seconds ago. (26 Dec 2026, a week of logs: what a routine had found was read out seven seconds after a
//          question that waited for a yes, in the 0.9 s before the listening for the answer opens, voice/speech.js;
//          the yes was said over it and went nowhere.) The question is read now, not as it was a second ago.
const JUST_SAID = 5000;
function waitingAsk(J) {
  if (!J.pendingAsk) return null;
  if (J.pendingAsk.look) J.pendingAsk.look();
  return J.pendingAsk();
}
function unheard(J, o = {}) {
  const s = J.s || {}, since = Date.now() - (s.lastSubmit || 0), h = new Date().getHours();
  if (!(h >= 8 && h < 22) && !(o.late && since < 30 * 60e3)) return 'night';
  if (J.L && J.L.isQuiet && J.L.isQuiet()) return 'quiet';
  if (J.L && J.L.busyNow && J.L.busyNow()) return 'busy';
  if (J.present && !J.present() && since > 5 * 60e3) return 'away';
  if (J.isMuted && J.isMuted()) return 'muted';
  if (waitingAsk(J) || (J.isSpeaking && J.isSpeaking()) || (J.speechEndedAt && Date.now() - J.speechEndedAt() < JUST_SAID)) return 'talking';
  return '';
}

module.exports = function replies(J) {
  const L = J.L, settings = J.settings;
  const STALL_RE = /^(?:bear with me|one moment|just a moment|give me a (?:moment|second|sec)|hang on|hold on|one sec(?:ond)?|working on it|still (?:on it|working on it))[.!]?$/i;
  const SCREEN_RE = /^(?:the )?(?:rest|details?|full (?:list|details|answer)|everything else) (?:is|are) on (?:the )?(?:screen|display|terminal)[.!]?$/i;
  const stallSaid = new Map();   // stall phrase -> last time said: the same stock stall never twice in an hour
  let said = [], tool = null, shown = false, nudge = false, drop = false, cutOff = '', resumed = '', silent = false, lastRetryAt = 0, tools = [];
  // Said short, shown in full (30 Dec 2026): what he writes after his first lines is not said but put on their screen by the
  // app, when they can see it (features/screen/answerpage.js). up: a page came up with this very answer; carry: a list or a
  // table he wrote before a tool call, which would otherwise be neither said nor shown.
  let up = false, carry = [];
  const sees = () => !!(J.showNow && J.screenSeen && J.screenSeen());
  J.on('display:shown', () => { up = true; });
  // catching: they are being brought up to date (features/presence/catchup.js): a thing at a time, whatever they asked for hours
  // ago, beside the page that is up already
  let catching = false;
  const asked = () => (catching ? '' : J.s.lastUserText);
  // (their short answers while he goes through it belong to it; a question or a request of theirs ends it)
  const BACK = /^\W*(?:yes|yeah|yep|yup|no|nope|ok|okay|sure|right|thanks|thank you|cool|nice|great|good|perfect|oh|ah|next|go on|go ahead|done|not now|later|cancel it|keep it|leave it|do it|i did|i have|it was|that was|sim|oui|ja|não|non|nein)\b/i;
  let catchAt = 0;
  J.on('request', (r) => {
    const t = String((r && (r.raw || r.text)) || '');
    if (!(J.s.turnOpen && unasked)) carry = [];               // (a report still being written keeps its list)
    catching = /^\[They (?:have just (?:come back|called you)|said nothing to that)/.test(t) || (catching && Date.now() - catchAt < 5 * 60e3 && L.wordsOf(t) <= 6 && BACK.test(t) && !/\?|\b(?:in full|in detail|read|show|open|play|find|compare)\b/i.test(t));
    if (catching) catchAt = Date.now();
  });
  // The words said so far in this reply, whatever block they came in: they count against the length its answer may
  // have (voice/phrasing.js, budget; 15 Dec 2026: the limit was each block's, so narration was never counted).
  // cutTold: the answer was cut for length, and the mind has not been told yet; cutHeard: what he had heard when
  // they cut in (see 'addressed' below).
  let usedWords = 0, cutTold = null, cutHeard = '', cutWas = null;
  // (15 Dec 2026, review: the note of a cut for length was kept until his next own request, whatever happened in
  // between. He cut in during that reply: the request carried "you were saying" AND "they heard it up to", which
  // contradict each other. A helper's report was said in between: "your last reply" then quoted the one before it.
  // The note is about the last reply as he heard it to its cut: it is dropped when he cuts in on it (the cut-in's
  // own note wins), at "wait", at a stop, and when a later reply is said whole.)
  const uncut = (why) => { if (cutTold) { cutTold = null; J.log(`the note of a cut for length is dropped (${why})`); } };
  // live: a turn is being written (the harness names only the turns he asked for, 'user'); begun: something of its
  // reply has been said; held: he said "wait" or "enough" over it (see J.turn.hushed below)
  let live = false, begun = false, held = false;
  const HELD_MAX = 120e3;
  const spoke = (t) => { usedWords += L.wordsOf(t); begun = true; };
  // Is there a word in it to say? One of his sounds by itself is none (26 Dec 2026: "[happy]." written as a block of
  // its own after the answer went to the voice three times in a week, and was then the last thing he had said, in
  // place of the closing question: the letters of the tag passed for words).
  const worded = (t) => /[A-Za-z0-9]/.test(noTags(t));
  // A quiet request (a scheduled task, not asked just now): nothing it writes is spoken or shown, unless its answer
  // begins with TELL: and then only that answer. At night, muted, in quiet mode or in a game or a call, even that is
  // kept, and comes when nothing is being asked (mind/tray.js, fold). (The nightly review was once read aloud in the middle of
  // the night, and a scheduled check said "Check both. Nothing needs you today, so I'm staying silent." out loud:
  // the words "stay silent" in a prompt are not silence.)
  let quiet = false, told = false, quietName = '', reviewing = false;
  const kept = [];
  // What is kept waits on disk as well (15 Dec 2026: it lived in memory only, and the app had been restarted 22 times
  // in a week; a watch that came true has had its file since 1 Dec, features/presence/watch.js). Written whole or not at all,
  // at most twelve lines, each gone after 48 hours. What is read back is a routine's words again, whoever wrote the
  // file since: it goes through SIDE.inert as it did when it was kept, and once more where it is handed over.
  const KEEP_MAX = 12, KEEP_FOR = 48 * 3600e3;
  const keptAt = new Map();                                    // line -> when it was kept
  const forLater = [];                                             // { line, kind, at }: the app's own lines, said when he is back
  const failSaid = {};                                         // kind -> when "I cannot think" last really reached him
  const KEPT_FILE = (() => { try { return J.P.data('kept-untold.json'); } catch { return ''; } })();
  function saveKept() {
    if (!KEPT_FILE) return;
    const fs = require('fs'), now = Date.now();
    for (const k of [...keptAt.keys()]) if (!kept.includes(k)) keptAt.delete(k);
    try {
      fs.writeFileSync(KEPT_FILE + '.tmp', JSON.stringify({ kept: kept.map((k) => ({ line: k, at: keptAt.get(k) || now, ...(notes.includes(k) ? { note: true } : {}) })), forLater, failSaid }));
      fs.renameSync(KEPT_FILE + '.tmp', KEPT_FILE);
    } catch {}
  }
  function keepLine(line) {
    if (!kept.includes(line)) kept.push(line);
    if (!keptAt.has(line)) keptAt.set(line, Date.now());
    while (kept.length > KEEP_MAX) kept.shift();
    saveKept();
  }
  function aged() {                                            // (what waited two days is no longer news)
    const now = Date.now(); let n = 0;
    for (let i = kept.length - 1; i >= 0; i--) if (now - (keptAt.get(kept[i]) || now) > KEEP_FOR) { const k = kept.splice(i, 1)[0]; J.log(`no longer kept (two days old): ${k.slice(0, 80)}`); n++; }
    for (let i = forLater.length - 1; i >= 0; i--) if (now - forLater[i].at > KEEP_FOR) { forLater.splice(i, 1); n++; }
    if (n) saveKept();
  }
  // What each scheduled request came to, kept (state/logs/unattended.jsonl) so that "what did you do while I was out"
  // has an answer with results in it, not only names (features/presence/homecoming.py, dayreport.py). told: quiet (nothing
  // worth their attention), said, kept (for a pause), phone.
  function ledger(text, how) {
    if (!quietName) return;
    try {
      const fs = require('fs'), f = J.P.data('unattended.jsonl');
      try { if (fs.statSync(f).size > 300e3) { const all = fs.readFileSync(f, 'utf8'); fs.writeFileSync(f, all.slice(all.indexOf('\n', all.length - 150e3) + 1)); } } catch {}
      fs.appendFileSync(f, JSON.stringify({ t: Math.round(Date.now() / 1000), name: quietName, text: String(text || '').replace(/\s+/g, ' ').trim().slice(0, 400), told: how }) + '\n');
    } catch {}
  }
  const TELL_RX = /^\s*TELL:\s*/i;
  const NOTHING_RX = /^\s*(?:nothing (?:needs|new|to (?:report|tell|do)|urgent|has changed|changed)|no (?:changes?|news|new (?:mail|messages?))|all (?:quiet|clear))\b/i;
  // A result that begins with NOTE: is kept like that and nothing else: never said by itself, never sent to the
  // phone (14 Dec 2026; why, and what it is for: mind/side.js, NOTE_ASK). One sentence, and at most four waiting:
  // a routine that notes the same thing at every run does not fill what is kept with it.
  const NOTE_RX = /^\s*NOTE:\s*/i;
  // (its own sentence is not written down either: "0 failed, waits for a yes" was read back on their return as something
  // that could not be done, with the old offer in it: features/presence/homecoming.py)
  const REVIEWED = 'Looked back at the last days; what came of it is in its report.';
  const OF_A_FIX = /\b(?:fix(?:es|ed)?|merged?|branch(?:es)?|re-?tested|tested|patch(?:es)?)\b|\bwait(?:s|ing)? for (?:your|a) (?:yes|answer|decision)\b/i;
  const notes = [];
  if (KEPT_FILE) {
    try {
      const v = JSON.parse(require('fs').readFileSync(KEPT_FILE, 'utf8').replace(/^\uFEFF/, '')), now = Date.now();
      const fresh = (at) => Number.isFinite(at) && at <= now + 60e3 && now - at < KEEP_FOR;
      for (const r of (Array.isArray(v.kept) ? v.kept : []).slice(-KEEP_MAX)) {
        const line = SIDE.inert(r && r.line, 300);
        if (!line || !/[A-Za-z0-9]/.test(line) || !fresh(Number(r.at)) || kept.includes(line)) continue;
        kept.push(line); keptAt.set(line, Number(r.at));
        if (r.note && notes.length < 4) notes.push(line);
      }
      // (what is said aloud later is never read from the file: only which of his own lines it was, see FAIL_LINES below)
      for (const r of (Array.isArray(v.forLater) ? v.forLater : []).slice(-4)) {
        if (r && /^[a-z]{1,12}$/.test(String(r.kind)) && fresh(Number(r.at)) && !forLater.some((o) => o.kind === r.kind)) forLater.push({ line: '', kind: String(r.kind), at: Number(r.at) });
      }
      for (const k of Object.keys(v.failSaid && typeof v.failSaid === 'object' ? v.failSaid : {})) if (/^[a-z]{1,12}$/.test(k) && fresh(Number(v.failSaid[k]))) failSaid[k] = Number(v.failSaid[k]);
      if (kept.length || forLater.length) J.log(`kept from before the restart: ${kept.length} for a pause, ${forLater.length} to say when he is back`);
    } catch {}
  }
  function keepNote(t) {
    const body = t.replace(NOTE_RX, '');
    const note = NOTHING_RX.test(body) ? '' : String(L.sentences(cleanForSpeech(spokenPart(body, true)))[0] || '').slice(0, 300);
    if (!note || !/[A-Za-z0-9]/.test(note) || /^Getting ready:/.test(quietName)) { J.log(`kept quiet (scheduled): ${t.replace(/\s+/g, ' ').slice(0, 160)}`); ledger(t, 'quiet'); return; }
    if (!kept.includes(note)) {
      notes.splice(0, notes.length, ...notes.filter((n) => kept.includes(n)));       // (the ones already handed over are gone)
      kept.push(note); notes.push(note);
      while (notes.length > 4) { const old = notes.shift(), i = kept.indexOf(old); if (i >= 0) kept.splice(i, 1); }
      keepLine(note);
    }
    ledger(note, 'kept');
    J.log(`kept for a pause (a note, not said by itself): ${note.slice(0, 160)}`);
  }
  function quietText(ev) {
    if (ev.partial || !ev.final) return;                       // its narration: never
    let t = String(ev.text || '');
    // A routine that could not read what it is for (UNREACHABLE:, as it is asked to say: engine/run/schedule.js) has
    // not found "nothing new". Run beside the conversation that was already told (mind/side.js); run here it was
    // filed as a quiet result: 14 Dec 2026, 9 of the 53 results of the week before, and nobody heard of one. Told
    // by the same rule and on the same clock as there, once in twelve hours however many routines fail, and written
    // in the repair record only with that telling (a failing connector fails every routine: one entry each would
    // make the healer call the routines a failing part, as on 30 Nov 2026 with the schedule).
    const lost = SIDE.unreachable(t);
    if (lost !== null) {
      const name = quietName || 'A scheduled task';
      J.log(`scheduled: ${name} could not read what it needs (${lost})`);
      const warning = `${name} could not read what it needs (${lost}), so its "nothing new" cannot be trusted right now.`;
      if (!SIDE.warnDue(J, name, warning)) { ledger(t, 'quiet'); return; }
      if (J.healer) J.healer.incident('routine', `"${name}" could not read what it needs: ${lost}`, 'they are told, once', { repair: false });      // (15 Dec 2026: a report, as in mind/side.js)
      t = `TELL: ${warning}`;
    } else if (!delivering && quietName && /\S/.test(t)) cameBack(quietName);      // (a routine in the mind that read what it needs)
    // What the nightly review came to is its own report. (26 Dec 2026: its sentence about "waiting" fixes was handed on with an episode he
    // asked for, and was said first.)
    // (what else it has for them, a duty he took on, is kept like any other)
    if (lost === null && (reviewing || SIDE.isReview(quietName)) && (OF_A_FIX.test(t) || !(TELL_RX.test(t) || NOTE_RX.test(t)))) { J.log(`kept quiet (the nightly review, its report has it): ${t.replace(/\s+/g, ' ').slice(0, 160)}`); ledger(REVIEWED, 'quiet'); return; }
    if (NOTE_RX.test(t)) { keepNote(t); return; }
    // (a routine that marks "nothing needs you" as worth telling still has nothing to tell: a phone
    // buzzed with "Nothing needs you. One new mail came in: a newsletter")
    if (!TELL_RX.test(t) || NOTHING_RX.test(t.replace(TELL_RX, ''))) { J.log(`kept quiet (scheduled): ${t.replace(/\s+/g, ' ').slice(0, 160)}`); ledger(t, 'quiet'); return; }
    const line = cleanForSpeech(spokenPart(t.replace(TELL_RX, ''), true));
    if (!line || !/[A-Za-z0-9]/.test(line)) return;
    tellOrKeep(line, false);
  }
  // again: a line that is not kept, tried once more after he was talking (below)
  function tellOrKeep(line, again) {
    // (15 Dec 2026: and only when he is there to hear it, see unheard above: 13 of that week's lines were said to
    // an empty room and filed as said)
    const why = unheard(J), canSay = !why && J.s.earState === 'standby';
    if (canSay) {
      told = true;
      J.emit('reply:final');                                   // (its page, if it wrote one, appears with it)
      J.emit('reply', { text: line, final: true });
      J.log(`reply (scheduled, worth hearing): ${line}`);
      if (J.say(line, { interrupt: false }) !== false) { ledger(line, 'said'); return; }
    }
    // (something got ready for a moment that will have passed by their next request is not kept for it. 26 Dec 2026,
    // review: such a line that came while he was speaking, or just after, used to wait behind his voice; since
    // 'talking' keeps a line off it, it was thrown away. It is tried once more when he has been quiet for a moment.)
    if (/^Getting ready:/.test(quietName)) {
      if (why === 'talking' && !again) {
        const name = quietName;
        setTimeout(() => { const was = [quietName, told]; quietName = name; try { tellOrKeep(line, true); } finally { quietName = was[0]; told = was[1]; } }, JUST_SAID + 1000);
        return;
      }
      ledger(line, 'quiet'); J.log(`not kept (its moment passes): ${line.slice(0, 120)}`); return;
    }
    const keep = SIDE.inert(line, 300);
    keepLine(keep);
    ledger(line, 'kept');
    J.log(`kept for a pause (scheduled${why ? `, ${why}` : ''}): ${line.slice(0, 160)}`);
    // ...and on his phone meanwhile, when a note can go there (features/presence/notify.js): then it need not be told again. Never his own
    // troubles (30 Dec 2026): a routine that could not read something is told when they are back. Nor while he is only talking
    // to them: they are here, and the next pause is seconds away
    if (why !== 'talking' && !/ could not read what it needs \(/.test(line) && J.notifyPhone && J.phoneAvailable && J.phoneAvailable()) { const name = quietName; J.notifyPhone(keep).then((ok) => { const i = kept.indexOf(keep); if (ok && i >= 0) { kept.splice(i, 1); saveKept(); } if (ok) { const was = quietName; quietName = name; ledger(line, 'phone'); quietName = was; } }); }
  }
  // A routine read what it needs again, after one that could not (mind/side.js: reachable). The log has it and they are
  // not told: that it works is no news. A warning still waiting, unheard, is taken back.
  let delivering = false;
  function cameBack(name) {
    const was = SIDE.reachable(J, name);
    if (!was) return;
    J.log(`scheduled: ${name} can read what it needs again`);
    if (!was.warned) return;
    const head = plain(was.line).slice(0, 50), i = head ? kept.findIndex((k) => plain(k).startsWith(head)) : -1;
    if (i < 0 && head && J.tray && J.tray.told && J.tray.told((line) => plain(line).startsWith(head))) { J.log('the warning was still in the queue, unheard: taken back'); }
    if (i >= 0) { kept.splice(i, 1); saveKept(); J.log('the warning was still waiting unheard: taken back'); }
  }
  // (the homecoming carries them in its own facts, features/presence/presence.js: what those facts really hold is told there,
  // once; anything else stays kept)
  const plain = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  J.keptTold = (facts) => {
    const f = plain(facts); let n = 0;
    for (let i = kept.length - 1; i >= 0; i--) { const k = plain(kept[i]).slice(0, 50); if (k && f.includes(k)) { kept.splice(i, 1); n++; } }
    if (n) saveKept();
    return n + (J.tray && J.tray.told ? J.tray.told((line) => { const k = plain(line).slice(0, 50); return !!k && f.includes(k); }) : 0);
  };
  // What is kept is never put beside a request. (26 Dec 2026: it went along with whatever they asked next, "answer
  // first, then say what it found", and replies opened with it all the same: asked for an episode, he began with the
  // night's fixes.) The queue takes it from here and brings it when nothing is being asked (mind/tray.js, fold).
  // (14 Dec 2026, security review: a routine's words may repeat what others wrote. They are held without brackets or
  // quotes, SIDE.inert, and are handed over so.)
  function takeKept() {
    aged();
    const l = kept.splice(0).map((k) => SIDE.inert(k));
    if (l.length) saveKept();
    return l;
  }

  // Drops sentences already said this request, stock stalls repeated within the hour and "the rest is on screen"
  // (base: what counts as "already said"; a block that is said sentence by sentence is compared with what was said
  // before it began, so two similar sentences of one answer are both said, as when it is spoken whole)
  // A point he already made in the last ten minutes is not made again in other words ("One catch: the museum closes
  // early", then "One problem: the museum in Oslo closes early", then again), unless he is asked
  // to repeat. Judged on the words that carry meaning; a question, and the first sentence of an answer, always pass.
  const earlier = [];                                        // { w: Set, at }
  const SMALLW = new Set('the a an and or but so if then than to of for in on at by from with about into is are was were be been it its this that these those i you he she we they my your his her our their me him them not no yes do does did done have has had will would can could should may might just also still very really one two as up out now here there what which who when where why how'.split(' '));
  const meaning = (s) => new Set(String(s).toLowerCase().split(/[^a-z0-9']+/).filter((w) => w.length > 2 && !SMALLW.has(w)));
  const AGAIN = /\b(?:again|repeat|say that|what did you say|didn'?t (?:hear|catch|get)|sorry\?|pardon|remind me)\b/i;
  // the figures in a sentence, and whether it denies something: "two-nil" after "one-nil" is news, and so is "has
  // the message" after "shall I send the message" (a figure or a "not" that differs is never "already said")
  const NUMW = /^(?:zero|nil|none|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half|double|first|second|third|\d[\d.,:]*)$/;
  const DONEW = /\b(?:sent|done|booked|saved|paid|ordered|cancelled|canceled|moved|added|removed|deleted|created|finished|arrived|delivered|has|have|now)\b/gi;
  const facts = (s) => {
    const low = String(s).toLowerCase();
    return [low.split(/[^a-z0-9.,:']+/).map((x) => x.replace(/[.,:]+$/, '')).filter((x) => NUMW.test(x)).sort().join(' '),
      /\b(?:not|no|never|none|cannot|n't|without|failed|refused)\b|n't\b/.test(low) ? 'neg' : '', (low.match(DONEW) || []).sort().join(' ')].join('|');
  };
  function madeBefore(s) {
    const now = Date.now(), w = meaning(s), f = facts(s);
    while (earlier.length && now - earlier[0].at > 10 * 60e3) earlier.shift();
    if (w.size < 6 || /\?\s*$/.test(s) || AGAIN.test(J.s.lastUserText || '')) return false;
    return earlier.some((e) => { if (e.f !== f) return false; let n = 0; for (const x of w) if (e.w.has(x)) n++; return n >= 0.7 * Math.min(w.size, e.w.size) && n >= 5; });
  }
  J.on('turn:end', () => { for (const s of said) { const w = meaning(s); if (w.size >= 6) earlier.push({ w, f: facts(s), at: Date.now() }); } if (earlier.length > 80) earlier.splice(0, earlier.length - 80); });
  function unsaid(text, base = said, must = false) {
    const keep = [];
    let dropped = null;
    const all = L.sentences(text);
    for (const s of all) {
      if (base.some((x) => sameSentence(x, s))) continue;
      if ((keep.length || said.length) && madeBefore(s)) {
        // (the answer itself is never left with nothing: if every sentence of it was "made before", its first is said)
        if (must && !keep.length && !dropped && all.every((y) => base.some((x) => sameSentence(x, y)) || madeBefore(y) || SCREEN_RE.test(y))) { dropped = s; keep.push(s); continue; }
        J.log(`not said again (he made that point already): ${s.slice(0, 80)}`); continue;
      }
      if (SCREEN_RE.test(s)) continue;
      if (STALL_RE.test(s)) {
        const k = s.toLowerCase().replace(/\W+$/, '');
        if (Date.now() - (stallSaid.get(k) || 0) < 3600000) continue;
        stallSaid.set(k, Date.now());
      }
      keep.push(s);
    }
    said.push(...keep);
    return keep.join(' ');
  }

  // the tools he is using for this request, newest last, as small icons that orbit the orb (at most three kinds)
  const toolsNow = () => (J.s.thinking || J.s.turnOpen ? tools.map((x) => ({ k: x.k, age: Math.round((Date.now() - x.at) / 100) / 10 })) : []);
  const sendTools = () => J.send({ t: 'tools', tools: toolsNow() });
  function noteTool(k) { if (!k) return; tools = tools.filter((x) => x.k !== k).concat({ k, at: Date.now() }).slice(-3); sendTools(); }

  // the request is open from the moment it is sent (the harness confirms it with 'user', but not always for the first
  // request of a session), so a page written meanwhile is held back and the orb shows the work
  // was this turn asked for just now (his request), or does it come by itself (a helper reporting back)?
  let askedAt = 0, unasked = false;
  let owed = 0, owedTurn = false, heldNotes = [];
  J.on('request', () => { owed = Math.min(owed + 1, 3); });
  let lastStir = 0, dropAt = 0;
  let unaskedHow = '', lateNow = false;         // a turn nobody asked for: said now or held, decided once, at its first words
  const MID_TALK = 25e3, late = [];
  let heardAt = 0;
  J.on('heard', () => { heardAt = Date.now(); });
  const lateTimer = setInterval(() => {
    if (!late.length || Date.now() - heardAt < MID_TALK || J.s.thinking || J.s.turnOpen || J.isSpeaking() || J.s.earState !== 'standby') return;
    const ev = late.shift(); ev._late = true;
    J.log('said now (the pause came)');
    J.emit('harness', ev);
  }, 2000);
  if (lateTimer.unref) lateTimer.unref();
  // A request made while a turn nobody asked for is being written (a helper's report: the harness takes their words
  // only when that turn is over): that turn stays the helper's, and the one after it is the answer. (9 Dec 2026, the
  // second round of tests: the report was said as the answer, and the answer went into the queue as the report.)
  let stirred = false, reportOpen = null, hkAsked = 0;        // hkAsked: he asked while a housekeeping turn was open
  // A helper that a scheduled task started is still that task (18 Dec 2026, a day of his log: the inbox watch handed
  // its round to a helper and ended its own quiet turn; the helper's report came seconds later as a turn of its own,
  // was taken for something he had asked for, went into the queue every three hours and was offered aloud each time
  // he came back: "Still in the queue: the inbox watch round, the inbox watch round and the inbox watch round").
  // The helper is remembered by the task that started it (during its turn, or in the moments after it, since a helper
  // is only seen once its file is there), and the turn that reports it is held to that task's rule: TELL: is told,
  // anything else is kept quiet and filed.
  const SCHED_START = 15e3, SCHED_REPORT = 90e3;
  const schedHelpers = new Map(), askedHelpers = new Set();
  J.askedFor = (id) => askedHelpers.has(id);
  let quietEnd = { at: 0, name: '' }, askedLast = 0, schedDone = null;
  J.on('helper', (ev) => {
    if (!ev || !ev.id) return;
    if (ev.event === 'start') {
      const during = quiet && J.s.turnOpen, justAfter = Date.now() - quietEnd.at < SCHED_START && askedLast < quietEnd.at;
      if (during || justAfter) schedHelpers.set(ev.id, during ? quietName : quietEnd.name);
      // (19 Dec 2026: ...and one started while their own request was being answered is theirs: what it finds is
      // the answer they asked for, also when it found nothing. mind/tray.js, the gate)
      else if (Date.now() - askedLast < 120e3) { askedHelpers.add(ev.id); if (askedHelpers.size > 40) askedHelpers.delete(askedHelpers.values().next().value); }
      return;
    }
    if (schedHelpers.has(ev.id) && (ev.event === 'done' || ev.event === 'stopped')) { schedDone = { name: schedHelpers.get(ev.id), at: Date.now() }; schedHelpers.delete(ev.id); }
  });
  const quietOf = (r) => { const q = !!(r && r.quiet); return { q, name: q ? ((/\[Scheduled task "([^"]+)"/.exec(String((r && (r.raw || r.text)) || '')) || [])[1] || '') : '' }; };
  J.on('request', (r) => {
    if (unasked && stirred && !reportOpen && Date.now() - lastStir < 180e3 && Date.now() - hkAsked > 3000) {
      reportOpen = { ...quietOf(r), at: Date.now() };
      askedAt = Date.now(); J.s.turnOpen = true; J.s.turnOpenAt = Date.now();
      J.log('turn: a report is still being written; the answer comes after it');
      return;
    }
    const qo = quietOf(r);
    if (!qo.q) askedLast = Date.now();
    said = []; usedWords = 0; tool = null; shown = false; drop = false; held = false; begun = false; quiet = qo.q; quietName = qo.name; reviewing = qo.q && SIDE.isReview(qo.name, r.raw || r.text); told = false; J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); askedAt = Date.now(); unasked = false; unaskedHow = '';
  });
  // a page appeared on the display during this answer, whatever wrote it (22 Nov 2026: the briefing written by a script
  // was taken for "facts read out with nothing on screen", and the next request got a wrong nudge)
  J.on('display:written', () => { if (J.s.turnOpen) shown = true; });
  // What is said when the session cannot work at all, and nothing he could do by asking again would help: one plain
  // line that says what they have to do. Said for their own request every time; for a routine or a turn nobody asked
  // for, once in three hours (twelve routines a day failing the same way are not twelve announcements).
  // (22 Dec 2026: someone who had never signed in was told their login "has expired", and a Codex user to run Claude's
  // command. The harness says what signing in to it is: signIn, features/models/README.md.)
  const met = () => { try { return require('fs').existsSync(J.P.data('first-awakening.done')) || !!String(J.P.profile().name || '').trim(); } catch { return true; } };
  const FAIL_LINES = {
    get auth() {
      const s = (J.harness && J.harness.signIn) || { to: 'Claude', run: 'claude auth login', needs: 'a paid Claude plan' };
      return met() ? `My ${s.to} login has expired, so I can't think until it is renewed. Run ${s.run} in a terminal, then ask me again.`
        : `I'm not signed in to ${s.to} yet, so I can't think. Open a terminal, run ${s.run}, and sign in${s.needs ? `; it takes ${s.needs}` : ''}. After that I'm ready.`;
    },
    billing: 'Claude says there is a billing problem on the account, so I can\'t answer until that is sorted.',
    request: 'Claude refused that request as it was sent. Ask me again in other words, or start me afresh.',
  };
  const failTold = {};
  for (const o of forLater.splice(0)) if (o.kind !== 'request' && Object.prototype.hasOwnProperty.call(FAIL_LINES, o.kind)) forLater.push({ ...o, line: FAIL_LINES[o.kind] });     // (kept across a restart)
  const unowe = (kind) => { let n = 0; for (let i = forLater.length - 1; i >= 0; i--) if (forLater[i].kind === kind) { forLater.splice(i, 1); n++; } return n; };
  let refused = false;                         // no login, or a bill: nothing is answered until that is settled (its colour on the screen)
  J.mindRefused = () => refused;
  function mindFailed(kind, asked, what) {
    const line = FAIL_LINES[kind];
    if (!line) return false;
    if (kind === 'auth' || kind === 'billing') refused = true;
    const now = Date.now();
    if (!asked && now - (failTold[kind] || 0) < 3 * 3600e3) return true;
    const first = !failTold[kind] || now - failTold[kind] > 3 * 3600e3;
    failTold[kind] = now;
    if (first && J.healer) J.healer.incident('session', `Claude could not work (${kind})${what ? `: ${what}` : ''}`, kind === 'auth' ? 'waiting for them to sign in again' : 'told them');
    // Nobody asked (a routine, a turn that came by itself) and nobody is there to hear it, or it is night: it is not
    // said into the room. It waits, once, and is said when they are back. (15 Dec 2026: this line had no night and no "is he there": a login that ran out at ten past three
    // was announced at ten past three.) Their own request gets its line at once, as before.
    if (!asked) {
      const why = unheard(J);
      if (why) {
        if (kind === 'request') { J.log(`not said (${why}, and nothing in it for later): ${line.slice(0, 60)}`); return true; }
        // (one telling per outage: what they have heard, here or on their return, features/presence/presence.js, is not kept again)
        if (forLater.some((o) => o.kind === kind) || (failSaid[kind] && now - failSaid[kind] < 24 * 3600e3)) return true;
        forLater.push({ line, kind, at: now }); hereSince = 0; saveKept();
        J.log(`kept until he is back (${why}): ${line.slice(0, 80)}`);
        return true;
      }
    }
    J.emit('reply', { text: line, final: true });
    if (J.say(line, { interrupt: false }) !== false) { failSaid[kind] = now; unowe(kind); saveKept(); }
    return true;
  }
  J.mindFailed = mindFailed;
  // what waits is said once he has been back for a minute (a hand on the mouse in passing is not a return, and the
  // homecoming, which tells an outage with its figures, has its turn first: features/presence/presence.js)
  let hereSince = 0;
  const owedTimer = setInterval(() => {
    if (!forLater.length) return;
    aged();
    if (unheard(J)) { hereSince = 0; return; }
    if (!hereSince) hereSince = Date.now();
    if (Date.now() - hereSince < 60e3 || J.s.thinking || J.s.turnOpen || J.isSpeaking() || J.s.earState !== 'standby') return;
    const o = forLater[0];
    if (J.say(o.line, { interrupt: false }) === false) return;
    forLater.shift(); if (o.kind) failSaid[o.kind] = Date.now();
    saveKept();
    J.emit('reply', { text: o.line, final: true });
    J.log(`said now that he is back: ${o.line.slice(0, 80)}`);
  }, 5000);
  if (owedTimer.unref) owedTimer.unref();
  // the outage of the session as they have heard of it (features/presence/presence.js tells it on their return, once):
  // told(kind) when it last reached them; mark(kind) it has just been told, so what waits of it is not said too
  J.mindFailure = { told: (kind) => failSaid[kind] || 0, mark: (kind) => { failSaid[kind] = Date.now(); unowe(kind); saveKept(); }, waiting: () => forLater.map((o) => o.line) };
  J.on('harness', (ev) => {
    if (ev.k === 'usage') return;
    if (ev.k === 'user' && reportOpen) return;                  // (their words were handed over: the report's turn is still the open one)
    // (the harness's own work only: what the app says itself, a queued report, a line kept for a pause, is no turn)
    // (the backstop of J.turn.hushed, below: a "wait" holds for the rest of a reply that is being written. With
    // nothing written for two minutes and no request of his open, there is no such reply any more, whatever was
    // missed: what comes now is something else, and is said. 15 Dec 2026.)
    if (held && (ev.k === 'tool' || ev.k === 'text') && Date.now() - Math.max(lastStir, dropAt) > HELD_MAX && !(J.s.turnOpen && Date.now() - (J.s.turnOpenAt || 0) < 15 * 60e3)) { held = false; live = false; begun = false; J.log('the "wait" is over: nothing of that reply came for two minutes'); }
    if ((ev.k === 'tool' || ev.k === 'text') && !ev._late) { lastStir = Date.now(); if (!live) { live = true; begun = false; } if (unasked || reportOpen) stirred = true; }
    if (ev.k === 'user') { const mine = owed > 0 && Date.now() - askedAt < 120e3; owedTurn = mine; unasked = !mine && Date.now() - askedAt > 8000; heldNotes = []; J.log(`turn: open${unasked ? ' (not asked for just now)' : ''}`); if (unasked && schedDone && Date.now() - schedDone.at < SCHED_REPORT) { quiet = true; quietName = schedDone.name; told = false; J.log(`turn: the report of a helper that "${quietName || 'a scheduled task'}" started (held to that task's rule)`); } schedDone = null; unaskedHow = ''; staleStreams(); shown = false; said = []; usedWords = 0; tool = null; drop = false; held = false; begun = false; live = true; J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); tools = []; sendTools(); return; }
    if (ev.k === 'tool') {
      const fp = String((ev.input || {}).file_path || ''), cmd = String((ev.input || {}).command || '');
      if (/^(Write|Edit|MultiEdit)$/.test(ev.name) && J.isDisplayPath(fp)) shown = true;
      if (/^Bash$/.test(ev.name) && /tools[\\/](?:quotes|weather|fpl|budget|matches|ambient|cartwatch)\.py/i.test(cmd)) shown = true;
      if (/pages\.py["']?\s+(?:show|find|big|more)\b/i.test(cmd)) shown = true;         // (a page he brings up again is the page of this answer)
      tool = { name: ev.name, input: ev.input, at: Date.now() };
      if (!silent) { const st = L.statusOf(ev.name, ev.input); J.setStatus(st); noteTool(L.toolKind(ev.name, ev.input)); if (st) J.emit('work:step', st); }
      return;
    }
    if (ev.k === 'end') {
      J.log('turn: end');
      drop = false; held = false; live = false; begun = false;      // a stop, a cut-in or a "wait" silenced that turn only
      tool = null; J.s.turnOpen = false; J.setThinking(false); J.setStatus(''); tools = []; sendTools();
      J.emit('turn:end');
      shown = false; up = false; carry = [];             // (what comes by itself after it has its own page)
      stirred = false;
      // (a scheduled request's silence ends with its own turn: a helper's report after it is said or queued like any
      // other. It used to last until their next request, and every report in between was swallowed.)
      if (quiet) quietEnd = { at: Date.now(), name: quietName };
      quiet = false;
      if (reportOpen) {
        const ro = reportOpen; reportOpen = null;
        said = []; usedWords = 0; shown = false; quiet = ro.q; quietName = ro.name; told = false;
        unasked = false; unaskedHow = ''; owedTurn = true; askedAt = Date.now();
        J.s.turnOpen = true; J.s.turnOpenAt = Date.now();
        // (if the answer was given inside the report's turn after all, nothing follows: the next thing by itself is a report again)
        const mark = askedAt;
        const tm = setTimeout(() => { if (askedAt === mark && owedTurn && lastStir < mark) { owedTurn = false; owed = Math.max(0, owed - 1); unasked = owed <= 0; J.s.turnOpen = false; J.setThinking(false); } }, 25e3);
        if (tm.unref) tm.unref();
        return;
      }
      // whatever comes after this without a new request comes by itself (a helper reporting back): the harness does
      // not announce such a turn when it streams, so this is where it is known (review, 1 Dec 2026)
      // ...unless a request of theirs is still unanswered: it was made while a helper's report was being written, and
      // the turn that comes next is its answer (9 Dec 2026: that answer was put in the queue as the helper's report)
      if (owedTurn) { owed = Math.max(0, owed - 1); owedTurn = false; }
      if (Date.now() - askedAt > 120e3) owed = 0;
      unasked = owed <= 0; unaskedHow = '';
      return;
    }
    if (ev.k !== 'text' || (silent && !ev._late)) return;
    if (hkAsked && Date.now() - hkAsked < 15 * 60e3 && /^\W*done\W*$/i.test(String(ev.text || ''))) return;   // (the housekeeping's own last word)
    // A turn nobody asked for that failed at the usage limit (a routine in the mind, a helper's report): the app is
    // told (features/models/usage.js, through the harness) and nothing is said; a routine that had done nothing yet is given
    // back to the schedule, to run after the reset. (15 Dec 2026: a routine's was filed as its "result", so the limit
    // stayed unknown and the next routine was sent into it; a report's was said, "is still out until", every time.)
    const failedTurn = ev.final && !ev.partial && !ev._late && (!!ev.err || /^\s*API Error\b/i.test(String(ev.text || '')));
    if (failedTurn && (quiet || unasked || ev._unasked) && !reportOpen && J.harness && J.harness.handleError(ev.text, ev.err || '', { asked: false })) {
      J.log(`not said (the usage limit, and nobody asked): ${quiet ? `"${quietName || 'a scheduled task'}"` : 'a turn that came by itself'}`);
      if (quiet && quietName) J.emit('routine:limited', { name: quietName, clean: tool === null });
      J.s.turnOpen = false; J.setThinking(false);
      return;
    }
    // (19 Dec 2026: the report of a scheduled task's helper is held to that task's rule where its turn opens, above.
    // Five rounds that day its turn came with no opening at all, straight after the helper finished: each "nothing
    // needs you" went into the queue and was offered aloud later. The same rule here, when nothing was asked since.)
    if (!quiet && !ev._late && schedDone && Date.now() - schedDone.at < SCHED_REPORT && askedAt < schedDone.at) {
      quiet = true; quietName = schedDone.name; told = false; schedDone = null;
      J.log(`the report of a helper that "${quietName || 'a scheduled task'}" started, with no turn of its own (held to that task's rule)`);
    }
    if (quiet && !ev._late) { quietText(ev); return; }          // (what waited for a pause is said, whatever ran since)
    // Something that comes by itself (a helper's report, the briefing it built) while he is in the middle of talking
    // with Assistant about something else waits for a pause: it is not said on top of that conversation.
    // (1 Dec 2026, 22:12: the briefing was presented between "keep an eye on it" and its answer.)
    const byItself = (unasked || reportOpen || ev._unasked) && !ev._late;
    // With the queue (mind/tray.js): busy with them in any way (talking, an answer, an overview they are going
    // through), the whole report is kept there with its page and offered in one question; a sentence or two with
    // no page waits for a pause as before. Not busy: said now, and the pages its helper wrote come up with it.
    // (8 Dec 2026: the briefing was announced a hundred seconds late, after they had gone through half of it.)
    if (byItself && J.tray) {
      if (!unaskedHow) { unaskedHow = Date.now() - heardAt < MID_TALK || J.tray.busy({ turn: false }) ? 'hold' : 'say'; }
      // (whose pages come up is decided by the whole report, not its first words: "All sorted." named nobody)
      if (unaskedHow === 'say' && ev.final) J.tray.attach(ev.text);
      if (unaskedHow === 'hold') {
        if (ev.partial) return;
        if (!ev.final) { heldNotes.push(String(ev.text || '')); return; }
        const wc = (x) => String(x).trim().split(/\s+/).length, longest = heldNotes.slice().sort((x, y) => wc(y) - wc(x))[0] || '';
        if (wc(longest) > 25 && wc(longest) > wc(ev.text)) ev.text = `${longest.trim()}\n\n${String(ev.text).trim()}`;
        heldNotes = [];
        const how = J.tray.add(ev);
        if (how === 'nothing') return;                           // (it says nothing needs them: no item, and not said at a pause)
        if (how) return;
        ev._unasked = true; late.push(ev); J.log(`held until a pause (he is mid-conversation): ${String(ev.text).replace(/\s+/g, ' ').slice(0, 80)}`);
        return;
      }
    } else if (byItself && Date.now() - heardAt < MID_TALK) {
      if (ev.partial) return;                      // (not said piece by piece either: the whole of it comes with its end)
      if (ev.final) { ev._unasked = true; late.push(ev); J.log(`held until a pause (he is mid-conversation): ${String(ev.text).replace(/\s+/g, ' ').slice(0, 80)}`); return; }
      return;                                      // (its working notes between tools are not said at all)
    }
    if (ev.partial) { refused = false; streamPart(ev); return; }
    // A turn the session could not make: known by the harness's own mark (ev.err) or, from a harness that has none,
    // by its "API Error" line. Never by the words of an answer: 11 Dec 2026, an answer that mentioned a limit was
    // replaced by "Claude has hit its usage limit", and a login that had run out was read out as the answer.
    const isErr = !!ev.err || /^\s*API Error\b/i.test(ev.text);
    if (isErr && J.harness && J.harness.handleError(ev.text, ev.err || '', { asked: !(unasked || ev._unasked) })) { J.s.turnOpen = false; J.setThinking(false); return; }
    if (isErr) {                                    // a failed call: say it like a person, retry once
      J.log(`harness error${ev.err ? ` (${ev.err})` : ''}: ${String(ev.text).slice(0, 120)}`);
      J.s.turnOpen = false; J.setThinking(false);
      // (their own request always gets its line; a turn nobody asked for says it once in a while)
      if (ev.err && FAIL_LINES[ev.err]) { mindFailed(ev.err, !(unasked || ev._unasked)); return; }
      const last = J.lastRequest();
      // Asked again by itself only when that cannot do anything twice: the turn that failed was their request, and
      // it had used no tool and said nothing yet. (A helper's report that failed re-asked a request ten minutes old.)
      const clean = owedTurn && !unasked && tool === null && said.length === 0;
      if (clean && last.text && Date.now() - lastRetryAt > 120000 && Date.now() - last.at < 600000) {
        lastRetryAt = Date.now();
        J.say('Lost the connection for a second. Trying again.', { interrupt: false });
        setTimeout(() => J.sendRequest(last.text), 3000);
      } else J.say(J.harness ? J.harness.errorLine(ev.text) : "I can't reach my session right now.", { interrupt: false });
      return;
    }
    refused = false;
    up = false;
    if (ev.final && !(ev._asked && ev._nopage)) { lateNow = !!ev._late; try { J.emit('reply:final'); } finally { lateNow = false; } }   // the page held back while he worked appears now
    const st = takeStream(ev.id);                 // what was already said of this block while it was being written
    const record = (rest) => { if (st && (st.said.length || rest)) J.emit('said', { text: [...st.said, rest].filter(Boolean).join(' ') }); };
    // (...unless it was a "wait" said over a reply still being written: that holds until the reply's turn ends, see J.turn.hushed)
    if (drop && !held && dropAt && askedAt < dropAt && Date.now() - dropAt > 8000) drop = false;      // (no request followed that cut-in: it is over)
    if (drop) { record(''); J.log(`not spoken (he cut in): ${String(ev.text).slice(0, 80)}`); return; }
    // (26 Dec 2026: what he says he is doing, left out, was written nowhere. By its length, never its words.)
    if (!ev.final && (settings.stream === false || L.isQuiet())) {
      record('');
      J.log(`not said (${L.isQuiet() ? 'quiet mode' : 'saying what he is doing is off'}): a narration of ${String(ev.text || '').trim().split(/\s+/).length} words`);
      return;
    }
    // (a narration whose first paragraph was said as it came: that paragraph, whole; otherwise the usual rule)
    const cut = st ? st.seen : sees(), src = cut ? ANSWER.bare(ev.text) : String(ev.text), drawnLater = !ev.final && ANSWER.rich(ev.text) && sees();
    let t = cleanForSpeech(!ev.final && ((st && st.n) || drawnLater) ? spokenPart(src.split(cut ? ANSWER.LEAD : PARA_RX)[0], !!(st && st.n)) : spokenPart(src, ev.final));
    // (the stream took the line before a list for a sentence of its own: here too, or the list's first item is lost)
    if (st && st.n && cut && ev.final) {
      const p = cleanForSpeech(spokenPart(src.split(ANSWER.LEAD)[0], true)).replace(/[.!?:;,]+$/, '');
      if (p && t.startsWith(p) && !/^[.!?]/.test(t.slice(p.length))) t = `${p}. ${t.slice(p.length).replace(/^[:;,\s]+/, '')}`.trim();
    }
    if (drawnLater) carry.push(String(ev.text));
    if (!worded(t)) { record(''); if (ev.final && carry.length + ANSWER.rich(ev.text) && !shown && !up && sees()) putUp(ev); return; }
    // an overview just started: he says its headline and asks where to dig in; the rest waits for its topic
    const head = ev.final && J.explore ? J.explore.claim(t) : null;
    if (head) t = head;
    const followed = !head && ev.final && J.explore ? J.explore.follow(t) : false;           // he talks about one of its topics: it opens
    // (review, 1 Dec 2026: this was an "else" after the line above, which is always taken: no finished answer was
    // ever cut to its length, only the sentences said while it was being written)
    // (15 Dec 2026: less what this reply has already said before this block, never less than the answer's floor; and
    // a cut is written down, in numbers, and told to the mind with its next request: see request:compose below)
    const info = {}, before = ev._asked || ev._late ? 0 : st ? st.used : usedWords;
    // (26 Dec 2026: ...and not while a question waits for their yes. A request to play something was held for their
    // yes; two seconds later its reply was cut from 37 words to 14, and by all that followed the question was in
    // what the cut took. Their yes, which counts once a line of the reply was said after the question was noted
    // (mind/requests.js, askSpoken), would have been a yes to a question nobody heard. Read now: the held command
    // is otherwise seen at the next second, engine/guard/asks.js.)
    const written = t;
    // (never over an overview he is going through, a walkthrough, or a report they asked the queue for: those have their page)
    const seen = !head && ev.final && !ev._asked && !followed && !J.walkthroughActive() && !(J.explore && J.explore.active && J.explore.active()) && (st ? st.seen : sees());
    const tldr = seen && !L.wantsAll(asked()) ? ANSWER.lead(src, (x) => cleanForSpeech(spokenPart(x, true))) : null;
    if (tldr) t = tldr;
    if (!head && ev.final && !J.walkthroughActive()) t = L.shorten(t, ev._asked ? 'explain it in full' : asked(), ev._asked ? QUEUE_CHARS : settings.maxChars, ev._asked ? { info } : { page: st ? st.page : shown, unasked: (unasked || !!ev._unasked || catching), used: before, seen, info });   // a walkthrough is narrated in full
    // (the closing question comes after what was left out: heard up to the line before it, and the question)
    if (tldr && !info.cut) { const ss = L.sentences(t), q = ss.length > 1 && /\?["')\]]?$/.test(ss[ss.length - 1]); Object.assign(info, { cut: true, from: L.wordsOf(written), to: L.wordsOf(t), asked: q, upTo: ss[ss.length - (q ? 2 : 1)] || '' }); }
    if (info.cut && waitingAsk(J)) { info.cut = false; t = written; J.log(`not shortened (a question waits for his yes): ${info.from} words said, where ${info.to} would have been`); }
    // (also what is never said: a table, code, the heading he gave it)
    if (!info.cut && (carry.length || ANSWER.mute(ev.text) || /^\s{0,3}#{1,4}\s/.test(ev.text)) && seen && !catching && !shown && !up) putUp(ev);
    if (info.cut) {
      J.log(`shortened ${info.from} to ${info.to} words${before && !ev._asked ? ` (${before} said before it in this reply)` : ''}${info.cautions ? `; ${info.cautions} caution-shaped sentence${info.cautions === 1 ? '' : 's'} among what was not said` : ''}`);
      const drawn = seen && !catching && !shown && !up && putUp(ev);
      if (!ev._asked) cutTold = { upTo: noTags(info.upTo || ''), asked: !!info.asked, at: Date.now(), drawn };
    }
    const whole = ev.final && !info.cut;           // (said whole: the note of an earlier cut is no longer of "your last reply")
    // he read out a pile of facts without showing them: the next request is reminded
    if (ev.final && !shown && L.factHeavy(t)) { nudge = true; J.log('reply read out facts without a display page'); }
    if (st && st.n && !head) {
      // its first sentences were said while it was written: what is left is what follows them, in order (never a
      // guess by likeness: a cut-off copy of a sentence already said in full would pass as new)
      t = unsaid(L.sentences(t).slice(st.n).join(' '), st.base, ev.final && !st.said.length);
      record(t);
      // (its last sentence was said the moment the block ended, streamPart, 15 Dec 2026: it is not said again, and
      // everyone else is told what they were told when it was said from here)
      const all = [st.late ? st.late.text : '', t].filter(Boolean).join(' ');
      if (ev.final ? all : t) J.emit('reply', { text: ev.final ? all : t, final: !!ev.final });   // (narration: 'reply' went out as it was said)
      if (!ev.final && all && st.late && st.late.alone) J.emit('work:narration', all);
      if (whole && all) uncut('a later reply was said whole');
      if (!t) return;
      J.log(`${ev.final ? 'reply' : 'narration'}: ${t}`);
      spoke(t);
      J.say(t, { interrupt: false, part: true });               // (already in the record, with the rest of its block)
      return;
    }
    record('');
    // (what they asked the queue for is said as it stands: brought back ten minutes after it was cut off, every
    // sentence of it had "been made already", and only its first was said)
    if (ev._asked) said.push(...L.sentences(t)); else t = unsaid(t, said, ev.final);
    if (!t) return;
    if (!ev.final && J.front && J.front.covers(t, true)) { J.log(`not said twice (${J.front.coveredBy ? J.front.coveredBy() : 'the first word'} covered it): ${t}`); return; }
    J.emit('reply', { text: t, final: !!ev.final });
    if (!ev.final) J.emit('work:narration', t);
    J.log(`${ev.final ? 'reply' : 'narration'}: ${t}`);
    if (whole) uncut('a later reply was said whole');
    spoke(t);
    J.say(t, { interrupt: false, mind: true });
  });
  // the whole of an answer on their screen. (A page he wrote for it himself is the better one, and stays.)
  function putUp(ev) {
    const theirs = !(unasked || ev._late || ev._unasked), all = [...carry, ev.text].join('\n\n').split('\n').map((l) => (hasTags(l) ? l.match(/^\s*/)[0] + noTags(l) : l)).join('\n'); carry = [];         // (his sounds are heard, not read)
    // (it may hold what others wrote, when he read some of that for it: then no word of it is taken for his own)
    let read = false; try { read = JSON.parse(require('fs').readFileSync(require('path').join(J.P.STATE, 'outside.json'), 'utf8')).some((x) => x.at * 1000 >= askedAt); } catch {}
    try { J.showNow('answer.html', (read ? '<!--assistant-inert-->' : '') + ANSWER.page(all, theirs ? J.s.lastUserText : '')); } catch (e) { J.log(`answer page: ${e.message}`); return false; }
    shown = true; J.log('the whole answer is on the screen');
    return true;
  }
  // ---- a text block still being written (a streaming harness, claude-code/stream.js): each sentence of its first
  // paragraph is said the moment it is complete, so he starts talking while the rest of the answer is still being
  // written. He says exactly what he would have said of the finished block, only sooner: the same sentences, the same
  // length limit for the question asked (never past where the finished answer would be cut), nothing of a list, a table
  // or code. The finished block then goes the usual way above, which says what is left. Not when an overview or a
  // walkthrough will present the answer (its own lines are said then), not in quiet mode, not after he cut in.
  const QUEUE_CHARS = 1100;        // a queued report they asked for: as written (about a minute of speech at most; its page has the rest)
  const PARA_RX = /\r?\n\s*\r?\n/;
  const streams = new Map();     // block id -> { n: sentences handled, said: [what was spoken], base: what had been said before it }
  let finished = new Set();      // blocks that are over: a late piece of one is never said
  // markdown that is still open at the cut would be read out as text: a code span, a link
  const halfWritten = (raw) => (raw.match(/`/g) || []).length % 2 === 1 || /\[[^\]]*$/.test(raw) || /\]\([^)]*$/.test(raw);
  function streamPart(ev) {
    if (finished.has(ev.id) || drop || quiet || settings.stream === false || L.isQuiet()) return;
    if (/^\s*API Error\b/i.test(ev.text)) return;                 // an error is said like a person, when it is whole
    if ((J.heldOverview && J.heldOverview()) || (J.walkthroughActive && J.walkthroughActive())) return;
    let st = streams.get(ev.id);
    const seen = st ? st.seen : sees(), src = seen ? ANSWER.bare(ev.text) : String(ev.text);
    if (seen && /^\s{0,3}#{1,4}(?:\s|$)/.test(src)) return;         // (only its heading so far)
    const paras = src.split(seen ? ANSWER.LEAD : PARA_RX), first = paras[0];
    if (halfWritten(first)) return;
    if (!st) { st = { n: 0, said: [], base: said.slice(), used: usedWords, page: shown, seen }; streams.set(ev.id, st); }   // (used: the words of this reply before this block)
    const all = L.sentences(cleanForSpeech(spokenPart(first, true)));
    // The last one may still be growing, unless the block is over (ev.whole, claude-code/stream.js). 15 Dec 2026: a
    // sentence written before a tool call ("Let me look at the disk.") was held back as "still growing" until the
    // block's own event, which comes only when the call has been written out, some hundreds of ms later. It is said
    // now. What the block's event does with it is unchanged but for the saying (st.late, see there): the same
    // 'reply', 'work:narration' and record. Not here, and so as before: a line the first word may have covered (only
    // the block's event knows whether it is narration), and a narration too long to be said at all.
    const lastNow = !!ev.whole && paras.length === 1 && all.length > 0 && (st.n > 0 || !!spokenPart(first, false));
    const done = paras.length > 1 || lastNow ? all : all.slice(0, -1);
    const upTo = Math.min(done.length, L.fits(all, asked(), settings.maxChars, { page: st.page, unasked: unasked || catching, used: st.used, seen: st.seen }));
    for (; st.n < upTo; st.n++) {
      const late = lastNow && st.n === all.length - 1;
      if (late && st.n === 0 && J.front && J.front.covers(done[st.n], true)) break;     // (left to the block's own event, which knows)
      const s = unsaid(done[st.n], st.base);
      if (late && !s && !st.said.length) break;                    // (an answer is never left with nothing: its own event sees to that)
      if (!worded(s)) continue;
      st.said.push(s);
      if (late) st.late = { text: s, alone: st.n === 0 };
      // (the first word already said it, a second ago: mind/front.js)
      if (st.n === 0 && J.front && J.front.covers(s)) { J.log(`not said twice (${J.front.coveredBy ? J.front.coveredBy() : 'the first word'} covered it): ${s}`); continue; }
      J.emit('reply', { text: s, final: false });
      if (!late) J.emit('reply:part', s);                           // (the block's own event tells of its last sentence, as before)
      J.log(`stream: ${s}`);
      spoke(s);
      J.say(s, { interrupt: false, part: true });
    }
  }
  // the block is complete: its state is handed to the path above, once
  function takeStream(id) {
    if (id === undefined) return null;
    const st = streams.get(id) || null;
    streams.delete(id); finished.add(id);
    if (finished.size > 400) finished = new Set([...finished].slice(-200));
    return st;
  }
  // a block that never got its end (the request was stopped, or a new one came): what was said of it goes into the
  // record as one line, and nothing more of it is said
  function staleStreams() {
    for (const [id, st] of [...streams]) { streams.delete(id); finished.add(id); if (st.said.length) J.emit('said', { text: st.said.join(' ') }); }
  }
  J.on('turn:end', staleStreams);
  J.on('request', staleStreams);
  // "stop": nothing more of that answer is said, whatever the harness still hands over (23 Nov 2026: a streaming
  // session's interrupted sentence arrived after the stop and was spoken); it ends with that turn, or the next request
  // (15 Dec 2026, review: `live` and `begun` were cleared only by the turn's 'end'. A stopped turn has none in
  // terminal mode, and a session that dies in the middle of a reply has none either: the turn stayed "being written"
  // for fifteen minutes, a "wait" or "enough" said in that time held it, and the next helper's report was "not spoken
  // (he cut in)": neither said nor queued. A stop and a lost session end the turn here as its 'end' would.)
  J.on('cancelled', () => { staleStreams(); stirred = false; reportOpen = null; dropAt = 0; held = false; live = false; begun = false; uncut('he stopped it'); drop = true; setTimeout(() => { if (!J.s.turnOpen) drop = false; }, 6000); });
  J.on('session:lost', () => { staleStreams(); live = false; begun = false; if (held) { held = false; drop = false; } });
  J.on('request:compose', (req) => {
    // The end of his last answer was cut for length (shorten, above): the mind wrote it and believes it was said.
    // Told once, in a clause, with his next own words (as for a line that was never said, voice/speech.js).
    const own = !String(req.text || '').startsWith('[') || /^\[\S+ (?:cut you off|said this|added this)\b/.test(String(req.text));
    if (cutTold && !req.quiet && own) {
      const c = cutTold; cutTold = null;
      const upTo = c.upTo.replace(/[\[\]"]/g, '').replace(/\s+/g, ' ').trim().slice(-80);
      if (c.drawn) { if (upTo && Date.now() - c.at < 30 * 60e3) req.prefix.push(`[Of your last reply they heard up to "${upTo}"; the whole of it is on their screen. Do not say it again.]`); }
      else if (upTo && Date.now() - c.at < 30 * 60e3) req.prefix.push(`[Your last reply was cut for length: they heard it up to "${upTo}"${c.asked ? ' and then its closing question' : ''}, NOT what came after that.]`);
    }
    if (nudge) { nudge = false; req.prefix.push(`[Note: your last reply read out several figures with nothing on screen. ${J.P.person().He} prefer${J.P.person().s} to see facts: when this answer has numbers, a list or a comparison, put them on a display page and speak only the verdict.]`); }
  });

  // he spoke to Assistant while Assistant was talking: "Hey Assistant" only pauses (he is often adding to the request);
  // cutting in drops the rest of that reply
  // (the flag is that answer's: when what they said was handled here with no request, "not now" to an offer, "wait",
  // it ends by itself, or the next helper's report, minutes later, was "not spoken (he cut in)" and lost)
  J.on('addressed', ({ barge }) => {
    // (15 Dec 2026: the mind was told "you were saying" with the last piece handed to the voice, which is the last
    // one QUEUED: with three sentences waiting it quoted one he had not begun. mind/place.js knows the sentence
    // that was playing: what is quoted is what was heard, up to and with that sentence. cutOff stays what it was,
    // for going on after a cut-in that was not theirs.)
    if (barge) {
      drop = true; dropAt = Date.now(); cutOff = J.lastSpoken(); cutHeard = '';
      cutWas = cutTold; uncut('he cut in: that note is the one he gets');          // (given back if it was not him, below)
      const at = J.place && J.place.cutNow && J.isSpeaking() ? J.place.cutNow('they spoke') : null;
      if (at && !at.none && at.rest) {
        const heard = L.sentences(at.done), playing = L.sentences(at.rest)[0] || '';
        let q = playing;
        for (let i = heard.length - 1; i >= 0 && q.length + heard[i].length + 1 <= 300; i--) q = `${heard[i]} ${q}`;
        cutHeard = q;
      }
    }
    J.hush();
  });
  // ...but it was not him (a noise, another voice): pick up where Assistant stopped, once
  J.on('barge:false', () => {
    if (!cutOff) return;
    // (from the sentence that was cut, when the voice said how far it was, mind/place.js: it used to start the line again)
    const at = J.place && J.place.last ? J.place.last() : null;
    const resume = (at && at.rest) || cutOff; cutOff = ''; cutHeard = ''; drop = false; held = false;
    if (cutWas && !cutTold) cutTold = cutWas;
    cutWas = null;
    J.tellEar('bargecool 20');                     // for a while only his voiceprint can cut Assistant off
    if (resume === resumed) J.log(`false cut-in again, not repeating: ${resume.slice(0, 60)}`);
    else { resumed = resume; J.log(`false cut-in, resuming: ${resume.slice(0, 80)}`); J.say(resume, { interrupt: false, mind: true }); }
  });

  J.turn = {
    reset: () => { drop = false; held = false; },
    // "wait", "hold on", "enough" (mind/requests.js HUSH_RE, ears/ear.js onStop). 15 Dec 2026, speech review: the
    // word emptied what was waiting to be said and no more, so a reply still being written went on with its next
    // sentence a moment later; and when the word came as a cut-in, the silence ran out after eight seconds (above)
    // with the reply still arriving. It now holds for the rest of that reply: until its turn ends, or he asks for
    // something (a request, a stop), whichever is first. Only for a reply that is being written now and has begun
    // to be said: a "wait" over "On it." or over an answer already written takes nothing that is yet to come,
    // and with no turn open nothing is held, so what comes by itself later is said (the eight seconds' own reason).
    hushed: () => {
      uncut('he said wait');
      // (a turn whose end never came, a session that died, is not open for ever: fifteen minutes, as mind/requests.js)
      const open = (live && Date.now() - lastStir < 15 * 60e3) || (J.s.turnOpen && Date.now() - (J.s.turnOpenAt || 0) < 15 * 60e3);
      if (!open || !begun) return false;
      drop = true; dropAt = Date.now(); held = true;
      J.log('he said wait: nothing more of this reply is said');
      return true;
    },
    dropped: () => drop,
    takeCutOff: () => { const c = cutHeard || cutOff || ''; cutOff = ''; cutHeard = ''; return c; },
    currentTool: () => tool,
    silence: (on, why) => { silent = !!on; if (why === 'asked') hkAsked = Date.now(); else if (on) hkAsked = 0; },
    quiet: () => quiet && !told && !lateNow,                                // a quiet request that has nothing to tell: its pages are not shown
    // what a routine run beside the conversation came to (mind/side.js): said, kept or noted like any quiet request's
    deliver: (name, text, review = false) => { const was = [quietName, told, reviewing]; quietName = String(name || ''); reviewing = review; delivering = true; try { quietText({ final: true, text: String(text || '') }); } finally { delivering = false; quietName = was[0]; told = was[1]; reviewing = was[2]; } },
    // a routine run beside the conversation read what it needs (mind/side.js): the end of an outage, if there was one
    reachable: (name) => cameBack(String(name || '')),
    kept: () => { aged(); return kept.slice(); },
    takeKept,
  };
  J.unsaid = unsaid;
  J.toolsNow = toolsNow;
};
module.exports.unheard = unheard;
