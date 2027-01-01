// How they are placed just now: three facts that decide what may be said to them, kept here and nowhere else.
//   with somebody else: a call, the door, a word to a friend. Whatever they have not asked for stays where it is kept (mind/tray.js, busy;
//     mind/replies.js, unheard). It begins with their "wait" or "hang on, the phone", or with his mind's mark. It ends when they speak to him
//     again or call him by name, and by itself after a while. Their alarms, timers and reminders ask nobody and still come.
//   not at the screen: what would only be shown is said. Until they are back, ask to be shown something, or touch the PC.
//   somebody else is in the room: another voice was heard (the ears say so). Until they are alone, or a quarter of an hour after it.
// His mind understands them and says so with a mark before its answer, never heard (mind/replies.js, MARK): [away], [no screen], [alone]. No list
// of their words, or of his, could. A mark it forgets costs little: the wait it did not mark holds for what the app knows by itself (waits, a
// dash), an answer is cut to the screen once more, and he stays careful for a quarter of an hour. A mark is never a permission.
// All of it in memory only: after a restart he may speak again. His mind gets what is true as one line with a request.
// Offers J.toldToWait(), J.calledAway(), J.awayFromScreen(), J.company(on), J.companyHere(), J.understood(mark). To mind/requests.js: { heard, wait, note }.
'use strict';
const fs = require('fs');
const { asKnown } = require('../engine/settings/paths');

// Only "wait", in whatever words (ears/waits.json, the ears read the same)
const WAIT_RE = new RegExp(require('../../features/ears/waits.json').only, 'i');
const ON = /^\W*(?:(?:ok|okay|yeah|yes|no|right|cool|and|so|sorry|anyway|but|please)\W+)*(?:(?:you can |just )?(?:keep going|go on|carry on|continue|go ahead)|where were (?:we|you)|(?:what were )?you (?:were )?saying|finish what you were saying)(?:[\s,]+(?:please|then|now|with (?:it|that)))*\W*$/i;
// "Hang on, the phone's ringing.", "Just getting the door, one sec.", "Give me two minutes.": a short line that begins or ends with a wait,
// whatever else it says, and has no "carry on" at its end. Not a question, which is answered beside the work. -> what else it says ('' for nothing
// but the wait), or null
function waits(t) {
  const c = t.split(/(?<=[,.;!])\s+|\s+(?=(?:I|someone|somebody)\b)/), n = c.length;
  const wait = (l) => WAIT_RE.test(asKnown(l.join(' ').replace(/\b(?:two|three|five|ten|a few|a couple of)(?= (?:sec|min|moment))/i, 'a')));
  if (/\?/.test(t) || n > 5 || ON.test(t.split(/[,.;!]\s+/).pop())) return null;
  for (let i = n; i > 0; i--) if (wait(c.slice(0, i))) return c.slice(i).join(' ');
  for (let i = 1; i < n; i++) if (wait(c.slice(i))) return c.slice(0, i).join(' ');
  return null;
}

