// Hearing him right: known mishearings fixed before anything reads a request, his own voice taken back out of a
// recording (echo), and new words learnt from his corrections ("I said Galaxus").
'use strict';
const fs = require('fs');
const P = require('../../core/engine/settings/paths');

// ---------------- mishearings: config/mishearings.md (+ mishearings.json) ----------------
const MEM_FILE = P.data('mishearings.md');
const EXTRA_FILE = P.data('mishearings.json');   // optional { "heard phrase": "meant phrase" }
let misCache = { sig: '', list: [] };
function loadMis() {
  const sig = [MEM_FILE, EXTRA_FILE].map((f) => { try { return fs.statSync(f).mtimeMs; } catch { return 0; } }).join('|');
  if (sig === misCache.sig) return misCache.list;
  const list = [];
  try {
    for (const line of fs.readFileSync(MEM_FILE, 'utf8').split('\n')) {
      if (!/^\s*-\s*"/.test(line)) continue;
      const heard = [...line.matchAll(/"([^"]{3,40})"/g)].map((m) => m[1]);
      const mean = /\bmeans?\s+([A-Za-z0-9][A-Za-z0-9 ]*?)(?=[.,;(]|\s+No\b|\s+-|$)/.exec(line);
      if (mean) for (const h of heard) list.push([h, mean[1].trim()]);
    }
  } catch {}
  try { for (const [h, m] of Object.entries(JSON.parse(fs.readFileSync(EXTRA_FILE, 'utf8')))) list.push([h, m]); } catch {}
  list.sort((a, b) => b[0].length - a[0].length);
  misCache = { sig, list };
  return list;
}
function fixMishearings(text) {
  let out = text;
  for (const [h, m] of loadMis()) {
    const re = new RegExp('\\b' + h.replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/\s+/g, '\\s+') + '\\b', 'gi');
    out = out.replace(re, m);
  }
  return out;
}

// ---------------- his own voice in the microphone ----------------
// Assistant's voice can leak into a recording (mostly when it listens for a follow-up right after he spoke). An echo
// repeats his sentences in order; a real request often reuses his words ("Chrome should be open now" after "please
// open Chrome") but not runs of them. So a sentence counts as echo when most of its word triples (pairs for short
// ones) appear in that order in something he said. After a wake word ("Hey Assistant") it must be nearly verbatim.
const echoWords = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9'\s]/g, ' ').split(/\s+/).filter(Boolean);
function grams(w, n) { const out = []; for (let i = 0; i + n <= w.length; i++) out.push(w.slice(i, i + n).join(' ')); return out; }
function echoScore(sentence, saidTexts) {
  const w = echoWords(sentence);
  if (w.length < 4) return 0;
  const n = w.length >= 6 ? 3 : 2;
  const have = new Set(); for (const t of saidTexts) for (const g of grams(echoWords(t), n)) have.add(g);
  const mine = grams(w, n);
  return mine.length ? mine.filter((g) => have.has(g)).length / mine.length : 0;
}
// The request with his own sentences taken out. trigger: 'wake' | 'followup' | 'barge' | undefined (typed)
// voice: how much the recording sounds like him (the listener's voiceprint score). His own voice coming back through
// the mic scores about 0.4 to 0.56; when he answers in Assistant's words ("want me to remove it?" "Yes, remove it")
// he scores 0.75 and more, so a clear match is never stripped and a likely one only when nearly verbatim.
// lead: how many seconds the microphone was quiet before these words, with Assistant silent since (ears/listener.py,
// passed on by ears/ear.js). His voice does not come back after a silence, so such words are never his echo, however
// much they resemble what he said (25 Dec 2026: "...needs a yes: go ahead?", and 13 s later "Uh yes, go ahead" was
// taken out and the question lapsed). Not known, or shorter: judged by the words, as before.
// after: how many seconds after his last word theirs ended. The last words of a recording that ended later than it takes
// to say them, and a second more, were said after him (26 Dec 2026: he said 'I heard "yes, you can stop it"', and with a
// match on in the room, so that there was no quiet to count, the same yes was taken out three times).
const VOICE_SURE = 0.68, VOICE_LIKELY = 0.6, QUIET_LEAD = 2;
function stripEcho(text, saidTexts, trigger, voice, lead, after) {
  if (!saidTexts.length || !trigger) return String(text);
  if (lead >= QUIET_LEAD) return String(text);
  if (voice >= VOICE_SURE) return String(text);
  const bar = trigger === 'wake' || trigger === 'key' || voice >= VOICE_LIKELY ? 0.9 : 0.6;
  const parts = String(text).split(/(?<=[.!?])\s+/);
  const later = (i) => trigger !== 'barge' && after >= 1 + 0.25 * echoWords(parts.slice(i).join(' ')).length;
  return parts.filter((p, i) => later(i) || echoScore(p, saidTexts) < bar).join(' ').trim();
}

// ---------------- learning his vocabulary from corrections ----------------
// "I said Galaxus, not galaxies" / "No, I meant Benfica": the word he corrects to was misheard in his last request.
// Returns { words: [new words for the speech model], pairs: [[heard, meant]] } (pairs go to the nightly review).
const COMMON = new Set(('that this with what when where which there their they them then than have from your about would could should ' +
  'just like said meant asked want know think going some more time make sure please assistant really thing things right okay yeah ' +
  'again sorry wrong which also only tell show open play stop wait not what').split(' '));
function bigrams(w) { const s = new Set(); for (let i = 0; i < w.length - 1; i++) s.add(w.slice(i, i + 2)); return s; }
function alike(a, b) {
  a = a.toLowerCase(); b = b.toLowerCase();
  if (a === b) return false;
  const A = bigrams(a), B = bigrams(b); let n = 0; for (const x of A) if (B.has(x)) n++;
  return (a[0] === b[0] && n / Math.max(A.size, B.size) >= 0.3) || n / Math.max(A.size, B.size) >= 0.5;
}
function learnWords(text, prevText) {
  const m = /\b(?:i said|i meant|i asked (?:for|about)|it'?s called|it'?s spelled|the name is)\s+["“']?([^.,!?;"”]{2,60})/i.exec(String(text || ''));
  if (!m || !prevText) return { words: [], pairs: [] };
  const prevWords = String(prevText).match(/[A-Za-zÀ-ÿ'’-]{3,}/g) || [];
  const prevSet = new Set(prevWords.map((w) => w.toLowerCase()));
  const out = { words: [], pairs: [] };
  const named = /^(?:it|the)/i.test(m[0]);       // ("I said everything": a name only when it is written as one, or they say that it is one)
  for (const w of m[1].match(/[A-Za-zÀ-ÿ'’-]{4,}/g) || []) {
    const lw = w.toLowerCase();
    if (COMMON.has(lw) || prevSet.has(lw) || (w === lw && !named)) continue;              // already heard right, or an everyday word
    const heard = prevWords.find((p) => alike(p, w));
    if (!heard) continue;                                            // nothing in his last request sounds like it
    out.words.push(/^[a-z]/.test(w) && /[A-Z]/.test(m[1]) ? w : w.charAt(0).toUpperCase() + w.slice(1));
    out.pairs.push([heard, w]);
  }
  return out;
}

module.exports = { fixMishearings, stripEcho, learnWords };
