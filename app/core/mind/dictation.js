// Dictation: what they say is typed where their cursor is, in any app, with no model in between (app/features/abilities/pc/typetext.py).
//   "type cheap flights to Lisbon"            one go: the words after "type" are typed
//   "start dictating" ... "stop dictating"    everything said is typed, sentence by sentence, without the wake word
//       "scratch that"      takes the last sentence back          "new line", "new paragraph"
//       "press enter"       the Enter key                         "stop dictating", "that's all"
//       "make it shorter", "clean that up", "make it more formal"   the mind rewrites what was dictated, in place
// (1 Dec 2026: "I want to go beyond clicks": until now every message, form and document sent him back to the keyboard.)
// Never typed into: a password field, a private window (the tool refuses and says why).
'use strict';
const { asKnown } = require('../engine/settings/paths');      // (their name for the assistant, as the built-in phrases have it)
const { execFile } = require('child_process');

const HEY = '(?:(?:hey |ok |okay )?assistant[, ]+)?';
const START = new RegExp(`^${HEY}(?:(?:please |can you |could you )?(?:start|begin) (?:dictating|dictation|taking dictation|typing what i say)|dictation (?:mode|on)|take (?:a |some |this )?dictation|dictate(?: (?:this|for me))?)(?: please| now)?\\W*$`, 'i');
const ONE = new RegExp(`^${HEY}(?:please |can you |could you )?(?:type out|type in|type|dictate)[:,]?\\s+(.{2,})$`, 'i');
// "type that in the terminal", "type it out", "type of ...": not words to type, the mind's
const NOT_TEXT = /^(?:it|that|this|them|something|anything)(?: (?:in|into|out|up|down|for|to|on|again|here|there)\b.{0,40})?\W*$|^(?:of|faster|slower|for me|what i say)\b/i;
const STOP = /^(?:(?:please )?(?:stop|end|finish|exit|quit|leave)(?: the)? (?:dictating|dictation|typing)|dictation off|stop|(?:ok(?:ay)?[, ]+)?that'?s (?:all|it)|that is all|i'?m done|done dictating)(?:,? (?:assistant|now|please|thanks|thank you))*\W*$/i;
const SCRATCH = /^(?:scratch|delete|remove|undo|erase|strike) (?:that|this|the last (?:bit|one|sentence|part|line))\W*$/i;
const NEWLINE = /^(?:new|next) line\W*$/i, NEWPARA = /^(?:new|next) paragraph\W*$/i;
const ENTER = /^(?:press enter|hit enter|enter|send it|send)\W*$/i;
const REWRITE = /^(?:(?:please |can you |could you )?(?:make (?:it|that|this) .{3,60}|clean (?:it|that|this) up|tidy (?:it|that|this)(?: up)?|fix (?:it|that|this)(?: up)?|rewrite (?:it|that|this).{0,60}|rephrase (?:it|that|this).{0,60}|translate (?:it|that|this) (?:in)?to .{3,30}|correct (?:it|that|this))|shorter|more formal|less formal|friendlier|more polite)\W*$/i;

