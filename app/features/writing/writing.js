// Writing with him: the same conversation as the spoken one, on his screen, with a line to type in (page.js is its window).
// 29 Dec 2026, theirs: "I was using him with voice, but now I can't make noise, I want to keep talking but I have to type", and
// "he doesn't understand something I am saying and I need to type it, because it is some weird acronym". So what was said stands
// there too, typing alone never silences him, and there is one light for that: Quiet, which is his mute, the same one as ever.
//   from the window  { t:'talkopen', on }    it is open, or shut: it is sent what was said so far, and what comes
//                    { t:'talkquiet', on }   he answers in writing only
//                    { t:'typed', text }     words for him: features/socket.js, as from any other way in (never a yes)
//   to it            { t:'talk', lines: [{ who:'you'|'him', text, at }], all, quiet, fixed, busy }
// A word they typed in capitals, a moment after he was spoken to, is one he may not have understood: his ears know it from then on.
'use strict';
const MOST = 40, SPOKEN = 3 * 60e3;
// NATO, eSIM, GPT-5: two capitals or more, or a capital and one or two figures; never a code, a time, or a word that is only loud
const ODD = /^(?=.{2,20}$)(?:(?=(?:.*[A-Z]){2})|(?=.*[A-Z])(?=.*\d))(?!(?:.*\d){3})[A-Za-z0-9]+(?:[-&][A-Za-z0-9]+)*$/;
const LOUD = /^(?:NO|NOT|NOW|YES|OK|OKAY|STOP|WAIT|DO|DONT|NEVER|ALL|AND|OR|BUT|THE|THIS|THAT|IT|IS|YOU|ME|MY|WHY|WHAT|WHO|HOW|VERY|ONLY|PLEASE|HELP|\d+(?:AM|PM)|AM|PM)$/;
const SECRET = /\b(?:pass ?(?:word|code|phrase)s?|pins?|codes?|keys?|tokens?|secrets?|log ?ins?|2fa|iban)\b/i;
const oddWords = (text) => {
  const words = String(text || '').split(/\s+/).map((w) => w.replace(/^[^A-Za-z0-9]+|[^A-Za-z0-9]+$/g, '')).filter(Boolean);
  if (SECRET.test(text) || words.length > 2 && words.every((w) => w === w.toUpperCase())) return [];          // (a sentence all in capitals is only loud)
  return [...new Set(words.filter((w) => ODD.test(w) && !LOUD.test(w) && !(/\d.*[a-z]/.test(w) && /[A-Z].*[A-Z]/.test(w))))].slice(0, 5);
};

module.exports = function writing(J) {
  let open = false, spokenAt = 0;
  const line = (c) => ({ who: c.role === 'user' ? 'you' : 'him', text: c.full || c.text, at: c.t });
  const theirs = (c) => c.text && !(c.role === 'user' && c.text.startsWith('['));        // (his own notes to himself are no part of it)
  const fixed = !!J.socket && J.socket.voice === 'none';
  const tell = (lines, all) => J.sendTo('stage', { t: 'talk', lines, all: !!all, quiet: J.isMuted(), fixed, busy: !!(J.s.thinking || J.s.turnOpen) });
  const fromStage = (fn) => (m, ws) => { if (ws && ws.role === 'stage') fn(m); };
  J.onMessage('talkopen', fromStage((m) => { open = m.on === true; if (open) tell(J.brain.recentTurns(MOST).filter(theirs).map(line), true); }));
  J.onMessage('talkquiet', fromStage((m) => { if (!fixed) J.setMuted(m.on === true, 'the light where they write to him'); tell([]); }));
  // ("stop", or a yes that has to be pressed: acted on, not kept, and still what they typed)
  let kept = false;
  J.on('typed', (text) => {
    kept = false; setImmediate(() => { if (open && !kept && text.trim().split(/\s+/).length < 5) tell([{ who: 'you', text: text.trim(), at: Math.round(Date.now() / 1000) }]); });
    if (Date.now() - spokenAt < SPOKEN && J.knowWords) J.knowWords(oddWords(text));
  });
  J.on('ear:state', (state) => { if (state === 'transcribing') spokenAt = Date.now(); });
  J.on('turn:logged', (c) => { if (c.role === 'user') kept = true; if (open && theirs(c)) tell([line(c)]); });
  let was = '';
  const t = setInterval(() => { if (!open || !J.hasRole('stage')) return; const now = `${J.isMuted()} ${!!(J.s.thinking || J.s.turnOpen)}`; if (now !== was) { was = now; tell([]); } }, 400); if (t.unref) t.unref();
  J.onConnect((ws) => { if (ws.role === 'stage') { open = false; was = ''; } });
};
Object.assign(module.exports, { oddWords });
