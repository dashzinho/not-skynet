"""11 Dec 2026, the fourth review (four reviewers, then two more set against the repairs before any was made).
What was shown, each against the real code:
- his Claude login ran out, and "Failed to authenticate... run claude auth login" was said as his answer, five
  routines in a row ended in a second without a word, and an answer that mentioned a limit was replaced by "Claude
  has hit its usage limit"
- a mail with an accent or an emoji in it made the connector hook end in an error, which stops nothing: it went out
  with no question
- "~/..." was the home folder to the file tools and another folder to the guards: closed files opened by that name
- the pattern that reads a heredoc out of a command took minutes on a padded command, longer than a hook has
- a worker read the backups (copies of the settings and of their documents) and the record of what was said
- a routine could write itself a standing approval and send on it
- the guards of the day before refused ordinary work: a message approved for a time (its tool is in his memory, not
  in the product), marking handled mail read, a search with no folder named, an entry marked private
- a worker's page could be made to run script three ways; plain prose in it lost words; briefs that mention a
  screen or Chrome were refused; a list of jobs cut off mid-write restarted the numbers at 1
- an entry with an end date ran on after it; a mute from the tray let the line under way finish."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from blank_pane_noticed import page  # noqa: E402
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB")

# A worker's page on the screen: what is written into its frame, twice, and what is taken from it.
WORKER = r"""
async function test() {
  for (const v of [1, 2]) { await stage('full', 'w', I + `<h1>${v}</h1><script>x()</script>`, v); await from('full', { t: 'ready' }); }
  await from('full', { t: 'ask', text: 'yes' }); const d = F.Page.docs, n = d.map(nonce);
  out.policy = d.length === 2 && d.every((x, i) => policy(x).includes("default-src 'none'; script-src 'nonce-") && n[i] && n[i] === tagN(x) && x.includes('<script>x()'));
  out.afresh = n[0] !== n[1] && !F.Page.posted.some((m) => m.t === 'update'); out.asked = told('stageask').length; out.sandbox = F.Page.attrs.sandbox;
}
"""
# ...and how the frame is served: with the same walls, whatever its page asks for
SERVED = """
import http.client, json, sys, threading
from http.server import ThreadingHTTPServer
sys.path.insert(0, sys.argv.pop(1))
import server
server.Handler.key = 'made-up'
s = ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
threading.Thread(target=s.serve_forever, daemon=True).start()
def policy(path):
    c = http.client.HTTPConnection('127.0.0.1', s.server_address[1], timeout=5)
    c.request('GET', path, headers={'Cookie': f'screen{s.server_address[1]}=made-up'})
    r = c.getresponse(); r.read()
    return [r.status, r.getheader('Content-Security-Policy')]
