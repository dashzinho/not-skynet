// What the harness does with a request ('harness' events, see harnesses/README.md), turned into what he hears and
// sees: narration lines before tool calls, the answer (shortened to what the question deserves), errors said like a
// person, the tools orbiting the orb, and nothing at all when he cut in or for housekeeping requests.
// Offers J.turn: { reset(), hushed(), overtaken(), silenced(), dropped(), takeCutOff(), currentTool(), silence(on) }, J.unsaid(text), J.toolsNow().
'use strict';
const { cleanForSpeech, sameSentence, spokenPart, noTags, hasTags } = require('../engine/settings/text');
const SIDE = require('./side');
const ANSWER = require('../../features/screen/answerpage');

// Is there anybody to say it to? '' when there is, otherwise why not: night | quiet | busy | away | muted | waiting | talking.
// (15 Dec 2026, a week of logs: what a routine found, a watch that came true, "I missed ..." and "my login has
// expired" were each said the moment they arose, each by its own rule, and none of the four asked whether he was in
// the room: the line went into an empty room and was filed as said; the login line had no night either, so a failure
// at ten past three was spoken at ten past three.) One rule for everything Assistant says without being asked; a line it
// stops takes the way such a line always took when it could not be said: kept, and on his phone meanwhile.
//   there: something typed or moved in the last five minutes (features/presence/notify.js), or a request of his in that time
//          (he talks from across the room and touches nothing)
//   late:  a line he is waiting for (a watch he set) may still be said at night if he talked to Assistant in the last
//          half hour
//   waiting: they asked him to wait, and have said nothing since (mind/requests.js)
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
  if (J.toldToWait && J.toldToWait()) return 'waiting';
  if (waitingAsk(J) || (J.isSpeaking && J.isSpeaking()) || (J.speechEndedAt && Date.now() - J.speechEndedAt() < JUST_SAID)) return 'talking';
  return '';
}

