// Keeping the place: what he is saying now, and how far he had got when he was cut off.
// 9 Dec 2026: "he will get cut off and then I ask him to resume it, he will be all over the place and won't remember
// that we've gone through some items". What was cut used to come back from its first word (a queued report), or as
// "you were saying: ..." with no word of how much of it was heard (an answer). The voice says which sentence starts
// playing (voice/tts_daemon.py, 'piece'): the sentences before the one being said when they cut in were heard; that
// one and what follows were not. Kept by whoever owns what was being said: a queued report (mind/tray.js), a topic of
// an overview (screen/explore.js), an answer of the mind's (told with the cut-in, mind/requests.js).
// Offers J.place: { cutNow(why) -> { heard, total, done, rest, text } | { none }, last() }.
'use strict';

module.exports = function place(J) {
  const L = J.L;
  const norm = (s) => String(s || '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  const fresh = () => ({ at: Date.now(), parts: [], pieces: 0, idx: 0, lastAt: Date.now(), sents: null });
  let run = null, last = null;

  // what is handed to the voice: one run until something else begins (a line that cuts the one before it, their next
  // words, a long silence)
  J.on('spoken', (ev) => {
    const text = String((ev && ev.text) || '');
    if (!text || ev.wait) return;                                // (a wait line is no part of what he tells)
    if (last) last.stale = true;                                 // (he speaks again: that cut is over)
    if (!run || (ev && ev.interrupt) || (Date.now() - run.lastAt > 8000 && !J.isSpeaking())) run = fresh();
    run.parts.push(text); run.lastAt = Date.now(); run.sents = null;
  });
  J.on('heard', () => { run = null; });
  J.on('request', () => { run = null; });
  const sents = () => run.sents || (run.sents = L.sentences(run.parts.join(' ')).map((s) => ({ s, n: norm(s) })).filter((x) => x.n));
  // a sentence (or its first clause) starts playing: he is that far
  J.on('speech:piece', (t) => {
    if (!run) return;
    const p = norm(t), l = sents();
    if (!p) return;
    run.pieces++; run.lastAt = Date.now(); run.piece = p;
    for (let i = run.idx; i < l.length; i++) if (l[i].n.includes(p)) { run.idx = i; return; }
    for (let i = run.idx; i < l.length; i++) if (l[i].n.length >= 12 && p.includes(l[i].n)) { run.idx = i; return; }
  });

  function cut(why) {
    last = { at: Date.now(), none: true, why };
    if (!run || !run.parts.length) return last;
    // (nothing was being said any more: they spoke after he had finished, and nothing was cut)
    if (!J.isSpeaking() && Date.now() - run.lastAt > 2500) return last;
    const l = sents();
    if (!l.length) return last;
    let idx = run.idx;
    if (!run.pieces) {
      // the backup voice does not say where it is: by the clock, at the pace he speaks
      const words = Math.max(0, (Date.now() - run.at - 700) / 1000 * 2.6);
      let w = 0; idx = l.length - 1;
      for (let i = 0; i < l.length; i++) { w += l[i].s.split(/\s+/).length; if (w > words) { idx = i; break; } }
    }
    // (the last piece of a sentence, all but over: it was heard, and is not read again)
    if (run.piece && idx < l.length - 1 && l[idx].n.endsWith(run.piece) && Date.now() - run.lastAt > run.piece.split(' ').length / 2.6 * 800) idx++;
    const text = (x) => x.map((y) => y.s).join(' ');
    last = { at: Date.now(), why, total: l.length, heard: idx, done: text(l.slice(0, idx)), rest: text(l.slice(idx)), text: text(l) };
    J.log(`place: cut at sentence ${idx + 1} of ${l.length} (${why}): ${l[idx].s.slice(0, 70)}`);
    run = null;
    J.emit('unheard', last.rest);                                // (the record: memory/record/index.js, told)
    return last;
  }
  // (several owners ask about the same cut: it is worked out once)
  const cutNow = (why) => (last && !last.stale && Date.now() - last.at < 20e3 ? last : cut(why));
  J.on('addressed', () => { if (J.isSpeaking()) cutNow('they spoke'); });

  J.place = { cutNow, last: () => (last && !last.none && !last.stale && Date.now() - last.at < 20e3 ? last : null) };
};