print(json.dumps([policy('/frame'), policy('/')]))
"""


def node(js, *args, env=None):
    r = subprocess.run(["node", "-e", js, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-400:]


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-fourth-")
    H = home.replace(chr(92), "/")
    base = {k: v for k, v in os.environ.items() if k not in MARKS}
    base.update(ASSISTANT="1", NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
    for d in ("state/run", "state/logs", "state/backups/edits", "state/display", "state/workpages/7", "brain/raw", "brain/notes", "config"):
        os.makedirs(os.path.join(home, d), exist_ok=True)

    def hook(name, payload, raw=None, **env):
        data = raw if raw is not None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", name)], input=data, capture_output=True, env={**base, **env}, cwd=home, timeout=60)
        out = r.stdout.decode("utf-8", "replace")
        try:
            return "deny: " + json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"]
        except Exception:
            return "allow" + (" !" + r.stderr.decode("utf-8", "replace")[-200:] if r.stderr.strip() else "")

    def py(code, **env):
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace", env={**base, **env}, cwd=home, timeout=60)
        return (r.stdout + r.stderr).strip()

    U = {"NOTSKYNET_UNATTENDED": "1"}
    WK = {**U, "NOTSKYNET_WALL": "1", "NOTSKYNET_WORKER": "7", "NOTSKYNET_DISPLAY_DIR": os.path.join(home, "state", "workpages", "7")}
    M = lambda n, **i: {"tool_name": "mcp__x__" + n, "tool_input": i}
    B = lambda c: {"tool_name": "Bash", "tool_input": {"command": c}}

    # ---- the hooks read what they are handed, whatever letters are in it ----
    mail = M("send_message", to=["someone@example.com"], body="ok \U0001F44D \u00c1 bient\u00f4t \u00cd")
    a = hook("guard_send.py", mail)
    check("a mail with an accent or an emoji in it is asked about like any other (the hook ended in an error, and it went out)", a.startswith("deny") and "send something out" in a, a[:160])
    a = [hook("guard_send.py", None, raw=b'{"tool_name": "mcp__x__send_message", "tool_inp', **U), hook("guard.py", None, raw=b'{"tool_name": "Bash", "tool_inp', **U),
         hook("guard.py", None, raw=b"\xff\xfe not json")]
    check("an event that cannot be read is refused in a run nobody attends, and stops nothing in the conversation", a[0].startswith("deny") and a[1].startswith("deny") and a[2] == "allow", str(a)[:300])

    # ---- "~" is the home folder to the guards too ----
    real_home = os.path.expanduser("~")
    a = [hook("guard.py", {"tool_name": "Read", "tool_input": {"file_path": "~/.claude/.credentials.json"}}, **U),
         hook("guard.py", {"tool_name": "Write", "tool_input": {"file_path": "~/.claude/settings.json", "content": "{}"}}, **U),
         hook("guard.py", {"tool_name": "Read", "tool_input": {"file_path": "~/.claude/.credentials.json"}}, **WK)]
    check("a closed file is closed under ~/ as under its full name", all(x.startswith("deny") for x in a) and real_home, str(a)[:300])

    # ---- a long command is read in the time a hook has ----
    t = time.time()
    pad = "<<a\n" * 1500
    a = [hook("guard.py", B("echo hi\n" + pad + "\npython app/features/abilities/pc/typetext.py type x"), **U), hook("guard.py", B("echo " + "x" * 210_000), **U)]
    took = time.time() - t
    check("a command padded with heredocs is read in seconds, and still refused for what it does; one too long to read is refused", a[0].startswith("deny") and a[1].startswith("deny") and "too long" in a[1] and took < 30, f"{took:.1f}s {str(a)[:200]}")
    a = py("import sys; sys.path.insert(0, r'%s'); import notskynet_paths; import guard_io as G; print([G.scrub('cat <<EOF > f\\nrm -rf /\\nEOF\\necho ok'), G.scrub('python - <<\"PY\"\\nimport os\\nPY'), G.scrub(\"a 'rm x' b\")])" % os.path.join(ROOT, "app", "core", "engine", "guard"))
    check("a heredoc's body and a quoted string are text, not commands, as before", "rm" not in a and "echo ok" in a and "import os" not in a, a[:200])

    # ---- a worker reads its job, his notes and the product: not the backups, the logs or what was said ----
    for f in ("state/backups/edits/x.json", "state/logs/assistant.log", "state/whatsapp-done.jsonl", "brain/raw/2026-12-10.md", "brain/notes/a.md", "state/display/p.html", "state/workpages/7/notes.md"):
        open(os.path.join(home, f), "w").write("x")
    R = lambda f: hook("guard.py", {"tool_name": "Read", "tool_input": {"file_path": f"{H}/{f}"}}, **WK)
    closed = [f for f in ("state/backups/edits/x.json", "state/logs/assistant.log", "state/whatsapp-done.jsonl", "brain/raw/2026-12-10.md", "config/settings.json") if not R(f).startswith("deny")]
    opened = [f for f in ("brain/notes/a.md", "state/display/p.html", "state/workpages/7/notes.md") if R(f) != "allow"]
    g = [hook("guard.py", {"tool_name": "Grep", "tool_input": {"pattern": "x", "path": f"{H}/brain"}}, **WK), hook("guard.py", {"tool_name": "Grep", "tool_input": {"pattern": "x", "path": f"{H}/brain/notes"}}, **WK),
         hook("guard.py", {"tool_name": "Grep", "tool_input": {"pattern": "x"}}, **U)]
    check("a worker reads its job's folder, his notes and the display, and none of the backups, the logs, the record or the settings", not closed and not opened, f"open: {closed} refused: {opened}")
    check("a search that would take in the record is refused, one of his notes is not, and one with no folder is asked to name it (not told to give up)",
          g[0].startswith("deny") and g[1] == "allow" and "Name the folder" in g[2] and "another way" not in g[2], str(g)[:400])

    # ---- no approval is written, or sent on, by a run nobody attends ----
    a = [hook("guard.py", {"tool_name": "Write", "tool_input": {"file_path": f"{H}/state/whatsapp-standing.json", "content": "[]"}}, **U),
         hook("guard.py", B(f'python "{H}/brain/abilities/whatsapp/whatsapp.py" send-standing s1'), **U)]
    check("a routine writes itself no standing approval and sends on none", all(x.startswith("deny") for x in a), str(a)[:300])

    # ---- connectors: what a routine really does is let through, what reaches anyone is not ----
    ok = [M("unlabel_thread", threadId="1", labelIds=["UNREAD"]), M("update_message_labels", messageId="1", removeLabelIds=["UNREAD"]),
          M("create_event", summary="Dentist", visibility="private"), M("update_event", eventId="1", summary="Dentist", notificationLevel="NONE")]
    no = [M("unlabel_thread", threadId="1", labelIds=["INBOX"]), M("unlabel_thread", threadId="1", labelIds=["UNREAD", "INBOX"]), M("update_message_labels", messageId="1", removeLabelIds=["UNREAD"], addLabelIds=["TRASH"]),
          M("update_event", eventId="1", summary="Moved"), M("update_event", eventId="1", description="<b>x</b>", notificationLevel="ALL"), M("create_event", summary="Away", eventType="OUT_OF_OFFICE"),
          M("create_event", summary="x", visibility="public")]
    a = [p["tool_name"] + json.dumps(p["tool_input"]) for p in ok if hook("guard_send.py", p, **U) != "allow"]
    b = [p["tool_name"] + json.dumps(p["tool_input"]) for p in no if not hook("guard_send.py", p, **U).startswith("deny")]
    check("a routine marks handled mail read and keeps a private entry; it takes no other label off and changes no entry that would mail its guests", not a and not b, f"refused: {a} allowed: {b}")

    # ---- this PC by another spelling ----
    urls = ["http://localhost./", "http://printer.lan./x", "http://127.0.0.1%2e/", "http://127.0.0.1\\@example.com/", "http://\uff11\uff12\uff17.0.0.1/", "http://100.64.0.1/", "file:///C:/Users", "http:///x"]
    a = [u for u in urls if not hook("guard.py", {"tool_name": "WebFetch", "tool_input": {"url": u, "prompt": "x"}}, **U).startswith("deny")]
    b = hook("guard.py", {"tool_name": "WebFetch", "tool_input": {"url": "https://example.com/a?b=1", "prompt": "x"}}, **U)
    check("this PC and its network are not fetched under any of their other spellings, and the web still is", not a and b == "allow", f"{a} {b[:80]}")

    # ---- the session could not work: known by its own mark, said as what it is ----
    o, err = node(r"""const ST = require('./app/features/models/claude-code/stream');
