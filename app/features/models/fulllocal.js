// Full local: everything he thinks, hears and says with runs on this PC, by one sentence ("run full local"), and as it
// was before by another ("back online", or "back to Claude"). For when the usual model cannot be reached, or when
// nothing should go to a model elsewhere. What he looks up on the web still comes from the web.
//
// The model is the person's choice, in settings.json, and runs through OpenCode:
//   "local": { "model": "NAME" }                                         a model Ollama holds
//   "local": { "model": "NAME", "url": "http://127.0.0.1:1234/v1",       one in any other server on this PC that speaks
//              "start": ["C:/.../server.exe", "--port", "1234"],         the OpenAI protocol: its address, how to start
//              "context": 32768 }                                        it (optional), how much the model takes in
// The server is started when it is needed and stopped afterwards (localserver.js). Hearing, the voice and the small
// helpers go with it: one that is set to a service elsewhere is on its built-in or follows the model meanwhile.
// What was there before is kept in settings.localBefore, so it comes back after a restart too.
// Offers J.fullLocal: { set(on, cb), on(), line() }.
'use strict';
const LS = require('./localserver');
const CAT = require('../../core/engine/plugs/catalogue');
const OC = require('./opencode/server');
const { readsHere } = require('../../core/engine/run/instance');
const path = require('path');
const { execFile } = require('child_process');

const HARNESS = 'opencode';
const CLOUD = /^(?:local|(?:opencode:)?ollama)[:/].*[:-]cloud$/i;       // a model Ollama lists here and runs on its own servers

module.exports = function fullLocal(J) {
  const S = J.settings, opts = () => J.of(HARNESS);
  const conf = () => (S.local && typeof S.local === 'object' ? S.local : {});
  const on = () => !!S.localBefore;
  let busy = false;

  // is a part set to something that is not on this PC?
  function goesOut(part) {
    const p = CAT.parts[part], v = String(S[p.setting] || '').trim(), kind = CAT.kindOf(v);
    if (!v) return false;
    if (CLOUD.test(v)) return true;
    if (CAT.remote(v, p.does)) return !(kind === 'local' || (kind === 'server' && LS.here(v.slice(7).split('#')[0])));
    if (p.builtin) return false;                                              // (built in, or an engine the person added)
    if (part === 'pilot' && /^local(?::|$)/i.test(v)) return false;
    return !/^opencode:(?:ollama|local)\//i.test(v);                          // a harness's own model: Claude, Codex, OpenCode's
  }

  // is the built-in hearing on this PC? (never fetched by someone who always used a service)
  const canHear = () => new Promise((r) => execFile(J.P.PY, [path.join(J.P.EARS, 'speechmodel.py'), '--check'], { env: { ...process.env, ...J.P.env() }, windowsHide: true, timeout: 20e3 }, (e) => r(!e)));

  // -> '' or why not, in words to say. Nothing has changed until all of it is known to be there.
  async function start() {
    const c = conf(), name = String(c.model || '').trim(), fixed = process.env.NOTSKYNET_HARNESS;
    if (!name) return 'No model on this PC is chosen yet. You can name one in your settings file: Settings, under Thinking, says where it is.';
    if (!OC.findOpencode()) return 'OpenCode is not on this PC, and a local model runs through it.';
    if (fixed && fixed !== HARNESS) return `I was started to run on ${fixed} only.`;
    if (!LS.here(c.url || LS.ollamaAt())) return 'The address of the local model is not on this PC.';
    const parts = {};
    for (const part of Object.keys(CAT.parts)) if (goesOut(part)) parts[part] = S[CAT.parts[part].setting];
    if ('hearing' in parts && !(await canHear())) return 'My own hearing is not downloaded yet, so I would not hear you there. Run install.ps1 once first.';
    const at = c.url || LS.ollamaAt(), had = LS.started(at);
    const why = await LS.ensure(c.url ? c : {}, J.log);
    if (why) return why;
    if (!c.url) {
      const m = await LS.model(name);
      if (!m || m.away) { if (!had) LS.stop(at); return m ? `${name} runs on Ollama's servers, not on this PC.` : `Ollama has no model called ${name}.`; }
    }
    const o = opts(), to = `${c.url ? 'local' : 'ollama'}/${name}`;
    S.localBefore = { harness: S.harness || J.harnessChosen(), to, pilot: S.pilotFallback || '', model: o.model || '', helper: o.helperModel || '', parts };
    o.model = to;
    if (!OC.LOCAL.test(o.helperModel || '') || CLOUD.test(o.helperModel)) delete o.helperModel;
    delete S.pilotFallback;           // (what the pilot asks when its planner on this PC cannot: mind/pilot.js)
    J.models.put(Object.fromEntries(Object.keys(parts).map((k) => [k, ''])));
    readsHere(J.P, c.url ? { worker: 'local', model: name, url: c.url } : { worker: 'ollama', model: name });       // (what is said now is read tonight)
    J.log(`full local: on (${to})${Object.keys(parts).length ? `; ${Object.keys(parts).join(', ')} moved here` : ''}`);
    J.moveTo(HARNESS, 'full local');
    return '';
  }
  // Everything as it was. What the person changed in the meantime is their choice, and stays.
  function restore() {
    const b = S.localBefore, o = opts();
    delete S.localBefore;
    if (o.model === b.to) { if (b.model) o.model = b.model; else delete o.model; }
    if (b.helper && !o.helperModel) o.helperModel = b.helper;
    if (b.pilot && !S.pilotFallback) S.pilotFallback = b.pilot;
    LS.stop();                      // (the session ends it as well; this is for one that had died already)
    J.models.put(Object.fromEntries(Object.entries(b.parts || {}).filter(([part]) => !S[CAT.parts[part].setting])));
    readsHere(J.P, null);
    J.log('full local: off');
    return b;
  }
  // cb('' or why not, in words to say)
  function set(want, cb = () => {}) {
    if (busy) { cb("I'm still on the last switch. Give me a moment."); return; }
    if (want === on()) { cb(want ? "I'm already running on this PC." : 'Full local is not on.'); return; }
    if (!want) { const b = restore(); J.moveTo(b.harness, 'full local off'); cb(''); return; }
    busy = true;
    start().catch((e) => { J.log(`full local: ${e.message}`); return 'That did not work. My log says why.'; }).then((why) => { busy = false; cb(why); });
  }
  // he was moved some other way ("back to Claude", another model asked for): the rest comes back too
  J.on('harness:switched', () => { if (on() && (J.harnessChosen() !== HARNESS || opts().model !== S.localBefore.to)) restore(); });

  function line() {
    if (on()) return `I'm running fully on this PC, on ${S.localBefore.to.split('/').pop()}. Say back online to undo it.`;
    if (J.harnessChosen() === HARNESS && OC.LOCAL.test(opts().model || '')) return 'My thinking runs on this PC. Say run full local to move the rest here too.';
    return `No, I'm on ${J.harnessDescribe()}. Say run full local to move onto this PC.`;
  }
  J.fullLocal = { set, on, line };
};
