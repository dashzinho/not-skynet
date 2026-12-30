// What others wrote reached the mind in a note of the app's own, with no tool of its own at work: written down the way
// guard_trust.py writes what a tool read, so that the turn counts as one that read from outside. false: it could not be
// written, and then the note must not be sent. helper: it counts whatever they say meanwhile.
'use strict';
const fs = require('fs'), path = require('path');
module.exports = function noted(P, what, helper = false) {
  const f = path.join(P.STATE, 'outside.json');
  let was = []; try { was = JSON.parse(fs.readFileSync(f, 'utf8')); } catch {}
  return P.writeJson(f, [...(Array.isArray(was) ? was : []).slice(-19), { at: Date.now() / 1000, what, helper }]);
};
