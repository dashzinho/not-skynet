"""22 Dec 2026, code review: on a new PC the installer opened the sign-in and started him in the same moment. His
introduction failed (nobody had signed in yet) and waited for the next start, what he said was that a login "has expired",
and the session nobody sees stood at Claude Code's first question, the colours of its text. Now the installer waits for
the sign-in; and he, if there is still none, says so once, looks again, and introduces himself in the same run."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

WAIT = r"""
// (in a scope of its own: under node -e a name at the top, and node's own modules, are seen by every file it loads,
// which hid a missing require in mind/replies.js)
for (const k of ['fs', 'path', 'os']) delete globalThis[k];
(() => {
const fs = require('fs'), path = require('path'), os = require('os'), ROOT = process.argv[1];
const realTimeout = setTimeout; global.setTimeout = (f) => { setImmediate(f); return { unref() {} }; };
const answers = (list) => { let n = 0; return { asked: () => n, signedIn: (cb) => { const a = list[Math.min(n, list.length - 1)]; n++; cb(a); } }; };
async function start(harness, o = {}) {
  const H = fs.mkdtempSync(path.join(os.tmpdir(), 'signin-')), handlers = {}, log = [];
  for (const d of ['brain', 'config']) fs.mkdirSync(path.join(H, d));
  const base = { settings: {}, s: { turnOpen: false, thinking: false, earState: 'standby' }, bootAt: Date.now() - 60000, harness,
    P: { ROOT, BRAIN: path.join(H, 'brain'), CONFIG: path.join(H, 'config'), data: (n) => path.join(H, n), profile: () => ({ name: o.name || '' }) },
    log: () => {}, on: (e, f) => { (handlers[e] = handlers[e] || []).push(f); }, isSpeaking: () => false, sessionReady: () => true, instanceProblems: () => [], browserExists: () => true,
    mindFailed: (k, asked) => log.push(`told ${k} ${asked}`), restartHarness: (w) => log.push(`restart ${w}`), sendRequest: (t) => log.push(/^\[First awakening/.test(t) ? 'introduces' : t) };
  const J = new Proxy(base, { get: (t, k) => (k in t ? t[k] : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
  require(ROOT + '/app/features/presence/awaken.js')(J);
  if (o.spoke) (handlers['request:compose'] || []).forEach((f) => f({ text: 'hello', prefix: [] }));
  (handlers.boot || []).forEach((f) => f());
  await new Promise((r) => realTimeout(r, 200));
  fs.rmSync(H, { recursive: true, force: true });
  return log;
}
// the lines
const line = (o) => {
  const said = [], J = new Proxy({ L: require(ROOT + '/app/core/engine/run/local'), settings: {}, s: {}, on: () => {}, emit: () => {}, log: () => {}, say: (t) => { said.push(t); }, healer: { incident() {} }, harness: o.harness,
    P: { person: () => ({ He: 'They', s: '' }), data: (n) => path.join(os.tmpdir(), 'no-such-' + n), profile: () => ({ name: o.name || '' }) } }, { get: (t, k) => (k in t ? t[k] : undefined), set: (t, k, v) => { t[k] = v; return true; } });
  require(ROOT + '/app/core/mind/replies.js')(J); J.mindFailed('auth', true); return said[0] || '';
};
(async () => {
  const out = {};
  out.inAlready = await start(answers([true]));
  const w = answers([false, false, false, true]); out.later = await start(w); out.looks = w.asked();
  out.spoke = await start(answers([false, true]), { spoke: true });
  out.cannotTell = await start(answers([null]));
  out.plain = await start({});
  const k = answers([false]); out.known = await start(k, { name: 'Sam' }); out.knownAsked = k.asked();
  out.never = line({}); out.expired = line({ name: 'Sam' }); out.codex = line({ harness: { signIn: { to: 'Codex', run: 'codex login', needs: 'a ChatGPT plan' } } });
  console.log(JSON.stringify(out)); process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ fatal: String(e.stack || e).slice(0, 600) })); process.exit(0); });
})();
"""


def trust(home, folder):
    return subprocess.run([sys.executable, os.path.join(ROOT, "app", "features", "models", "claude-code", "trust.py"), folder], env=dict(os.environ, USERPROFILE=home, HOME=home), capture_output=True, text=True, timeout=60)


def installer(tmp, name, signed_in_first, signs_in, present=True, provider=None, got=False):
    """the sign-in part of install.ps1 as it is, with a stand-in for the harness's program"""
    block = open(os.path.join(ROOT, "install.ps1"), encoding="utf-8-sig").read().split("# ---- signing in ----")[1].split("# ---- signed in ----")[0]
    d = os.path.join(tmp, name)
    os.makedirs(os.path.join(d, "config"))
    mark = os.path.join(d, "login.txt")
    if signed_in_first:
        open(mark, "w").close()
    if provider:
        json.dump({"harness": "claude-code", "claude-code": {"provider": provider}}, open(os.path.join(d, "config", "settings.json"), "w"))
    status, login = os.path.join(d, "status.cmd"), os.path.join(d, "signin.cmd")
    open(status, "w").write(f'@if exist "{mark}" (exit /b 0) else (exit /b 1)\n')
    open(login, "w").write(f'@cd > "{d}\\where.txt"\n' + (f'@echo x> "{mark}"\n' if signs_in else "") + "@exit /b 0\n")
    ps = os.path.join(d, "t.ps1")
    open(ps, "w", encoding="utf-8-sig").write(f"""function Say($t) {{ Write-Output $t }}
$homeDir = '{d}'; $setDir = '{d}\\config'; $NoStart = $false; $present = ${str(present).lower()}
$h = @{{ id = 'claude-code'; label = 'Claude Code'; signin = '{login}'; status = '{status}'; needs = 'a plan' }}
$have = @({'' if got else '$h'}); $got = {'$h' if got else '$null'}
{block}""")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps], capture_output=True, text=True, timeout=90)
    w = os.path.join(d, "where.txt")
    return (r.stdout + r.stderr).strip(), open(w).read().strip() if os.path.exists(w) else None


