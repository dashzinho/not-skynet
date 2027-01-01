// Overview first, then he chooses where to dig in (22 Nov 2026: "show the overall info, then ask me where to deep
// dive"; "a nice high-level visualisation, and I could click on items to really go in detail"; before this, a
// briefing ran through five slides in 27 seconds and was gone: "it is just dropping all the info and that's it").
//
// A page with an overview and topics is explored, not broadcast:
//   <h1 data-view="small">Sunday briefing</h1>
//   <section data-overview data-say="the headline, two or three sentences"> tiles, each <div data-open="money"> </section>
//   <section data-detail="money" data-title="Money" data-say="what he says when it opens"> the depth </section> ...
// (a walkthrough in steps, <section data-step data-say>, works too: its first step is the overview, the others the
// topics). The overview stays by the orb with a tile per topic; he says the headline and asks where to start. A topic
// opens beside it when it is tapped or named ("money", "the parcels"), here, with no model, and its sentence is said;
// then he offers what is left. "Next" / "go on" takes the next one, "all of it" walks through the rest with a pause
// after each, "back" closes the topic. Nothing here closes on a timer while he is using it.
// Offers J.explore: { start, claim, hear, open, active, slotFor, end, page }.
'use strict';
const { asKnown } = require('../../core/engine/settings/paths');      // (their name for the assistant, as the built-in phrases have it)

