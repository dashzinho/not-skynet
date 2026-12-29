// Who can fill which part (engine/plugs/catalogue.json), for the app's own code: the hub, Settings, the helpers.
// The Python side reads the same file (engine/plugs/engines.py). 19 Dec 2026: the list of services was written out in five
// places in two languages, and the settings window knew none of them.
'use strict';
const fs = require('fs');
const path = require('path');
const C = require('./catalogue.json');

// the provider names that do this ("chat", "hear", "say")
const kinds = (does) => Object.keys(C.providers).filter((k) => C.providers[k].does.includes(does));
// "openai:tts-1@alloy" -> "openai"; "kokoro" -> "kokoro"; nothing -> ''
const kindOf = (value) => String(value || '').trim().split(':')[0].toLowerCase();
// is this setting a provider's (somewhere else), and not a built-in engine or a harness's own model?
const remote = (value, does) => String(value || '').includes(':') && kinds(does).includes(kindOf(value));
// a service that has its own name in keys.json: one with an address of its own that wants a key
const vendor = (kind) => { const p = C.providers[kind]; return !!(p && p.base && p.auth !== 'none'); };

// an engine someone added for a part ("hearing", "voice"): a file, app/features/engines/<part>/<name>.py (app/features/engines/README.md)
const added = (value, part) => { const k = kindOf(value), p = C.parts[part] || {}; return /^[a-z][a-z0-9_]{1,30}$/.test(k) && !C.providers[k] && !(p.builtin && p.builtin[k]) && fs.existsSync(path.join(__dirname, '..', '..', '..', 'features', 'engines', part, `${k}.py`)); };
// is this part's setting something other than a built-in engine?
const outside = (value, part) => remote(value, (C.parts[part] || {}).does) || added(value, part);

module.exports = { providers: C.providers, parts: C.parts, kinds, kindOf, remote, vendor, added, outside };
