// The question that waits for their yes: put to them, heard, judged once, and written down as what it was.
// Whoever needs a yes writes <state>/ask-pending.json (engine/guard/consent.py note_ask: the guard for a step it holds,
// an app's Confirm, a whole job). This module, and never the model:
//   - says that question, word for word, and shows it (J.pendingAsk() -> { text, shown, by, at, mins ... } | null);
//   - J.asking.hear(words, voice): are these words the answer? Then they go no further. judge.js says what they mean, and a
//     yes has to be in their own voice;
//   - signs the answer into the record as "[yes AT H] words" (memory/record/index.js), the only thing consent.py takes
//     for a yes, and tells the mind what it was;
//   - J.pressed(at, yes): the Yes and No of the card (screen/press.py: a real press, seen by the window itself).
'use strict';
const fs = require('fs');
const { asKnown } = require('../settings/paths');
const { noTags } = require('../settings/text');
const { judge, leaves, offersIt } = require('./judge');

const STOP = /^\W*(?:(?:ok|okay|no|hey|assistant)[\s,.!]+)*(?:stop|cancel|abort)(?: (?:it|that|everything|all))?(?:[\s,.!]+(?:please|assistant|now))*\W*$/i;
const SAME_TALK = 120e3;                 // a full sentence plainly in their voice this recently: a short word needs less
const FRESH = 180e3;                     // a bare yes after an aside is to a question put this recently
const PRESS = 'Please press the answer on my screen.';
const inert = (s) => String(s || '').replace(/[[\]"]/g, '').replace(/\s+/g, ' ').trim();

const plain = (s) => String(s || '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
// what an act is to, as it is said: a file's own name, a program without the tool it comes from
const nameOf = (t) => (/^calendar:/.test(t) ? t : String(t || '').replace(/^(?:git|screen|winget|choco|scoop|pip|pipx|npm|pnpm|cargo|gem|conda|exe):/, '').replace(/ (?:@|with) .*$/, '')).split('/').pop();      // ("Lunch with Robin" is the whole name of an entry)

module.exports = function asks(J) {
  const FILE = J.P.data('ask-pending.json');
  let ask = null, mtime = 0, turned = 0, tellMind = '';

  const VERB = { delete: /delete|throw away/i, uninstall: /uninstall/i, install: /install/i, publish: /push|publish/i, pay: /pay/i, send: /send/i };
  // does the question say what each of its acts is to? (its name, or how many there are, or as much of the name as was said)
  function tells(d) {
    const acts = (Array.isArray(d.acts) ? d.acts : []).filter((a) => a && a.target), text = String(d.text), have = ` ${plain(text)} `;
    return [...new Set(acts.map((a) => a.kind))].every((kind) => {
      const of = [...new Set(acts.filter((a) => a.kind === kind).map((a) => String(a.target)))], more = Number((/\band (\d+) more\b/.exec(text) || [])[1] || 0);
      const tool = (t) => (kind === 'publish' && /^(?:gh|npm|docker|twine|vsce|cargo|vercel|netlify|firebase|wrangler)(?= )/.exec(t) || [''])[0].replace(/^gh$/, 'github');      // (a command line is said by its tool: act.py, _publishes)
      const said = (t) => { if (tool(t) && have.includes(` ${tool(t)} `)) return true; const w = plain(nameOf(t)).split(' ').filter(Boolean); return !w.length || w.some((x) => have.includes(` ${x} `)) || have.includes(plain(nameOf(t)).slice(0, 20)) || have.includes(plain(t).slice(0, 20)); };
      if (VERB[kind] && kind !== 'send' && !of.every((t) => t.startsWith('screen:')) && !VERB[kind].test(text)) return false;
      return of.some((t, i) => new RegExp(`\\b${of.length - i} things, listed on my screen`).test(text)) || of.filter((t) => !said(t)).length <= more;
    });
  }

  function read() {
    let st = null;
    try { st = fs.statSync(FILE); } catch {}
    if (!st) { if (ask) { J.log('ask: no longer waiting'); const at = ask.at; ask = null; mtime = 0; J.emit('ask:over', { at }); } return; }
    if (st.mtimeMs === mtime) { if (ask && Date.now() / 1000 > ask.until) drop('the time for it passed'); return; }
    let d; try { d = JSON.parse(fs.readFileSync(FILE, 'utf8')); } catch { return; }          // (half written: read at the next look)
    mtime = st.mtimeMs;
    // (the same one, written anew: the mind has tried the step again. If they spoke of something else since, it is put once more behind his answer)
    if (d && ask && ask.at === d.at) { if (ask.putAt && ask.since) ask.again = true; return; }
    if (!d || !d.text || !(d.at > 0)) return;
    // the question must say what its acts are to: a file that says one thing and asks for another is nobody's question
    if (!tells(d)) { J.log(`ask: a question that does not say what it is about is not put (${String(d.source || '')})`); mtime = 0; try { fs.unlinkSync(FILE); } catch {} return; }
    const was = ask;
    ask = { at: d.at, h: String(d.h || ''), until: d.until || d.at + 900, source: String(d.source || ''), key: String(d.key || ''), what: String(d.what || ''), text: String(d.text), shown: String(d.shown || ''),
      acts: Array.isArray(d.acts) ? d.acts : [], helper: !!d.helper, after: d.after, by: '', putAt: 0, asked: false, queued: false, since: '', his: '', kept: false, again: false, tries: 0, passed: 0 };
    if (tellMind.includes(inert(ask.text))) tellMind = '';          // (the same thing is asked anew: nothing to say of the old one)
    if (was) J.emit('ask:over', { at: was.at, why: 'another question took its place' });
    J.log(`ask: waiting for their yes (${ask.source}): ${ask.text.slice(0, 80)}`);
    J.emit('ask:waiting');                                         // (gateway/act/gate.js says whose it is, before it is said)
    put();
  }
  // Where the question stands with them, changed here and nowhere else. ask.since is what came after it: '' nothing, it is the last
  // thing they were asked; 'aside' they spoke of something else, and he only answered; 'question' he asked something else himself.
  // ask.his: what he said since. A yes may be to that, and only the mind can tell.
  // Put again it is new, whatever came before: the next thing they say to somebody else does not end it.
  function stand(is) {
    if (is === 'put') Object.assign(ask, { putAt: Date.now(), since: '', his: '', passed: 0, again: false, queued: false });
    else if (is === 'queued') Object.assign(ask, { queued: saying, since: '' });
    else if (is === 'question') ask.since = is;
    else if (is === 'aside') { ask.since = ask.since || is; if ((ask.passed += 1) >= 2) drop('they moved on to something else'); }
  }
  // Said by the app, once, and as the last thing of its turn: what he added behind it talked over their yes. A turn that goes
  // on with other work holds it for six seconds at most (after: 'turn', what explains it comes first however long it is).
  const LAST = 6;
  function put() {
    // (called away: said into the call, a yes to the caller would be the answer. It is put when they are back)
    if (!ask || ask.asked || (J.calledAway && J.calledAway()) || ((J.s.turnOpen || J.s.thinking) && (ask.after === 'turn' || (!ask.helper && Date.now() / 1000 - ask.at < LAST)))) return;
    ask.asked = true;
    say(whole());
  }
  const whole = () => (ask.by ? `${ask.by} asks: ${ask.text}` : ask.text);      // (whose it is, where another AI wants it: every time it is said)
  let saying = '', behind = false, lost = 0, cut = false;
  function say(text) {
    text = noTags(String(text).replace(/\s+/g, ' ').trim());
    saying = text; ask.queued = false; lost = 0;
    behind = !!(J.voicePieces && J.voicePieces() && J.isSpeaking());
    if (J.say(text, { interrupt: false, question: true, ask: ask.at }) === false && ask) { if (!ask.putAt) stand('put'); saying = ''; }      // (muted: it is on the card. Said again it is not new there: he may have asked something else in writing since)
  }
  // It is put when they can hear it. Behind another sentence of his that is when its own first words sound; cut off before
  // that, it was not put, and is said when the turn is over.
  J.on('speech:piece', (t) => { if (ask && ask.queued && plain(t) && ` ${plain(ask.queued)} `.includes(` ${plain(t)} `)) stand('put'); });
  J.on('addressed', ({ barge } = {}) => { cut = !!(barge && ask && ask.putAt && !ask.since); if (ask) ask.queued = false; });
  // The voice was silenced with the question still waiting in it: it is said when the turn is over, or once it has been quiet.
  J.on('voice:hushed', () => { if (ask && ask.queued) { ask.queued = false; lost = Date.now(); } });
  // (a noise that was taken for a cut-in: what was cut off goes on, and the question after it)
  J.on('barge:false', () => { const again = ask && ask.asked && (cut || !ask.putAt); cut = false; if (again) setImmediate(() => { if (ask) { ask.putAt = 0; say(whole()); } }); });
  J.on('spoken', ({ text, interrupt } = {}) => {
    if (!ask) return;
    if (interrupt && ask.queued) { ask.queued = false; lost = Date.now(); }
    if (saying && String(text || '').replace(/\s+/g, ' ').trim() === saying) { stand(behind ? 'queued' : 'put'); saying = ''; } else if (ask.putAt) {
      ask.his = `${ask.his} ${inert(text)}`.slice(-300);
      for (const x of String(text || '').match(/[^.!?]*\?/g) || []) { if (offersIt(x, { names: names() })) ask.since = ask.since || 'aside'; else stand('question'); }
    }
  });
  function drop(why) {
    if (!ask) return;
    J.log(`ask: no longer waiting (${why})`);
    const { at, source, text } = ask;
    ask = null; mtime = 0; saying = '';
    try { fs.unlinkSync(FILE); } catch {}
    J.emit('ask:over', { at, why });
    // (what the asking app's tool had ready goes with it)
    if (/^[\w-]+$/.test(source) && source !== 'guard' && source !== 'ask') { try { fs.unlinkSync(J.P.data(`${source}-pending.json`)); } catch {} }
    tellMind = /^(?:they said no|not now|they want it otherwise)$/.test(why) ? `is gone (${why}), and nothing was done. Do not bring it up again unless they do.`
      : `is gone (${why}), and nothing was done: say that in a few words at the end of this answer, once, with no question: they may think it was. (Not when they now want something done, or anything is asked of them in this answer: then leave it out.) The question was: ${inert(text)}`;
  }
  J.on('request:compose', (req) => {
    if (!tellMind || ask || String(req.text || '').startsWith('[')) return;
    req.prefix.push(`[The question that was waiting for their yes ${tellMind}]`);
    tellMind = '';
  });
  try { fs.unlinkSync(FILE); } catch {}                            // a question from before a restart is not waiting any more
  const timer = setInterval(() => {
    read();
    if (ask && !ask.asked) put();
    if (ask && lost && Date.now() - lost > 8000 && !ask.putAt && !ask.queued && !J.s.turnOpen && !J.s.thinking && !J.isSpeaking()) { lost = 0; say(whole()); }
  }, 400); if (timer.unref) timer.unref();
  // something short was said as the question ended and could not be told to be theirs: asked for again, twice at most, never left in silence
  J.on('ear:unheard', () => { if (ask && ask.putAt && !ask.since && ask.tries < 2) { ask.tries += 1; say(`Sorry, I didn't catch that. ${whole()}`); } });      // (no "yes" in it: theirs would be taken for his echo)
  J.on('request', () => { turned = Date.now(); });
  J.on('turn:end', () => {
    read();
    if (!ask) return;
    if (!ask.asked) put();
    else if (ask.putAt ? ask.again : !ask.queued && !(J.heldSpeech && J.heldSpeech())) { ask.again = false; ask.putAt = 0; say(whole()); }
  });
  // Two other things said since, and it is let go: they moved on. (Words that were taken, not every sound: mind/requests.js)
  // After the first it stands on the card and is not said again by itself: it came glued to answers about something else.
  J.on('heard:passed', () => {
    if (!ask || !ask.putAt) return;                                // (never heard: nothing to move on from)
    if (ask.kept) { ask.kept = false; return; }                    // (a yes to something: nobody moved on with that)
    ask.his = ''; stand('aside');
  });

  // ---- what they said ----
  // v: { score (null: no measure), vouched, plainAt, trigger, bareyes, barge, after, bar, enrolled }
  function theirs(v) {
    if (v.trigger === 'key' || !v.enrolled || v.bar === 0) return true;
    if (v.vouched && !v.bareyes) return true;
    if (v.score === null || v.score === undefined) return false;
    return v.score >= v.bar || (!v.bareyes && v.score >= v.bar * 0.72 && !!v.plainAt && Date.now() - v.plainAt < SAME_TALK);
  }
  // his own words come back through the microphone
  function echo(text, v) {
    if ((v.score || 0) >= 0.6 || !(v.barge || (v.after > 0 && v.after < 1.5))) return false;
    const t = ` ${plain(text)} `;
    return (J.recentSaid ? J.recentSaid(15000) : []).some((s) => ` ${plain(s)} `.includes(t));
  }
  const names = () => ask.acts.map((a) => nameOf(a.target)).filter(Boolean);
  const muted = () => (J.isMuted && J.isMuted()) || J.settings.volume === 0;      // (what he asks in writing is not seen here)
  // A bare answer is to the last thing that was asked. Something else was since, or this was not said yet: only words that
  // name the thing are meant for it ("yes, delete the message" is to what he asked last). The act is enough to refuse, or where he only answered.
  const meant = (text, is) => {
    if (ask.putAt && !ask.since) return true;
    const named = ` ${plain(text)} `;
    return names().some((x) => plain(x).split(' ').some((w) => w.length > 3 && w !== 'with' && named.includes(` ${w} `))) || ((is === 'no' || (ask.since !== 'question' && !muted())) && ask.acts.some((a) => a.kind !== 'run' && named.includes(` ${a.kind} `)));
  };
  // Words that did not come through his own ears: typed, or another program's voice. A no is a no from anywhere; a yes is not.
  function typed(said) {
    read();
    if (!ask) return '';
    const text = asKnown(String(said || '').trim()), is = STOP.test(text) ? 'no' : judge(text, { kinds: [...new Set(ask.acts.map((a) => a.kind))], names: names(), text: ask.text });
    if (!STOP.test(text) && !meant(text, is)) return 'other';
    if (is === 'no') settle('no', said, STOP.test(text)); else if (is === 'later') drop('not now');
    return is;
  }
  function hear(said, v = {}) {
    const was = ask;
    read();
    if (ask && ask !== was && !STOP.test(asKnown(String(said || '')))) return false;                    // (it came as they spoke: these words are not to it)
    if (!ask || (J.dictation && J.dictation.on && J.dictation.on())) return false;
    const text = asKnown(String(said || '').trim());
    if (STOP.test(text)) { settle('no', said, true); return false; }              // (and the stop does what a stop does)
    const kinds = [...new Set(ask.acts.map((a) => a.kind))], n = names();
    const entry = !ask.helper && !ask.by && ask.acts.length > 0 && ask.acts.every((a) => String(a.target).startsWith('calendar:'));
    let is = judge(text, { kinds, names: n, text: ask.text, entry });
    const scrap = (text.match(/[\p{L}\p{N}']+/gu) || []).length <= (entry ? 2 : 3);
    // Entries of their calendar: the app settles a plain yes and a plain no. Any other sentence goes to the mind with the question, and its
    // step is the yes for what those words leave open (consent.py). Not a request of its own: one the app carries out, a question, or what is said later on
    if (entry && !['yes', 'no', 'later'].includes(is) && !(is === 'unsure' && scrap)) {
      if (is === 'other' && (ask.since || /\?/.test(text) || !theirs(v) || (J.L.localIntent && J.L.localIntent(text)))) return false;
      const left = leaves(text, n, J.P.data('agenda.json'), ask.text);
      if (!left || (is === 'other' && !left.length)) return false;  // (another entry, or a word like "not" in something of its own)
      is = 'own';
    }
    if (is === 'other' || (is === 'unsure' && !scrap)) return false;
    if (!ask.putAt && is !== 'no') return false;                   // (not said yet: a yes is to what was heard, also when it names the act)
    // A bare yes after an aside. "Okay" alone is to the answer they got, and a yes behind a question of his is to that. For entries of their
    // calendar, put a moment ago, the mind is given it with what he said last, and knows which it is to ("Then it stays." "Yes."). For anything
    // else they hear what it is asked of, and the next one counts. Muted, nobody knows here what he asked meanwhile in writing: the mind does
    ask.kept = false;
    if (!meant(text, is)) {
      if (!['yes', 'own'].includes(is) || /^(?:\W*\b(?:ok|okay|right|alright|fine|thanks|thank you)\b)+\W*$/i.test(text)) return false;
      if (ask.since !== 'aside' || muted()) { ask.kept = true; return false; }
      if (entry && Date.now() - ask.putAt < FRESH) is = 'own'; else { say(whole()); return true; }
    }
    if (['yes', 'change', 'own'].includes(is) && (echo(text, v) || !theirs(v))) { J.log(`ask: a yes that does not plainly sound like them (${v.score} of ${v.bar})`); is = 'unsure'; }
    // "yes, but shorter", "yes, but only the first": less than was asked, or a message in other words. Any other change is a request.
    if (is === 'change' && !(ask.acts.length > 1 || (ask.acts[0] || {}).kind === 'send')) { drop('they want it otherwise'); return false; }
    if (is === 'later') { drop('not now'); return false; }
    if (is === 'unsure') {
      ask.tries += 1;
      say(ask.tries === 1 ? `I didn't catch that. ${whole()}` : PRESS);
      return true;
    }
    settle(is === 'change' ? 'but' : is, said);
    return true;
  }
  function settle(is, said, quiet = false) {
    const a = ask, his = a.his.trim(), W = J.P.person(), words = inert(said);
    J.log(`ask: ${is} (${a.source}): ${words.slice(0, 80)}`);
    J.hush();
    J.brain.logTurn('user', words, { mark: is === 'own' ? `but ${a.at.toFixed(3)} ${a.h} own` : `${is} ${a.at.toFixed(3)} ${a.h}` });
    // (words of their own end it too: it would take their next yes, to something else, for its own)
    if (is === 'no') { drop('they said no'); tellMind = ''; } else { ask = null; mtime = 0; try { fs.unlinkSync(FILE); } catch {} J.emit('ask:over', { at: a.at }); }
    J.s.lastSubmit = Date.now(); J.s.lastUserText = words;
    if (J.pilot && J.pilot.waiting && J.pilot.waiting()) { J.pilot.answer(is === 'yes'); return; }
    if (a.helper || quiet) return;                                 // (the helper waits for it itself: askctl.py wait)
    const q = inert(a.text);
    if (!J.s.thinking && J.setThinking) { J.setThinking(true); J.s.lastOut = Date.now() + 1500; }
    J.sendRequest(is === 'yes' ? `[${W.He} said yes to: ${q} ${W.His || 'Their'} words: ${words}. Do it now, and whatever the same job still needs; do not ask again and do not talk about the yes.]`
      : is === 'own' ? `[${W.He} answered the question "${q}" in ${W.his} own words: ${words}. ${his ? `(After the question you said: "${his}" Their words may be to that instead, or to what was spoken of in between.) ` : ''}Is that a yes to it, or to part of it (looking forward to it, moving it or keeping it is none)? Then do that now, in this turn, and do not ask again. Else leave it as it is, and answer what they said: the question is over.]`
      : is === 'but' ? `[${W.He} said yes to: ${q} but with a change, in ${W.his} words: ${words}. Do it that way, now.]`
        : `[${W.He} said no to: ${q} ${W.His || 'Their'} words: ${words}. Do not do it, do not look for another way to it and do not ask again; if the words ask for something else instead, that is ${W.his} request.]`, { heard: words });
    if (is === 'yes' || is === 'but') nudge(a, 20e3, 6);
  }
  // A yes and nothing done on it: said once to the mind, when it has nothing open.
  function nudge(a, ms, left) {
    const t = setTimeout(() => {
      let q = null; try { q = JSON.parse(fs.readFileSync(J.P.data('live', 'yes-questions.json'), 'utf8')).find((x) => x.at === a.at); } catch {}
      if (!q || (q.used || []).length || ask) return;
      if (J.s.turnOpen || J.s.thinking) { if (left > 0) nudge(a, 10e3, left - 1); return; }
      J.log('ask: a yes, and nothing was done on it yet');
      J.sendRequest(`[${J.P.person().He} said yes to: ${inert(a.text)} Nothing was done with that yes so far. Do it now, or say in one sentence why it cannot be done. Is the job itself done already, another way? Then do not go back to it: at most say in a few words what came of it.]`);
    }, ms);
    if (t.unref) t.unref();
  }
  J.pressed = (at, yes) => {
    read();
    if (!ask || ask.at !== at) { J.log('a press on a question that is over, or answered already: nothing done'); return false; }
    settle(yes ? 'yes' : 'no', yes ? 'Yes.' : 'No.');
    return true;
  };

  // While it waits, the model asks nothing of its own in the turn that brought it: two questions, and nobody knows which the yes is to.
  function muffle(text) {
    if (!ask || ask.helper || ask.at * 1000 < turned) return text;
    return String(text).replace(/(?:^|(?<=[.!?:]\s))[^.!?]*\?["')\]]*\s*$/, '').trim();
  }
  J.asking = { hear, theirs, typed, muffle, put: () => !!(ask && ask.putAt) };
  J.pendingAsk = () => (ask ? { text: whole(), shown: ask.shown, key: ask.key, what: ask.what, source: ask.source, helper: ask.helper, at: ask.at, mins: Math.max(0, Math.round((Date.now() / 1000 - ask.at) / 60)) } : null);
  J.pendingAsk.by = (name) => { if (ask) ask.by = name; };         // whose it is, where another AI wants it (gateway/act/gate.js)
  J.pendingAsk.look = read;
};
