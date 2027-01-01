// Which language a piece of text is in, from its common short words: the same guess as languages.py (the word lists
// are shared in languages.json). "en" when unsure: another language needs at least two of its words, and more of them
// than English ones.
'use strict';
const WORDS = Object.fromEntries(Object.entries(require('./languages.json')).filter(([k]) => !k.startsWith('_')).map(([k, v]) => [k, new Set(v)]));

function guess(text) {
  const ws = (String(text || '').toLowerCase().match(/[a-zà-ÿ']+/g) || []).map((w) => w.replace(/'/g, ''));
  if (!ws.length) return 'en';
  const scores = Object.fromEntries(Object.entries(WORDS).map(([k, set]) => [k, ws.filter((w) => set.has(w)).length]));
  const best = Object.keys(scores).filter((k) => k !== 'en').sort((a, b) => scores[b] - scores[a])[0];
  return best && scores[best] >= 2 && scores[best] > scores.en ? best : 'en';
}

// The language of a request, only when it is beyond doubt, else '' (15 Dec 2026, for the note that asks for the answer
// in it, mind/facts.js: a wrong one is worse than none). guess() is right for a stock line; this asks for more: four
// words or more, two of that language's common words at least and a quarter of all the words, two more of them than
// English ones, and more than of any other language ("la", "de", "que" are in three lists: a tie is nobody's).
// An English request with a French title in it ("play la vie en rose", "can you play je ne sais pas for me") is not
// French: none of the words below, which are English and nothing else in his other languages, may be in it.
const ENGLISH_ONLY = new Set('can could would should will please play open show tell what when where how why who my your you for from about with and the is are does did put turn make give find check'.split(' '));
// (15 Dec 2026, review: "Translate je ne sais pas ce que je veux", "Text Marie je suis en retard de dix minutes",
// "Spell je ne sais quoi", "Message Ana: não te esqueças do pão" were each "beyond doubt" French or Portuguese: an
// English command whose payload is in the other language, and the answer was asked for in it. An
// English command is English whatever follows it: when the first word, after "Assistant" and a filler, is one of the
// verbs below, nothing is said. (The stricter rule, the first word must be one of that language's common words, was
// tried first: "Quel temps fait-il demain" begins with none of them, and the note it should get was lost.)
const LEAD_IN = new Set('assistant hey ok okay oh uh um hm hmm eh ah euh bon ben alors dis olá ola oi hola ei ciao hallo salut bonjour'.split(' '));
const COMMAND = new Set('translate text message spell say write send search read remind add call set play open tell ask email note define google'.split(' '));
function sure(text) {
  const ws = (String(text || '').toLowerCase().match(/[a-zà-ÿ']+/g) || []).map((w) => w.replace(/'/g, '')).filter(Boolean);
  if (ws.length < 4 || ws.some((w) => ENGLISH_ONLY.has(w))) return '';
  // (a phrase begun twice counts once: "Lift me, lift me up" has one French word in it, not two)
  const once = ws.join(' ').replace(/(?<![^ ])(.+?)(?: \1(?![^ ]))+/g, '$1').split(' '), sc = Object.fromEntries(Object.entries(WORDS).map(([k, set]) => [k, once.filter((w) => set.has(w)).length]));
  const [best, next] = Object.keys(sc).filter((k) => k !== 'en').sort((a, b) => sc[b] - sc[a]);
  if (!(best && sc[best] >= 2 && sc[best] * 4 >= once.length && sc[best] >= sc.en + 2 && sc[best] > (next ? sc[next] : 0))) return '';
  const first = ws.find((w) => !LEAD_IN.has(w)) || '';
  return COMMAND.has(first) ? '' : best;
}
// for a stock line: as guess(), but English words settle it ("just tell me when ..., ok? without me asking" was French by "on" and "me"): two of
// them, or one that it begins with. SHARED are words of English and of another language: with nothing else to go by they make a line
// of no other one ("No, as far as I know" was Portuguese by three of them). "O.K." is no "o".
const SHARED = new Set(['for', 'will', 'find', 'a', 'no', 'as', 'do', 'me', 'um', 'die', 'plus', 'pour']);
function ofLine(text) {
  const t = String(text || '').toLowerCase().replace(/\bo\.\s?k\b/g, ' '), ws = t.match(/[a-zà-ÿ']+/g) || [], en = new Set(ws.filter((w) => ENGLISH_ONLY.has(w))), first = ws.find((w) => !LEAD_IN.has(w));
  if (en.size > 1 || (en.has(first) && !SHARED.has(first))) return 'en';
  const other = guess(t);
  return ws.some((w) => !SHARED.has(w) && WORDS[other].has(w.replace(/'/g, ''))) ? other : 'en';
}
const ENGLISH = { fr: 'French', pt: 'Portuguese', es: 'Spanish', de: 'German', it: 'Italian' };
const name = (c) => ENGLISH[c] || '';

// "Portuguese", "português", "pt" ... -> "pt" (profile.json languages are written as he says them)
const NAMES = { en: /^(en|english|inglês|ingles|anglais|inglés)$/i, fr: /^(fr|french|français|francais|francês|francés)$/i,
  pt: /^(pt|portuguese|português|portugues|portugais)$/i, es: /^(es|spanish|español|espanol|espagnol|espanhol)$/i,
  de: /^(de|german|deutsch|allemand|alemão|alemán)$/i, it: /^(it|italian|italiano|italien)$/i };
function code(name) { const n = String(name || '').trim(); return Object.keys(NAMES).find((k) => NAMES[k].test(n)) || null; }

module.exports = { guess, ofLine, sure, name, code, WORDS };