// What was dictated, tidied by rule (19 Dec 2026; the setting "dictationTidy": "light" or "model", off unless
// chosen): the sounds that are no words ("um", "uh", "er", "hmm") and a small word said twice go, the sentence stays.
// At once and with no model. '' when the sentence was only such a sound. English sounds; other languages pass as heard.
const FILL = /(?:,\s*|\s+|^)(?:u+h*m+|u+h+|er+m*|h+m+|mm+)(?![\w'’-])[,;]?/gi;
const TWICE = /\b(the|a|an|i|and|to|of|in|is|it|we|you|so|but|it's|that's|i'm)(?:\s+\1)+\b/gi;
function tidy(text) {
  const before = String(text || '').trim();
  let t = before.replace(FILL, ' ').replace(TWICE, '$1');
  t = t.replace(/\s+([,.;!?])/g, '$1').replace(/^[\s,;]+/, '').replace(/\s{2,}/g, ' ').trim();
  if (!/[a-z0-9\u00c0-\u024f]/i.test(t)) return '';
  if (t !== before && /^[A-Z\u00c0-\u00de]/.test(before) && /^[a-z\u00e0-\u00ff]/.test(t)) t = t[0].toUpperCase() + t.slice(1);
  return t;
}
const TIDY_FROM = 60;                                        // characters: less than this is not worth a model's turn

// the words after "type": as heard, a short one without its sentence dressing ("type cheap flights" is a search, not a sentence)
// 25 Dec 2026: "type hello in Claude" typed "hello in Claude" wherever the cursor was. Words that end with the place
// they are for, an app that is docked now, are the screen pilot's. Not when they are a
// sentence somebody writes: "I wrote it in Word" is typed as it was said, also while Word is docked.
const INTO = /\s(?:in|into) /gi, ENDING = /(?:,? and (?:then )?(?:(?:press|hit) enter|send it))?[\s.!]*(?:,? please)?[\s.!]*$/i;
const SENTENCE = /^(?:(?:and|but|so|because|also|yes|no|ok(?:ay)?|well|then|maybe),? )*(?:(?:i|you|he|she|it|we|they|that|there|who)(?:['’](?:s|m|re|ve|ll|d))?|the|this|these|those|my|your|his|her|its|our|their|let['’]?s|let|please|send|leave|put|enter|fill|write|keep|see|meet|call|join|everyone|everything|nobody|somebody|someone|as|can we|attached is|how (?:to|do|does|can)) /i;
// (the "in" belongs to the word before it: "the numbers are in Excel", "report written in Word", "ten years of experience in Excel")
const BELONGS = /(?:\b(?:is|are|was|were|be|am|been|it|them|(?:see|meet|join|call|to|with) (?:you|me|us|him|her)|work(?:s|ed|ing)?|made|done|sav(?:ed?|ing)|writ(?:e|ten|ing)|wrote|shared?|posted|open(?:ed)?|edit(?:ed)?|talk(?:ed|ing)?|chat|meeting|call|experience|skills?|(?:said|told|asked|wrote) (?:that|this|so|me|us|you|him|her|them))|['’](?:s|re|m))$/i;
function hasPlace(text) {
  if (text.split(/[,.;:!?]\s+/).some((s) => SENTENCE.test(s))) return false;          // ("hi Sam, I put the numbers in Excel")
  const t = text.replace(ENDING, ''), { appName, isDocked } = require('./intents');
  return [...t.matchAll(INTO)].some((m) => {                 // (each "in" there is: "type flights in May in Claude")
    const at = t.slice(m.index + m[0].length);
    return !BELONGS.test(t.slice(0, m.index)) && isDocked(appName(at));
  });
}
function oneShot(text) {
  const m = ONE.exec(String(text || '').trim());
  if (!m || NOT_TEXT.test(m[1].trim()) || hasPlace(m[1].trim())) return '';
  let t = m[1].trim().replace(/^(?:this|that|the following)\s*[:,]\s*/i, '');
  if (t.split(/\s+/).length <= 4) t = t.replace(/[.]$/, '');
  else t = t[0].toUpperCase() + t.slice(1);
  return t;
}

module.exports = function dictation(J) {
  const IDLE = 75e3;                                         // this long with nothing said: dictation ends by itself
  const D = { on: false, chunks: [], into: '', lastAt: 0, ended: 0, last: null, queue: Promise.resolve() };
  const tool = () => J.abilities.tool('typetext.py');
  const mode = () => { const m = String(J.settings.dictationTidy || ''); return m === 'light' || m === 'model' ? m : 'off'; };
  const run = (args) => new Promise((res) => {
    const t = tool();
    if (!t) return res({ code: 1, out: 'no typing tool' });
    execFile(J.P.PY, [t, ...args], { timeout: 20000, windowsHide: true }, (err, out) => res({ code: err ? (err.code || 1) : 0, out: String(out || '').trim() }));
  });
  const refused = (r) => (/^REFUSED: (.+)$/m.exec(r.out) || [])[1] || '';
  const then = (fn) => { D.queue = D.queue.then(fn).catch((e) => J.log(`dictation error: ${e.message}`)); return D.queue; };

  function off(why, say) {
    if (!D.on) return;
    D.on = false; D.ended = Date.now();
    D.last = { chunks: D.chunks.slice(), into: D.into, at: Date.now() };
    J.log(`dictation: off (${why}), ${D.total || 0} characters typed in all`);
    J.send({ t: 'dictation', on: false });
    if (say) J.say(say, { interrupt: true });
    // "model": the whole text once more, in the way that fits where it went, through the path "clean that up" takes
    if (mode() === 'model' && why !== 'refused' && D.last.chunks.reduce((s, c) => s + c.n, 0) >= TIDY_FROM) { rewrite('', D.last.chunks, true); D.last = null; }
  }
  function typeChunk(text) {
    return then(async () => {
      const r = await run(['type', text, '--json']);
      const why = refused(r);
      if (why) { J.log(`dictation: refused (${why})`); const was = D.on; off('refused'); J.say(`I can't type there: ${why}.`, { interrupt: true }); return was; }
      let o = {};
      try { o = JSON.parse(r.out.split(/\r?\n/).pop()); } catch {}
      if (!o.typed) { J.log(`dictation: nothing typed (${r.out.slice(0, 120)})`); return false; }
      D.chunks.push({ n: o.typed, text }); D.total = (D.total || 0) + o.typed;
      D.into = o.into || D.into;
      J.log(`dictation: typed ${o.typed} characters into ${o.into || 'the app'}${o.all === false ? ' (stopped: the window changed)' : ''}`);
      return true;
    });
  }

  // a heard sentence: true when dictation took it (it is then no request)
  function hear(text) {
    const said = String(text || '').trim(), t = asKnown(said, true);  // (t: for the phrases below; what is typed is as they said it, a sentence that begins with the name too)
    if (!t || t.startsWith('[') || !tool()) return false;
    if (!D.on) {
      if (START.test(t)) {
        then(async () => {
          const r = await run(['where']);
          const why = refused({ out: r.out.replace(/^.*\(REFUSED: (.+)\)$/m, 'REFUSED: $1') });
          if (why) { J.say(`I can't type there: ${why}.`, { interrupt: true }); return; }
          D.on = true; D.chunks = []; D.total = 0; D.lastAt = Date.now(); D.into = '';
          J.log(`dictation: on (${r.out.slice(0, 80)})`);
          J.send({ t: 'dictation', on: true });
          J.say('Go ahead.', { interrupt: true });
        });
        return true;
      }
      const one = oneShot(t);
      if (one) {
        D.chunks = []; D.lastAt = Date.now();
        typeChunk(one).then(() => { D.last = { chunks: D.chunks.slice(), into: D.into, at: Date.now(), one: true }; });
        return true;
      }
      // just after dictating: "make it shorter", "clean that up" still mean what was typed
      // (after a single "type X" only for a minute: "fix this" three minutes later is about something else)
      if (D.last && Date.now() - D.last.at < (D.last.one ? 60e3 : 3 * 60e3) && D.last.chunks.length && REWRITE.test(t)) { rewrite(t, D.last.chunks); D.last = null; return true; }
      return false;
    }
    D.lastAt = Date.now();
    if (STOP.test(asKnown(t))) { off('he said so', 'Done.'); return true; }
    if (SCRATCH.test(t)) {
      then(async () => {
        const c = D.chunks.pop();
        if (!c) return;
        await run(['back', String(c.n)]);
        J.log(`dictation: took back ${c.n} characters`);
      });
      return true;
    }
    if (NEWLINE.test(t) || NEWPARA.test(t)) { const nl = NEWPARA.test(t) ? '\n\n' : '\n'; typeChunk(nl); return true; }
    if (ENTER.test(t)) { then(async () => { await run(['key', 'enter']); D.chunks = []; }); return true; }
    if (REWRITE.test(t) && D.chunks.length) { rewrite(t, D.chunks.slice()); D.chunks = []; return true; }
    // a sentence: after the one before it, a space (not at the start of a line)
    const prev = D.chunks[D.chunks.length - 1];
    const words = mode() === 'off' ? said : tidy(said);
    if (!words) return true;                                 // (only a sound: heard, and nothing to type)
    typeChunk((prev && !/\n$/.test(prev.text) ? ' ' : '') + words);
    return true;
  }
  // "make it shorter": the mind writes the new text and puts it in place of the old
  // own: the tidy-up their setting asks for when dictation ends. Not their words: nothing is written down as said.
  function rewrite(ask, chunks, own) {
    const n = chunks.reduce((s, c) => s + c.n, 0), text = chunks.map((c) => c.text).join('');
    if (own) {
      J.log(`dictation: tidy-up of ${n} characters (the setting)`);
      J.setThinking(true);
      J.sendRequest(`[Dictation tidy-up, asked for by their setting, not said just now. They dictated this into ${D.into || 'their app'} a moment ago and it is still there, the cursor right after it (${n} characters): "${text.slice(0, 4000)}". `
        + `Tidy it the way that fits that app: a chat, short and plain; a mail or a document, whole sentences and paragraphs; code, a terminal or a search box, leave it exactly as it is. Take out false starts and repeats, fix punctuation and words plainly misheard; keep their words and their meaning, add nothing. `
        + `If nothing needs changing, do nothing. Otherwise put the result in its place with one command: PY ${tool()} replace ${n} "the new text" (\\n for a new line). Nothing else is typed. Say nothing.]`);
      return;
    }
    J.log(`dictation: rewrite asked (${ask.slice(0, 60)}) of ${n} characters`);
    J.brain.logTurn('user', ask);
    J.setThinking(true);
    J.sendRequest(`[Dictation: they dictated this into ${D.into || 'their app'} a moment ago and it is still there, the cursor right after it (${n} characters): "${text.slice(0, 4000)}". `
      + `Do what they ask to that text and put the result in its place with one command: PY ${tool()} replace ${n} "the new text" (\\n for a new line). Nothing else is typed. Then say one or two words, not the text.] ${ask}`);
  }

  // while dictating he keeps listening without the wake word; a long silence ends it
  setInterval(() => {
    if (!D.on) return;
    if (Date.now() - D.lastAt > IDLE) { off('silence', 'Dictation off.'); return; }
    if (J.s.earState === 'standby' && !J.isSpeaking() && !J.s.thinking) J.tellEar('listen dictation 20');   // (said to be dictation: words not in their voice get no second listening and no sound, ears/listener.py)
  }, 700);

  // the choice made in Settings (engine/settings/settingsdesk.js)
  if (J.onMessage) J.onMessage('dictationtidy', (m) => {
    const v = String((m && m.value) || '');
    if (v !== 'off' && v !== 'light' && v !== 'model') return;
    if (v === 'off') delete J.settings.dictationTidy; else J.settings.dictationTidy = v;
    J.save(); J.log(`dictationTidy: ${v} (Settings)`);
  }, 'inner');
  J.dictation = { hear, oneShot, on: () => D.on, off: () => off('asked') };
};
Object.assign(module.exports, { oneShot, tidy, START, STOP, SCRATCH, REWRITE, ONE });
