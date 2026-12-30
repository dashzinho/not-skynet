// The first word: a second, small session that only says the one short line a person says at once when asked for
// something that takes a moment ("Checking tomorrow's calendar."), while the session that does the work gets going.
//
// Why (measured over the seven days to 14 Dec 2026): from the end of his words to the first word of the answer took
// 4.0 s at the median and 15.9 s for one turn in ten. Where the answer needed no tool it was 2.0 s; with one tool
// first 4.8 s; with two or more 14.1 s (30% of all turns), in silence but for a chime, although the instructions ask
// for a sentence before the first tool. A warm session of the small model with no tools, no settings and a prompt of
// a few lines writes such a line in 0.8 to 0.9 s (measured the same day, five requests running).
//
// What it is and is not:
//   - the same program and the same login as the conversation (claude -p, stream-json), with no tool at all, no
//     connector, no settings, no record of its own, and none of the app's keys in its environment: it can say a
//     line and nothing else
//   - it answers nothing. It never states a fact, never says a thing is done, never asks. For small talk, a yes, a
//     remark or anything unclear it says PASS and nothing is spoken: the answer itself is two seconds away
//   - what it writes is checked here before it is said (line(): one short sentence, no question, no number, and only
//     that he is looking, checking or getting ready, never that the thing asked for is happening), and it is said
//     only if nothing has been said since he asked
//   - it is not asked at all while a question waits for their yes, when their words answer a question he asked a
//     moment ago, or when their words were heard unclearly (quiet(), 26 Dec 2026)
//   - if it is slow, gone or failing, nothing changes: the "working on it" line of mind/requests.js comes as before
// Off with "front": false in settings.json; its model with "frontModel" (default haiku).
// Offers J.front = { bridge(text, asked), prepare(text), covers(sentence, narration), coveredBy(), acked(), state() }.
'use strict';
const os = require('os');
const { MiniSession, LATES } = require('../../features/models/claude-code/minisession');
const helper = require('./helpermodel');
const { findClaude } = require('../../features/models/claude-code');
const { noTags } = require('../engine/settings/text');
const { asKnown } = require('../engine/settings/paths');

const SYSTEM = `You are the first breath of a spoken assistant. Another, slower mind does the work and gives the answer; you only say the one short line a helpful person says at once when asked for something that takes a moment. You are given what was just said to the assistant, and the assistant's line before it so you know what "it" or "that" means.

Reply with exactly one line, in the language of what was said now (not of the assistant's line before):
- If answering needs something looked up, read, opened, searched, checked, worked out from their own data, or done on the computer: one natural spoken sentence of at most six words that says what is being looked at, specific to the request ("Checking tomorrow's calendar.", "Let me look at that build."). It only ever says that you are checking, looking or getting something ready, never that the thing they asked for is happening: the other mind may still ask them first, refuse or fail. So no fact, no number, no promise of an outcome, no question, never that something is done or sent, and never "Opening it now." or "Starting the music.": when they ask for something to be opened, closed, played, started, sent, bought, deleted or changed, say only that you are getting it ready or having a look ("Getting that ready.").
- Otherwise (small talk, thanks, a greeting, a yes or a no, an answer to a question the assistant just asked, an opinion, a general-knowledge question, a remark, a correction, something unclear or cut off): reply with the single word PASS.
Do not begin with the same words as your previous line.`;

