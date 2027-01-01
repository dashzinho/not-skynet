"""23 Nov 2026, measured on logged sessions: every one started at 53,000 tokens before its first word, about a third of
it not his: the person's own Claude Code setup rode along (38 foreign skills of 46, an instructions file for coding,
Claude Code's own memory) and 230 tools from 15 connectors, five of them ever used. Idle, the stage redrew itself
every frame (42% of a processor core, 2 GB) and nothing called it broken. And smaller things: a second model process
that answered one question in five days, a PowerShell start before every request, "show me the current reminders"
taken for an app, a one-sentence question waiting two seconds to be taken."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402
PY = os.path.join(ROOT, "venv", "Scripts", "python.exe")
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))


def node(js, *args, env=None):
    r = subprocess.run(["node", "-e", js, *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env=env)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except Exception:
        return None, (r.stderr or r.stdout)[-300:]


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    ix = src("app", "features", "models", "claude-code", "index.js")

    # ---- the session carries only what is his ----
    check("the session leaves the person's own Claude Code setup out (settings, skills, plugins)",
          "args.push('--setting-sources', 'project,local')" in ix and "if (!personal(J))" in ix, "")
    check("...their instructions file for coding and Claude Code's own memory too",
          "claudeMdExcludes" in ix and "autoMemoryEnabled: false" in ix, "")
    check("what those settings used to answer is said explicitly (how hard to think, the start-up confirmation)",
          "effortLevel: J.of('claude-code').effort || 'low'" in ix and "skipDangerousModePermissionPrompt: true" in ix, "")
    check("it can be brought back by setting, and by itself if a session will not start without it",
          "J.of('claude-code').personal === true" in ix and "run(J).personalFallback = true" in ix and "started it with the personal setup instead" in ix, "")
    check("what a run learnt about starting sessions is kept with the app, never written into his settings (a fallback taken once stuck for good)",
          "J._ccRun = J._ccRun ||" in ix and "_personalFallback" not in ix and "_noStream" not in ix, "")
    check("a confirmation screen is never taken for the prompt (its list draws the same pointer)", "if (!ready && asking()) { setTimeout(fallBack, 1500); return; }" in ix, "")
    check("an old session object never closes the new session as a leftover (every restart did, 23 Nov)", "const keep = run(J).pid || -1;" in ix and "setTimeout(sweep, 2500)" not in ix, "")
    check("the session's log is known by name (an id of his choosing), no longer only guessed from its text",
          "'--session-id', sid" in ix and "watcher.prefer = path.join(projectDir(J.P.HOME), `${sid}.jsonl`)" in ix
          and "this.prefer && fs.existsSync(this.prefer)" in src("app", "features", "models", "claude-code", "transcript.js"), "")

    # ---- connectors: only the ones he uses ----
    proj = tempfile.mkdtemp(prefix="assistant-conn-")
    names = ["mcp__claude_ai_Canva__create", "mcp__claude_ai_Canva__export", "mcp__claude_ai_Gmail__search_threads", "mcp__claude-in-chrome__navigate",
             "mcp__claude_ai_Google_Drive__search", "WebSearch", "mcp__claude_ai_Hugging_Face_Hub__search_models"]
    with open(os.path.join(proj, "a.jsonl"), "w", encoding="utf-8") as f:
        f.write(json.dumps({"type": "attachment", "attachment": {"type": "deferred_tools_delta", "addedNames": names}}) + "\n")
        f.write(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "mcp__claude_ai_Gmail__search_threads", "input": {}}]}}, separators=(",", ":")) + "\n")
    o, err = node(r"""const CN = require('./app/features/models/claude-code/connectors');
