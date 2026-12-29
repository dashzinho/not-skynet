// What is said to the screen, which is the brain (screen/skynet.js, screen/os): the brain itself, a page of
// it, and any number of terminals. Asked before the other local commands:
// "close the claude terminal" would otherwise be "close what is shown", and "open the brain" an app to look for.
//   words(t) -> { skynet: { do, ... } } or null; t as intents.js reads it (small letters, no full stop)
'use strict';
const SHOW = '(?:show(?: me)?|open|bring up|bring back|pull up|put up|give me|get me|let me see|go (?:back )?to|back to)';
const START = '(?:open(?: up)?|start|launch|dock|run|show|bring up|pull up|put up|give|get)(?: me)?(?: up)?';
const END = '(?:close(?: down)?|kill|exit|quit|end|shut(?: down)?|get rid of)';
const A = '(?:(?:the|a|an|my|your|another|one|more|new|second|third|fresh) )*';
const TERM = '(?:(?:power ?shell|git ?bash|bash|cmd|command) terminal|terminal|console|shell|power ?shell|git ?bash|bash|command prompt|command line|cmd)';
const rx = (s) => new RegExp(`^(?:${s})$`);                   // (the whole sentence, whatever stands on either side of a |)

const BRAIN = rx(`(?:${SHOW} (?:just |only )?(?:the |my |your )?|(?:only )?(?:the |my |your ))brain`);
// (the pages go and the heart stays: not "close", which is a window's word, but for the brain it can only mean this)
const HIDE_BRAIN = rx('(?:(?:hide|close|minimi[sz]e|dismiss|clear|put away) (?:the |my |your )?(?:whole )?brain(?: away)?|(?:put|take) (?:the |my |your )?brain away|(?:(?:show|leave|keep) (?:me )?(?:just |only )?|(?:just|only) )(?:the |your )?core)');
const BACK_BRAIN = rx('(?:bring|take|put) (?:the |my |your )?brain back|unhide (?:the |my |your )?brain'), FLIP_BRAIN = rx('toggle (?:the |my |your )?brain');
const AROUND = '(?:the |my |your )?(?:dashboard|home ?screen|status board|side ?(?:info|bars?|panels?)|sides|(?:info|things|stuff) (?:on|at|around) (?:the )?(?:sides?|brain))';
const GLANCE = rx(`${SHOW} ${AROUND}`), GLANCE_OFF = rx(`(?:${END}|hide|clear(?: away)?|put away) ${AROUND}`);
const OWN = rx(`${SHOW} (?:the |my |your )?(?:brain )?(?:page|note|notes) (?:on|about|for) (?:the |my )?(.{2,40})`);          // of the brain, or one of his own
const PAGE = [rx(`(?:${SHOW}|find|look up|search(?: for)?) (?:the |my |your )?(.{2,40}?)(?: page| notes?)? (?:in|from) (?:the |my |your )?brain`),
  rx('(?:search|look in) (?:the |my |your )?brain for (?:the |my )?(.{2,40})')];
