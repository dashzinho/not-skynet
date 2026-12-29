// Seeing what they see, when they ask Assistant to look: "check my main screen", "look at my second screen", "what's
// this error?", "what am I looking at?", "translate this page". The picture is taken while the request is being put
// together, so it shows what was there when they spoke, and the mind starts with it in hand instead of spending a
// step (two to three seconds) asking for it.
// Only when the words ask him to look: a picture costs about 1,200 tokens once read, stays in the session, and is
// their private screen. So talk about a page Assistant himself showed ("that image you showed", "is it on my screen?",
// "leave it on my screen") takes none, nor does a screen that is only a thing ("check the screen resolution", "see if
// the monitor is on"), and the note offers the picture, never pushes it.
'use strict';
const { asKnown } = require('../../core/engine/settings/paths');      // (their name for the assistant, as the built-in phrases have it)
const { execFile } = require('child_process');

// a screen of theirs: "my screen", "this monitor", "the second screen" (not "the monitor", a thing; not "screen time", "my screen is ...")
const AFTER = "(?!(?:'s)? (?:time|resolution|saver|brightness|settings?|size|share|sharing|shot|recording|protector|is|are|was|isn't)\\b)";
const SCREEN = `(?:(?:my|this) (?:(main|first|primary|second|other|left|right) )?|the (main|first|primary|second|other|left|right) )(?:screen|monitor)\\b${AFTER}`;
// he is asked to look at one: a looking word, then the screen ("check my main screen", "take a look at the chart on my second screen")
const LOOK = new RegExp(`\\b(?:look(?:ing)?|check|see|read)\\b[^.?!]{0,60}?\\b${SCREEN}`);
const WHATS_ON = new RegExp(`\\bwhat(?:'s| is| do you see) (?:on|in) (?:${SCREEN}|the screen\\b${AFTER})`);
// something in front of them, asked about: only "this" (a "that" is as often something Assistant showed), only as a question or an order
const THIS = [
  /\bwhat (?:am i|are we) (?:looking at|seeing)(?: here| now| right now)?\s*[.?!]*$/,
  /\bwhat(?:'s| is| does) this (?:error|warning|pop-?up|dialog|dialogue|message)\b/,
  /\bwhat does this (?:say|mean)\b/,
  /^(?:(?:can|could) you |please )?(?:read|translate|summari[sz]e|explain) this (?:web ?page|page|website|article|error|warning|pop-?up|dialog|pdf|picture|image|photo|form)\b/,
  /^(?:(?:can|could) you |please )?(?:read|translate) this(?: (?:out|aloud|to me|for me))?\s*[.?!]*$/,
  /\b(?:can|do) you see this\b/,
];
// 25 Dec 2026: with an app of theirs docked on it, his screen is one to look at ("what is on your screen?"); with none it holds only what he showed
const YOURS = new RegExp(`\\b(?:what(?:'s| is| do you (?:see|have))(?: (?:open|showing|there))? (?:on|in)|(?:look(?:ing)? (?:at|on)|check|see|read(?: me)?)(?: (?:me )?what(?:'s| is) on)?) your (?:screen|monitor|stage|display)\\b${AFTER}`);
// not a request to look: he is told not to or cannot, something is to be put there or taken away, or it is about what Assistant himself showed
const NOT = [
  /\b(?:don'?t|do not|stop|never|no need to|can'?t|cannot|couldn'?t)\b[^.?!]{0,20}\b(?:look|check|see|read|watch)/,
  /\b(?:show|put|display|open|close|hide|clear|play|bring|cast|throw|pull|move|leave|keep|visuali[sz])\w{0,12}\b[^.?!]{0,80}\b(?:on|in|to) (?:my|the|this|your) (?:\w{1,12} )?(?:screen|monitor|display|desktop)\b/,
  /\byou (?:showed|found|made|wrote|sent|opened|put|gave|built)\b|\byour (?:page|screen|stage|display|window)\b/,
];
// which screen to picture ('' when the request does not ask him to look)
function screenAsked(text) {
  const t = asKnown(String(text || '')).slice(0, 600).toLowerCase().replace(/^\s*(?:hey |ok |okay )?assistant[, ]+/, '').trim();     // (a request is a few sentences: nothing longer is read)
  if (!t || t.startsWith('[')) return '';
  if (YOURS.test(t) && !NOT[0].test(t) && !NOT[1].test(t) && require('../../core/mind/intents').docked().some((e) => !e.away)) return 'stage';
  if (NOT.some((r) => r.test(t))) return '';
  const m = LOOK.exec(t) || WHATS_ON.exec(t);
  const w = m ? m[1] || m[2] || '' : '';
  if (m) return /second|other/.test(w) ? 'second' : /main|first|primary/.test(w) ? 'primary' : 'active';
  return THIS.some((r) => r.test(t)) ? 'active' : '';
}
const pointsAtScreen = (text) => !!screenAsked(text);
// the tool's line: "C:\...\assistant-screen-1.png (1280x720 of a 1920x1080 screen; ...)"
function parseShot(out) {
  const m = /^(.+?\.png) \((\d+x\d+) /m.exec(String(out || ''));
  const why = /NOTE: ([^.]+)/.exec(String(out || ''));
  return m ? { file: m[1].replace(/\\/g, '/'), size: m[2], note: why ? why[1] : '' } : null;
}
function note(shot) {
  if (shot.note) return `[Screen: a picture of their screen could not show it (${shot.note}). Say so, or use the app's own tools.]`;
  return `[Screen: a picture of the screen they asked about, taken as they spoke, is at ${shot.file} (${shot.size}). `
    + 'Read it if the request is about what they see (it is the first screen.py shot: zoom, click and type take its coordinates); otherwise leave it.]';
}

module.exports = function look(J) {
  const WAIT = 1300;                                   // the request waits this long for the picture (requests.js allows 1.5 s)
  const REST = 5 * 60e3;                               // a picture that did not come in time: none is tried for this long
  let restUntil = 0;
  J.on('request:compose', (req) => {
    const which = J.settings.lookAtScreen === false ? '' : screenAsked(req.text);
    if (!which || Date.now() < restUntil) return;
    const tool = J.abilities.tool('screen.py');
    if (!tool) return;
    const t0 = Date.now();
    req.wait.push(new Promise((res) => {
      execFile(J.P.PY, [tool, 'shot', which], { timeout: WAIT, windowsHide: true }, (err, out) => {
        const shot = err ? null : parseShot(out);
        J.log(`look: ${shot ? `a picture of their ${which} screen for the request (${Date.now() - t0} ms)` : `no picture (${err ? String(err.message).slice(0, 80) : 'no answer'})`}`);
        if (err) { restUntil = Date.now() + REST; J.log('look: no pictures for five minutes (that one did not come in time)'); }   // he does not wait 1.3 s in silence again
        if (shot) req.prefix.push(note(shot));
        res();
      });
    }));
  });
  J.look = { screenAsked, pointsAtScreen, parseShot, note };
};
Object.assign(module.exports, { screenAsked, pointsAtScreen, parseShot, note });