const st = { seen: {}, used: {} }; CN.scan(process.argv[1], st, { limit: 10, uses: true });
const now = Date.now(), day = 86400e3, out = { seen: Object.keys(st.seen).sort(), used: Object.keys(st.used) };
for (const k of Object.keys(st.seen)) st.seen[k] = 0;                         // on the account for a long time
CN.scan(process.argv[1], st, { limit: 3 });                                    // every later start looks again: what was known stays known
out.kept0 = Object.values(st.seen).every((v) => v === 0);
out.plan = CN.plan(st, {}, now);
out.keep = CN.plan(st, { keep: ['Canva'] }, now).off;
out.offCfg = CN.plan(st, { off: ['gmail'] }, now).off;
out.all = CN.plan(st, { all: true }, now).off;
st.seen.claude_ai_Strava = now - 3 * day;                                     // added three days ago, never used yet
out.grace = CN.plan(st, {}, now).off.includes('claude_ai_Strava');
st.seen.claude_ai_Strava = now - 20 * day;
out.afterGrace = CN.plan(st, {}, now).off.includes('claude_ai_Strava');
st.used.claude_ai_Gmail = now - 40 * day;                                     // not used for forty days
out.stale = CN.plan(st, {}, now).off.includes('claude_ai_Gmail');
st.seen.claude_ai_Google_Calendar = 0;
const f = (n, p) => { const r = CN.find(st, n, p); return r ? (r.server || r.ambiguous) : null; };
out.find = [f('the canva connector'), f('google drive'), f('hugging face'), f('nothing like it'), f('google'), f('g'), f('claude_ai_Canva')];
// two connectors called the same: "gmail" (his own server) and "claude_ai_Gmail"
st.seen.gmail = 0;
out.twins = [f('gmail'), f('gmail', (s) => s === 'gmail'), CN.plan(st, { keep: ['gmail'] }, now).off.includes('claude_ai_Gmail'), CN.plan(st, { off: ['claude_ai_Gmail'] }, now).on.includes('gmail') || CN.plan(st, { off: ['claude_ai_Gmail'] }, now).off.includes('gmail')];
out.twinOff = CN.plan(st, CN.choose({}, 'claude_ai_Gmail', false, st), now); out.twinOffHas = [out.twinOff.off.includes('claude_ai_Gmail')];
const c1 = CN.choose({ off: ['Canva'] }, 'claude_ai_Canva', true, st), c2 = CN.choose(c1, 'claude_ai_Canva', false, st);
out.choose = [c1, c2]; out.label = CN.label('claude_ai_Google_Drive');
out.bad = [CN.plan(st, { keep: 'Gmail', off: null }, now).on.length > 0, CN.sane({ keep: 'x', all: 1 })];
console.log(JSON.stringify(out));""", proj)
    if o is None:
        check("connectors ran", False, err)
    else:
        check("the connectors on the account and the ones used are read from the session logs",
              o["seen"] == ["claude-in-chrome", "claude_ai_Canva", "claude_ai_Gmail", "claude_ai_Google_Drive", "claude_ai_Hugging_Face_Hub"] and o["used"] == ["claude_ai_Gmail"], str(o["seen"]) + str(o["used"]))
        check("a connector never used is left out; the browser and the ones in use stay",
              o["plan"]["off"] == ["claude_ai_Canva", "claude_ai_Google_Drive", "claude_ai_Hugging_Face_Hub"] and "claude-in-chrome" in o["plan"]["on"] and "claude_ai_Gmail" in o["plan"]["on"], str(o["plan"]))
        check("looking again at a later start does not make a known connector new (23 Nov: nothing was ever left out)", o["kept0"] is True, "")
        check("his choice wins both ways (keep, off), and 'all' never trims", "claude_ai_Canva" not in o["keep"] and "claude_ai_Gmail" in o["offCfg"] and o["all"] == [], str(o))
        check("a connector he just added gets two weeks before it is judged", o["grace"] is False and o["afterGrace"] is True, str(o))
        check("one not used for a month is left out", o["stale"] is True, "")
        check("a connector is found by the name he says, or by its exact name", o["find"][:4] == ["claude_ai_Canva", "claude_ai_Google_Drive", "claude_ai_Hugging_Face_Hub", None]
              and o["find"][6] == "claude_ai_Canva" and o["label"] == "Google Drive", str(o["find"]))
        check("a word that fits several is a question back, a letter fits none (never the first one that matches)",
              isinstance(o["find"][4], list) and len(o["find"][4]) >= 2 and o["find"][5] is None, str(o["find"][4:6]))
        check("two connectors called the same are told apart: the one meant by the switch, each kept or left out on its own",
              isinstance(o["twins"][0], list) and o["twins"][1] == "gmail" and o["twinOffHas"] == [True] and "gmail" not in o["twinOff"]["off"] or "gmail" in o["twinOff"]["off"] and o["twinOffHas"] == [True], str(o["twins"]))
        check("switching one on or off keeps it in exactly one list, by its exact name", o["choose"][0] == {"keep": ["claude_ai_Canva"], "off": []} and o["choose"][1] == {"keep": [], "off": ["claude_ai_Canva"]}, str(o["choose"]))
        check("a setting left in the wrong shape by hand does not break the plan", o["bad"][0] is True and o["bad"][1] == {"keep": [], "off": []}, str(o["bad"]))
    check("the route refuses what it does not know, never leaves the browser out, and a stop drops a pending switch",
          "['list', 'new', 'on', 'off'].includes(c)" in ix and "it is never left out" in ix and "mine.cancel = () => { pendingSwitch = null; }" in ix, "")
    check("the session is started without the left-out connectors, and told which they are and how to bring one back",
          "...off.map((sv) => `mcp__${sv}`)" in ix and "CONNECTORS LEFT OUT" in ix and "connectors.py" in ix, "")
    check("bringing one back restarts the session and asks the request again", "J.retryLastRequest(); J.restartHarness(`connector" in ix, "")
    check("its listeners are added once, not with every session (a session is created per restart)", "if (!J._ccOnce)" in ix, "")

    # ---- the quick lane is gone; the per-request hook is one small Python start ----
    gone = [p for p in ("app/features/models/claude-code/quick.js", "app/core/mind/quick-prompt.js") if os.path.exists(os.path.join(ROOT, *p.split("/")))]
    rq = src("app", "core", "mind", "requests.js")
    check("the second model process that answered one question in five days is gone",
          not gone and "askQuick" not in rq and "quickEligible" not in src("app", "core", "mind", "intents.js") and "OpenCodeQuick" not in src("app", "features", "models", "opencode", "server.js"), str(gone))
    check("no PowerShell is started before every request", "ps('stop.ps1')" not in ix and "UserPromptSubmit: [{ hooks: [py(" in ix, "")
    check("a prompt typed into the terminal still stops a reply being spoken", 'P.call_app("/stop"' in src("app", "features", "models", "claude-code", "ack.py"), "")

    # ---- "open ..." is a name, not a sentence ----
    o, err = node(r"""const L = require('./app/core/engine/run/local');
