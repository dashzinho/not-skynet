// Speaking: the Kokoro voice daemon (voice/tts_daemon.py), the Windows voice as a backup while it is down, speech
// held back while he is talking, and listening for an answer after a spoken reply.
// Offers J.say(text, {interrupt, pace, now, wait, mind, part, question}), J.hush(), J.isSpeaking(), J.lastSpoken(), J.isMuted(), J.setMuted(on, by),
// J.currentVoice(), J.voiceLevel(), J.recentSaid(ms) and J.tts (the daemon, for the watchdog).
'use strict';
const fs = require('fs');
const path = require('path');
const { spawn, execFile } = require('child_process');
const { noTags, soundRhythm } = require('../../core/engine/settings/text');
const { inert, ownWords } = require('../../core/mind/side');

const VOICES = ['bm_george', 'bm_lewis', 'bm_daniel', 'bm_fable', 'bf_emma', 'bf_isabella', 'bf_alice', 'bf_lily', 'am_michael', 'am_adam', 'am_fenrir', 'am_puck', 'am_onyx', 'am_echo', 'am_eric', 'am_liam', 'af_heart', 'af_bella', 'af_nicole', 'af_sarah', 'pm_alex', 'pm_santa', 'pf_dora'];

module.exports = function speech(J) {
  const L = J.L, settings = J.settings;
  const f = (n) => J.P.data(n);
  const T = { proc: null, speaking: false, ready: false, readyAt: 0, deaths: [], healing: false, lastPong: 0 };
  let lastSayAt = 0, speechEndedAt = 0, heldSpeech = [];
  const recent = [];                                     // what he said lately (the echo guard compares requests to it)

  // (with no voice at all he is as muted: he answers in writing. other: the program that speaks for him, core/socket.js)
  const noVoice = !!J.socket && J.socket.voice === 'none', other = J.socket ? J.socket.other : null;
  const isMuted = () => noVoice || fs.existsSync(f('muted'));
  // Every change of it is written down with where it came from: said or tapped (mind/local-actions.js), the switch
  // in a window, the orb's menu, or the file put there or taken away by something else (the watch below). (26 Dec
  // 2026, a week of logs: six spells of it, and no line said who had begun or ended one.) At the start too, when
  // the file is already there.
  let muteKnown = isMuted();
  function muteChanged(on, source) { muteKnown = on; J.log(`mute: ${on ? 'on' : 'off'} (${source})`); }
  function setMuted(on, source) {
    const was = isMuted();
    if (on) { fs.writeFileSync(f('muted'), ''); hush(); } else if (was) fs.unlinkSync(f('muted'));
    if (!!on !== was) muteChanged(!!on, source);
  }
  if (muteKnown) { let mins = 0; try { mins = Math.round((Date.now() - fs.statSync(f('muted')).mtimeMs) / 60e3); } catch {} J.log(`mute: on at the start (muted ${mins} min ago)`); }
  function currentVoice() { try { return fs.readFileSync(f('voice.txt'), 'utf8').trim() || VOICES[0]; } catch { return VOICES[0]; } }
  function speakerPid() { try { return parseInt(fs.readFileSync(f('speak.pid'), 'utf8'), 10) || 0; } catch { return 0; } }
  // Speech rate for a line, exactly as say() computes it (the voice cache is keyed on it)
  const speedFor = (text, pace) => Math.round(100 * Math.min(1.6, Math.max(0.7, (settings.speed || 1.2) * (pace || L.pace(text))))) / 100;
  // Which voice engine: Kokoro (always there) or Chatterbox for English (more natural; needs a GPU and its own
  // Python, made by voice/engines/setup_chatterbox.py). The daemon falls back to Kokoro by itself whenever it is not ready.
  const hasChatterbox = () => fs.existsSync(path.join(J.P.CHATTERBOX, 'Scripts', 'python.exe'));
  // the natural voice's library (config/voices, voice/engines/voices.py): "chatterbox:<id>" -> its label and recording
  function library() {
    const dir = path.join(J.P.CONFIG, 'voices'), res = {};
    try {
      for (const f of fs.readdirSync(dir)) {
        if (!f.endsWith('.json') || !fs.existsSync(path.join(dir, f.slice(0, -5) + '.wav'))) continue;
        try { res['chatterbox:' + f.slice(0, -5)] = { label: JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8')).label || f.slice(0, -5), file: path.join(dir, f.slice(0, -5) + '.wav') }; } catch {}
      }
    } catch {}
    return res;
  }
  // With the natural voice installed, Settings offers only its voices (Kokoro stays as the unseen backup: while it
  // loads, if it fails, and on PCs without a GPU, where Kokoro's voices are the choice instead)
  const voiceChoices = () => (hasChatterbox() ? ['chatterbox', ...Object.keys(library())] : VOICES);
  const voiceLabels = () => Object.fromEntries(Object.entries(library()).map(([k, v]) => [k, v.label]));
  function chosenVoice() {
    if (settings.voiceEngine !== 'chatterbox' || !hasChatterbox()) return currentVoice();
    const hit = Object.entries(library()).find(([, v]) => v.file === settings.chatterboxVoice);
    return hit ? hit[0] : 'chatterbox';
  }
  // his languages (profile): the natural voice keeps their model loaded while the card has room
  const profileLangs = () => [].concat(J.P.profile().languages || []).map((n) => require('../../core/engine/settings/languages').code(n)).filter(Boolean);
  const engine = () => (settings.voiceEngine === 'chatterbox' ? { engine: 'chatterbox', engine_voice: settings.chatterboxVoice || '', engine_langs: profileLangs(), base_speed: settings.speed || 1.05 }
    // (19 Dec 2026) "server:ADDRESS#MODEL@VOICE": any program or service that speaks the OpenAI speech protocol says his lines (engine/plugs/engines.py)
    : require('../../core/engine/plugs/catalogue').outside(settings.voiceEngine, 'voice') ? { engine: String(settings.voiceEngine) } : {});
  // his voice and the PC, for the health report (selfreport.py): which engine said each line and why, how fast replies
  // started sounding, every change of level, game or mode. One small line each, in state/logs/voice.jsonl.
  // (14 Dec 2026: "tms", the same moment to the millisecond. With whole seconds the week's log could not say how long
  // he was silent between two pieces, or how long a stop took. "t" stays, the health report reads it; not "ms", which
  // in "made" and "first" is already how long the thing took. Also written now: each "gap" and each "stop".)
  function record(m) {
    const f = J.P.data('logs', 'voice.jsonl');
    try {
      if (fs.existsSync(f) && fs.statSync(f).size > 2e6) fs.renameSync(f, f.replace(/\.jsonl$/, '.old.jsonl'));   // a few weeks: kept small
      const now = Date.now();
      fs.appendFileSync(f, JSON.stringify({ t: Math.round(now / 1000), tms: now, ...m }) + '\n');
    } catch {}
  }
  const write = (o) => { if (T.proc) { try { T.proc.stdin.write(JSON.stringify(o) + '\n'); } catch {} } };

  // 15 Dec 2026: one catch stood around both the reading of a line of the voice daemon and everything done with it,
  // so an error in whatever handled a message (a listener of 'voice:ready', the log of the voice) vanished like a
  // line that was not JSON. A line that is not JSON is still ignored; an error in handling one is logged: its own
  // message only (never the line, which may hold what he is saying), at most three a minute.
  let handleErrs = 0, handleErrAt = 0;
  function handleFailed(m, e) {
    const now = Date.now();
    if (now - handleErrAt > 60e3) { handleErrAt = now; handleErrs = 0; }
    if (++handleErrs <= 3) J.log(`voice: handling "${String(m && m.e).slice(0, 20)}" from the voice daemon failed: ${String((e && e.message) || e).slice(0, 160)}`);
  }
  function start() {
    T.proc = spawn(J.P.PY, ['-u', path.join(J.P.VOICE, 'tts_daemon.py')], { windowsHide: true });
    let buf = '';
    T.proc.stdout.on('data', (c) => {
      buf += c; let i;
      while ((i = buf.indexOf('\n')) >= 0) {
        const line = buf.slice(0, i); buf = buf.slice(i + 1);
        let m; try { m = JSON.parse(line); } catch { continue; }
        if (!m || typeof m !== 'object') continue;
        try {
          T.lastPong = Date.now();
          if (m.e === 'speaking') { T.speaking = !!m.on; tellSpeaking(); }
          if (m.e === 'piece') { J.emit('speech:sound'); J.emit('speech:piece', m.text); }     // (sound: heard now; 'speech:started' comes as a line is taken)
          if (m.e === 'ready') { T.ready = true; T.readyAt = Date.now(); warm(); J.emit('voice:ready'); }
          if (m.e === 'error') { J.log(`tts ${m.message}`); J.healer.note('voice', m.message); }
          if (m.e === 'engine') { J.log(`voice: ${m.name}${m.why ? ` (${m.why})` : ''}`); J.emit('pc:engine', m); }
          if (m.e === 'made' || m.e === 'first' || m.e === 'engine' || m.e === 'resources' || m.e === 'gap' || m.e === 'stop' || m.e === 'dropped' || m.e === 'late') record(m);
          // (26 Dec 2026, a week of logs: what a stop or an interrupting line threw away was written nowhere, so "he got
          // cut off" could not be checked; and the one time the natural voice hung on a piece, only its restart showed)
          if (m.e === 'dropped') J.log(`voice: stopped with ${Number(m.unmade) || 0} not made and ${Number(m.waiting) || 0} not played out, ${Number(m.secs) || 0} s (${m.why === 'interrupt' ? 'another line took its place' : 'a stop'})`);
          if (m.e === 'late') J.log(`voice: the natural voice was late for a piece of ${Number(m.words) || 0} words (${Number(m.waited) || 0} s): its twin said it`);
          if (m.e === 'resources') { J.log(`pc: level ${m.level}${m.game ? `, game ${m.game}` : ''}${m.mode && m.mode !== 'auto' ? `, ${m.mode} mode` : ''} (${m.reason})`); J.emit('pc:resources', m); }
        } catch (e) { handleFailed(m, e); }
      }
    });
    T.proc.stderr.on('data', (d) => { J.log(`tts stderr ${String(d).trim().slice(0, 300)}`); J.healer.note('voice', d); });
    T.lastPong = Date.now();
    const me = T.proc;
    T.proc.on('exit', (code) => {
      if (T.proc !== me) return;
      T.proc = null; T.speaking = false; T.ready = false;
      if (J.shuttingDown) return;
      const now = Date.now();
      T.deaths = T.deaths.filter((t) => now - t < 300e3); T.deaths.push(now);
      if (!T.healing) J.healer.incident('voice', `the voice engine stopped (exit code ${code})`, T.deaths.length >= 3 ? 'speaking with the Windows voice until it is back' : 'restarted it');
      T.healing = false;
      setTimeout(start, Math.max(J.healer.resting('voice'), Math.min(60000, 3000 * 2 ** (T.deaths.length - 1))));
    });
  }
  // Pre-render the stock lines (acks, status lines, the times of day) so they play instantly
  function warm() {
    if (!T.proc) return;
    const v = currentVoice();
    const langs = [].concat(J.P.profile().languages || []).map((n) => require('../../core/engine/settings/languages').code(n)).filter(Boolean);
    write({ op: 'warm', ...engine(), items: L.stockPhrases(langs, J.P.firstName ? J.P.firstName() : '', J.P.title ? J.P.title() : '').map((text) => ({ text, voice: v, speed: speedFor(text) })) });
  }

  // The backup voice: Windows' own speech, used while Kokoro is down. Worse, but he never goes silent.
  const sapiQueue = []; let sapiProc = null;
  const sapiMode = () => !T.proc || !T.ready || (T.deaths.filter((t) => Date.now() - t < 300e3).length >= 3 && Date.now() - T.readyAt < 60e3);
  function sapiSay(text, interrupt) {
    if (interrupt) { sapiQueue.length = 0; if (sapiProc) { try { execFile('taskkill', ['/F', '/T', '/PID', String(sapiProc.pid)], () => {}); } catch {} } }
    sapiQueue.push(text);
    if (!sapiProc) sapiNext();
  }
  function sapiNext() {
    const text = sapiQueue.shift();
    if (!text) return;
    const rate = Math.round(Math.max(-3, Math.min(4, ((settings.speed || 1) - 1) * 8)));
    const vol = Math.round(Math.max(0, Math.min(100, 100 * Math.min(1, settings.volume == null ? 1 : settings.volume))));
    const ps = `Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; try { $s.SelectVoiceByHints('Male') } catch {}; $s.Rate = ${rate}; $s.Volume = ${vol}; $s.Speak([Console]::In.ReadToEnd())`;
    sapiProc = spawn('powershell.exe', ['-NoProfile', '-Command', ps], { windowsHide: true });
    try { fs.writeFileSync(f('speak.pid'), String(sapiProc.pid)); } catch {}
    sapiProc.stdin.end(text);
    J.emit('speech:sound');                                // (it does not say when it is heard: its start is the nearest there is)
    sapiProc.on('exit', () => { sapiProc = null; try { fs.unlinkSync(f('speak.pid')); } catch {} sapiNext(); });
  }

  // While he is talking to Assistant, new speech waits: it would talk over him and the mic would record it as part of
  // his request. It plays as soon as he has finished, or is dropped after 20 s. While a question is waiting for his
  // yes it is kept for three minutes: dropped, he would be answering a question he never heard (24 Nov 2026).
  // ...unless what he then says goes to the mind: a line that was waiting is then NOT said after his sentence and
  // before the answer to it (old news on top of a new subject). It is handed to the mind with his request, which
  // works it in if it still matters. (1 Dec 2026: "he just delivers info on top of info".) A question waiting for
  // his yes is the exception: that one he must hear.
  J.on('request:compose', (req) => {
    if (!heldSpeech.length || req.quiet || !ownWords(req.text) || (J.pendingAsk && J.pendingAsk())) return;
    // (a reminder of theirs is said all the same: nobody else would. A line of the wait is no news to anybody)
    const ours = (h) => !!(h.opts.wait || h.opts.forThem), given = heldSpeech.filter((h) => !ours(h));
    const lines = given.filter((h) => Date.now() - h.at < 60000).map((h) => String(h.text).trim()).filter(Boolean);
    unvoiced(given); heldSpeech = heldSpeech.filter(ours);
    if (!lines.length) return;
    J.log(`not said (he spoke first), given to the mind instead: ${lines.join(' ').slice(0, 100)}`);
    req.prefix.push(`[You were about to say this when they started talking, so they did NOT hear it: "${lines.join(' ').slice(0, 500)}". If any of it answers something they asked, they are still waiting for it: say that part first, in one short clause, then answer what they say now, unless they have just dropped it. Of the rest only what still matters.]`);
  });
  // What the app said by itself (an offer, a heads-up, a reminder), the mind has never seen: a "no, take that
  // away" was then taken to be about its own last answer. All of it from the last half hour
  // goes with what they say next, once: asked about a reminder with a word of the mind's in between, he denied it. A
  // wait line, or the answer to a command of theirs (it interrupts), is none of it.
  let appSaid = [], appLast = false, forThem = false;      // (appLast: the last line said was one of these; forThem: a reminder of theirs, which they answer as they would a question)
  J.on('request:compose', (req) => {
    if (!appSaid.length || req.quiet || !ownWords(req.text)) return;
    const now = Date.now(), l = appSaid.filter((a) => now - a.at < 30 * 60e3); appSaid = [];
    if (!l.length) return;
    const ago = (a) => { const m = Math.round((now - a.at) / 60e3); return m < 1 ? 'just now' : `${m} min ago`; };
    req.prefix.push(`[The app itself said to them, not you, in this order: ${l.map((a) => `"${inert(a.text, 200)}" (${ago(a)})`).join('; ')}. It was in your voice: own it, never deny it.${appLast && now - l[l.length - 1].at < 120e3 ? ' "That" or "it" in what they say now may be about the last of them.' : ''}]`);
  });
  function flushHeld() {
    const keep = J.pendingAsk && J.pendingAsk() ? 180000 : 20000;
    const items = heldSpeech.filter((h) => h.opts.forThem || Date.now() - h.at < keep);      // (a reminder of theirs is said however long they talked: nobody else would)
    // (what waited too long is let go, and that is written down: it stood in memory as said and nothing showed it never was)
    unvoiced(heldSpeech.filter((h) => !items.includes(h)));
    for (const h of heldSpeech) if (!items.includes(h)) J.log(`never said (held ${Math.round((Date.now() - h.at) / 1000)} s while they talked): ${String(h.text).slice(0, 80)}`);
    heldSpeech = [];
    // in order, and never cutting each other off (22 Nov 2026: a mode's "interrupt" ended the time answer held before it)
    items.forEach((h, i) => {
      if (h.opts.ask && (!J.pendingAsk || (J.pendingAsk() || {}).at !== h.opts.ask)) return;      // (a question that was answered meanwhile, on the card)
      if (J.turn && J.turn.dropped(h.opts)) { unvoiced([h]); J.log(`never said (they cut in): ${String(h.text).slice(0, 80)}`); return; }
      // (nor what was said since it was held: that is newer)
      say(h.text, { ...h.opts, interrupt: i === 0 && !!h.opts.interrupt && lastSayAt < h.at, now: true, held: true });
    });
  }
  const sounds = soundRhythm();
  J.on('turn:end', () => sounds.next());
  // What kind of line and how long, for a line that is not said: never its words.
  const lineKind = (text, opts) => `${opts.held ? 'a line that had waited' : opts.part ? 'part of a reply' : opts.interrupt ? 'a line that interrupts' : 'a line'}, ${text.split(/\s+/).length} words`;
  // Remembered (the brain) when it is voiced: a line held and then dropped never was, and a wait line is nothing he said.
  // (a streamed sentence: with its whole block, mind/replies.js; one of those that was dropped is marked as not heard.)
  // Muted it is remembered too, they read it in the window where they write, but one line tried again and again is one.
  let refused = { text: '', at: 0 };
  for (const e of ['typed', 'heard:passed']) J.on(e, () => { refused.text = ''; });      // (asked once more, it is answered once more)
  const remember = (text, o) => { if (!o.part && !o.wait) J.emit('said', { text }); };
  const unvoiced = (l) => { const t = l.filter((h) => h.opts.part).map((h) => h.text).join(' '); if (t) J.emit('unheard', t); };
  function say(text, opts = {}) {
    if ((opts.part || opts.mind) && J.asking) text = J.asking.muffle(text);      // (the question that waits is the app's to ask: engine/guard/asks.js)
    const tagged = sounds.pass(String(text || '').trim());   // his sounds in measure (engine/settings/text.js)
    text = noTags(tagged);           // his sounds ([chuckle], [sigh]) only reach the natural voice
    J.emit('speech:before', text);   // idle: the natural voice is woken for it
    if (!text) return false;
    // (26 Dec 2026, a week of logs: 25 replies went unheard while he was muted, and nothing in the log said that a
    // line had been refused, or why.)
    if (isMuted() || settings.volume === 0) {
      if (text !== refused.text || Date.now() - refused.at > 60e3) remember(text, opts);
      refused = { text, at: Date.now() };
      J.log(`not said: ${isMuted() ? 'muted' : 'volume 0'} (${lineKind(text, opts)})`);
      return false;
    }
    if (!other && sapiMode() && Date.now() - J.bootAt < 20000) {                 // still starting up: Kokoro is loading, not broken
      // (15 Dec 2026: such a line went without a trace. What kind of line and how long, never its words.)
      J.log(`not said: the voice was not up yet, ${Math.round((Date.now() - J.bootAt) / 1000)} s after the start (${lineKind(text, opts)})`);
      if (opts.mind || opts.question) remember(text, opts);           // (they can read these: an answer, a question on its card)
      return false;
    }
    if (!opts.now && (J.s.earState === 'listening' || J.s.earState === 'transcribing')) {
      heldSpeech.push({ text, opts, at: Date.now() });
      J.log(`held while he talks: ${text.slice(0, 60)}`);
      return true;
    }
    // (what still waits from before is older: it is said first. "Done." and then "It could not be done." came out the wrong way round)
    if (opts.part && !opts.now && !opts.interrupt && heldSpeech.length) flushHeld();
    lastSayAt = Date.now();
    remember(text, opts);
    if (opts.part || opts.mind) appLast = false; else if (!opts.interrupt && !opts.wait && !opts.question) { appSaid = [...appSaid, { text, at: lastSayAt }].slice(-6); appLast = true; }
    forThem = !!opts.forThem;
    try { fs.writeFileSync(f('say.txt'), text); } catch {}
    recent.push({ t: Date.now(), text }); if (recent.length > 8) recent.shift();
    J.tellEar(`saying ${text.replace(/\s+/g, ' ').slice(0, 800)}`);   // so the listener can tell his voice from Assistant's
    if (J.hasMain()) J.send({ t: 'spot', text });                     // the page highlights what he is talking about
    J.emit('spoken', { text, interrupt: !!opts.interrupt, wait: !!opts.wait });   // (mind/place.js: how far he gets in it)
    if (other) { other.send({ t: 'say', text, interrupt: !!opts.interrupt }); return true; }
    if (sapiMode()) { sapiSay(text, !!opts.interrupt); return true; }
    write({ op: 'say', ...engine(), text: settings.voiceEngine === 'chatterbox' ? tagged : text, voice: currentVoice(), speed: speedFor(text, opts.pace), volume: settings.volume == null ? 1 : settings.volume, interrupt: !!opts.interrupt });
    return true;
  }
  function isSpeaking() {
    if (other) return other.speaking;
    if (T.speaking) return true;
    const pid = speakerPid();
    if (!pid) return false;
    try { process.kill(pid, 0); return true; } catch { return false; }
  }
  function hush() {
    J.emit('voice:hushed');
    if (other) return other.send({ t: 'hush' });
    write({ op: 'stop', at: Date.now() });   // (when it was asked: the daemon times the stop from here, for the log)
    sapiQueue.length = 0;
    const pid = speakerPid();
    if (pid) execFile('taskkill', ['/F', '/T', '/PID', String(pid)], () => {});
  }
  function lastSpoken() { try { return fs.readFileSync(f('say.txt'), 'utf8').slice(0, 400); } catch { return ''; } }
  // the END of what he said: a 75-word answer is past 400 characters, and its closing question is what matters here
  function lastSpokenEnd() { try { return fs.readFileSync(f('say.txt'), 'utf8').trim().slice(-200); } catch { return ''; } }
  function voiceLevel() {
    try {
      const [v, b] = fs.readFileSync(f('level.txt'), 'utf8').trim().split(' ');
      const k = 1 / Math.max(0.15, settings.volume == null ? 1 : settings.volume);   // measured after the volume: undo it
      return { v: Math.min(1, (parseFloat(v) || 0) * k), b: b ? b.split(',').map((x) => Math.min(1, Number(x) * k)) : [] };
    } catch { return { v: 0, b: [] }; }
  }

  // After a spoken reply really ended: listen for an answer without the wake word (follow-up mode), and always,
  // for longer, when he asked a question himself. The pause stops Assistant hearing his own voice.
  // The listener is told the moment he starts or stops, by the voice daemon's own event; the watch below only adds the
  // Windows voice. (It used to be the watch alone, up to 250 ms late: what they answered in that time was not kept.)
  let toldSpeaking = false;
  function tellSpeaking() {
    const on = isSpeaking();
    if (on !== toldSpeaking) { toldSpeaking = on; J.tellEar(`speaking ${on ? 1 : 0}`); }
    return on;
  }
  // Is what he just said something they asked for? A greeting or a reminder in the middle of a talk with
  // someone else would open the listening too, and he would answer that talk. Theirs: they spoke to him in the last two minutes,
  // or it is the mind's answer to a request of theirs, however long that took.
  let passedAt = 0, theirs = false;
  const recently = () => Date.now() - Math.max(J.s.lastSubmit || 0, passedAt) < 120e3;
  J.on('heard:passed', () => { passedAt = Date.now(); });
  J.on('request', (r) => { theirs = !(r && r.quiet) && (recently() || (theirs && !!J.s.turnOpen)); });       // (one that joins a long turn takes nothing away)
  const askedFor = () => recently() || (theirs && !appLast);
  // Another app is recording: they are talking to someone else (features/presence/activity.py writes it down)
  const onCall = () => { const a = J.L.recentActivity && J.L.recentActivity(1)[0]; return !!(a && a.mic && Date.now() / 1000 - a.t < 6 * 3600); };
  let wasSpeaking = false, pendingFollow = false, wasMuted = isMuted(), voiceSent = '', voiceSentAt = 0, saidNow = lastSpoken(), saidReadAt = Date.now();
  setInterval(() => {
    const speaking = tellSpeaking();
    // Muted from the tray (a file, nothing more): what is being said stops, and what waited to be said is let go.
    // (11 Dec 2026: the line under way went on to its end, and the ones held came out afterwards.)
    const muted = isMuted();
    if (muted && !wasMuted) { if (speaking || heldSpeech.length) J.log('muted: what was being said or waiting is dropped'); heldSpeech = []; hush(); }
    wasMuted = muted;
    if (muted !== muteKnown) muteChanged(muted, `its file was ${muted ? 'put there' : 'taken away'}, not by the app`);
    if (wasSpeaking && !speaking) { speechEndedAt = Date.now(); pendingFollow = true; }
    if (speaking) { pendingFollow = false; J.emit('speech:started'); }
    if (pendingFollow && !speaking && Date.now() - speechEndedAt > 900) {
      if (Date.now() - speechEndedAt > 20000) pendingFollow = false;
      else if ((Date.now() - J.s.lastOut > 2500 && !J.s.thinking) || (J.asking && J.asking.put())) {
        pendingFollow = false;
        // (25 Dec 2026: ...or a question is waiting for their yes, engine/guard/asks.js, whatever his last sentence ended in:
        // "I am about to empty the list." opened no listening, and the yes was said to nobody)
        // ("If you want it moved, say so." asks as much as a question does)
        const waits = !!(J.pendingAsk && J.pendingAsk()), asked = waits || forThem || /\?["')\]]?\s*$|(?<!\b(?:i'd|i|would|they) )\bsay (?:so|the word)\b[^.!?]*[.!?]*$/i.test(lastSpokenEnd());
        // ("Mm, five more minutes", to a reminder that had just sounded, was turned down as nobody's)
        if (forThem && J.openTalk && !onCall()) J.openTalk();
        if (asked) J.emit('asked');
        // (on a call only for a yes something waits for: anything else they say is for the other side. His name still works)
        if ((settings.follow || asked) && J.s.earState === 'standby' && !(J.idleMode && J.idleMode.off()) && (waits || !onCall())) {
          if (asked || askedFor()) J.tellEar(asked ? 'listen 20' : J.listenFor && J.listenFor() ? `listen ${J.listenFor()}` : 'listen');
          else if (J.openTalk) J.openTalk();         // (in Open conversation: only words that sound meant for him)
        }
      }
    }
    wasSpeaking = speaking;
    // told to the screens when it changes (and every five seconds, for one that just connected): this ran four times a
    // second, each time reading the file of what was last said and sending the same thing
    if (J.clients.size) {
      if (lastSayAt > saidReadAt || Date.now() - saidReadAt > 5000) { saidNow = lastSpoken(); saidReadAt = Date.now(); }
      const now = `${speaking ? 1 : 0}${muted ? 1 : 0}${saidNow}`;
      if (now !== voiceSent || Date.now() - voiceSentAt > 5000) { voiceSent = now; voiceSentAt = Date.now(); J.send({ t: 'voice', speaking, muted, said: saidNow }); }
    }
  }, 250);
  setInterval(() => { if (J.clients.size && isSpeaking()) { const r = voiceLevel(); J.send({ t: 'vlevel', v: r.v, b: r.b }); } }, 70);
  setInterval(() => write({ op: 'ping' }), 10000);
  J.on('ear:state', (s) => { if ((s === 'standby' || s === 'paused') && heldSpeech.length) setTimeout(flushHeld, 350); });

  J.onMessage('mute', (m) => setMuted(!!m.on, 'the switch in a window'), 'inner');
  // A voice: "chatterbox" (the natural English voice, when it is installed) or one of Kokoro's voices, which
  // also switches back to Kokoro, so picking George really gives George
  // one way to change his voice, from Settings (engine/settings/settingsdesk.js), a spoken "switch to Emma", or the mind (/voice-pick): it is
  // saved and the very next line is in it (each line carries its voice; no restart). Settings, if open, is told (voice:changed).
  function setVoice(name) {
    let ok = false;
    if (name === 'chatterbox' && hasChatterbox()) { settings.voiceEngine = 'chatterbox'; settings.chatterboxVoice = ''; ok = true; }
    else if (String(name).startsWith('chatterbox:') && hasChatterbox() && library()[name]) {
      settings.voiceEngine = 'chatterbox'; settings.chatterboxVoice = library()[name].file; ok = true;
    }
    else if (VOICES.includes(name)) { fs.writeFileSync(f('voice.txt'), name); settings.voiceEngine = 'kokoro'; ok = true; }
    if (ok) { J.save(); warm(); J.emit('voice:changed', name); J.log(`voice: now ${name}`); }
    return ok;
  }
  // a voice by its spoken name: "Emma", "George's", "your own", "the default"
  function findVoice(said) {
    const t = String(said || '').toLowerCase().replace(/['’]s\b/g, '').replace(/\b(?:the|voice|one|please|clean|natural)\b/g, ' ').trim();
    if (!t) return null;
    if (/^(?:your )?(?:own|default|normal|original|usual|standard|chatterbox)$/.test(t.replace(/\s+/g, ' '))) return hasChatterbox() ? 'chatterbox' : null;
    const words = t.split(/\s+/);
    for (const [k, v] of Object.entries(library())) if (words.includes(String(v.label).split(/[\s·]+/)[0].toLowerCase())) return k;
    if (!hasChatterbox()) for (const v of VOICES) if (words.includes(v.split('_')[1])) return v;
    return null;
  }
  // "which voices do you have?": said like a person
  function voiceNames() {
    const names = Object.values(library()).map((v) => String(v.label).split(/[\s·]+/)[0]);
    if (!names.length) return 'Just the one, my own.';
    return `I've got ${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}, plus my own default voice. Just say "switch to" and a name.`;
  }
  // said in the new voice, never the same line twice in a row (22 Nov 2026: "Sure, this is X. How do I sound?" eight times)
  const SWITCH = [(n) => `There we go, it's ${n}. How's this?`, (n) => `${n} here. What do you think?`, (n) => `Right, I'm ${n} now. Better or worse?`,
    (n) => `[happy] Hi, ${n} speaking. How do I sound?`, (n) => `Okay, this is ${n}. Keep it, or try another?`, (n) => `Switched to ${n}. Does that suit you?`];
  let lastSwitch = -1;
  function switchLine(k) {
    let i; do { i = Math.floor(Math.random() * SWITCH.length); } while (i === lastSwitch && SWITCH.length > 1);
    lastSwitch = i;
    const n = voiceName(k);
    return k === 'chatterbox' ? ['Back to my own voice. Better?', "There, that's my own voice again.", 'My usual voice. How does that feel?'][Math.floor(Math.random() * 3)] : SWITCH[i](n);
  }
  const voiceName = (k) => (k === 'chatterbox' ? 'my own voice' : (library()[k] ? String(library()[k].label).split(/[\s·]+/)[0] : String(k).split('_').pop()));
  J.route('/voice-pick', (req, res) => J.readBody(req, (m) => {
    // the mind (voices.py use NAME): {"name"} -> {"ok", "voice", "say"}; no name: the list
    const k = m && m.name ? findVoice(m.name) || (library()[m.name] || VOICES.includes(m.name) || m.name === 'chatterbox' ? m.name : null) : null;
    const out = !m || !m.name ? { ok: true, say: voiceNames(), voices: voiceLabels() }
      : k && setVoice(k) ? { ok: true, voice: k, say: switchLine(k) }
        : { ok: false, say: `I don't have a voice called ${m.name}. ${voiceNames()}` };
    res.writeHead(200, { 'Content-Type': 'application/json' }).end(JSON.stringify(out));
  }));
  J.onMessage('hush', () => hush(), 'inner');
  // While he is being spoken to or is thinking, the graphics card is kept from dozing: it dozes after five seconds
  // without work, and his first line then came 130 to 160 ms late and a transcription 60 to 95 ms (24 Nov 2026,
  // measured; engines/chatterbox_worker.py does the 60 ms of work every 2.5 s). Not for longer than 45 s at a
  // stretch (a long task lets it doze), never with a game in front (the daemon knows), and nothing at rest.
  let awakeSince = 0, awakeAt = 0;
  setInterval(() => {
    const busy = J.s.earState === 'listening' || J.s.earState === 'transcribing' || J.s.thinking;
    if (settings.voiceEngine !== 'chatterbox' || !busy) { awakeSince = 0; return; }
    const now = Date.now(); awakeSince = awakeSince || now;
    if (now - awakeSince > 45000 || now - awakeAt < 2000) return;
    awakeAt = now; write({ op: 'awake' });
  }, 250).unref();
  // The same moment, for the sound output (15 Dec 2026, a week of logs/voice.jsonl: 97 ms of every start of a reply
  // is not the voice at all; the first line after a quiet spell pays for the sound system being started again, 31 ms,
  // and the output being opened). He said the wake word, or is being listened to, or the answer is being made: the
  // daemon is told ({op:'open'}, tts_daemon.py open_ahead) and has the output open before there is a line to say.
  // With either voice; not while muted or silent (nothing will be said), not for longer than 45 s at a stretch, and
  // nothing at rest: the daemon closes the output as ever, six seconds after the last of these.
  let outSince = 0, outAt = 0;
  function outAhead() {
    if (!T.proc || !T.ready || isMuted() || settings.volume === 0) return;
    outAt = Date.now(); write({ op: 'open' });
  }
  J.on('addressed', () => { outSince = outSince || Date.now(); outAhead(); });
  setInterval(() => {
    const busy = J.s.earState === 'listening' || J.s.earState === 'transcribing' || J.s.thinking;
    if (!busy) { outSince = 0; return; }
    const now = Date.now(); outSince = outSince || now;
    if (now - outSince > 45000 || now - outAt < 2000) return;
    outAhead();
  }, 250).unref();
  // he just spoke another language: the natural voice loads it now, so it is ready by the time the answer comes
  J.on('request', () => {
    if (settings.voiceEngine !== 'chatterbox') return;
    const g = require('../../core/engine/settings/languages').ofLine(J.s.lastUserText || '');
    if (g && g !== 'en') write({ op: 'prepare', lang: g });
  });
  J.route('/say', (req, res) => J.readBody(req, (m) => {
    // the harness's end-of-reply hooks only matter while its own log is not being followed
    if (m.source === 'hook' && J.harness && J.harness.followsLog()) { res.writeHead(200).end('ok'); return; }
    let spoken = L.shorten(m.text, J.s.lastUserText, settings.maxChars);
    if (m.source === 'hook' && J.unsaid) { spoken = J.unsaid(spoken); if (!spoken) { J.log('hook: already said'); res.writeHead(200).end('ok'); return; } }
    const ok = say(spoken, { interrupt: m.interrupt !== false, mind: m.source === 'hook' });
    res.writeHead(ok ? 200 : 503).end(ok ? 'ok' : 'no');
  }));
  J.route('/stop', (req, res) => { hush(); res.writeHead(200).end('ok'); });

  Object.assign(J, {
    VOICES, voiceChoices, voiceLabels, chosenVoice, setVoice, findVoice, voiceNames, voiceName, switchLine, say, hush, isSpeaking, lastSpoken, lastSpokenEnd, isMuted, setMuted, voiceDown: () => (noVoice || other || !sapiMode() ? '' : T.readyAt || T.deaths.length ? 'voice' : 'start'), currentVoice, voiceLevel, warmVoice: warm,
    speechEndedAt: () => speechEndedAt, lastSayAt: () => lastSayAt, voicePieces: () => !other && !sapiMode(), heldSpeech: () => heldSpeech.length,   // (lines kept back while they talk)
    recentSaid: (ms) => recent.filter((r) => Date.now() - r.t < ms).map((r) => r.text),
    tts: T, ttsWrite: write, startTts: start,
  });
};