// his own hand in the brain: a page or a group is lit where it lies, and nothing opens. (Only with a word for the brain in it: "highlight" is also said of a page he shows)
const CELL = '(?:node|cell|neuron)s?', INSIDE = '(?:in|on|inside|within) (?:the |my |your )?brain', LIT = '(?:highlight|light up|point (?:me )?(?:to|at)|locate|focus on|zoom (?:in )?(?:on|to|into)|fly to|go to|take me to|where(?:\'s| is| are))';
const LIGHT = [rx(`(?:${SHOW}|find|${LIT}) (?:the |my |your )?${CELL} (?:on|about|for|of|called|named) (?:the |my )?(.{2,40}?)(?: ${INSIDE})?`), rx(`(?:${SHOW}|find|${LIT}) (?:the |my |your )?(.{2,40}?) ${CELL}(?: ${INSIDE})?`), rx(`${LIT} (?:the |my |your )?(.{2,40}?) ${INSIDE}`)];
const WAY = rx(`(?:${SHOW} )?(?:how|the (?:path|way|link|connection) (?:from|between)) (?:is |are )?(?:the |my )?(.{2,40}?) (?:and|to|with) (?:the |my )?(.{2,40}?)(?: (?:is |are )?(?:connected|linked|related|tied))? ${INSIDE}`);
const DARK = rx(`stop highlighting(?: (?:it|that|them))?|(?:stop (?:highlighting|lighting)|unhighlight|clear|turn off|remove) (?:the |that |your )?(?:highlight(?:s|ing)?|light(?:s)? ${INSIDE}|${CELL})`);
const TURN = rx('(?:turn|spin|rotate) (?:the |my |your )?brain(?: (?:to the )?(left|right|up|down|around|round))?(?: a (?:bit|little))?'), ZOOM = rx('zoom (in|out)(?: (?:on|of|from|into) (?:the |my |your )?brain)');
// what the brain may read by itself: it only opens the window, the choice is made there by hand
const KNOW = rx(`(?:i want you to |let(?:'s| us) |help (?:you|yourself) )?get to know me(?: (?:a (?:bit|little) )?(?:better|more))?|${SHOW} (?:the )?get to know me(?: window| page)?|${SHOW} (?:me )?what (?:you|the brain|your brain) (?:may|can|is allowed to|are allowed to) read|(?:choose|pick|change) (?:the folders|what|which folders) (?:you|the brain|your brain) (?:may|can) read`);
// the window where they write with him (features/writing)
const WRITE = rx(`(?:let me|i(?:'ll| will| want to| wanna| need to|'d like to| have to)) (?:type(?: (?:to you|it|this|that|instead|it down|to you instead|it instead))?|write (?:to|with) you(?: instead)?)|${SHOW} (?:(?:the|our) conversation|(?:the |our )?(?:chat|conversation) window)|i can(?:'t|not) (?:talk|speak)(?: (?:out loud|aloud|right now|now))?|(?:give|get) me (?:a |the )?(?:line to (?:type|write)(?: in)?|text box)`);
const PAGE_OFF = rx(`(?:${END}|hide) (?:the |my |your )?brain (?:page|window|tab)s?`);
const CLAUDE = rx(`${START} ${A}claude(?: code)?(?: (?:terminal|session|window))?(?: (?:in|for) (.{2,40}))?`);
// (29 Dec 2026: whatever AI they have; no such app is on a PC, so its name alone is enough)
const OTHER = rx(`${START} ${A}(codex|open ?code)(?: (?:terminal|session|window))?(?: (?:in|for) (.{2,40}))?`);
const OPEN = rx(`${START} ${A}(${TERM})(?: window| pane)?(?: (?:with|and (?:start|open|run)) (claude)(?: code)?)?(?: (?:in|for) (.{2,40}))?`);
// (a terminal or a session in it, and where it is: "hide the terminals on your screen")
const SESSION = '(?:terminals?(?: (?:windows?|panes?|sessions?))?|(?<=claude )sessions?)', ON = '(?: (?:on|from) (?:(?:the|your) )?screen)?';
const BACK = rx(`(?:show(?: me)?|bring back|go back to|back to) (?:the |my |your )?(?:claude )?${SESSION}(?: back)?${ON}|bring (?:the |my |your )?(?:claude )?${SESSION} back`);
const CLOSE = rx(`${END} (all )?(?:of )?(?:(?:the|my|your|that|this|these|those) )?(?:(.{2,30}?) )?(terminals?|consoles?|(?:power ?)?shells?|bash|command prompts?|claudes|claude sessions?|claude windows?)(?: windows?| panes?)?( anyway)?`);
const ANYWAY = rx(`${END} (?:it|them|that) anyway`);
const AWAY = rx(`(?:hide|put away|minimi[sz]e|clear away) (?:all )?(?:(?:the|my|your|that|this|these|those) )?(?:claude )?(?:TERM|terminals|claude)(?: windows?| panes?| sessions?)?${ON}|(?:put|take|move) (?:the |my |your )?(?:claude )?(?:TERM|terminals) (?:away|off (?:the |my |your )?screen)`.replace(/TERM/g, TERM));
const BIG = rx('(?:make|put) (?:the |my |your |that |this )?(?:claude )?(terminal|page) (?:full(?: ?(?:screen|size))?|big|bigger)|(?:full ?screen|maximi[sz]e) (?:the |my |your )?(?:claude )?(terminal|page)');
const SMALL = rx('(?:make|put) (?:the |my |your |that |this )?(?:claude )?(terminal|page) (?:small|smaller|normal|back)');

