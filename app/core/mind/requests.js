// What he asks, from the microphone or typed: the echo guard, misheard words, "stop", cutting in, afterthoughts while
// Assistant is busy, instant local actions (engine/run/local.js), and finally the harness.
// Offers J.submit(text, opts), J.holdOn(text) ("wait"), J.sendRequest(text), J.sendSilently(text, done), J.cancelJob(), J.retryLastRequest(),
// J.holding(), J.idle(), J.setThinking(on), J.setStatus(s), J.offer(text, ms) and J.turn (the reply module's per-request state).
//
// Before a request goes to the harness, 'request:compose' is emitted with { text, prefix: [] }: any module can add a
// bracketed note (the display: what is on screen; the brain: the recap after a restart; replies: what they did not hear).
// A module whose note takes time (the memory search) pushes a promise to req.wait instead of blocking: the request
// waits for it, at most WAIT_MAX, while the orb, the voice and the ears carry on.
'use strict';
const { asKnown } = require('../engine/settings/paths');      // (their name for the assistant, as the built-in phrases have it)
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const SIDE = require('./side');
const { fitsAsked } = require('../../features/screen/status');
const situation = require('./situation'), { WAIT_RE, ON, waits } = situation;      // ("wait" holds the work. "Enough" and "quiet" are for his voice alone)
const ENOUGH_RE = /^\s*(?:(?:ok|okay|no|hey)[,.]?\s+)?(?:assistant[,.]?\s+)?(?:enough|that'?s enough|quiet|silence)\W*(?:assistant\W*)?$/i;
const hushes = (t) => WAIT_RE.test(t) || ENOUGH_RE.test(t);

module.exports = function requests(J) {
  const L = J.L, settings = J.settings;
  const STOP_RE = /^\s*(?:(?:no|ok|okay|uh|um|hm+|oh|well|hey|yeah|please)[,.]?\s+){0,2}(?:assistant[,.]?\s+)?(?:stop(?: (?:talking|it|that|now|please))?|cancel(?: that)?|never\s?mind|abort|shut up|be quiet)\W*(?:assistant\W*)?$/i;
  // "stop talking", "be quiet", "shut up": his voice and the answer he is giving, nothing else. What runs in the
  // background for them carries on (9 Dec 2026: cutting a long answer short also killed the search they had asked for).
  const QUIET_RE = /^\s*(?:(?:no|ok|okay|uh|um|oh|hey|yeah|please)[,.]?\s+){0,2}(?:assistant[,.]?\s+)?(?:stop talking|shut up|be quiet)\W*(?:please\W*)?(?:assistant\W*)?$/i;
  // "stop everything", "cancel everything": every job, whatever its age (see cancelJob)
  // (15 Dec 2026: the line that says what a stop spared, voice/phrases.json "spared", told him in French, Portuguese,
  // Spanish and Italian to say the English words, the only ones understood. The same order in those four languages,
  // the whole of what was said and nothing around it, with or without its accent as it may be heard: "arr\u00eate tout",
  // "para tudo", "para todo", "ferma tutto". "Para todo el mundo" is a sentence, not this.)
  const ALL_RE = /^\s*(?:(?:no|ok|okay|uh|um|oh|hey|yeah|please)[,.]?\s+){0,2}(?:assistant[,.]?\s+)?(?:(?:stop|cancel|abort) (?:everything|it all|all of (?:it|that|them))|(?:arr[\u00eae]te[zs]?|annule[zs]?) tout|(?:p[a\u00e1]ra|pare|cancela) tudo|(?:para|pare|det[e\u00e9]n|cancela) todo|(?:ferma|fermate|annulla) tutto)\W*(?:please\W*)?(?:assistant\W*)?$/i;
  // (15 Dec 2026, review: "para tudo" and "para todo" are also "for everything" in Portuguese and Spanish, a whole
  // answer to "what is this for?", and it cancelled every job with nothing running. The forms of the four languages
  // are a stop-all only while there is something to stop, he is speaking, thinking or at work, and no question of
  // his is waiting for an answer: see stopsAll. The English forms are as they were.)
  const ALL_EN_RE = /\b(?:stop|cancel|abort) (?:everything|it all|all of (?:it|that|them))\b/i;
  const AT_WORK = 60e3;             // a background job at work for longer than this is not what a "stop" is said of
  let lastStopAt = 0, lastCancelAt = 0;

  let pendingExtra = '', pendingVia = '', extraTimer = null, pendingOffer = null, letGo = null;
  // onTheWay: until when a request is still being put together (its notes, or the pause after a cut-in): what they say next waits for it
  let onTheWay = 0;
  let lastSent = '', lastSentAt = 0, lastQuiet = false, silent = null, bgAgents = false;
  let asks = [], asksAt = 0;        // what he asked in the answer that is being made, in order (his words)
  // (an answer that is over, or stopped, is not "unfinished" when they cut in on something later)
  J.on('cancelled', () => { asks = []; stops++; onHold = again = null; });      // (a stop of something else gives onHold back: cancelJob)
  let stops = 0, onHold = null;     // onHold: what they said "wait" to: { asks, unheard, at, told }
  let again = null;                 // a request that is asked again of the next session: { text, quiet }
  const now = situation(J);         // who they are with, and where: J.toldToWait(), J.awayFromScreen(), J.companyHere()
  let called = false;               // (their name for him stood in front of these words, and the ears took it off)
  // Is the open turn a note of the app's own, which nobody asked for? 1: one went into a turn of theirs, and is a turn of its own if that one
  // ends without having read it; 2: it is. Their "Yes." is then no scrap beside work they wait for: it answers what he asked before it.
  let noteTurn = 0;
  J.on('turn:end', () => { noteTurn = noteTurn === 1 ? 2 : 0; });
  J.on('harness', (ev) => { if (ev && ev.k === 'read' && noteTurn === 1) noteTurn = 0; });
  J.on('turn:end', () => { const from = J.s.turnOpenAt || 0; setImmediate(() => { if (asksAt <= from && !(J.turn && J.turn.owes && J.turn.owes())) asks = []; }); });
  let laneHeld = null;              // his words while the second lane is asked about them (mind/lane.js): { text, via }
  // the lines said while an answer is awaited (sendRequest): their clock, when one of them was last said, when "Got it,
  // that as well" was, and since when the session has been at work with a tool and no word, and with which
  let waitTimer = null, waitLineAt = 0, notedAt = 0, toolSince = 0, toolNow = null;
  // ...and whether it is writing words now ('writing', claude-code/stream.js: a block of text has its first letter).
  // What it writes is about to be said: no line of the wait goes on top of it. (26 Dec 2026, a week of logs: 16 of
  // 39 such lines came two seconds or less before the answer.) Until that block is over (its last hand-over is
  // marked `whole`), it goes to a tool, ends, or takes a request. (A call is known when it begins to be written,
  // 'calling': a page takes most of a minute to write, in which nothing would be said.)
  let writing = false;
  J.on('cancelled', () => { writing = false; });                 // (a stopped turn may have no end: claude-code/stream.js)
  J.on('session:lost', () => { writing = false; });
  let answered = false;
  const endWait = () => { clearInterval(waitTimer); waitTimer = null; };
  const sayWait = (line) => { const was = waitLineAt; waitLineAt = Date.now(); const said = J.say(line, { interrupt: false, wait: true }); if (said === false) waitLineAt = was; return said; };
  // The session's own "let me check" right after such a line is the same thing twice: mind/replies.js leaves it out.
  // (narration: the sentence was written before a tool, so it is no answer, and any announcement is that)
  let ackAt = 0;
  const COVER_MS = 9000;
  J.on('turn:end', () => { ackAt = 0; }); J.on('request', () => { ackAt = 0; });          // (a line said for the request before is not this one's)
  J.on('spoken', (e) => { if (e && e.wait) waitLineAt = J.lastSayAt(); });          // (one that waited while they spoke)
  // last: the last thing said is such a line. Words over it cut nothing of an answer off
  // covers: only a line that names what is being done says what his sentence says, and only a short one: "I'm looking for a room by the
  // harbour, and the dinner is dropped." tells them what he understood
  J.waitLine = { last: () => { const d = J.lastSayAt() - waitLineAt; return !!waitLineAt && d >= 0 && d < 100; }, covers: (s, narration) => !!ackAt && Date.now() - ackAt < COVER_MS && L.wordsOf(s) <= 9 && (narration === true ? L.announces(s) : L.bridgeShaped(s)) };

  // ---- the orb's "working" state: a request is open in the harness, until its answer is written ----
  function setThinking(on) { if (J.s.thinking !== on) { J.s.thinking = on; J.send({ t: 'think', on }); } }
  setInterval(() => {
    const open = J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3;
    if (open) { const want = !J.isSpeaking(); if (J.s.thinking !== want) setThinking(want); }
    else if (J.s.thinking && !(J.localLooking && J.localLooking()) && (Date.now() - J.s.lastOut > 2500 || J.isSpeaking())) setThinking(false);
  }, 400);
  // Is a request of theirs really being worked on? (J.s.thinking is the orb's, and is off while he speaks. Housekeeping in
  // silence is no request of theirs to add to: "good morning" was answered with "Got it, that as well.")
  const busy = () => !(silent && !silent.asked) && ((J.s.turnOpen && Date.now() - (J.s.turnOpenAt || 0) < 15 * 60e3) || (J.s.thinking && !(J.localLooking && J.localLooking()) && Date.now() - J.s.lastSubmit < 180e3));
  let status = '';
  function setStatus(s) { s = s || ''; if (s !== status) { status = s; J.send({ t: 'cap', status }); } }
  const idle = () => !J.s.thinking && !J.s.turnOpen && !J.isSpeaking() && J.s.earState !== 'listening' && J.s.earState !== 'transcribing' && Date.now() - J.s.lastSubmit > 20000;

  // ---- whose words a line of the record is ----
  // 14 Dec 2026, security review. The record is where his yes is looked for (engine/guard/consent.py), and only a line he said
  // counts there: one posted or tapped is written with `via` and no signature (memory/record/index.js, by the clocks
  // J.s.viaApi and J.s.viaTap), and consent passes over it. Three kinds of line were written as said that were not his
  // words to the mind: what the app takes itself (a yes to the queue's "want it now?", "next" to an overview, the
  // words of an offer of the app's that his yes accepts), and a tapped piece merged with a spoken one and written
  // after the three seconds in which a tap is known. "BLOCKED", "no", an offer of the queue, "yes" was a yes to the
  // blocked command (engine/guard/guard.py); an offer naming a mail, and a yes, let the mail go (consent.asked_then_yes).
  // They are written the way a tap is: with the same clock set for the time of the write, and put back.
  const origin = () => (J.s.viaTap && Date.now() - J.s.viaTap < 3000 ? 'tap' : J.s.viaApi && Date.now() - J.s.viaApi < 3000 ? 'api' : '');
  // "No, lemon cake." is written "No lemon cake." or "Know lemon cake.", and was taken as it stands: no lemon in it
  const bareNo = (t) => (/^\W*(?:no|know) \w/i.test(t) ? ` (Their ear leaves out the comma of a spoken "no, ...": when that fits what they had just said, it is a correction, "${String(t).replace(/^\W*\w+ /, 'no, ').replace(/["[\]]/g, '').slice(0, 80)}", and what comes after the no takes the place of what they said.)` : '');
  function logHis(text, via) {
    if (!via) return J.brain.logTurn('user', text);
    const k = via === 'tap' ? 'viaTap' : 'viaApi', was = J.s[k];
    J.s[k] = Date.now();
    try { return J.brain.logTurn('user', text); } finally { J.s[k] = was; }
  }
  // A no is never proof of anything, so it is always written as said, whoever took it: what takes a yes back must not
  // be lost to the guards. consent.py's NO, and "not": the same words (a Python pattern cannot be read from here).
  // sounds and small words alone: a scrap the microphone caught. "And sugar." and "Twenty-two, sorry." are words of theirs, however few, unless the voice was hardly theirs (his own echo)
  const SCRAP = /^\W*(?:(?:u+h+|u+m+|m+h*m*|h+m+|huh|ah?|oh|ooh|aha|ha(?:ha)*|ok|okay|yeah|yep|yes|right|so|well|and|the|an?|it|is|that|nice|cool|wow|good|great|thanks|thank|you|i|see|sure|fine)\b\W*)*$/i;
  const ANSWERS = /\b(?:yes|yeah|yep|ok|okay|right|sure|fine|good|great|nice|cool|thanks|thank)\b/i;      // (...of those, the ones that can answer him)
  const REFUSAL = /\b(?:no|nope|don'?t|do not|not|wait|stop|cancel|never|hold on|not yet|change|n\u00e3o|nao|espera|non|attends|annule|nein|warte|skip|leave|ignore|abort|nah|never ?mind|hang on|think|tomorrow|shut up|scrap|nobody|no one|kill|para|nicht)\b|n['\u2019]t\b/i;
  // What they say while he works that corrects it: what he wrote before reading it is then not said (merge, below). An
  // addition or a question mutes nothing: the answer that is ready is still due.
  // (words that begin with a no or a stop do, also when a question follows: he is told what was not heard, and says what still holds)
  const TURNS = /^\W*(?:(?:oh|ok|okay|well)\W+)*(?:no(?! (?:worries|worry|problem|rush|hurry|wonder)\b)|not(?! bad\b)|nope|nah|wait|stop(?! (?:at|by|for|off)\b)|cancel|hold on|hang on|never ?mind|forget|scrap)\b/i;
  const FIXES = /[,;.] (?:no|not)\b|\b(?:don'?t(?! forget)|rather|make (?:it|that)|(?<!don'?t )forget|leave (?:it|that|out)|scrap|cancel)\b/i;
  const SURELY = /\b(?:sorry|actually|i mean|i meant|instead)\b/i, ADDS = /^\W*(?:(?:oh|ok|okay|yes|yeah|right)\W+)*(?:and|also|plus)\b/i;
  const fixes = (t) => TURNS.test(t) || (!/\?\s*$/.test(t) && (SURELY.test(t) || (FIXES.test(t) && !ADDS.test(t))));
  // "Stop, never mind that. How far is the ferry?": a stop by the one rule for a stop, and then something new (not just "carry on"): that, or ''
  // ("never mind that" by itself is no stop: with nothing at work it is about what was just said, and his mind has to hear it)
  const stopsFirst = (t) => { const c = t.split(/(?<=[,.;!])\s+/), n = [2, 1].find((k) => c.length > k && STOP_RE.test(asKnown(c.slice(0, k).join(' ')).replace(/(mind) (?:that|it)\b/i, '$1'))); const more = c.slice(n).join(' '); return n && !ON.test(more) ? more : ''; };
  let fixing = false;               // (the words waiting to be sent did mute it: they carry a note that says so)
  const overtaken = () => { if (J.turn && J.turn.overtaken && J.turn.overtaken()) fixing = true; };
  const taken = (text, via) => via || (REFUSAL.test(text) ? '' : 'app');

  // ---- learning from him ----
  function feedbackLog(kind, text) {
    const about = J.brain.recentTurns(4).filter((c) => c.role === 'assistant').slice(-1).map((c) => c.text)[0] || '';
    J.brain.record('feedback', { what: kind, text, about: about.slice(0, 300) });   // into the record, for the nightly review
  }
  // "I said Galaxus": the corrected word goes into the speech model's vocabulary (config/hotwords.txt, which the
  // listener re-reads), so it is heard right from the next request on. The pair is kept for the nightly review.
  function learnVocabulary(text) {
    const prev = J.brain.recentTurns(6).filter((c) => c.role === 'user' && Date.now() / 1000 - c.t < 180).slice(-1)[0];
    if (!prev) return;
    const got = L.learnWords(text, prev.text);
    if (!got.words.length) return;
    knowWords(got.words);
    for (const [heard, meant] of got.pairs) feedbackLog('mishearing', `"${heard}" was "${meant}"`);
  }
  // (also a strange word they typed because it was not understood: features/writing)
  function knowWords(words) {
    if (!words.length) return;
    const f = J.P.data('hotwords.txt');
    let have = ''; try { have = fs.readFileSync(f, 'utf8'); } catch {}
    const known = new Set(have.split(/\s+/).map((w) => w.toLowerCase()));
    const add = words.filter((w) => !known.has(w.toLowerCase()));
    if (add.length) { try { fs.appendFileSync(f, (have && !have.endsWith('\n') ? '\n' : '') + add.join('\n') + '\n'); } catch {} J.log(`learnt the word${add.length > 1 ? 's' : ''} ${add.join(', ')}`); }
  }
  J.knowWords = knowWords;

  // ---- "stop": everything he set going ----
  // ...a moment ago, or for the request that is being stopped. (14 Dec 2026: a full "stop" killed every background
  // job whatever its age and had the mind stop every helper, while a bare "stop" over his voice already spared a
  // helper at work for more than a minute, below, and mind/workers.js spares a job of its own that was not just
  // started. A word meant for what he is doing now ended work asked for long before.) A background job (mind/
  // background.py) that has run for more than a minute and was not started by this request carries on, and so does
  // such a helper; the log says which. Everything stops, as before, on a second stop within ten seconds, on "stop
  // everything" / "cancel everything", and on "abort" (o.all).
  // (14 Dec 2026, security review of the above: his voice by itself counted as something else to stop, so a job long
  // at work survived a "stop" said while he was only offering something from the queue; and nothing was said of what
  // a stop left running. His voice counts when it is an answer being said, the last thing said being a reply of the
  // mind's ('reply', mind/replies.js), not a line of the app's own. And what is spared is said, once: tellSpared.)
  let lastReplyAt = 0, lastReply = '';
  J.on('reply', (r) => { lastReplyAt = Date.now(); lastReply = String((r && r.text) || ''); });
  const answering = () => !!(J.isSpeaking && J.isSpeaking() && lastReplyAt && Date.now() - lastReplyAt < 120e3 && J.lastSayAt && J.lastSayAt() - lastReplyAt < 1500);
  // "Stopped. Still running: the backup. Say stop everything to end it too." After the hush, never over it, in one
  // line however many were spared, and not again for the same work within ten minutes (a stop said three times over
  // three answers is not told three times that the backup goes on).
  const toldSpared = new Map();
  function tellSpared(names, heard) {
    const now = Date.now();
    names = [...new Set(names.map((n) => String(n || '').replace(/[\[\]{}<>"]/g, '').replace(/\s+/g, ' ').trim().split(' ').slice(0, 6).join(' ')).filter(Boolean))];
    const fresh = names.filter((n) => now - (toldSpared.get(n) || 0) > 10 * 60e3);
    if (!fresh.length) return;
    for (const n of names) toldSpared.set(n, now);
    const what = names.slice(0, 3).map((n) => `the ${n.replace(/^[A-Z](?=[a-z])/, (ch) => ch.toLowerCase())}`).join(', ');
    const line = L.ack('spared', heard || 'stop').replace('{what}', what);
    J.log(`said what the stop spared: ${what}`);
    J.say(line, { interrupt: false });
  }
  function cancelJob(o = {}) {
    const turnFrom = J.s.turnOpen ? J.s.turnOpenAt || 0 : 0;       // (the request being stopped began then)
    const mid = !!(J.s.turnOpen || J.s.thinking || answering());
    const old = (started) => started > 0 && Date.now() - started > AT_WORK && !(turnFrom && started >= turnFrom);
    // (with nothing else there to stop, no answer being made or said and nothing started a moment ago, the word is
    // meant for that work: it stops)
    let other = !!(holding() || mid || (J.pilot && J.pilot.active()));
    const heard = J.s.lastUserText, left = [];                     // (left: what this stop spared, by name)
    try { for (const f of fs.readdirSync(J.P.data('jobs')).filter((x) => x.endsWith('.running'))) if (!old(fs.statSync(path.join(J.P.data('jobs'), f)).mtimeMs)) other = true; } catch {}
    if (J.helpers && J.helpers.active().some((h) => !old(h.started || 0))) other = true;
    const all = !!o.all || !other || Date.now() - lastCancelAt < 10e3;
    if (!o.hold) lastCancelAt = Date.now();                        // (a "wait" is no first stop)
    const spare = (started) => !all && old(started);
    J.hush();
    endWait(); clearTimeout(extraTimer); pendingExtra = ''; pendingVia = ''; fixing = false;
    if (J.harness) J.harness.interrupt(true);
    // (what waits for the session to be ready would still be done)
    if (J.queuedRequest && lastSent && String(J.queuedRequest() || '').endsWith(lastSent)) J.queueRequest(null);
    J.s.turnOpen = false; setThinking(false); sendGen++; onTheWay = 0;
    // (said of an answer that is being made or said, it is no word about what was put on hold before that)
    const kept = !o.hold && !o.all && mid ? holding() : null;
    J.emit('cancelled', { hold: !!o.hold });
    onHold = kept;
    J.log(o.only === 'answer' ? 'answer stopped (the background work carries on)' : 'job cancelled');
    // (9 Dec's bare "stop" over his voice, in submit: the helpers it leaves at work are said too. o.tell)
    if (o.only === 'answer' && o.tell && J.helpers) { const at = J.helpers.active().map((h) => h.what); if (at.length) setTimeout(() => tellSpared(at, heard), 1200); }
    if (o.only === 'answer') return;
    J.emit('cancelled:all');                                       // (mind/workers.js: the jobs in sessions of their own)
    // background jobs (mind/background.py) and the harness's background agents
    try {
      const jd = J.P.data('jobs');
      for (const f of fs.readdirSync(jd).filter((x) => x.endsWith('.running'))) {
        // (its file is written once, when it starts: mind/background.py)
        let started = 0; try { started = fs.statSync(path.join(jd, f)).mtimeMs; } catch {}
        if (spare(started)) { J.log(`spared background job ${f.replace('.running', '')} (at work for ${Math.round((Date.now() - started) / 60e3)} min, not started by what was stopped)`); left.push(f.replace('.running', '')); continue; }
        const pid = parseInt(fs.readFileSync(path.join(jd, f), 'utf8'), 10);
        if (pid > 0) { execFile('taskkill', ['/F', '/T', '/PID', String(pid)], () => {}); J.log(`stopped background job ${f.replace('.running', '')}`); }
        try { fs.unlinkSync(path.join(jd, f)); } catch {}
      }
    } catch {}
    setTimeout(() => {
      const running = J.helpers ? J.helpers.active().length > 0 : bgAgents;      // (asked of the mind only when one is at work)
      // (the helpers at work for a while are not what was stopped: the mind is asked for the others, by name)
      const at = J.helpers ? J.helpers.active() : [], old = at.filter((h) => spare(h.started || 0)), young = at.filter((h) => !old.includes(h));
      if (old.length) J.log(`spared ${old.length} helper${old.length > 1 ? 's' : ''} at work for more than a minute: ${old.map((h) => h.what).join(', ')}`);
      left.push(...old.map((h) => h.what));
      if (left.length) tellSpared(left, heard);
      if (old.length && !young.length) return;
      if (old.length && J.sessionReady()) { const w = J.P.person(); sendRequest(`[${w.He} said stop. Silently stop only the background agent${young.length > 1 ? 's' : ''} started a moment ago for what ${w.he} asked just now (${young.map((h) => `"${h.what}"`).join(', ')}); leave every other one at work. Reply with one word: Stopped.]`); return; }
      if (running && J.sessionReady()) { bgAgents = false; { const w = J.P.person(); sendRequest(`[${w.He} said stop. Silently stop any background agent or task still running for what ${w.he} asked before. Reply with one word: Stopped.]`); } }
    }, 1200);
  }
  J.on('harness', (ev) => { if (ev.k === 'tool' && /^(Agent|Task)$/.test(ev.name) && ev.input && ev.input.run_in_background) bgAgents = true; });
  // (the harness reports a tool call and never its result: a tool is at work from its call until the session writes
  // again or the turn ends; one call after another with no word between is the same stretch of work. A helper's own
  // tools are not reported here: claude-code/stream.js)
  J.on('harness', (ev) => {
    if (!ev || ev._late) return;
    if (ev.k === 'tool' || ev.k === 'calling') { if (!toolSince) toolSince = Date.now(); toolNow = { name: ev.name, input: ev.input }; } else if (ev.k === 'text' || ev.k === 'writing' || ev.k === 'end' || ev.k === 'user') { toolSince = 0; toolNow = null; }
    if (ev.k === 'writing' || (ev.k === 'text' && ev.partial && !ev.whole)) writing = true; else if (ev.k === 'tool' || ev.k === 'calling' || ev.k === 'end' || ev.k === 'user' || (ev.k === 'text' && (ev.whole || ev.final))) writing = false;
  });

  const YES_ONLY = /^(?:(?:yes|yeah|yep|yup|sure|ok(?:ay)?|alright|all right|please|go ahead|go on|do it|do that|let'?s(?: do it| go)?|why not|sounds good|now|go)(?:[\s,.!]+|$)){1,4}(?:assistant[\s.!]*)?$/i;
  const NO_ONLY = /^(?:(?:ok(?:ay)?|oh|uh|hmm|well)[\s,]+)?(?:no|nope|nah|not now|not today|not yet|later|maybe later|don'?t|do not|please don'?t|leave it|never mind|skip it|skip)(?:[\s,.!]+(?:thanks|thank you|not now|later|please|assistant|not today))*[\s.!]*$/i;
  // Is something of his going on that "stop everything" could be said of: a turn open, his voice, a background job,
  // a helper or a worker at work. And is a question of his waiting for their answer: a yes he needs (engine/guard/asks.js),
  // an offer of the app's, or a line that ended in a question within the last minute.
  function atWork() {
    if ((J.s.turnOpen && Date.now() - (J.s.turnOpenAt || 0) < 15 * 60e3) || J.s.thinking || (J.isSpeaking && J.isSpeaking())) return true;
    try { if (fs.readdirSync(J.P.data('jobs')).some((x) => x.endsWith('.running'))) return true; } catch {}
    try { if (J.helpers && J.helpers.active().length) return true; } catch {}
    try { if (J.workers && J.workers.active && J.workers.active().length) return true; } catch {}
    return false;
  }
  function asking(offered) {
    if (offered || (J.pendingAsk && J.pendingAsk())) return true;
    try {
      const ended = J.speechEndedAt ? J.speechEndedAt() : 0;
      return !J.isSpeaking() && ended > 0 && Date.now() - ended < 60e3 && /\?["')\]]?\s*$/.test(J.lastSpokenEnd ? J.lastSpokenEnd() : '');
    } catch { return false; }
  }
  const stopsAll = (text, offered) => ALL_RE.test(asKnown(text)) && (ALL_EN_RE.test(asKnown(text)) || (atWork() && !asking(offered)));
  // ---- his request ----
  // "keep going": on from where he was
  let lastCat = '';
  const NEXT = /^\W*(?:(?:ok|okay|and|yes)\W+)?(?:next|next one|what'?s next|skip|skip it|skip that|skip this)(?: please)?\W*$/i;
  // "wait", "hold on", said or typed, from here and from the ears: is his voice sounding with the answer, the word is for the voice;
  // is he at work in silence (or over a line of the wait), it holds the work until they say to go on ("enough", "quiet" never do),
  // also work the app gave him: who gave it takes it back at 'cancelled'
  // more: all they said, when the wait came with words about that work: the mind reads that, held or not, and they are still there. -> is the work held?
  function holdOn(text, via = '', more = '') {
    if (!more && WAIT_RE.test(asKnown(text))) now.wait();          // (also from the ears, with nothing at work)
    const sought = (J.catchUpLooking && J.catchUpLooking()) || (J.localLooking && J.localLooking()) || '';      // (he looks for something they asked for, with no turn open: that is work too)
    J.emit('work:held');
    const holds = WAIT_RE.test(asKnown(text)), work = J.turn && J.turn.hushed ? J.turn.hushed(holds ? !!toolSince : undefined) : false, stopsIt = holds && (work === 'work' || !!sought || Date.now() < onTheWay);
    // (an answer may have been sounding with a tool at work behind it: he wrote it, so he believes they heard it)
    const at = stopsIt && J.place && !J.waitLine.last() ? J.place.cutNow('they said wait') : null;
    J.hush(); endWait();
    if (J.pilot) J.pilot.stop('cancelled');
    const held = stopsIt ? [...new Set([...(holding() ? onHold.asks : []), sought, ...asks, pendingExtra, laneHeld && laneHeld.text])].filter(Boolean).slice(-4) : [];
    if (stopsIt && pendingExtra) logHis(pendingExtra, pendingVia);
    if (stopsIt && laneHeld) logHis(laneHeld.text, laneHeld.via);
    if (stopsIt || !more) logHis(more || text, via);
    if (!holds && J.dropLooking) J.dropLooking();                    // ("that's enough" while he looks something up: its answer is not said either)
    if (!stopsIt) return false;
    cancelJob({ only: 'answer', hold: true });
    onHold = { asks: held, unheard: at && !at.none && at.rest ? ` They had heard ${at.heard} of the ${at.total} sentences you were saying; NOT heard: "${SIDE.inert(at.rest, 400)}".` : '', at: Date.now(), told: false };
    J.log('he said wait: the work is held');
    if (!more) sayWait(L.ack('aside', text));
    return true;
  }
  // ...it goes with their next words, and shorter with a "go on" that comes after something else. (Once his mind has it, it is his to
  // do or to keep: a change that was made stood in the list of what waits, J.holding, long after it)
  const holding = () => { if (onHold && Date.now() - onHold.at > (onHold.told ? 600e3 : 3600e3)) onHold = null; return onHold; };
  // (opts.own: these are their words, whatever the app has put around them)
  function ownNotes(text, opts = {}) {
    if (!opts.own && !SIDE.ownWords(text)) return [];
    const out = [], h = holding(), on = ON.test(text);
    if (h && (on || !h.told)) {
      const what = h.asks.map((a) => `"${SIDE.inert(a, 300)}"`).join(' and ') || 'what you were about to tell them';
      out.push(h.told ? `[If they mean what is on hold since they said wait, ${what}: take it up from where it stood.]`
        : `[On hold since they said wait: ${what}.${h.unheard} Told to go on, take it up from where it stood; changed, do it with the change; one more thing to do beside it, do both; dropped, it is over; else it stays on hold.]`);
      if (J.sessionUp() && J.sessionReady()) J.emit('work:resumed', { sure: on && !h.told });      // (a report they held back is his to tell again: mind/tray.js)
      h.told = true; if (on) onHold = null;
    }
    if (called) out.push('[Called by name.]');
    called = false;
    return out;
  }
  function submit(text, opts = {}) {
    called = opts.trigger === 'wake' || (called && !!pendingExtra);
    J.log(`submit (${J.sessionUp() ? 'session up' : 'NO SESSION'})${opts.barge ? ' [cut in]' : ''}: ${text}`);
    // his own sentences picked up by the microphone are taken out; typed requests are never touched
    // (nor what they say after a silence in which he said nothing: opts.lead, ears/hearing.js)
    const own = L.stripEcho(text, J.recentSaid(90000), opts.trigger, opts.voice, opts.lead, opts.after);
    if (own !== text) { J.log(`removed his own words from the request: ${text.slice(0, 80)} -> ${own.slice(0, 80)}`); text = own; }
    if (!text) {
      J.log('dropped: it was only his own speech');
      return;
    }
    if (!opts.trigger && !opts.barge) J.emit('typed');                 // (typed or tapped: engine/run/idle.js)
    // said, and taken: by the mind or by the app itself. Not his echo (above), not a fragment dropped while he works,
    // not words for their document. It is what "he moved on" counts, engine/guard/asks.js: once, and in their own words
    // (an offer's words take their place below).
    const his = text;
    let counted = false;
    const passed = () => { if (opts.trigger && !counted) { counted = true; J.emit('heard:passed', his); } };
    // (noConsent: a bare yes in Open conversation, ears/ear.js: an answer, never a permission, so written unsigned)
    let via = origin() || (opts.noConsent ? 'app' : '');                                             // (tapped or posted, not said: see logHis)
    // (not a scrap the microphone caught, unless his name came before it: he would talk into their call)
    // ("Wait, make it Friday." and "Wait, also find me a train." are for the work, and ask nobody to be quiet)
    const beside = waits(text);
    now.heard(text, { scrap: !!opts.trigger && opts.trigger !== 'wake' && SCRAP.test(text), waits: beside !== null && !fixes(beside) && !L.wantsIt(beside), busy: busy() || !!J.holding() });
    // An offer he made a moment ago ("Shall we go through them now?"): only a plain yes accepts it, every word of it a
    // yes ("yes", "okay, go ahead", "sure, do it"); a plain no declines it and is remembered by whoever offered.
    // Anything else is simply what they said. (2 Dec 2026 review: "please don't", "ok not now" and "go away" began
    // with a yes-word and were taken as yes, to "from now on do this without asking" among others.)
    // (26 Dec 2026: an offer answered in other words, "I don't want that, remove it", was cleared without a trace, and
    // came back the next day. The mind gets it with their words, and the command that declines it.)
    letGo = pendingOffer && Date.now() < pendingOffer.until + 60e3 ? { ...pendingOffer, at: Date.now() } : null;
    let offered = false;                                            // (an offer of the app's was waiting for these words)
    if (pendingOffer && Date.now() < pendingOffer.until) {
      const said = asKnown(text.trim()), offer = pendingOffer;
      offered = true;
      pendingOffer = null;
      // (the words that go on from here are the offer's, written by the app: never signed as said by him)
      if (YES_ONLY.test(said)) { letGo = null; J.log(`accepted offer: ${offer.text}`); text = offer.text; via = via || 'app'; }
      else if (NO_ONLY.test(said)) {
        letGo = null;
        J.log(`declined offer: ${offer.text.slice(0, 80)}`);
        passed();
        logHis(text, via);
        try { if (offer.declined) offer.declined(); } catch (e) { J.log(`offer decline: ${e.message}`); }
        J.say('Okay.', { interrupt: false });
        return;
      }
    }
    pendingOffer = null;
    const fixed = L.fixMishearings(text);
    if (fixed !== text) { J.log(`mishearing fixed: ${text} -> ${fixed}`); text = fixed; }
    learnVocabulary(text);
    J.s.lastUserText = text;
    // dictation: what he says is typed at his cursor (mind/dictation.js); while it is on, "stop" ends it
    if (J.dictation && !opts.barge && J.dictation.hear(text)) return;
    // (15 Dec 2026: the word was acted on and written nowhere, so the record did not show why he had fallen silent,
    // and a "wait" said after a yes was not there for consent.py to find. Written as his words, by voice or by
    // tap as any line is; and the reply it was said over stays unsaid to its end: mind/replies.js, J.turn.hushed.)
    const k = asKnown(text);                                        // (for the phrases below only: what goes on is their own words)
    if (hushes(k)) { passed(); holdOn(text, via); return; }
    if (QUIET_RE.test(k)) { cancelJob({ only: 'answer' }); passed(); J.send({ t: 'ear', e: 'text', text: text + '  (stopped)' }); return; }
    // A bare "stop" said over his voice stops what he is saying: a helper that has been at work for a while is not what
    // they are stopping (one started a moment ago is: "search the flights" ... "stop"). A second stop, "cancel",
    // "never mind", or a stop with nothing being said, stops everything as before.
    // (14 Dec 2026: "everything" but the background jobs and helpers at work for more than a minute that this request
    // did not start, see cancelJob; a second stop, "stop everything" and "abort" still end those too.)
    if (STOP_RE.test(k) && /\bstop\b/i.test(text) && !/\b(?:cancel|abort|never)\b/i.test(text) && J.isSpeaking() && Date.now() - lastStopAt > 10e3
      && J.helpers && J.helpers.active().length && J.helpers.active().every((h) => Date.now() - h.started > 60e3)) {
      passed(); lastStopAt = Date.now(); cancelJob({ only: 'answer', tell: true }); J.send({ t: 'ear', e: 'text', text: text + '  (stopped)' }); return;
    }
    const all = stopsAll(text, offered);
    if (ALL_RE.test(k) && !all) J.log('not taken as "stop everything" (nothing is at work, or a question of his is waiting): ordinary words');
    if (STOP_RE.test(k) || all) { passed(); lastStopAt = Date.now(); cancelJob({ all: all || /\babort\b/i.test(text) }); J.send({ t: 'ear', e: 'text', text: text + '  (stopped)' }); return; }
    // the queue (mind/tray.js): yes or no to "it is ready, want it now?", its name, "what's in the queue": here, at once
    // (14 Dec 2026: taken by the app, so not a line he said to the mind, and never a yes to anything else: logHis)
    if (J.tray && J.tray.hear(text)) { passed(); J.s.lastSubmit = Date.now(); logHis(text, taken(text, via)); return; }
    // an overview on screen: a topic's name, "next", "all of it", "back" open it here, at once (screen/explore.js)
    if (J.explore && J.explore.hear(text)) { passed(); logHis(text, taken(text, via)); return; }
    // anything else he says while the pilot is at work ends it: the mind gets his words, and a note of what was done
    if (J.pilot && J.pilot.active()) { J.log('pilot: he said something else, so it stops'); J.pilot.stop('another'); }
    { const w = J.pilot && !J.s.turnOpen && J.pilot.again && J.pilot.again(text, via); if (w) { passed(); J.s.lastSubmit = Date.now(); logHis(text, via); if (J.pilot.start(text, { wheel: w })) return; } }
    if (J.pilot && !J.s.turnOpen && J.pilot.fits(text, via) && /\bscroll (?:up|down) \S/i.test(text)) { passed(); J.s.lastSubmit = Date.now(); logHis(text, via); if (J.pilot.start(text)) return; }
    if (J.catchUpTakes && J.catchUpTakes(text)) { passed(); J.s.lastSubmit = Date.now(); logHis(text, via); asks = busy() ? [...asks, text].slice(-4) : [text]; asksAt = Date.now(); return; }        // (features/presence/catchup.js: he looks first)
    let li = L.localIntent(text) || (J.workers && J.workers.asks && J.workers.asks(text) ? { helpers: true } : null);
    // ("you can remove it", said of a thing he has just told them of, is about that thing and not about his page)
    if (li && J.catchUpLive && J.catchUpLive() && ((li.display === 'hide' && /\b(?:remove|clear|get rid of|take away|dismiss)\b/i.test(text) && !/\b(?:screen|page|card|display|window|tab|orb)\b/i.test(text))
      || NEXT.test(text) || ON.test(text))) li = null;           // ("next" is the next thing, not the next song)
    // (a word he told them to say, "Say next when it's boiling.", is to him however long ago: not the next song, page or appointment)
    const toldTo = !!(J.toldToSay && J.toldToSay(text));
    if (toldTo && lastCat !== 'media') li = null;
    // ("continue", said after he was cut off, is his sentence and not the music)
    // (nor is it the music within a minute of his voice, unless the music is what they last spoke of; and never while he is still writing)
    const h = holding();
    if (h && ON.test(text) && !(h.told && lastCat === 'media')) li = null;
    const cutOffAt = ON.test(text) && !(h && !h.told) && !(J.explore && J.explore.active()) && !!(opts.barge || (lastCat !== 'media' && J.tray && J.tray.cutNote && J.tray.cutNote()));
    if (li && (cutOffAt || (li.cat === 'media' && (ON.test(text) || (NEXT.test(text) && !J.s.thinking && !J.s.turnOpen)) && lastCat !== 'media' && J.speechEndedAt && Date.now() - J.speechEndedAt() < 60e3))) li = null;
    // (an error in what the app answers by itself must not cost them their words: "keep going" was heard and lost)
    lastCat = li ? li.cat || 'app' : '';
    if (li && li.run) J.s.askedAt = Date.now();          // ("undo that" is about nothing from before it: local-actions.js)
    if (li) { passed(); try { J.runLocal(li, text, !!opts.trigger); } catch (e) { J.log(`the app could not answer that itself, so the mind does: ${String((e && e.stack) || e).split('\n').slice(0, 2).join(' |')}`); sendRequest(text); } return; }
    // he talked over Assistant: stop that line of thought and answer what he said, knowing where he was cut off
    // (over "One moment." nothing of an answer was cut off, and stopping killed the work they were waiting for:
    // those are words said while he works, below)
    if ((opts.barge && !J.waitLine.last()) || cutOffAt) {
      passed(); J.s.askedAt = Date.now();
      const wasWorking = busy();
      // (cut off while he was still looking it up, what they asked before went with the reply: "is the ferry on time?", then "has Robin written?", and the ferry was never told)
      const open = J.s.turnOpen && Date.now() - (J.s.turnOpenAt || 0) < 15 * 60e3 ? asks.slice(-3) : [];
      const said = J.turn.takeCutOff().replace(/\s+/g, ' ').slice(0, 300);
      clearTimeout(extraTimer); pendingExtra = ''; pendingVia = ''; fixing = false;
      if (wasWorking && J.sessionUp()) { J.harness.interrupt(); J.s.turnOpen = false; }
      J.s.lastSubmit = Date.now();
      logHis(text, via);
      setThinking(true); J.s.lastOut = Date.now() + 1500;
      feedbackLog('cut in', text);
      const w = J.P.person(), note = J.tray && J.tray.cutNote ? J.tray.cutNote(text) : '';      // (always taken: it is spent with these words)
      if (stopsFirst(text) && J.tray && J.tray.over) J.tray.over();
      const owed = / never reached /.test(note) ? [] : open;             // (that note says itself whether the answer still comes)
      const msg = `[${w.He} cut you off while you were saying: "${said}".${note} Answer what ${w.he} say${w.s} now first, always ("I don't know" is an answer too). Only if it is still about that or adds to it, keep the thread: on from there, never over again${owed.length ? `; what ${w.he} did not hear of your answer to ${owed.map((a) => `"${a.replace(/[\[\]"]/g, '').replace(/\s+/g, ' ').trim().slice(0, 140)}"`).join(' and ')}, short` : ''}. Ended, dropped or left for something else, in whatever words, it is over: not a word of it unless ${w.he} ask${w.s}${open.length ? `; what ${w.he} asked you to do still gets done, with any change ${w.he} made` : ''}. ${w.He} said: ${text}${bareNo(text)}]`;
      asks = [...open, text]; asksAt = Date.now();
      soon(msg, { heard: text }, wasWorking ? 700 : 0);
      return;
    }
    // ("Eighteen." seconds after they asked: the ears held it to the bar of so short a word, and it was dropped here at the full one: the same bar as theirs now)
    const short = text.trim().split(/\s+/).length < 3;
    const scrap = short && !opts.typed && !toldTo && ((SCRAP.test(text) && !(noteTurn === 2 && ANSWERS.test(text))) || opts.voice < (Date.now() - J.s.lastSubmit < 10e3 ? 0.45 * 0.7 : 0.45)) && !REFUSAL.test(text);
    // the catch-up was about to go on by itself, or a report to be told, and nothing of it was said: their words come first, not behind it
    if (!scrap && !stopsFirst(text) && ((J.catchUpWaits && J.catchUpWaits()) || (J.tray && J.tray.untell && J.tray.untell()))) {
      passed(); J.log('they spoke first, so it waits'); sendGen++;
      if (J.harness) J.harness.interrupt();
      if (J.turn && J.turn.silenced) J.turn.silenced();
      J.s.turnOpen = false; J.s.lastSubmit = Date.now(); logHis(text, via); setThinking(true); asks = [text]; asksAt = Date.now();
      soon(text);
      return;
    }
    // while the harness is still on the previous request, short fragments are dropped and the rest is merged and
    // marked as an addition, so a spoken afterthought does not derail the task
    // (14 Dec 2026: for as long as the turn is open, not only for three minutes; and they are told at once that it was
    // heard. In the week before, fifteen requests were made behind a running turn: the next word came 16 s later at the
    // median, 49 s for one in ten, with nothing in between, and one was asked again.)
    if (busy()) {
      // (14 Dec 2026, security review: a fragment was dropped unwritten, "no don't" and "not that" among them, for up
      // to fifteen minutes of an open turn: the mind never heard the no, and the yes before it still held in the
      // record. A short no is his words: written, and given to the mind at once as a no to what is in progress.)
      // (29 Dec 2026: what is typed is no scrap the microphone caught: one word on its own is often the one he had misheard)
      if (scrap) { J.log(`dropped fragment while busy: ${text}`); return; }
      passed();
      // (a wait or a stop with more behind it: "Hang on, the phone.", "Hold on, let me read it first.", "Never mind, carry on with the kites." The
      // work is held, and his mind, which reads all of it at once, goes on with it, changes it or lets it go. No list of the app's tells these apart)
      if ((beside !== null || stopsFirst(text)) && holdOn('wait', via, text)) { J.s.lastSubmit = Date.now(); setThinking(true); asks = [text]; asksAt = Date.now(); soon(text, { heard: text }); return; }
      // What was said before is named ("did you use the new route?" and, a few seconds later, "I've found
      // the map": only the second was answered, and the first had to be asked again some minutes on.
      // Three requests in a row: the page asked for first was never shown), so that none of it is left behind.
      // (14 Dec 2026: it said "answer every one of them in this answer, the earlier first", so a question asked
      // behind long work waited for all of that work. The new one is answered now, before the next step, and the
      // work goes on after it: the conversation stays free while he works.)
      // no: a short no said after it, or alone. One request for both: a second one sent at once would take the
      // place of the first while its notes are gathered (sendRequest).
      const flush = (no) => {
        clearTimeout(extraTimer);
        if (Date.now() < onTheWay) { extraTimer = setTimeout(() => flush(null), 100); return; }      // (read before the request it is about, a correction corrects nothing)
        const t = pendingExtra, tv = pendingVia, fixed = fixing; pendingExtra = ''; pendingVia = ''; fixing = false;
        // (a line that holds a tapped piece is a tapped line: written 1.8 s after its last piece, the three seconds
        // in which a tap is known were over, and a tapped "yes go ahead" with a spoken word after it was signed as said)
        if (t) logHis(t, tv);
        if (no) logHis(no.text, no.via);
        const W = J.P.person(), before = asks.slice(-3).map((a) => `"${a.replace(/\s+/g, ' ').slice(0, 140)}"`).join('; ');
        const refusal = no ? `${W.He} said "${no.text.replace(/[\[\]"]/g, '').replace(/\s+/g, ' ').trim()}" while you were still working: it is a no, or a correction, to what is in progress. Do not go on with the step it is about, and take nothing ${W.he} said before as a yes to it; if it is not clear what ${W.he} mean${W.s}, stop there and ask in one short sentence.` : '';
        const upTo = lastReplyAt > (J.s.lastSubmit || 0) ? SIDE.inert(L.sentences(lastReply).pop(), 160) : '';
        const lost = fixed ? `what you had written before you read this ${W.he} did not hear${upTo ? ` beyond "${upTo}"` : ''}, so what of it still holds is said now, short, with the change` : '';
        if (t) { asks.push(t); asks = asks.slice(-4); asksAt = Date.now(); }
        if (!t) { sendRequest(`[${refusal}${lost ? ` ${lost.replace(/^w/, 'W')}.` : ''}${before ? ` (What ${W.he} asked before: ${before}.)` : ''}]`, { own: true }); return; }
        sendRequest(`[${W.He} said this while you were still working on what ${W.he} asked before${before ? ` (${before})` : ''}. If it changes or cancels that, follow it (a few words with another number, name, day or colour are a correction: make it and say the new one, never ask whether it is one)${lost ? `; ${lost}` : ''}. If it adds to that, take it in. If it is something else, it is one more request, not a replacement: answer it now, in a sentence or two, before your next step, then carry on with what you were doing. The earlier request still gets its answer when its work is done: leave none without one${refusal ? `. After it, ${refusal.replace(/^./, (ch) => ch.toLowerCase())}` : ''}: ${t}${bareNo(t)}]`);
      };
      if (short && REFUSAL.test(text) && Date.now() >= onTheWay) { overtaken(); flush({ text: text.trim(), via }); return; }
      // (waited: how long these words were already held, below: that much less of the 1.8 s in which more may follow)
      const merge = (text, by, waited = 0) => {
        if (fixes(text)) { overtaken(); waited = Math.max(waited, 1500); }      // (sent at once: it is to be read before the next step)
        if (!pendingExtra && !opts.led && !J.toldToWait() && !J.isSpeaking() && !L.isQuiet() && Date.now() - J.lastSayAt() > 4000) { sayWait(L.ack('noted', text)); notedAt = waitLineAt; }
        pendingExtra = (pendingExtra ? pendingExtra + ' ' : '') + text;
        pendingVia = pendingVia || by;
        clearTimeout(extraTimer);
        extraTimer = setTimeout(() => flush(null), Math.max(300, 1800 - waited));
      };
      // The second lane (mind/lane.js). 15 Dec 2026, measured live: a question asked seven seconds into a look-up
      // whose one tool call ran for thirty was merged as above, and answered 29 s later with the look-up: the
      // session reads what is sent mid-turn only between two tool calls. So when a tool of the open turn has been
      // at work for more than two seconds (toolSince, as for the "still on it" line) and these words are a question
      // or a short request, a session with no tool is asked first, for at most four seconds. Its answer is said,
      // both sides are written as any exchange is (his words as his, by voice or by tap; the answer by the voice
      // when it is said), and the conversation gets a note that asks for nothing. Anything else (DEFER, slow, off,
      // an answer that claims an action) is the way above, unchanged, with nothing said twice.
      // What stays as it was: every stop, quiet, yes, no and queue word was taken before this point; a short no
      // went at once, above; words with a no in them that are not a question are never held here (a no or a
      // correction goes to the mind at once); and in quiet mode or muted nothing is asked (its answer would be
      // written as said and never heard). The answer is spoken and recorded, nothing else: it is never his yes,
      // and never an instruction to the conversation.
      // (he said more while the lane was being asked: both go to the mind, in the order he said them)
      if (laneHeld) { const h = laneHeld; laneHeld = null; try { J.lane.drop('another'); } catch {} merge(h.text, h.via); }
      else {
        const kind = J.lane && !J.toldToWait() && J.s.turnOpen && toolSince && Date.now() - toolSince > 2000 && !pendingExtra && !L.isQuiet() && !(J.isMuted && J.isMuted()) ? J.lane.fits(text) : '';
        if (kind === 'question' || (kind === 'short' && !REFUSAL.test(text))) {
          const mine = laneHeld = { text: text.trim(), via };
          const back = (r) => {
            if (laneHeld !== mine) return;                           // (already handed to the mind with what he said next)
            laneHeld = null;
            // (a stop takes what was waiting to be handed over with it, as it does pendingExtra: cancelJob)
            if (r.why === 'cancelled') { J.log(`dropped with the stop: ${mine.text.slice(0, 80)}`); return; }
            if (!r.answer) { merge(mine.text, mine.via, r.ms || 0); return; }
            logHis(mine.text, mine.via);
            const note = J.lane.note(mine.text, r.answer);
            // The tool is still at work: the note being handed over ('user') is not the session writing again, so a
            // second question finds the lane too.
            if (J.s.turnOpen && J.sessionUp() && J.sessionReady()) { const since = toolSince, at = toolNow; sendRequest(note, { noWait: true }); toolSince = toolSince || since; toolNow = toolNow || at; }
            else J.lane.later(note);                                 // (the work ended meanwhile: told with his next request)
            J.say(r.answer, { interrupt: false, mind: true });      // (the note above tells the mind)
          };
          J.lane.ask(mine.text, { working: asks.slice(-1)[0] || '' }).then(back, (e) => { J.log(`lane: ${e && e.message}`); back({ answer: '', why: 'error', ms: 0 }); });
          return;
        }
      }
      merge(text.trim(), via);
      return;
    }
    passed();
    J.s.lastSubmit = J.s.askedAt = Date.now();
    logHis(text, via);
    asks = [text]; asksAt = Date.now();
    // an order for the window in front, with nothing else open: the screen pilot (unless "screenPilot": "main")
    if (J.pilot && !J.s.turnOpen && J.pilot.fits(text, via) && J.pilot.start(text)) return;
    if (short && TURNS.test(text) && J.catchUpLooking && J.catchUpLooking()) J.emit('work:held');      // ("what's new?", "no, don't": features/presence/catchup.js)
    if (J.dropLooking && fixes(text)) J.dropLooking(true);          // ("What's on today?", "No, tomorrow I mean.": the answer to the first is not said, and the mind knows what is corrected)
    setThinking(true); J.s.lastOut = Date.now() + 1500;
    sendRequest(text, { heard: text, led: opts.led });
  }

  // ---- to the harness ----
  // opts.quiet: a request of his own schedule, not asked just now: no "working on it" lines, and its answer is spoken
  // only if it begins with TELL: (mind/replies.js)
  // (after an interrupt: what was stopped has a moment to end)
  function soon(text, opts, ms = 700) { const n = stops; onTheWay = Date.now() + ms + WAIT_MAX; setTimeout(() => { if (n === stops) sendRequest(text, opts); }, ms); }
  function sendRequest(text, opts = {}) {
    // (a note nobody waits for is never what is asked again after a failure or for a new session: their request is, while it is still open)
    // (with no turn open and something they asked, the note is what carries it: "what's new?", features/presence/catchup.js)
    const note = !!opts.noWait && (J.s.turnOpen || !asks.length);
    if (!note) { lastSent = text; lastSentAt = Date.now(); lastQuiet = !!opts.quiet; again = null; } else if (!J.s.turnOpen) lastSent = '';
    noteTurn = !note ? 0 : J.s.turnOpen ? noteTurn || 1 : 2;
    // He asks while a housekeeping request is being worked on in silence (the journal before a fresh session): the
    // silence ends there, or his answer is written into it and never said. (9 Dec 2026, 22:34: "what's the status of
    // the stuff you are doing?" was answered inside the journal's turn, unheard, and the session was restarted.)
    if (silent && !opts.quiet) { silent.asked = true; J.turn.silence(false, 'asked'); J.log('he asked during housekeeping: its silence is lifted'); }
    if (!J.sessionUp() || !J.sessionReady()) {
      J.sendToHarness([...(opts.quiet ? [] : ownNotes(text, opts)), text].join(' '));      // queued until the session is ready
      // (it is a request all the same: its answer, when the session is up, was taken for something nobody asked for)
      J.emit('request', { text, quiet: !!opts.quiet, raw: text });
      if (!opts.quiet && !J.isSpeaking()) J.say((J.running && J.running.say()) || L.ack('restarting'), { interrupt: false });
      J.log(`queued until the session is ready: ${text.slice(0, 80)}`);
      return;
    }
    // The lines of a wait, on one clock: what a tool at work says of itself, as soon as it is known and if it has to do with
    // what they asked; with nothing such to say, that he is still at it, at `ackAfter`. (Eight seconds: "One moment." at two to
    // four came before a third of 270 answers, and two in three of those were there within five more.) Then "still ..." for as
    // long as nothing is said: minutes of silence are asked
    // about, or taken for a hang. Never over his voice or theirs, muted, in quiet mode or while the answer is being
    // written; never the same line twice running.
    // (a note that nobody waits for leaves the clock of the work that goes on alone)
    if (!opts.noWait) endWait();
    const asked = Date.now(), first = (settings.ackAfter || 8) * 1000;
    let lines = asked - notedAt < 5000 ? 1 : 0, lastLine = '', lineAt = asked;
    const hearing = () => J.s.earState === 'listening' || J.s.earState === 'transcribing';
    // (one that could not be said, the volume at nothing, counts: it is not tried four times a second)
    const sayLine = (line, names) => { if (!line || line === lastLine) return; lines++; lastLine = line; lineAt = Date.now(); if (sayWait(line) !== false) ackAt = names ? lineAt : 0; };
    const slow = (tool) => L.ack('slow', J.s.lastUserText, tool && fitsAsked(J.s.lastUserText, tool.name, tool.input) ? tool : null);
    if (!opts.noWait) answered = false;
    if (!opts.quiet && !opts.noWait) waitTimer = setInterval(() => {
      const now = Date.now();
      // (J.s.thinking is the orb's, and off while he speaks)
      if (!(J.s.thinking || J.s.turnOpen)) { endWait(); return; }
      // (led: words of a talk he leads step by step, which may be for somebody else in the room: a line only once he does something for them)
      if (opts.led && !lines && !toolSince) return;
      if (answered || writing || J.isSpeaking() || hearing() || L.isQuiet() || (J.isMuted && J.isMuted())) return;
      if (!lines && J.lastSayAt() <= asked) {
        const known = toolNow && !L.tellsHim(J.s.lastUserText) && fitsAsked(J.s.lastUserText, toolNow.name, toolNow.input) && L.startLine(toolNow.name, toolNow.input);
        // ("Still on it." is a second line: nothing was said yet that it could be still at)
        if (known) sayLine(L.ack('working', J.s.lastUserText, toolNow), true); else if (now - asked >= first) sayLine(L.ack('working', J.s.lastUserText));
        return;
      }
      const silent = now - Math.max(lineAt, J.lastSayAt(), J.speechEndedAt ? J.speechEndedAt() : 0);
      if (silent < (lines > 1 ? 40000 : 16000)) return;
      const line = (J.running && J.running.say()) || slow(toolNow || J.turn.currentTool());
      sayLine(line === lastLine ? slow(null) : line);
    }, 250);
    const req = { text, prefix: [], wait: [], quiet: !!opts.quiet, words: opts.heard || (text === J.s.lastUserText ? text : '') };
    const own = opts.quiet ? [] : [...ownNotes(text, opts), ...now.note(!opts.noWait, SIDE.ownWords(text), opts.led)];          // (first: what is on hold is not also listed as waiting)
    J.emit('request:compose', req);
    if (opts.heard === text && bareNo(text)) req.prefix.push(`[${bareNo(text).trim()}]`);
    if (letGo && !opts.quiet) {
      if (Date.now() - letGo.at < 60e3) req.prefix.push(`[The app had just made them an offer: a plain yes would have asked you "${SIDE.inert(letGo.text, 200)}". It is let go now.${letGo.how ? ` If what they say declines it, run this once, so that it does not come back: ${SIDE.inert(letGo.how, 300)}` : ''}]`);
      letGo = null;
    }
    req.prefix.push(...own);
    setThinking(true); J.s.lastOut = Date.now() + 1500;
    setStatus('Thinking');
    if (!req.wait.length) { finishSend(req); return; }
    const gen = ++sendGen; onTheWay = Date.now() + WAIT_MAX;
    Promise.race([Promise.allSettled(req.wait), new Promise((res) => setTimeout(res, WAIT_MAX))]).then(() => {
      if (gen !== sendGen) { J.log(`request dropped while its notes were gathered: ${text.slice(0, 60)}`); return; }   // cancelled, or another came first
      finishSend(req);
    });
  }
  const WAIT_MAX = 1500;
  let sendGen = 0;
  function finishSend(req) {
    onTheWay = 0;
    const full = [...req.prefix, req.text].join(' ');
    J.emit('request', { text: full, quiet: !!req.quiet, raw: req.text });       // raw: the request itself, without the notes in front
    try { fs.writeFileSync(J.P.data('submit.flag'), String(Date.now())); } catch {}   // lets the slow prompt hooks skip themselves
    J.sendToHarness(full, req.quiet ? '' : req.words);              // (words: all that the panel shows of it)
  }
  // A request of Assistant's own (housekeeping): nothing of its answer is spoken or shown; done() when it ends
  // It must never outlive its session: if the session ends first (a crash, a restart) or the turn never ends, the
  // silence is lifted and done(false) is called, so his next answer is spoken and a late callback cannot fire.
  const SILENT_MAX = 15 * 60e3;
  function sendSilently(text, done) {
    if (silent) endSilent(false, 'replaced by another');
    silent = { done, at: Date.now(), timer: setTimeout(() => endSilent(false, 'timed out'), SILENT_MAX) };
    J.turn.silence(true);
    J.sendToHarness(text);
  }
  function endSilent(ok, why) {
    if (!silent) return;
    const s = silent; silent = null; clearTimeout(s.timer);
    J.turn.silence(false); if (!s.asked) setThinking(false);
    if (ok && s.asked) { ok = false; why = 'he asked something meanwhile'; }   // (whoever sent it does not go on as if nothing happened)
    if (!ok) J.log(`silent request dropped (${why})`);
    try { s.done && s.done(ok); } catch (e) { J.log(`silent request callback: ${e.message}`); }
  }
  // 23 Dec 2026: any end of its turn was a success: a tidy that got only the notice of the usage limit was written down
  // as done. A turn the session could not make (known as in mind/replies.js, which hears nothing of a silent turn) is
  // told to whoever sent it, and a usage limit to the app (features/models/usage.js).
  J.on('harness', (ev) => {
    if (!silent || silent.asked || ev.k !== 'text' || !ev.final || ev.partial || ev._late) return;
    if (!ev.err && !/^\s*API Error\b/i.test(String(ev.text || ''))) return;
    silent.failed = String(ev.text || ev.err).slice(0, 120);
    if (J.harness) J.harness.handleError(ev.text, ev.err || '', { asked: false });
  });
  J.on('turn:end', () => endSilent(!(silent && silent.failed), silent && silent.failed));
  J.on('session:lost', () => endSilent(false, 'the session ended'));

  // What ends the lines of a wait: the end of the turn, a stop or a "wait". Anything said meanwhile only begins the silence
  // anew: after a sentence before a tool, or an answer with a question of theirs still behind it, minutes went by without a word.
  // Once the answer is written there is nothing to wait for, unless the work goes on after it.
  J.on('reply', (r) => { if (r && r.final && !r.aside) answered = true; });
  J.on('harness', (ev) => { if (ev && (ev.k === 'tool' || ev.k === 'calling')) answered = false; });
  J.on('turn:end', (e) => { if (e && e.more) answered = false; else endWait(); });
  // for the next session (a restart follows): announced when that one is ready, or its answer is taken for something nobody asked for
  function retryLastRequest() { if (lastSent && Date.now() - lastSentAt < 600000) { J.queueRequest(lastSent); again = { text: lastSent, quiet: lastQuiet }; } }
  J.on('session:ready', () => {
    const r = again; again = null;
    if (!r) return;
    if (!r.text.startsWith('[')) { asks = [r.text]; asksAt = Date.now(); }
    J.emit('request', { ...r, raw: r.text });
  });

  J.route('/ask', (req, res) => {
    if (req.method !== 'POST') { res.writeHead(405).end(); return; }
    J.readBody(req, (m) => { const t = String(m.text || '').trim(); if (t) { J.s.viaApi = Date.now(); submit(t); } res.writeHead(t ? 200 : 400).end(t ? 'ok' : 'no text'); });
  });

  Object.assign(J, {
    submit, holdOn, holding: () => { const h = holding(); return h && !h.told ? h : null; }, sendRequest, sendSilently, cancelJob, retryLastRequest, idle, setThinking, setStatus, feedbackLog,
    status: () => status, lastRequest: () => ({ text: lastSent, at: lastSentAt }),
    offer: (text, ms = 90000, declined = null, how = '') => { pendingOffer = { text, until: Date.now() + ms, declined, how }; },
    offerTests: { YES_ONLY, NO_ONLY }, offerPending: () => !!pendingOffer && Date.now() < pendingOffer.until,
  });
};
module.exports.hushes = hushes;
