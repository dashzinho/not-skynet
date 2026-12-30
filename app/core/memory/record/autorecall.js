// Memory, at hand (23 Nov 2026: "memory" as an improvement): when a request refers to the past ("what did we decide",
// "like last time", "you said", "yesterday"), the brain's search (memory/record/recall.py, a fraction of a second) runs before
// the request goes out, and what it found comes with it as a [Memory: ...] line. He still searches himself for more
// (recall.py); this saves the round trip in the common case, and keeps him from saying he does not remember.
'use strict';
const path = require('path');
const { execFile, spawn } = require('child_process');

// talk that points back at something earlier
// (14 Dec 2026: "again" alone is gone. In a week, 68 of the 168 requests searched were searched only for it: "play
// that again", "say that again" ask for a repeat, not for a memory. "Like we did again last time" still matches.)
// (23 Dec 2026: "I said" alone is gone too. In a month 39 of 123 were searched for it: "I said yes", "I said go ahead".)
const PAST_RX = /\b(?:remember|recall|last time|like before|as before|earlier|yesterday|last (?:week|month|night|time)|the other day|we (?:decided|said|talked|agreed|picked|chose|discussed|looked at|compared)|did (?:we|i|you)|you (?:said|told me|mentioned|recommended|found|suggested)|i (?:told you|mentioned)|what was (?:that|the)|which one did|that (?:thing|one|place|file|product) (?:we|i|you))\b/i;
// 28 Dec 2026 ("does he really use the brain?"): only those were looked up, 4 of 236 requests in four days. What is asked about
// their life, plans and things now brings the pages it is clearly about as well (memory/record/search.py, topics). Not what is to be
// done: "open the latest episode" needs nothing he knows about them.
const LEAD = String.raw`^\W*(?:(?:u+h+|u+m+|hey|ok|okay|so|and|but|now|then|just|yes|yeah|no|please|alright|actually|great|that's (?:nice|great|good|fine|clean|cool|it)|thanks|thank you|assistant|can you|could you|would you|will you|you can|i want you to|i need you to|i'd like you to|also|go and|let's|NAMES)\b[\s,.!]*)*`;
const DO = String.raw`(?:re)?(?:open|close|dock|undock|doc|duck|play|pause|resume|stop|start|put|bring|pull|send|hide|mute|unmute|go|scroll|click|press|turn|switch|move|remove|maximi[sz]e|minimi[sz]e|launch|run|skip|type|write|shut|wake|awake|sleep|set|raise|lower|take|do|don't|test|fix|try|continue|keep going|repeat|say|speak|zoom|be quiet|fresh|refresh|update|add|install|uninstall|delete)\b`;
const FILLER = new Set("thing things something stuff want need know think see get got give make sure good nice really maybe actually anything everything way kind sort lot bit time today now new use using work working works open close check look put app apps page pages note notes node nodes are aren't don't didn't isn't it's i'm i've you're that's what's can't won't doesn't there's let's back first latest every two three four best more much many own next option talk talking non pas question change changes example random plan screen dont thank thanks welcome".split(' '));

const STOP = new Set('a an the and or but so to of in on at for with about from by is are was were be been do did does done have has had i you we he she it they me my your our what which who when where why how that this those these there here can could would should will shall again remember recall last time earlier yesterday week month night before like as said told mentioned decide decided decision talked agreed picked chose discussed looked compared recommended found suggested other day please assistant hey okay ok yes yeah yep sure ahead right so just thing one tell show'.split(' '));
// A time that can only be in the past, in the words memory/record/timeline.py reads: handed to the search as it was said, so it
// looks at that stretch only. (23 Dec 2026: these are filler to query(), so "what did we decide yesterday about the car"
// was searched for as "car", in every day there is.) Not "today" or "on Monday": those often say when something is due.
// Not "the last week" either: that one runs up to now, and timeline.py reads "last week" as the week before this one.
const WHEN_RX = /\b(?:(?:the )?day before yesterday|yesterday|(?<!\bthe )last (?:week|month)|last (?:night|(?:mon|tues|wednes|thurs|fri|satur|sun)day)|(?:\d+|one|two|three|four|five|six|seven) days? ago)\b/i;

