// His PC and Assistant: the modes he can choose by voice, and Assistant knowing his own state.
//   "low power mode"   nothing on the graphics card: the ears and the voice on the processor
//   "full power"       the natural voice whatever the load (only critical memory still lets it go)
//   "automatic mode"   the watcher decides (the default; app/core/engine/run/resources.py): while a game is open he yields to it,
//                      and voice and hearing leave the card after a minute unused. "Game mode" was a mode of its own
//                      until 27 Dec 2026; the words now give this one.
//   "go to sleep"      idle at once (engine/run/idle.js): asleep until "Wake up, Assistant"
// The mode is kept across restarts (settings.resourceMode). Whenever his state is not the plain normal one (a game
// in front, the twin speaking, idle, a mode), every request tells him in one bracket line, so he can explain it and
// never pretends otherwise. Offers J.pcmode: { set(mode), state(), line() }.
'use strict';
const fs = require('fs');

const LINES = {
  game: ['I do that on my own now: when a game is open, I stay light.'],
  low: ['Low power mode. Nothing on your graphics card now.', 'Low power. I\'m off the graphics card.'],
  max: ['Full power. My best voice, whatever else is running.', 'Full power mode.'],
  auto: ['Automatic mode. I\'ll adapt to what you\'re doing.', 'Back to automatic.'],
};

module.exports = function pcmode(J) {
  const settings = J.settings;
  const st = { res: null, engine: 'chatterbox', why: '', idle: false };
  const file = J.P.data('resources-mode.json');
  const write = (mode) => { try { fs.writeFileSync(file, JSON.stringify({ mode, at: Date.now() / 1000 })); } catch {} };
  if (settings.resourceMode === 'game') settings.resourceMode = undefined;   // held on before it went
  write(settings.resourceMode || 'auto');                 // the watcher reads it

  function set(mode, o) {
    if (mode === 'idle') { J.idleMode && J.idleMode.sleep(o); return `Going to sleep. Say wake up${J.P.assistant ? `, ${J.P.assistant()},` : ''} when you need me.`; }
    if (!LINES[mode]) return null;
    const said = mode; if (mode === 'game') mode = 'auto';
    settings.resourceMode = mode === 'auto' ? undefined : mode; J.save();
    write(mode);
    J.log(`pc mode: ${mode}`);
    const l = LINES[said]; return l[Math.floor(Math.random() * l.length)];
  }

  if (J.onMessage) J.onMessage('pcmode', (m) => { if (['auto', 'low', 'max'].includes(m.mode)) set(m.mode); }, 'inner');   // Settings (engine/settings/settingsdesk.js)
  J.on('pc:resources', (m) => { st.res = m; });
  J.on('pc:engine', (m) => {
    if (['chatterbox', 'kokoro', 'idle'].includes(m.name)) { st.engine = m.name; st.why = m.why || ''; }
    if (m.name === 'chatterbox-loading' && st.engine !== 'chatterbox') { st.engine = 'loading'; st.why = ''; }
  });
  J.on('idle', (on) => { st.idle = !!on; if (!on && st.engine === 'idle') st.engine = 'chatterbox'; });

  // one line for his prompt, only when something is not the plain normal (no noise otherwise)
  function line() {
    if (settings.voiceEngine !== 'chatterbox' && !st.res) return '';
    const r = st.res || {}, parts = [];
    const mode = settings.resourceMode || 'auto';
    if (r.game) parts.push(`a game is in front (${r.game}): you keep out of its way`);
    if (st.engine === 'kokoro') parts.push(`your natural voice is off, your lighter Kokoro twin is speaking${st.why ? ` (${st.why})` : ''}`);
    if (st.engine === 'loading') parts.push('your natural voice is loading back (about ten seconds); until then your Kokoro twin may say a line');
    if (r.level >= 3) parts.push('your hearing is on the processor (the graphics card is taken)');
    if (r.ram_short) parts.push('the PC is short of memory');
    if (mode !== 'auto') parts.push(`${mode} mode, his choice ("automatic mode" undoes it)`);
    if (!parts.length) return '';
    return `[PC: ${parts.join('; ')}. Modes he can say: low power mode, full power, automatic mode, go to sleep.]`;
  }
  J.on('request:compose', (req) => { const l = line(); if (l) req.prefix.push(l); });

  // "which mode are you in?" (22 Nov 2026: he answered about Claude models): his PC mode, said like a person
  const NAMES = { auto: 'automatic mode', low: 'low power mode', max: 'full power mode' };
  function describe() {
    const r = st.res || {}, mode = settings.resourceMode || 'auto';
    if (st.idle) return "I'm idle right now, nearly off until you need me.";
    const voice = J.voiceName && J.chosenVoice ? J.voiceName(J.chosenVoice()) : '';
    const how = st.engine === 'kokoro' ? 'on my lighter backup voice for now' + (st.why ? `, because ${st.why}` : '')
      : st.engine === 'loading' ? 'with my natural voice loading back' : `with my natural voice${voice && voice !== 'my own voice' ? `, as ${voice}` : ''}`;
    let s = `I'm in ${NAMES[mode] || mode}, ${how}.`;
    if (r.game) s += ` There's a game in front, so I'm keeping out of its way.`;
    if (mode === 'auto') s += " I adapt to whatever you're doing. You can also say low power or full power.";
    else s += ' Say automatic mode to hand it back to me.';
    return s;
  }

  J.pcmode = { set, state: () => ({ ...st, mode: settings.resourceMode || 'auto' }), line, describe };
};