module.exports = function replies(J) {
  const L = J.L, settings = J.settings;
  const STALL_RE = /^(?:bear with me|one moment|just a moment|give me a (?:moment|second|sec)|hang on|hold on|one sec(?:ond)?|working on it|still (?:on it|working on it))[.!]?$/i;
  const SCREEN_RE = /^(?:the )?(?:rest|details?|full (?:list|details|answer)|everything else) (?:is|are) on (?:the )?(?:screen|display|terminal)[.!]?$/i;
  const stallSaid = new Map();   // stall phrase -> last time said: the same stock stall never twice in an hour
  let said = [], tool = null, shown = false, cutOff = '', resumed = '', silent = false, lastRetryAt = 0, tools = [];
  // Said short, shown in full (30 Dec 2026): what he writes after his first lines is not said but put on their screen by the
  // app, when they can see it (features/screen/answerpage.js). up: a page came up with this very answer; carry: a list or a
  // table he wrote before a tool call, which would otherwise be neither said nor shown.
  let up = false, carry = [];
  // (they are not at it, mind/situation.js: what is shown is there when they are back, and does not reach them now)
  const away = () => !!(J.awayFromScreen && J.awayFromScreen());
  const sees = () => !!(J.showNow && J.screenSeen && J.screenSeen());
  J.on('display:shown', () => { up = true; });
  // catching: they are being brought up to date (features/presence/catchup.js): a thing at a time, whatever they asked for hours
  // ago, beside the page that is up already
  let reporting = false;                          // (a job's report handed to him to tell: mind/tray.js, bring. Its length is its own, not that of what they asked last)
  let catching = false, opening = false;          // (opening: his first words when they come in are two or three sentences, presence.js; the things after it get 45 words: at 30 the second sentence went, and that is the one with what he makes of it)
  const allOfIt = () => catching && !!(J.catchUpWhole && J.catchUpWhole());          // (they asked for all of one kind, presence/catchup.js)
  // (a report for somebody who is not at the screen: what it leaves out is heard nowhere else)
  const brief = () => (allOfIt() ? 0 : opening ? 55 : catching ? 45 : reporting ? (away() ? L.WHOLE_WORDS : 45) : 0);
  const room = (self) => brief() || (self && away() ? L.WHOLE_WORDS : self);
  // ("Oh, lovely." over a long tale he was asked for: he goes on with it, and it was cut to forty words as if they had asked for
  // nothing. What they said tells little, and is misheard: what he says next tells it, the same tale or something else.)
  let whole = '', tale = null;
  const RARE = (t) => new Set((String(t || '').toLowerCase().match(/[\p{L}]{6,}/gu) || []).filter((w) => !/^(?:before|around|through|always|should|people|because|little|really|another|without|something|anything|nothing|someone|tonight|tomorrow|morning|evening)$/.test(w)));
  const asked = (text) => (catching || reporting ? '' : whole && (!tale || [...RARE(text)].filter((w) => tale.has(w)).length >= 3) ? whole : J.s.lastUserText);
  // (their short answers while he goes through it belong to it; a question or a request of theirs ends it: L.reacts)
  let catchAt = 0;
  J.on('request', (r) => {
    const t = String((r && (r.raw || r.text)) || '');
    // (their own words, never the app's note around them, which may say "go on" or quote what they asked before)
    const own = String(J.s.lastUserText || '');
    // (a short question too, "Is the fox friendly?": whether what he says next is the tale is told by its own words, asked() above)
    const on = whole && /\bcut you off while\b/.test(t) && !L.wantsOther(own) && L.wordsOf(own) <= 8;
    // (something added while he works on it: what they asked for is still the long version)
    const added = whole && /^\[\S+ said this while\b/.test(t) && !L.wantsOther(own);
    tale = on && !L.wantsAll(own) ? new Set([...(tale || []), ...RARE((t.match(/"[^"]*"/g) || []).join(' '))]) : null;
    whole = L.wantsAll(own) ? own : on || added ? whole : '';
    if (!(J.s.turnOpen && unasked)) carry = [];               // (a report still being written keeps its list)
    catching = /^\[They (?:have just (?:come back|called you)|said nothing to that)/.test(t) || (catching && Date.now() - catchAt < 5 * 60e3 && L.reacts(t));
    reporting = /^\[What you set going has come back\b/.test(t);
    if (catching) catchAt = Date.now(); opening = catching && t.includes('this first turn opens it');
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
  // reply has been said.
  // mute: why nothing more of the reply being written is said. '' | 'cut' they talked over him | 'wait' "wait", "enough"
  // (J.turn.hushed below) | 'stop' a stop | 'words' they corrected it, and the session has not read that yet ('read',
  // claude-code/stream.js) | 'away' called away from the work, as his mind marked: only the word back to that is said (J.calledAway,
  // mind/situation.js). never: { text, at } of a reply they talked over, or were not there for: not one word of it was said.
  // heldBack: { ev, st, at } an answer that was finished in a cut-in which may be a noise ('barge:false' says the rest of it)
  let live = false, begun = false, mute = '', muteAt = 0, never = null, heldBack = null;
  const setMute = (why) => { mute = why; muteAt = Date.now(); }, unread = () => mute === 'words' || mute === 'away', calledAway = () => !!(J.calledAway && J.calledAway());
  let cutBlocks = new Set();                    // the blocks they cut off: the rest of one can still arrive, and is not said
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
      const warning = `${name} could not read what it needs${SIDE.plainly(lost)}, so its "nothing new" cannot be trusted right now.`;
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
    tellOrKeep(line, 0);
  }
  // since: when a line that is not kept was first tried (below)
  function tellOrKeep(line, since) {
    // (15 Dec 2026: and only when he is there to hear it, see unheard above: 13 of that week's lines were said to
    // an empty room and filed as said)
    const why = unheard(J), canSay = !why && J.s.earState === 'standby';
    if (since && Date.now() - since > 60e3) line = `What you need for ${L.theName(quietName.replace(/^Getting ready:\s*/, ''))} is ready.`;
    if (canSay) {
      told = true;
      J.emit('reply:final', { aside: true });                  // (its page, if it wrote one, appears with it; aside: not of the turn that may be open)
      J.emit('reply', { text: line, final: true, aside: true });
      J.log(`reply (scheduled, worth hearing): ${line}`);
      if (J.say(line, { interrupt: false }) !== false) { ledger(line, 'said'); return; }
    }
    // (something got ready for a moment that will have passed by their next request is not kept for it. 26 Dec 2026,
    // review: such a line that came while he was speaking, or just after, used to wait behind his voice; since
    // 'talking' keeps a line off it, it was thrown away. It is tried again when he has been quiet for a moment, or they are back from their
    // call, for ten minutes. The line counts the minutes until it begins: said late, it only tells what is ready.)
    if (/^Getting ready:/.test(quietName)) {
      if ((why === 'talking' || why === 'waiting') && Date.now() - (since || Date.now()) < 600e3) {
        const name = quietName, first = since || Date.now();
        const t = setTimeout(() => { const was = [quietName, told]; quietName = name; try { tellOrKeep(line, first); } finally { quietName = was[0]; told = was[1]; } }, why === 'waiting' ? 30e3 : JUST_SAID + 1000);
        if (t.unref) t.unref();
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
    if (why !== 'talking' && why !== 'waiting' && !/ could not read what it needs\b/.test(line) && J.notifyPhone && J.phoneAvailable && J.phoneAvailable()) { const name = quietName; J.notifyPhone(keep).then((ok) => { const i = kept.indexOf(keep); if (ok && i >= 0) { kept.splice(i, 1); saveKept(); } if (ok) { const was = quietName; quietName = name; ledger(line, 'phone'); quietName = was; } }); }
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
  // (what an EARLIER answer said is not looked at: leaving that out by likeness took parts of answers that were due)
  function unsaid(text, base = said) {
    const keep = [];
    for (const s of L.sentences(text)) {
      if (base.some((x) => sameSentence(x, s)) || SCREEN_RE.test(s)) continue;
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
  // owed: requests handed over that no turn has taken yet. The session's own events say when one does ('user' where a turn begins
  // with it, 'read' where they are read in a turn that runs: then all of them), never a clock. took: the open turn has taken one.
  let askedAt = 0, unasked = false;
  let owed = 0, took = false, heldNotes = [], theirs = false;      // theirs: the last request was words of theirs, not a note of the app's own
  J.on('request', (r) => { owed = J.s.turnOpen ? owed + 1 : 1; theirs = !!r && !r.quiet && SIDE.ownWords(r.raw || r.text); });
  J.on('session:ready', () => { owed = Math.min(owed, 1); });       // (only the last one asked meanwhile is sent)
  const works = (s) => { if (theirs && !quiet && J.tellEar) J.tellEar(`works ${s}`); };        // (what they add while he is at it belongs to it: ears/openconv.py, just)
  let lastStir = 0;
  let unaskedHow = '', lateNow = false;         // a turn nobody asked for: said now or held, decided once, at its first words
  const MID_TALK = 25e3, late = [];
  let heardAt = 0;
  J.on('heard', () => { heardAt = Date.now(); });
  const lateTimer = setInterval(() => {
    if (!late.length || Date.now() - heardAt < MID_TALK || J.s.thinking || J.s.turnOpen || J.isSpeaking() || J.s.earState !== 'standby' || (J.toldToWait && J.toldToWait())) return;
    const ev = late.shift(); ev._late = true;
    J.log('said now (the pause came)');
    J.emit('harness', ev);
  }, 2000);
  if (lateTimer.unref) lateTimer.unref();
  // A request made while a turn nobody asked for is being written (a helper's report): that turn stays the helper's until
  // it has read their words ('read'), or else the one after it is the answer. (9 Dec 2026, the second round of tests: the
  // report was said as the answer, and the answer went into the queue as the report.)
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
    if (unasked && stirred && Date.now() - lastStir < 180e3 && Date.now() - hkAsked > 3000) {
      reportOpen = quietOf(r);
      askedAt = Date.now(); J.s.turnOpen = true; J.s.turnOpenAt = Date.now();
      J.log('turn: a report is still being written; the answer comes after it');
      return;
    }
    const qo = quietOf(r);
    if (!qo.q) askedLast = Date.now();
    if (!(unread() && J.s.turnOpen)) mute = '';          // (a correction holds until the session has read it)
    said = []; usedWords = 0; tool = null; shown = false; begun = false; quiet = qo.q; quietName = qo.name; reviewing = qo.q && SIDE.isReview(qo.name, r.raw || r.text); told = false; J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); askedAt = Date.now(); unasked = false; unaskedHow = '';
  });
  // the request that waited behind a report has the turn from here
  function takeOver() {
    const ro = reportOpen, held = heldNotes.sort((a, b) => b.length - a.length)[0]; reportOpen = null;
    if (held && L.wordsOf(held) > 25 && J.tray) J.tray.add({ text: held, final: true });      // (the report itself, written before it read them: not lost)
    if (!unread()) mute = '';
    begun = false;
    said = []; usedWords = 0; shown = false; quiet = ro.q; quietName = ro.name; told = false; heldNotes = [];
    unasked = false; unaskedHow = ''; askedAt = Date.now();
    J.s.turnOpen = true; J.s.turnOpenAt = Date.now();
  }
  // a page appeared on the display during this answer, whatever wrote it (22 Nov 2026: the briefing written by a script
  // was not counted as shown)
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
    if (ev.k === 'turn') { unasked = stirred = true; took = false; lastStir = Date.now(); return; }      // (it begins by itself: what they ask from here on is answered when it has read it)
    // (their words were handed over: the report's turn is still the open one)
    if (ev.k === 'user' && reportOpen) { if (!ev.queued) { owed = Math.max(0, owed - 1); took = true; } return; }
    // (the harness's own work only: what the app says itself, a queued report, a line kept for a pause, is no turn)
    // (the backstop of J.turn.hushed, below: a "wait" holds for the rest of a reply that is being written. With
    // nothing written for two minutes and no request of his open, there is no such reply any more, whatever was
    // missed: what comes now is something else, and is said. 15 Dec 2026.)
    if (mute === 'wait' && (ev.k === 'tool' || ev.k === 'text') && Date.now() - Math.max(lastStir, muteAt) > HELD_MAX && !(J.s.turnOpen && Date.now() - (J.s.turnOpenAt || 0) < 15 * 60e3)) { mute = ''; live = false; begun = false; J.log('the "wait" is over: nothing of that reply came for two minutes'); }
    if ((ev.k === 'tool' || ev.k === 'text') && !ev._late) { lastStir = Date.now(); if (!live) { live = true; begun = false; } if ((unasked || reportOpen) && mute !== 'stop') stirred = true; }
    if (ev.k === 'user') { const mine = owed > 0 || (J.s.turnOpen && !unasked); if (!ev.queued) { owed = Math.max(0, owed - 1); took = mine; } if (mine) works(30); unasked = stirred = !mine; if (unasked) lastStir = Date.now(); heldNotes = []; J.log(`turn: open${unasked ? ' (not asked for just now)' : ''}`); if (unasked && schedDone && Date.now() - schedDone.at < SCHED_REPORT) { quiet = true; quietName = schedDone.name; told = false; J.log(`turn: the report of a helper that "${quietName || 'a scheduled task'}" started (held to that task's rule)`); } schedDone = null; unaskedHow = ''; shown = false; said = []; usedWords = 0; tool = null; if (!(unread() && ev.queued)) mute = ''; begun = false; live = true; J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); tools = []; sendTools(); return; }
    if (ev.k === 'read') {                                       // (all they said is answered in this turn, also when it began as a report)
      if (mute === 'words' && askedAt >= muteAt) mute = '';       // (not when they corrected it once more since)
      if (owed) { owed = 0; took = true; if (reportOpen) takeOver(); }
      return;
    }
    if (ev.k === 'tool') {
      if (!unasked) works(30);
      if (!unasked && !mute && calledAway()) { setMute('away'); J.log('they were called away: what the work comes to waits for them'); }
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
      if (!took && !unasked && owed && lastStir >= askedAt) owed--;      // (written for them by a harness that did not say it took it; else it is the end of a turn they stopped)
      took = false;
      if (!unasked) works(owed ? 15 : 3);                       // (another question of theirs is next)
      live = false; begun = false;
      if (!(ev.more && unread())) mute = '';               // a stop, a cut-in or a "wait" silenced that turn only
      tool = null; J.s.turnOpen = false; J.setThinking(false); J.setStatus(''); tools = []; sendTools();
      J.emit('turn:end', { more: !!ev.more });
      shown = false; up = false; carry = [];             // (what comes by itself after it has its own page)
      stirred = false;
      // (a scheduled request's silence ends with its own turn: a helper's report after it is said or queued like any
      // other. It used to last until their next request, and every report in between was swallowed.)
      if (quiet) quietEnd = { at: Date.now(), name: quietName };
      quiet = false;
      if (reportOpen) {
        takeOver();
        if (ev.more) { J.setThinking(true); return; }
        // (a harness that does not say what it has read: if the answer was given inside the report's turn after all, nothing
        // follows, and the next thing by itself is a report again)
        const mark = askedAt;
        const tm = setTimeout(() => { if (askedAt === mark && lastStir < mark) { owed = 0; unasked = true; J.s.turnOpen = false; J.setThinking(false); } }, 25e3);
        if (tm.unref) tm.unref();
        return;
      }
      // whatever comes after this without a new request comes by itself (a helper reporting back): the harness does
      // not announce such a turn when it streams, so this is where it is known (review, 1 Dec 2026)
      // ...unless a request of theirs is still unanswered: it was made while a helper's report was being written, and
      // the turn that comes next is its answer (9 Dec 2026: that answer was put in the queue as the helper's report)
      // (words of theirs that were queued behind this turn are next, and no 'user' announces them: they are at work on it still)
      if (ev.more) { if (!mute) whole = ''; said = []; usedWords = 0; unasked = false; unaskedHow = ''; J.s.turnOpen = true; J.s.turnOpenAt = Date.now(); J.setThinking(true); return; }
      unasked = !owed; unaskedHow = '';
      return;
    }
    if (ev.k !== 'text' || (silent && !ev._late)) return;
    for (let m; (m = MARK.exec(String(ev.text || ''))); ev.text = ev.text.replace(MARK, '$1')) for (const mark of m[2].toLowerCase().split(/, */)) {
      if (mark === 'whole') ev.meant = true;
      else if (mark && theirs && !quiet && !unasked && !reportOpen && !ev._late && J.understood) J.understood(mark);      // (never from a report or a note of the app's: a mail is no word of theirs)
    }
    if (mute === 'away' && !calledAway()) mute = '';              // (they are back)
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
    const byItself = (unasked || reportOpen || ev._unasked) && !ev._late && mute !== 'stop';      // (what is left of a turn they stopped is no report)
    // With the queue (mind/tray.js): busy with them in any way (talking, an answer, an overview they are going
    // through), the whole report is kept there with its page and offered in one question; a sentence or two with
    // no page waits for a pause as before. Not busy: said now, and the pages its helper wrote come up with it.
    // (8 Dec 2026: the briefing was announced a hundred seconds late, after they had gone through half of it.)
    if (byItself && J.tray) {
      if (!unaskedHow) { unaskedHow = Date.now() - heardAt < MID_TALK || J.tray.busy({ turn: false }) || J.tray.keeps() ? 'hold' : 'say'; }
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
    if (isErr && J.harness && J.harness.handleError(ev.text, ev.err || '', { asked: !(unasked || reporting || ev._unasked) })) { J.s.turnOpen = false; J.setThinking(false); return; }
    if (isErr) {                                    // a failed call: say it like a person, retry once
      J.log(`harness error${ev.err ? ` (${ev.err})` : ''}: ${String(ev.text).slice(0, 120)}`);
      J.s.turnOpen = false; J.setThinking(false);
      // (their own request always gets its line; a turn nobody asked for says it once in a while)
      if (ev.err && FAIL_LINES[ev.err]) { mindFailed(ev.err, !(unasked || reporting || ev._unasked)); return; }
      if (reporting) return;                                     // (the app tells the report itself)
      const last = J.lastRequest();
      // Asked again by itself only when that cannot do anything twice: the turn that failed was their request, and
      // it had used no tool and said nothing yet. (A helper's report that failed re-asked a request ten minutes old.)
      const clean = !unasked && tool === null && said.length === 0;
      if (clean && last.text && Date.now() - lastRetryAt > 120000 && Date.now() - last.at < 600000) {
        lastRetryAt = Date.now();
        J.say('Lost the connection for a second. Trying again.', { interrupt: false });
        setTimeout(() => J.sendRequest(last.text), 3000);
      } else J.say(J.harness ? J.harness.errorLine(ev.text) : "I can't reach my session right now.", { interrupt: false });
      return;
    }
    refused = false;
    up = false;
    if (ev.final && !(ev._asked && ev._nopage)) { lateNow = !!ev._late; try { J.emit('reply:final', worded(ev.text) ? undefined : { silent: true }); } finally { lateNow = false; } }   // the page held back while he worked appears now
    const st = takeStream(ev.id);                 // what was already said of this block while it was being written
    const record = (rest) => { if (st && (st.said.length || rest)) J.emit('said', { text: [...st.said, rest].filter(Boolean).join(' ') }); };
    if ((mute === 'cut' || mute === 'stop') && muteAt && askedAt < muteAt && Date.now() - muteAt > 8000) mute = '';      // (no request followed that cut-in: it is over)
    if (mute || cutBlocks.has(ev.id)) {
      if (mute === 'cut' && ev.final && !ev._late && askedAt < muteAt && !cutBlocks.has(ev.id)) heldBack = { ev, st, at: muteAt };
      // (written and never said: he believes they heard it. After a correction only until it is sent: its own note says so)
      if (ev.final && !(st && st.said.length) && !cutBlocks.has(ev.id) && (mute === 'cut' || mute === 'away' || (mute === 'words' && askedAt < muteAt))) never = { away: mute === 'away', text: cleanForSpeech(spokenPart(String(ev.text), true)).replace(/[\[\]"]/g, '').replace(/\s+/g, ' ').trim().slice(0, 400), at: Date.now() };
      record(''); J.log(`not spoken (${mute === 'away' ? 'they were called away' : 'he cut in'}): ${String(ev.text).slice(0, 80)}`); return;
    }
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
    // (also while a question waits for their yes: the app puts that one itself, whole and last, engine/guard/asks.js)
    const written = t;
    // (never over an overview he is going through, a walkthrough, or a report they asked the queue for: those have their page)
    const seen = !head && ev.final && !ev._asked && !followed && !J.walkthroughActive() && !(J.explore && J.explore.active && J.explore.active()) && (st ? st.seen : sees());
    // (with no page of this answer to come, what stands below its first lines is not left out, unless it is a list or a table)
    // (look: what is only shown reaches them. A page nobody can see, or from the kitchen, leaves the items to the voice, each once)
    const full = !head && !followed && ev.final && (ev.meant || allOfIt() || (seen && L.wantsAll(asked(t)))), look = seen && !away(), sayable = (x) => cleanForSpeech(spokenPart(x, true));
    // (all: nothing but talk, not long, and worth hearing to its end: L.saidWhole. Anything else, and only its first lines are said)
    const opts = { page: !away() && (st ? st.page : shown), unasked: room(unasked || !!ev._unasked), used: before, seen: look, whole: !!ev.meant || allOfIt(), info };
    const [above = '', ...under] = ANSWER.talk(src), below = under.join(' '), all = look && !full && ANSWER.allTalk(src) && L.saidWhole(L.wordsOf(t) + before, below, asked(written), { ...opts, above });
    const tldr = full && look ? allOf(src, sayable) : look && !full && !all && (!(catching || shown || up) || ANSWER.rich(src)) ? ANSWER.lead(src, sayable) : null;
    if (tldr) t = tldr; else if (ev.final && !head && !followed && !look && ANSWER.rich(src)) t = items(src, t, st ? st.n : 0);
    if (!head && ev.final && !J.walkthroughActive() && !all) t = L.shorten(t, ev._asked ? 'explain it' : asked(written), ev._asked ? QUEUE_CHARS : settings.maxChars, ev._asked ? { info } : opts);   // a walkthrough is narrated in full
    // (the closing question comes after what was left out: heard up to the line before it, and the question)
    if (tldr && !info.cut) { const ss = L.sentences(t), q = ss.length > 1 && /\?["')\]]?$/.test(ss[ss.length - 1]); Object.assign(info, { cut: true, from: L.wordsOf(written), to: L.wordsOf(t), asked: q, upTo: ss[ss.length - (q ? 2 : 1)] || '' }); }
    // (also what is never said: a table, code, the heading he gave it; and what he wrote for the screen stands there, heard or not)
    if (!info.cut && (carry.length || (all && below) || ANSWER.mute(ev.text) || /^\s{0,3}#{1,4}\s/.test(ev.text)) && seen && !catching && !shown && !up) putUp(ev, !carry.length && !ANSWER.mute(ev.text));
    if (info.cut) {
      J.log(`shortened ${info.from} to ${info.to} words${before && !ev._asked ? ` (${before} said before it in this reply)` : ''}${info.cautions ? `; ${info.cautions} caution-shaped sentence${info.cautions === 1 ? '' : 's'} among what was not said` : ''}`);
      const drawn = (full && look && (shown || up)) || (seen && !catching && !shown && !up && putUp(ev));
      if (!ev._asked) cutTold = { upTo: noTags(info.upTo || ''), asked: !!info.asked, at: Date.now(), drawn: drawn && look };      // (on a screen they are not at it is not told)
    }
    const uncutNow = ev.final && !info.cut;           // (said whole: the note of an earlier cut is no longer of "your last reply")
    if (st && st.n && !head) {
      // its first sentences were said while it was written: what is left is what follows them, in order (never a
      // guess by likeness: a cut-off copy of a sentence already said in full would pass as new)
      t = unsaid(L.sentences(t).slice(st.n).join(' '), st.base);
      // (the message he has just said, once more below it as the text to send: read, not heard twice)
      if (t && /^\s*>/m.test(ev.text)) {
        const words = (x) => x.toLowerCase().match(/[\p{L}\p{N}']+/gu) || [], had = new Set(words(st.said.join(' '))), ws = words(t);
        const again = (l) => l.filter((w) => had.has(w)).length / (l.length || 1);
        // (sentence by sentence: "Shall I send it?" below it is still said)
        if (ws.length > 4 && again(ws) >= 0.6) { J.log(`not said twice (the text he wrote below it): ${t.slice(0, 80)}`); t = L.sentences(t).filter((s) => { const a = again(words(s)); return worded(s) && !/^\W*(?:to|cc|re|subject|from)\W*:/i.test(s) && (a < 0.6 || (a < 1 && /\?\W*$/.test(s))); }).join(' '); }
      }
      record(t);
      // (its last sentence was said the moment the block ended, streamPart, 15 Dec 2026: it is not said again, and
      // everyone else is told what they were told when it was said from here)
      const all = [st.late ? st.late.text : '', t].filter(Boolean).join(' ');
      if (ev.final ? all : t) J.emit('reply', { text: ev.final ? all : t, final: !!ev.final });   // (narration: 'reply' went out as it was said)
      if (!ev.final && all && st.late && st.late.alone) J.emit('work:narration', all);
      if (uncutNow && all) uncut('a later reply was said whole');
      if (!t) return;
      J.log(`${ev.final ? 'reply' : 'narration'}: ${t}`);
      spoke(t);
      J.say(t, { interrupt: false, part: true });               // (already in the record, with the rest of its block)
      return;
    }
    record('');
    // (what they asked the queue for is said as it stands, also when they had heard some of it: they asked for it)
    if (ev._asked) said.push(...L.sentences(t)); else t = unsaid(t);
    if (!t) return;
    if (!ev.final && J.waitLine && J.waitLine.covers(t, true)) { J.log(`not said twice (the stock line covered it): ${t}`); return; }
    J.emit('reply', { text: t, final: !!ev.final });
    if (!ev.final) J.emit('work:narration', t);
    J.log(`${ev.final ? 'reply' : 'narration'}: ${t}`);
    if (uncutNow) uncut('a later reply was said whole');
    spoke(t);
    J.say(t, { interrupt: false, mind: true });
  });
  // the whole of an answer on their screen. (A page he wrote for it himself is the better one, and stays.)
  // (again: all of it was said aloud, there is nothing on it to read: mind/tray.js, busy)
  let repeats = false;
  function putUp(ev, again = false) {
    repeats = again;
    const theirs = !(unasked || reporting || ev._late || ev._unasked), all = [...carry, ev.text].join('\n\n').split('\n').map((l) => (hasTags(l) ? l.match(/^\s*/)[0] + noTags(l) : l)).join('\n'); carry = [];         // (his sounds are heard, not read)
    // (it may hold what others wrote, when he read some of that for it: then no word of it is taken for his own)
    let read = false; try { read = JSON.parse(require('fs').readFileSync(require('path').join(J.P.STATE, 'outside.json'), 'utf8')).some((x) => x.at * 1000 >= askedAt); } catch {}
    try { J.showNow(ANSWER.ANSWER, (read ? '<!--assistant-inert-->' : '') + ANSWER.page(all, theirs ? J.s.lastUserText : '')); } catch (e) { J.log(`answer page: ${e.message}`); return false; }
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
  // What the mind marks in front of an answer, never heard. [whole]: they asked for all of it. It lifts the limit on length, and nothing else.
  // The others say how it understood that they are placed just now (mind/situation.js). None is ever a permission
  const MARK = /^(\s*(?:\[[a-z ]+\]\s*)*?)\[((?:(?:whole|away|no screen|alone)(?:, *|(?=\])))+)\]\s*/i;      // (two in one pair of brackets too)
  // What is said when they want all of it: everything before the first list, table or heading under it, and his closing question.
  // null: as it stands (nothing of that kind, or no more than a line leading up to it: then the list is the answer)
  const headed = (p) => /^\s{0,3}#{1,4}\s/.test(p);
  function allOf(src, spoken) {
    const parts = src.trim().split(ANSWER.LEAD), k = parts.findIndex((p, i) => i && (headed(p) || ANSWER.rich(p)));
    if (k < 0) return null;
    const up = parts.slice(0, k).map(spoken).filter(Boolean), end = parts[parts.length - 1], last = L.sentences(spoken(end)).pop() || '';
    if (up.length > 1 && !headed(parts[k]) && L.wordsOf(up[up.length - 1]) < 25 && !/\?\W*$/.test(up[up.length - 1])) up.pop();        // (the line over a table is its title)
    if (L.wordsOf(up.join(' ')) < 25) return null;
    if (!headed(end) && !ANSWER.rich(end) && !/^\s*>/.test(end) && /\?["')\]]?$/.test(last) && L.wordsOf(last) <= 30) up.push(last);
    return up.join(' ');
  }
  // ...and with no screen to look at, the items too (t: all of it, as it is said): less the headings, and what his first lines held already, amounts and all
  const NUMS = ['', '', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve'], isNum = (w) => /^\p{N}/u.test(w) || NUMS.includes(w);
  const wordsIn = (x) => (String(x).toLowerCase().match(/[\p{L}\p{N}]{3,}|\p{N}+/gu) || []).map((w) => NUMS[w] || w).filter((w) => w !== 'one' && w !== '1');
  // An appointment told in words and listed below is the same one when one sentence told its day, its hour and all else in its line:
  // that line is left out. Any doubt, and it is said as it stands: heard twice costs less than never heard.
  const MON = '(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*', DAYS = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'];
  const AT = new RegExp(`^\\W*(?:(mon|tue|wed|thu|fri|sat|sun|today|tonight|tomorrow)[a-z]*\\b,?(?: \\d{1,2} ${MON})?\\W+)?(\\d{1,2})[:h](\\d\\d)\\b(?: *[-\u2013] *\\d{1,2}[:h]\\d\\d\\b)?`, 'i');
  const dayOf = (w) => { const now = new Date(Date.now()).getDay(); return /^to(?:day|night)/i.test(w) ? now : /^tom/i.test(w) ? (now + 1) % 7 : DAYS.indexOf(w.slice(0, 3).toLowerCase()); };
  // (20:14 told as "quarter past eight" is that hour. "Two calls" is no hour: a bare one has its "at" or "by" before it)
  function saysHour(x, h, m) {
    const word = (k) => `(?:${L.timeWords(new Date(2000, 0, 1, k % 24)).split(' ')[1]}|${k % 12 || 12})`, near = [0, 15, 30, 45, 60].find((q) => Math.abs(q - m) <= 2);
    const forms = [`0?(?:${h}|${h % 12 || 12})[:.h]${String(m).padStart(2, '0')}`, L.timeWords(new Date(2000, 0, 1, h, m)).slice(5, -1).replace('-', '[- ]')];
    if (near === 0 || near === 60) forms.push(`(?:at|from|by) ${word(h + near / 60)}(?![:.]?\\d| (?:oh|ten|fifteen|twenty|thirty|forty|fifty)\\b)`);
    else if (near) forms.push(`${{ 15: 'quarter past', 30: 'half past', 45: 'quarter to' }[near]} ${word(near === 45 ? h + 1 : h)}`);
    return new RegExp(`\\b(?:${forms.join('|')})\\b`, 'i').test(x);
  }
  function retold(line, told) {
    const a = AT.exec(line); let days = [];
    if (!a) return false;
    return told.some((x) => {
      const d = x.match(/\b(?:today|tonight|tomorrow|(?:mon|tues|wednes|thurs|fri|satur|sun)day)\b/gi); if (d) days = d.map(dayOf);      // (a sentence that names no day goes on about the last one)
      // (the number behind a name he said, "Harbour Street 4", belongs to that name)
      const rest = wordsIn(line.slice(a[0].length).replace(/(\p{Lu}\p{L}+) \d+[a-z]?\b/gu, (y, n) => (x.includes(n) ? n : y))), said = wordsIn(x);
      return saysHour(x, +a[2], +a[3]) && (!a[1] || days.includes(dayOf(a[1]))) && rest.every((w) => said.includes(w));
    });
  }
  function items(src, t, begun) {
    const say = (x) => cleanForSpeech(spokenPart(x, true)), parts = src.trim().split(ANSWER.LEAD), k = parts.findIndex((p, i) => i && (headed(p) || ANSWER.rich(p)));
    const above = parts.slice(0, k < 0 ? 1 : k).map(say).join(' '), had = wordsIn(above), told = L.sentences(above), said1 = Math.max(told.length, begun);      // (begun: said already, while it was written)
    const heads = (src.match(/^\s{0,3}#{1,4}\s.*$/gm) || []).map((h) => plain(h)), all = L.sentences(t);
    // (two lines at the one hour he said, eight in the morning and eight at night: which he meant is not known, and both are said)
    const hour = (s) => { const a = AT.exec(s); return `${a[2] % 12}:${a[3]}`; }, same = all.slice(said1).filter((s) => retold(s, told)), twice = same.filter((s) => same.filter((x) => hour(x) === hour(s)).length === 1);
    return all.filter((s, i) => { const w = wordsIn(s); return i < said1 || (!heads.includes(plain(s)) && !twice.includes(s) && (!w.length || /\?\W*$/.test(s) || w.some((x) => isNum(x) && !had.includes(x)) || w.filter((x) => had.includes(x)).length / w.length < 0.75)); }).join(' ') || t;
  }
  const streams = new Map();     // block id -> { n: sentences handled, said: [what was spoken], base: what had been said before it }
  let finished = new Set();      // blocks that are over: a late piece of one is never said
  // markdown that is still open at the cut would be read out as text: a code span, a link
  const halfWritten = (raw) => (raw.match(/`/g) || []).length % 2 === 1 || /\[[^\]]*$/.test(raw) || /\]\([^)]*$/.test(raw);
  function streamPart(ev) {
    if (finished.has(ev.id) || mute || quiet || settings.stream === false || L.isQuiet()) return;
    if (/^\s*API Error\b/i.test(ev.text)) return;                 // an error is said like a person, when it is whole
    if ((J.heldOverview && J.heldOverview()) || (J.walkthroughActive && J.walkthroughActive())) return;
    let st = streams.get(ev.id);
    const seen = st ? st.seen : sees(), src = seen ? ANSWER.bare(ev.text) : String(ev.text);
    if (seen && /^\s{0,3}#{1,4}(?:\s|$)/.test(src)) return;         // (only its heading so far)
    const paras = src.split(ANSWER.LEAD), first = paras[0];          // (a list waits for its end: which of its lines are news is known then)
    if (halfWritten(first)) return;
    if (!st) { st = { n: 0, said: [], base: said.slice(), used: usedWords, page: shown, seen }; streams.set(ev.id, st); }   // (used: the words of this reply before this block)
    const all = L.sentences(cleanForSpeech(spokenPart(first, true)));
    // The last one may still be growing, unless the block is over (ev.whole, claude-code/stream.js). 15 Dec 2026: a
    // sentence written before a tool call ("Let me look at the disk.") was held back as "still growing" until the
    // block's own event, which comes only when the call has been written out, some hundreds of ms later. It is said
    // now. What the block's event does with it is unchanged but for the saying (st.late, see there): the same
    // 'reply', 'work:narration' and record. Not here, and so as before: a line the wait's own may have covered (only
    // the block's event knows whether it is narration), and a narration too long to be said at all.
    const lastNow = !!ev.whole && paras.length === 1 && all.length > 0 && (st.n > 0 || !!spokenPart(first, false));
    const done = paras.length > 1 || lastNow ? all : all.slice(0, -1);
    const upTo = Math.min(done.length, L.fits(all, asked(all.join(' ')), settings.maxChars, { page: st.page && !away(), unasked: room(unasked), used: st.used, seen: st.seen && !away(), whole: !!ev.meant || allOfIt(), growing: true }));
    for (; st.n < upTo; st.n++) {
      const late = lastNow && st.n === all.length - 1;
      if (late && st.n === 0 && J.waitLine && J.waitLine.covers(done[st.n], true)) break;     // (left to the block's own event, which knows)
      const s = unsaid(done[st.n], st.base);
      if (late && !s && !st.said.length) break;                    // (an answer is never left with nothing: its own event sees to that)
      if (!worded(s)) continue;
      st.said.push(s);
      if (late) st.late = { text: s, alone: st.n === 0 };
      // (a line of the wait said it, a second ago: mind/requests.js)
      if (st.n === 0 && J.waitLine && J.waitLine.covers(s)) { J.log(`not said twice (the stock line covered it): ${s}`); continue; }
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
    for (const [id, st] of [...streams]) { streams.delete(id); finished.add(id); cutBlocks.add(id); if (st.said.length) J.emit('said', { text: st.said.join(' ') }); }
    if (cutBlocks.size > 200) cutBlocks = new Set([...cutBlocks].slice(-100));
  }
  // (not at a new request, nor when it is taken in: words said while he writes are taken into the turn, and the block he was saying goes on. What he had
  // said of it was forgotten here, and all of it came twice)
  J.on('turn:end', staleStreams);
  // "stop": nothing more of that answer is said, whatever the harness still hands over (23 Nov 2026: a streaming
  // session's interrupted sentence arrived after the stop and was spoken); it ends with that turn, or the next request
  // (15 Dec 2026, review: `live` and `begun` were cleared only by the turn's 'end'. A stopped turn has none in
  // terminal mode, and a session that dies in the middle of a reply has none either: the turn stayed "being written"
  // for fifteen minutes, a "wait" or "enough" said in that time held it, and the next helper's report was "not spoken
  // (he cut in)": neither said nor queued. A stop and a lost session end the turn here as its 'end' would.)
  J.on('cancelled', () => { if (J.tellEar) J.tellEar('works 0'); never = null; forgetCut(); staleStreams(); stirred = took = false; owed = 0; unasked = true; reportOpen = null; live = false; begun = false; uncut('he stopped it'); mute = 'stop'; muteAt = 0; setTimeout(() => { if (!J.s.turnOpen && mute === 'stop') mute = ''; }, 6000); });
  J.on('session:lost', () => { staleStreams(); stirred = false; reportOpen = null; live = false; begun = false; if (mute === 'wait' || mute === 'words') mute = ''; });
  J.on('request:compose', (req) => {
    // The end of his last answer was cut for length (shorten, above): the mind wrote it and believes it was said.
    // Told once, in a clause, with his next own words (as for a line that was never said, voice/speech.js).
    const own = SIDE.ownWords(req.text);
    if (never && !req.quiet && own && !calledAway()) {
      if (never.text && Date.now() - never.at < (never.away ? 60 : 5) * 60e3) req.prefix.push(`[Not a word of this reply of yours was heard, nor is what you wrote under it on the screen: ${never.away ? 'they were called away' : 'they were talking'}: "${never.text}". Answer what they say now; what of this they still want to know comes with it, short, and nothing of it if they have turned to something else.]`);
      never = null;
    }
    if (cutTold && !req.quiet && own) {
      const c = cutTold; cutTold = null;
      const upTo = c.upTo.replace(/[\[\]"]/g, '').replace(/\s+/g, ' ').trim().replace(/^.*\s(?=\S.{40,79}$)/, '');
      if (upTo && Date.now() - c.at < 30 * 60e3) req.prefix.push(`[Of your last reply they heard up to "${upTo}"${c.asked ? ' and its closing question' : ''}, ${c.drawn ? 'and have the rest on their screen. Do not say it again, unless they ask for it; asked whether that is all, name what stands only there' : 'NOT what came after that'}.]`);
    }
  });

  // he spoke to Assistant while Assistant was talking: "Hey Assistant" only pauses (he is often adding to the request);
  // cutting in drops the rest of that reply
  // (the mute is that answer's: when what they said was handled here with no request, "not now" to an offer, "wait",
  // it ends by itself, or the next helper's report, minutes later, was "not spoken (he cut in)" and lost)
  // (what is resumed after a noise is what that noise cut, never what they cut themselves some time before)
  const forgetCut = () => { cutOff = cutHeard = ''; cutWas = heldBack = null; };
  J.on('addressed', ({ barge }) => {
    // (15 Dec 2026: the mind was told "you were saying" with the last piece handed to the voice, which is the last
    // one QUEUED: with three sentences waiting it quoted one he had not begun. mind/place.js knows the sentence
    // that was playing: what is quoted is what was heard, up to and with that sentence. cutOff stays what it was,
    // for going on after a cut-in that was not theirs.)
    // (over a line of the wait nothing of an answer was cut: what comes next is still due)
    if (barge && !(J.waitLine && J.waitLine.last())) {
      setMute('cut'); cutOff = J.lastSpoken(); cutHeard = '';
      cutWas = cutTold; uncut('he cut in: that note is the one he gets');          // (given back if it was not him, below)
      const at = J.place && J.place.cutNow && J.isSpeaking() ? J.place.cutNow('they spoke') : null;
      if (at && !at.none && at.rest) {
        const heard = L.sentences(at.done), playing = L.sentences(at.rest)[0] || '';
        let q = playing;
        for (let i = heard.length - 1; i >= 0 && q.length + heard[i].length + 1 <= 300; i--) q = `${heard[i]} ${q}`;
        cutHeard = q;
      }
    } else if (barge) forgetCut();
    else if (J.isSpeaking()) uncut('called by name over it: how far he had got is the note they get');
    J.hush();
  });
  // ...but it was not him (a noise, another voice): pick up where Assistant stopped, once
  J.on('barge:false', () => {
    if (!cutOff) return;
    // (from the sentence that was cut, when the voice said how far it was, mind/place.js: it used to start the line again)
    const at = J.place && J.place.last ? J.place.last() : null;
    const resume = (at && at.rest) || cutOff, rest = heldBack && heldBack.at === muteAt ? heldBack : null; cutOff = ''; cutHeard = ''; mute = ''; heldBack = null;
    if (cutWas && !cutTold) cutTold = cutWas;
    cutWas = null;
    J.tellEar('bargecool 20');                     // for a while only his voiceprint can cut Assistant off
    if (resume === resumed) J.log(`false cut-in again, not repeating: ${resume.slice(0, 60)}`);
    else { resumed = resume; J.log(`false cut-in, resuming: ${resume.slice(0, 80)}`); J.say(resume, { interrupt: false, part: true }); }       // (in the record already)
    // ...and what he finished writing meanwhile, from where he was in it. (Its turn may be over: it is the answer to them all the same)
    if (rest) {
      never = null; finished.delete(rest.ev.id); if (rest.st) streams.set(rest.ev.id, { ...rest.st, said: [] });
      const was = unasked; unasked = false;
      try { J.emit('harness', { ...rest.ev, _late: true }); } finally { unasked = was; }
    }
  });

  J.turn = {
    reset: () => { mute = ''; },
    // "wait", "hold on", "enough" (mind/requests.js HUSH_RE, ears/ear.js onStop). 15 Dec 2026, speech review: the
    // word emptied what was waiting to be said and no more, so a reply still being written went on with its next
    // sentence a moment later; and when the word came as a cut-in, the silence ran out after eight seconds (above)
    // with the reply still arriving. It now holds for the rest of that reply: until its turn ends, or he asks for
    // something (a request, a stop), whichever is first. Only for a reply that is being written now and has begun
    // to be said: a "wait" over an answer already written takes nothing that is yet to come,
    // and with no turn open nothing is held, so what comes by itself later is said (the eight seconds' own reason).
    // -> 'work': no answer was sounding and he is at work for them, so the word is for the work (mind/requests.js, holdOn).
    // atWork: a tool runs now, so what sounds is not the answer (left out: a word only for the voice).
    owes: () => owed > 0,
    hushed: (atWork) => {
      const line = J.waitLine && J.waitLine.last(), sounds = begun && !atWork && !line && (J.isSpeaking() || mute === 'cut' || Date.now() - (J.speechEndedAt ? J.speechEndedAt() : 0) < 3000);
      if (never && !never.away) never = null;     // (silenced on purpose: it is not owed. A "hold on" to the caller silences nothing)
      uncut('he said wait');
      if (!(J.pendingAsk && J.pendingAsk())) J.tellEar('expect 180 carry on');          // ("okay, carry on" is to him now, without his name: ears/openconv.py)
      if (atWork !== undefined && !sounds && J.s.turnOpen && !unasked && !quiet && Date.now() - (J.s.turnOpenAt || 0) < 15 * 60e3) return 'work';
      // (a turn whose end never came, a session that died, is not open for ever: fifteen minutes, as mind/requests.js)
      const open = (live && Date.now() - lastStir < 15 * 60e3) || (J.s.turnOpen && Date.now() - (J.s.turnOpenAt || 0) < 15 * 60e3);
      if (!open || !begun) { if (mute === 'cut') mute = 'stop'; return false; }
      setMute('wait');
      J.log('he said wait: nothing more of this reply is said');
      return true;
    },
    // They corrected what he is working on: what he writes before he has read that is not said. false: nothing is held (a
    // report nobody asked for is not what they corrected).
    overtaken: () => {
      if (!J.s.turnOpen || unasked || reportOpen || quiet) return false;
      setMute('words'); J.log('corrected: what he wrote before reading it is not said');
      return true;
    },
    silenced: () => setMute('stop'),
    // (o: what kind of line, voice/speech.js. A line of the app's own is no part of the reply; one of the wait goes on after a correction)
    dropped: (o) => !!mute && (!o || !!(o.part || o.mind || (o.wait && mute !== 'words'))),
    takeCutOff: () => { staleStreams(); const c = cutHeard || cutOff || ''; cutOff = ''; cutHeard = ''; return c; },
    currentTool: () => tool,
    repeats: () => repeats,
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