const t = ['Can you show me the current reminders?', 'Can you run the brief skill?', 'Open week ahead on your screen', 'run the tests', 'show me the news',
  'Open Spotify', 'open the budget app', 'go to youtube', 'show me downloads', 'Hey Assistant, open my code projects folder', 'launch task manager', 'show me the recipe', 'show me spotify'];
console.log(JSON.stringify(t.map((x) => { const r = L.localIntent(x); return r && r.run ? r.run.slice(1).join(' ') : null; })));""")
    check("with no list of what exists yet, a cautious rule decides: sentences are not apps, plain names are",
          o is not None and o[:5] == [None] * 5 and o[5] == "open spotify" and o[11:] == [None, None], str(o or err))
    o, err = node(r"""const fs = require('fs'), os = require('os'), path = require('path');
process.env.NOTSKYNET_HOME = fs.mkdtempSync(path.join(os.tmpdir(), 'assistant-apps-'));
const P = require('./app/core/engine/settings/paths'); fs.mkdirSync(path.dirname(P.data('cache', 'x')), { recursive: true });
fs.writeFileSync(P.data('cache', 'apps-known.json'), JSON.stringify({ names: ['spotify', 'budget', 'youtube', 'downloads', 'code projects', 'task manager'], links: ['visual studio code', 'apple news', 'it takes two', 'steam', 'node.js'] }));
const L = require('./app/core/engine/run/local');
const t = ['Can you run the L checkup?', 'Can you show me the current reminders?', 'run the brief skill', 'open zzznothing', 'Open week ahead on your screen',
  'Open Spotify', 'open the budget app', 'go to youtube', 'show me downloads', 'open my code projects folder', 'launch task manager', 'Open Apple News', 'Launch It Takes Two', 'run visual studio code',
  'open node', 'show me steam', 'Can you show me the node?', 'show me the studio'];