const fail = (error, text) => ({ type: 'assistant', error, isApiErrorMessage: true, message: { id: 's1', model: '<synthetic>', usage: { input_tokens: 0 }, content: [{ type: 'text', text }] } });
const ans = (text) => ({ type: 'assistant', message: { id: 'a1', content: [{ type: 'text', text }] } });
const run = (...ms) => { const m = new ST.StreamMapper(); return ms.flatMap((x) => m.feed(x)).filter((e) => e.k === 'text'); };
const auth = run(fail('authentication_failed', 'Failed to authenticate: this login reached its time limit.'), { type: 'result', subtype: 'success', is_error: true, result: 'Failed to authenticate' });
const real = run(ans('To sign in again, run claude auth login. Your limit reached its reset.'), { type: 'result', subtype: 'success', result: 'x' });
const went = run(fail('overloaded', 'Overloaded'), ans('Here is the answer.'), { type: 'result', subtype: 'success', result: 'x' });
const cut = run({ type: 'assistant', error: 'max_output_tokens', message: { id: 'a2', content: [{ type: 'text', text: 'A long answer' }] } }, { type: 'result', subtype: 'success', result: 'x' });
// what replies.js does with them
function world() {
  const h = {}, said = [], sent = [], record = [];
  const J = { L: require('./app/core/engine/run/local'), settings: {}, s: { thinking: true, turnOpen: true, lastUserText: 'what is the time' },
    P: { person: () => ({ He: 'They', s: '' }) }, log: () => {}, send: () => {}, setStatus: () => {}, setThinking: () => {}, hush: () => {}, tellEar: () => {},
    on: (e, f) => { (h[e] = h[e] || []).push(f); }, emit: (e, a) => { if (e === 'said') record.push(a.text); (h[e] || []).forEach((f) => f(a)); },
    say: (t) => { said.push(t); }, sendRequest: (t) => sent.push(t), healer: { incident: () => {} },
    harness: { handleError: (t, k) => { if (/limit reached/.test(t)) { said.push('LIMIT'); return true; } return false; }, errorLine: () => 'cannot reach' },
    lastRequest: () => ({ text: 'what is the time', at: Date.now() }), isDisplayPath: () => false, walkthroughActive: () => false, lastSpoken: () => '', explore: null };
  require('./app/core/mind/replies')(J);
  const feed = (ev) => h.harness.forEach((f) => f(ev));
  return { J, said, sent, feed, ask: () => { (h.request || []).forEach((f) => f({ text: 'what is the time' })); feed({ k: 'user', text: 'what is the time' }); } };
}
const w1 = world(); w1.ask(); auth.forEach(w1.feed); w1.feed({ k: 'end' }); w1.ask(); auth.forEach(w1.feed);
const w2 = world(); w2.ask(); real.forEach(w2.feed);
// (by day: at night what nobody asked for is not said at all, tests/cases/said_to_an_empty_room.py, 15 Dec 2026)
const { mock } = require('node:test'); mock.timers.enable({ apis: ['Date'], now: new Date(2026, 11, 15, 14, 0).getTime() });
const w3 = world(); w3.J.mindFailed('auth', false, 'a routine'); w3.J.mindFailed('auth', false, 'a routine'); w3.J.mindFailed('auth', true);
mock.timers.reset();
const side = require('./app/features/models/claude-code/index.js');
console.log(JSON.stringify({ auth: auth.map((e) => [e.err, e.final, /^API Error: Failed to authenticate/.test(e.text)]), real: real.map((e) => [e.err || '', e.final]), went: went.map((e) => [e.err || '', e.text]),
  cut: cut.map((e) => [e.err || '', e.text]), said1: w1.said, sent1: w1.sent.length, said2: w2.said, said3: w3.said.length }));""")
    if o is None:
        check("the session's failures ran", False, err)
    else:
        check("a login that ran out is a failure by the session's own mark, never an answer", o["auth"] == [["auth", True, True]], str(o["auth"]))
        check("an answer that talks about logging in or a limit is an answer; one that went on after an overload is the answer; one that ran out of room is said",
              o["real"] == [["", True]] and o["went"] == [["", "Here is the answer."]] and o["cut"] == [["", "A long answer"]], str([o["real"], o["went"], o["cut"]]))
        check("he says what they must do, each time they ask, and asks nothing again by himself", len(o["said1"]) == 2 and all("login has expired" in s and "claude auth login" in s for s in o["said1"]) and o["sent1"] == 0, str(o["said1"])[:200])
        check("an answer is never taken for a usage limit by its words", "LIMIT" not in o["said2"] and len(o["said2"]) == 1, str(o["said2"])[:200])
        check("routines failing the same way are one announcement, not one each; their own request is always answered", o["said3"] == 2, str(o["said3"]))

    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    cc, sd, rp = src("app", "features", "models", "claude-code", "index.js"), src("app", "core", "mind", "side.js"), src("app", "core", "mind", "replies.js")
    check("a side run that the session could not make is told once and not tried again; one that broke before its first step is tried once more",
          "r.kind === 'auth' || r.kind === 'billing'" in sd and "J.mindFailed(r.kind, false" in sd and "!job.again" in sd and "again: true" in sd and "ST.failKind(m)" in cc, "")
    check("a failed turn is asked again by itself only when nothing was done or said in it", "owedTurn && !unasked && tool === null && said.length === 0" in rp, "")

    # ---- the schedule: an end date, and the tools it may run ----
    o, err = node(r"""const fs = require('fs'), path = require('path'), os = require('os');