def run(check):
    r = subprocess.run(["node", "-e", WAIT, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {"fatal": (r.stderr or r.stdout)[-400:]}
    if "fatal" in o:
        check("the wait for a login ran", False, o["fatal"]); return
    check("signed in already: he introduces himself, and his session is left alone", o["inAlready"] == ["introduces"], str(o["inAlready"]))
    check("not signed in: said once, looked at until they are, then a fresh session and the introduction in the same run",
          o["later"] == ["told auth false", "restart signed in", "introduces"] and o["looks"] == 4, f"{o['later']} {o['looks']}")
    check("...also when they had spoken to him before signing in", o["spoke"][-1:] == ["introduces"], str(o["spoke"]))
    check("a harness that cannot tell, or has no such question, is not waited for", o["cannotTell"] == ["introduces"] and o["plain"] == ["introduces"], f"{o['cannotTell']} {o['plain']}")
    check("someone he knows is not asked about", o["known"] == [] and o["knownAsked"] == 0, f"{o['known']} {o['knownAsked']}")
    check("who never signed in is not told a login expired, and hears what it takes", "not signed in to Claude yet" in o["never"] and "claude auth login" in o["never"] and "paid Claude plan" in o["never"] and "expired" not in o["never"], o["never"])
    check("who had one is told it expired, as before", "login has expired" in o["expired"] and "claude auth login" in o["expired"], o["expired"])
    check("on Codex it is Codex they are sent to", "codex login" in o["codex"] and "Claude" not in o["codex"], o["codex"])

    with tempfile.TemporaryDirectory() as home:
        f = os.path.join(home, ".claude.json")
        trust(home, home)
        d = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else {}
        check("a Claude Code never run here is past its first question, and trusts his folder", d.get("hasCompletedOnboarding") is True and any(v.get("hasTrustDialogAccepted") for v in d.get("projects", {}).values()), str(d)[:200])
        d["theme"] = "light"
        json.dump(d, open(f, "w", encoding="utf-8"))
        a = trust(home, home)
        check("...the second time nothing is written, and what is theirs stays", "already" in a.stdout and json.load(open(f, encoding="utf-8")) == d, a.stdout + a.stderr)
        open(f, "w").write("{ broken")
        trust(home, home)
        check("...and a file that cannot be read is left as it is", open(f).read() == "{ broken", "")

    if os.name != "nt":
        return
    with tempfile.TemporaryDirectory() as tmp:
        said, where = installer(tmp, "in", True, False)
        check("the installer: signed in already, nothing is opened or said", said == "" and where is None, said[-300:])
        said, where = installer(tmp, "new", False, True, got=True)
        check("...a harness just installed: the sign-in is waited for, in the person's own folder", said.endswith("Signed in to Claude Code.") and (where or "").lower() == os.environ["USERPROFILE"].lower(), f"{said[-300:]} {where}")
        said, where = installer(tmp, "old", False, True)
        check("...one that was here already but not signed in: the same", said.endswith("Signed in to Claude Code.") and where is not None, said[-300:])
        said, where = installer(tmp, "not", False, False)
        check("...closed without signing in: said, and the installer goes on", "Not signed in yet" in said and where is not None, said[-300:])
        said, where = installer(tmp, "nobody", False, True, present=False)
        check("...with nobody there, no window: the command is said", where is None and "in a terminal" in said, said[-300:])
        said, where = installer(tmp, "key", False, True, provider="kimi")
        check("...another provider's key needs no Claude login", said == "" and where is None, said[-300:])