const MIN = 60e3, WAITS = 30 * MIN, DASHED = 3 * MIN, COMPANY = 15 * MIN;
module.exports = function situation(J) {
  const L = J.L;
  let other = 0, until = 0, offScreen = 0, company = 0;       // since when (company: when the other voice was heard last)
  let works = false;                                          // his mind marked that they were called away from work of his: see calledAway
  let small = false, busy = false, ask = null;                              // ask: what came of words of theirs that his mind has now
  const begin = (ms) => { other = Date.now(); until = other + ms; };
  function toldToWait() { if (other && Date.now() > until) other = 0; return !!other; }
  // ...and the work goes on behind it: what it comes to is kept for when they are back (mind/replies.js)
  const calledAway = () => toldToWait() && works;
  function awayFromScreen() {
    // (the seconds after their words are them getting up)
    if (offScreen) try { const f = J.P.data('idle.txt'), at = fs.statSync(f).mtimeMs - parseFloat(fs.readFileSync(f, 'utf8')) * 1000; if (at > offScreen + 15e3) offScreen = 0; } catch {}
    return !!offScreen;
  }
  const companyHere = () => !!company && Date.now() - company <= COMPANY;
  function setCompany(on) {
    if (!!on !== companyHere()) J.log(on ? 'somebody else is in the room' : 'they are alone again');
    company = on ? Date.now() : 0;
  }
  // what his mind marked in front of its answer to words of theirs: once for these words, and not when they have said something since
  function understood(mark) {
    if (!ask || ask.marks.includes(mark)) return;
    ask.marks.push(mark); J.log(`his mind marked [${mark}]`);
    if (mark === 'away') { begin(WAITS); works = busy; } else if (mark === 'no screen') offScreen = Date.now(); else if (mark === 'alone') setCompany(false);
  }

  // their words. o.scrap: sounds and small words alone, which may be for the caller. o.waits: they ask him to wait. o.busy: he is at work for them
  function heard(text, o) {
    if (o.waits) begin(WAITS); else if (!o.scrap) other = 0;
    if (L.noScreen(text)) offScreen = Date.now(); else if (L.atScreen(text)) offScreen = 0;
    busy = o.busy;
    if (!o.scrap) { works = false; ask = null; }
    small = o.scrap || L.reacts(text);
  }
  // what his mind is told, one line. judge: it is asked whether their "wait" still holds; theirs: these are words of theirs, whose answer tells
  // whether they are with somebody else. guess: words that were let through without knowing whom they were for
  function note(judge, theirs, guess) {
    const W = J.P.person(), l = [];
    if (judge && theirs) ask = { small, guess, marks: [], said: '', dash: false, tool: false };
    if (judge && toldToWait()) l.push(`${W.He} asked you to wait, so nothing comes up by itself now, until ${W.he} speak${W.s} to you again. If these words are only that (a call, the door, a moment), or not meant for you: [away] and ${busy ? `a word back, then go on with the work: what it comes to is kept for when ${W.he} ${W.is} back.` : 'a word back, or just a dash, and no more, whatever else stands here.'}`);
    if (companyHere()) { const n = Math.floor((Date.now() - company) / MIN); l.push(`Somebody else was heard in the room ${n ? `${n} minute${n > 1 ? 's' : ''} ago` : 'just now'}: nothing private aloud (health, money, private mail), unless ${W.he} ask${W.s} for exactly that. Leave it out without a word about that, or about who is there.`); }
    if (awayFromScreen()) l.push(`${W.He} cannot see your screen: what ${W.he} compare${W.s} or asked for is said, each with its one reason in a few words.`);
    return l.length ? [`[${l.join(' ')}]`] : [];
  }
  J.on('harness', (ev) => { if (ask && ev && ev.k === 'tool') ask.tool = true; });
  J.on('reply', (r) => { if (ask && r && !r.aside && !ask.said.endsWith(r.text || '')) ask.said += ` ${r.text}`; });      // (the last event tells the last sentence again)
  J.on('reply:final', (r) => { if (ask && r && r.silent) ask.dash = true; });
  J.on('turn:end', (e) => {
    const a = ask;
    if (!a) return;
    if (e && e.more) { a.said = ''; a.dash = a.tool = false; return; }      // (theirs is the turn that comes now)
    ask = null;
    if (a.marks.includes('away')) return;
    // A wait holds whatever short word he has for it. What ends it: work he did for these words, a
    // question of his, an answer of some length, or one to their small "okay", which was for him then: they are back
    if (toldToWait()) { if (a.tool || /\?\W*$/.test(a.said) || a.said.split(/\s+/).length > 15 || (a.said && a.small)) other = 0; return; }
    // (a dash after a "thanks", or after something he did for them, tells nothing. It also meets a remark to nobody, while they sit there and
    // wait for what they asked: so it holds for a short while only, and after a guess or beside another mark not at all)
    if (a.dash && !a.tool && !a.small && !a.guess && !a.marks.length) { begin(DASHED); J.log('a dash was all his mind wrote: nothing comes up by itself for a while'); }
  });
  for (const e of ['cancelled', 'session:lost']) J.on(e, () => { ask = null; });
  J.on('addressed', (a) => { if (!(a && a.barge)) other = 0; });
  Object.assign(J, { toldToWait, calledAway, awayFromScreen, company: setCompany, companyHere, understood });
  // (wait: only "wait". The work is held, mind/requests.js, and what he makes of earlier words ends nothing)
  return { heard, note, wait: () => { ask = null; works = false; begin(WAITS); } };
};
Object.assign(module.exports, { WAIT_RE, ON, waits });
