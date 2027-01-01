// The desktop side: the orb (desktop/orb.pyw), the pop-up window (desktop/popup.pyw), the tray (desktop/tray.pyw),
// the activity watcher (features/presence/activity.py), the main window on demand, and what the orb asks every few
// milliseconds. Also what he is doing right now (J.contextLine, J.fullScreenNow).
'use strict';
const fs = require('fs');
const path = require('path');
const { spawn, execFile } = require('child_process');

module.exports = function desktop(J) {
  // the end of a window's own log (state/logs/stage.log, state/logs/popup.log): why it stopped, for the repair record
  const tailOf = (name) => { try { return fs.readFileSync(J.P.data(name), 'utf8').trim().split(/\r?\n/).slice(-3).join(' | ').slice(-400); } catch { return ''; } };
  J.logTail = tailOf;
  const L = J.L, settings = J.settings;
  // (wherever Windows is installed: the same folders install.ps1 looks in)
  const PF = [process.env['ProgramFiles(x86)'], process.env.ProgramFiles, process.env.LOCALAPPDATA].filter(Boolean);
  const BROWSERS = [...PF.map((d) => path.join(d, 'Microsoft', 'Edge', 'Application', 'msedge.exe')), ...PF.map((d) => path.join(d, 'Google', 'Chrome', 'Application', 'chrome.exe'))];
  const browser = () => BROWSERS.find((b) => fs.existsSync(b));
  const detached = (exe, args, what) => { try { spawn(exe, args, { detached: true, stdio: 'ignore', windowsHide: true }).unref(); } catch (e) { J.log(`${what} failed ${e.message}`); } };
  let orbSeenAt = 0, orbPid = 0, fxLast = { k: null, at: 0 };

  function openMain() {
    const url = J.url('/');
    if (process.env.NOTSKYNET_HUD_NO_WINDOW) { console.log(url); return; }
    const exe = browser();
    if (!exe || J.hasMain()) return;
    // on the second monitor when there is one, so the primary screen stays free for work
    execFile(J.P.PY, [path.join(J.P.DESKTOP, 'screens.py')], { windowsHide: true }, (err, out) => {
      let args = [`--app=${url}`, '--window-size=1500,900'];
      try { const m = JSON.parse(out).find((x) => !x.primary); if (m) args = [`--app=${url}`, `--window-position=${m.x + 40},${m.y + 40}`, `--window-size=${Math.min(1700, m.w - 80)},${Math.min(1000, m.h - 100)}`]; } catch {}
      spawn(exe, args, { detached: true, stdio: 'ignore' }).unref();
    });
  }
  // ---- the stage (screen/stage.pyw + os/): his own screen on the orb's monitor, the desktop orb hidden
  // while it is up; "give me the screen back" hides it (the desktop orb comes back), "take the screen" shows it ----
  // stageOnce: switched off in the settings, it is up for Settings all the same, until it is put away again (openSettings)
  let stageHidden = false, stageSeenAt = 0, stageStartedAt = 0, stageOnce = false;
  // (asked for, it comes to the front; by itself, at a start or a repair, it comes up behind what is open on that screen)
  // (the one window that is read: their hand on the Yes or No of the waiting question, seen by the window itself,
  // screen/press.py. Its output is a way only that process has: no token, no page and no tool can say it.)
  // (--instead: one that has not been heard from for a minute, though its process may be there, makes way for this one)
  const startStage = (asked) => {
    const stuck = !J.hasRole('stage') && Date.now() - Math.max(stageSeenAt, stageStartedAt, J.bootAt) >= 60000;
    stageStartedAt = Date.now();
    try {
      const p = spawn(J.P.PYW, [path.join(J.P.DESKTOP, 'stage.pyw'), ...(asked === true ? ['--front'] : []), ...(stuck ? ['--instead'] : [])], { detached: true, stdio: ['ignore', 'pipe', 'ignore'], windowsHide: true });
      let buf = '';
      p.on('error', (e) => J.log(`stage failed ${e.message}`)); p.stdout.on('error', () => {});
      p.stdout.on('data', (d) => {
        buf = (buf + d).slice(-4000); let i;
        while ((i = buf.indexOf('\n')) >= 0) {
          const line = buf.slice(0, i); buf = buf.slice(i + 1);
          try { const m = JSON.parse(line); if (m && m.t === 'answer') J.pressed(m.at, m.yes === true); } catch {}
        }
      });
      p.unref(); if (p.stdout.unref) p.stdout.unref();
    } catch (e) { J.log(`stage failed ${e.message}`); }
  };
  const stageOn = () => settings.stage !== false || stageOnce;
  const stageUp = () => stageOn() && J.hasRole('stage');
  const stageShown = () => stageUp() && !stageHidden;
  // (turned off in the settings, it ends: hidden, its window and its browser stayed in memory beside the pop-ups)
  const tellStage = () => J.sendTo('stage', stageOn() ? { t: 'stagewin', show: !stageHidden } : { t: 'stagequit' });
  function showStage(on) {
    stageHidden = !on; if (!on) stageOnce = false;
    if (on && stageOn() && !J.hasRole('stage')) startStage(true);
    tellStage();
    J.log(`stage ${on ? 'shown' : stageOn() ? 'hidden: the screen is his' : 'turned off'}`);
    // the pop-ups only while the stage is not up (23 Nov 2026: their host sat idle beside it)
    if (on) { J.emit('stage:shown'); setTimeout(() => J.sendTo('popup', { t: 'popupquit' }), 1500); }
    else if (settings.popups !== false && !J.hasRole('popup')) startPopup();
  }
  // Settings are a window of the brain's screen (os/web/settings.js), whichever way they are asked for: by voice, from the
  // tray or the small light, by a second start. A brain that was put away is brought up for it. One that was switched off
  // comes up for this once and the saved choice stays off (26 Dec 2026: every way in wrote it to on, a double click on
  // the small light too): put away again, it ends. The window says the way back. A screen that is not there is started,
  // and asked again for twenty seconds, by one question at a time however often Settings are asked for.
  // -> '' it was showing, 'hidden' it was put away, 'off' it was switched off
  let asking = null, asked = 0;
  function openSettings(at = '') {
    const raised = settings.stage === false && !stageOnce ? 'off' : stageHidden ? 'hidden' : '', till = Date.now() + 20000, mine = ++asked;
    if (raised === 'off') stageOnce = true;
    if (raised || !J.hasRole('stage')) showStage(true);
    clearTimeout(asking);
    const ask = async () => {
      const r = J.skynet && await J.skynet.ask({ do: 'settings', raised, at: typeof at === 'string' ? at : '' });
      if (mine !== asked) return;
      if (r && r.ok) J.log(`settings: opened on the brain${raised ? ` (it was ${raised})` : ''}`);
      else if (Date.now() < till) asking = setTimeout(ask, 2000);
      else J.log('settings: the brain did not come up, so they were not opened');
    };
    ask(); return raised;
  }
  J.onConnect((ws) => {
    if (ws.role === 'stage') { stageSeenAt = Date.now(); J.log('stage connected');
      // his screen came up (a start, a restart): the apps docked on it are brought over it again
      { const dk = J.abilities.tool('dock.py'); if (dk) setTimeout(() => require('child_process').execFile(J.P.PY, [dk, 'raise'], { windowsHide: true, timeout: 15000 }, (e, o) => { if (String(o || '').trim()) J.log(`dock: ${String(o).trim()}`); }), 2500); } if (stageHidden || !stageOn()) tellStage(); else setTimeout(() => J.sendTo('popup', { t: 'popupquit' }), 1500); }
    if (ws.role === 'popup' && stageShown()) setTimeout(() => { if (stageShown()) J.sendTo('popup', { t: 'popupquit' }); }, 1500);
  });
  setInterval(() => {                               // bring it back when it is gone
    const now = Date.now();
    if (J.hasRole('stage')) { stageSeenAt = now; return; }
    if (process.env.NOTSKYNET_HUD_NO_ORB || !stageOn() || now - J.bootAt < 90000 || now - (stageSeenAt || J.bootAt) < 60000) return;
    if (J.healer.resting('stage')) return;
    J.healer.incident('stage', 'the stage is not running', 'restarted it', { detail: tailOf('stage.log') });
    startStage(); stageSeenAt = now;
    if (settings.popups !== false && !J.hasRole('popup')) startPopup();      // meanwhile, the pop-ups
  }, 10000);
  const startOrb = () => detached(J.P.PYW, [path.join(J.P.DESKTOP, 'orb.pyw')], 'orb');
  const startPopup = () => detached(J.P.PYW, [path.join(J.P.DESKTOP, 'popup.pyw')], 'pop-up');
  const startTray = () => detached(J.P.PYW, [path.join(J.P.DESKTOP, 'tray.pyw')], 'tray');
  const startActivity = () => detached(J.P.PYW, [path.join(J.P.PRESENCE, 'activity.py')], 'activity');

  function fullScreenNow() {
    const a = L.recentActivity(1)[0];
    return !!(a && Date.now() / 1000 - a.t < 30 && a.fs && !/^(?:explorer|msedge|chrome|firefox|opera|brave)$/i.test(a.app || ''));
  }
  // one short line on what he is doing right now, added to every request
  function contextLine() {
    let lines = [];
    try {
      const fd = fs.openSync(J.P.data('activity.jsonl'), 'r'), size = fs.fstatSync(fd).size, n = Math.min(size, 12000);
      const b = Buffer.alloc(n); fs.readSync(fd, b, 0, n, size - n); fs.closeSync(fd);
      lines = b.toString('utf8').split('\n').filter(Boolean).slice(-40).map((l) => { try { return JSON.parse(l); } catch { return null; } }).filter(Boolean);
    } catch { return ''; }
    if (!lines.length) return '';
    const cur = lines[lines.length - 1], now = Date.now() / 1000;
    const prev = []; for (let i = lines.length - 2; i >= 0 && prev.length < 3; i--) { const a = lines[i].app; if (a !== cur.app && !prev.includes(a) && now - lines[i].t < 1800) prev.push(a); }
    const t = (cur.title || '').slice(0, 80);
    const w = J.P.person();
    return `${w.He} ${w.is} in ${cur.app}${t ? ` (${t})` : ''}${cur.idle ? ', idle' : ''}${prev.length ? `; earlier: ${prev.join(', ')}` : ''}.`;
  }

  // ---- the orb ----
  const fx = (k) => { fxLast = { k, at: Date.now() }; J.send({ t: 'fx', k }); };
  function jobsRunning() {
    const helpers = J.helpers ? J.helpers.active().length : 0;          // his session's helpers (mind/helpers.js)
    try { return helpers + fs.readdirSync(J.P.data('jobs')).filter((f) => f.endsWith('.running') && Date.now() - fs.statSync(J.P.data('jobs', f)).mtimeMs < 6 * 3600e3).length; } catch { return helpers; }
  }
  J.jobsRunning = jobsRunning;
  function orbFlags() {
    // What is down, the worst first: its colour only says "ready" when he can hear, think and speak. While he starts, nothing is down yet.
    const ear = J.ear, listens = !process.env.NOTSKYNET_HUD_NO_EAR && (!J.socket || J.socket.voice === 'own'), muted = J.isMuted(), young = process.uptime() < 90;
    const mind = J.harnessDownFor() > 15000 || J.mindRefused(), ears = listens && (J.s.earState === 'offline' || ear.lost && !!ear.mic || !ear.ready && /failed to load/.test(ear.error));
    const waking = young && !J.sessionReady() || listens && !ear.ready, voice = muted ? '' : J.voiceDown();             // (muted, his voice is not missed)
    const bad = mind ? 'mind' : ears ? 'ears' : '', down = bad && !young ? bad : bad || waking ? 'start' : voice;
    // his voice was let go and is on its way back: shown until it is there (a load that failed says nothing more: not for ever)
    // (with a game open it was measured at nearly a minute, 27 Dec 2026). back: how far, by how long it took the last time.
    const his = J.running && J.running.get && J.running.get().voice, v = !muted && !down && his, loads = !!v && v.state === 'loading' && Date.now() - v.since < 90000, rest = listens && ear.rest || '';
    const wakes = loads || rest === 'back', sleeps = !!(J.idleMode && J.idleMode.on && J.idleMode.on()) || rest === 'off' || !!his && his.state === 'off' && /^idle/.test(his.detail || '');
    // how far: by how long it took the last time (45 s, until one was measured); one that takes longer goes on, ever slower. A whole start: some 25 s
    const far = loads ? (Date.now() - v.since) / (v.took || 45000) : wakes ? (Date.now() - (ear.restAt || 0)) / 4000 : process.uptime() / 25, back = wakes || down === 'start' ? Math.round((far < .8 ? far : .8 + .18 * (1 - Math.exp(.8 - far) ** 2)) * 50) / 50 : 0;
    // (idle is shown as idle also while the PC has room to keep his models: he is then back at once, and his core stays)
    // all of him is there: he hears, can answer and has his own voice. The core of the brain is that, and nothing else:
    // standing there while his voice was still loading, it did not tell them when he was fully awake
    const gone = !muted && !!his && his.state === 'off' && /^idle/.test(his.detail || ''), ready = !bad && !waking && !rest && !loads && !gone;
    return { muted, quiet: L.isQuiet(true), down, ready, wakes, sleeps, back, nomic: listens && ear.lost && !ear.mic,
      // how near he is to falling idle by himself, and the mode they chose: the brain pales, the core is smaller or fuller
      tired: J.idleMode && J.idleMode.tired ? J.idleMode.tired() : 0, mode: J.settings && J.settings.resourceMode || 'auto', job: jobsRunning() > 0, full: fullScreenNow() };
  }
  function orbState() {
    const sp = J.isSpeaking(); let v = 0, vb = [];
    if (sp) { const r = J.voiceLevel(); v = r.v; vb = r.b; }
    const fxAge = (Date.now() - fxLast.at) / 1000;
    return { ear: J.s.earState, speaking: sp, thinking: J.s.thinking, vlev: v, vb, level: J.ear.level, left: J.s.earState === 'listening' ? J.ear.left ?? 1 : 1,
      mb: J.s.earState === 'listening' ? J.ear.bands : [], main: J.hasMain() || stageShown(), cap: J.captions(), card: J.cardState(), tools: J.toolsNow(), fx: fxLast.k && fxAge < 2 ? { k: fxLast.k, age: fxAge } : null, ...orbFlags() };
  }
  J.route('/orbstate', (req, res, url) => {
    const op = parseInt(url.searchParams.get('pid'), 10); if (op > 0) { orbPid = op; orbSeenAt = Date.now(); }   // (the stage asks only when its socket is down)
    res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify(orbState()));
  });
  // The stage is told its state over its socket, and only when something changed. It used to ask, 7 to 16 times a
  // second all day: measured 24 Nov 2026, every question left about 3 KB behind in its browser process (63,000
  // questions, +180 MB, a straight line), which is how the stage reached 1.8 GB overnight with nobody using it.
  // At rest nothing changes, so nothing is sent: the microphone's level only counts while he is being listened to.
  // what the stage's page says it has done (once a minute): kept for the footprint record, logged now and then
  let vitals = null, vitalsN = 0;
  J.onMessage('stagevitals', (m, ws) => {
    if (!ws || ws.role !== 'stage') return;
    const { t, ...v } = m; vitals = { ...v, at: Date.now() };
    if (vitalsN++ < 6 || vitalsN % 15 === 0) J.log(`stage vitals: ${JSON.stringify(v)}`);
  });
  J.stageVitals = () => vitals;
  let stageSent = '', stageTick = 0;
  J.onConnect((ws) => { if (ws.role === 'stage') stageSent = ''; });
  // (looked at 16 times a second while he talks, listens or thinks, 4 times a second at rest: a wake word still shows
  // within a quarter of a second, and the app does a quarter of the work all the hours nothing happens)
  const stageBusy = () => J.isSpeaking() || J.s.thinking || J.s.earState === 'listening' || J.s.earState === 'transcribing' || (fxLast.k && Date.now() - fxLast.at < 2500);
  setInterval(() => {
    if (!J.hasRole('stage')) { stageSent = ''; return; }
    if (++stageTick % 4 && !stageBusy()) return;
    const d = orbState(), r2 = (x) => Math.round((x || 0) * 100) / 100;
    d.level = d.ear === 'listening' ? r2(d.level) : 0; d.vlev = r2(d.vlev);
    if (d.fx) d.fx.age = Math.round(d.fx.age * 10) / 10;
    const s = JSON.stringify(d);
    if (s === stageSent) return;
    stageSent = s;
    J.sendTo('stage', { t: 'state', d });
  }, 60);
  J.route('/state', (req, res) => res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify({ ear: J.s.earState, speaking: J.isSpeaking(), thinking: J.s.thinking, muted: J.isMuted(), main: J.hasMain() })));
  J.route('/orbcmd', (req, res, url) => {     // the orb's click and right-click menu
    const c = url.searchParams.get('c'), on = url.searchParams.get('on') === '1';
    J.log(`orb: ${c}${url.searchParams.has('on') ? ' ' + (on ? 'on' : 'off') : ''}${url.searchParams.get('s') ? ' ' + url.searchParams.get('s') : ''}`);
    // the talk key says "listen key": his own hand on his own keyboard, so he is listened to even while Assistant is
    // still talking, and with a video playing (the voice checks are for sounds that nobody vouched for)
    if (c === 'listen') { J.hush(); J.tellEar(url.searchParams.get('s') === 'key' ? 'listen key' : 'listen now'); }
    // Escape twice (features/presence/escstop.py, 15 Dec 2026): what a spoken "stop" does, but only while he is saying or doing
    // something (a tool of his clicked or typed in the last seconds: state/hands.json). With nothing of his going on
    // two Escapes are theirs alone: a stop with nothing to stop would end work that was started long before.
    else if (c === 'stop') {
      let hands = false; try { hands = Date.now() - fs.statSync(J.P.data('hands.json')).mtimeMs < 20000; } catch {}
      if (J.isSpeaking() || J.s.thinking || J.s.turnOpen || hands) { J.log('escape twice: stopped'); J.cancelJob(); }
      else J.log('escape twice: nothing of his to stop');
    }
    else if (c === 'mute') J.setMuted(on, 'the orb menu');
    else if (c === 'quiet') { L.setQuiet(on, 0); J.log(`quiet mode ${on ? 'on' : 'off'} (orb menu)`); }
    res.writeHead(200).end('ok');
  });
  // They spoke again: what a tool noted of his last click, a stop it was held to and an Escape-twice are over
  // (app/features/abilities/pc/hands.py). The first action of a request is never refused: they had the mouse while they spoke.
  const theyspoke = (r) => { if (r && r.quiet) return; for (const f of ['hands.json', 'hands.stop']) { try { fs.unlinkSync(J.P.data(f)); } catch {} } };
  J.on('request', theyspoke);
  J.on('pilot:start', theyspoke);                                  // (a request the screen pilot took: mind/pilot.js)
  J.onConnect(() => J.send({ t: 'orb', ...orbFlags() }));
  setInterval(() => { if (J.clients.size) J.send({ t: 'orb', ...orbFlags() }); }, 1000);
  // the orb polls many times a second: bring it back when it stops
  setInterval(() => {
    if (process.env.NOTSKYNET_HUD_NO_ORB || !orbSeenAt || Date.now() - orbSeenAt < 45000 || Date.now() - J.bootAt < 60000) return;
    if (J.healer.resting('orb')) return;
    J.healer.incident('orb', 'the desktop orb stopped', 'restarted it');
    if (orbPid) execFile('taskkill', ['/F', '/PID', String(orbPid)], () => {});
    orbSeenAt = Date.now(); orbPid = 0;
    setTimeout(startOrb, 1500);
  }, 10000);

  // ---- the model the session runs through, where a proxy says it: the one line of it in the old full window, while it is open ----
  setInterval(() => {
    if (!J.hasMain()) return;
    const st = (J.harness && J.harness.status && J.harness.status()) || {};
    J.sendTo('main', { t: 'sys', model: (st.proxy || {}).model || '' });
  }, 1000);

  J.stage = { up: stageUp, shown: stageShown, show: showStage, start: startStage, once: () => stageOnce };
  Object.assign(J, { openMain, openSettings, startStage, startOrb, startPopup, startTray, startActivity, fullScreenNow, contextLine, fx, orbFlags, browserExists: () => !!browser() });
};
