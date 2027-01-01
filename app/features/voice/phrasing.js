// How Assistant says things: varied acknowledgements (never the same stock line twice in a row), pacing, spoken times
// and dates, and the spoken answer kept within a length that fits what he asked.
'use strict';
const { asKnown } = require('../../core/engine/settings/paths');      // (their name for the assistant, as the patterns here have it)
const { noTags } = require('../../core/engine/settings/text');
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
};
// called from a rest, as soon as he can be used (27 Dec 2026); voice: the same while his natural voice is on its way and
// the lighter one speaks ("are you awake?" was answered with only "I'm loading my voice, nearly there")
const AWAKE = { now: "I'm awake.", voice: "I'm awake. My usual voice is still loading." };
// called by name and nothing more: short, for they speak next. who: their name; title: how they like to be addressed
const greetings = (who = '', title = '') => { const a = who ? ` ${who}` : '', b = title || who; return [`Hi${a}, need anything?`, `Yes${b ? `, ${b}` : ''}?`, `Hey${a}, what's up?`, `I'm here${b ? `, ${b}` : ''}.`, `Hi${b ? ` ${b}` : ''}, what do you need?`]; };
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
// Did they ask something, or for something to be done? (mind/requests.js: a "wait" in front of that is none)
const WANTS = /\?|\b(?:can|could|would|will) you\b|(?:^|[.!,;]\s*|\b(?:and|so|then|ok|okay|please)\s+)(?:(?:what|where|who|which|why|how|when)(?:['\u2019]s|\s+(?:is|are|was|were|do|does|did|can|could|should|will|would|has|have|much|many|long|far))|(?:is|are|was|were|do|does|did|has|have|had|should|shall|can|could|will|would) (?:i|you|he|she|it|we|they|the|my|our|your|this|that|these|there|any(?:one|thing|body)?|some(?:one|thing|body)?)\b|(?:tell|give|show|read|find|get|help|remind) me\b|(?:i(?:['\u2019]d| would) like|i (?:want|need)) (?:to (?:know|see|hear)|you)\b)/i;
const wantsIt = (t) => { t = asKnown(String(t || '').trim()); return WANTS.test(t) || t.split(/(?<=[.!?,;])\s+/).some((c) => ROUTINE.test(c) || TASK_VERB.test(c.replace(/^\W*(?:(?:ok|okay|and|also|so|then|please|hey)\W+)*/i, ''))); };
// ...or did they tell him something? A line about his tool is not said then: "Searching the web." was his first word to somebody who had told him of
// a loss. Known by its shape, a person or a thing and what they did, so that an order in any words has its line at once
const TELLS = /^\W*(?:(?:oh|so|and|but|well|ok|okay|yes|yeah|no|hey|you know|god|sorry)\W+)*(?:i(?!(?:['\u2019]d| would) like\b| (?:want|need)\b)|we|he|she|they|it|my|our|his|her|their|(?:[\w'\u2019-]+ ){1,2}(?:is|was|were|are|has|had|died|left|lost|got|went|came|said|told|fell|broke|knows|(?!\w*eed\b)\w{2,}ed))\b/i;
const tellsHim = (t) => !wantsIt(t) && TELLS.test(asKnown(String(t || '').trim()));
// tool: { name } of the tool running right now, if known
function ack(cat, userText, tool) {
  const lang = LANG.ofLine(userText || '');
  const local = lang !== 'en' && PHRASES[lang];
  if (cat === 'working' && (QUESTION.test(asKnown(userText || '')) || (local && /\?\s*$/.test(userText || '')))) cat = 'checking';
  // (20 Dec 2026: the line said while he gets going says what he is doing, when a tool is at work: screen/status.js)
  if ((cat === 'working' || cat === 'checking') && !local && tool && tool.name) { const l = status.startLine(tool.name, tool.input); if (l) return l; }
  if (local && local[cat]) {               // asked in French, Portuguese...: answered in it (English for the rest)
    const p = cat === 'slow' && FRUSTRATED.test(userText || '') && local.slowSorry ? local.slowSorry : local[cat];
    return pickFresh(p);
  }
  // ("hang on, someone's at the door" is no work to be "on")
  if (cat === 'working' && /^\W*(?:(?:oh|sorry|okay|ok)\W+)?(?:hang on|hold on|wait|(?:just )?(?:one|a|give me a) (?:sec|second|moment|minute|min)\b|(?:i'?ll )?be right back|brb|back in a|(?:someone|somebody|there)(?:'?s| is) (?:someone |somebody )?at the door|(?:my|the) (?:phone|doorbell)(?:'?s| is) ringing)/i.test(userText || '')) cat = 'aside';
  let pool = ACKS[cat] || ACKS.done;
  if (cat === 'slow') {
    if (FRUSTRATED.test(userText || '')) pool = ACKS.slowSorry;
    else if (tool && tool.name) pool = status.slowLines(tool.name, tool.input) || pool;
  }
  return pickFresh(pool);
}
// Everything above, for warming the voice cache at startup so stock lines play instantly
// (English, and the person's own languages: langs = ["pt", "fr"])
function stockPhrases(langs = [], who = '', title = '') {
  const all = new Set(greetings(who, title));
  for (const k in ACKS) ACKS[k].forEach((x) => all.add(x));
  for (const l of langs) if (l !== 'en' && PHRASES[l]) for (const k in PHRASES[l]) PHRASES[l][k].forEach((x) => all.add(x));
  status.allSlowLines().forEach((x) => all.add(x));
  status.allStartLines().forEach((x) => all.add(x));
  RUNNING_LINES.forEach((x) => all.add(x));                  // engine/run/running.js: what he is waiting on
  // (a line with a blank to fill, "{what}", is never said as it stands: not made ready, 15 Dec 2026)
  return [...all].filter((x) => !/\{\w+\}/.test(x));
}

// A sentence of the working session that only says what a line of the wait has just said ("Let me check the calendar."):
// a second after it, it is the same thing twice. Only that shape, short and with no figure in it, is ever left out.
const BRIDGE_RX = /^(?:(?:ok(?:ay)?|sure|right|alright|all right|got it|of course|certainly|one (?:sec(?:ond)?|moment)|on it)[,.!]?\s*)*(?:(?:let me|i'?ll|i will|i'?m going to)\s+(?:just\s+|quickly\s+|now\s+)?(?:check|look|see|pull|open|search|get|find|fetch|read|have a look|take a look|go through|dig)|(?:i'?m\s+)?(?:checking|looking|pulling|opening|searching|getting|fetching|reading|having a look|taking a look|going through)|on it\b|one (?:sec(?:ond)?|moment)\b|give me a (?:sec(?:ond)?|moment)\b)/i;
const shortPlain = (t) => !!t && t.length <= 110 && t.split(/\s+/).length <= 14 && !/\d/.test(t) && !/[?]/.test(t);
// (before it is known to be narration: "I'll look at it every morning" may be the answer)
const bridgeShaped = (s) => { const t = noTags(s); return shortPlain(t) && BRIDGE_RX.test(t) && !/\bi(?:'?ll| will)\b/i.test(t); };
// ...and, where the sentence is known to be narration (written before a tool, not an answer: core/mind/replies.js), any
// short one that says what is being done "now": "Putting the list up now.", "Sorting them now, I'll say when it is
// done." Never in an answer: "Playing it now." there is the result.
const NOW_RX = /^(?:(?:ok(?:ay)?|sure|right|alright|all right|got it|on it)[,.!]?\s*)*(?:(?:i'?m|i am)\s+)?(?!(?:no|any|some|every)thing\b|being\b|during\b)[a-z]+ing\b[^.!?]*\bnow\b/i;
const announces = (s) => { const t = noTags(s); return shortPlain(t) && (BRIDGE_RX.test(t) || NOW_RX.test(t)); };

// ---------------- pacing + enforced short answers ----------------
const BAD_NEWS = /\b(could not|couldn'?t|can'?t|cannot|failed|fail|error|sorry|unfortunately|unable|did not work|didn'?t work|problem|went wrong|bad news)\b/i;
function pace(text) {
  const words = String(text).trim().split(/\s+/).length;
  if (BAD_NEWS.test(text)) return 0.9;           // softer and slower for bad news
  if (/!/.test(text) && words < 25) return 1.05;  // a touch brighter for good news
  if (words <= 5) return 1.04;                    // brisk for routine confirmations
  return 1;
}
const WANTS_LONG = /\b(explain|tell me (?:an? (?:(?!(?:summary|gist|link|bit|news|of|about|to|from)\b)[\w-]+ ){0,4}(?:story|tale|fable|poem)|more|about)|walk me through|think out loud|in detail|go on|elaborate|describe|read (?:it|that|this) (?:out|to me)|story)\b/i;
// Where the whole answer stands on a screen they can see with all its details, the voice has less to do: 40 words, 30 beside a page of
// its own, and only these words lift it. What they could not see is said as before.
const WANTS_ALL = /\b(?:in full|in detail|read (?:it|that|this|them) (?:out|to me)|walk me through|think out loud|(?:tell|read) me (?:a|an|the|another|one) (?:(?!(?:summary|gist|link|bit|news|of|about|to|from)\b)[\w-]+ ){0,4}(?:story|tale|fable|poem)|(?:the|a|your) (?:long|longer|full|whole|detailed|complete) (?:version|story|answer)|in depth|start to finish|(?:tell|read|give) me (?:all of (?:it|that|them)|everything|(?:the|your) (?:full|whole) (?:thing|list))|(?:explain|describe) (?:everything|.{1,40} properly)|you (?:skipped|left out|missed) (?:something|some|a part|part|half|the rest))\b/i;
// (a step at a time is the opposite of all of it)
const A_STEP = /\b(?:step by step|(?:one|a) (?:step|thing) at a time)\b/i;
// "Go on." is that by itself, or with how ("go on, but shorter": he makes it shorter, and that is said to its end): "go on
// Saturday", "let it keep going" are about something else, and so is a question after it ("go on, what's the forecast?")
const GO_ON = /^\W*(?:(?:ok|okay|yes|yeah|no|oh|and|so|please)\W+)*(?:go on|keep going|carry on|continue|all of it)(?=\s*[^\s\w]|\s*$|\s+(?:then|please|now|but|and|with (?:it|that))\b)(?!.*\w\W*\?\W*$)/i;
// His mind says when they cannot see the screen, in whatever words ([no screen], mind/situation.js). These two plain ones are the app's own: the
// first is for a mark that is forgotten, since the answer to these very words is cut by it; the second because no mark tells that they are back at it
const NO_SCREEN = /\b(?:can(?:['\u2019]?t|not) see|i(?:['\u2019]?m| am)(?: still)? not (?:at|in front of)) (?:the|my|your) (?:screen|desk|pc|computer)\b/i;
const AT_SCREEN = /\bi(?:['\u2019]?m| am) (?:back )?(?:at|in front of) (?:the|my) (?:screen|desk|pc|computer)\b|(?<!\b(?:don['\u2019]?t|not|never|need to|without) )show me\b/i;
const wantsAll = (t) => { t = String(t || ''); return (WANTS_ALL.test(t) || GO_ON.test(t)) && !A_STEP.test(t); };
const noScreen = (t) => NO_SCREEN.test(String(t || '')), atScreen = (t) => AT_SCREEN.test(String(t || ''));
const SEEN_WORDS = 40, SEEN_PAGE_WORDS = 30;
// A routine command gets a short spoken result; questions and conversation get a real answer
const ROUTINE = /^\W*(?:(?:hey |ok |okay )?assistant[, ]*)?(?:please |can you |could you )?(?:open|close|play|pause|resume|stop|skip|mute|unmute|set|turn|start|launch|remind|show|hide|put|add|remove|delete|send|save|move|snap|minimi[sz]e|maximi[sz]e)\b/i;
// The spoken answer within a word limit that depends on what he asked (only whole sentences; the most important come first)
// Sentences, keeping every word: a full stop inside a word (Zalando.fr, notes.txt, e.g.) does not end a sentence
// (the point in "Susan B. Anthony", "E. C. Vale" or "Dr. Lamp" ends nothing)
function sentences(text) { return String(text || '').split(/(?<=[.!?]["'\u201d\u2019)\]]?)(?<!\b[A-Z]\.(?=\s+[A-Z]\.\s))(?<!\b(?:Dr|Mr|Mrs|Ms|Prof|St|Jr|(?:^|[A-Z]\p{Ll}+ |[A-Z]\. ?|\bby )[A-Z])\.(?=\s+\p{Lu}))\s+/u).map((s) => s.trim()).filter(Boolean); }
// With a page on screen the figures are there to see, so the voice gives the headline: 60 words, not 120 (30 Nov
// 2026: a median of 73 words per answer beside a chart; "can you repeat that, I wasn't following").
// He talked too much, and said things twice: answers of 90 to 120 words, each with a caution and an offer added, and a helper's report read out in full
// between two of them. So: 75 words for a real question (not 120), 50 beside a page, 30 for a routine action, and 30
// for anything he says that was not asked for just now (a helper's report, something he noticed).
const PAGE_WORDS = 50;
// (whole: the mind has marked this answer as one they want all of, [whole], mind/replies.js. It knows better than these words do,
// also in a report that came back by itself: no other limit stands over it)
const limitFor = (userText, page, unasked, seen, whole) => (whole ? Infinity : unasked ? (unasked === true ? 30 : unasked) : wantsAll(userText) || (!seen && WANTS_LONG.test(userText || '')) ? Infinity : ROUTINE.test(asKnown(userText || '')) ? 30 : seen ? (page ? SEEN_PAGE_WORDS : SEEN_WORDS) : page ? PAGE_WORDS : 75);
const wordsOf = (s) => String(s || '').trim().split(/\s+/).filter(Boolean).length;
// Talk with nothing in it for the eyes (features/screen/answerpage.js, allTalk) is said to its end up to half a minute, when it is
// one paragraph, or they asked for an account (the cut took the end of a story), or what stands below holds a caution. Otherwise
// what stands below the first paragraph is detail for the screen. Not of a routine request or beside a page.
// Nor is it detail when it is the thing they asked about: they name a day or a stretch of days, however they ask, and what stands below
// names a day or an hour that was not said yet (the dentist stood in the second paragraph, and was left out; the hours of the weather are detail), or what they should do (the advice came after the sympathy).
const OF_DAYS = /^(?!.*\b(?:weather|forecast|rain)\b).*\b(?:today|tonight|tomorrow|week(?:end)?|month|morning|afternoon|evening|(?:mon|tues|wednes|thurs|fri|satur|sun)day|calendar|diary|schedule|appointments?|plans?)\b/i;
// Was it said already? A second paragraph "Sat 2 Jan, 20:15, choir" is the first one's "the choir is tomorrow at quarter past eight": the same hour, of
// the same thing. An hour alone proves nothing (the choir may be at nine too), nor does a day: what is not plainly the same is said
const A_TIME = /\b(?:today|tonight|tomorrow|(?:mon|tues|wednes|thurs|fri|satur|sun)day|(?:at|from|until|by) (?:\d|(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon|half|quarter)\b)|\d{1,2}[:.]\d\d|\d{1,2} ?[ap]m\b)/i;
const CLOCK = '(\\d{1,2}|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon)\\b', MINUTE = { five: 5, ten: 10, quarter: 15, fifteen: 15, twenty: 20, thirty: 30, half: 30, forty: 40, 'forty-five': 45, fifty: 50 };
const TIME_RX = new RegExp(`\\b(?:(\\d{1,2})[:.](\\d\\d)\\b|([\\w-]+) (past|to) ${CLOCK}|(?:at|from|until|by) ${CLOCK}(?![:.]\\d| (?:past|to) )(?:[ -](five|ten|fifteen|twenty|thirty|forty|fifty)\\b)?)`, 'gi');
// (in minutes, mod twelve hours)
function hoursIn(text) {
  const hour = (w) => (/^\d/.test(w) ? +w : ONES.indexOf(w.toLowerCase().replace('noon', 'twelve'))) % 12, min = (w) => MINUTE[w.toLowerCase()] || ONES.indexOf(w.toLowerCase()) || 12;
  return [...text.matchAll(TIME_RX)].map((m) => (m[1] ? (m[1] % 12) * 60 + +m[2] : m[4] ? hour(m[5]) * 60 + (/past/i.test(m[4]) ? 1 : -1) * min(m[3]) : hour(m[6]) * 60 + (m[7] ? min(m[7]) : 0)));
}
const NO_THING = /^(?:today|tonight|tomorrow|morning|afternoon|evening|night|noon|\w+day|past|quarter|half|four|five|seven|eight|nine|eleven|twelve|have|also|then|there|that|this|with|from|until|your|will|comes?|starts?|goes|about)$/;
const thingsIn = (s) => (s.toLowerCase().match(/\p{L}{4,}/gu) || []).filter((w) => !NO_THING.test(w)).map((w) => w.replace(/s$/, ''));
// (two minutes either way are the same hour: he rounds them aloud)
function tellsWhen(below, above) {
  const had = sentences(above).map((s) => ({ at: hoursIn(s), of: thingsIn(s) })), same = (a, b) => Math.abs(((a - b + 1080) % 720) - 360) <= 2;
  const told = (s) => { const at = hoursIn(s), of = thingsIn(s); return at.length > 0 && at.every((m) => had.some((h) => h.at.some((x) => same(x, m)) && h.of.some((w) => of.includes(w)))); };
  return sentences(below).some((s) => A_TIME.test(s) && !told(s));
}
const ADVICE = /\bwhat (?:do|should|would|can) (?:i|we|you) (?:do|say|think)\b/i;
const theThing = (below, q, above) => (OF_DAYS.test(q) && tellsWhen(below, above)) || ADVICE.test(q);
const WHOLE_WORDS = 75;
const saidWhole = (words, below, userText, opts = {}) => words <= WHOLE_WORDS && limitFor(userText, opts.page, opts.unasked, opts.seen) === SEEN_WORDS
  && (!below || WANTS_LONG.test(userText || '') || theThing(below, String(userText || ''), opts.above || '') || BAD_NEWS.test(below) || CAUTION.test(below));
// The name of a piece of work as it is said: "the flat search", "your server check", and no "the" before somebody's ("Clara's
// present") or before what is being done ("planning the trip": that, and not "the trip", tells it from "pricing the trip").
// ("the Eiffel Tower story" keeps its capital)
const TASK_VERB = /^(?:please |go and |to )?(?:build|make|create|write|check|run|do|generate|prepare|fetch|get|find|search for|search|look up|look into|research|update|compile|draft|put together|work out|gather|collect|pull|produce|rerun|redo)(?:ing)? (?:up |out |together )?/i;
const DOING = /^[a-z]+ing (?:[a-z]+ )?(?:the|an?|my|your|his|her|our|their|some) /i;
const lowered = (s) => String(s || '').replace(/^([A-Z])(?=[a-z]|\b)(?![a-z]+ [A-Z][a-z])/, (c) => c.toLowerCase());
const bareName = (s) => String(s || '').replace(/\s+/g, ' ').trim().replace(TASK_VERB, '').replace(/^(?:the|an?|some) /i, '');
function theName(name) {
  const n = bareName(name).replace(/:\s.*$/, '');
  return DOING.test(n) ? lowered(n) : /^(?:your|my)\s/i.test(n) ? n.replace(/^\w+/, 'your') : /^\p{Lu}[\p{L}-]*(?: \p{Lu}[\p{L}-]*)?['\u2019]s?\s/u.test(n) ? n : `the ${lowered(n)}`;
}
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
  const limit = limitFor(userText, opts.page, opts.unasked, opts.seen, opts.whole), used = Number(opts.used) || 0;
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
// (a reply that is whole with a few words more is said whole: of two sentences with 31 words, one over the limit, half the
// answer was lost. OVER_SEEN: beside the screen only his first paragraph is left to say, and half of that is no answer)
const OVER = 5, OVER_SEEN = 20;
const over = (opts) => (opts.seen && !opts.unasked ? OVER_SEEN : OVER);
function shorten(text, userText, maxChars, opts = {}) {
  text = String(text || '').trim();
  const info = opts.info || {}, sents = sentences(text), limit = budget(sents, userText, opts);
  Object.assign(info, { from: wordsOf(text), to: wordsOf(text), cut: false, upTo: '', cautions: 0 });
  let k = fits(sents, userText, maxChars, opts);
  // (15 Dec 2026, review: fits() always admits the first sentence, so a reply that is ONE sentence, a colon list or a
  // helper's report in lines with no full stop, came back from here whole however long: 120 words said where 30 were
  // allowed. One sentence is whole only when it is within the limit; otherwise it is cut inside, below.)
  if (k === sents.length && (sents.length !== 1 || wordsOf(sents[0]) <= limit + over(opts))) return text;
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
  // (over: not while it is still being written, for how long it gets is not known then)
  const all = opts.growing ? Infinity : wordsOf(sents.join(' ')), most = budget(sents, userText, opts), limit = all <= most + over(opts) ? all : most;
  let n = 0, chars = 0, k = 0;
  for (const s of sents) {
    const w = s.split(/\s+/).length, c = s.length + (k ? 1 : 0);
    if (k && n + w > limit) break;
    if (maxChars && chars + c > (most === Infinity && (opts.whole || wantsAll(userText)) ? 3 : 1) * maxChars) break;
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

// (something else asked for, or less of it: a tale they cut in on is not read out in full for it)
const wantsOther = (t) => ROUTINE.test(String(t || '')) || /\b(?:tell|give|read|look|find|check|call|write|make|say)\b(?! (?:me |us )?(?:a|one) (?:sec|second|moment|minute)\b)|\b(?:short|shorter|brief|briefly|quick|quickly|summary|sentence|enough)\b/i.test(String(t || ''));

// Only a reaction to what he told them, or "what else?": the talk is still his. Anything else takes the word from him
// (the catch-up goes by it, features/presence/catchup.js, and how much of an answer is said, core/mind/replies.js).
const BACK = /^\W*(?:yes|yeah|yep|yup|no|nope|ok|okay|sure|right|thanks|thank you|cool|nice|great|good|perfect|oh|ah|next|go on|go ahead|done|not now|later|cancel it|keep it|leave it|do it|i did|i have|it was|that was|sim|oui|ja|não|non|nein)\b/i;
const NEXT = /\b(?:(?:what|anything|something) else|go on|carry on|keep going|next)\W*$/i;
const reacts = (t) => NEXT.test(t) || (wordsOf(t) <= 6 && BACK.test(t) && !/\?|\b(?:in full|in detail|read|show|open|play|find|compare)\b/i.test(t));

module.exports = { wantsOther, wantsIt, tellsHim, reacts, bridgeShaped, announces, BAD_NEWS, CAUTION, ASKS_THEM, RUNNING_SAY, AWAKE, greetings, ack, pickFresh, stockPhrases, pace, sentences, lineSentences, shorten, fits, saidWhole, WHOLE_WORDS, theName, bareName, wantsAll, noScreen, atScreen, wordsOf, timeWords, dateWords };
