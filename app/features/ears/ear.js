// The ear: voice/listener.py (wake word, his voiceprint, local transcription) as a child process. Its events go out
// on the bus (ear:state, heard, ...) and to the windows; requests he speaks go to J.submit.
// Offers J.tellEar(cmd), J.ear (its state, for the orb and the watchdog), J.startEar(), J.openTalk(), J.toldToSay(text) and J.midStep().
'use strict';
const { asKnown } = require('../../core/engine/settings/paths');      // (their name for the assistant, as the built-in phrases have it)
const { hushes } = require('../../core/mind/requests');
const { judge } = require('../../core/engine/guard/judge');
const { awaits } = require('../../core/engine/settings/text');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

// 15 Dec 2026: the pauses inside each request, the wait that ended it and the rule that set that wait (listener.py,
// emit_pauses), as one short line for the owner's decision on when a request ends: "ear: pauses [0.64/4w,0.32] ended
// 1.2 (sentence 1.2)" (0.64 s after 4 words; ended after 1.2 s of quiet, the limit a complete sentence gets).
// Built from numbers and a fixed list of names only, so nothing he said can reach the log through it.
// the conversation is over: his name is needed again
const GOODBYE = /^\W*(?:(?:ok|okay|alright|right|thanks|thank you|no|cool|great|perfect)[\s,.!]+)*(?:that'?s (?:all|it)(?: for (?:now|today))?|good ?bye|bye(?: bye)?|good ?night|talk (?:to you )?later|see you(?: later| tomorrow)?|i'?m (?:done|not talking to you))(?:[\s,.!]+(?:assistant|then|now|thanks|thank you|for now))*[\s.!]*$/i;
const RULES = ['silence', 'base', 'trailing', 'opener', 'short', 'sentence', 'patient', 'max', 'short+sure', 'sentence+sure', 'short+unsure', 'sentence+unsure', 'patient+sure'];
const num = (v) => (typeof v === 'number' && Number.isFinite(v) ? String(Math.round(v * 100) / 100) : '?');
function pausesLine(m) {
  const words = Array.isArray(m.words) ? m.words : [];
  const ps = (Array.isArray(m.pauses) ? m.pauses : []).slice(0, 40).map((p, i) => num(p) + (Number.isInteger(words[i]) && num(p) !== '?' ? `/${words[i]}w` : ''));
  // 16 Dec 2026: and how sure the turn model was that he was done, at each pause and at the end (numbers only)
  const sure = (Array.isArray(m.pause_sure) ? m.pause_sure : []).slice(0, 40), s = (v) => (typeof v === 'number' && v >= 0 && v <= 1 ? v.toFixed(2) : '?');
  const model = typeof m.sure === 'number' || sure.some((v) => typeof v === 'number') ? ` sure ${s(m.sure)} [${sure.map(s).join(',')}]` : '';
  return `ear: pauses [${ps.join(',')}] ended ${num(m.ended)} (${RULES.includes(m.rule) ? m.rule : '?'} ${num(m.limit)})${model}`;
}

