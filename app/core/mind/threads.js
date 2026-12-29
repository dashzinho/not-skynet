// Open threads: what is left hanging between them and Assistant is kept, and brought back at a sensible moment.
//   a question of his that got no answer ("Shall I open the folder?", and they talked of something else or left)
//   something he said he would do or find out ("I'll find out when the test goes through, and I'll fix it properly")
//   something they said they would do or tell him ("I'm going to update my recipe app", "tell me when the files are in")
// Seen here without a model, from what is said; the mind closes what is settled and brings one up when it fits
// (mind/threads.py keeps them: five days, three mentions at most).
// (1 Dec 2026: such things were dropped, several in a row, and each had to be asked for again.)
'use strict';
const path = require('path');
const { execFile } = require('child_process');

// Only what is plainly left for later ("I'll find out", "I'll let you know", "I'll tell you what it finds"). Not what
// he is doing as he speaks ("Checking the mail, then I'll fix the entry"), not what depends on them ("if it isn't,
// tell me and I'll look"), not a sentence he is only quoting (a draft message: "I'll tell you when each one is
// delivered"). 1 Dec 2026: three of the first four threads kept were one of these.
const PROMISE = /\bI(?:'ll| will)(?: also| just)? (?:find out|let you know|tell you|look into|keep an eye|come back to|get back to you|follow up|report back|dig into)\b/i;
const NOT_PROMISE = /\bwould you like\b|\bwant me to\b|\bthen I(?:'ll| will)\b|\?\s*$|^(?:checking|looking|let me|now|first|next|reading|opening|searching)\b/i;
const CONDITION = /\b(?:if|unless|when you|once you)\b/i;            // before the promise: it depends on them
const unquoted = (t) => String(t || '').replace(/"[^"]{0,600}"|\u201c[^\u201d]{0,600}\u201d/g, ' ');
const TELL_ME = /\b(?:tell me|let me know|say so|give me a shout) (?:when|once|as soon as) ([^.?!]{5,90})/i;
const THEIRS = /\b(?:i'?ll|i will|i'?m (?:going to|gonna)|i (?:still )?(?:need|have) to|let me) ([^.?!]{6,100})/i;
const LATER = /\b(?:later|tomorrow|tonight|this (?:week|weekend|evening|afternoon)|next week|at some point|when i (?:get|am|have|can|find)|after (?:this|that|work|lunch|dinner)|and (?:then )?(?:tell|let) you(?: know)?|get back to you|think about it)\b/i;
const SMALL_Q = /^(?:anything else|what else|shall i (?:go on|continue)|want (?:me to )?(?:go on|more)|ok(?:ay)?|right|did you say\b.*|say it again.*|can you (?:say|tell me) (?:it|that) again.*|what(?:'s| is) next)\W*$/i;
const sentences = (t) => String(t || '').replace(/\s+/g, ' ').match(/[^.?!]+[.?!]+|[^.?!]+$/g) || [];

// what one turn of his leaves open: [{kind, text}]
function fromSaid(text) {
  const out = [], ss = sentences(unquoted(text)).map((s) => s.trim()).filter(Boolean);
  for (const s of ss) {
    const pm = PROMISE.exec(s);
    if (pm && !NOT_PROMISE.test(s) && !CONDITION.test(s.slice(0, pm.index)) && s.split(/\s+/).length >= 5) out.push({ kind: 'promised', text: s });
    const m = TELL_ME.exec(s);
    if (m && !/\bi(?:'ll| will)\b/i.test(s.slice(0, m.index))) out.push({ kind: 'theirs', text: `tell me when ${m[1].trim()}` });
  }
  const last = ss[ss.length - 1] || '';
  const question = /\?\s*$/.test(last) && last.split(/\s+/).length >= 6 && !SMALL_Q.test(last) ? last : '';
  return { open: out, question };
}
// what a sentence of theirs leaves open
function fromHeard(text) {
  const t = String(text || '').trim();
  if (t.startsWith('[') || t.split(/\s+/).length < 5 || t.split(/\s+/).length > 45 || /\?\s*$/.test(t)) return null;
  const m = THEIRS.exec(t);
  return m && LATER.test(t) ? { kind: 'theirs', text: t.slice(0, 200) } : null;
}

module.exports = function threads(J) {
  const TOOL = path.join(J.P.MIND, 'threads.py');
  // one at a time: each call rewrites the same file, and two at once lose one of the changes
  let chain = Promise.resolve();
  const run = (args, cb) => { chain = chain.then(() => new Promise((res) => execFile(J.P.PY, [TOOL, ...args], { windowsHide: true, timeout: 15000, maxBuffer: 2e6 }, (err, out) => { try { if (cb) cb(err, String(out || '')); } catch {} res(); }))); };
  const add = (kind, text) => { if (J.settings.threads === false) return; run(['add', kind, text], (e, o) => { if (/^Kept/.test(o)) J.log(`thread kept (${kind}): ${text.slice(0, 100)}`); }); };
  let said = [], quiet = false, question = null, qTimer = null, lastRequestAt = 0;
  J.on('request', (req) => { said = []; quiet = !!(req && req.quiet); });
  J.on('said', ({ text }) => { if (text) said.push(String(text)); });
  J.on('turn:end', () => {
    if (quiet || !said.length) { said = []; return; }
    const r = fromSaid(said.join(' ')); said = [];
    for (const o of r.open) add(o.kind, o.text);
    // a question of his: open only if nothing at all comes back for three minutes (any answer, even about something
    // else, and it is the mind's to keep or drop)
    clearTimeout(qTimer); question = null;
    if (r.question) {
      question = r.question;
      qTimer = setTimeout(() => { if (question) add('asked', question); question = null; }, 180e3);
    }
  });
  J.on('heard', (text) => {
    clearTimeout(qTimer); question = null;
    if (J.dictation && J.dictation.on && J.dictation.on()) return;         // (dictated into a document: not said to Assistant)
    const h = fromHeard(text);
    if (h) add(h.kind, h.text);
  });

  // brought back: with the first request after a pause, the mind gets the open ones (three at most, none twice in six
  // hours) and decides whether one fits now
  J.on('request:compose', (req) => {
    if (J.settings.threads === false || req.quiet || String(req.text || '').startsWith('[')) return;
    const gap = Date.now() - lastRequestAt; lastRequestAt = Date.now();
    if (gap < 20 * 60e3) return;
    req.wait.push(new Promise((res) => {
      run(['json'], (err, out) => {
        try {
          const live = JSON.parse(out.trim().split(/\r?\n/).pop()).filter((e) => !(e.raised || []).length || Date.now() / 1000 - e.raised[e.raised.length - 1] > 6 * 3600).slice(0, 3);
          if (live.length) {
            const kinds = { asked: 'you asked', promised: 'you said you would', theirs: 'they said they would' };
            req.prefix.push(`[Open between you (${live.length}): ${live.map((e) => `${kinds[e.kind] || e.kind}: "${e.text.slice(0, 160)}" (id ${e.id})`).join('; ')}. `
              + `Answer what they ask first. Then, only if they are not in the middle of something, bring up ONE of these in a sentence (the one that matters most now); never read the list. `
              + `What is settled, answered or no longer matters: close it with PY ${TOOL} close ID "why".]`);
            for (const e of live) run(['raised', e.id]);
          }
        } catch {}
        res();
      });
    }));
  });
  J.threads = { fromSaid, fromHeard };
};
Object.assign(module.exports, { fromSaid, fromHeard });