// Six words at most (15 Dec 2026, a week of logs/voice.jsonl: its lines are new sentences of four to eight words, six
// at the median, so none is ever found ready and every word is about 56 ms of making before the first sound; it was
// asked for ten and allowed twelve). Asked for six above, and a line of seven or more is not said: the plain line of
// mind/requests.js comes as it would without a first word.
// 22 Dec 2026: still asked for six, but up to eight are said. Replayed on 270 of his requests, 35 of its 129 lines were
// thrown away, 25 of them for 7 or 8 words: about 2.6 s of silence on a request that ran tools, against a line that
// starts about 0.1 s later.
const MAX_WORDS = 8, MAX_CHARS = 90;
// A first word never announces a risky action. (14 Dec 2026, security review: "sent" and "done" were refused, and
// "Deleting those files now." was said, a second after he asked and before the session that does the work had been
// asked for his yes or had done anything: it has no idea whether that will happen.) Any form of a verb that deletes,
// sends, pays, buys, installs, publishes, cancels or wipes; for the words that are also things (an order, a booking,
// a post, a message, a call, an e-mail, a transfer, a format) only where they are the verb: at the start, after
// "I'll" or "let me", or as "-ing" with no "the" or "your" in front. And the same verbs in his other languages, by stem.
// Refused, nothing is said, and the plain "On it." of mind/requests.js comes as it would without a first word.
const RISKY = /\b(?:delet(?:e|es|ed|ing)|remov(?:e|es|ed|ing)|eras(?:e|es|ed|ing)|trash(?:es|ed|ing)?|send(?:s|ing)?|sent|forward(?:s|ed|ing)?|pay(?:s|ing)?|paid|buy(?:s|ing)?|bought|purchas(?:e|es|ed|ing)|(?:un)?install(?:s|ed|ing)?|publish(?:es|ed|ing)?|cancel(?:s|led|ed|ling|ing)?|wip(?:e|es|ed|ing)|transferr(?:ed|ing)|order(?:ed)|book(?:ed)|post(?:ed)|formatt(?:ed)|e-?mail(?:ed)|messag(?:ed)|call(?:ed))\b/i;
const RISKY_AS_VERB = /(?:^|\b(?:to|i'?ll|i will|i'?m|i am|i|let me|let'?s|going to|gonna|will|now|just|and|then)\s+)(?:(?:order|book|post|format|transfer|e-?mail|message|call)\b|(?:ordering|booking|posting|formatting|e-?mailing|messaging|calling)\b)/i;
const RISKY_ING = /(?:^|[^\s]+\s+)(?:ordering|booking|posting|formatting|e-?mailing|messaging|calling)\b/gi;
const RISKY_ELSE = /(?:^|[^a-zà-ÿ])(?:(?:supprim|effac|envo[iy]|achet|achèt|annul|elimin|apag|desinstal)[a-zà-ÿ]*|(?:borr(?:o|ar|ando)|exclu(?:ir|indo|o)|envi(?:o|a|ar|ando)|pag(?:o|ar|ando)|compr(?:o|ar|ando)|invi(?:o|are|ando)|cancell(?:o|a|are|ando)|instal(?:o|ar|ando|le|ler))(?![a-zà-ÿ]))/i;
function risky(t) {
  if (RISKY.test(t) || RISKY_AS_VERB.test(t) || RISKY_ELSE.test(t)) return true;
  // ("Looking at the booking page." is a thing; "Still booking it." is not)
  return (t.match(RISKY_ING) || []).some((m) => !/^(?:the|your|my|that|this|a|an|his|her|their|our|last|next|each|every)\s/i.test(m));
}
// A first word says that he is looking, checking or getting something ready, and nothing else. (26 Dec 2026, a week
// of logs: of 90 first words more than twenty said the action itself, "Opening ... now.", "Closing ...", "Starting
// ... now.", within a second of the request, and what followed was a question for their yes, a "Did you say ...?",
// a failure or half a minute of nothing. Only "done", "sent" and the risky verbs were refused.) By how the line
// begins: a verb of looking, or "getting ... ready"; and the same in his other languages, by stem. Anything else is
// not said, and the plain line of mind/requests.js comes as it would without a first word.
const LOOKING = /^(?:(?:ok(?:ay)?|right|sure|one (?:sec(?:ond)?|moment))[,.!]?\s+)?(?:(?:let me|i'?ll|i will|i'?m|i am)\s+)?(?:just\s+|quickly\s+)?(?:(?:check|look|search|read|find|fetch|pull)(?:ing)?|see(?:ing)?|dig(?:ging)?|go(?:ing)? through|ha(?:ve|ving) a look|tak(?:e|ing) a look|work(?:ing)? (?:(?:that|it|this) )?out|get(?:ting)?\b[^.!…]*\bready)\b/i;
const LOOKING_ELSE = /^(?:(?:deixa-me|vou|estou a|a|je|laisse-moi|d[ée]jame|voy a|estoy|ich|lass mich|fammi|sto)\s+)?(?:ver|vejo|voyons|veamos|vediamo|verific[a-zà-ÿ]+|v[ée]rifi[a-zà-ÿ]+|procur[a-zà-ÿ]+|consult[a-zà-ÿ]+|pr[ée]par[a-zà-ÿ]+|regard[a-zà-ÿ]+|cherch[a-zà-ÿ]+|mir(?:o|ando)|comprob[a-zà-ÿ]+|compruebo|busc[a-zà-ÿ]+|revis(?:o|ando)|schau[a-zà-ÿ]*|pr[üu]f[a-zà-ÿ]+|such(?:e|en)|sehe|controll[a-zà-ÿ]+|guard(?:o|ando)|cerc(?:o|ando))(?![a-zà-ÿ])/i;
const looking = (t) => LOOKING.test(t) || LOOKING_ELSE.test(t);
// What it wrote, as the line to say, or '' when it is not one: PASS, more than a sentence, a question, a number
// (a fact it cannot know), a claim that something has been done, or that the thing asked for is being done.
function line(reply) {
  let t = String(reply || '').trim().replace(/^["'“”]+|["'“”]+$/g, '').replace(/\s+/g, ' ');
  if (!t || /^pass\b/i.test(t) || /\bPASS\b/.test(t)) return '';
  if (t.length > MAX_CHARS || t.split(' ').length > MAX_WORDS) return '';
  if (/[?*_#`\[\]{}<>|]/.test(t) || /\d/.test(t)) return '';
  if (/[.!…]\s+\S/.test(t)) return '';                               // two sentences
  if (/\b(?:done|sent|deleted|bought|ordered|booked|paid|saved|cancelled|canceled|finished|i (?:have|'ve)|i can'?t|i cannot|sorry|unable)\b/i.test(t)) return '';
  if (risky(t) || !looking(t)) return '';
  if (!/[A-Za-zÀ-ÿ]{3}/.test(t)) return '';
  return /[.!…]$/.test(t) ? t : `${t}.`;
}
// A sentence of the working session that only says what the first line already said ("Let me check the calendar."):
// said a second after it, it is the same thing twice. Only that shape, short and with no figure in it, is ever left out.
const BRIDGE_RX = /^(?:(?:ok(?:ay)?|sure|right|alright|all right|got it|of course|certainly|one (?:sec(?:ond)?|moment)|on it)[,.!]?\s*)*(?:(?:let me|i'?ll|i will|i'?m going to)\s+(?:just\s+|quickly\s+|now\s+)?(?:check|look|see|pull|open|search|get|find|fetch|read|have a look|take a look|go through|dig)|(?:i'?m\s+)?(?:checking|looking|pulling|opening|searching|getting|fetching|reading|having a look|taking a look|going through)|on it\b|one (?:sec(?:ond)?|moment)\b|give me a (?:sec(?:ond)?|moment)\b)/i;
// (26 Dec 2026: with one of his sounds in front, "[happy] Let me check ...", it was not known for what it is.)
const shortPlain = (t) => !!t && t.length <= 110 && t.split(/\s+/).length <= 14 && !/\d/.test(t) && !/[?]/.test(t);
const bridgeShaped = (s) => { const t = noTags(s); return shortPlain(t) && BRIDGE_RX.test(t); };
// ...and, where the sentence is known to be narration (written before a tool, not an answer: mind/replies.js), any
// short one that says what is being done "now": "Putting the list up now.", "Sorting them now, I'll say when it is
// done." (26 Dec 2026, a week of logs: nine such sentences were said one to three seconds after a first word that
// had said the same; the verbs above did not know them.) Never in an answer: "Playing it now." there is the result.
const NOW_RX = /^(?:(?:ok(?:ay)?|sure|right|alright|all right|got it|on it)[,.!]?\s*)*(?:(?:i'?m|i am)\s+)?(?!(?:no|any|some|every)thing\b|being\b|during\b)[a-z]+ing\b[^.!?]*\bnow\b/i;
const announces = (s) => { const t = noTags(s); return shortPlain(t) && (BRIDGE_RX.test(t) || NOW_RX.test(t)); };

const LATE_MS = 1800;            // a line that comes later than this after he asked is not said (the answer is near)
const RENEW_TURNS = 40;          // its own conversation is kept short: started afresh after this many lines
const COVER_MS = 9000;           // how long after the first line a sentence of the same kind from the session is left out
// 15 Dec 2026, a week of logs: nothing said when it was up (its session is only named with its first request, and
// "ready" was set the moment it was spawned), and after three quick failures it stayed off until the app was started
// again, with one line in the log. Now: "front: ready (model)" once its process has stayed up for two seconds (no
// request is sent to find out: that would be a model call per start); off, it is tried again after OFF_RETRY_MS, one
// start per try (the count of failures is kept, so one more failure is off again for as long: never a fast loop); and
// while it is off his self-check says so (features/presence/presence.js).
const OFF_RETRY_MS = 3600e3;

// The session itself (its arguments, its stripped environment, starting again, resting after failures, keeping its
// conversation short) is features/models/claude-code/minisession.js, shared with the second lane since 15 Dec 2026. Here: what
// it is asked, the check of what it wrote, and that it starts itself again when its rest is over.
class Front extends MiniSession {
  // h: { exe, model, env, cwd, log(msg), spawn? }
  constructor(h) { super({ ...h, name: 'front', model: h.model || 'haiku', system: SYSTEM, renewAfter: RENEW_TURNS, restRetryMs: OFF_RETRY_MS }); }
  _up() { this.h.log(`front: ready (${this.model})`); }
  _rested() { this.start(); }
  // The line for what he said, or '' (see askFull for why not). before: the assistant's last line.
  ask(text, before, ms = LATE_MS) {
    return this.askFull(text, before, ms).then((r) => r.line);
  }
  // { line, why }: why there is no line, in one word (22 Dec 2026: live, every one was 'none', so a PASS, a line too
  // long and a session still at the last question could not be told apart). '' when there is a line.
  askFull(text, before, ms = LATE_MS) {
    const said = `${before ? `The assistant's line before: "${String(before).replace(/\s+/g, ' ').slice(0, 200)}"\n` : ''}Said now: "${String(text).replace(/\s+/g, ' ').slice(0, 400)}"`;
    return this.asked(said, ms).then((r) => {
      if (r.text) this.slow = 0;
      const l = line(r.text);
      if (l) return { line: l, why: '' };
      const t = String(r.text || '').trim();
      return { line: '', why: !t ? (r.why || 'empty') : /^pass\b/i.test(t) ? 'pass' : t.split(/\s+/).length > MAX_WORDS ? 'long' : 'refused' };
    });
  }
}

module.exports = function front(J) {
  const settings = J.settings;
  const enabled = () => settings.front !== false;
  let f = null, spokeAt = 0, spoke = '', gen = 0, lateRun = 0;
  function up() {
    if (!enabled()) { if (f) { f.stop(); f = null; } return null; }
    if (!f) {
      // (19 Dec 2026: what it runs on is its setting, else the harness in use: mind/helpermodel.js fill)
      const got = helper.fill(J, 'front');
      if (!got) return null;
      // (its environment is this one without the app's keys: MiniSession, cleanEnv)
      // (15 Dec 2026: and what it uses goes on the meter, as "front": claude-code/minisession.js, engine/run/meter.js)
      f = new Front({ exe: got.exe, model: got.model, make: got.make, cwd: os.tmpdir(), log: J.log, meter: (row) => { if (J.meter && J.meter.record) J.meter.record({ ...row, src: 'front' }); } });
      f.fillId = got.id;
      f.start();
    }
    return f;
  }
  helper.declare(J, 'front', SYSTEM);
  helper.follow(J, 'front', () => f, () => { if (f) { f.stop(); f = null; } });
  const t0 = setTimeout(() => { try { up(); } catch (e) { J.log(`front: ${e.message}`); } }, 8000); if (t0.unref) t0.unref();
  J.on('cancelled', () => { gen++; });
  J.on('exit', () => { if (f) f.stop(); });      // (emitted by J.shutdown, engine/run/context.js: until 15 Dec 2026 by nothing)

  // His words so far, heard in a pause before the request is known to be over (ears/listener.py, "early"): the line
  // for them is asked for now, and is there when the request ends on the same words. Not said from here, ever: only
  // bridge() says it, for a request that was really made. (Measured 14 Dec 2026: the line takes 0.9 s to write, and
  // the pause that ends a request is 0.9 to 2.7 s long.)
  const same = (a, b) => { const n = (x) => String(x || '').toLowerCase().replace(/[^a-z0-9à-ÿ]+/g, ' ').trim(); return !!n(a) && n(a) === n(b); };
  // When no first word is wanted, whatever the small model would write, and why: 'asking' | 'answer' | 'unclear'.
  // (26 Dec 2026, a week of logs: nine first words were said in an exchange where a question waited for their yes,
  // 31 after a line of his own that ended in a question, four on words heard unclearly. "Starting it now." and
  // then the question again, or "Did you say ...?": the small model knows nothing of what the mind will do with
  // their answer.) A question that waits for their yes, read now and not as it was a second ago (engine/guard/asks.js); a
  // question he asked aloud in the last minute, as mind/requests.js knows it (asking()); and words the ears marked
  // as unclear, which the mind is told with this same request (ears/ear.js).
  const ASKED_MS = 60e3, UNSURE_MS = 15e3;
  const WHY = { asking: 'a question waits for his yes', answer: 'they are answering his question', unclear: 'their words were heard unclearly' };
  // (what plainly asks for something new is no answer to what he asked: it met silence)
  const NEW = /^\W*(?:(?:okay|ok|yeah|hey|so|and|assistant)\W+)*(?:(?:can|could|would|will) you|what|why|how|which|where|when|who)\b(?:\W+\w+){2}/i;
  function quiet(text, words = text) {
    if (J.pendingAsk) { if (J.pendingAsk.look) J.pendingAsk.look(); if (J.pendingAsk()) return 'asking'; }
    const ended = J.speechEndedAt ? J.speechEndedAt() : 0;
    if (ended > 0 && Date.now() - ended < ASKED_MS && !(J.isSpeaking && J.isSpeaking()) && /\?["')\]]?\s*$/.test(J.lastSpokenEnd ? J.lastSpokenEnd() : '') && !NEW.test(asKnown(String(words || '')))) return 'answer';
    const u = text !== undefined && J.ear ? J.ear.unsure : null;
    if (u && Date.now() - u.at < UNSURE_MS && String(text).includes(String(u.text).slice(0, 40))) return 'unclear';
    return '';
  }
  // (why, for the record of the request's times: told once the request is on its way, which is when mind/timing.js
  // knows which request it is; these words are still being put together when bridge() is asked)
  let unasked = null;
  J.on('request', () => {
    const u = unasked; unasked = null;
    if (u && Date.now() - u.at < 2000) { try { J.emit('front:said', { said: false, ms: 0, early: false, why: u.why }); } catch {} }
  });
  let early = null;
  function prepare(text) {
    const fr = up();
    if (!fr || String(text || '').trim().split(/\s+/).length < 3 || quiet(undefined, text)) return;
    if (early && same(early.text, text) && Date.now() - early.at < 8000) return;
    const before = (J.brain.recentTurns(3).filter((c) => c.role === 'assistant').slice(-1)[0] || {}).text || '';
    early = { text, at: Date.now(), line: fr.askFull(text, before, 2500) };
  }
  // The answer to the request that was just made has begun to be written (15 Dec 2026, the live benchmark: for a
  // request answered with no tool the first word was said about 700 ms after he asked and the session's own answer
  // came at about 900 ms, so he heard "Checking the disk space." and the answer straight on top of it). The session
  // has taken his request ('user') and words of its own have come since ('text', whole or still being written): the
  // first word is then not said. Nothing waits for this: a line that is ready before any of it is said as before.
  let taken = false, begun = false;
  J.on('harness', (ev) => {
    if (!ev || ev._late) return;                 // (a line the app kept for a pause is no work of the session's)
    if (ev.k === 'user') { taken = true; begun = false; }
    else if (ev.k === 'text' && taken && String(ev.text || '').trim()) begun = true;
  });
  // He asked (mind/requests.js, as the request goes to the session). asked: when; unsaid(): nothing said since.
  // false when no first word will come, so that the line of the wait need not be held back for it (mind/requests.js).
  function bridge(text, asked, unsaid, saying) {
    taken = false; begun = false;                // (what the session was still writing before this request is not its answer)
    const fr = up();
    const words = String(text || '').trim().split(/\s+/).filter(Boolean).length;
    if (!fr || words < 3) return false;                             // ("yes", "go ahead": nothing to say before the answer)
    const why = quiet(text);
    if (why) {
      gen++; early = null;                                          // (a line still on its way for the request before is not said now)
      unasked = { why, at: Date.now() };
      J.log(`front: nothing said (${WHY[why]})`);
      return false;
    }
    const mine = ++gen;
    const before = (J.brain.recentTurns(3).filter((c) => c.role === 'assistant').slice(-1)[0] || {}).text || '';
    const ready = early && same(early.text, text) && Date.now() - early.at < 8000 ? early.line : null;
    early = null;
    // 'front:said' { said, ms, early, why }: whether the line was said and when, for the record of each request's times
    // (mind/timing.js, 14 Dec 2026: it was only in the log, as words). early: the line used was the one got ready
    // while he paused. Never the line itself.
    let got = false;
    const told = (said, ms, why) => { try { J.emit('front:said', { said, ms, early: got, why }); } catch {} };
    // The early answer stands, also when there is no line in it. (23 Dec 2026: a PASS was asked for again at once, of a
    // session still ending the first: "busy" was all the record held, or the same question was paid for twice.) Asked
    // again only when the session never took the early question.
    const missed = (x) => ['off', 'gone', 'busy'].includes(x.why);
    (ready ? ready.then((x) => { got = !!x.line; return missed(x) ? fr.askFull(text, before) : x; }) : fr.askFull(text, before)).then(({ line: l, why }) => {
      const ms = Date.now() - asked;
      if (!l) { told(false, ms, why || 'none'); return; }
      // (19 Dec 2026: on a model too slow for it the line came after it could be said, every time, and was asked for every time)
      if (mine === gen && ms > LATE_MS + 400) { lateRun++; if (lateRun >= LATES && f) { lateRun = 0; f._rest('its line keeps coming too late to be said'); } } else if (mine === gen) lateRun = 0;
      if (mine !== gen || ms > LATE_MS + 400 || !unsaid()) { told(false, ms, mine !== gen ? 'another' : ms > LATE_MS + 400 ? 'late' : 'answering'); J.log(`front: not said (${mine !== gen ? 'another request' : ms > LATE_MS + 400 ? 'late' : 'he is already answering'}) after ${ms} ms: ${l}`); return; }
      if (begun) { told(false, ms, 'begun'); J.log(`front: not said (his answer has begun) after ${ms} ms: ${l}`); return; }
      spokeAt = Date.now(); spoke = l; told(true, ms, '');
      J.log(`front: "${l}" ${ms} ms after he asked${got ? ' (got ready while he paused)' : ''}`);
      if (saying) saying();
      J.say(l, { interrupt: false });
    }).catch((e) => J.log(`front: ${e.message}`));
    return true;
  }
  // the session's own "let me check" right after the first line: the same thing twice (mind/replies.js leaves it out)
  // 15 Dec 2026, a week of logs: fifteen times the plain line of mind/requests.js ("Checking.", "Working on it.")
  // was followed by the session's own "Let me check ...": the rule above only knew the first word. The plain line
  // said for this request counts the same (acked(), told by mind/requests.js as it says it), for as long, and for
  // the same sentences only: an announcement (bridgeShaped), never anything with an answer in it.
  let ackAt = 0;
  // (narration: the sentence was written before a tool, so it is no answer: any announcement is then the same thing twice)
  const covers = (sentence, narration) => ((!!spokeAt && Date.now() - spokeAt < COVER_MS) || (!!ackAt && Date.now() - ackAt < COVER_MS)) && (narration === true ? announces(sentence) : bridgeShaped(sentence));
  const coveredBy = () => (spokeAt && Date.now() - spokeAt < COVER_MS ? 'the first word' : 'the stock line');
  J.on('turn:end', () => { spokeAt = 0; ackAt = 0; });
  J.on('request', () => { ackAt = 0; });          // (a line said for the request before is not this one's)

  J.front = { bridge, prepare, covers, coveredBy, acked: () => { ackAt = Date.now(); }, state: () => ({ on: enabled(), running: !!(f && f.s && f.s.alive()), off: !!(f && f.off), turns: f ? f.turns : 0, last: spoke }) };
};
Object.assign(module.exports, { Front, line, risky, bridgeShaped, SYSTEM, LATE_MS });