// "claude in chrome", "in a new tab": no project, and not for this screen
const ELSEWHERE = /\b(?:chrome|edge|firefox|brave|opera|safari|browser|tab|window|background|desktop|app|phone|screen|dock)\b/;
// "dock the cloud terminal", "dog another Claude": heard for dock and Claude (25 Dec 2026), only with a word that says a terminal is meant
const HEARD = rx(`(?:dock|docks|do[cgkt]|duck) ((?:me )?${A})(?:claude|cloud|claud|clod|clawed)( (?:code|terminal|session)\\b.*)?`);
const kindOf = (w) => (/bash/.test(w) ? 'bash' : /cmd|command/.test(w) ? 'cmd' : 'powershell');
const place = (s) => String(s || '').replace(/^(?:the|my) /, '').replace(/ (?:folder|project|repo|directory)$/, '').trim();

// "send that to the back", "bring the budget page to the front": a window of the screen itself. Its apps: intents.js
const TO_BACK = '(?:(?:to|at) the (?:very )?back(?: of (?:your|the) (?:screen|space))?|(?:in|into|to) the background)', TO_FRONT = '(?:back )?(?:to|at|into) the (?:very )?(?:front|foreground)(?: of (?:your|the) (?:screen|space))?|forwards?';
const MOVE = rx(`(?:send|push|put|move|bring|pull) (?:back )?(.+?) (?:(${TO_BACK})|${TO_FRONT})`);
const EVERY = rx('(?:all of |all )?(?:it|them|(?:the |my |your |these |those )?(?:docked )?(?:apps|windows|pages))(?: all)?|everything|all'), THE_ONE = rx('it|(?:that|this)(?: (?:one|window|page|chart|graph|picture))?|(?:the|my|your) (?:window|page|one)');
const WINDOW = rx('(?:the |that |this |my |your )?(?:(.{2,40}?) )?(page|chart|graph|window|terminal|briefing|dashboard|overview)');
// { what, back, all } of such a sentence, or null
function depth(t) {
  const m = MOVE.exec(t); if (!m) return null;
  return { what: m[1], back: !!m[2], all: EVERY.test(m[1]) && !/^(?:it|them)$/.test(m[1]) || m[1] === 'them', forward: /forwards?$/.test(t) };
}
function moved(t) {
  const d = depth(t); let m; if (!d || (d.forward && !/page|chart|graph|window|terminal/.test(d.what))) return null;       // ("bring it forward": a meeting)
  if (d.all) return /apps/.test(d.what) ? null : { do: 'depth', back: d.back, all: true };
  if (THE_ONE.test(d.what)) return { do: 'depth', back: d.back };
  return (m = WINDOW.exec(d.what)) ? { do: 'depth', back: d.back, name: m[1] || m[2] } : null;
}

