// Waking up: the first time he speaks to Assistant after a start, Assistant wakes up. A "Waking up" floater appears at
// once (his systems, his memory, what he knows about the person) and builds up on its own while the request is
// worked on; the request carries a short note with the health check and the basics still missing from the profile,
// so the answer comes first and then he asks for the next missing basic. Before asking, the profile fills itself:
// at start a silent request looks for the missing basics in what he already knows (notes, past conversations).
// On a fresh install (still no name after that) he introduces himself (seed skill first-awakening).
// Nothing here waits for the model: the checks are local and take milliseconds.
// Offers J.awake() (the last wake-up report) and J.profileGaps().
'use strict';
const fs = require('fs');
const path = require('path');

// The basics every assistant needs about its person, kept in config/profile.json (seed: empty). In the order he asks.
const BASICS = [
  ['name', 'their name'],
  ['city', 'the city they live in (for the weather, the time and places nearby)'],
  ['country', 'the country they live in, as two capital letters (it follows from the city; some abilities are for one country only)'],
  ['languages', 'the languages they speak'],
  ['pronouns', 'how to refer to them (he, she, they)'],
  ['work', 'what they do (work or studies)'],
  ['wants', 'what they most want their assistant for'],
];
const PAGE = 'waking-up.html';

module.exports = function awaken(J) {
  const P = J.P;
  let woken = false, report = null, firstAsked = false;

  function profileGaps() {
    const p = P.profile ? P.profile() : {};
    return BASICS.filter(([k]) => { const v = p[k]; return !String(Array.isArray(v) ? v.join(' ') : v == null ? '' : v).trim(); });
  }

  function memory() {
    const out = { notes: 0, days: 0, last: '' };
    const walk = (d, depth) => {
      let es = []; try { es = fs.readdirSync(d, { withFileTypes: true }); } catch { return; }
      for (const e of es) {
        if (e.isDirectory()) { if (depth < 3 && path.join(d, e.name) !== P.CONFIG && !/^(raw|\.git|proposals)$/.test(e.name) && !(P.SHARED && e.name === 'imports')) walk(path.join(d, e.name), depth + 1); }
        else if (/\.md$/i.test(e.name) && !/\.bak/i.test(e.name)) out.notes++;
      }
    };
    walk(P.SHARED ? P.KNOWLEDGE : P.BRAIN, 0);
    try {
      const days = fs.readdirSync(path.join(P.BRAIN, 'raw')).filter((f) => /^\d{4}-\d{2}-\d{2}\.jsonl$/.test(f)).sort();
      out.days = days.length;
      const today = new Date().toISOString().slice(0, 10);
      const before = days.filter((f) => f.slice(0, 10) < today);
      out.last = days.length ? (days[days.length - 1].slice(0, 10) === today && before.length ? before[before.length - 1].slice(0, 10) : days[days.length - 1].slice(0, 10)) : '';
    } catch {}
    return out;
  }

  function systems() {
    const E = J.ear || {}, T = J.tts || {};
    const sys = [
      ['Hearing', E.proc && J.s.earState !== 'offline' && E.ready && E.mic, !E.mic ? 'no microphone' : !E.ready ? 'loading' : ''],
      ['Voice', !!T.ready, ''],
      ['Mind', J.sessionUp && J.sessionUp(), J.harnessDescribe ? J.harnessDescribe() : ''],
      ['Display', !J.browserExists || J.browserExists(), ''],
    ];
    if (J.socket && ['none', 'other'].includes(J.socket.voice)) sys.splice(0, 2);          // (no ears or voice of his own to look at: core/socket.js)
    const own = J.instanceProblems ? J.instanceProblems() : [];
    sys.push(['Own files', !own.length, own.length ? `${own.length} problem${own.length > 1 ? 's' : ''}` : '']);
    let problems = [];
    try { problems = J.nudger && J.nudger.h && J.nudger.h.checks ? J.nudger.h.checks() : []; } catch {}
    // a part still loading in the first two minutes is not a problem (22 Nov 2026 swarm test: a request 15 s after a
    // restart put up the Waking up page for "the speech model has not loaded")
    if (Date.now() - J.bootAt < 120e3) problems = problems.filter((x) => !/has not loaded|loading/i.test(x));
    return { list: sys.map(([name, ok, note]) => ({ name, ok: !!ok || (note === 'loading' && Date.now() - J.bootAt < 120e3), note })), problems };
  }

  function check() {
    report = { at: new Date().toISOString(), upFor: Math.round((Date.now() - J.bootAt) / 1000), ...systems(), memory: memory(), gaps: profileGaps().map(([k, d]) => ({ k, d })) };
    try { fs.writeFileSync(P.data('awake.json'), JSON.stringify(report, null, 1)); } catch {}
    return report;
  }

  const esc = (s) => String(s == null ? '' : s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  function ago(day) {
    if (!day) return 'never';
    const d = Math.round((new Date(new Date().toISOString().slice(0, 10)) - new Date(day)) / 864e5);
    return d <= 0 ? 'today' : d === 1 ? 'yesterday' : `${d} days ago`;
  }
  function page(r) {
    const p = P.profile ? P.profile() : {};
    const bad = r.list.filter((s) => !s.ok).length;
    const tiles = r.list.map((s) => `<div class="stat" data-label="${esc(s.name)}" data-value="${s.ok ? 'OK' : 'Check'}" data-tone="${s.ok ? 'good' : 'bad'}"${s.note ? ` data-note="${esc(s.note)}"` : ''}></div>`).join('');
    const known = BASICS.filter(([k]) => !r.gaps.some((g) => g.k === k)).map(([k]) => `<span class="tag">${esc(k)}: ${esc(Array.isArray(p[k]) ? p[k].join(', ') : p[k])}</span>`).join(' ');
    const missing = r.gaps.length ? `<p class="muted">Still to learn: ${r.gaps.map((g) => esc(g.d.replace(/ \(.*\)$/, ''))).join(', ')}.</p>` : '<p class="good">Everything basic is known.</p>';
    const when = new Date().toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
    return `<h1 data-view="small" data-autoplay="900">Waking up</h1><p class="muted">${esc(when)} · up for ${r.upFor < 120 ? `${r.upFor} s` : `${Math.round(r.upFor / 60)} min`}</p>
<section data-step><h2>Systems</h2><p class="${bad ? 'bad' : 'good'}">${bad ? `${bad} thing${bad > 1 ? 's' : ''} to look at` : 'All systems up'}</p><div class="stats">${tiles}</div>${r.problems.length ? `<ul>${r.problems.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}</section>
<section data-step><h2>Memory</h2><div class="stats"><div class="stat" data-label="Notes" data-value="${r.memory.notes}"></div><div class="stat" data-label="Days of talk" data-value="${r.memory.days}"></div><div class="stat" data-label="Last talk" data-value="${esc(ago(r.memory.last))}"></div></div></section>
<section data-step><h2>${p.name ? esc(String(p.name).split(/\s+/)[0]) : 'You'}</h2><p>${known || '<span class="muted">Nothing yet.</span>'}</p>${missing}</section>`;
  }

  // the note the first request carries: the health check and the basics still missing, for the model to use lightly
  function note(r, shown = true) {
    const health = r.problems.length ? `problems: ${r.problems.join('; ')}` : 'all systems fine';
    const file = path.join(P.CONFIG, 'profile.json').replace(/\\/g, '/');
    const gaps = r.gaps.length ? ` Basics still missing from ${file}: ${r.gaps.map((g) => `${g.k} (${g.d})`).join(', ')}.` : '';
    return `[Waking up: this is their first request since the app started${shown ? '; the "Waking up" floater shows your check' : ''}. Health: ${health}.${gaps} Answer the request first. Mention a health problem in one short sentence only if it affects them.${r.gaps.length ? ' Then, at the end of this reply, ask for the first missing basic, in your own words (one question, briefly saying why it helps), and save their answer to that file straight away (a string; languages a list). Each start asks for the next one until none is missing.' : ' Nothing about them is missing: ask them nothing about themselves.'}]`;
    // (22 Nov 2026: with nothing missing, the note still said "ask for the first missing basic", and every start he
    // asked for the default language, which was saved long ago)
  }

  J.on('request:compose', (req) => {
    if (woken || /^\[/.test(String(req.text || ''))) return;     // only a request of his, not a scheduled one
    woken = true;
    const r = check();
    J.log(`waking up: ${r.problems.length ? r.problems.join('; ') : 'all systems fine'}; profile gaps: ${r.gaps.map((g) => g.k).join(', ') || 'none'}`);
    // the floater only when there is something to see (22 Nov 2026 live test: an all-OK "Waking up" page sat by the orb
    // through a whole presentation); all fine, the orb's captions say it in a line
    const worth = r.problems.length || r.gaps.length || (r.list || []).some((x) => !x.ok);
    req.prefix.push(note(r, worth));
    if (worth && J.settings.wakeScreen !== false && J.showNow) J.showNow(PAGE, page(r));
    else if (J.setStatus) J.setStatus('All systems up');
  });
  // the wake-up floater is a moment, not a page to keep: it goes a few seconds after the answer if still up
  // It keeps trying (the answer may still be speaking at the first look) until it is gone or it gave up.
  let closing = false;
  J.on('turn:end', () => {
    if (closing) return;
    closing = true;
    let tries = 0;
    const tick = () => {
      tries++;
      const up = J.popupPage && J.popupPage() === PAGE;
      if (!up) { closing = false; return; }
      if (!J.isSpeaking() || tries > 20) {
        try { J.displayCommand('hide'); } catch {}
        if (tries > 20) { closing = false; return; }
        setTimeout(() => { if (J.popupPage && J.popupPage() === PAGE) { try { J.displayCommand('hide'); } catch {} } closing = false; }, 2000);
        return;
      }
      setTimeout(tick, 4000);
    };
    setTimeout(tick, 8000);
  });

  // The profile fills itself: at start, when basics are missing, Assistant first looks for them in what he already
  // knows (his profile notes, his notes, the record of past conversations) in a silent request, and only what is
  // still missing afterwards is asked of the person (the wake-up note). Once a day at most for the same gaps.
  const FILL = P.data('profile-fill.json');
  const idleNow = () => J.sessionReady && J.sessionReady() && !J.s.thinking && !J.isSpeaking() && !J.s.turnOpen
    && J.s.earState !== 'listening' && J.s.earState !== 'transcribing';
  function hasHistory() {
    try { if (fs.readdirSync(path.join(P.BRAIN, 'raw')).some((f) => /\.jsonl$/.test(f))) return true; } catch {}
    if (P.SHARED) return true;
    try { return /^- /m.test(fs.readFileSync(path.join(P.BRAIN, 'profile.md'), 'utf8')); } catch { return false; }
  }
  function fillFromHistory(then) {
    const gaps = profileGaps();
    let last = {}; try { last = JSON.parse(fs.readFileSync(FILL, 'utf8')); } catch {}
    const key = gaps.map(([k]) => k).join(',');
    if (!gaps.length || !hasHistory() || (last.gaps === key && Date.now() - Date.parse(last.at || 0) < 864e5)) { then(); return; }
    if (!J.sendSilently) { then(); return; }
    const file = path.join(P.CONFIG, 'profile.json').replace(/\\/g, '/');
    const brain = (P.SHARED ? P.KNOWLEDGE : P.BRAIN).replace(/\\/g, '/');
    J.log(`profile: looking for ${key} in what he already knows`);
    J.sendSilently(`[Housekeeping, not from them: do not speak. Some basics about the person are missing from ${file}: `
      + `${gaps.map(([k, d]) => `${k} (${d})`).join(', ')}. Look for them in what you already know: ${brain}/${P.SHARED ? 'me' : 'profile.md'}, your notes in ${brain}, `
      + `and the record of past conversations (PY ${P.ROOT.replace(/\\/g, '/')}/app/core/memory/record/recall.py "a few words", for example "I work as", "my job", `
      + `"I speak", "call me"). Fill in only what the person clearly said about themselves or what a note states plainly; never guess `
      + `(pronouns only if they said them, not from a name). Write what you found to that file (strings; languages a list) and leave the rest empty. `
      + `Reply with one line: what you filled in.]`, () => {
      const left = profileGaps().map(([k]) => k);
      J.log(`profile: filled ${gaps.length - left.length} of ${gaps.length} from history; still missing: ${left.join(', ') || 'nothing'}`);
      try { fs.writeFileSync(FILL, JSON.stringify({ at: new Date().toISOString(), gaps: left.join(','), tried: key })); } catch {}
      then();
    });
  }

  // A fresh install: nobody to wake up for yet. Once the profile pass is done and the name is still unknown, he
  // introduces himself (the first-awakening skill).
  // The mark that he has (first-awakening.done) is written when that turn was really answered: something of the
  // mind's was said in it that is no error, and the turn ended. (15 Dec 2026: it was written before the request was
  // sent, so with a Claude login that had run out, or none yet, the turn failed and the person never met him: no
  // later start tried again.) A turn that failed, said nothing, was stopped, or lost its session leaves no mark:
  // the next start tries again, never this run a second time (firstAsked).
  let meeting = null;                                // the introduction's turn while it is open: { answered }
  const metNow = (ok, why) => {
    if (!meeting) return;
    meeting = null;
    if (!ok) { J.log(`first awakening: not answered (${why}); he introduces himself again at the next start`); return; }
    try { fs.writeFileSync(P.data('first-awakening.done'), new Date().toISOString()); } catch {}
    J.log('first awakening: answered, and marked as done');
  };
  J.on('harness', (ev) => {
    if (!meeting || !ev) return;
    if (ev.k === 'text') {
      // (a failed turn is known as mind/replies.js knows it: the harness's own mark, or its "API Error" line)
      if (ev.err || /^\s*API Error\b/i.test(String(ev.text || ''))) metNow(false, ev.err ? `the session could not work: ${ev.err}` : 'an API error');
      else if (!ev.partial && String(ev.text || '').trim()) meeting.answered = true;
    } else if (ev.k === 'end') metNow(meeting.answered, 'the turn ended without a word');
  });
  J.on('session:lost', () => metNow(false, 'the session ended'));
  J.on('cancelled', () => metNow(false, 'it was stopped'));
  function introduce() {
    if (firstAsked || woken) return;
    if (!profileGaps().some(([k]) => k === 'name')) return;
    let done = false; try { done = fs.existsSync(P.data('first-awakening.done')); } catch {}
    if (done) return;
    firstAsked = true; woken = true;
    const r = check();
    J.log('first awakening: introducing himself');
    if (J.showNow) J.showNow(PAGE, page(r));
    meeting = { answered: false };
    // (20 Dec 2026: his own name is asked for here, out loud, and no longer in the installer's terminal)
    let named = true; try { named = !!String((P.profile ? P.profile() : {}).assistant || '').trim(); } catch {}
    J.sendRequest(`[First awakening: you have just been installed and this person has never talked to you. Use the first-awakening skill.${named ? '' : ` You have no name of your own yet: until they give you one you answer to "${P.assistant ? P.assistant() : 'Assistant'}".`} Health: ${r.problems.length ? r.problems.join('; ') : 'all systems fine'}.]`);
  }
  J.awakenIntroduce = introduce;
  // 22 Dec 2026: on a new PC the app is up before the person has signed in to what he thinks with, so the introduction
  // failed and waited for the next start: they sat before an assistant that never said a word. A harness that can tell
  // (signedIn, features/models/README.md) is asked first. Not signed in: said once, looked at again until it is, then a fresh
  // session (the old one started without a login) and the introduction, in this same run.
  let waiting = false; J.awakenWaits = () => waiting;       // (features/models/signin.js: whoever waits starts the session again)
  const LOOK = 10e3, LOOK_LATER = 60e3, LOOK_FOR = 15 * 60e3;
  function whenSignedIn(then) {
    const since = Date.now(); let waited = false;
    (function look() {
      const h = J.harness;
      if (!waited && (!h || typeof h.signedIn !== 'function')) { then(); return; }
      const again = () => { const t = setTimeout(look, Date.now() - since < LOOK_FOR ? LOOK : LOOK_LATER); if (t.unref) t.unref(); };
      if (!h || typeof h.signedIn !== 'function') { again(); return; }      // (its session is being started again)
      h.signedIn((yes) => {
        if (yes === false) {
          if (!waited) { waited = waiting = true; J.log('first awakening: not signed in yet; waiting for it'); if (J.mindFailed) J.mindFailed('auth', false, 'not signed in yet'); }
          again(); return;
        }
        if (!waited) { then(); return; }
        if (J.s.turnOpen || J.s.thinking) { again(); return; }
        waiting = false;
        J.log('first awakening: signed in now');
        woken = false;                                   // (what they asked meanwhile was not answered: they have not met him)
        if (J.mindFailure && J.mindFailure.mark) J.mindFailure.mark('auth');        // (kept for their return: no longer so)
        J.restartHarness('signed in');
        then();
      });
    })();
  }
  const unmet = () => { try { return !firstAsked && !fs.existsSync(P.data('first-awakening.done')) && profileGaps().some(([k]) => k === 'name'); } catch { return false; } };
  J.on('boot', () => {
    setTimeout(function start() {
      if (!idleNow()) { setTimeout(start, 15000); return; }
      const meet = () => setTimeout(function intro() { if (!idleNow()) { setTimeout(intro, 15000); return; } introduce(); }, 3000);
      fillFromHistory(() => { if (unmet()) whenSignedIn(meet); else meet(); });
    }, 40000);
  });

  J.fillProfile = fillFromHistory;
  J.awake = () => report;
  J.profileGaps = () => profileGaps().map(([k, d]) => ({ k, d }));
};
