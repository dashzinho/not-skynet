// Idle mode: when he has not been used for a while, Assistant is nearly off. The heavy parts let go of the PC (the natural
// voice: 3 GB of graphics memory and 2.5 GB of RAM; the big speech model: the graphics card), and only what is needed
// to hear "Hey Assistant" and keep reminders stays (the wake word and a small speech model, on the processor).
// He wakes up the moment he is needed: the wake word (the ears start the big model themselves while he talks), a
// request, a reminder or anything he is about to say (a minute early for reminders, so they come in his real voice).
// Offers J.idleMode: { on(), off() (idle, or told to be), tired(), wake(why), sleep(), lastActive() } (J.idle() is something else: "not busy", mind/requests.js). Setting: "idleAfter" (minutes, default 15; 0 = never idle).
// 26 Dec 2026, a week of logs with "idleAfter" at 5: three of fifteen first requests after a rest took over seven
// seconds and began in the stand-in voice. The two heavy parts now rest at different times: the natural voice
// after "idleAfter" minutes, as set (it holds three gigabytes of the card, which a game needs); the model that
// hears a request never before HEARING_KEEP minutes, so a request after a short rest is read at once.
'use strict';
const fs = require('fs');

const PLAYING = 1;            // minutes unused before voice and hearing rest while a game is open (27 Dec 2026, their choice: the card is the game's; the hearing is back in 2.2 s)
const HEARING_KEEP = 15;      // minutes unused before the hearing rests, when "idleAfter" is shorter than that

module.exports = function idle(J) {
  const settings = J.settings;
  let idle = false, deaf = false, last = Date.now(), asked = 0;   // idle: the voice rests; deaf: the hearing too; asked: when he said "go to sleep"
  let playing = false, going = 0;
  J.on('pc:resources', (m) => { playing = !!m.playing && m.mode !== 'max'; });
  const after = () => { const m = Number(settings.idleAfter), n = Number.isFinite(m) ? m : 15; return (playing ? Math.min(n, PLAYING) : n) * 60000; };
  const hearingAfter = () => playing ? after() : Math.max(after(), HEARING_KEEP * 60000);

  // all: the hearing rests with the voice (he asked to sleep, or it is time for both)
  function enter(all) {
    const mins = Math.round((Date.now() - last) / 60000), both = all && !deaf;
    if (both) { deaf = true; J.tellEar('idle 1'); }
    if (idle) { if (both) J.log(`idle: unused for ${mins} min, the hearing rests too`); return; }
    idle = true;
    J.tellEar('asleep 1');                 // (called by name from here, he says that he is awake: ears/listener.py)
    J.ttsWrite({ op: 'idle', on: true });
    J.log(asked ? 'idle: he asked me to sleep' : `idle: unused for ${mins} min, ${both ? 'the heavy parts let' : 'the natural voice lets'} go of the PC`);
    J.emit('idle', true);
  }
  // keep: how long to stay awake for this (a reminder or a nudge is not him using Assistant: back to idle soon after)
  function wake(why, keep) {
    last = keep ? Math.max(last, Date.now() - after() + keep) : Date.now();
    if (deaf) { deaf = false; J.tellEar('idle 0'); }
    if (!idle) return;
    idle = false;
    J.tellEar('asleep 0');
    J.ttsWrite({ op: 'idle', on: false });
    J.log(`idle: awake (${why})`);
    J.emit('idle', false);
  }

  J.on('addressed', () => { clearInterval(going); asked = 0; wake('wake word'); });      // (called while he was still on his way to sleep: he stays)
  J.on('request', () => wake('request'));
  // anything he is about to say wakes the voice, except the line that confirms "go to sleep" (22 Nov 2026: it woke
  // him straight back up)
  J.on('speech:before', () => { if (Date.now() - asked > 8000) wake('speaking', 3 * 60000); });

  // "go to sleep": once he has said his line, idle at once
  function sleep() {
    asked = Date.now();
    clearInterval(going);
    going = setInterval(() => {
      if (J.isSpeaking() && Date.now() - asked < 15000) return;
      clearInterval(going);
      enter(true);
      asked = 0;
    }, 500);
  }

  // a reminder due within a minute: the natural voice loads now, so the reminder is said in it. (Not one long past: it stays
  // in the file until it reaches them, muted for hours, and held the voice in memory all that time)
  function reminderSoon() {
    try {
      const list = JSON.parse(fs.readFileSync(J.P.data('reminders.json'), 'utf8'));
      const now = Date.now() / 1000;
      return Array.isArray(list) && list.some((r) => r.due - now < 60 && r.due - now > -120);
    } catch { return false; }
  }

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
  J.idleMode = { on: () => idle, off: () => idle || !!asked, tired, wake, sleep, lastActive: () => last };
};
