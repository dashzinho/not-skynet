// Instant actions found by the local layer (engine/run/local.js localIntent) that need no model at all: feedback, display
// commands, quick answers (time, date), switching harness or model by voice, the weather and markets from the
// prefetch cache, quiet mode, his own voice muted or back, and tools (volume, media, windows, apps, reminders).
'use strict';

module.exports = function localActions(J) {
  const L = J.L, STATUS = require('../../features/screen/status');
  // what can be taken back is noted as it is done (app/features/abilities/pc/undo.py); "undo that" takes the newest back
  const UNDO = () => J.abilities.tool('undo.py');
  function undoNote(kind, what, data) {
    const u = UNDO();
    if (u) require('child_process').execFile(J.P.PY, [u, 'note', kind, what, JSON.stringify(data || {})], { windowsHide: true, timeout: 8000 }, () => {});
  }
  J.undoNote = undoNote;
  // What the app is looking up by itself, by its command ("what's on today?" may read the calendar anew, for seconds). It is work like any
  // other: he shows it and says it, a stop or a "wait" is for it too, and the same asked again meanwhile is the one look.
  const looks = new Map();
  J.localLooking = () => [...looks.values()].map((l) => l.text).pop() || '';
  if (J.on) J.on('cancelled', () => looks.clear());
  // what he was looking up is not said any more. tell: the mind hears what it was, with their next words
  J.dropLooking = (tell) => { const text = J.localLooking(); looks.clear(); if (text && tell) did = { text, dropped: true, at: Date.now() }; };
  const looksUp = (li) => li.speakOut && require('path').dirname(li.run[0]) === J.P.PRESENCE;      // (the folder of what is read for them; what does something is no look)
  function look(key, text) {
    const l = { text: String(text) }, tool = { name: 'Bash', input: { command: key } };
    looks.set(key, l);
    J.setThinking(true);
    setTimeout(() => {
      if (looks.get(key) !== l || (J.isSpeaking && J.isSpeaking()) || L.isQuiet() || (J.isMuted && J.isMuted()) || !STATUS.startLine(tool.name, tool.input)) return;
      l.told = J.say(L.ack('working', text, tool), { interrupt: false, wait: true }) !== false;
    }, 1500).unref?.();
    // -> is it still wanted? (asked when it is back: 'after' the line that said he looks, which is not cut off)
    return () => { const mine = looks.get(key) === l; if (mine) { looks.delete(key); if (!looks.size && !J.s.turnOpen) J.setThinking(false); } return mine && (l.told ? 'after' : 'now'); };
  }
  // what the brain changed in its groups, taken back: what they were told of today, else the last night (python -m brain
  // undo --groups). What they said of a group themselves stays, and no page is touched
  function groupsBack() {
    if (!J.P.SHARED) { J.say('I keep no groups here.', { interrupt: true }); return; }
    const mark = J.P.readObject(J.P.data('groups-told.json')), told = mark.undo || mark, lately = told.since && Date.now() - told.at < 24 * 3600e3;
    require('child_process').execFile(J.P.PY, ['-m', 'brain', 'undo', '--groups', ...(lately ? [`${told.since}..${told.until}`] : []), '--as', 'app'], { cwd: J.P.SHARED_CODE, windowsHide: true, timeout: 60000,
      env: { ...process.env, BRAIN_HOME: J.P.KNOWLEDGE, PYTHONUTF8: '1' } }, (err, out) => {
      const line = String(out || '').trim().split(/\r?\n/).pop();
      J.log(`undo: groups -> ${err ? 'not done' : 'done'}`);
      J.say(line || "Sorry, I couldn't undo that.", { interrupt: true });
    });
  }
  // What the app did by itself is told to his mind with the next request ("remind me in twenty minutes", then "no, make it forty": "forty what?").
  let did = null;                    // { text, out, at } (dropped: it was still being looked up)
  if (J.on) J.on('request:compose', (req) => {
    const d = did; did = null;
    if (!d || req.quiet || String(req.text || '').startsWith('[') || Date.now() - d.at > 5 * 60e3) { if (d && (req.quiet || String(req.text || '').startsWith('['))) did = d; return; }
    req.prefix.push(d.dropped ? `[Just before, they asked "${d.text.replace(/["\[\]]/g, '').slice(0, 160)}". The app was still looking it up and has dropped it. A correction now is of that; if what they say is something else, this is still to be answered.]` : `[Just before, the app itself did what was asked with "${d.text.replace(/["\[\]]/g, '').slice(0, 160)}"${d.out ? ` (${d.out})` : ''}. A correction now is of that.]`);
  });
  let undoStale = 0;
  // spoken: the request was said, not typed or tapped (mind/requests.js)
  function runLocal(li, text, spoken) {
    J.brain.logTurn('user', text);
    // a focus block (features/presence/focus.js); with none running, "how long left?" is the mind's to answer
    if (li.focus) { const line = J.focus ? J.focus.hear(li.focus) : ''; if (line) J.say(line, { interrupt: true }); else J.sendRequest(text); return; }
    if (li.undo === 'groups') { groupsBack(); return; }
    if (li.undo) {
      const u = UNDO();
      // "undo it" with nothing held back a moment ago is as often about something the mind was talking of
      if (!u || (li.undo === 'force' && Date.now() - undoStale > 60e3)) { J.sendRequest(text); return; }
      require('child_process').execFile(J.P.PY, [u, li.undo === 'force' ? 'force' : 'last', '--json', ...(li.undo !== 'force' && J.s.askedAt ? ['--since', String(J.s.askedAt / 1000)] : [])], { windowsHide: true, timeout: 30000 }, (err, out) => {
        let o = null;
        try { o = JSON.parse(String(out).trim().split(/\r?\n/).pop()); } catch {}
        if (!o) { J.log(`undo failed: ${err ? err.message : 'no answer'}`); J.say("Sorry, I couldn't undo that.", { interrupt: true }); return; }
        undoStale = o.stale ? Date.now() : 0;
        // nothing noted by the tools: it may be something the mind did by other means, and it knows what
        if (o.none) {
          J.log('undo: nothing noted; the mind is asked');
          J.setThinking(true);
          const app = did && did.at >= (J.s.askedAt || 0) - 1000 ? ` What they asked for last the app itself did: "${did.text.replace(/["\[\]]/g, '').slice(0, 160)}"${did.out ? ` (${did.out})` : ''}.` : '';
          J.sendRequest(`[Nothing your tools did since what they last asked for is noted as reversible (undo.py list has what was before that). If you yourself just did something that you can put back, put it back and say so in a few words; if it cannot be taken back, say that plainly; if you did nothing, say there is nothing to undo.${app}] ${text}`);
          return;
        }
        if (o.groups) { groupsBack(); return; }
        if (o.display) { const ok = J.displayCommand(o.display); J.log(`undo: display ${o.display} -> ${ok ? 'done' : 'nothing'}`); if (!ok) J.say('That page is gone.', { interrupt: true }); return; }
        J.log(`undo: ${o.ok ? 'done' : 'not done'}: ${o.say}`);
        J.say(o.say || (o.ok ? 'Undone.' : "I couldn't undo that."), { interrupt: true });
      });
      return;
    }
    if (li.feedback) {
      J.feedbackLog(li.feedback, text);
      J.log(`feedback: ${li.feedback}`);
      J.say(/good/.test(li.feedback) ? 'Thanks.' : 'Noted. I will fix that.', { interrupt: true });
      return;
    }
    // his own voice, muted or back (26 Dec 2026: muted, nothing they could say lifted it). At once, without a question,
    // and only when they said it: the same words typed, posted by a program or "tapped" change nothing (a page he
    // shows can post a tap with nobody there, screen/display.js). By touch: the orb's menu and the switch.
    if (li.selfMute && li.pcmode === 'idle') {          // both in one breath: his line first, and "wake up" takes both back
      J.say(J.pcmode.set('idle', { muted: !!spoken && !J.isMuted() }), { interrupt: true });
      return;
    }
    if (li.selfMute !== undefined) {
      if (!spoken) { J.log(`mute: left as it is ("${li.selfMute ? 'mute' : 'unmute'}" was not said)`); return; }
      if (!li.selfMute && !J.isMuted()) { J.say("I'm not muted.", { interrupt: true }); return; }
      J.setMuted(li.selfMute, 'said');
      if (!li.selfMute) J.say('Unmuted.', { interrupt: true });
      return;
    }
    if (li.display) {
      // display commands act at once and silently; a page that cannot be found by name goes to the harness instead
      const ok = J.displayCommand(li.display === 'hide' ? 'hide?' : li.display, li.arg) || (li.display === 'hide' && J.skynet.closePage());
      if (ok && li.display === 'hide') undoNote('display', 'the page I closed', { cmd: 'show' });
      J.log(`display command: ${li.display}${li.arg ? ' ' + li.arg : ''} -> ${ok ? 'done' : li.display === 'hide' ? 'nothing of mine was showing: asked of the mind' : 'nothing to show'}`);
      // (nothing of his own to close: what they want closed is something else, and the conversation can see what)
      if (!ok && li.display === 'hide') { J.sendRequest(text); return; }
      if (!ok && li.display === 'find' && J.skynet.on()) { J.skynet.run({ do: 'page', name: li.arg }, text); return; }      // (none of his by that name: one of the brain's)
      if (!ok && (li.display === 'find' || li.display === 'more')) { J.sendRequest(text); return; }
      // (16 Dec 2026: "next tab", "page down", "scroll down" with nothing of his showing are about what is in front of
      // them: the screen pilot's when it takes them, else the conversation's. They used to end here in silence.)
      if (!ok && (li.display === 'scroll' || li.display === 'next' || li.display === 'prev')) {
        // (a bare "scroll down" names no place because the page in front is meant: said so, the pilot takes it)
        const words = li.display === 'scroll' ? `${text.replace(/[\s.!]+$/, '')} in the page` : text;
        if (!(J.pilot && J.pilot.fits(words, '') && J.pilot.start(words))) J.sendRequest(text);
        return;
      }
      if (!ok && li.display === 'show') J.say('There is nothing to show yet.', { interrupt: true });
      // (26 Dec 2026, a week of logs: four spoken requests for his screen were done without a sound, and with the
      // screen out of sight nothing said they had been heard. Their choice: a short note from the listener, which
      // plays his chimes; no words, nothing when it was typed or tapped, and never while his voice is muted.)
      if (ok && spoken && !J.isMuted()) J.tellEar('chime done');
      return;
    }
    if (li.speak) { J.log(`local answer: ${li.speak}`); J.say(li.speak, { interrupt: true }); return; }
    if (li.presence) {
      // a part that is still loading is what he should hear ("my mind is still starting"), not "I'm here"; his voice
      // alone is no reason not to be there: the lighter one is speaking
      const w = J.running && J.running.waitingOn && J.running.waitingOn();
      if ((!w || w.part === 'voice') && li.presence === 'here' && J.catchUp && J.catchUp('called')) { J.log('local answer (is he there): hello, and what is new'); return; }
      const line = w && w.part === 'voice' ? require('../../features/voice/phrasing').AWAKE.voice : (J.running && J.running.say()) || L.ack(li.presence);
      J.log(`local answer (is he there): ${line}`); J.say(line, { interrupt: true });
      return;
    }
    if (li.restart) {
      // in the middle of something (a request, a background helper): the mind decides, it knows what would be lost
      if (J.helpers) J.helpers.scan();
      if (J.s.thinking || J.s.turnOpen || (J.helpers && J.helpers.active().length) || (J.jobsRunning && J.jobsRunning() > 0)) { J.sendRequest(text); return; }
      J.log('local action: restart (he asked)');
      J.say(L.ack('restart'), { interrupt: true });
      require('child_process').execFile('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', require('path').join(J.P.RUNS, 'restart.ps1')],
        { windowsHide: true }, (err) => {           // it did not start: he was told it would, so he is told it did not
          if (!err) return;
          J.log(`restart failed: ${String(err.message).slice(0, 160)}`);
          J.say("Sorry, the restart didn't start. I'm still here.", { interrupt: false });
        });
      return;
    }
    if (li.fullLocal === 'which') { J.say(J.fullLocal.line(), { interrupt: true }); return; }
    if (li.fullLocal) {
      const to = li.fullLocal === 'on';
      // (starting the model's server can take seconds: said before, and what came of it after)
      if (to && !J.fullLocal.on()) J.say('Moving onto this PC.', { interrupt: true });
      J.fullLocal.set(to, (why) => J.say(why || (to ? `Done. My first answer will take a little longer.${(J.workers && J.workers.active && J.workers.active().length) || (J.side && J.side.active && J.side.active()) ? ' A job that was already running finishes on the model it started with.' : ''}` : 'Back to how it was. Give me a few seconds.'), { interrupt: false }));
      return;
    }
    if (li.switchTo) {
      // "use OpenCode", "back to Claude": a harness, or a provider or model inside one
      const r = J.resolveHarness(li.switchTo);
      if (!r) { J.sendRequest(text); return; }
      if (r.option && r.available === false) { J.say(r.why || `${r.label} is not set up yet.`, { interrupt: true }); return; }
      const res = J.switchTo(li.switchTo);
      if (!res.changed) { J.say(`I'm already on ${res.label}.`, { interrupt: true }); return; }
      J.say(`Switching to ${res.label}. Give me a few seconds.`, { interrupt: true });
      return;
    }
    if (li.cached) {
      // from the prefetch cache when it is fresh; otherwise the tool runs now (still no model round trip)
      const answer = (e, how, when) => {
        if (!e || !e.say) { J.log(`${li.cached}: no answer from the tool; handing to the harness`); J.sendRequest(text); return; }
        J.log(`${li.cached} (${how}): ${e.say}`);
        J.say(e.say, { interrupt: when !== 'after' });
        if (e && e.page && J.ownPage) J.ownPage(e.page);   // a page of Assistant's own: shown at once
        J.prefetch.show(e, J.P.DISPLAY);
      };
      const c = J.prefetch.fresh(li.cached);
      if (c) return answer(c, `cached ${Math.round((Date.now() - c.at) / 60000)} min ago`);
      const j = J.prefetch.job(li.cached);
      if (!j) { J.sendRequest(text); return; }
      const key = `/${j.tool}`;                       // (two asked at once: the second found the tool running, and went to the mind beside the first)
      if (looks.has(key)) return;
      const wanted = look(key, text);
      J.prefetch.run(j, (err, e) => { const when = wanted(); if (when) answer(err ? null : e, 'fetched now', when); });
      return;
    }
    if (li.voice) {
      const k = J.findVoice && J.findVoice(li.voice.replace(/^your /, ''));
      if (!k) { J.sendRequest(text); return; }     // not one of his: the mind answers
      J.setVoice(k);
      J.say(J.switchLine(k), { interrupt: true });   // already in the new voice
      return;
    }
    // "continue" while a presentation is paused means the presentation, not the music
    if (li.cat === 'media' && /^(?:continue|resume|keep going)\b/i.test(String(text).trim()) && J.agenda && J.agenda() && J.resumeAgenda()) return;
    if (li.agenda) {                                 // nothing paused: "what's next?" is his calendar, the rest the mind's
      if (J.resumeAgenda && J.resumeAgenda()) return;
      if (!li.alt) { J.sendRequest(text); return; }
      li = li.alt;
    }
    if (li.stage != null) {
      // (switched off, it may be up for Settings this once, screen/desktop.js: then it can be put away again)
      if (!J.stage || (J.settings.stage === false && !(J.stage.once && J.stage.once()))) { J.say('My screen is off in settings.', { interrupt: true }); return; }
      J.stage.show(li.stage);
      J.say(li.stage ? ['Back on my screen.', 'Here I am.'][Math.floor(Math.random() * 2)] : ['All yours.', "It's yours. Say take the screen when you want me back."][Math.floor(Math.random() * 2)], { interrupt: true });
      return;
    }
    if (li.skynet) { J.skynet.run(li.skynet, text); return; }
    if (li.terminal) { J.skynet.run(li.terminal === 'close' ? { do: /\bhide\b/i.test(text) ? 'away' : 'close' } : { do: 'open', kind: li.terminal === 'claude' ? 'claude' : li.shell || 'powershell' }, text); return; }
    if (li.routine) {        // one of what runs by itself, by its name; a name that is none of them goes to the mind
      if (li.routine.all && J.runs) { J.say(J.runs.change('all', li.routine.to) || (li.routine.to === 'off' ? 'Everything that runs by itself is off. Your own reminders still come.' : 'My routines are back on.'), { interrupt: true }); return; }
      const it = J.runs && J.runs.find(li.routine.name);
      if (!it) { J.sendRequest(text); return; }
      const not = J.runs.change(it.id, li.routine.to);
      J.say(not || (li.routine.to === 'on' || li.routine.to === 'off' ? `${it.name} is ${li.routine.to}.` : `${it.name}: ${J.runs.list().find((r) => r.id === it.id).when}.`), { interrupt: true });
      return;
    }
    if (li.settings) {       // on the brain's screen; where that came up for it, the way back is said
      const up = J.openSettings ? J.openSettings(li.at || '') : '';
      J.say(up === 'off' ? 'Settings are open. The brain is up for them only: say give me the screen back when you are done.' : up ? 'Settings are open, on the brain. Say give me the screen back when you are done.' : ['Here are my settings.', 'Settings are open.'][Math.floor(Math.random() * 2)], { interrupt: true });
      return;
    }
    if (li.helpers) {
      J.helpers.scan();
      if (!J.helpers.list().length && !(J.workers && J.workers.active().length) && !(J.turn && J.turn.currentTool && J.turn.currentTool())) { J.sendRequest(text); return; }     // nothing at work: the mind answers
      if (J.helpers.list().length || (J.workers && J.workers.active().length)) J.helpers.show();
      J.say(J.helpers.say(), { interrupt: true });
      return;
    }
    if (li.voices) { J.say(J.voiceNames(), { interrupt: true }); return; }
    if (li.mic !== undefined) { if (J.setMic) J.say(J.setMic(li.mic).say, { interrupt: true }); return; }
    if (li.talk) { if (J.setTalk) J.say(J.setTalk(li.talk).say, { interrupt: true }); return; }
    if (li.pcmode === 'which') { J.say(J.pcmode ? J.pcmode.describe() : "I'm in automatic mode.", { interrupt: true }); return; }
    if (li.pcmode) { const l = J.pcmode && J.pcmode.set(li.pcmode); if (l) J.say(l, { interrupt: true }); return; }
    if (li.quiet !== undefined) { L.setQuiet(li.quiet, li.minutes); J.log(`quiet mode ${li.quiet ? 'on' : 'off'}`); J.say(L.ack(li.cat), { interrupt: true }); return; }
    if (looksUp(li) && looks.has(li.run.join(' '))) { J.log(`already looking: ${li.run.slice(1).join(' ')}`); return; }
    if (li.also) J.skynet.ask(li.also);                // ("bring everything to the front": the windows of the screen, beside the apps)
    if (li.page && J.ownPage) J.ownPage(li.page);      // the page it writes is shown at once, with its line
    const wanted = looksUp(li) ? look(li.run.join(' '), text) : () => 'now';
    L.runPy(li.run, (err, out) => {
      const when = wanted();
      if (!when) { if (li.page && J.disownPage) J.disownPage(li.page); J.log(`local action: ${li.run.slice(1).join(' ')}: back after they stopped it, not said`); return; }
      if (err && li.page && J.disownPage) J.disownPage(li.page);
      if (err) { J.log(`local action failed (${li.run.slice(1).join(' ')}): ${out || err.message}; handing to the harness`); J.sendRequest(text); return; }
      J.log(`local action: ${li.run.slice(1).join(' ')} -> ${out}`);
      did = { text: String(text), out: li.cat === 'remind' ? String(out || '').replace(/[\s\[\]"]+/g, ' ').trim().slice(0, 80) : '', at: Date.now() };
      // (with its time, as it was understood: "twenty" for "thirty" is noticed now and not when the bread is black)
      const due = li.cat === 'remind' && /^--(in|at) (\d+)(.*)$/.exec(li.run.slice(-2).join(' '));
      const line = li.speakOut ? L.spokenOutput(out, li.lines) : !due ? '' : due[1] === 'at' ? `I'll remind you at ${due[2]}${due[3]}.`
        : `I'll remind you in ${due[2]} ${{ s: 'second', m: 'minute', h: 'hour' }[due[3]] || 'minute'}${due[2] === '1' ? '' : 's'}.`;
      if (li.shortcut) J.log(`instant command: ${li.shortcut}`);
      J.say(line || L.ack(li.cat, text), { interrupt: when !== 'after' });
    });
  }
  J.runLocal = runLocal;
};
