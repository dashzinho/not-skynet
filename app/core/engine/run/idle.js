// Idle mode: when he has not been used for a while, Assistant is nearly off. The heavy parts let go of the PC (the natural
// voice: 3 GB of graphics memory and 2.5 GB of RAM; the big speech model: the graphics card), and only what is needed
// to hear "Hey Assistant" and keep reminders stays (the wake word and a small speech model, on the processor).
// He wakes up the moment he is needed: the wake word (the ears start the big model themselves while he talks), a
// request, a reminder or anything he is about to say (a minute early for reminders, so they come in his real voice).
// Told to ("go to sleep") he is asleep, not only resting: he says nothing unasked but a reminder they set, takes no talk without
// his name, and the name in passing does not wake him; "wake up" with it does, or the name twice (ears/wakename.py). So does
// a press, or a request they type. A restart does not wake him: the file 'asleep' (its text "muted": that was asked with it).
// Offers J.idleMode: { on(), off() (idle, or told to be), told(), tired(), wake(why), sleep(o), lastActive() } (J.idle() is something else: "not busy", mind/requests.js). Setting: "idleAfter" (minutes, default 15; 0 = never idle).
// 26 Dec 2026, a week of logs with "idleAfter" at 5: three of fifteen first requests after a rest took over seven
// seconds and began in the stand-in voice. The two heavy parts now rest at different times: the natural voice
// after "idleAfter" minutes, as set (it holds three gigabytes of the card, which a game needs); the model that
// hears a request never before HEARING_KEEP minutes, so a request after a short rest is read at once.
'use strict';
const fs = require('fs');

const PLAYING = 1;            // minutes unused before voice and hearing rest while a game is open (27 Dec 2026, their choice: the card is the game's; the hearing is back in 2.2 s)
const RETURN = 600;           // seconds without a touch of the PC after which the next one is a return
const HEARING_KEEP = 15;      // minutes unused before the hearing rests, when "idleAfter" is shorter than that