module.exports = function explore(J, S) {     // S: { page(id), open(page, size, opts) -> slot, close(slot), isOpen(slot), G, popupsOn }
  const G = S.G, L = J.L;
  const IDLE = 15 * 60e3;                       // an overview nobody has touched for 15 minutes goes
  let x = null;
  const esc = (s) => String(s || '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const attr = (a, n) => { const m = new RegExp(`\\b${n}\\s*=\\s*(?:"([^"]*)"|'([^']*)')`, 'i').exec(a); return m ? (m[1] != null ? m[1] : m[2]) : ''; };
  const heading = (h) => { const m = /<h[234][^>]*>([\s\S]*?)<\/h[234]>/i.exec(h || ''); return m ? G.text(m[1].replace(/<[^>]+>/g, ' ')).trim().slice(0, 40) : ''; };
  const plain = (h) => String(h).replace(/\sdata-(?:step|overview|detail|sub)\b(?:\s*=\s*(?:"[^"]*"|'[^']*'))?/gi, ' data-was');
  // said in a sentence: lower case, but acronyms stay (22 Nov 2026: "best ANC" came out as "best anc")
  const spoken = (t) => String(t).split(/(\s+)/).map((w) => (/^[A-Z0-9&]{2,}[a-z]?$/.test(w) ? w : w.toLowerCase())).join('');
  const list = (ts) => { const n = ts.map((t) => spoken(t.title)); return n.length < 2 ? n.join('') : `${n.slice(0, -1).join(', ')} or ${n[n.length - 1]}`; };
  const pick = (a) => { const f = a.filter((l) => l !== (x && x.lastLine)); const l = f[Math.floor(Math.random() * f.length)] || a[0]; if (x) x.lastLine = l; return l; };

  // the page as an overview and its topics, or null (fewer than two topics: an ordinary page)
  // sections marked with attribute a, nesting-aware: [whole, tag, attrs, inner] (a topic may hold subsections)
  function secsOf(html, a) {
    const s = String(html), out = [], open = new RegExp(`<(section|article)\\b([^>]*\\b${a}\\b[^>]*)>`, 'gi');
    let m;
    while ((m = open.exec(s))) {
      const tag = m[1], rx = new RegExp(`<(\\/?)${tag}\\b[^>]*>`, 'gi');
      rx.lastIndex = m.index + m[0].length;
      let depth = 1, t, end = -1;
      while ((t = rx.exec(s))) { depth += t[1] ? -1 : 1; if (!depth) { end = t.index + t[0].length; break; } }
      if (end < 0) end = s.length;
      out.push([s.slice(m.index, end), tag, m[2], s.slice(m.index + m[0].length, end).replace(new RegExp(`<\\/${tag}>$`, 'i'), '')]);
      open.lastIndex = end;
    }
    return out;
  }

  // a topic with subsections (<section data-sub="budget" data-title="Budget" data-say="...">) shows its own summary and
  // a tile per subsection with its short summary; each subsection opens on its own (30 Nov 2026: Money as Investments,
  // Budget and Savings; Mail as Mail and Parcels)
  function topicOf(m, i) {
    const key = attr(m[2], 'data-detail') || `t${i + 1}`;
    const subs = secsOf(m[3], 'data-sub').map((s, j) => ({ key: `${key}-${(attr(s[2], 'data-sub') || `s${j + 1}`).replace(/[^\w-]/g, '')}`,
      title: G.text(attr(s[2], 'data-title')) || heading(s[0]) || `Part ${j + 1}`, html: s[0], say: G.text(attr(s[2], 'data-say')), parent: key }));
    let html = m[0];
    for (const s of subs) {
      html = html.replace(s.html, `<div class="card k-sub" data-open="${esc(s.key)}"><h3>${esc(s.title)}</h3><p>${esc(s.say)}</p></div>`);
      s.seen = false;
    }
    return { key, title: G.text(attr(m[2], 'data-title')) || heading(m[0]) || `Part ${i + 1}`, html, say: G.text(attr(m[2], 'data-say')), subs };
  }

  function parse(html) {
    const h1 = (/<h1[\s\S]*?<\/h1>/i.exec(html) || [''])[0];
    const secs = (a) => secsOf(html, a);
    const ov = secs('data-overview')[0], det = secs('data-detail');
    let over, topics;
    if (ov && det.length >= 1) {
      over = { html: ov[0], say: G.text(attr(ov[2], 'data-say')) };
      topics = det.map(topicOf);
    } else {
      const steps = G.stepsOf(html);
      if (steps.length < 3 || !steps.some((s) => s.say)) return null;
      over = { html: steps[0].html, say: steps[0].say };
      topics = steps.slice(1).map((s, i) => ({ key: `t${i + 1}`, title: heading(s.html) || `Part ${i + 1}`, html: s.html, say: s.say }));
    }
    const details = (/<meta\b[^>]*\bname=["']details["'][^>]*\bcontent=["']([\w .-]+\.html?)["']/i.exec(html) || [])[1] || '';
    return { h1, title: G.text(h1.replace(/<[^>]+>/g, ' ')).trim() || 'Overview', over, topics: topics.map((t) => ({ ...t, seen: false })), details };
  }

  function overHtml() {
    const chips = x.topics.map((t) => `<button class="k-topic${t.seen ? ' seen' : ''}${x.cur === t.key ? ' on' : ''}" data-open="${esc(t.key)}">${esc(t.title)}</button>`).join('');
    const h1 = x.h1 ? x.h1.replace(/data-view\s*=\s*"[^"]*"/i, '').replace(/<h1/i, '<h1 data-view="small"') : `<h1 data-view="small">${esc(x.title)}</h1>`;
    return `${h1}${plain(x.over.html)}<nav class="k-topics">${chips}</nav><p class="k-hint">Tap a topic or say its name</p>`;
  }
  const topicHtml = (t) => { const p = t.parent && x.topics.find((k) => k.key === t.parent);
    return `<p class="muted k-deck">${esc(x.title)} · ${p ? `${esc(p.title)} · ` : ''}${esc(t.title)}</p>${plain(t.html)}`; };
  const unseen = () => (x ? x.topics.filter((t) => !t.seen) : []);

  function askLine() {
    const ts = x.topics;
    return pick([`Where do you want to dig in: ${list(ts)}?`, `Want to go into ${list(ts)}?`, `Where shall we start: ${list(ts)}?`]);
  }
  function followLine() {
    const u = unseen();
    if (!u.length) return x.closing || pick(["That's everything. Anything you want to look at more closely?", "That's the lot. Anything there you want to go deeper on?"]);
    if (u.length === 1) return pick([`And ${spoken(u[0].title)}, want that too?`, `That leaves ${spoken(u[0].title)}. Shall I?`]);
    return pick([`Where next: ${list(u)}?`, `Anything there, or on to ${spoken(u[0].title)}?`, `Want ${list(u)} next?`]);
  }

  // a page he is presenting: the overview by the orb (returns false for an ordinary page)
  function start(id, { speak = false, own = false } = {}) {
    const pg = S.page(id);
    const p = pg && parse(pg.html);
    if (!p) return false;
    // the same overview rewritten while it is up (5 Dec 2026: the briefing updated after a task was closed): its content
    // changes quietly; what he has seen and opened stays, and the next reply is not taken for its headline and menu
    if (active() && x.id === id) {
      const old = new Map(x.topics.flatMap((t) => [t, ...(t.subs || [])]).map((t) => [t.key, t]));
      for (const t of p.topics) for (const s of [t, ...(t.subs || [])]) if (old.has(s.key)) s.seen = old.get(s.key).seen;
      Object.assign(x, p, { touched: Date.now() });
      if (x.cur && !x.topics.some((t) => t.key === x.cur)) x.cur = null;
      refresh();
      const t = x.cur && x.topics.find((k) => k.key === x.cur);
      if (t && S.isOpen(x.topicSlot)) S.open({ id: `${x.id}#${t.key}`, html: topicHtml(t) }, 'small', { deck: x.id, slot: x.topicSlot });
      J.log(`overview: ${id} rewritten while up (${x.topics.length} topics), kept what was seen`);
      return true;
    }
    end('another overview'); pageAt = 0;
    x = { id, ...p, at: Date.now(), touched: Date.now(), cur: null, said: {}, claimed: !!own, closing: '',      // (own: a page of a local tool, its line already said: the mind's next reply is not its headline)
      auto: false, lastLine: '', lastSayAt: 0, topicSlot: -1 };
    x.overSlot = S.open({ id: `${id}#overview`, html: overHtml() }, 'small', { deck: id });
    J.log(`overview: ${id} (${x.topics.length} topics: ${x.topics.map((t) => t.title).join(', ')})`);
    if (speak) { x.claimed = true; say(`${x.over.say} ${askLine()}`.trim()); }
    return true;
  }
  function say(t) { x.lastSayAt = Date.now(); x.touched = Date.now(); J.say(t, { interrupt: true }); }
  // A topic's line that they talked over before most of it was said was not heard: when what they say goes elsewhere
  // (to the mind, or to something in the queue), that topic is open again, and he knows he was part-way through it.
  // "Next", or another topic's name, means they had heard enough. (9 Dec 2026: "he will get cut off and then I ask
  // him to resume it, he ... won't remember that we've gone through some items".)
  J.on('addressed', (a) => {
    if (!x || !a || !a.barge || !x.line || Date.now() - x.line.at > 120e3) return;
    const ln = x.line; x.line = null;
    if (x.lastSayAt < J.lastSayAt() - 1500) return;              // (something else was said since: not this line)
    const c = J.place ? J.place.cutNow('cut in') : null;
    if (c && !c.none && c.heard < Math.ceil(0.6 * ln.n)) x.cut = { key: ln.key, at: Date.now() };
  });
  function settleCut() {
    if (!x || !x.cut) return;
    const c = x.cut; x.cut = null;
    if (Date.now() - c.at > 60e3) return;
    const t = findAny(c.key);
    if (!t || !t.seen) return;
    t.seen = false;
    const par = parentOf(t);
    if (par && !(par.subs || []).some((s) => s.seen)) par.seen = false;
    x.mid = (par || t).title;
    refresh();
    J.log(`overview: ${t.title} was cut off before it was heard: open again`);
  }
  const refresh = () => { if (x && S.isOpen(x.overSlot)) S.open({ id: `${x.id}#overview`, html: overHtml() }, 'small', { deck: x.id, slot: x.overSlot }); };

  // his spoken reply as the overview starts: only the headline is said now; what he wrote for each topic waits for it
  function claim(text) {
    if (!x || x.claimed || Date.now() - x.at > 8000) return null;
    x.claimed = true;
    const parts = [x.over, ...x.topics], steps = parts.map((s) => ({ say: s.say, text: G.text(String(s.html).replace(/<[^>]+>/g, ' ')) }));
    const buckets = parts.map(() => []);
    let cur = 0;
    for (const s of L.sentences(text)) { const j = G.stepFor(steps, s, cur); if (j > cur) cur = j; buckets[cur].push(s); }
    // his closing offer ("Want a reminder for the parcel?") is said when the topics are done
    const lastB = buckets[buckets.length - 1];
    if (cur > 0 && lastB.length > 1 && /\?["')\]]?$/.test(lastB[lastB.length - 1])) x.closing = lastB.pop();
    x.topics.forEach((t, i) => { if (buckets[i + 1].length) x.said[t.key] = buckets[i + 1].join(' '); });
    const head = buckets[0].join(' ').trim() || x.over.say;
    const out = /\?["')\]]?$/.test(head) ? head : `${head} ${askLine()}`;
    x.lastSayAt = Date.now() + 1500;          // (the headline and its "where do you want to start?" are the overview's own words)
    J.log(`overview: said the headline, ${Object.keys(x.said).length} topic lines kept for later`);
    return out.trim();
  }

  // the mind's answer covers a topic: open it beside the overview, quietly (he is already saying it)
  let pageAt = 0;                                // an answer with a page of its own keeps it: nothing follows then
  J.on('display:written', (id) => { if (!x || id !== x.id) pageAt = Date.now(); });
  function follow(text) {
    // not right after a page of its own, and not while another subject's page has the topic's place (22 Nov 2026 live:
    // an answer about a robot vacuum said "francs" and "price", and the briefing's Money topic replaced the comparison)
    if (!active() || !text || Date.now() - pageAt < 5000 || (x.foreign && !x.cur)) return false;
    // how much of a topic's own line (its title and what he wrote for it) his first two sentences cover
    const ws = (v) => new Set(String(v || '').toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 3).map(stem));
    const said = ws(L.sentences(text).slice(0, 2).join(' '));
    let j = -1, best = 0;
    x.topics.forEach((t, i) => {
      const k = ws(`${t.title} ${x.said[t.key] || t.say}`);
      const hit = [...k].filter((w) => said.has(w)).length;
      const sc = k.size ? hit / Math.min(k.size, 6) : 0;
      // the topic by its name, or most of its own line: two words in common is any sentence about parcels or mail
      // (1 Dec 2026: a WhatsApp test message "opened" Mail, a rule about sending "opened" Calendar)
      if (((hit >= 3 && sc >= 0.5) || ws(t.title).size && [...ws(t.title)].every((w) => said.has(w))) && sc > best) { best = sc; j = i; }
    });
    if (j < 0) return false;
    const t = x.topics[j];
    if (x.cur === t.key && S.isOpen(x.topicSlot)) return true;
    t.seen = true; x.cur = t.key; x.touched = Date.now();
    const slot = S.isOpen(x.topicSlot) ? x.topicSlot : undefined;
    x.topicSlot = S.open({ id: `${x.id}#${t.key}`, html: topicHtml(t) }, 'small', { deck: x.id, slot });
    refresh();
    J.log(`overview: ${t.title} (he talked about it)`);
    return true;
  }

  // a topic opens beside the overview (tapped, named, or the next one)
  const findAny = (key) => { for (const t of x.topics) { if (t.key === key) return t; const s = (t.subs || []).find((k) => k.key === key); if (s) return s; } return null; };
  const parentOf = (t) => (t.parent ? x.topics.find((k) => k.key === t.parent) : null);
  function open(key, how) {
    if (!x) return false;
    const t = findAny(key);
    if (!t) return false;
    const par = parentOf(t);
    x.cut = null; x.mid = '';
    t.seen = true; if (par) par.seen = true; x.cur = par ? par.key : key; x.foreign = 0;
    const slot = S.isOpen(x.topicSlot) ? x.topicSlot : undefined;
    x.topicSlot = S.open({ id: `${x.id}#${key}`, html: topicHtml(t) }, 'small', { deck: x.id, slot });
    refresh();
    J.log(`overview: ${t.title} (${how})`);
    const line = x.said[t.key] || t.say || `Here's ${spoken(t.title)}.`;
    x.line = { key: t.key, at: Date.now(), n: L.sentences(line).length };
    say(x.auto ? (unseen().length ? line : `${line} ${x.closing || "That's everything."}`) : `${line} ${followLine()}`);
    if (x.auto && !unseen().length) x.auto = false;
    return true;
  }
  function next(how) { const u = unseen(); return u.length ? open(u[0].key, how) : false; }
  function back() {
    if (!x || !S.isOpen(x.topicSlot)) return false;
    S.close(x.topicSlot); x.topicSlot = -1; x.cur = null; x.cut = null; refresh();
    say(pick(['Back to the overview.', 'Okay, the overview.']));
    return true;
  }
  function end(why) {
    if (!x) return;
    // (ended with topics left, and not put aside by them: its place is kept in the queue all the same, mind/tray.js)
    const snap = !/put aside|moved to the stage/.test(String(why)) ? snapshot() : null;
    J.log(`overview closed (${why}): ${x.id}`);
    const was = x; x = null;
    for (const s of [was.topicSlot, was.overSlot]) if (s >= 0 && S.isOpen(s)) S.close(s);
    if (snap && J.tray && J.tray.keep) J.tray.keep(snap, why);
  }
  const active = () => !!x && S.isOpen(x.overSlot);

  // Put aside and brought back (mind/tray.js; 8 Dec 2026: "if I am in the middle of the daily brief and tell him to
  // queue the brief, and later tell him to bring it back up, he should be able to, knowing what we had already
  // discussed"): what was opened, what he had ready to say for each topic, and the topic they were on.
  const allTopics = () => x.topics.flatMap((t) => [t, ...(t.subs || [])]);
  function snapshot() {
    if (!x) return null;
    settleCut();
    return { id: x.id, mid: x.mid || '', title: x.title, seen: allTopics().filter((t) => t.seen).map((t) => t.key), left: unseen().map((t) => t.title), done: x.topics.filter((t) => t.seen).map((t) => t.title),
      cur: x.cur, said: { ...x.said }, closing: x.closing };
  }
  function resume(s, { quiet = false } = {}) {
    if (!s || !start(s.id, { speak: false })) return false;
    x.claimed = true; x.said = { ...(s.said || {}) }; x.closing = s.closing || '';
    for (const t of allTopics()) t.seen = (s.seen || []).includes(t.key);
    x.mid = s.mid || '';
    refresh();
    const done = x.topics.filter((t) => t.seen), left = unseen();
    const and = (ts) => { const n = ts.map((t) => spoken(t.title)); return n.length < 2 ? n.join('') : `${n.slice(0, -1).join(', ')} and ${n[n.length - 1]}`; };
    J.log(`overview: ${s.id} brought back (${done.length} of ${x.topics.length} topics done)`);
    if (!quiet) say(`Back to the ${spoken(x.title)}. ${done.length ? `We've done ${and(done)}${x.mid ? `, and I was part-way through ${spoken(x.mid)}` : ''}. ` : x.mid ? `I was part-way through ${spoken(x.mid)}. ` : "We hadn't opened anything yet. "}${left.length ? followLine() : "That was all of it. Anything you want to look at again?"}`);
    return true;
  }

  // what he says while the overview is up, before any other intent: a topic, next, all of it, back
  const ALL_RX = /^(?:(?:just |can you |please )?(?:go through|walk me through|run through|tell me|do|read me|give me) )?(?:all of it|all of them|everything|the lot|the whole thing|the rest|all the rest)(?: please| then| assistant)?$/;
  const NEXT_RX = /^(?:(?:ok(?:ay)?|yes|yeah|yep|sure|right|cool|alright|got it|great|nice|so|and|assistant)[, ]*)*(?:(?:let's |lets )?(?:next|next one|the next one|next topic|the next topic|another one|another topic|other topic|the other one|the other topic|the last one|the rest|what's left|whats left|move on|go on|carry on|continue|keep going|go ahead|and then|what else|what's next|whats next|yes please|sure|yes|yeah|yep|ok(?:ay)?|go))(?: (?:please|then|assistant|now))*$/;
  const BACK_RX = /^(?:go )?back(?: to the overview)?$|^(?:the )?overview$/;
  const LEAD_RX = /^(?:(?:ok(?:ay)?|yes|yeah|right|so|and)[, ]+)?(?:(?:let's |lets )?(?:go into|dig into|deep dive (?:into|on)|dive into|go to|start with|go with|do|open|show me|tell me (?:more )?about|what about|how about|more on))?\s*(?:the |my )?/;
  const stem = (w) => w.replace(/(?:ies|es|s)$/, '');
  const FILLER = new Set(['assistant', 'please', 'the', 'one', 'topic', 'section', 'part', 'bit', 'now', 'then', 'first', 'next', 'that', 'this', 'your', 'about', 'more', 'details', 'detail']);
  // a bare yes ("yeah, go ahead", "sure", "ok do it"): it answers whatever was asked last
  const AFFIRM_RX = /^(?:(?:ok(?:ay)?|yes|yeah|yep|sure|right|alright|please|go ahead|go on|go|do it|do that|assistant)[, ]*)+$/;
  function hear(text) {
    if (!active()) return false;
    if (Date.now() - x.touched > IDLE) { end('not used for 15 minutes'); return false; }
    const t = asKnown(String(text || '')).toLowerCase().replace(/[^a-z0-9' ]+/g, ' ').replace(/\s+/g, ' ').trim();
    if (!t || t.split(' ').length > 8) return false;
    // A question of his is waiting for a yes (a message to send, a command), or the mind has just asked something
    // itself: a bare yes is the answer to that, never "next topic". (1 Dec 2026: "Shall I send it?" "Yeah, go
    // ahead." opened the Money topic; the message was never sent and he had to ask again.)
    if (AFFIRM_RX.test(t)) {
      if (J.pendingAsk && J.pendingAsk()) return false;
      const mindSpokeLast = J.lastSayAt && J.lastSayAt() > x.lastSayAt + 500;
      if (mindSpokeLast && /\?["')\]]?\s*$/.test(String(J.lastSpokenEnd ? J.lastSpokenEnd() : J.lastSpoken ? J.lastSpoken() : ''))) return false;
    }
    if (ALL_RX.test(t)) { x.auto = true; x.touched = Date.now(); return next('all of it') || (x.auto = false); }
    if (BACK_RX.test(t)) return back();
    const words = t.replace(/^assistant[, ]*/, '').replace(LEAD_RX, '').split(' ').filter((w) => w.length > 2 && !FILLER.has(w)).map(stem);
    if (words.length && words.length <= 4) {
      let best = null, bestSc = 0;
      for (const tp of x.topics.flatMap((k) => [k, ...(k.subs || [])])) {
        const tw = new Set(`${tp.title} ${tp.key}`.toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 2).map(stem));
        const sc = words.filter((w) => tw.has(w)).length;
        if (sc === words.length && sc > bestSc) { bestSc = sc; best = tp; }
      }
      if (best) return open(best.key, `"${t}"`);
    }
    if (NEXT_RX.test(t)) return next(`"${t}"`);
    return false;
  }

  // "all of it": the next topic once he has finished the last one and a short pause has passed
  setInterval(() => {
    if (!x || !x.auto || J.isSpeaking() || J.s.thinking) return;
    if (J.s.earState === 'listening' || J.s.earState === 'transcribing') return;
    if (J.speechEndedAt() < x.lastSayAt || Date.now() - J.speechEndedAt() < 2500) return;
    next('all of it');
  }, 500);
  setInterval(() => { if (x && !J.isSpeaking() && Date.now() - Math.max(x.touched, J.speechEndedAt()) > IDLE) end('not used for 15 minutes'); }, 30e3);
  // a request to the mind stops "all of it" (he asked something) but the overview stays
  J.on('request', () => { if (x) { x.auto = false; x.touched = Date.now(); settleCut(); } });
  J.on('cancelled', () => { if (x) x.auto = false; });

  // the mind knows what is on screen and what he has opened
  J.on('request:compose', (req) => {
    if (!active()) return;
    const T = (t) => String(t.title).replace(/[[\]"]/g, ' ');              // (the page's words cannot end this note: display.js, quoted)
    const W = J.P.person(), seen = x.topics.filter((t) => t.seen).map(T), left = unseen().map(T);
    req.prefix.push(`[Overview on ${W.his} screen: "${T(x)}" (${x.id}), topics ${x.topics.map(T).join(', ')}. ${seen.length ? `Opened: ${seen.join(', ')}.` : 'Nothing opened yet.'}${x.cur ? ` Open now: ${T(x.topics.find((t) => t.key === x.cur))}.` : ''} Topics open by tapping or naming them, without you; when your answer covers one, it opens beside the overview as you speak. Never present again a topic already opened unless ${W.he} asks. Answer what ${W.he} asked properly (a page of its own if it helps, shown beside the overview). Topics left: ${left.join(', ') || 'none'}. Offer the next one by name only when ${W.he} ${W.he === 'they' ? 'are' : 'is'} going through the overview with you (${W.he} just finished one of its topics); when ${W.he} asked for anything else (something to do, another subject, a question of ${W.his} own), answer only that and do not mention the overview or its topics.]`);
  });

  J.explore = { start, claim, hear, open, next, back, end, active, follow, snapshot, resume, title: () => (x ? x.title : ''), page: () => (x ? x.id : null),
    // they are going through it with him now (mind/tray.js: what finishes meanwhile is queued, not said over it)
    busy: () => active() && Date.now() - x.touched < 3 * 60e3,
    // the last thing said was the overview's own line (its "where next?" is not a question of the mind's)
    spokeLast: () => !!x && x.lastSayAt >= J.lastSayAt() - 1500, details: () => (x ? x.details : ''),
    slotFor: () => (active() ? (S.isOpen(x.topicSlot) ? x.topicSlot : undefined) : undefined), owns: (slot) => !!x && (slot === x.overSlot || slot === x.topicSlot),
    closed: (slot) => { if (!x) return; if (slot === x.overSlot) end('closed'); else if (slot === x.topicSlot) { x.topicSlot = -1; x.cur = null; x.foreign = Date.now(); refresh(); } },
    // is this page about the overview (its title or a topic in its heading)? Else it is a new subject (22 Nov 2026 live:
    // a robot vacuum comparison went beside the briefing overview)
    related: (html) => {
      if (!x) return false;
      const ws = (v) => new Set(String(v || '').toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 3).map(stem));
      const h = /<h[12][^>]*>([\s\S]*?)<\/h[12]>/i.exec(String(html)); const head = ws(h ? h[1].replace(/<[^>]+>/g, ' ') : '');
      const mine = ws(`${x.title} ${x.topics.map((t) => t.title).join(' ')}`);
      return [...head].some((w) => mine.has(w));
    } };
};
