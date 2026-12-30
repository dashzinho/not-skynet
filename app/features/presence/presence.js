// Being there: deadlines and nudges (lib/local.js Nudger), a greeting when he comes back after a break, and the
// first time in a morning, an offer of the arrival briefing (a plain "yes" runs it). Also the self-check Assistant runs
// a minute after starting.
//
// And the three moments of a day at the PC that an assistant is judged by (2 Dec 2026: "put yourself in the shoes of
// a human that arrives at home after work"), each from what features/presence/homecoming.py gathers out of his own records:
//   the homecoming   back after hours away: not "Welcome back." but what needs them, what was handled, and what
//                    tonight could be for ("homecoming": false turns it off; "homecomingAfter": minutes, 180)
//   how they seem    a short night, a long day, later than usual, "I'm exhausted": a note with their next request,
//                    so the answer is shorter and kinder without a word about why
//   the close        "good night", "I'm done for today": what got done, what moves to tomorrow, the first thing
//                    tomorrow; offered once in the evening when they have not asked ("closeDay": false stops the offer)
'use strict';
const { asKnown } = require('../../core/engine/settings/paths');      // (their name for the assistant, as the built-in phrases have it)
const fs = require('fs');
const path = require('path');
const { unheard } = require('../../core/mind/replies');
const { every } = require('../../core/engine/run/clock');

