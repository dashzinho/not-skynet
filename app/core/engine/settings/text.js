// Turning a harness's written answer into something to say. Pure functions, so they can be tested.
'use strict';

// Markdown, links and code out; what is left is plain text to speak
function cleanForSpeech(t) {
  t = String(t || '');
  t = t.replace(/```[\s\S]*?```/g, ' ').replace(/\[([^\]]+)\]\([^)]+\)/g, '$1').replace(/https?:\/\/\S+/g, ' ');
  // An address written without its "https://" (15 Dec 2026, a week of spoken replies: "example.com/path/x1" was
  // read out, its path letter by letter). The site is said, the path and a leading "www." are not; the punctuation
  // that ends the sentence stays. Only a name with a dot and letters after it, directly followed by a slash: a file
  // (notes.txt), a folder (app/core/engine/settings/text.js) and "e.g." are not touched.
  t = t.replace(/\b(?:www\.)?((?:[a-z0-9-]+\.)+[a-z]{2,6})\/[^\s]*?(?=[.,;:!?)\]"']*(?:\s|$))/gi, '$1').replace(/\bwww\.(?=[a-z0-9-]+\.[a-z]{2,6}\b)/gi, '');
  return t.replace(/[`*_~>|#]/g, '').replace(/\s+/g, ' ').trim();
}

const wordSet = (s) => new Set(String(s).toLowerCase().replace(/[^a-z0-9'\s]/g, ' ').split(/\s+/).filter(Boolean));
// Is this sentence (nearly) the same as one already spoken? Word overlap, so small text differences still match.
function sameSentence(a, b) {
  const A = wordSet(a), B = wordSet(b);
  if (!A.size || !B.size) return false;
  let n = 0; for (const w of A) if (B.has(w)) n++;
  return n / Math.max(A.size, B.size) >= 0.8;
}

// What part of a text block is worth saying out loud. Text written before a tool call: only a short narration line
// (its first paragraph). Final answer: all of its prose. Only code, commands and tables stay in the terminal
// (22 Nov 2026: "why did you struggle with WhatsApp?" was answered with a numbered list in paragraphs, and only the
// opening line, "Three things tripped me up", was said; the three things never reached him). A list becomes plain
// sentences.
const PARA_RX = /\r?\n\s*\r?\n/;
const notProse = (p) => p.split(/\r?\n/).every((l) => !l.trim() || /^(?: {4}|\t|\s*\||\s*\$ |\s*>\s*\$|\s*PS [A-Z]:)/.test(l)) ||
  /^\s*`[^`]+`\s*$/.test(p);
// (a row of a table, a rule, a line of links: to be seen and never said, also inside a paragraph of prose)
const SEEN_LINE = /^\s*\||^\s*(?:[-=*_]\s*){3,}$|^\W*Sources?\**:\**\s*(?:\[|https?:)/i;
function asSentences(p) {
  return p.split(/\r?\n/).filter((l) => !SEEN_LINE.test(l)).map((l) => l.replace(/^\s*(?:\d+[.)]|[-*•+])\s+/, '').replace(/^\s*#+\s*/, '').trim()).filter(Boolean)
    .map((l) => (/[.!?:;…]["')\]*_]*$/.test(l) ? l : `${l}.`)).join(' ');
}
function spokenPart(text, final) {
  const t = String(text || '').trim();
  if (!t) return '';
  if (!final) {
    const first = t.split(PARA_RX)[0];
    return first.length > 260 ? '' : first;
  }
  return t.replace(/```[\s\S]*?(?:```|$)/g, '\n\n').split(PARA_RX).filter((p) => p.trim() && !notProse(p))
    .map(asSentences).filter(Boolean).join(' ').trim();
}

// The natural voice's sounds (Chatterbox Turbo's own tags, 22 Nov 2026): "[chuckle] That's the third time today." is
// a real chuckle, not words. Only the English natural voice has them: every other voice, the ear, the screen and the
// log get the line without them.
const TAGS = ['laugh', 'chuckle', 'sigh', 'groan', 'gasp', 'happy', 'surprised', 'sarcastic', 'clear throat', 'whispering'];
const TAG_RX = new RegExp(`\\s*\\[(?:${TAGS.join('|')})\\]\\s*`, 'gi');
// A sound he made up (17 Dec 2026, a morning's record: four of his twelve sounds were "[thinking]", which the voice
// does not have, so it was read as text). Lowercase words in brackets where a sound goes, at the start of a
// sentence, that are not one of the voice's own: taken out for every voice and the screen. Brackets inside a
// sentence ("see [the note]") are not touched.
const MADE_UP_RX = new RegExp(`(^|[.!?…]\\s+)\\[(?!(?:${TAGS.join('|')})\\])[a-z][a-z ]{2,22}\\]\\s*`, 'g');
const noMadeUp = (t) => String(t || '').replace(MADE_UP_RX, '$1');
const noTags = (t) => noMadeUp(t).replace(TAG_RX, ' ').replace(/\s+/g, ' ').trim();
const hasTags = (t) => { TAG_RX.lastIndex = 0; const r = TAG_RX.test(String(t || '')); TAG_RX.lastIndex = 0; return r; };

// How many (17 Dec 2026, his word, twice the same day: first "often enough, never overdone", then "at least one in every
// reply"; and after that morning's record, "not enough": one at the head of a four-sentence reply was all there was).
// His instructions say every reply carries one and a longer one about every second sentence; this holds only the
// ceiling, whatever he writes: four a reply (the first four). pass(text) gives the text with the sounds beyond that,
// and any he made up, taken out; next() ends the reply.
function soundRhythm() {
  let used = 0;
  return {
    pass(t) {
      return noMadeUp(t).replace(TAG_RX, (m) => (used++ < 4 ? m : ' ')).replace(/\s+/g, ' ').trim();
    },
    next() { used = 0; },
  };
}

// What he asks them to say in this line: "Say next when it's boiling." -> next, boiling (ears/openconv.py takes just these without his name).
// Not what he will say himself ("I'll shout when it's done.")
const SAY = /(?:^|[.!?,;:]\s*|\b(?:then|and|just)\s+)(?:say|shout) ["'\u201c]?(next|done|ready)\b(?!\s+(?:week|month|year|time|to)\b)/gi;
const WHEN = /(?:^|[.!?,;:]\s*|\b(?:then|and|just)\s+)(?:say|tell me|shout|let me know)\b[^.!?]*?\b(?:when|once) (?:it|they|you|that)(?:['\u2019](?:s|re)| is| are) (?:all )?([a-z]{3,})\s*(?=$|[.!?,;])/i;
const awaits = (t) => [...new Set([...String(t || '').matchAll(SAY)].map((m) => m[1]).concat((WHEN.exec(String(t || '')) || [])[1] || []).map((w) => w.toLowerCase()))];

module.exports = { awaits, cleanForSpeech, sameSentence, spokenPart, noTags, hasTags, soundRhythm, TAGS };
