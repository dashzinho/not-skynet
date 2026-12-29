"""22 Nov 2026: on launch, the first time he asks something, Assistant should "wake up": run a health check and check he
has the basic facts about his person, because Assistant is going to be shared and every new install starts knowing
nobody. The first request of a start carries a note (health, missing basics) and a "Waking up" floater appears at
once, even while the answer is being worked on; later requests and scheduled ones do not. A fresh install has
nothing in profile.json and a first-awakening skill to introduce himself with."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const fs = require('fs'), path = require('path'), ROOT = process.argv[1], H = process.argv[2];
const DISPLAY = path.join(H, 'display'), BRAIN = path.join(H, 'brain'), CONFIG = path.join(H, 'config');
for (const d of [DISPLAY, path.join(BRAIN, 'raw'), CONFIG]) fs.mkdirSync(d, { recursive: true });
fs.writeFileSync(path.join(BRAIN, 'profile.md'), '# Profile\n'); fs.writeFileSync(path.join(BRAIN, 'raw', '2026-11-20.jsonl'), '{}\n');
fs.writeFileSync(path.join(CONFIG, 'profile.json'), JSON.stringify({ name: 'Ana Silva', city: 'Porto', languages: ['Portuguese'], pronouns: '', work: '', wants: '' }));
const handlers = {}, sent = [], logs = [];
const base = {
  G: require(ROOT + '/app/features/screen/glance.js'), settings: {}, s: { turnOpen: false, turnOpenAt: 0, earState: 'standby' }, bootAt: Date.now() - 30000,
  P: { ROOT, DISPLAY, BRAIN, CONFIG, data: (n) => path.join(H, n), profile: () => JSON.parse(fs.readFileSync(path.join(CONFIG, 'profile.json'), 'utf8')) },
  log: (m) => logs.push(m), on: (e, f) => { (handlers[e] = handlers[e] || []).push(f); }, emit: () => {},
  send: () => {}, sendTo: (role, m) => sent.push([role, m]), hasRole: () => true, hasMain: () => false, fullScreenNow: () => false,
  isSpeaking: () => false, speechEndedAt: () => 0, lastSayAt: () => 0, route: () => {}, onMessage: () => {}, onConnect: () => {},
  clients: [], openMain: () => {}, healer: { incident: () => {} }, brain: null,
  ear: { proc: {}, ready: true, mic: 'USB mic' }, tts: { ready: false }, sessionUp: () => true, harnessDescribe: () => 'Claude Code',
  browserExists: () => true, instanceProblems: () => [], nudger: { h: { checks: () => ['the voice engine has not started'] } },
};
const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
require(ROOT + '/app/features/screen/display.js')(J);
require(ROOT + '/app/features/presence/awaken.js')(J);
const compose = (text) => { const req = { text, prefix: [] }; (handlers['request:compose'] || []).forEach((f) => f(req)); return req.prefix; };
const out = {};
out.scheduled = compose('[Scheduled task "news"] read the news').some((p) => /Waking up/.test(p));
const first = compose('what is the weather like');
J.s.turnOpen = true; J.s.turnOpenAt = Date.now();                  // the request is now being worked on
out.note = first.find((p) => /^\[Waking up/.test(p)) || '';
out.second = compose('and tomorrow?').some((p) => /Waking up/.test(p));
out.gaps = J.profileGaps().map((g) => g.k);
const silent = [];
J.sendSilently = (t, done) => { silent.push(t); fs.writeFileSync(path.join(CONFIG, 'profile.json'), JSON.stringify({ name: 'Ana Silva', city: 'Porto', languages: ['Portuguese'], pronouns: '', work: 'nurse', wants: '' })); done(true); };
J.fillProfile(() => {
  J.fillProfile(() => {
    out.fill = { asked: silent.length, recall: /recall\.py/.test(silent[0] || ''), gaps: /pronouns.*work.*wants/.test(silent[0] || ''), noGuess: /never guess/.test(silent[0] || ''),
      left: JSON.parse(fs.readFileSync(path.join(H, 'profile-fill.json'), 'utf8')).gaps };
  });
});
setTimeout(() => {
  const pop = sent.filter(([r, m]) => r === 'popup' && m.t === 'popup' && m.open);
  out.popup = pop.length ? { id: pop[0][1].id, size: pop[0][1].size } : null;
  out.held = logs.some((l) => /waking-up\.html held/.test(l));
  const html = fs.readFileSync(path.join(DISPLAY, 'waking-up.html'), 'utf8');
  out.page = { autoplay: /data-autoplay/.test(html), voiceBad: /data-label="Voice" data-value="Check"/.test(html), name: /<h2>Ana<\/h2>/.test(html), missing: /Still to learn:[^<]*what they do/.test(html) };
  out.report = JSON.parse(fs.readFileSync(path.join(H, 'awake.json'), 'utf8')).memory;
  console.log(JSON.stringify(out)); process.exit(0);
}, 800);
"""


def run(check):
    h = tempfile.mkdtemp(prefix="assistant-wake-")
    r = subprocess.run(["node", "-e", JS, ROOT, h], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the wake-up ran", False, (r.stderr or r.stdout)[-400:]); return
    check("a scheduled task does not count as waking up", not o["scheduled"], str(o))
    n = o["note"]
    check("the first request of a start carries the wake-up note: health and the missing basics",
          "voice engine has not started" in n and "pronouns" in n and "work" in n and "wants" in n and "name (" not in n, n[:300])
    check("...telling him to answer first and ask for one basic at most", "Answer the request first" in n and "ask for the first missing basic" in n, "")
    check("later requests do not", not o["second"], "")
    check("the profile gaps are the empty basics", o["gaps"] == ["country", "pronouns", "work", "wants"], str(o["gaps"]))
    check("the Waking up floater appears at once, even while the answer is being worked on",
          o["popup"] == {"id": "waking-up.html", "size": "small"} and not o["held"], str(o["popup"]))
    check("it builds up on its own and shows what is wrong and what is still unknown", all(o["page"].values()), str(o["page"]))
    f = o.get("fill") or {}
    check("before asking, the missing basics are looked for in what he already knows (notes, past conversations), never guessed",
          f.get("recall") and f.get("gaps") and f.get("noGuess"), str(f))
    check("...once: the same gaps are not looked for again the same day, and what was found is no longer missing",
          f.get("asked") == 1 and f.get("left") == "country,pronouns,wants", str(f))
    check("it counts his memory", o["report"]["notes"] >= 1 and o["report"]["days"] == 1, str(o["report"]))
    seed = json.load(open(os.path.join(ROOT, "starter", "config", "profile.json"), encoding="utf-8"))
    check("a fresh install knows nobody: every basic is empty in the seed",
          all(k in seed and not seed[k] for k in ("name", "city", "country", "languages", "pronouns", "work", "wants")), str(seed))
    skill = os.path.join(ROOT, "starter", "brain", "skills", "first-awakening", "SKILL.md")
    check("a fresh install has the first-awakening skill", os.path.exists(skill) and "one per reply" in open(skill, encoding="utf-8").read(), "")
    src = open(os.path.join(ROOT, "app", "core", "engine", "run", "main.js"), encoding="utf-8").read()
    check("the wake-up module is loaded", "'../../../features/presence/awaken'" in src, "")
