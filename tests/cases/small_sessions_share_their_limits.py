"""15 Dec 2026: the second lane (mind/lane.js) was written as a copy of the first word's session class (mind/front.js),
with the same arguments and the same stripped environment written out twice. What makes such a session safe to hand a
page's text to is exactly those: no tool, no connector, no settings, no record, none of the app's keys. Two copies can
be loosened one at a time. Both now get them from features/models/claude-code/minisession.js. Here: that they do, so a later
change cannot give one of them a tool or a key alone."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const path = require('path'), os = require('os'), { EventEmitter } = require('events');
const root = process.argv[1];
const DIRTY = { NOTSKYNET_KEY: 'k', NOTSKYNET_SIGN_PUB: 'p', NOTSKYNET_HUD: '1', NOTSKYNET_SELF: '1', NOTSKYNET_WORKER: '1', ANTHROPIC_BASE_URL: 'http://x', ANTHROPIC_AUTH_TOKEN: 't',
  CLAUDECODE: '1', CLAUDE_CODE_ENTRYPOINT: 'cli', CLAUDE_CODE_SSE_PORT: '1', CLAUDE_CODE_SESSION_ID: 's', CLAUDE_CODE_CHILD_SESSION: '1', CLAUDE_CODE_PARENT_PID: '1', SMALL_KEPT: 'yes' };
Object.assign(process.env, DIRTY);
const M = require(path.join(root, 'app/features/models/claude-code/minisession.js'));
const F = require(path.join(root, 'app/core/mind/front.js'));
const L = require(path.join(root, 'app/core/mind/lane.js'));
const BAD = /^(?:NOTSKYNET_KEY|NOTSKYNET_SIGN_PUB|NOTSKYNET_HUD|NOTSKYNET_SELF|NOTSKYNET_WORKER|ANTHROPIC_BASE_URL|ANTHROPIC_AUTH_TOKEN)$|^CLAUDECODE|^CLAUDE_CODE_(?:CHILD_SESSION|ENTRYPOINT|SSE_PORT|SESSION_ID|PARENT)/;
// a session that is not the real one: it records what it was started with and answers what it is told to
function fake(reply) {
  const made = [];
  const spawn = (exe, args, o) => {
    const p = new EventEmitter(); p.stdout = new EventEmitter(); p.stderr = new EventEmitter(); p.pid = 0; p.kill = () => {};
    p.stdin = { writable: true, destroyed: false, end() {}, write() {
      setTimeout(() => p.stdout.emit('data', JSON.stringify(reply) + '\n' + JSON.stringify({ type: 'result', subtype: 'success' }) + '\n'), 5);
      return true; } };
    made.push({ args, env: o.env, cwd: o.cwd });
    return p;
  };
  return { spawn, made };
}
const own = (C) => Object.getOwnPropertyNames(C.prototype).sort();
const out = { own: { front: own(F.Front), lane: own(L.Lane) }, is: [F.Front.prototype instanceof M.MiniSession, L.Lane.prototype instanceof M.MiniSession] };
const ERR = { type: 'assistant', error: 'authentication_failed', message: { id: 'e', content: [{ type: 'text', text: 'Failed to authenticate. Run claude auth login.' }] } };
(async () => {
  const one = async (C, name, sys, model) => {
    const r = {};
    // handed a dirty environment, and handed none (the app's own, dirty here)
    const a = fake(ERR), b = fake(ERR);
    const given = new C({ exe: 'x', env: { ...DIRTY }, log: () => {}, spawn: a.spawn }); given.start();
    const logs = [];
    const bare = new C({ exe: 'x', log: (m) => logs.push(m), spawn: b.spawn }); bare.start();
    const g = a.made[0], n = b.made[0];
    r.args = JSON.stringify(g.args) === JSON.stringify(M.sessionArgs(model, sys)) && JSON.stringify(n.args) === JSON.stringify(g.args);
    r.argv = g.args;
    r.bad = [Object.keys(g.env).filter((k) => BAD.test(k)), Object.keys(n.env).filter((k) => BAD.test(k))];
    r.kept = [g.env.SMALL_KEPT, n.env.SMALL_KEPT];
    r.cwd = g.cwd === os.tmpdir() && n.cwd === os.tmpdir();
    // a turn it could not make: never its answer, whichever way it is asked
    const raw = await bare.asked('anything at all please', 500);
    await new Promise((res) => setTimeout(res, 20));
    const said = await bare.ask('anything at all please', name === 'front' ? '' : 500, 500);
    r.err = [raw.text, raw.why, typeof said === 'string' ? said : said && said.text, logs.filter((l) => /authenticate/i.test(l) === false && /could not answer/.test(l)).length];
    given.stop(); bare.stop();
    return r;
  };
  out.front = await one(F.Front, 'front', F.SYSTEM, 'haiku');
  out.lane = await one(L.Lane, 'lane', L.SYSTEM, 'sonnet');
  out.clean = Object.keys(M.cleanEnv(DIRTY));
  out.same = process.env.NOTSKYNET_KEY === 'k';                          // (a copy is cleaned, never the app's own)
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, cwd=ROOT, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        check("the two small sessions run with a session of the test's own", False, (r.stderr or r.stdout)[-400:])
        return
    check("the first word and the second lane are both the one shared session", o["is"] == [True, True], str(o["is"]))
    # (what each may add is what it asks and what it does when up or rested: never how it is started or what it is given)
    check("neither has a start, arguments or an environment of its own",
          o["own"]["front"] == ["_rested", "_up", "ask", "askFull", "constructor"] and o["own"]["lane"] == ["ask", "constructor"], str(o["own"]))
    for name in ("front", "lane"):
        s = o[name]; a = s["argv"]
        check(f"{name}: its arguments are the shared ones, whole", s["args"] is True, str(a))
        check(f"{name}: no tool, no connector, no settings, no record",
              a[a.index("--tools") + 1] == "" and a[a.index("--setting-sources") + 1] == "" and "--strict-mcp-config" in a
              and "--no-session-persistence" in a and "--dangerously-skip-permissions" not in a and "--mcp-config" not in a, str(a))
        check(f"{name}: none of the app's keys, handed an environment or not, and the rest of it kept",
              s["bad"] == [[], []] and s["kept"] == ["yes", "yes"], str([s["bad"], s["kept"]]))
        check(f"{name}: a folder that is nobody's when it is given none", s["cwd"] is True, "")
        check(f"{name}: a turn it could not make is never its answer", s["err"][0] == "" and s["err"][1] == "error" and s["err"][2] == "" and s["err"][3] >= 1, str(s["err"]))
    check("the cleaned environment keeps only what is not the app's or a session's", o["clean"] == ["SMALL_KEPT"] and o["same"] is True, str(o["clean"]))
    for f in ("front.js", "lane.js"):
        src = open(os.path.join(ROOT, "app", "core", "mind", f), encoding="utf-8").read()
        check(f"{f} writes out no arguments, environment or session of its own",
              "'--tools'" not in src and "--setting-sources" not in src and "StreamSession" not in src and "process.env" not in src and "NOTSKYNET_KEY" not in src, "")