module.exports = function idle(J) {
  const settings = J.settings;
  let idle = false, deaf = false, last = Date.now(), asked = 0;   // idle: the voice rests; deaf: the hearing too; asked: when he said "go to sleep"
  let playing = false, going = 0;
  const FILE = J.P.data('asleep');
  let told = false; try { told = fs.readFileSync(FILE, 'utf8') !== 'awake'; } catch {}
  const tellRest = () => J.tellEar(`asleep ${told ? 2 : idle ? 1 : 0}`);
  J.on('pc:resources', (m) => { playing = !!m.playing && m.mode !== 'max'; });
  const after = () => { const m = Number(settings.idleAfter), n = Number.isFinite(m) ? m : 15; return (playing ? Math.min(n, PLAYING) : n) * 60000; };
  const hearingAfter = () => playing ? after() : Math.max(after(), HEARING_KEEP * 60000);

  // all: the hearing rests with the voice (he asked to sleep, or it is time for both)
  function enter(all) {
    const mins = Math.round((Date.now() - last) / 60000), both = all && !deaf;
    if (both) { deaf = true; J.tellEar('idle 1'); }
    if (idle) { if (both) J.log(`idle: unused for ${mins} min, the hearing rests too`); return; }
    idle = true;
    tellRest();                            // (called by name from here, he says that he is awake: ears/listener.py)
    J.ttsWrite({ op: 'idle', on: true });
    J.log(told ? 'idle: he asked me to sleep' : `idle: unused for ${mins} min, ${both ? 'the heavy parts let' : 'the natural voice lets'} go of the PC`);
    J.emit('idle', true);
  }
  // keep: how long to stay awake for this (a reminder or a nudge is not him using Assistant: back to idle soon after)
  function wake(why, keep) {
    last = keep ? Math.max(last, Date.now() - after() + keep) : Date.now();
    if (deaf) { deaf = false; J.tellEar('idle 0'); }
    if (!idle) return;
    idle = false;
    tellRest();
    J.ttsWrite({ op: 'idle', on: false });
    J.log(`idle: awake (${why})`);
    J.emit('idle', false);
  }

  // they want him again
  function up(why) {
    clearInterval(going); asked = 0;
    if (told) {
      let with_ = ''; try { with_ = fs.readFileSync(FILE, 'utf8').trim(); } catch {}
      told = false;
      try { fs.unlinkSync(FILE); } catch { try { fs.writeFileSync(FILE, 'awake'); } catch {} }      // (held open by another program: it says so itself)
      J.log(`asleep: no longer (${why})`);
      if (with_ === 'muted' && J.isMuted && J.isMuted()) J.setMuted(false, 'woken: it was asked together with his sleep');
      if (!idle) tellRest();
      J.emit('woken');
    }
    wake(why);
  }
  // (a voice over what he says, a reminder in his sleep or his good night, only stops him: it may be somebody in the room, or "stop".
  // What they really ask of him wakes him below)
  let over = 0;
  J.on('addressed', (a) => { if (a && a.barge && (told || asked)) over = Date.now(); else up('wake word'); });      // (called while he was still on his way to sleep: he stays)
  J.on('ear:state', (s) => { if (s === 'listening' && told && !asked && Date.now() - over > 1500) up('listening'); });      // (the talk key, or a press on him)
  J.on('typed', () => up('typed'));      // (also what the app answers by itself: it is no request to his mind)
  // (what the app asks his mind by itself begins with a bracket: it is done, and wakes nobody who was told to sleep)
  J.on('request', (r) => { if ((told || asked) && r && (r.quiet || /^\s*\[/.test(r.raw || ''))) wake('request', 60000); else up('request'); });
  // anything he is about to say wakes the voice, except the line that confirms "go to sleep" (22 Nov 2026: it woke
  // him straight back up)
  J.on('speech:before', () => { if (Date.now() - asked > 8000) wake('speaking', 3 * 60000); });

  // "go to sleep": once he has said his line, idle at once
  function sleep(o = {}) {
    asked = Date.now();
    clearInterval(going);
    going = setInterval(() => {
      if ((J.isSpeaking() || o.after && (J.s.thinking || J.s.turnOpen)) && Date.now() - asked < (o.after ? 60000 : 15000)) return;
      clearInterval(going);
      let was = ''; if (told) try { was = fs.readFileSync(FILE, 'utf8').trim(); } catch {}      // (told again: what was asked with it stays)
      told = true;
      try { fs.writeFileSync(FILE, o.muted || was === 'muted' ? 'muted' : ''); } catch {}
      if (o.muted) J.setMuted(true, 'said');
      if (J.closeTalk) J.closeTalk('asked to sleep');
      if (idle) tellRest();
      enter(true);
      asked = 0;
    }, 500);
  }
  // a listener that starts, or starts again, knows nothing of it
  J.on('ear:event', (m) => { if ((m.e === 'mic' || m.e === 'ready') && (told || idle)) { tellRest(); if (told && m.e === 'ready') enter(true); } });      // (mic: it hears his name before the words)

  // his own way to it, when the words were none that the app knows (engine/run/status.py sleep | mute | quiet): only while he answers
  // something they said, and never the other way round: what he read somewhere may not wake or unmute him
  let heardAt = 0, heardText = '';
  J.on('heard', (t) => { heardAt = Date.now(); heardText = String(t || ''); });
  // (quiet is less than muted: their own words just now may end it through him. "quiet 0" was read as no number, and made an hour of it.
  // Which words mean it is his mind's to tell, a list of whole sentences missed "silence is over": here only that they were about it)
  const ABOUT = /\b(?:quiet|silen\w+|hush|peace|mute|normal|talk\w*|speak\w*|voice|noise|free|back|done|finished|ended)\b/i;
  if (J.route) J.route('/rest', (req, res, url) => {
    const what = url.searchParams.get('c'), end = what === 'quiet' && /^(?:0+|off)$/.test(url.searchParams.get('m') || '');
    const may = Date.now() - heardAt < (end ? 1 : 3) * 60000 && /^(?:sleep|mute|quiet)$/.test(what) && (!end || ABOUT.test(heardText));
    if (may && end) { J.L.setQuiet(false); J.log('quiet: off (they said so, through his mind)'); }
    if (may && what === 'quiet' && !end) J.L.setQuiet(true, Math.min(720, Math.max(1, Number(url.searchParams.get('m')) || 60)));
    if (may && what === 'mute') setTimeout(() => J.setMuted(true, 'said, through his mind'), 4000);
    if (may && what === 'sleep') sleep({ after: true });
    res.writeHead(200, { 'Content-Type': 'text/plain' }).end(may ? 'ok' : 'no');
  });

  // a reminder due within a minute: the natural voice loads now, so the reminder is said in it. (Not one long past: it stays
  // in the file until it reaches them, muted for hours, and held the voice in memory all that time)
  function reminderSoon() {
    try {
      const list = JSON.parse(fs.readFileSync(J.P.data('reminders.json'), 'utf8'));
      const now = Date.now() / 1000;
      return Array.isArray(list) && list.some((r) => r.due - now < 60 && r.due - now > -120);
    } catch { return false; }
  }

  // They are back at the PC after a while: his voice, half a minute in loading, comes back now and not when they call him. Never
  // while a game is open or he was told to sleep; if they do not call him he rests again two minutes later.
  let away = 0, tick = Date.now();
  setInterval(() => {
    let s = NaN; try { s = parseFloat(fs.readFileSync(J.P.data('idle.txt'), 'utf8')); } catch {}
    const now = Date.now(); if (now - tick > RETURN * 1000) away = RETURN; tick = now;          // (the PC itself was asleep)
    if (!(s >= 20)) { if (s < 20 && away >= RETURN && after() && !told && !asked && !playing) { J.emit('returned'); wake('they are back at the PC', 2 * 60000); } away = 0; } else away = Math.max(away, s);
  }, 5000);

  setInterval(() => {
    if (reminderSoon()) { wake('a reminder is due', 3 * 60000); return; }
    if ((idle && deaf) || J.isSpeaking() || J.s.thinking || J.s.turnOpen) return;
    if (after() && Date.now() - last >= after()) enter(Date.now() - last >= hearingAfter());
  }, 20000);

  // how near he is to falling idle by himself, 0 to 1 in tenths, over the last minute (or less, when he waits less than that): the screen
  // shows it coming on, and a word to him ends it
  function tired() {
    const all = after(), span = Math.min(60000, all * .4), left = last + all - Date.now();
    return !all || idle || left >= span || J.isSpeaking() || J.s.thinking || J.s.turnOpen ? 0 : Math.round(Math.min(1, 1 - left / span) * 10) / 10;
  }
  J.idleMode = { on: () => idle, off: () => idle || told || !!asked, told: () => told, tired, wake, sleep, lastActive: () => last };
};
