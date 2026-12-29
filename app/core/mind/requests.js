// What he asks, from the microphone or typed: the echo guard, misheard words, "stop", cutting in, afterthoughts while
// Assistant is busy, instant local actions (engine/run/local.js), and finally the harness.
// Offers J.submit(text, opts), J.sendRequest(text), J.sendSilently(text, done), J.cancelJob(), J.retryLastRequest(),
// J.idle(), J.setThinking(on), J.setStatus(s), J.offer(text, ms) and J.turn (the reply module's per-request state).
//
// Before a request goes to the harness, 'request:compose' is emitted with { text, prefix: [] }: any module can add a
// bracketed note (the display: what is on screen; the brain: the recap after a restart; replies: a nudge).
// A module whose note takes time (the memory search) pushes a promise to req.wait instead of blocking: the request
// waits for it, at most WAIT_MAX, while the orb, the voice and the ears carry on.
'use strict';
const { asKnown } = require('../engine/settings/paths');      // (their name for the assistant, as the built-in phrases have it)
const fs = require('fs');
const path = require('path');
const { execFile } = require('child_process');
const SIDE = require('./side');

module.exports = function requests(J) {
  const L = J.L, settings = J.settings;
  const STOP_RE = /^\s*(?:(?:no|ok|okay|uh|um|oh|hey|yeah|please)[,.]?\s+){0,2}(?:assistant[,.]?\s+)?(?:stop(?: (?:talking|it|that|now|please))?|cancel(?: that)?|never\s?mind|abort|shut up|be quiet)\W*(?:assistant\W*)?$/i;
  const HUSH_RE = /^\s*(?:(?:ok|okay|no|hey)[,.]?\s+)?(?:assistant[,.]?\s+)?(?:wait|hold on|hang on|one (?:sec|second|moment)|enough|that'?s enough|quiet|silence)\W*(?:assistant\W*)?$/i;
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
  let againFor = '';                // the waiting question he has asked to hear the answer to again (submit): who asks, and what
  let pendingExtra = '', pendingVia = '', extraTimer = null, pendingOffer = null, letGo = null, slowTimer = null;
  let lastSent = '', lastSentAt = 0, silent = null, bgAgents = false;
  let asks = [];                    // what he asked in the answer that is being made, in order (his words)
  let laneHeld = null;              // his words while the second lane is asked about them (mind/lane.js): { text, via }
  // the lines said while an answer is awaited (sendRequest): their timers, when one of them was last said, and since
  // when the session has been at work with a tool and no word (its 'harness' events: a tool call, then nothing)
  let gapTimer = null, waitLineAt = 0, toolSince = 0, toolNow = null;      // (toolNow: the tool at work, for the line that says so)
  // ...and whether it is writing words now ('writing', claude-code/stream.js: a block of text has its first letter).
  // What it writes is about to be said: no line of the wait goes on top of it. (26 Dec 2026, a week of logs: 16 of
  // 39 such lines came two seconds or less before the answer.) Until that block is over (its last hand-over is
  // marked `whole`), it goes to a tool, ends, or takes a request. Not until the tool is known: a call is reported
  // when it has been written out, and a page takes most of a minute to write, in which nothing would be said.
  let writing = false;
  // The first word (mind/front.js) will not be said for the request that is open: when it was told so, 0 if not.
  // (Not when it was another request's line that was dropped: this one's may still come.)
  let noFirstAt = 0;
  J.on('front:said', (m) => { if (m && !m.said && m.why !== 'another') noFirstAt = Date.now(); });
  J.on('cancelled', () => { writing = false; });                 // (a stopped turn may have no end: claude-code/stream.js)
  J.on('session:lost', () => { writing = false; });
  const endWait = () => { clearTimeout(slowTimer); clearInterval(gapTimer); };
  const sayWait = (line) => { waitLineAt = Date.now(); return J.say(line, { interrupt: false }); };

  // ---- the orb's "working" state: a request is open in the harness, until its answer is written ----
  function setThinking(on) { if (J.s.thinking !== on) { J.s.thinking = on; J.send({ t: 'think', on }); } }
  setInterval(() => {
    const busy = J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3;
    if (busy) { const want = !J.isSpeaking(); if (J.s.thinking !== want) setThinking(want); }
    else if (J.s.thinking && (Date.now() - J.s.lastOut > 2500 || J.isSpeaking())) setThinking(false);
  }, 400);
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
  function logHis(text, via) {
    if (!via) return J.brain.logTurn('user', text);
    const k = via === 'tap' ? 'viaTap' : 'viaApi', was = J.s[k];
    J.s[k] = Date.now();
    try { return J.brain.logTurn('user', text); } finally { J.s[k] = was; }
  }
  // A no is never proof of anything, so it is always written as said, whoever took it: what takes a yes back must not
  // be lost to the guards. consent.py's NO, and "not": the same words (a Python pattern cannot be read from here).
  const REFUSAL = /\b(?:no|nope|don'?t|do not|not|wait|stop|cancel|never|hold on|not yet|change|n\u00e3o|nao|espera|non|attends|annule|nein|warte|skip|leave|ignore|abort|nah|never ?mind|hang on|think|tomorrow|shut up|scrap|nobody|no one|kill|para|nicht)\b|n['\u2019]t\b/i;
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
  let lastReplyAt = 0;
  J.on('reply', () => { lastReplyAt = Date.now(); });
  const answering = () => !!(J.isSpeaking && J.isSpeaking() && lastReplyAt && Date.now() - lastReplyAt < 120e3 && J.lastSayAt && J.lastSayAt() - lastReplyAt < 1500);
  // Has he said the question that waits for their yes (engine/guard/asks.js)? It is noted when the command is held, before
  // the mind has put it into words: the sentence said before the command is often still being said then, and a line
  // of the app's own ("Still on it.") may follow. So: a line of the mind's reply went to the voice after the question
  // was noted (not kept back while they talk: 'spoken', voice/speech.js, in the same breath as its 'reply'), he has
  // finished everything since, and nothing is kept back. A question kept back and said later does not count here:
  // its yes is taken the usual way.
  let replySaidAt = 0, replyNow = false;
  J.on('reply', () => { replyNow = true; queueMicrotask(() => { replyNow = false; }); });
  J.on('spoken', () => { if (replyNow) replySaidAt = Date.now(); });
  const askSpoken = (ask) => !!ask && !J.isSpeaking() && replySaidAt > ask.at * 1000 && (J.speechEndedAt ? J.speechEndedAt() : 0) > J.lastSayAt() && !(J.heldSpeech && J.heldSpeech());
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
    const old = (started) => started > 0 && Date.now() - started > AT_WORK && !(turnFrom && started >= turnFrom);
    // (with nothing else there to stop, no answer being made or said and nothing started a moment ago, the word is
    // meant for that work: it stops)
    let other = !!(J.s.turnOpen || J.s.thinking || answering() || (J.pilot && J.pilot.active()));
    const heard = J.s.lastUserText, left = [];                     // (left: what this stop spared, by name)
    try { for (const f of fs.readdirSync(J.P.data('jobs')).filter((x) => x.endsWith('.running'))) if (!old(fs.statSync(path.join(J.P.data('jobs'), f)).mtimeMs)) other = true; } catch {}
    if (J.helpers && J.helpers.active().some((h) => !old(h.started || 0))) other = true;
    const all = !!o.all || !other || Date.now() - lastCancelAt < 10e3;
    lastCancelAt = Date.now();
    const spare = (started) => !all && old(started);
    J.hush();
    endWait(); clearTimeout(extraTimer); pendingExtra = ''; pendingVia = '';
    if (J.harness) J.harness.interrupt();
    J.s.turnOpen = false; setThinking(false); sendGen++;
    J.emit('cancelled');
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
    if (ev.k === 'tool') { if (!toolSince) toolSince = Date.now(); toolNow = { name: ev.name, input: ev.input }; } else if (ev.k === 'text' || ev.k === 'writing' || ev.k === 'end' || ev.k === 'user') { toolSince = 0; toolNow = null; }
    if (ev.k === 'writing') writing = true; else if (ev.k === 'tool' || ev.k === 'end' || ev.k === 'user' || (ev.k === 'text' && (ev.whole || ev.final))) writing = false;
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
  // A plain yes of one or two words, said while his turn is still open, is the answer to the question that waits for
  // their yes only when he has said that question to its end (askSpoken, above). "Okay" said while he is still
  // describing what he is about to do, or before he has asked, is no yes to it. The question is read at this moment,
  // not as it was up to a second ago: another command may have been held since, and this is no yes to that one.
  // Said, not tapped or posted, and no bare yes of the open conversation: it is written as any words of theirs are
  // (logHis), and whether it counts is for engine/guard/consent.py and the guard.
  const answersAsk = (text, via, opts) => {
    if (!opts.trigger || via || !YES_ONLY.test(asKnown(text.trim())) || !J.pendingAsk) return false;
    if (J.pendingAsk.look) J.pendingAsk.look();
    return askSpoken(J.pendingAsk());
  };
  const SAY_AGAIN = 'Sorry, say that once more.';
  const stopsAll = (text, offered) => ALL_RE.test(asKnown(text)) && (ALL_EN_RE.test(asKnown(text)) || (atWork() && !asking(offered)));
  // ---- his request ----
  // The Yes or No on the card of the question that waits (screen/press.py: a real press, seen by the window itself). It
  // answers that question and no other, so it goes to the record with the question's own time, signed, and the mind is
  // told what it was. A press on a card whose question is over does nothing.
  let pressedAt = 0;
  function pressed(at, yes) {
    const ask = J.pendingAsk && J.pendingAsk();
    if (!ask || ask.at !== at || at === pressedAt) { J.log('a press on a question that is over, or answered already: nothing done'); return false; }
    pressedAt = at;
    const word = yes ? 'Yes.' : 'No.', W = J.P.person();
    J.log(`pressed on the card: ${word}`);
    J.hush();
    J.brain.logTurn('user', word, { pressed: at });
    J.emit('heard', word);                                          // (a no takes the question away: engine/guard/asks.js)
    J.s.lastSubmit = Date.now(); J.s.lastUserText = word;
    if (J.pilot && J.pilot.isAnswer(word)) { J.pilot.answer(word); return true; }
    if (!J.s.thinking) { asks = [word]; setThinking(true); J.s.lastOut = Date.now() + 1500; }
    sendRequest(`[${W.He} pressed ${yes ? 'Yes' : 'No'} on the card of the question that was waiting for ${W.his} yes. It is ${W.his} answer to that question, and to nothing else.${yes ? ' Do that now.' : ' Do not do it, and do not ask again.'}]`, { heard: word });
    return true;
  }
  function submit(text, opts = {}) {
    J.log(`submit (${J.sessionUp() ? 'session up' : 'NO SESSION'})${opts.barge ? ' [cut in]' : ''}: ${text}`);
    // his own sentences picked up by the microphone are taken out; typed requests are never touched
    // (nor what they say after a silence in which he said nothing: opts.lead, ears/hearing.js)
    const own = L.stripEcho(text, J.recentSaid(90000), opts.trigger, opts.voice, opts.lead, opts.after);
    if (own !== text) { J.log(`removed his own words from the request: ${text.slice(0, 80)} -> ${own.slice(0, 80)}`); text = own; }
    if (!text) {
      J.log('dropped: it was only his own speech');
      // (25 Dec 2026: an answer in his words, taken out whole while a question waited for their yes, was dropped
      // without a word and they waited for nothing. He asks to hear it again: once for that question, however often
      // its command is held, and only once he has said the question (askSpoken: before that it is the sentence
      // before it coming back); never for words said over him or while he speaks, which are his own, nor for
      // anything not said; and as a statement, so that no yes can be taken for a yes to this line: engine/guard/consent.py)
      const ask = !!opts.trigger && !opts.barge && J.pendingAsk && J.pendingAsk();
      if (!ask) againFor = '';
      else if (againFor !== `${ask.source}|${ask.what}` && askSpoken(ask)) { againFor = `${ask.source}|${ask.what}`; J.say(SAY_AGAIN, { interrupt: false }); }
      return;
    }
    // said, and taken: by the mind or by the app itself. Not his echo (above), not a fragment dropped while he works,
    // not words for their document. It is what "he moved on" counts, engine/guard/asks.js: once, and in their own words
    // (an offer's words take their place below).
    const his = text;
    let counted = false;
    const passed = () => { if (opts.trigger && !counted) { counted = true; J.emit('heard:passed', his); } };
    // (noConsent: a bare yes in Open conversation, ears/ear.js: an answer, never a permission, so written unsigned)
    let via = origin() || (opts.noConsent ? 'app' : '');                                             // (tapped or posted, not said: see logHis)
    // The screen pilot (mind/pilot.js, 15 Dec 2026) asked for a yes, and these words are a yes or a no: written as any
    // words of his are, which is where the guard looks for them, and the pilot told. The guard decides whether it was
    // a yes of his (a tap is none). Before the offers, or a yes to it would be taken for a yes to the queue.
    if (J.pilot && J.pilot.isAnswer(text)) { passed(); J.s.lastSubmit = Date.now(); J.s.lastUserText = text; logHis(text, via); J.pilot.answer(text); return; }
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
    if (HUSH_RE.test(k)) { passed(); J.hush(); if (J.turn && J.turn.hushed) J.turn.hushed(); if (J.pilot) J.pilot.stop('cancelled'); logHis(text, via); return; }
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
    const li = L.localIntent(text) || (J.workers && J.workers.asks && J.workers.asks(text) ? { helpers: true } : null);
    if (li) { passed(); J.runLocal(li, text, !!opts.trigger); return; }
    // he talked over Assistant: stop that line of thought and answer what he said, knowing where he was cut off
    if (opts.barge) {
      passed();
      const wasWorking = J.s.thinking;
      const said = J.turn.takeCutOff().replace(/\s+/g, ' ').slice(0, 300);
      clearTimeout(extraTimer); pendingExtra = ''; pendingVia = '';
      if (wasWorking && J.sessionUp()) { J.harness.interrupt(); J.s.turnOpen = false; }
      J.s.lastSubmit = Date.now();
      logHis(text, via);
      setThinking(true); J.s.lastOut = Date.now() + 1500;
      feedbackLog('cut in', text);
      const w = J.P.person(), msg = `[${w.He} cut you off while you were saying: "${said}".${J.tray && J.tray.cutNote ? J.tray.cutNote(text) : ''} Don't finish or repeat that; respond to what ${w.he} said: ${text}]`;
      asks = [text];
      setTimeout(() => sendRequest(msg, { heard: text }), wasWorking ? 700 : 0);
      return;
    }
    // while the harness is still on the previous request, short fragments are dropped and the rest is merged and
    // marked as an addition, so a spoken afterthought does not derail the task
    // (14 Dec 2026: for as long as the turn is open, not only for three minutes; and they are told at once that it was
    // heard. In the week before, fifteen requests were made behind a running turn: the next word came 16 s later at the
    // median, 49 s for one in ten, with nothing in between, and one was asked again.)
    if (J.s.thinking && (Date.now() - J.s.lastSubmit < 180000 || (J.s.turnOpen && Date.now() - J.s.turnOpenAt < 15 * 60e3))) {
      // (14 Dec 2026, security review: a fragment was dropped unwritten, "no don't" and "not that" among them, for up
      // to fifteen minutes of an open turn: the mind never heard the no, and the yes before it still held in the
      // record. A short no is his words: written, and given to the mind at once as a no to what is in progress.)
      // (25 Dec 2026: a plain yes is such a fragment too, and the yes to a question he had just asked, said while his
      // turn was still open, went unwritten: they had to be asked again. See answersAsk.)
      // (29 Dec 2026: what is typed is no scrap the microphone caught: one word on its own is often the one he had misheard)
      const short = text.trim().split(/\s+/).length < 3, yes = short && !REFUSAL.test(text) && answersAsk(text, via, opts);
      if (short && !opts.typed && !REFUSAL.test(text) && !yes) { J.log(`dropped fragment while busy: ${text}`); return; }
      passed();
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
        const t = pendingExtra, tv = pendingVia; pendingExtra = ''; pendingVia = '';
        // (a line that holds a tapped piece is a tapped line: written 1.8 s after its last piece, the three seconds
        // in which a tap is known were over, and a tapped "yes go ahead" with a spoken word after it was signed as said)
        if (t) logHis(t, tv);
        if (no) logHis(no.text, no.via);
        const W = J.P.person(), before = asks.slice(-3).map((a) => `"${a.replace(/\s+/g, ' ').slice(0, 140)}"`).join('; ');
        const refusal = no && no.yes ? `${W.He} said "${no.text.replace(/[\[\]"]/g, '').replace(/\s+/g, ' ').trim()}" once you had asked your question, while your turn was still open: it is ${W.his} answer to the question that is waiting for ${W.his} yes, and to nothing else.`
          : no ? `${W.He} said "${no.text.replace(/[\[\]"]/g, '').replace(/\s+/g, ' ').trim()}" while you were still working: it is a no, or a correction, to what is in progress. Do not go on with the step it is about, and take nothing ${W.he} said before as a yes to it; if it is not clear what ${W.he} mean${W.s}, stop there and ask in one short sentence.` : '';
        if (t) { asks.push(t); asks = asks.slice(-4); }
        if (!t) { sendRequest(`[${refusal}${before ? ` (What ${W.he} asked before: ${before}.)` : ''}]`); return; }
        sendRequest(`[${W.He} said this while you were still working on what ${W.he} asked before${before ? ` (${before})` : ''}. If it changes or cancels that, follow it. If it adds to that, take it in. If it is something else, it is one more request, not a replacement: answer it now, in a sentence or two, before your next step, then carry on with what you were doing. The earlier request still gets its answer when its work is done: leave none without one${refusal ? `. After it, ${refusal.replace(/^./, (ch) => ch.toLowerCase())}` : ''}: ${t}]`);
      };
      if (short) { flush({ text: text.trim(), via, yes }); return; }
      // (waited: how long these words were already held, below: that much less of the 1.8 s in which more may follow)
      const merge = (text, by, waited = 0) => {
        if (!pendingExtra && !J.isSpeaking() && !L.isQuiet() && Date.now() - J.lastSayAt() > 4000) J.say(L.ack('noted', text), { interrupt: false });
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
        const kind = J.lane && J.s.turnOpen && toolSince && Date.now() - toolSince > 2000 && !pendingExtra && !L.isQuiet() && !(J.isMuted && J.isMuted()) ? J.lane.fits(text) : '';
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
            // The note first, the answer right after it: the wait's lines begin again with a request, and "On it."
            // is only said when nothing was said since (sendRequest). And the tool is still at work: the note
            // being handed over ('user') is not the session writing again, so a second question finds the lane too.
            if (J.s.turnOpen && J.sessionUp() && J.sessionReady()) { const since = toolSince; sendRequest(note); toolSince = toolSince || since; }
            else J.lane.later(note);                                 // (the work ended meanwhile: told with his next request)
            J.say(r.answer, { interrupt: false });
          };
          J.lane.ask(mine.text, { working: asks.slice(-1)[0] || '' }).then(back, (e) => { J.log(`lane: ${e && e.message}`); back({ answer: '', why: 'error', ms: 0 }); });
          return;
        }
      }
      merge(text.trim(), via);
      return;
    }
    passed();
    J.s.lastSubmit = Date.now();
    logHis(text, via);
    asks = [text];
    // an order for the window in front, with nothing else open: the screen pilot (unless "screenPilot": "main")
    if (J.pilot && !J.s.turnOpen && J.pilot.fits(text, via) && J.pilot.start(text)) return;
    setThinking(true); J.s.lastOut = Date.now() + 1500;
    sendRequest(text, { heard: text });
  }

  // ---- to the harness ----
  // opts.quiet: a request of his own schedule, not asked just now: no "working on it" lines, and its answer is spoken
  // only if it begins with TELL: (mind/replies.js)
  function sendRequest(text, opts = {}) {
    lastSent = text; lastSentAt = Date.now();
    // He asks while a housekeeping request is being worked on in silence (the journal before a fresh session): the
    // silence ends there, or his answer is written into it and never said. (9 Dec 2026, 22:34: "what's the status of
    // the stuff you are doing?" was answered inside the journal's turn, unheard, and the session was restarted.)
    if (silent && !opts.quiet) { silent.asked = true; J.turn.silence(false, 'asked'); J.log('he asked during housekeeping: its silence is lifted'); }
    if (!J.sessionUp() || !J.sessionReady()) {
      J.sendToHarness(text);                                       // queued until the session is ready
      // (it is a request all the same: its answer, when the session is up, was taken for something nobody asked for)
      J.emit('request', { text, quiet: !!opts.quiet, raw: text });
      if (!opts.quiet && !J.isSpeaking()) J.say((J.running && J.running.say()) || L.ack('restarting'), { interrupt: false });
      J.log(`queued until the session is ready: ${text.slice(0, 80)}`);
      return;
    }
    // like a person: a quick word if the answer is not coming straight away, one more only if it is really slow
    endWait();
    const asked = Date.now();
    const nothingSaid = () => !J.isSpeaking() && J.s.thinking && !L.isQuiet() && J.lastSayAt() < asked && !writing;
    const hearing = () => J.s.earState === 'listening' || J.s.earState === 'transcribing';
    const ownLast = () => waitLineAt >= asked && J.lastSayAt() - waitLineAt >= 0 && J.lastSayAt() - waitLineAt < 100;   // (the last thing said is a line of this wait)
    // ...and then about every forty seconds for as long as nothing is said (24 Nov 2026: one request, two lines, then
    // 136 seconds of silence; he asked again). Each line says what is being done, never the same words twice running.
    let lastLine = '';
    const still = (wait) => {
      slowTimer = setTimeout(() => {
        if (!J.s.thinking) return;
        const since = Date.now() - J.lastSayAt();
        if (!J.isSpeaking() && !L.isQuiet() && !hearing() && !writing && since > 12000) {
          const line = (J.running && J.running.say()) || L.ack('slow', J.s.lastUserText, J.turn.currentTool());
          if (line && line !== lastLine) { lastLine = line; sayWait(line); }
        }
        // (the line for a tool at work, below, was said less than twelve seconds ago: back when they are up, not forty on)
        still(since <= 12000 && ownLast() ? 12200 - since : 40000);
      }, wait);
    };
    // (20 Dec 2026: the line says what he is doing, from the tool at work. At two and a half seconds the tool is often
    // not known yet: it is given TOOL_WAIT more to show itself, looked for every quarter second, before a plain line.)
    const TOOL_WAIT = 1500;
    const ackNow = () => {
      // (...and the session's own "let me check" right after this line is the same thing twice: mind/front.js, acked)
      if (nothingSaid() && sayWait(L.ack('working', J.s.lastUserText, toolNow)) !== false && J.front && J.front.acked) J.front.acked();
      still(16000);
    };
    const ackSoon = (left) => { slowTimer = setTimeout(() => { if (toolNow || left <= 0 || !nothingSaid()) ackNow(); else ackSoon(left - 250); }, 250); };
    // (26 Dec 2026, a week of logs: with no first word the line waited out its two and a half seconds whatever was
    // known; in 41 of 73 such turns a tool had been at work for 0.3 s or more by then, in 17 before one and a half
    // seconds. Once no first word is coming and a tool is known to be at work, the line that says so is said, from
    // EARLY_ACK on, looked for every quarter second. A turn with no tool at work is about to answer: it waits as it
    // did. Tried and dropped: a plain line at one and a half seconds for every request with no first word. It would
    // have stood in front of about a third of his short answers.)
    const EARLY_ACK = 1500, ackAfter = (settings.ackAfter || 2.5) * 1000;
    let firstWord = false;                                          // (asked of mind/front.js for this request, below)
    const noFirstWord = () => !firstWord || noFirstAt >= asked;
    const ackEarly = (left) => {
      if (left <= 0) { if (toolNow) ackNow(); else ackSoon(TOOL_WAIT); return; }
      if (toolNow && noFirstWord()) { ackNow(); return; }
      slowTimer = setTimeout(() => ackEarly(left - 250), Math.min(250, left));
    };
    if (!opts.quiet) slowTimer = setTimeout(() => ackEarly(ackAfter - EARLY_ACK), Math.min(EARLY_ACK, ackAfter));
    // A tool at work and not a word (14 Dec 2026: between the first word and the answer, silence of 0.6 s to 16 s
    // while a slow tool ran; the lines above come sixteen seconds after the first word at the earliest). When a tool
    // of this session has been at work for more than five seconds, nothing has been said since the first word, and
    // five seconds have passed since any speech: one short line, about six seconds in. Once for the request; never
    // while he speaks, in quiet mode or muted; never for a turn with no tool at work, which is about to answer.
    if (!opts.quiet) gapTimer = setInterval(() => {
      const now = Date.now();
      // (over: the turn ended, the answer began, something else was said, or the long wait's own lines have taken over)
      // (J.s.thinking is the orb's state and is off while he speaks, the first word too: the open turn says it is at work)
      if (!(J.s.thinking || J.s.turnOpen) || lastReplyAt >= asked || now - asked > 16000 || (J.lastSayAt() > asked && !ownLast())) { clearInterval(gapTimer); return; }
      if (now - asked < 6000 || !toolSince || now - toolSince < 5000 || now - J.lastSayAt() < 5000) return;
      if (J.isSpeaking() || hearing() || L.isQuiet() || (J.isMuted && J.isMuted())) return;
      clearInterval(gapTimer);
      const line = (J.running && J.running.say()) || L.ack('slow', J.s.lastUserText, J.turn.currentTool());
      if (line) { lastLine = line; J.log(`a tool at work for ${Math.round((now - toolSince) / 1000)} s and nothing said: ${line}`); sayWait(line); }
    }, 500);
    // ...and before that, the first word (mind/front.js): a line of its own about what he asked, within a second, when
    // the answer has not begun. heard: his words as he said them (not a note of the app's, not a scheduled request).
    // (14 Dec 2026: the wait for the line above was 3.5 s; with the first word in front of it, it is the fallback.)
    // Its line is no answer: the lines for a long wait still come after it (any other speech ends them, below).
    if (!opts.quiet && opts.heard && J.front) { try { firstWord = J.front.bridge(opts.heard, asked, nothingSaid, () => { waitLineAt = Date.now(); clearTimeout(slowTimer); still(16000); }) !== false; } catch (e) { J.log(`front: ${e.message}`); } }
    const req = { text, prefix: [], wait: [], quiet: !!opts.quiet };
    J.emit('request:compose', req);
    if (letGo && !opts.quiet) {
      if (Date.now() - letGo.at < 60e3) req.prefix.push(`[The app had just made them an offer: a plain yes would have asked you "${SIDE.inert(letGo.text, 200)}". It is let go now.${letGo.how ? ` If what they say declines it, run this once, so that it does not come back: ${SIDE.inert(letGo.how, 300)}` : ''}]`);
      letGo = null;
    }
    setThinking(true); J.s.lastOut = Date.now() + 1500;
    setStatus('Thinking');
    if (!req.wait.length) { finishSend(req); return; }
    const gen = ++sendGen;
    Promise.race([Promise.allSettled(req.wait), new Promise((res) => setTimeout(res, WAIT_MAX))]).then(() => {
      if (gen !== sendGen) { J.log(`request dropped while its notes were gathered: ${text.slice(0, 60)}`); return; }   // cancelled, or another came first
      finishSend(req);
    });
  }
  const WAIT_MAX = 1500;
  let sendGen = 0;
  function finishSend(req) {
    const full = [...req.prefix, req.text].join(' ');
    J.emit('request', { text: full, quiet: !!req.quiet, raw: req.text });       // raw: the request itself, without the notes in front
    try { fs.writeFileSync(J.P.data('submit.flag'), String(Date.now())); } catch {}   // lets the slow prompt hooks skip themselves
    J.sendToHarness(full);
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

  // What ends the lines of a wait: the answer, him, or anything else being said. Not their own sound. (14 Dec 2026:
  // the voice reports 'speech:started' four times a second for as long as anything is said, voice/speech.js, the
  // wait's own "On it." and the first word included, and each report ended the wait: the line that began the long
  // wait's lines also ended them, and "every forty seconds" never came. Seen on a clock of the test's own,
  // tests/cases/a_word_while_the_tool_runs.py.)
  J.on('speech:started', () => { const d = J.lastSayAt() - waitLineAt; if (waitLineAt && d >= 0 && d < 100) return; endWait(); });
  J.on('addressed', endWait);
  J.on('reply', endWait);
  J.on('turn:end', () => clearInterval(gapTimer));
  function retryLastRequest() { if (lastSent && Date.now() - lastSentAt < 600000) J.queueRequest(lastSent); }   // for the next session (a restart follows)

  J.route('/ask', (req, res) => {
    if (req.method !== 'POST') { res.writeHead(405).end(); return; }
    J.readBody(req, (m) => { const t = String(m.text || '').trim(); if (t) { J.s.viaApi = Date.now(); submit(t); } res.writeHead(t ? 200 : 400).end(t ? 'ok' : 'no text'); });
  });

  Object.assign(J, {
    submit, pressed, sendRequest, sendSilently, cancelJob, retryLastRequest, idle, setThinking, setStatus, feedbackLog,
    status: () => status, lastRequest: () => ({ text: lastSent, at: lastSentAt }),
    offer: (text, ms = 90000, declined = null, how = '') => { pendingOffer = { text, until: Date.now() + ms, declined, how }; },
    offerTests: { YES_ONLY, NO_ONLY }, offerPending: () => !!pendingOffer && Date.now() < pendingOffer.until,
  });
};