module.exports = function presence(J) {
  const L = J.L;
  // his instance (settings, instructions, profile, skills, his own abilities) checked whole at start (engine/run/instancecheck.py)
  let instance = [];
  function checkInstance() {
    require('child_process').execFile(J.P.PY, [path.join(J.P.RUNS, 'instancecheck.py'), '--json'], { timeout: 60000, windowsHide: true }, (err, out) => {
      try { instance = JSON.parse(String(out)).problems || []; } catch { instance = []; }
      if (instance.length) J.log(`instance check: ${instance.join('; ')}`);
    });
  }
  const asking = () => !!(J.pendingAsk && J.pendingAsk());       // (a question of his that waits for their yes: nothing is said over it)
  const nudger = new L.Nudger({
    say: (t, o) => J.say(t, o), isSpeaking: J.isSpeaking, isMuted: J.isMuted,
    // his phone, when he cannot be spoken to (features/presence/notify.js)
    present: () => (J.present ? J.present() : true), phone: (t, key) => (J.notifyPhone ? J.notifyPhone(t, { key }) : Promise.resolve(false)), phoneOk: (must) => !!(J.phoneAvailable && J.phoneAvailable(must)), isThinking: () => J.s.thinking || !!(J.helpers && J.helpers.active().length) || Date.now() - (J.s.lastSubmit || 0) < 120e3,   /* (also: mid-conversation, or a helper at work for him) */ log: J.log,
    // a page a nudge's tool has just written: shown now (marked as his own, then touched so the display looks at it again)
    ownPage: (name) => { if (!J.ownPage) return; J.ownPage(name); try { const f = path.join(J.P.DISPLAY, name), now = new Date(); fs.utimesSync(f, now, now); } catch { J.disownPage && J.disownPage(name); } },
    cap: () => { const v = J.settings.nudgesPerDay, n = typeof v === 'number' && Number.isFinite(v) ? v : 3; return Math.max(0, Math.min(12, n)); },
    show: (t) => { J.emit('reply:final'); J.emit('reply', { text: t, final: true }); }, showPage: (name, html) => J.showPage(name, html),
    offer: (text, declined, how) => J.offer(text, 45000, declined, how),
    unheard: () => unheard(J), asking, announce: (t) => { if (J.announce) J.announce(t, 'checks', { phone: false }); },
    checks: () => {
      const p = [];
      const own = !J.socket || J.socket.voice === 'own';           // (his own ears and voice; else core/socket.js)
      if (!own) { /* nothing of them is started */ } else if (!J.ear.proc || J.s.earState === 'offline') p.push('the listener has stopped');
      else {
        if (J.ear.error && /micro/i.test(J.ear.error)) p.push('the microphone is unavailable');
        else if (!J.ear.mic) p.push('no microphone was found');
        if (!J.ear.ready) p.push('the speech model has not loaded');
      }
      if (own && !J.tts.ready) p.push('the voice engine has not started');
      if (!J.sessionUp()) p.push(`${J.harnessDescribe()} is not running`);
      else if (J.harness && J.harness.checks) p.push(...J.harness.checks());
      // (15 Dec 2026: off after three quick failures, mind/front.js, it showed nowhere but one line of the log)
      try { if (J.front && J.front.state().off) p.push('first word is off'); } catch {}
      if (!J.browserExists()) p.push('no browser was found for the display');
      try { fs.accessSync(J.P.DISPLAY, fs.constants.W_OK); } catch { p.push('the display folder is not writable'); }
      if (instance.length) p.push(instance.length === 1 ? `one of my own files has a problem: ${instance[0]}` : `${instance.length} of my own files have problems, the first: ${instance[0]}`);
      return p;
    },
  });
  const briefing = () => fs.existsSync(path.join(J.P.SKILLS, 'arrival-briefing', 'SKILL.md'));
  // ---- what his own records hold (features/presence/homecoming.py: no model, nothing looked up) ----
  const HC = path.join(J.P.PRESENCE, 'homecoming.py');
  const gather = (args) => new Promise((res) => {
    require('child_process').execFile(J.P.PY, [HC, ...args, '--json'], { timeout: 12000, windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } }, (err, out) => {
      try { res(JSON.parse(String(out).trim().split(/\r?\n/).pop())); } catch { res(null); }
    });
  });
  const mindFree = () => J.sessionUp() && (!J.sessionReady || J.sessionReady()) && !J.s.thinking && !J.s.turnOpen;
  const homeAfter = () => { const m = Number(J.settings.homecomingAfter); return Number.isFinite(m) && m >= 30 ? m : 180; };
  const span = (min) => (min < 90 ? `${Math.round(min)} minutes` : `${Math.round(min / 60)} hours`);
  const HOME = (awayMin, facts) => `[They have just come back to the PC after about ${span(awayMin)} away; nobody asked you anything. Welcome them back the way someone who kept things running would, `
    + 'from the facts below only (your own records: look nothing up, read no mail, start no helper). At most three sentences: first what needs them, most pressing first (two things at most); '
    + 'then, in a clause, the most useful thing you found or handled; then, if EVENING is there and nothing pressing stands in its way, one concrete suggestion for tonight that moves that goal '
    + '(a piece of thirty to forty-five minutes, named), leaving the rest of the evening theirs. End with one question only if a next step is really theirs to choose. What is already on their phone '
    + `gets a clause at most. If STATE says to be short: two sentences, no suggestion. If ALSO is there, it is the one thing you bring up yourself, last, in one sentence, `
    + `and it takes the place of the closing question. Never a list, never where the facts come from.]\n${facts}\n`;
  // what the brain did by itself is told once, and "undo that" reaches it from then on (mind/local-actions.js)
  J.on('request:compose', (req) => {
    const m = /^\s*\[/.test(String(req.text || '')) && !req.quiet && /^BRAIN \(([0-9a-f]{40})\.\.([0-9a-f]{40})(,?)/m.exec(String(req.text));
    if (!m) return;
    const told = { since: m[1], until: m[2], at: Date.now() };
    const old = J.P.readObject(J.P.data('groups-told.json'));         // (as 0.50 wrote it: without undo)
    J.P.writeJson(J.P.data('groups-told.json'), { until: m[2], undo: m[3] ? old.undo || (old.since ? old : undefined) : told });
    if (J.undoNote && !m[3]) J.undoNote('groups', 'what I changed in my groups');
  });
  let lastHome = 0;
  // ---- how they seem today: a note with their next request, once per state (and again after three hours) ----
  let seem = { line: '', at: 0, given: '', givenAt: 0, usualEnd: '' }, seemBusy = false;
  function refreshSeem() {
    if (seemBusy) return;
    seemBusy = true;
    gather(['state']).then((s) => { seemBusy = false; if (s) { seem.line = String(s.line || ''); seem.usualEnd = String(s.usual_end || ''); } seem.at = Date.now(); });
  }
  J.on('request:compose', (req) => {
    if (/^\[/.test(String(req.text || '')) || req.quiet) return;           // their own request only
    if (Date.now() - seem.at > 20 * 60e3) refreshSeem();                    // (for the next one: nothing waits for it)
    // (the same state at a later minute is the same state: "it is 23:50, past ..." is not news again at 00:10)
    const key = seem.line.replace(/\d\d:\d\d/g, '').replace(/\d+(?:\.\d+)? hours/g, '');
    if (!seem.line || (key === seem.given && Date.now() - seem.givenAt < 3 * 3600e3)) return;
    seem.given = key; seem.givenAt = Date.now();
    req.prefix.push(`[${seem.line}]`);
  });
  // ---- the close of the day ----
  // "Good night", "I'm done for today", "that's it for tonight", "see you tomorrow": said as a goodbye, alone or with a
  // thanks. "I'm off / out / done for the day" closes the day only from five in the afternoon (said at nine in the
  // morning it means leaving for work).
  const FILL = "(?:(?:ok(?:ay)?|right|so|well|alright|all right|thanks|thank you|hey assistant|assistant|i think|anyway)[, ]+)*";
  const TAIL = "(?:[, ]+(?:then|now|thanks|thank you|assistant|everyone|for now))*[.!]*$";
  const CLOSE_RX = new RegExp(`^${FILL}(?:good ?night|night night|i(?:'m| am) (?:going|off|heading) to (?:bed|sleep)(?: now| soon)?|(?:that(?:'s| is)|that will be|that'll be) (?:it|all|enough) for (?:today|tonight)|let(?:'s| us) (?:close|wrap up|end|finish) the day|(?:close|wrap up|end) (?:the|my) day|(?:i(?:'m| am) )?calling it a (?:day|night)|let(?:'s| us) call it a (?:day|night)|(?:it(?:'s| is) )?time for bed|bed ?time|see you tomorrow|i(?:'m| am) logging off|${FILL}good ?night)${TAIL}`, 'i');
  const LEAVING_RX = new RegExp(`^${FILL}i(?:'m| am) (?:done|finished|off|out) for (?:today|tonight|the day|the night)${TAIL}`, 'i');
  const isClose = (t, hour = new Date().getHours()) => CLOSE_RX.test(t) || (LEAVING_RX.test(t) && (hour >= 17 || hour < 5 || /tonight|the night/i.test(t)));
  // their evening, asked about as a whole (not "what should I do tonight about the tap", not "don't plan my evening")
  const EVENING_RX = new RegExp(`^${FILL}(?:can you |could you |please |help me )?(?:plan (?:my|the|this) evening|plan tonight|what (?:should|could|shall|can) (?:i|we) do (?:tonight|this evening)|how (?:should|could|shall) i (?:spend|use) (?:my|the|this) evening|what(?:'s| is) the plan for (?:tonight|this evening)|any ideas for tonight)(?: for me| with me| please)?$`, 'i');
  const dayKey = () => new Date(Date.now() - 5 * 3600e3).toLocaleDateString('sv-SE');     // (a night past midnight belongs to the day before)
  const CLOSED = J.P.data('day-close.json');
  const closeState = () => { try { const v = JSON.parse(fs.readFileSync(CLOSED, 'utf8')); return v && v.day === dayKey() ? v : {}; } catch { return {}; } };
  const closeMark = (k) => { try { fs.writeFileSync(CLOSED, JSON.stringify({ ...closeState(), day: dayKey(), [k]: Date.now() })); } catch {} };
  J.on('request:compose', (req) => {
    const t = asKnown(String(req.text || '')).trim();
    if (/^\[/.test(t) || req.quiet) return;
    if (isClose(t)) {
      closeMark('closed');
      req.wait.push(gather(['close']).then((c) => {
        if (!c || !c.text) return;
        req.prefix.push('[Close of day: they are stopping for today. From your own records only (look nothing up, start no helper): in at most three sentences say what got done today (theirs first, yours in a clause), '
          + 'what moves to tomorrow, and the first thing tomorrow. Then ask once whether there is anything they want ready or want to be reminded of in the morning; what they answer becomes a reminder, a deadline or an item on your plan straight away. '
          + `If STATE says to be short: two sentences and the question. End warmly, in your own way, and start nothing new tonight.]\n${c.text}\n`);
      }));
    } else if (EVENING_RX.test(t.replace(/[.?!]+$/, ''))) {
      req.wait.push(gather(['back', '--away', '0']).then((b) => {
        if (!b || !b.text) return;
        req.prefix.push('[Their evening, from your own records. Propose a plan in at most three sentences: what cannot wait first, then one piece of thirty to forty-five minutes on the goal under EVENING, named, and the rest of the evening theirs. '
          + `If COMING shows nothing for tonight and the calendar was not read today, look at tonight's calendar first. If STATE says to be short, propose rest and one small thing.]\n${b.text}\n`);
      }));
    }
  });
  // offered once, in the evening, when they are still there and have not closed it themselves
  function closeOffer() {
    if (J.settings.closeDay === false || J.settings.runsOff === true) return;
    const st = closeState();
    if (st.closed || st.offered) return;
    const now = new Date(), mins = (now.getHours() < 5 ? now.getHours() + 24 : now.getHours()) * 60 + now.getMinutes();
    const m = /^(\d\d):(\d\d)$/.exec(seem.usualEnd || '');
    const usual = m ? ((+m[1] < 5 ? +m[1] + 24 : +m[1]) * 60 + +m[2]) : 23 * 60 + 15;
    const from = Math.max(21 * 60, Math.min(23 * 60 + 45, usual - 45));
    if (mins < from || mins > from + 120) return;
    if (Date.now() - seem.at > 30 * 60e3) refreshSeem();
    // only on a day they talked to him, in a pause (ten minutes since the last request), never over a film, a game or a call
    const last = J.s.lastSubmit || 0;
    if (new Date(last - 5 * 3600e3).toLocaleDateString('sv-SE') !== dayKey() || Date.now() - last < 10 * 60e3) return;
    if (!(J.present ? J.present() : true) || L.busyNow() || L.isQuiet() || J.isMuted() || J.isSpeaking() || !mindFree() || J.s.earState !== 'standby') return;
    if (asking() || (J.helpers && J.helpers.active().length)) return;
    if (Date.now() - (nudger.lastNudge || 0) < 5 * 60e3) return;           // (never on the heels of another remark or offer)
    if (J.say('Before you stop for today: want to close the day?', { interrupt: false }) === false) return;
    nudger.lastNudge = Date.now();
    closeMark('offered');
    J.offer('Close the day.');
    J.log('close of day: offered');
  }
  function plainArrival(awayMin, firstToday) {
    nudger.greet(awayMin, firstToday);
    const h = new Date().getHours();
    if (!(firstToday && h >= 5 && h < 23 && briefing() && !L.busyNow() && !L.isQuiet())) return;
    // once a day: the file holds the day it was offered or started (the mind writes it too when he asks for it himself)
    const mark = J.P.data('briefing-offered.txt'), today = new Date().toLocaleDateString('sv-SE');
    try { if (fs.readFileSync(mark, 'utf8').trim().slice(0, 10) === today) return; } catch {}
    // (15 Dec 2026: not started by itself while the mind's usage limit is reached, features/models/usage.js: it is offered
    // below instead, and a yes gets the line that says when the limit is over)
    if (J.settings.autoBriefing === true && J.settings.runsOff !== true && J.sessionUp() && !J.s.thinking && !J.s.turnOpen && !(J.usage && J.usage.out())) {
      // "autoBriefing": he asks for it every day he sits down (1 Dec 2026: on nine days of ten), so it is started
      // for him as he arrives, without the question
      try { fs.writeFileSync(mark, today); } catch {}
      J.log('briefing: started by itself (he has just arrived, first time today)');
      // (muted: it is built and shown all the same, he reads it. And if he asked for something in these four
      // seconds, his request goes first and this waits for its end.)
      const facts = arrivalFacts ? ` What your own records hold since they were last here (the briefing leads with what needs them from this; after five in the afternoon it is the evening edition, as the skill says):\n${arrivalFacts}\n` : '';
      const go = (tries) => {
        if ((J.s.thinking || J.s.turnOpen) && tries > 0) { setTimeout(() => go(tries - 1), 15000); return; }
        if (arrivalFacts && J.keptTold) J.keptTold(arrivalFacts);       // (only now that it is really sent, and only what these facts hold)
        J.sendRequest(`[They have just sat down at the PC for the first time today. Without being asked: run your arrival-briefing skill now, in its helper as the skill says, and present it when it is ready. One short line first that it is on its way.${facts}]`);
      };
      setTimeout(() => go(8), 4000);
      return;
    }
    if (h < 12 || J.settings.autoBriefing !== undefined) {
      setTimeout(() => { if (!asking() && J.say(h < 12 ? 'Want your morning briefing?' : 'Want your briefing?', { interrupt: false })) { J.offer('Give me my arrival briefing.'); try { fs.writeFileSync(mark, today); } catch {} } }, 2500);
    }
  }
  let arrivalFacts = '';
  // ---- his own health, on their return (15 Dec 2026) ----
  // The login ran out while they were away and the routines after it did not run: that is said on their return by
  // the app itself, as the fact features/presence/homecoming.py reads from the record of repairs, not left to the mind (which
  // cannot work then) and not held back because they were away less than a homecoming asks for. Once per outage (the
  // file holds which one was told, across a restart), not if they have heard "my login has expired" during it
  // (mind/replies.js), and between 8 and 22 only; the plain welcome is in it, so nothing else is said on top.
  const HEALTH_TOLD = J.P.data('health-told.json');
  const healthRecent = () => { try { return Date.now() - fs.statSync(J.P.data('heal.jsonl')).mtimeMs < 24 * 3600e3; } catch { return false; } };
  function sayHealth(hl) {
    if (!hl || !hl.line || !hl.key) return false;
    const hr = new Date().getHours();
    if (hr < 8 || hr >= 22 || L.busyNow() || L.isQuiet() || J.isMuted() || J.isSpeaking() || J.s.thinking || J.s.turnOpen || J.s.earState !== 'standby') return false;
    let told = 0; try { told = Number(JSON.parse(fs.readFileSync(HEALTH_TOLD, 'utf8')).key) || 0; } catch {}
    if (told === hl.key) return false;
    const mark = () => { try { fs.writeFileSync(HEALTH_TOLD, JSON.stringify({ key: hl.key, kind: String(hl.kind || ''), at: Math.round(Date.now() / 1000) })); } catch {} };
    if (J.mindFailure && J.mindFailure.told(hl.kind) >= hl.key * 1000) { mark(); return false; }      // (heard already, during this outage)
    if (J.say(`Welcome back. ${String(hl.line).replace(/\s+/g, ' ').slice(0, 200)}${hl.kind === 'auth' ? ' It needs renewing before I can think again.' : ''}`, { interrupt: false }) === false) return false;
    mark();
    if (J.mindFailure) J.mindFailure.mark(hl.kind);             // (what waited to be said of it is not said too)
    nudger.lastNudge = Date.now();
    J.log(`homecoming: his own health told (${String(hl.kind || '')}), once for this outage`);
    return true;
  }
  // will the briefing start by itself on this arrival (then it carries the homecoming: never both)
  const briefingStarts = (firstToday) => {
    const h = new Date().getHours();
    if (!(firstToday && h >= 5 && h < 23 && briefing() && J.settings.autoBriefing === true && J.settings.runsOff !== true)) return false;
    try { if (fs.readFileSync(J.P.data('briefing-offered.txt'), 'utf8').trim().slice(0, 10) === new Date().toLocaleDateString('sv-SE')) return false; } catch {}
    return true;
  };
  // (their first arrival of the day while he sleeps, as told: it is kept for when they wake him)
  let slept = 0;
  J.on('woken', () => { const away = slept; slept = 0; if (away) setTimeout(() => plainArrival(away, true), 5000); });
  const presence = new L.Presence((awayMin, firstToday) => {
    refreshSeem();
    if (J.idleMode && J.idleMode.told()) { if (firstToday) slept = awayMin; return; }
    arrivalFacts = '';
    const h = new Date().getHours();
    const long = J.settings.homecoming !== false && awayMin >= homeAfter() && h >= 6 && !L.busyNow() && !L.isQuiet();
    if (!long) {
      if (h < 8 || h >= 22 || !healthRecent()) { plainArrival(awayMin, firstToday); return; }
      gather(['health']).then((hl) => { if (!sayHealth(hl)) plainArrival(awayMin, firstToday); });
      return;
    }
    gather(['back', '--away', String(Math.round(awayMin))]).then((b) => {
      const text = b && b.text ? String(b.text) : '';
      if (sayHealth(b && b.health)) return;                      // (the mind cannot work then: no welcome is asked of it)
      // (what a scheduled task kept for a pause is in these facts: it is not told a second time)
      if (briefingStarts(firstToday)) { arrivalFacts = text; plainArrival(awayMin, firstToday); return; }
      // nothing happened and nothing waits: a greeting is the whole of it, and no model is asked. Nor when they have
      // already begun to talk to him, or a helper is at work for them: their sentence comes first, never a welcome under it.
      const calm = mindFree() && !J.isSpeaking() && J.s.earState === 'standby' && Date.now() - (J.s.lastSubmit || 0) > 120e3 && !(J.helpers && J.helpers.active().length);
      // (nor a welcome asked of a mind at its usage limit, features/models/usage.js: the plain greeting, and what was kept stays kept)
      if (!b || !b.worth || !calm || L.busyNow() || Date.now() - lastHome < 2 * 3600e3 || (J.usage && J.usage.out())) { plainArrival(awayMin, firstToday); return; }
      lastHome = Date.now();
      nudger.lastNudge = Date.now();
      if (J.keptTold) J.keptTold(text);
      // (the desk is in what he is about to say: it is not offered again today)
      if (/^(?:STILL )?WAITING \([^(]*on their desk|^ALSO: desk /m.test(text)) require('child_process').execFile(J.P.PY, [path.join(J.P.MIND, 'desk.py'), 'later'], { windowsHide: true, timeout: 10000 }, () => {});
      J.log(`homecoming: after ${Math.round(awayMin)} min away (${b.found || 0} found, ${b.waiting || 0} waiting)`);
      J.sendRequest(HOME(awayMin, text));
    });
  });
  J.on('boot', () => {
    every(J, 'nudge', 60, () => nudger.tick());
    checkInstance();
    every(J, 'presence', 10, () => presence.tick());
    every(J, 'close of day', 60, () => closeOffer());
    if (!process.env.NOTSKYNET_HUD_NO_EAR && !process.env.NOTSKYNET_HUD_NO_TERM) setTimeout(() => nudger.selfCheck(1), 45000);
  });
  J.nudger = nudger;
  J.homecoming = { CLOSE_RX, EVENING_RX, isClose, note: HOME, seem: () => seem, closeOffer, closeState, sayHealth };
  J.instanceProblems = () => instance;
};