module.exports = function ear(J) {
  const settings = J.settings;
  const E = { proc: null, deaths: [], lastMsg: 0, healing: false, level: 0, bands: [], ready: false, mic: '', mics: [], lost: false, error: '', lastWakeAt: 0, rest: '', restAt: 0, voice: { score: 0, at: 0 } };
  const shortDevice = (n) => String(n || 'the new microphone').replace(/\s*\((?:[^()]*\([^()]*\))*[^()]*\)\s*$/, '').trim() || String(n);
  const voiceBar = () => { const v = Number(settings.speaker); return Number.isFinite(v) && v >= 0 ? v : 0.45; };   // (ears/listener.py CFG: 0 is off)
  const tellEar = (cmd) => { if (E.proc && E.proc.stdin.writable) E.proc.stdin.write(cmd + '\n'); };

  const AWAKE = require('../voice/phrasing').AWAKE;
  // (their name or how they are addressed in it: called thirty times a day, a bare "Yes?" is a machine's answer)
  const hello = () => J.L.pickFresh(J.L.greetings(J.P.firstName ? J.P.firstName() : '', J.P.title ? J.P.title() : ''));
  const UNSURE = -0.68;
  const PLAIN_YES = /^\W*(?:(?:uh+|um+|oh|ok|okay|hey|assistant)\b[\s,.!]*)*(?:yes|yeah|yep)\b(?:[\s,.!]+(?:yes|yeah|yep|please|assistant|send it|do it|go ahead|i said yes))*\W*$/i;
  // 26 Dec 2026, a week of logs: five times he asked a yes-or-no question, they answered in two or three words, and
  // he asked "Did you say yes, ...?", so they said the whole sentence again. Two or three words never read as sure
  // (the plain yes above passes only on its own and in a voice at 0.5; these read 0.39 to 0.59 and had a word after
  // the yes). A short answer that begins with a yes or a no, to a question he asked aloud in the last minute, is
  // what it sounds like: the note that makes him ask back does not go with it. Never while a question waits for
  // their yes (read now, not as it was a second ago): there the note stays, with its last sentence.
  // The same day, review: a question "waits" only for a held command or an app's Confirm. A mail through a connector
  // is asked for in words ("Shall I send it?") and the guard later reads the yes by its text alone (engine/guard/consent.py,
  // asked_then_yes), so an unclear "Yes, send it." went on as a clean yes. A yes to a question about something that
  // needs their yes keeps the whole note; any other yes goes with one line that it is no yes to such a thing; only
  // a no, which lets nothing go, goes with nothing.
  const ANSWER = /^\W*(?:(?:uh+|um+|er+|ah+|oh|ok|okay|well|hey|assistant)\b[\s,.!]*)*(yes|yeah|yep|yup|no|nope|nah)\b/i;
  // (the words engine/guard/consent.py reads a question by, ABOUT, and what the instructions call risky)
  const NEEDS_YES = /\b(?:send|forward|repl(?:y|ie)|answer|e-?mail|mail|message|post|share|invit|accept|decline|delet|trash|remov|bin|eras|schedul|tim(?:e|ed|ing)\b|restart|reboot|shut|install|uninstall|push|buy|pay|purchas|order|spend|overwrit|wip)/i;
  const ANSWER_WORDS = 6, ASKED_MS = 60e3;
  // -> '' (not a short answer to his question, or one that keeps the whole note), 'no' or 'yes'
  function answersHim(text) {
    const t = String(text || ''), m = ANSWER.exec(asKnown(t));
    if (!m || t.trim().split(/\s+/).length > ANSWER_WORDS) return '';
    if (J.pendingAsk) { if (J.pendingAsk.look) J.pendingAsk.look(); if (J.pendingAsk()) return ''; }
    const ended = J.speechEndedAt ? J.speechEndedAt() : 0, asked = J.lastSpokenEnd ? J.lastSpokenEnd() : '';
    if (!(ended > 0 && Date.now() - ended < ASKED_MS && !J.isSpeaking() && /\?["')\]]?\s*$/.test(asked))) return '';
    if (/^n/i.test(m[1])) return 'no';
    return NEEDS_YES.test(asked) ? '' : 'yes';
  }
  // The mind is told when the words may be wrong, so it asks "did you say ...?" with its best guess from what was
  // being talked about, instead of answering nonsense or "say it again"
  // ...and what a second listening made of a doubtful sentence (listener.py other_hearing). Nothing that could be read as a
  // yes is passed on: a yes is only ever what was heard the first time.
  J.on('request:compose', (req) => {
    const o = E.other;
    if (!o || Date.now() - o.at > 15000 || !String(req.text || '').includes(o.text.slice(0, 40))) return;
    E.other = null;
    req.prefix.push(`[Listened to a second time, the same words sounded like: "${o.other}". One of the two may be nearer to what they said, or both together: go by what makes sense here and carry on, without mentioning it. It is no yes to anything.]`);
  });
  // "Did you hear me?": what the listener had let go a moment before (openconv.py, missed)
  J.on('request:compose', (req) => {
    const o = E.missed;
    if (!o || Date.now() - o.at > 15000 || !String(req.text || '').includes(o.text.slice(0, 40))) return;
    E.missed = null;
    req.prefix.push(`[Shortly before they said this, and it was not taken for you: "${o.words}". If it was for you, answer it now. It is no yes to anything.]`);
  });
  J.on('request:compose', (req) => {
    const u = E.unsure;
    if (!u || Date.now() - u.at > 15000 || !String(req.text || '').includes(u.text.slice(0, 40))) return;
    E.unsure = null;
    const answer = answersHim(u.text);
    if (answer) J.log(`heard unclearly, but a short ${answer} in answer to his question: sent on without the ask-back`);
    if (answer === 'yes') req.prefix.push('[Heard unclearly, but it answers your question: take it as that answer, without asking them to say it again. '
      + 'Never take unclear words as a yes to something that needs their yes (sending, deleting, buying, installing, restarting): for that, ask once more.]');
    if (answer) return;
    req.prefix.push('[Heard unclearly: these words may not be what they said. If they fit what you were just talking about, carry on; a few words that change one thing in what they just asked (a colour, a name, a time) are a correction: make it now, and name the new one in your answer. If one part is clear and another is not, answer the clear part. If they make no sense here, '
      + 'do not answer them and do not just say "say it again": work out from the conversation what they most likely said and ask "Did you say ...?" with that guess, one short question. '
      + 'Never take unclear words as a yes to something waiting for their yes.]');
  });
  // 15 Dec 2026, security review of that day's late stop (listener.py, BargeWatcher.poll: a "stop" said over the end
  // of his sentence, reported with late: true and with no check of whose voice it was). mind/requests.js takes a
  // second stop within ten seconds for "stop everything" (cancelJob), so one spoken stop reported by both of the
  // listener's watchers, or a "Stop." from the television after his own, ended the work the first stop had spared.
  // A late stop is a first stop or none: within three seconds of another stop (either of the two late) it is the
  // same word heard twice and nothing is done; within ten it only hushes his voice, and never reaches cancelJob,
  // which has no way to be told "not a second one". When a stop was last acted on is known from here and from
  // 'cancelled' (a stop taken as his words by requests.js).
  let stopAt = 0, stopLate = false;
  J.on('cancelled', () => { stopAt = Date.now(); stopLate = false; });
  function onStop(m) {
    const late = m.late === true, since = Date.now() - stopAt;
    if (since < 3000 && (late || stopLate)) { J.log('voice stop: heard twice, the second left out'); return; }
    J.log(`voice stop: ${m.text}`);
    const quiet = hushes(asKnown(m.text || '')) || /\b(?:talking|speaking)\b/i.test(String(m.text));     // (only his voice: a question that waits is said later)
    if (J.asking && !quiet) J.asking.typed(m.text);               // (else it is over with it: engine/guard/asks.js)
    if (hushes(asKnown(m.text || ''))) {
      // (mind/requests.js: his voice, or the work he does in silence. That only in a voice known to be theirs: "hang on" is said to anybody in the room)
      if (!late && m.theirs === true) J.holdOn(m.text);
      else { J.hush(); if (J.turn && J.turn.hushed) J.turn.hushed(); if (J.dropLooking && /\b(?:enough|quiet|silence)\b/i.test(m.text)) J.dropLooking(); }
    }
    else if (late && since < 10000) { J.log('voice stop: a late one after another stop, his voice only'); J.hush(); }
    else J.cancelJob();
    stopAt = Date.now(); stopLate = late;
  }
  // Open conversation (ears/openconv.py): after an exchange he can be spoken to without his name for some minutes, and
  // each exchange starts them again. In By name with "openTrial" the same is counted and nothing is answered but a word
  // he told them to say.
  const talkKind = () => (settings.talk === 'open' ? 'live' : settings.openTrial === true ? 'trial' : '');
  let openUntil = 0, openAt = 0, told = { words: [], until: 0, at: 0 };
  function openTalk() {
    const left = Math.round((told.until - Date.now()) / 1000), kind = talkKind() || (left > 0 ? 'said' : '');
    if (!kind) return;
    const secs = kind === 'said' ? left : Math.max(left, Math.round((Number(settings.openMinutes) || 5) * 60));
    openAt = Date.now(); openUntil = openAt + secs * 1000;
    tellEar(`open ${secs} ${kind}`);
  }
  // "Say next when it's boiling.": those words are to him without his name, in By name too, for ten minutes from the line
  // and from each time they are said (a recipe takes longer than one wait). He asks for "next" with the first step only: what a later
  // step asks for ("tell me when it's golden") comes beside it, and while "next" is awaited a remark of theirs starts the ten minutes again
  // too, for half an hour after the last such word at most (a talk that goes on after the recipe would hold back his own news all evening)
  const waits = () => told.until > Date.now();
  // ("I'm done." and "That's it." are what one says of a step)
  const leaves = (t) => GOODBYE.test(asKnown(String(t || ''))) && !(waits() && /\b(?:i'?m done|that'?s it)\b(?! for )/i.test(t));
  function awaitWords(words, remark) {
    if (!words.length || (remark && (!words.includes('next') || Date.now() - told.at > 1800e3))) return;
    told = { words: waits() ? [...new Set([...told.words, ...words])] : words, until: Date.now() + 600e3, at: remark ? told.at : Date.now() };
    if (!fs.existsSync(J.P.data('voiceprint.npy'))) return;
    openTalk(); tellEar(`expect 600 ${told.words.join('|')}`);
  }
  J.midStep = waits;       // (their hands are full: nothing he would bring up himself comes in between)
  J.on('spoken', (m) => awaitWords(awaits(m && m.text)));
  J.on('heard', (t) => { if (waits() && !leaves(t)) awaitWords(told.words, !J.toldToSay(t)); });       // (spoken or typed)
  // (also with his name, or typed: mind/requests.js; the same words behind it as in openconv.py, CLOSING)
  const TAIL = '(?:\\W+(?:one|step|bit|please|then|now|thanks|thank you|cheers|mate|man|bro|dude|u+m+|u+h+))*\\W*$';
  const awaited = (text) => {
    const t = asKnown(String(text || '')).trim();
    return told.until > Date.now() && t.split(/\s+/).length <= 12 && new RegExp(`(?:^|[^\\w'\u2019])(?:${told.words.join('|')})${TAIL}`, 'i').test(t);
  };
  // ("Next. Oh, and I'm out of parsley, what else could I use?": a sentence of its own is that word too)
  J.toldToSay = (text) => awaited(text) || (told.until > Date.now() && asKnown(String(text || '')).split(/(?<=[.!?])\s+/)
    .some((s) => new RegExp(`^\\W*(?:(?:ok|okay|right|and|yes)\\W+)*(?:${told.words.join('|')})${TAIL}`, 'i').test(s)));
  J.closeTalk = (why) => closeTalk(why);
  function closeTalk(why) { if (openUntil > Date.now()) { J.log(`open conversation: closed (${why})`); tellEar('open 0'); } openUntil = told.until = 0; }
  J.on('speech:started', () => { if (openUntil > Date.now() && Date.now() - openAt > 10e3) openTalk(); });     // (sent four times a second while he speaks)
  // he asked them something: for a minute the next words in their voice are the answer, whatever their form
  J.on('asked', () => { if (openUntil > Date.now()) tellEar('answer 60'); });
  J.on('ear:exit', () => { openUntil = told.until = 0; });
  // -> what he says to it. Without a voiceprint anyone in the room would be answered, so it is not turned on.
  // Which microphone he listens to: '' the one Windows uses, or one of those there are, by its name (Settings), or by
  // what they call it ("use the webcam mic"). -> what he says to it
  const KINDS = { webcam: /web ?cam|camera|\bc9\d\d\b|brio/i, headset: /headset|casque|headphones?|earphones?|hyperx|airpods|buds/i };
  J.micChoices = () => ['', ...E.mics];
  J.setMic = (which) => {
    const name = KINDS[which] ? E.mics.find((n) => KINDS[which].test(n)) : which;
    if (name === undefined || name && !E.mics.includes(name)) return { ok: false, say: `I don't see a ${KINDS[which] ? `${which} microphone` : 'microphone by that name'}. Is it plugged in?` };
    settings.mic = name; J.save(); tellEar('mic'); J.log(`mic: ${name || 'the one Windows uses'}`);
    return { ok: true, say: name ? `Listening through the ${KINDS[which] ? which : shortDevice(name)} now.` : 'Listening through the microphone Windows uses.' };
  };
  J.setTalk = (how) => {
    const open = how === 'open';
    if (open && !fs.existsSync(J.P.data('voiceprint.npy'))) return { ok: false, say: 'I need to know your voice first. Say "learn my voice", then ask me again.' };
    if (!open) closeTalk('by name');
    settings.talk = open ? 'open' : 'name'; J.save();
    if (open) openTalk();
    J.log(`talk: ${settings.talk}`);
    const n = settings.openMinutes;
    return { ok: true, say: open ? `Open conversation is on. After we talk, you can go on without my name for ${n} minute${n === 1 ? '' : 's'}.` : 'By name it is. Say my name when you want me.' };
  };
  function onEvent(m, line) {
    E.lastMsg = Date.now();
    // what they said to somebody else goes to the mind alone: in no log, to no window
    const missed = m.missed;
    if (missed) { m = { ...m }; delete m.missed; line = JSON.stringify(m); }
    // (a heartbeat every 10 s was 95% of the log; only the ones where something came near to waking him are tuning data)
    if (m.e !== 'level' && m.e !== 'pauses' && !(m.e === 'heartbeat' && !(m.best_score >= 0.2))) J.log(`ear ${line}`);
    if (m.e === 'pauses') J.log(pausesLine(m));
    if (m.e === 'company' && J.company) J.company(true);           // (somebody else is in the room: what is private stays unsaid, core/mind)
    if (m.e === 'micchange') J.healer.incident('mic', `default microphone changed to ${m.name}`, 'switched to it', { tell: `Switched to ${shortDevice(m.name)}.` });
    if (m.e === 'resumed') { J.log(`the PC woke from sleep (${m.gap} s away): warming up`); J.ttsWrite({ op: 'wake' }); J.emit('resumed'); }
    if (m.e === 'micsilent') J.healer.incident('mic', 'the microphone sends only silence', 'reopened it', { tell: m.again ? 'Your microphone is only sending silence. Is it muted?' : '' });
    if (m.e === 'gpufail') J.healer.incident('hearing', `speech recognition on the graphics card failed: ${m.message || ''}`.trim(), 'switched to the processor');
    if (m.e === 'clip') J.emit('ear:clip', m);
    // (stopOn: a recording throws away what it is told meanwhile, "stopwatch" too, so the half second below tells it again)
    if (m.e === 'state') { J.s.earState = m.s; E.left = 1; if (m.s === 'standby') stopOn = roomNow = null; J.emit('ear:state', m.s); }
    if (m.e === 'level') { E.level = m.v || 0; E.left = m.left ?? 1; if (m.b) E.bands = m.b; }
    if (m.e === 'wake') { E.lastWakeAt = Date.now(); J.fx('wake'); }
    if (m.e === 'text') { E.lastWakeAt = 0; J.fx('heard'); }
    if (m.e === 'cancelled' && !m.barge && E.lastWakeAt && Date.now() - E.lastWakeAt < 40000) { E.lastWakeAt = 0; J.fx('miss'); }   // he said the name, then nothing
    else if (m.e === 'cancelled' && m.again) J.fx('miss');           // (26 Dec 2026: an answer to his question not taken for its voice; the listener sounds its low note and listens once more)
    if (m.e === 'cancelled' && m.unheard) J.emit('ear:unheard');      // they called him and spoke, and no words came of it: he asks (features/presence/cues.js)
    if (m.e === 'ready') E.ready = true;
    // his hearing was let go for the PC ('off'), and is on its way back: until then he is not ready (screen/desktop.js)
    if (m.e === 'idle') { E.rest = m.on ? (m.rests ? 'off' : '') : (m.loads ? 'back' : ''); E.restAt = Date.now(); }
    if (m.e === 'back') E.rest = '';
    // called by name, and nothing more: he answers (not while something waits for a yes: his own must not be near it)
    if (m.e === 'called' && (m.thanks || m.night)) J.say(m.night ? 'Good night.' : 'Any time.', { now: true, part: true });
    else if (m.e === 'called' && !(J.pendingAsk && J.pendingAsk()) && !(J.catchUp && J.catchUp('called'))) J.say(m.woken ? AWAKE.now : hello(), { now: true, part: true });
    if (['mic', 'model', 'ready', 'error', 'gamemode', 'idle'].includes(m.e)) J.emit('ear:event', m);   // engine/run/running.js
    if (m.e === 'mic') { E.mic = m.name; E.lost = false; if (Array.isArray(m.all)) E.mics = [...new Set(m.all.map(String))]; J.emit('mic:changed'); }
    if (m.e === 'error') { E.error = m.message; if (/^microphone (unavailable|stopped)/.test(m.message)) E.lost = true; J.healer.note('hearing', m.message); }
    if (m.e === 'wake' || m.e === 'bargein') J.emit('addressed', { barge: m.e === 'bargein' });   // stop talking the moment he speaks to Assistant
    if (m.e === 'duck') J.ttsWrite({ op: 'duck', gain: m.on ? (m.wait ? 0 : 0.3) : 1 });         // he waits, or lowers his voice, while he may be cutting in
    // (vouched: after a wake word plainly in their voice the request is trusted whatever is under it, ears/listener.py)
    if (m.e === 'speaker' && Number(m.score) >= PLAINLY) E.plain = Date.now();
    if (m.e === 'speaker') E.voice = { score: Number(m.score) || 0, at: Date.now(), vouched: Number(m.need) === 0 && Number(m.wake_voice) >= 0.5 };
    if (m.e === 'enrolling') J.log(`learning his voice (${m.seconds} s at most)`);
    if (m.e === 'enrolled' || m.e === 'enrollfailed') { J.log(`voiceprint: ${m.e === 'enrolled' ? `made from ${m.seconds} s (steadiness ${m.consistency})` : `not made: ${m.why}`}`); J.emit('ear:enrolled', m); }
    if (m.e === 'early' && J.pilot && J.pilot.prepare) { try { J.pilot.prepare(m.text); } catch (e) { J.log(`pilot: ${e.message}`); } }
    if (m.e === 'text') {
      // They have finished: a line that is ready now is said now (30 Dec 2026: it was held as if they still talked, until
      // 'standby' came some milliseconds later and 350 more had gone by). Not told on the bus: lines held before this
      // go to the mind with the request, or wait for the listener's own 'standby' as ever.
      J.s.earState = 'standby';
      // how sure the words are (the recogniser's own figure for its least sure sentence). Measured on his clips of
      // 1 Dec 2026: what was heard right, -0.20 to -0.59; "Uh, eight reasons?", "He said it isn't", "Wonderful,
      // though", "I'm gonna run it" (none of them what he said), -0.72 to -0.79.
      // (a plain yes in his own voice is not doubted: two words never score well, and "Uh, yes." at -0.83 with his
      // voice at 0.72 was answered "Did you say yes?"; 5 Dec 2026)
      const plainYes = PLAIN_YES.test(asKnown(String(m.text || ''))) && Date.now() - E.voice.at < 5000 && E.voice.score >= 0.5;
      E.unsure = typeof m.sure === 'number' && m.sure < UNSURE && !plainYes ? { text: String(m.text), at: Date.now(), sure: m.sure } : null;
      const other = typeof m.other === 'string' ? m.other.replace(/["\[\]\n]/g, ' ').trim() : '', asYes = asKnown(other);
      E.other = other && !m.bareyes && !YESLIKE.test(asYes) && !YESFIRST.test(asYes) ? { text: String(m.text), other, at: Date.now() } : null;
      E.missed = missed ? { text: String(m.text), words: String(missed).replace(/["\[\]\n]/g, ' ').trim(), at: Date.now() } : null;
      if (E.unsure) J.log(`heard unclearly (${m.sure}): ${String(m.text).slice(0, 80)}`);
      // (25 Dec 2026: the quiet before their first word, ears/listener.py, handed on only while he has said nothing since
      // he last stopped, and read before anything answers these words: what follows a silence is not his echo)
      const lead = typeof m.lead === 'number' && !J.isSpeaking() && J.lastSayAt() < J.speechEndedAt() ? m.lead : 0;
      const after = !J.isSpeaking() && J.lastSayAt() < J.speechEndedAt() ? (Date.now() - J.speechEndedAt()) / 1000 - (m.waited || 0) - (m.written || 0) : 0;
      // the answer to the question that waits for their yes goes no further (engine/guard/asks.js)
      const fresh = Date.now() - E.voice.at < 5000;
      const voice = () => ({ score: fresh ? E.voice.score : null, vouched: fresh && !!E.voice.vouched, plainAt: E.plain || 0, bar: voiceBar(), enrolled: fs.existsSync(J.P.data('voiceprint.npy')), trigger: m.trigger, bareyes: !!m.bareyes, barge: !!m.barge, after });
      // (begun before he spoke: no answer to what he then asked. Nor is a word he told them to say: "Okay, ready.")
      const next = awaited(m.text);
      if (J.asking && !m.begun && !m.request && !(next && m.trigger === 'open') && J.asking.hear(m.text, voice())) {
        E.unsure = E.other = E.missed = null;
        openTalk();
        J.send({ t: 'ear', ...m });
        return;
      }
      J.emit('heard', m.text, m.waited + m.written);
      if (leaves(m.text)) closeTalk('they said goodbye'); else if (!waits()) openTalk();
      // (a yes that does not plainly sound like them is none to an offer of his either: the bar of the guard's own question)
      // A yes may be unsigned for its voice, a refusal never: unsigned, the guard passes over it, and the yes it takes back stood (engine/guard/consent.py)
      const doubted = !!(J.asking && J.asking.theirs) && permits(asKnown(String(m.text || '')), (J.recentSaid ? J.recentSaid(900e3) : []).pop()) && !J.asking.theirs(voice());
      J.submit(m.text, { barge: !!m.barge, noConsent: (!!m.bareyes || doubted) && !refuses(m.text), led: !!m.led, trigger: m.trigger || (m.barge ? 'barge' : 'followup'), voice: Date.now() - E.voice.at < 5000 ? E.voice.score : undefined, lead, after });
    }
    if (m.e === 'cancelled' && m.barge) J.emit('barge:false');        // it was not him talking over Assistant
    if (m.e === 'stop') onStop(m);
    J.send({ t: 'ear', ...m });
  }

  function start() {
    if (J.socket && J.socket.voice !== 'own') return;        // (none, or another program's: core/socket.js)
    E.lastMsg = Date.now();
    E.proc = spawn(J.P.PY, ['-u', path.join(J.P.EARS, 'listener.py')], { windowsHide: true });
    let buf = '';
    E.proc.stdout.on('data', (chunk) => {
      buf += chunk; let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 1);
        let m; try { m = JSON.parse(line); } catch { continue; }
        // (what was heard goes on as it was said, their name for the assistant in it: engine/settings/paths.js, asKnown)
        onEvent(m, line);
      }
    });
    E.proc.stderr.on('data', (d) => { const s = String(d).trim(); if (s && !/Warning|warn\(/.test(s)) { J.log(`ear stderr ${s.slice(0, 500)}`); J.healer.note('hearing', s); } });
    E.proc.on('exit', (code) => {
      J.log(`ear exited ${code}`); J.emit('ear:exit'); E.proc = null; J.s.earState = 'offline'; E.ready = false; E.rest = ''; J.send({ t: 'ear', e: 'state', s: 'offline' });
      if (!J.shuttingDown && !E.healing) J.healer.incident('hearing', `the listener stopped (exit code ${code})`, 'restarted it');
      E.healing = false;
      // Never stay deaf: restart, backing off if it keeps crashing (no microphone at all, for example)
      const now = Date.now();
      E.deaths = E.deaths.filter((t) => now - t < 600000); E.deaths.push(now);
      const wait = Math.max(J.healer.resting('hearing'), Math.min(60000, 1500 * 2 ** (E.deaths.length - 1)));
      if (!J.shuttingDown && !process.env.NOTSKYNET_HUD_NO_EAR) { J.log(`restarting listener in ${Math.round(wait / 1000)} s`); setTimeout(() => { if (!E.proc) start(); }, wait); }
    });
    if (!settings.wake) tellEar('pause');
    for (const k in J.EAR_KEYS) tellEar(`set ${J.EAR_KEYS[k]} ${settings[k]}`);
  }

  // "stop" without the wake word is only listened for while there is something of his to stop: a request being
  // worked on, a helper or a background job, his voice, and for a little while after (ears/listener.py "stopwatch")
  let stopOn = null, stopUntil = 0, roomNow = null, ticks = 0;
  const somethingToStop = () => J.s.thinking || J.s.turnOpen || (J.isSpeaking && J.isSpeaking()) || (J.helpers && J.helpers.active().length > 0) || (J.jobsRunning && J.jobsRunning() > 0);
  setInterval(() => {
    if (!E.proc) { stopOn = null; return; }
    if (somethingToStop()) stopUntil = Date.now() + 12000;
    // (told to wait, or a game or a film is on: what they say then is for others, or for nobody, more often than for him. openconv.py, talking)
    if (ticks++ % 4 === 0) { const r = J.toldToWait && J.toldToWait() ? 'waits' : openUntil > Date.now() && J.L.busyNow && J.L.busyNow() ? 'busy' : 'free'; if (r !== roomNow && E.ready) { roomNow = r; tellEar(`room ${r}`); } }
    const on = Date.now() < stopUntil;
    if (on !== stopOn && E.ready) { stopOn = on; tellEar(`stopwatch ${on ? 1 : 0}`); }
  }, 500);
  J.on('request', () => { stopUntil = Date.now() + 12000; if (stopOn === false && E.ready) { stopOn = true; tellEar('stopwatch 1'); } });
  J.on('ear:exit', () => { stopOn = roomNow = null; });
  // His name changed while he runs (ears/wakesetup.py: at the first meeting, or "call yourself ..."): the listener
  // reads its wake word as it starts, so it is started again, as a repair of its own is (no incident).
  // (20 Dec 2026: a new name was heard only after a restart of the whole app.)
  const nameOf = () => { try { return J.P.assistant(); } catch { return ''; } };
  let nameNow = nameOf();
  const nameWatch = setInterval(() => {
    const n = nameOf() || nameNow;
    if (n === nameNow) return;
    nameNow = n;
    J.send({ t: 'named', name: n });                       // (the windows that show it)
    if (E.proc) { E.healing = true; J.log('hearing: his name was changed; the listener is started again'); try { E.proc.kill(); } catch {} }
  }, 3000);
  if (nameWatch.unref) nameWatch.unref();
  J.onMessage('listen', () => { J.hush(); tellEar('listen now'); });
  J.onMessage('cancel', () => tellEar('cancel'));
  J.onMessage('set', (m) => {
    if (m.key === 'popups' || m.key === 'popupSounds') { settings[m.key] = !!m.value; J.save(); return; }   // Settings (engine/settings/settingsdesk.js)
    if (m.key === 'stage') { settings.stage = !!m.value; J.save(); if (J.stage) J.stage.show(!!m.value); return; }
    if (m.key !== 'wake' && m.key !== 'follow') return;
    settings[m.key] = !!m.value; J.save();
    if (m.key === 'wake') { if (!m.value) closeTalk('the wake word is off'); tellEar(m.value ? 'resume' : 'pause'); }
  }, 'inner');
  J.onMessage('tune', (m) => {
    if (!J.TUNING[m.key] || !Number.isFinite(m.value)) return;
    const [, min, max] = J.TUNING[m.key];
    settings[m.key] = Math.min(max, Math.max(min, m.value)); J.save();
    if (J.EAR_KEYS[m.key]) tellEar(`set ${J.EAR_KEYS[m.key]} ${settings[m.key]}`);
    if (m.key === 'speed') J.warmVoice();
  }, 'inner');
  J.onConnect(() => { if (!E.proc && !process.env.NOTSKYNET_HUD_NO_EAR) start(); });

  // learning his voice (app/features/ears/voice.py enroll): the listener keeps what he reads aloud while Assistant is quiet
  J.route('/voice', (req, res, url) => {
    if (url.searchParams.get('do') !== 'enroll') { res.writeHead(400).end('unknown'); return; }
    if (!E.proc) { res.writeHead(200).end(JSON.stringify({ ok: false, why: 'the listener is not running' })); return; }
    const secs = Math.min(120, Math.max(15, Number(url.searchParams.get('seconds')) || 60));
    if (enrollWaiter) enrollWaiter({ ok: false, why: 'replaced by a new enrolment' });
    let done = false;
    const finish = (m) => { if (done) return; done = true; clearTimeout(t); enrollWaiter = null; res.writeHead(200).end(JSON.stringify(m.e ? { ok: m.e === 'enrolled', ...m } : m)); };
    const t = setTimeout(() => finish({ ok: false, why: 'no answer from the listener' }), (secs + 30) * 1000);
    enrollWaiter = finish;
    tellEar(`enroll ${secs}`);
  });
  let enrollWaiter = null;
  J.on('ear:enrolled', (m) => { if (enrollWaiter) enrollWaiter(m); });
  Object.assign(J, { tellEar, ear: E, startEar: start, openTalk });
};
module.exports.pausesLine = pausesLine;
module.exports.GOODBYE = GOODBYE;
// While something waits for their yes (a send, a purchase, a deletion: engine/guard/asks.js), is this a yes in a voice that
// does not reach the full bar? A short follow-up passes the ears at seven tenths of it, because their own quick
// answers score low: right for a conversation, and until 20 Dec 2026 also the bar for the one word that lets an
// action go, which a television or someone in the room could say. Not held: their key, a wake word plainly theirs,
// no voiceprint (voice null) or the check off (bar 0), nothing waiting, and anything that is not a yes.
const YESLIKE = /\b(?:yes|yeah|yep|yup|ok|okay|sure|please|send(?: it)?|go ahead|do it|confirm(?:ed)?|correct|right|absolutely|affirmative)\b/i;
// (25 Dec 2026: the listening for an answer now opens after every line of his while a question waits, voice/speech.js,
// and the words above are fewer than engine/guard/consent.py takes for a yes: "alright", "fine", "sounds good", "of course",
// "mhm", "you can" went on at the gentle bar, as said. Its other words, where it looks for them: at the start of
// the reply, after a sound or his name (a word and a comma) at most; and as long a reply as it reads for one, ten words.)
const YESFIRST = /^\W*(?:(?:hey|ok|okay|uh+|um+|oh|well|so|and)[\s,.!]+)*(?:(?:assistant\b[,.!]?|[\p{L}'-]+[,.!])\s+)?(?:go right ahead|proceed|go for it|go on|go(?=\W*$)|run it|please do|(?:it|that)(?:'s| is) (?:ok|okay|fine|alright|all right|good|a yes)|fine|alright|all right|sounds good|that works|works for me|all good|do that|just (?:do|run|send) it|i (?:already |just )?said yes|mhm+|mm-?hm+|uh[- ]?huh|sure thing|definitely|of course|post it|buy it|delete it|exactly|i do(?=\W*$)|you (?:can|may)|you (?:have|got|'ve got) my|i (?:approve|authori[sz]e|agree|allow it)|approved|permission granted|feel free|sim|claro|pode|podes|envia|manda|oui|ouais|vas-y|envoie|d'accord|s[i\u00ed]|vale|ja|genau|certo)(?![\p{L}\p{N}_])/iu;
// Could these words let something go? A yes, whatever they answer to his own "Shall I take ... off?", or an order to take something out (engine/guard/consent.py, offer_taken, told_to)
const permits = (said, his) => YESLIKE.test(said) || YESFIRST.test(said) || /\b(?:delete|remove|erase|bin|drop|ditch|scrap|clear|get rid of|take)\b/i.test(said) || /\b(?:delete|remove|bin|clear|take)\b[^.!?]*\?\W*$/i.test(his || '');
module.exports.permits = permits;
// Does it refuse, or take something back? What judge() calls a no, or a word of consent.py's stops() with nothing in it that could make a yes of it
// all the same ("yes, cancel it", "go ahead, don't ask me again")
const REFUSES = /\b(?:no|nope|nah|not|never|don['\u2019]?t|do not|stop|cancel|wait|leave|keep|skip|forget|hold on|hang on)\b/i, AGREES = /\b(?:yes|yeah|yep|yup|sure|go ahead|go on|do it|you (?:can|may)|why not|no (?:problem|worries))\b|^\W*(?:ok|okay|right|please|alright|fine)\W+(?:please\W+)?(?:cancel|remove|delete)\b/i;
const refuses = (said) => {
  const t = asKnown(String(said || '')).replace(/\W+(?:ok|okay|all ?right|right|please)\?\W*$/i, '');
  // ("please delete the letters, not the lamps", "okay, forget that, tell Robin I'm late" order something as well, and keep the bar of a yes: the verbs
  // are those an order is known by, consent.py ORDER. "No, leave the message" orders nothing)
  if (/\b(?:delete|remove|erase|bin|send|forward|post|share|publish|push|buy|pay|order|book|install|uninstall|run|tell|text|message|write|reply|answer|whatsapp|schedul|envoi|envoy|ecri[st]|mandar?\b|envia|escrev|schick|schreib|(?:call|ring|phone|dis|diz|sag)\b)/i.test(t.normalize('NFD').replace(/\p{M}/gu, '').replace(/\b(?:the|an?|my|your|his|their|any)\s+\w+/gi, '').replace(/\b(?:don['\u2019]?t|do not|not|never|stop|cancel)\W+(?:you\W+)?(?:dare\W+)?\w+/gi, ''))) return false;
  return !/\b(?:ask|need|approve|permission)/i.test(t) && REFUSES.test(t) && (judge(t) === 'no' || (!AGREES.test(t) && !/\?/.test(t)));
};
module.exports.refuses = refuses;
// a sentence plainly theirs: for a while after it a short word needs less to be taken for theirs (engine/guard/asks.js)
const PLAINLY = 0.6;
