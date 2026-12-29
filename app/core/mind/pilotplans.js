// What the screen pilot did for a request, kept so that the same request in the same app is done again without a
// planner being asked. (16 Dec 2026. Saved routines: steps kept by the
// kind and name of a thing, never by a place on the screen, found afresh in the window as it is, and judged afresh by
// the guard every time. There a routine is saved and called by name; here a request is its own name.)
//
// Measured before it was built: of the 3 to 7 s a screen request takes, 2 to 5 s is the planner's answer; reading the
// window, the guard and the pressing are under a second together.
//
// What is kept, and what never is:
//   - only a request that ended as done, with no step failed, refused, repeated or taken from a picture, and only once
//     the planner wrote the very same steps for it TWICE: once may be luck;
//   - press, focus, slide, fill, type, key and wait. A thing is kept as its kind, its name and how it stood (ticked or
//     not, open or closed): one that stands otherwise now is not pressed from memory, the planner is asked;
//   - a typed text only when it stands in his own request, word for word: nothing a model made up is typed again;
//   - nothing with a password field, nothing where two things bear the same name, nothing said about "it", "that",
//     "again" or "the next one", whose meaning is in what came before;
//   - never a yes: what the guard holds for his spoken yes, it holds every time.
// The file holds his requests' words and the names of things in his windows: it stays in the state folder, as the
// logs do.
'use strict';
const FILES = require('../engine/settings/paths');   // (readObject, writeJson: one way to read and write a JSON file)

const LEARN = 2, KEEP = 80, WORDS = 30;
const RELATIVE = /\b(?:it|that one|this one|them|again|next|previous|another|other|same|here|there|more|back)\b/i;
const HOW = /\b(?:unchecked|checked|mixed|closed|open|selected)\b/g;

// What is said around a request and is not the request: the words before it (LEAD), the app or window it names first
// (PLACE), a full stop and a "please" after it. The pilot (mind/pilot.js) reads a request through the same three.
const LEAD = /^(?:(?:hey|ok(?:ay)?|now|then|and|please|assistant|can you|could you|just)[,.]?\s+)*/i;
const PLACE = /^in (?:the |this |my )?[\w .+-]{2,30}?(?: app| window)?,\s*/i;
const strip = (text) => String(text || '').trim().replace(LEAD, '').replace(PLACE, '').replace(/[\s.!]+$/, '').replace(/,? please$/i, '');
const norm = (goal) => strip(String(goal || '').toLowerCase()).replace(/\s+/g, ' ').trim();
const fits = (goal) => { const g = norm(goal); return g.length >= 4 && g.split(' ').length <= WORDS && !RELATIVE.test(g) && !/\?$/.test(String(goal).trim()); };
const how = (row) => (String(row.state || '').match(HOW) || []).join(' ');
// the one thing of that kind and name that can be pressed, or null when there is none or more than one of the name
function one(table, kind, name) {
  if (!table || !table.rows || !name || name.length >= 60) return null;
  const same = [...table.rows.values()].filter((r) => r.name.toLowerCase() === name.toLowerCase());
  return same.length === 1 && same[0].kind === kind && !/disabled|password field/.test(same[0].state) ? same[0] : null;
}
const within = (text, goal) => !!text && String(goal).toLowerCase().includes(String(text).toLowerCase());