const home = process.argv[1];
fs.mkdirSync(path.join(home, 'brain', 'abilities', 'wa'), { recursive: true });
fs.writeFileSync(path.join(home, 'brain', 'abilities', 'wa', 'wa.py'), 'print(1)');
fs.writeFileSync(path.join(home, 'brain', 'notes', 'x.py'), 'print(1)');
const src = fs.readFileSync('./app/core/engine/run/schedule.js', 'utf8');
const a = src.indexOf('function onDay('), b = src.indexOf('// The occurrences of an entry');
const DOW = ['sun', 'mon', 'tue', 'wed', 'thu', 'fri', 'sat'], localDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const onDay = new Function('DOW', 'localDay', src.slice(a, b) + '; return onDay;')(DOW, localDay);
const c = src.indexOf('  const own = (argv) => {'), d = src.indexOf('  const fill =');
const J = { P: { ROOT: process.cwd(), BRAIN: path.join(home, 'brain') } };
const own = new Function('J', 'fs', 'path', src.slice(c, d) + '; return own;')(J, fs, path);
const runs = (p) => own([p, 'x'])[0] === p;
console.log(JSON.stringify({ until: [onDay({ until: '2026-12-14' }, new Date(2026, 11, 14)), onDay({ until: '2026-12-14' }, new Date(2026, 11, 15)), onDay({}, new Date(2026, 11, 15)), onDay({ until: 'soon' }, new Date(2026, 11, 15))],
  own: [runs(path.join(process.cwd(), 'app', 'features', 'reminders', 'nudge.py')), runs(path.join(home, 'brain', 'abilities', 'wa', 'wa.py')), runs(path.join(home, 'brain', 'notes', 'x.py')), runs(path.join(home, 'brain', 'abilities', '..', 'notes', 'x.py')), runs(path.join(os.tmpdir(), 'x.py'))] }));""", home)
    if o is None:
        check("the schedule's rules ran", False, err)
    else:
        check("an entry with an end runs on its last day and not after", o["until"] == [True, False, True, True], str(o["until"]))
        check("the schedule runs his own tools, the product's and the abilities in his memory, and no other file", o["own"] == [True, True, False, False, False], str(o["own"]))

    # ---- a worker's page is shown, not run; its brief is read for what it asks; its list survives a cut-off write ----
    o, err = node(r"""const fs = require('fs');
