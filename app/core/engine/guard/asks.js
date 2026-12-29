// The question that is waiting for his yes (24 Nov 2026: asked five times to restart Discord, he never heard the
// question once: it was spoken while he was talking, held, and dropped; nothing on his screen said what was waiting).
// Whoever asks writes <state>/ask-pending.json (app/core/engine/guard/consent.py: the safety guard when it blocks a command, an
// app CLI's Confirm when it prepares an action) and removes it once the yes was taken. This module reads it:
//   - J.pendingAsk() -> { text, what, source, at, mins } | null, for the stage (a card by the orb: "Needs your yes")
//     and for the voice (a question spoken while one is waiting is kept until he stops talking, not dropped);
//   - the guard does not know the words of the question (the model says them): they are what Assistant says in the turn
//     that was blocked;
//   - a no from him ends the wait.
'use strict';
const fs = require('fs');

module.exports = function asks(J) {
  const FILE = J.P.data('ask-pending.json');
  let ask = null, mtime = 0, saidInTurn = [];
  const NO = /^(?:\W*)(?:no|nope|don'?t|do not|cancel|never mind|forget it|stop|não|nao|non|nein)\b/i;

  function read() {
    let st = null;
    try { st = fs.statSync(FILE); } catch {}
    if (!st) { if (ask) { J.log('ask: no longer waiting'); const at = ask.at; ask = null; mtime = 0; J.emit('ask:over', { at }); } return; }
    if (st.mtimeMs === mtime) { if (ask && Date.now() / 1000 > ask.until) drop('the time for it passed'); return; }
    mtime = st.mtimeMs;
    try {
      const d = JSON.parse(fs.readFileSync(FILE, 'utf8'));
      // the same command blocked again: the question stays (29 Dec 2026: told by its category alone, "delete files", the
      // words of one delete stood on the card of another)
      const same = ask && ask.source === d.source && ask.what === d.what && ask.key === String(d.key || '') && !d.text, was = ask;
      ask = { key: String(d.key || ''), by: same || (was && was.key && was.key === d.key) ? was.by : '', at: d.at, until: d.until || d.at + 900, source: String(d.source || ''), what: String(d.what || ''), text: String(d.text || '') || (same ? ask.text : '') };
      if (was && was.at !== ask.at && !(was.source === ask.source && was.key === ask.key)) J.emit('ask:over', { at: was.at, why: 'another question took its place' });
      J.emit('ask:waiting');
      if (!same) J.log(`ask: waiting for his yes (${ask.source}${ask.what ? `: ${ask.what}` : ''})${ask.text ? `: ${ask.text.slice(0, 80)}` : ''}`);
    } catch {}
  }
  function drop(why) {
    if (!ask) return;
    J.log(`ask: no longer waiting (${why})`);
    const at = ask.at;
    ask = null; mtime = 0;
    try { fs.unlinkSync(FILE); } catch {}
    J.emit('ask:over', { at, why });
    // (the action an app's tool had ready goes with it: a later stray yes confirms nothing)
    try { for (const f of fs.readdirSync(J.P.data())) if (/-pending\.json$/.test(f) && f !== 'ask-pending.json') fs.unlinkSync(J.P.data(f)); } catch {}
    tellMind = why;
  }
  let tellMind = '';
  J.on('request:compose', (req) => {
    if (!tellMind || String(req.text || '').startsWith('[')) return;
    req.prefix.push(`[The question that was waiting for their yes is gone (${tellMind}): nothing is prepared any more and its notice is off their screen. Do not ask it again unless they bring it up.]`);
    tellMind = '';
  });
  try { fs.unlinkSync(FILE); } catch {}                           // a question from before a restart is not waiting any more
  // looked at once a second (no event says a file appeared; 24 Nov 2026: it waited on a 'tick' nothing ever sent)
  const timer = setInterval(read, 1000); if (timer.unref) timer.unref();
  J.on('request', () => { saidInTurn = []; });
  J.on('said', ({ text }) => { if (text) saidInTurn.push(String(text)); });
  // the words of the guard's question: what he said in the turn that was blocked (its last sentences)
  J.on('turn:end', () => {
    read();
    if (ask && !ask.text && saidInTurn.length) { const all = saidInTurn.join(' ').replace(/\s+/g, ' ').trim(); ask.text = all.length > 300 ? `… ${all.slice(-300)}` : all; J.emit('ask:waiting'); }
  });
  // A no ends the wait, however long the sentence it starts ("No, so I'm going to update my recipe app. Where do I
  // put the files?"), unless the same breath takes it back ("no wait, yes, send it"). So does moving on: two things
  // said since the question, neither a yes to it. (He said no once, and minutes later the notice was
  // still on his screen, because the mind had no way to remove it.)
  const YES_AFTER = /\b(?:yes|yeah|yep|ok|okay|sure|please|send|send it|go ahead|do it|okay do|ok do)\b/i;
  // a no taken back in the same breath: "no wait, yes, send it" (but "no, don't send it" is a no)
  const TAKEN_BACK = /\bno\b[\s,.!]*(?:wait\b[\s,.!]*)?(?:actually\b[\s,.!]*)?(?:sorry\b[\s,.!]*)?(?:yes|yeah|yep|go ahead|send it|do it)\b/i;
  // (25 Dec 2026: "moving on" was counted the moment anything was heard, before it was known what became of the words:
  // his own echo, a fragment dropped while he worked and "uh huh" each counted as something else, and the question
  // was withdrawn before their yes could reach it. Only words that were taken count, by the mind or by the app
  // itself: 'heard:passed', mind/requests.js. A no is still taken the moment it is heard.)
  let heardSince = 0, askKey = '';
  J.on('heard', (text) => {
    if (!ask) return;
    const t = String(text || '').trim();
    if (J.dictation && J.dictation.on && J.dictation.on()) return;         // (words for his document, not for Assistant)
    if (NO.test(t) && !TAKEN_BACK.test(t)) drop('he said no');
  });
  J.on('heard:passed', (text) => {
    if (!ask) return;
    const key = `${ask.source}|${ask.at}`;
    if (key !== askKey) { askKey = key; heardSince = 0; }
    heardSince += 1;
    if (heardSince >= 2 && !YES_AFTER.test(String(text || ''))) drop('he moved on to something else');
  });

  J.pendingAsk = () => {
    if (!ask) return null;
    return { text: ask.text && ask.by ? `${ask.by} asks: ${ask.text}` : ask.text, key: ask.key, what: ask.what, source: ask.source, at: ask.at, mins: Math.max(0, Math.round((Date.now() / 1000 - ask.at) / 60)) };
  };
  // whose question it is, where another AI wants it (mind/gate.js): the card says so, whoever worded it
  J.pendingAsk.by = (name, text) => { if (ask) { ask.by = name; ask.text = ask.text || text; J.emit('ask:waiting'); } };
  J.pendingAsk.look = read;                                      // now, not at the next second (a turn's end does; the tests do)
};