function words(raw) {
  let t = String(raw || '').replace(/^(?:(?:can|could|would) you |please |now |just |and |ok(?:ay)?,? |so |i want you to (?!get to know)|you can )+/, '').replace(/(?:,? (?:please|assistant|for me|(?:right |for )?now|again|for a (?:bit|while|moment)))+$/, ''), m;
  const is = (o) => ({ skynet: o });
  if ((m = HEARD.exec(t)) && (m[2] || /another|new|second|third|more/.test(m[1]))) t = `dock ${m[1]}claude${m[2] || ''}`;
  if ((m = moved(t))) return is(m);
  if (HIDE_BRAIN.test(t)) return is({ do: 'brain', off: true });
  if (FLIP_BRAIN.test(t)) return is({ do: 'brain', flip: true });
  if (BRAIN.test(t) || BACK_BRAIN.test(t)) return is({ do: 'brain' });
  if (DARK.test(t)) return is({ do: 'light', off: true });
  if ((m = TURN.exec(t))) return is({ do: 'turn', way: !m[1] || m[1] === 'round' ? 'around' : m[1] });
  if ((m = ZOOM.exec(t))) return is({ do: 'turn', way: m[1] });
  if ((m = WAY.exec(t))) return is({ do: 'light', name: m[1], to: m[2] });
  for (const p of LIGHT) if ((m = p.exec(t)) && !/^(?:the|my|your|which|it|that|this|these|those|a|an|every|everything|all|some|something|next|last)$/.test(m[1])) return is({ do: 'light', name: m[1] });
  if (GLANCE.test(t)) return is({ do: 'glance' });
  if (GLANCE_OFF.test(t)) return is({ do: 'glance', off: true });
  if (KNOW.test(t)) return is({ do: 'know' });
  if (WRITE.test(t)) return is({ do: 'write' });
  if (PAGE_OFF.test(t)) return is({ do: 'pageoff' });
  if ((m = BIG.exec(t))) return is({ do: 'size', big: true, what: m[1] || m[2] });
  if ((m = SMALL.exec(t))) return is({ do: 'size', big: false, what: m[1] });
  if (AWAY.test(t)) return is({ do: 'away' });
  if (BACK.test(t)) return is({ do: 'back', kind: /claude/.test(t) ? 'claude' : 'powershell' });
  if (ANYWAY.test(t)) return is({ do: 'close', anyway: true });
  if ((m = CLOSE.exec(t))) {
    if (/\b(?:first|second|third|fourth|old|older|oldest|previous|next|wrong|right|left|same)\b/.test(m[2] || '')) return null;         // which one that is, the mind can see
    const which = /\bother\b/.test(m[2] || '') ? 'other' : /\b(?:last|new|newest|latest)\b/.test(m[2] || '') ? 'last' : '', every = /\b(?:both|two|three|every|each)\b/.test(m[2] || '');
    const name = place(String(m[2] || '').replace(/\b(?:claude(?: code)?|power ?shell|git|bash|cmd|command|other|last|new|newest|latest|both|two|three|every|each|one)\b/g, '').replace(/\s+/g, ' '));
    const kind = /claude/.test(t) ? 'claude' : /bash|power ?shell|cmd|command/.test(t) ? kindOf(t) : '';
    return is({ do: 'close', all: which !== 'last' && (!!m[1] || every || /s$/.test(m[3])), ...(which ? { which } : {}), ...(kind ? { kind } : {}), ...(name ? { where: name } : {}), ...(m[4] ? { anyway: true } : {}) });
  }
  // ("open claude" alone is the Claude app, as it always was, and since 25 Dec 2026 so is "dock claude": mind/intents.js)
  if ((m = CLAUDE.exec(t)) && !ELSEWHERE.test(m[1] || '') && (/claude(?: code)? (?:terminal|session|window)|claude code/.test(t) || m[1] || /\b(?:another|new|second|third|more)\b/.test(t))) return is({ do: 'open', kind: 'claude', ...(m[1] ? { where: place(m[1]) } : {}) });
  if ((m = OTHER.exec(t)) && !ELSEWHERE.test(m[2] || '')) return is({ do: 'open', kind: m[1] === 'codex' ? 'codex' : 'opencode', ...(m[2] ? { where: place(m[2]) } : {}) });
  if ((m = OPEN.exec(t)) && !ELSEWHERE.test(m[3] || '')) return is({ do: 'open', kind: m[2] ? 'claude' : kindOf(m[1]), ...(m[3] ? { where: place(m[3]) } : {}) });
  if ((m = OWN.exec(t)) && !/^(?:it|that|this|you|me)$/.test(m[1]) && !ELSEWHERE.test(m[1])) return is({ do: 'page', name: m[1].replace(/ (?:in|from) (?:the |my |your )?brain$/, ''), ...(/\bbrain\b/.test(t) ? {} : { own: true }) });
  for (const p of PAGE) if ((m = p.exec(t)) && !/^(?:(?:it|that|this|everything|something)$|what\b|how\b)/.test(m[1])) return is({ do: 'page', name: m[1] });
  return null;
}
module.exports = { words, depth };