// One group of steps as the planner wrote them for this list, in the shape that is kept. null: not to be kept.
function keep(steps, table, goal) {
  const out = [];
  for (const st of steps) {
    if (st.nth) return null;
    if (st.verb === 'press' || st.verb === 'focus') { const row = one(table, st.kind, st.name); if (!row) return null; out.push({ verb: st.verb, kind: st.kind, name: row.name, how: how(row) }); }
    else if (st.verb === 'slide') { const row = one(table, 'slider', st.name); if (!row || !new RegExp(`(?<![\\d.])${String(st.to).replace('.', '\\.')}(?![\\d])`).test(goal)) return null; out.push({ verb: 'slide', kind: 'slider', name: row.name, to: st.to }); }
    else if (st.verb === 'put') { const row = one(table, 'edit', st.into); if (!row || !within(st.text, goal)) return null; out.push({ verb: 'put', kind: 'edit', into: row.name, text: st.text }); }
    else if (st.verb === 'type') { if (!within(st.text, goal)) return null; out.push({ verb: 'type', text: st.text }); }
    else if (st.verb === 'key') out.push({ verb: 'key', key: st.key });
    else if (st.verb === 'wait') out.push({ verb: 'wait', s: st.s });
    else return null;
  }
  return out.length ? out : null;
}
// A kept group as steps for the window as it is now. null: something of it is not there as it was.
function live(group, table) {
  const out = [];
  for (const k of group) {
    if (k.verb === 'press' || k.verb === 'focus' || k.verb === 'slide') {
      const row = one(table, k.kind, k.name);
      if (!row || (k.verb !== 'slide' && how(row) !== k.how)) return null;
      out.push(k.verb === 'slide' ? { verb: 'slide', name: row.name, kind: 'slider', to: k.to } : { verb: k.verb, name: row.name, kind: row.kind });
    } else if (k.verb === 'put') { const row = one(table, 'edit', k.into); if (!row) return null; out.push({ verb: 'put', into: row.name, text: k.text }); }
    else if (k.verb === 'type') out.push({ verb: 'type', text: k.text });
    else if (k.verb === 'key') out.push({ verb: 'key', key: k.key });
    else if (k.verb === 'wait') out.push({ verb: 'wait', s: k.s });
    else return null;
  }
  return out;
}

// file: where they are kept. Read at each use: a few kilobytes, and another round of the app may have written it.
function store(file) {
  const read = () => FILES.readObject(file);
  const write = (o) => {
    const keys = Object.keys(o).sort((a, b) => (o[b].t || 0) - (o[a].t || 0)).slice(0, KEEP), out = {};
    for (const k of keys) out[k] = o[k];
    FILES.writeJson(file, out);
  };
  const key = (app, goal) => `${String(app || '').toLowerCase()}\n${norm(goal)}`;
  return {
    // the groups to do again, or null: not known, or not yet written the same way twice
    find(app, goal) { if (!app || !fits(goal)) return null; const e = read()[key(app, goal)]; return e && e.seen >= LEARN && Array.isArray(e.groups) && e.groups.length ? e : null; },
    // a clean run of the planner's: counted when it is the one that is known, kept anew when it is another
    learn(app, goal, groups, text) {
      if (!app || !fits(goal) || !groups.length || groups.length > 4) return;
      const o = read(), k = key(app, goal), was = o[k], same = was && JSON.stringify(was.groups) === JSON.stringify(groups);
      o[k] = { groups, text: /\d/.test(String(text).replace(/\d+(?:[.,]\d+)?/g, (n) => (within(n, goal) ? '' : n))) ? '' : String(text || '').slice(0, 200), seen: same ? Math.min(99, was.seen + 1) : 1, t: Date.now() };
      write(o);
    },
    // his own word that it was right (a routine he saved by name, mind/pilot.js): known at once
    pin(app, goal, groups, text) { if (!app || !fits(goal) || !groups || !groups.length) return; const o = read(); o[key(app, goal)] = { groups, text: String(text || '').slice(0, 200), seen: LEARN, t: Date.now() }; write(o); },
    used(app, goal) { const o = read(), k = key(app, goal); if (o[k]) { o[k].t = Date.now(); o[k].used = (o[k].used || 0) + 1; write(o); } },
    drop(app, goal) { const o = read(), k = key(app, goal); if (o[k]) { delete o[k]; write(o); } },
  };
}

module.exports = { store, keep, live, fits, norm, LEAD, PLACE, strip };