const src = fs.readFileSync('./app/core/mind/workers.js', 'utf8');
const a = src.indexOf("  const MARK = '<!--assistant-inert-->';"), b = src.indexOf('  function land(job, first)');
const inert = new Function(src.slice(a, b) + '; return inert;')();
const NEEDS = new Function(src.slice(src.indexOf('const NEEDS_MIND'), src.indexOf('const MODELS')) + '; return NEEDS_MIND;')();
const bad = ['<scr<script></script>ipt>alert(1)</scr<script></script>ipt>', '<svg/onload=alert(1)>', '<img src="x"onerror="a()">', '<a href="java&#x73;cript:x()">a</a>', '<a href="java\tscript:x()">a</a>', '<meta http-equiv="refresh" content="0;url=http://x">', '<a href="https://x.com" target="_self">s</a>'];
const kept = ['<p>Option one = cheapest, online = 499 EUR, once = yes</p>', '<img src="data:image/png;base64,AAAA">', '<meta name="live" content="5">', '<a href="https://example.com/a?b=1">source</a>'];
const pop = fs.readFileSync('./app/features/screen/web/popup.html', 'utf8'), idx = fs.readFileSync('./app/features/screen/web/index.html', 'utf8'), dsp = fs.readFileSync('./app/features/screen/display.js', 'utf8');
console.log(JSON.stringify({ bad: bad.map(inert).filter((h) => /<script|onload|onerror|javascript:|java&#|refresh|target=/i.test(h.replace(/\s/g, ''))), kept: kept.filter((h) => inert(h) !== '<!--assistant-inert-->' + h),
  marked: inert('<p>x</p>').startsWith('<!--assistant-inert-->') && inert(inert('<p>x</p>')) === inert('<p>x</p>'),
  briefsOk: ['Compare the MacBook Air and the Dell XPS: price, battery, the screen, the keyboard.', 'Compare Chrome and Firefox on memory use, with sources.', 'Find backup tools that need no login and offer one-click restore.'].filter((x) => NEEDS.test(x)),
  briefsNo: ['Open the browser, log in to the shop and read the order history.', 'Open Chrome and take a screenshot of the order history page.', 'Sign in to the bank and read the balance.', 'Click on the first result and read it.'].filter((x) => !NEEDS.test(x)),
  policy: [pop, idx].every((s) => s.includes("default-src \\'none\\'; script-src \\'nonce-") && s.includes("const isInert = (h) => String(h || '').includes(INERT)") && /nonce="' \+ n \+ '"/.test(s)),
  noSwap: pop.includes('!isInert(m.html) && !isInert(cur.html)') && idx.includes('!isInert(page.html)'),
  noAsk: dsp.includes("a tap from a worker\\'s page was not taken as a request") && dsp.includes('page = marked(page);') }));""")
    if o is None:
        check("the worker's page rules ran", False, err)
    else:
        check("nothing that could run is left in a worker's page, by any of the spellings that got through", not o["bad"], str(o["bad"])[:300])
        check("plain prose, a picture carried in the page, a live page's mark and a link to a source are left as written", not o["kept"], str(o["kept"])[:300])
        check("the page is marked as a worker's, once", o["marked"] is True, "")
        check("every screen shows a marked page under a policy that runs only the kit, paints it afresh, and takes no request from it", o["policy"] and o["noSwap"] and o["noAsk"], str([o["policy"], o["noSwap"], o["noAsk"]]))
        check("a brief is refused for what it asks (a browser, a login, a screenshot), not for a word in it", not o["briefsOk"] and not o["briefsNo"], str([o["briefsOk"], o["briefsNo"]]))

    o, err = page(WORKER)
    check("...the screen too: the policy stands before the page, a new number each time, and nothing is asked in their name", bool(o) and o["policy"] and o["afresh"] and o["asked"] == 0, str(o or err))
    served = subprocess.run([sys.executable, "-c", SERVED, os.path.join(ROOT, "app", "features", "screen", "os")], capture_output=True, text=True, encoding="utf-8", env=base, cwd=home, timeout=60)
    try:
        (fs, frame), (ps, whole) = json.loads(served.stdout)
        sealed = fs == ps == 200 and "sandbox allow-scripts;" in frame and "script-src 'self';" in whole and "default-src 'none'" in whole
    except (ValueError, TypeError):
        sealed = False
    check("what he shows stands in a frame that is nobody's (scripts, and nothing else), and the screen itself runs only its own files", sealed and bool(o) and o["sandbox"] == "allow-scripts", (served.stdout + served.stderr)[-400:])

    wk = src("app", "core", "mind", "workers.js")
    check("the list of jobs is written whole, a list that cannot be read is kept aside and the numbers go on, and a result not yet told is told at the next start",
          "fs.renameSync(`${FILE}.tmp`, FILE)" in wk and ".bad`)" in wk and "if (n > seq) seq = n" in wk and "job.untold = { text, pages: pages || [], failed: !!o.failed }" in wk and "delete job.untold" in wk and "jobs.filter((j) => j.untold)" in wk, "")
    ins, wc = src("starter", "brain", "instructions.md"), src("app", "core", "mind", "workctl.py")
    check("the brief goes by a file he writes, never on the command line, and the tool takes that file away", "--brief-file {STATE}/briefs/" in ins and "loses every $" in ins and 'os.path.join(P.STATE, "briefs")' in wc and "os.remove(bf)" in wc, "")

    # ---- small things that lost something ----
    sp, hs, up, st = src("app", "features", "voice", "speech.js"), src("app", "core", "engine", "plugs", "harness.js"), src("app", "core", "engine", "run", "update.py"), src("tests", "selftest.py")
    check("muted from the tray, what is being said stops and what waited is let go; what was never said is written down; the screens are told of a change, not four times a second",
          "if (muted && !wasMuted)" in sp and "heldSpeech = []; hush(); }" in sp and "never said (held" in sp and "now !== voiceSent" in sp, "")
    check("a session that falls over mid-answer says so, once", "My session dropped in the middle of that" in hs and "J.s.turnOpen && lr && lr.at" in hs, "")
    check("an update whose test runs out of time is taken back, and edits made meanwhile are not wiped", "except subprocess.TimeoutExpired" in up and '"reset", "--keep"' in up and '"reset", "--hard"' not in up, "")
    check("the self-test never inherits the key or the marks of the run that started it", '"NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_KEY"' in st, "")
    f = py("import notskynet_paths as P; print(P.data('reminders.json'))")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    open(f, "w").write('[{"due": 1, "text": "old"')
    a = py("import runpy, sys; sys.argv = ['remind.py', 'add', 'new one', '--in', '5m']; runpy.run_path(r'%s', run_name='__main__')" % os.path.join(ROOT, "app", "features", "reminders", "remind.py"))
    bad = [x for x in os.listdir(os.path.dirname(f)) if x.startswith("reminders.json.") and x.endswith(".bad")]
    check("a list of reminders that cannot be read is kept aside and said, not written over in silence", "could not be read" in a and len(bad) == 1 and "new one" in open(f).read(), a[:200])