// The other times of such a request ("yesterday, about today's meeting"): the search would look there instead.
const OTHER_TIME_RX = /^(?:today|tonight|yesterday)(?:'s)?$/;

const AGAIN = 20 * 60e3;      // a page that came along is not handed over again so soon: the session holds it
const HANG = 8000;            // ms the process that stays may take before it counts as stuck
const LIMIT = 400;             // ms a request waits for its memory, at most
const RECENT_S = 30 * 60;      // the stretch of conversation the session still holds: not searched for a request

function query(text, wanted = () => true, most = 8) {
  return String(text || '').toLowerCase().replace(/[^a-z0-9à-ÿ' ]+/g, ' ').split(/\s+/)
    .filter((w) => w.length > 2 && !STOP.has(w) && wanted(w)).slice(0, most).join(' ');
}

module.exports = function autorecall(J) {
  const RECALL = path.join(J.P.RECORD || __dirname, 'recall.py');
  // the search runs beside the event loop (23 Nov 2026: it was synchronous, and froze the orb and the voice for it)
  // 14 Dec 2026: the limit is the app's own timer now, 400 ms (over the week before, 18 of 20 searches that found
  // something were done within 380 ms). execFile's timeout did not bound the wait: under a 1400 ms limit the answers
  // came after 2.4 to 6 s, because the venv's python.exe is a launcher and killing it leaves the real one holding the
  // pipe, so the callback waits for that one. Whatever the search does, the request goes on after LIMIT; what arrives
  // later is dropped, and the search is stopped with everything it started. Always settles, never rejects:
  // { kind: 'ok' | 'timeout' | 'error', out }.
  const stop = (child) => {
    try {
      if (!child || !child.pid) return;
      if (process.platform === 'win32') execFile('taskkill', ['/F', '/T', '/PID', String(child.pid)], { windowsHide: true }, () => {});
      else child.kill('SIGKILL');
    } catch {}
  };
  // 26 Dec 2026: each search started a new Python and read all pages and all talk again, and 4 of 14 took longer than LIMIT.
  // One process stays now (recall.py --serve) and reads only what changed: 75 ms instead of 470 on a made-up brain of 300
  // pages. It is started with the first request and answers from when it has read everything once. Until then, and when
  // it is lost, a search is made as before; the next request starts a new one. It ends with the app: its input closes.
  let kept = null, count = 0;
  const lose = (k) => { if (kept === k) kept = null; for (const settle of k.waiting.values()) settle('error'); k.waiting.clear(); };
  function serve() {
    if (kept) return;
    try {
      const child = spawn(J.P.PY, [RECALL, '--serve'], { windowsHide: true, stdio: ['pipe', 'pipe', 'ignore'] }), k = { child, ready: false, waiting: new Map() };
      child.on('error', () => lose(k));
      if (!child.pid) return;
      kept = k; let rest = '';
      child.on('exit', () => lose(k)); child.stdin.on('error', () => lose(k));
      child.stdout.setEncoding('utf8').on('data', (d) => {
        const lines = (rest + d).split('\n'); rest = lines.pop();
        for (const line of lines) {
          let got; try { got = JSON.parse(line); } catch { continue; }
          const settle = k.waiting.get(got.id); k.waiting.delete(got.id); if (settle) settle(typeof got.out === 'string' ? 'ok' : 'error', got.out);
        }
      });
      for (const x of [child, child.stdin, child.stdout]) if (x.unref) x.unref();       // (it keeps nobody waiting)
      ask(k, 'first look', (kind) => { k.ready = kind === 'ok'; });
    } catch { kept = null; }
  }
  const ask = (k, q, settle, how = limits()) => { const id = ++count; k.waiting.set(id, settle); k.child.stdin.write(`${JSON.stringify({ id, args: [q, ...how] })}\n`); return id; };
  J.on('exit', () => { if (kept) stop(kept.child); });
  // 28 Dec 2026: the first lookup after a quiet while came too late (3 of 12, a game had taken its memory), and being late it
  // was stopped, so the next one was late as well. It is there from the start now, looks once as they begin to speak, and is
  // only stopped when it stays silent for HANG.
  let used = Date.now();
  const rouse = () => { serve(); if (!kept || !kept.ready || Date.now() - used < 60e3) return; used = Date.now(); try { ask(kept, 'first look', () => {}); } catch {} };
  J.on('session:ready', rouse); J.on('idle', (on) => { if (!on) rouse(); }); J.on('ear:state', (s) => { if (s === 'listening') rouse(); });
  // --before: his turn is in the record before this runs, and the last half hour is in the session already (in
  // 59 requests the request itself was among the three passages in 50). --floor 2: only passages that hold two
  // of the words asked for (memory/record/search.py): three always came back, however little they matched.
  const limits = () => ['--k', '3', '--before', String(Math.round(Date.now() / 1000) - RECENT_S), '--floor', '2'];
  const search = (q, how = limits()) => new Promise((res) => {
    let done = false, child = null, k = null, id = 0;
    const settle = (kind, out) => { if (done) return; done = true; clearTimeout(timer); res({ kind, out: kind === 'ok' ? String(out || '') : '' }); };
    const late = () => { if (!k) { stop(child); return; } const t = setTimeout(() => { if (k.waiting.has(id)) stop(k.child); }, HANG); if (t.unref) t.unref(); };
    const timer = setTimeout(() => { settle('timeout'); late(); }, LIMIT);
    try {
      if (kept && kept.ready) { used = Date.now(); k = kept; id = ask(k, q, settle, how); return; }       // (one that hangs is stopped as well)
      child = execFile(J.P.PY, [RECALL, q, ...how],
        { windowsHide: true, encoding: 'utf8' }, (err, out) => settle(err ? 'error' : 'ok', out));
      child.on('error', () => settle('error'));
    } catch { settle('error'); }
  });
  function digest(out, q) {
    try {
      if (!out || /^Nothing in the brain/.test(out)) return '';
      // each passage: where and when, then its first lines (compact: the full text is a recall away)
      // notes and fact sheets first (what was decided), then the conversation
      // (only where a passage really begins: what stands in one may look like the start of another)
      const all = out.replace(/\r/g, '').split(/\n--- (?=[^\n]*\(score [\d.]+\)(?:\n|$))/).slice(1);
      // What is private does not come along unasked (26 Dec 2026): only that there is something, and where.
      const shut = (b) => (b.match(/^[a-z]+ \| [^|\n]* \| ([^\n]+?)\.md \(personal\): /) || [])[1];
      const pages = [...new Set(all.map(shut).filter(Boolean).map((p) => p.split(/[\\/]/).pop()))], blocks = all.filter((b) => !shut(b));
      const hidden = pages.length ? `something private is on page ${pages.join(', ')}: recall it if they ask` : '';
      blocks.sort((x, y) => Number(/^conversation/.test(x)) - Number(/^conversation/.test(y)));
      const each = Math.max(260, Math.floor(860 / blocks.length) - 80);      // (one page alone has the room of all: 260 were too few to answer from)
      const told = blocks.map((b) => {
        const [head, ...body] = b.split('\n');
        const where = head.replace(/\s*\(score [^)]*\)\s*$/, '').replace(/\s*\|\s*r-[\w.-]+\.\.r-[\w.-]+/, '').trim();
        const text = body.join(' ').replace(/\s+/g, ' ').trim(), low = text.toLowerCase();
        // the part of the passage about it: around the first search word it holds
        const at = Math.min(...q.split(' ').map((w) => low.indexOf(w)).filter((i) => i >= 0).concat([0]).map((i) => (i === 0 ? Infinity : i)), Infinity);
        const from = at === Infinity ? 0 : Math.max(0, at - 80);
        return `(${where}) ${from ? '...' : ''}${text.slice(from, from + each)}`;
      }).join(' / ').slice(0, 900);
      return [told, hidden].filter(Boolean).join(' / ');
    } catch { return ''; }
  }
  // his own name for the assistant, and the product's default: never what is asked about
  const called = () => (J.P.assistant ? `${J.P.assistant()} ${J.P.product().assistant}`.toLowerCase().split(/[ -]+/) : []);
  // what a request is about, when it is not about the past: the words that could name a page, or nothing
  function subject(text) {
    const names = called(), re = new RegExp(LEAD.replace('NAMES', names.map((n) => n.replace(/[^\p{L}\p{N}]/gu, '')).filter(Boolean).join('|') || 'assistant') + DO, 'i');
    return re.test(text) ? '' : query(String(text).replace(/['’]s\b/gi, ''), (w) => !FILLER.has(w) && !names.includes(w), 12);
  }
  const given = new Map(); J.on('session:start', () => given.clear());
  function bring(req, text) {
    const q = subject(text); if (!q) return;
    const t0 = Date.now();
    req.wait.push(search(q, ['--topics', '--k', '2']).then(({ kind, out }) => {
      const parts = kind === 'ok' ? out.split(/\n(?=--- [a-z]+ \| )/).filter((b) => b.startsWith('--- ')) : [], id = (b) => (/^--- [a-z]+ \| [^|\n]* \| ([^\n|]*?\.md)\b/.exec(b) || [])[1] || '';
      const fresh = parts.filter((b) => !(Date.now() - (given.get(id(b)) || -Infinity) < AGAIN)); for (const b of fresh) given.set(id(b), Date.now());
      const hits = fresh.length ? digest(`\n${fresh.join('\n')}`, q) : '';
      if (parts.length && J.emit) J.emit('recalled', parts.map((b) => id(b).split(/[\\/]/).pop().replace(/\.md$/, '')));
      if (kind !== 'ok' || parts.length) J.log(`memory: about "${q}" -> ${kind !== 'ok' ? kind : `${parts.length} page${parts.length > 1 ? 's' : ''}${fresh.length ? '' : ', in the session already'}`} (${Date.now() - t0} ms)`);
      if (hits) req.prefix.push(`[Memory: pages this may be about: ${hits}. Leave out what does not fit; when your answer rests on one, read it first]`);
    }).catch(() => {}));
  }
  J.on('request:compose', (req) => {
    const text = String(req.text || '');
    if (text.startsWith('[')) return;
    serve();
    if (!PAST_RX.test(text)) { bring(req, text); return; }
    const when = (text.match(WHEN_RX) || [''])[0].toLowerCase(), names = called();
    const words = query(text.replace(WHEN_RX, ' ')).split(' ').filter((w) => w && !names.includes(w) && !(when && OTHER_TIME_RX.test(w)));
    if (words.length < 2 && !when) return;                 // (one word, "what did you fix", is about what was just said)
    const about = words.join(' '), q = [about, when].filter(Boolean).join(' ');
    const t0 = Date.now();
    req.wait.push(search(q).then(({ kind, out }) => {
      const hits = kind === 'ok' ? digest(out, about) : ''; if (hits && J.emit) J.emit('recalled', [...out.matchAll(/^--- [a-z]+ \| [^|\n]* \| (?:[^\n|]*[\\/])?([\w-]+)\.md\b/gm)].map((m) => m[1]));
      // (14 Dec 2026: a search that ran out of time or failed was logged as "nothing", so the log could not tell a
      // memory that holds nothing from one that never answered)
      J.log(`memory: "${q}" -> ${kind !== 'ok' ? kind : hits ? hits.split(' / ').length + ' passages' : 'nothing'} (${Date.now() - t0} ms)`);
      if (hits) req.prefix.push(`[Memory: what your memory found for "${q}": ${hits}]`);
    }).catch(() => {}));       // (nothing in here may fail the request it rides on)
  });
  J.autorecall = { query, subject, PAST_RX, digest, LIMIT };
};
