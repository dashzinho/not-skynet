// How Assistant says things: varied acknowledgements (never the same stock line twice in a row), pacing, spoken times
// and dates, and the spoken answer kept within a length that fits what he asked.
'use strict';
const { asKnown } = require('../../core/engine/settings/paths');      // (their name for the assistant, as the patterns here have it)
const status = require('../screen/status');

// ---------------- varied acknowledgements ----------------
// A person never says the same stock line twice in a row, and rarely twice in an hour. Every pick avoids anything
// said in the last hour (across all categories) and falls back to the least recently used line.
// The lines themselves are in phrases.json, per language (the voice reads each line's language there too)
const PHRASES = Object.fromEntries(Object.entries(require('./phrases.json')).filter(([k]) => !k.startsWith('_')));
const ACKS = PHRASES.en;
// what he says while a request waits on one of his parts (engine/run/running.js), warmed like the other stock lines
const RUNNING_SAY = {
  mind: ["I'm waiting on my mind to start.", 'My mind is still starting, one moment.'],
  voice: ['My voice is still loading.', "I'm loading my voice, nearly there."],
  languages: ["I'm loading my other languages, one moment.", 'Still loading that language.'],
  hearing: ['My hearing is still loading.', "I'm still loading my hearing."],
};
// called from a rest, as soon as he can be used (27 Dec 2026); voice: the same while his natural voice is on its way and
// the lighter one speaks ("are you awake?" was answered with only "I'm loading my voice, nearly there")
const AWAKE = { now: "I'm awake.", voice: "I'm awake. My usual voice is still loading." };
const RUNNING_LINES = [...Object.values(RUNNING_SAY).flat(), ...Object.values(AWAKE)];
const LANG = require('../../core/engine/settings/languages');
const saidAt = new Map();          // line -> last time it was used
const HOUR = 3600000;
function pickFresh(pool) {
  const now = Date.now();
  const fresh = pool.filter((x) => now - (saidAt.get(x) || 0) > HOUR);
  const pick = fresh.length ? fresh[Math.floor(Math.random() * fresh.length)]
    : [...pool].sort((a, b) => (saidAt.get(a) || 0) - (saidAt.get(b) || 0))[0];
  saidAt.set(pick, now);
  return pick;
}
const FRUSTRATED = /\b(ugh|damn|annoying|come on|again|still not|not working|why (?:is|does|did|won'?t)|stupid|hurry)\b/i;
const QUESTION = /\?\s*$|^\W*(?:(?:hey |ok |okay |so )?assistant[, ]*)?(?:what|whats|what's|how|why|when|where|who|which|is|are|was|were|do|does|did|can|could|will|would|should|have|has)\b/i;
// tool: { name } of the tool running right now, if known
function ack(cat, userText, tool) {
  const lang = LANG.guess(userText || '');
  const local = lang !== 'en' && PHRASES[lang];
  if (cat === 'working' && (QUESTION.test(asKnown(userText || '')) || (local && /\?\s*$/.test(userText || '')))) cat = 'checking';
  // (20 Dec 2026: the line said while he gets going says what he is doing, when a tool is at work: screen/status.js)
  if ((cat === 'working' || cat === 'checking') && !local && tool && tool.name) { const l = status.startLine(tool.name, tool.input); if (l) return l; }
  if (local && local[cat]) {               // asked in French, Portuguese...: answered in it (English for the rest)
    const p = cat === 'slow' && FRUSTRATED.test(userText || '') && local.slowSorry ? local.slowSorry : local[cat];
    return pickFresh(p);
  }
  let pool = ACKS[cat] || ACKS.done;
  if (cat === 'slow') {
    if (FRUSTRATED.test(userText || '')) pool = ACKS.slowSorry;
    else if (tool && tool.name) pool = status.slowLines(tool.name) || pool;
  }
  return pickFresh(pool);
}
// Everything above, for warming the voice cache at startup so stock lines play instantly
// (English, and the person's own languages: langs = ["pt", "fr"])
function stockPhrases(langs = []) {
  const all = new Set();
  for (const k in ACKS) ACKS[k].forEach((x) => all.add(x));
  for (const l of langs) if (l !== 'en' && PHRASES[l]) for (const k in PHRASES[l]) PHRASES[l][k].forEach((x) => all.add(x));
  status.allSlowLines().forEach((x) => all.add(x));
  status.allStartLines().forEach((x) => all.add(x));
  RUNNING_LINES.forEach((x) => all.add(x));                  // engine/run/running.js: what he is waiting on
  // (a line with a blank to fill, "{what}", is never said as it stands: not made ready, 15 Dec 2026)
  return [...all].filter((x) => !/\{\w+\}/.test(x));
}

// ---------------- pacing + enforced short answers ----------------
const BAD_NEWS = /\b(could not|couldn'?t|can'?t|cannot|failed|fail|error|sorry|unfortunately|unable|did not work|didn'?t work|problem|went wrong|bad news)\b/i;
function pace(text) {
  const words = String(text).trim().split(/\s+/).length;
  if (BAD_NEWS.test(text)) return 0.9;           // softer and slower for bad news
  if (/!/.test(text) && words < 25) return 1.05;  // a touch brighter for good news
  if (words <= 5) return 1.04;                    // brisk for routine confirmations
  return 1;
}
const WANTS_LONG = /\b(explain|tell me (?:a story|more|about)|walk me through|think out loud|in detail|go on|elaborate|describe|read (?:it|that|this) (?:out|to me)|story)\b/i;
// Where the whole answer stands on a screen they can see (30 Dec 2026, their word: "almost everything he says must be shown
// with more details. The voice should just be like the short tldr"), the voice has less to do: 40 words, 30 beside a page of
// its own, and only these words lift it. What they could not see is said as before.
const WANTS_ALL = /\b(?:in full|in detail|read (?:it|that|this|them) (?:out|to me)|walk me through|think out loud|(?:tell|read) me (?:a|the|another) (?:\w+ )?story|go on|keep going|every word)\b/i;
const wantsAll = (t) => WANTS_ALL.test(String(t || ''));
const SEEN_WORDS = 40, SEEN_PAGE_WORDS = 30;
// A routine command gets a short spoken result; questions and conversation get a real answer
const ROUTINE = /^\W*(?:(?:hey |ok |okay )?assistant[, ]*)?(?:please |can you |could you )?(?:open|close|play|pause|resume|stop|skip|mute|unmute|set|turn|start|launch|remind|show|hide|put|add|remove|delete|send|save|move|snap|minimi[sz]e|maximi[sz]e)\b/i;
// The spoken answer within a word limit that depends on what he asked (only whole sentences; the most important come first)
// Sentences, keeping every word: a full stop inside a word (Zalando.fr, notes.txt, e.g.) does not end a sentence
function sentences(text) { return String(text || '').split(/(?<=[.!?]["')\]]?)\s+/).map((s) => s.trim()).filter(Boolean); }
// A spoken reply that is really a list of facts: several figures (digits or spoken numbers) or a long enumeration
const NUMWORD = /\b(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|million|billion|half|percent)\b/gi;
function factHeavy(text) {
  const t = String(text || '');
  const nums = (t.match(/\d+(?:[.,]\d+)?/g) || []).length + (t.match(NUMWORD) || []).length;
  const words = t.split(/\s+/).length;
  return words >= 35 && nums >= 5;
}
// With a page on screen the figures are there to see, so the voice gives the headline: 60 words, not 120 (30 Nov
// 2026: a median of 73 words per answer beside a chart; "can you repeat that, I wasn't following").
// 1 Dec 2026: "it is talking too much ... he just delivers info on top of info and misses stuff and then repeats
// stuff": answers of 90 to 120 words, each with a caution and an offer added, and a helper's report read out in full
// between two of them. So: 75 words for a real question (not 120), 50 beside a page, 30 for a routine action, and 30
// for anything he says that was not asked for just now (a helper's report, something he noticed).
const PAGE_WORDS = 50;
const limitFor = (userText, page, unasked, seen) => (unasked ? 30 : (seen ? WANTS_ALL : WANTS_LONG).test(userText || '') ? Infinity : ROUTINE.test(asKnown(userText || '')) ? 30 : seen ? (page ? SEEN_PAGE_WORDS : SEEN_WORDS) : page ? PAGE_WORDS : 75);
const wordsOf = (s) => String(s || '').trim().split(/\s+/).filter(Boolean).length;
// A text in lines (a list, a report without full stops) as sentences: a line that starts anew is one, whatever it ends on
function lineSentences(text) {
  return String(text || '').split(/\s*\n+(?!\s*[a-z])/).flatMap((x) => sentences(x.replace(/^\s*(?:[-*#>\u2022]+|\d+[.)])\s+/, '').replace(/\s+/g, ' ').replace(/([^.!?:;,"')\]])\s*$/, '$1.'))).filter((x) => /[\p{L}\p{N}]/u.test(x));
}
// Words that wait for something from them, with or without a question mark: what holds one is never left unsaid (mind/tray.js,
// mind/workers.js). Wide on purpose: a harmless report said whole costs less than a request nobody heard.
const ASKS_THEM = new RegExp(["\\?",
  "\\b(?:unless|if|until|once|when|before|as soon as) you(?:['\u2019](?:re|ve|d)| are| have| would)? (?:say|said|tell|told|want|agree|approve|like|prefer|confirm|happy|ok|okay|fine|ready|decide|choose|rather|object|give|answer)(?:d|ed)?\\b",
  "\\b(?:let me know|tell me|just say|your call|up to you|approv(?:e|al)|permission|otherwise I|(?:unless|until) I hear)\\b",
  "\\byour (?:yes|no|ok|okay|go-ahead|word|decision|choice|answer|reply)\\b", "\\b(?:ok|okay|yes|go-ahead|word|answer|decision) from you\\b",
  "\\byou(?:['\u2019]ll| will| still)? (?:have to|need to|must|should|can) (?:decide|choose|pick|confirm|say|sign)\\b",
  "\\b(?:say|give me|need|wait(?:ing|s)? for) (?:yes|no|the word|your|a yes|you)\\b"].join('|'), 'i');
// The limit is the reply's, not each text block's (15 Dec 2026, a week of 333 spoken replies: what he said before
// his answer, "let me look at ..." between tools, was never counted, and 28 replies went past 75 words although the
// answer itself was within the limit in 14 of them). opts.used: the words already said in this reply; they are taken
// from what the next block may hold. The answer itself is never what pays for the narration: it always keeps its
// first two sentences or thirty words, whichever is more (and never more than it would have had with nothing said).
const FLOOR_WORDS = 30;
const ASK_WORDS = 30;              // the longest closing question a cut for length keeps (shorten)
function budget(sents, userText, opts = {}) {
  const limit = limitFor(userText, opts.page, opts.unasked, opts.seen), used = Number(opts.used) || 0;
  if (!(used > 0) || limit === Infinity) return limit;
  return Math.max(limit - used, Math.min(limit, Math.max(FLOOR_WORDS, wordsOf(sents.slice(0, 2).join(' ')))));
}
// A sentence that reads like a caution. Nothing is kept because of it (15 Dec 2026: a trailing caution is dropped by
// the trim while a closing question survives; how often is not known, so it is counted first, shorten's info.cautions).
const CAUTION = /\b(?:careful|caution|warning|beware|watch out|heads up|one catch|the catch|make sure|don'?t forget|keep in mind|note that|risk|however)\b/i;
// 15 Dec 2026, the same week: a cut for length fell in the middle of a sentence with a full stop put after it (the
// length cap in characters, and the closing question added after it and then cut itself), nothing was written down,
// and the mind believed it had said what was never heard. Now the cut is always after a whole sentence, the last one
// that fits; only a first sentence that is by itself over the limit is cut inside, as before. opts.info, when given,
// is filled with what was done: { from, to (words), cut, upTo (the last sentence said before the gap), asked, cautions (how
// many of the sentences left out read like bad news or a caution) }: mind/replies.js logs it and tells the mind.
function shorten(text, userText, maxChars, opts = {}) {
  text = String(text || '').trim();
  const info = opts.info || {}, sents = sentences(text), limit = budget(sents, userText, opts);
  Object.assign(info, { from: wordsOf(text), to: wordsOf(text), cut: false, upTo: '', cautions: 0 });
  let k = fits(sents, userText, maxChars, opts);
  // (15 Dec 2026, review: fits() always admits the first sentence, so a reply that is ONE sentence, a colon list or a
  // helper's report in lines with no full stop, came back from here whole however long: 120 words said where 30 were
  // allowed. One sentence is whole only when it is within the limit; otherwise it is cut inside, below.)
  if (k === sents.length && (sents.length !== 1 || wordsOf(sents[0]) <= limit)) return text;
  let parts = sents.slice(0, k), inside = false;
  if (k <= 1) {                                   // the first sentence alone: over the words, or over the length cap
    let first = sents[0];
    const w = first.split(/\s+/);
    if (w.length > limit) first = w.slice(0, limit).join(' ').replace(/[,;:]?\s*\S*$/, '') + '.';
    if (maxChars && first.length > maxChars) first = first.slice(0, maxChars).replace(/\s+\S*$/, '') + '.';
    inside = first !== sents[0]; parts = [first]; k = 1;
  }
  const upTo = parts[parts.length - 1];
  // his closing question is what hands the turn back ("Want me to fix it?"): it survives the trim
  // (a short one, after other sentences: a single 80-word question was said twice over, and after a routine request
  // the question was dropped, so he never listened for the answer)
  // (...and whole: when the length cap has no room for it, a sentence before it gives way, never the first)
  // (26 Dec 2026: up to thirty words, where it was fifteen. The questions that ask for a yes before something is
  // done ran 19 to 27 words in a week of replies, and the cut took them: they heard one sentence and no question.)
  const last = sents[sents.length - 1] || '';
  let asked = false;
  if (limit !== Infinity && sents.length > 1 && wordsOf(last) <= ASK_WORDS && /\?["')\]]?$/.test(last)) {
    const room = (l) => !maxChars || l.join(' ').length + 1 + last.length <= maxChars;
    while (parts.length > 1 && !room(parts)) parts.pop();
    if (room(parts)) { parts.push(last); asked = true; }
  }
  const out = parts.join(' '), left = sents.slice(asked ? parts.length - 1 : parts.length, asked ? -1 : undefined);
  Object.assign(info, { to: wordsOf(out), cut: true, upTo: asked && parts.length > 1 ? parts[parts.length - 2] : upTo, inside, asked,
    cautions: left.filter((s) => BAD_NEWS.test(s) || CAUTION.test(s)).length });
  return out;
}

// How many of these sentences, from the first, a spoken reply to this request may hold: the same limits as shorten()
// (a routine request 30 words, anything else 75, beside a page 50, a request for an explanation only the length cap; 40 and 30 when they see the rest, opts.seen;
// less what was already said in this reply, opts.used, see budget), whole sentences only. For speech that starts
// before the answer is finished: it must stop where the finished answer would be cut.
// (15 Dec 2026: this said 40 and 120, the limits of before 1 Dec.)
function fits(sents, userText, maxChars, opts = {}) {
  const limit = budget(sents, userText, opts);
  let n = 0, chars = 0, k = 0;
  for (const s of sents) {
    const w = s.split(/\s+/).length, c = s.length + (k ? 1 : 0);
    if (k && n + w > limit) break;
    if (maxChars && chars + c > maxChars) break;
    n += w; chars += c; k++;
  }
  return k;
}

// ---------------- times and dates, the way people say them ----------------
const ONES = ['twelve', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven'];
const UNITS = ['', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'];
const TENS = { 2: 'twenty', 3: 'thirty', 4: 'forty', 5: 'fifty' };
function minuteWords(m) {
  if (m < 10) return 'oh ' + UNITS[m];
  if (m < 20) return ['ten', 'eleven', 'twelve', 'thirteen', 'fourteen', 'fifteen', 'sixteen', 'seventeen', 'eighteen', 'nineteen'][m - 10];
  const u = m % 10;
  return TENS[Math.floor(m / 10)] + (u ? '-' + UNITS[u] : '');
}
function timeWords(d) {
  const h = d.getHours(), m = d.getMinutes();
  return m === 0 ? `It's ${ONES[h % 12]} o'clock.` : `It's ${ONES[h % 12]} ${minuteWords(m)}.`;
}
function dateWords(d) {
  const day = d.toLocaleDateString('en-GB', { weekday: 'long' }), mon = d.toLocaleDateString('en-GB', { month: 'long' });
  const n = d.getDate(), suf = n % 100 >= 11 && n % 100 <= 13 ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th');
  return `${day}, the ${n}${suf} of ${mon}.`;
}

module.exports = { BAD_NEWS, CAUTION, ASKS_THEM, RUNNING_SAY, AWAKE, ack, pickFresh, stockPhrases, pace, sentences, lineSentences, factHeavy, shorten, fits, wantsAll, wordsOf, timeWords, dateWords };