console.log(JSON.stringify(t.map((x) => { const r = L.localIntent(x); return r && r.run ? r.run.slice(1).join(' ') : null; })));""")
    check("'open X' is done here only when X exists (22 Nov: \"run the L checkup\" and \"show me the current reminders\" were taken for apps)",
          o is not None and o[:5] == [None] * 5, str(o or err))
    check("every app, site and folder that exists opens at once, whatever words its name holds (Apple News, It Takes Two)",
          o is not None and o[5:14] == ["open spotify", "open budget", "open youtube", "open downloads", "open code projects", "open task manager", "open apple news", "open it takes two", "open visual studio code"], str(o or err))
    check("\"show me the X\" opens a program only by its full name: a word that is part of one is something to look at",
          o is not None and o[14:] == ["open node", "open steam", None, None], str(o or err))

    # ---- listening: a single short question is taken quickly ----
    import listener as L
    L.emit = lambda *a, **k: None
    # (14 Dec 2026: this check held such a question at 1.8 s or more, after the 1.1 s rule of 23 Nov was withdrawn. A complete
    # sentence of 8 to 20 words now ends after 1.2 s: something said after an early cut is folded into the running turn.
    # What it still guards: never as quick as the withdrawn 1.1 s, and an unfinished one keeps its patience.)
    check("a single question of eight to ten words waits 1.2 s (not the 1.1 s that was withdrawn), and unfinished it keeps its patience",
          L.turn_limit("Can you look through my old holiday photos?", 1.5) == 1.2 and L.turn_limit("Can you set up a skill like when I arrive?", 1.5) == 1.2
          and L.turn_limit("Can you set up a skill like when I arrive", 1.5) >= 1.8, "")
    check("a short complete request is still taken at once", L.turn_limit("What time is it?", 1.5) <= 0.9, "")
    check("trailing off still waits", L.turn_limit("Can you check the", 1.5) >= 2.9, "")
    ls = src("app", "features", "ears", "listener.py")
    check("the checks made while he speaks take the single best guess (they share the card with his voice)",
          "beam_size=1 if fast else 5" in ls and "transcribe(np.concatenate(snap), self.lang, fast=True)" in ls, "")
    check("a new install starts from two seconds of silence, not three (the app, the listener and the window agree)",
          "silence: [2, 0.8, 10]" in src("app", "core", "engine", "settings", "settings.js") and '"silence": 2.0' in ls and "after 2 s of silence" in src("app", "features", "screen", "web", "index.html"), "")

    # ---- the screen at rest, and a page that appears while he is already speaking ----
    s, err = page("""const drawn = async (ms) => { const was = net.frames; await pass(ms); return net.frames - was; };
      for (const d of [{}, { muted: true }, { down: 'voice' }, { cap: { bg: [{ what: 'A long job', state: 'working', mins: 9 }] } }]) { await app({ t: 'state', d }); await pass(30000); (out.rest = out.rest || []).push(await drawn(10000)); }
      let told = 0; for (let i = 0; i < 6; i++) { await app({ t: 'state', d: { cap: { ready: [{ name: 'A list', mins: 600 + i, parked: true }] } } }); told += await drawn(5000); } out.told = told;
      document.hidden = true; await app({ t: 'state', d: { speaking: true, vlev: .5 } }); out.speaking = await drawn(1000); await app({ t: 'state', d: {} }); await pass(30000); out.after = await drawn(10000);""")
    check("at rest the brain only turns calmly, at some 30 pictures a second (24 Dec 2026: standing still it looked dead beside the same page in a browser), muted, in trouble and during a long job too (its state is told to it, not asked for: tests/cases/told_not_asked.py)",
          s and all(0 < n <= 400 for n in [*s["rest"], s["after"]]), err or str(s))
    check("...also when it is told again and again that nothing has changed for it (25 Dec 2026: each time it drew all the screen can show, 143 a second, three quarters of a core)", s and 0 < s["told"] <= 1200, str(s and s.get("told")))
    check("it is always drawn while he speaks (a wrong 'hidden' flag once froze a visible one)", s and s["speaking"] > 30, err or str(s))
    check("a note that did not reach the phone is logged with its words", "not sent to his phone (${String(why).slice(0, 140)}): ${line" in src("app", "features", "presence", "notify.js"), "")
    check("an approved action that fails twice the same way is not asked for a third time", "do not ask for their yes a third time" in src("starter", "brain", "instructions.md"), "")
    ds = src("app", "features", "screen", "display.js")
    check("a page written after he has said the verdict appears at once (it is not held for an answer already being spoken)",
          "verdictAt > J.s.turnOpenAt && !narrated(show)" in ds and "he is already speaking about it" in ds and "VERDICT_WORDS = 9" in ds, "")
    for f in (("starter", "brain", "instructions.md"),):
        t = src(*f)
        check("his instructions: the verdict first, then the page, never both waited for",
              "say the verdict first, in the same message as the Write" in t and "Never say the verdict twice" in t, "")

    # ---- idle memory follows the PC ----
    import resources as R
    check("an idle model lets go sooner on a small PC (a fifth of its memory free, never under 2.5 GB)",
          round(R.idle_ram_floor({"ram_total_gb": 32}), 1) == 6.4 and round(R.idle_ram_floor({"ram_total_gb": 16}), 1) == 3.2
          and R.idle_ram_floor({"ram_total_gb": 8}) == 2.5 and R.idle_ram_floor({}) == 2.5, "")
    check("the voice and the ears both use it", "resources.idle_ram_floor(snap, IDLE_VOICE_GB)" in src("app", "features", "voice", "tts_daemon.py")
          and "resources.idle_ram_floor(snap)" in ls and '"ram_total_gb"' in src("app", "core", "engine", "run", "resources.py"), "")

    # ---- the installer ----
    ins = src("install.ps1")
    check("one script installs him: environment, packages, models, the app, a shortcut; -Check changes nothing",
          all(x in ins for x in ("RunUv sync --frozen", "kokoro-v1.0.onnx", "spk.onnx", "npm ci", "get.ps1", "notskynet_paths.py", "Check only: nothing was changed")), "")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(ROOT, "install.ps1"), "-Check"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    # (0: complete; 2: something is still to install, as on a machine that has only the code. Never a problem with the PC itself,
    # and the two answers agree with what it lists.)
    check("the installer's check runs here, changes nothing, and its exit code says whether anything is missing",
          r.returncode in (0, 2) and (r.returncode == 2) == ("  missing  " in r.stdout) and "  problem  " not in r.stdout and "Check only" in r.stdout, (r.stdout + r.stderr)[-300:])
