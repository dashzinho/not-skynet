// What fills each part (hearing, voice, the small helpers) is named in the person's settings file, from the one table
// (engine/plugs/catalogue.json). Two things of it are the app's: whether a key was found for a part (found or not, never the
// key), and putting several parts back at once, with what has to start again when a part changes (features/models/fulllocal.js).
//
// (25 Dec 2026: the Models panel of the old settings window chose each part with a click and took a pasted key. It
// went with that window. Settings on the brain's screen shows where the words go and changes none of it: a part and
// its key are for the person's own hand, in config/settings.json and config/keys.json.)
// Offers J.models.state() and J.models.put(values).
'use strict';
const fs = require('fs');
const path = require('path');
const CAT = require('./catalogue');

const PARTS = Object.keys(CAT.parts);

module.exports = function models(J) {
  const P = J.P, settings = J.settings;
  const keys = () => { try { return JSON.parse(fs.readFileSync(path.join(P.CONFIG, 'keys.json'), 'utf8').replace(/^\uFEFF/, '')) || {}; } catch { return {}; } };
  // is there a key for this part's setting? -> null (none is needed), true or false. Never the key.
  function keyFound(part, value) {
    const p = CAT.parts[part], kind = CAT.kindOf(value), pr = CAT.providers[kind];
    if (!value || !String(value).includes(':') && !pr) return null;
    if (!pr || pr.auth === 'none' || !CAT.remote(value, p.does)) return null;
    const ks = keys();
    const found = !!(String(process.env[`NOTSKYNET_${p.key.toUpperCase()}_KEY`] || '').trim() || String(ks[p.key] || '').trim() || (CAT.vendor(kind) && String(ks[kind] || '').trim()));
    return kind === 'server' && !found ? null : found;       // (a server of your own may want no key at all)
  }
  const state = () => PARTS.map((part) => ({ part, key: keyFound(part, String(settings[CAT.parts[part].setting] || '').trim()) }));
  function apply(part) {
    if (part === 'hearing') {
      // the listener reads its engine as it starts: started again, as a repair of its own is (no incident)
      const E = J.ear;
      if (E && E.proc) { E.healing = true; J.log('hearing: its engine was changed; the listener is started again'); try { E.proc.kill(); } catch {} }
    } else if (part !== 'voice') J.emit('models:changed', { part });      // (the voice's engine is read for every line; a helper lets go of its session: mind/helpermodel.js follow)
  }
  // several at once, with nothing asked: values that were in use before (features/models/fulllocal.js). { part: value or '' }
  function put(values) {
    const changed = Object.keys(values).filter((part) => String(settings[CAT.parts[part].setting] || '') !== String(values[part] || ''));
    for (const part of changed) { if (values[part]) settings[CAT.parts[part].setting] = values[part]; else delete settings[CAT.parts[part].setting]; }
    J.save();
    for (const part of changed) apply(part);
  }

  J.models = { state, put };
};
