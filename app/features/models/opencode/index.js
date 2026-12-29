// OpenCode as Assistant's harness: a headless OpenCode server (server.js) with his instructions as its agent, models
// of his choice (any provider/model OpenCode knows) and an automatic move to the next free model when one runs out.
// The terminal pane shows OpenCode's own interface attached to the same session. See harnesses/README.md.
'use strict';
const fs = require('fs');
const path = require('path');
const OC = require('./server');

const label = 'OpenCode';

// what can be switched inside it: its model ("switch to OpenCode" alone keeps the last one)
function describe(J) {
  const m = J.of('opencode').model || OC.DEFAULT_MODEL;
  return [{ id: m, label: m.split('/').pop().replace(/-free$/, ''), active: true, available: true }];
}

// His skills (his brain's and his abilities'), listed so the model can read and follow the matching one
function skillIndex(J) {
  const rows = [];
  for (const s of J.abilities.allSkills()) {
    const f = path.join(s.dir, 'SKILL.md');
    try {
      const d = /^description:\s*(.+)$/m.exec(fs.readFileSync(f, 'utf8').slice(0, 1500));
      rows.push(`- ${s.name}: ${d ? d[1].trim() : ''} (${J.P.fwd(f)})`);
    } catch {}
  }
  if (!rows.length) return '';
  return '\n\nSKILLS\n- These are step-by-step guides for things ' + J.P.person().he + ' ask' + J.P.person().s + ' for often. When a request matches one, first read its SKILL.md with the ' +
    'read tool and follow it; skip any step that needs a tool you do not have (connectors, Claude in Chrome) and say in one sentence what you skipped. ' +
    'Never make up results you did not get from a tool.\n' + rows.join('\n');
}
const ADDENDUM = '\n\nYou are running in OpenCode, not Claude Code: your tools are bash, read, write, edit, glob, grep, webfetch and task ' +
  '(where these instructions say Bash, Read, Write or Edit, use those). Claude.ai connectors (Gmail, Calendar, Drive) and the Claude in Chrome ' +
  'extension are not available here: when something needs them, say so in one sentence and suggest switching Assistant to Claude Code.';

function create(J) {
  const pty = J.require('node-pty');
  const opts = () => J.of('opencode');
  let session = null, term = null, ready = false;
  const prompt = () => J.composePrompt('opencode', skillIndex(J) + ADDENDUM).replace(/through Claude Code/g, 'through OpenCode');

  function start({ cols, rows }) {
    const s = new OC.OpenCodeSession({ assistant: J.P.ROOT, cwd: J.P.HOME, log: J.log, onEvent: (ev) => { if (session === s) J.emit('harness', ev); },
      system: prompt, model: () => opts().model || '', local: () => J.settings.local, configPath: J.P.data('opencode.json'),
      helpers: () => Object.fromEntries(Object.entries(J.helperParts || {}).map(([k, v]) => [k, v.system])) });
    session = s;
    s.server.onExit = (c) => { if (session === s) J.harnessExited(`OpenCode server exited ${c}`, self); };
    s.start().then(({ url, sid, password }) => {
      if (session !== s) return;
      const view = () => {             // the terminal pane: OpenCode's own interface, attached to the same session
        const exe = OC.findOpencode();
        if (!exe || session !== s) return;
        term = pty.spawn(exe, ['--server', url, '--session', sid, '--auto'], { name: 'xterm-256color', cols, rows, cwd: J.P.HOME, env: { ...process.env, OPENCODE_SERVER_PASSWORD: password } });
        const mine = term;
        mine.onData((d) => J.termOut(d));
        mine.onExit(() => { if (term !== mine) return; term = null; if (session === s) setTimeout(view, 3000); });
      };
      view();
      ready = true;
      J.harnessReady(self);
    }).catch((e) => { if (session !== s) return; J.healer.incident('session', `OpenCode did not start: ${e.message}`, 'trying again'); J.harnessExited(e.message, self); });
  }
  function stop() {
    const s = session; session = null; ready = false;
    if (s) s.stop();
    if (term) { const t = term; term = null; try { require('child_process').execFile('taskkill', ['/F', '/T', '/PID', String(t.pid)], () => {}); } catch {} }
  }
  function errorLine(e) {
    e = String(e || '');
    if (session && session.here) return 'The model on this PC did not answer. Ask me again, or say back online.';
    if (/does not support tools/i.test(e)) return "This model can't use tools, so I can't do much with it. Pick another model in the settings.";
    if (/usage limit|limit reached/i.test(e)) return 'Every free OpenCode model has hit its usage limit for now. Switch me back to Claude Code, or try again later.';
    if (/credits|max_tokens|insufficient|quota|billing|payment|spend limit/i.test(e)) return "That OpenCode model needs credits I don't have. Switch me to a free model.";
    if (/rate.?limit|429|overloaded|too many requests/i.test(e)) return 'The free model is overloaded right now. Give it a minute and ask again.';
    return "I can't reach the OpenCode model right now. Give it a minute and ask again.";
  }
  const self = {
    start, stop,
    alive: () => !!(session && session.alive()),
    session: () => (ready ? session : null),          // (for a helper's small session on the same server: mini below)
    send: (text) => session.send(text),
    interrupt: () => { if (session) session.abort(); },
    input: (d) => { if (term) term.write(d); },
    resize: (c, r) => { if (term) term.resize(c, r); },
    handleError: () => false,                       // model fallback happens inside the session (server.js)
    errorLine,
    promptAddendum: () => skillIndex(J) + ADDENDUM,
    options: () => [{ id: session ? session.current() : (opts().model || OC.DEFAULT_MODEL), label: (session ? session.current() : (opts().model || OC.DEFAULT_MODEL)) || '', active: true, available: true }],
    // a new model is used from the next request on: no restart needed
    // (one on this PC needs its server started and its settings written: a new session)
    select: (id) => { opts().model = id; J.save(); return OC.LOCAL.test(id) || (session && session.here) ? 'restart' : 'live'; },
    // a model on this PC is loaded for the first answer, which can take over a minute on a full graphics card
    hungAfter: () => (session && session.here ? 180e3 : 0),
    checks: () => (self.alive() ? [] : ['OpenCode is not running']),
    status: () => ({ model: session ? session.current() : null }),
    followsLog: () => true,
    watch: () => {},
  };
  return self;
}

// "switch to OpenCode with deepseek": picking a model by name
function choose(J, id) { const o = J.of('opencode'); if (o.model === id) return false; o.model = id; return true; }

// A small session of this harness, for a helper (mind/helpermodel.js fill): a session of its own on the server the
// conversation runs on, with the helper's instructions as its agent and no tool at all (server.js OpenCodeMini). Its
// model is the one named, else "helperModel" in this harness's options, else the model the conversation is on.
// Only while OpenCode is the harness in use (there is no server otherwise), and never for a picture.
function mini(J, { part, sees, model }) {
  if (sees) return null;
  const m = model || J.of('opencode').helperModel || '';
  return { id: `opencode:${m || 'its model'}`, label: `OpenCode (${m || 'the model it runs on'})`, model: m || 'opencode',
    make: (h) => new OC.OpenCodeMini({ ...h, agent: `helper-${part}`, model: () => m, session: () => (J.harness && J.harness.id === 'opencode' && J.harness.session ? J.harness.session() : null) }) };
}

module.exports = { id: 'opencode', label, aliases: ['open code'], describe, choose, create, mini, OC, skillIndex };
