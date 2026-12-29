"""14 Dec 2026: the mind's prompt said "CONNECTORS LEFT OUT" and named 36, among them ten that were bare ids
(0f3e9a1c-22b4-...) and ten called ccd_something: servers Assistant never had. The folder of session logs is the one of
the person's home, which the Claude desktop app writes its own sessions into; that app names the account's connectors
by id and brings servers of its own (ccd_*), and every log there was read as if Assistant had started it. Measured the
same day on 253 logs: a log says who started it ("entrypoint": cli and sdk-cli are how Assistant starts a session,
claude-desktop is the app); the ids and ccd_* were only ever in the app's."""
import json, os, subprocess, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UUID = "0f3e9a1c-22b4-4c5d-8e6f-a1b2c3d4e5f6"

JS = r"""const fs = require('fs'), path = require('path');
const CN = require('./app/features/models/claude-code/connectors');
const dir = process.argv[1], now = Date.now(), out = {};
const st = { seen: {}, used: {}, tools: {} }; CN.scan(dir, st, { limit: 80, uses: true, tools: true });
out.seen = Object.keys(st.seen).sort(); out.used = Object.keys(st.used).sort(); out.tools = Object.keys(st.tools).sort();
for (const k of Object.keys(st.seen)) st.seen[k] = 0;
const p = CN.plan(st, {}, now); out.off = p.off; out.on = p.on;
out.addendum = p.off.map(CN.label).join(', ');
// the look at every start takes the newest logs: the app's newer ones do not use up its turns
const few = { seen: {}, used: {} }; CN.scan(dir, few, { limit: 2 }); out.few = Object.keys(few.seen).sort();
// what an earlier version already wrote down
const f = path.join(dir, 'connectors.json');
fs.writeFileSync(f, JSON.stringify({ seen: { [process.argv[2]]: 0, ccd_session: 0, claude_ai_Gmail: 0 }, used: { [process.argv[2]]: 5, claude_ai_Gmail: 7 },
  tools: { ['mcp__' + process.argv[2] + '__read']: [4, 5], mcp__ccd_session__mark_chapter: [9, 5], mcp__claude_ai_Gmail__search_threads: [3, 7] } }));
const old = CN.load(f); out.loaded = [Object.keys(old.seen), Object.keys(old.used), Object.keys(old.tools)];
out.own = [CN.own('claude_ai_Gmail'), CN.own('claude-in-chrome'), CN.own('gmail'), CN.own(process.argv[2]), CN.own(process.argv[2].toUpperCase()), CN.own('ccd_view'), CN.own('accd_x'), CN.own('abc-' + process.argv[2])];
console.log(JSON.stringify(out));"""


def run(check):
    proj = tempfile.mkdtemp(prefix="assistant-conn-")
    line = lambda o: json.dumps(o, separators=(",", ":")) + "\n"
    listing = lambda names, ep: line({"type": "attachment", "attachment": {"type": "deferred_tools_delta", "addedNames": names}, **({"entrypoint": ep} if ep else {})})
    use = lambda name, ep: line({"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": {}}]}, **({"entrypoint": ep} if ep else {})})

    def log(name, age, *lines):
        p = os.path.join(proj, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write("".join(lines))
        t = time.time() - 3600 - age
        os.utime(p, (t, t))

    # the desktop app's sessions, the newest in the folder: the account's connectors by id, its own servers, and one
    # connector (Notion) that only the app has switched on
    for i in range(6):
        log(f"desktop{i}.jsonl", i,
            listing([f"mcp__{UUID}__read", "mcp__ccd_session__mark_chapter", "mcp__ccd_view__show_pane", "mcp__claude_ai_Notion__search", "mcp__claude-in-chrome__navigate"], "claude-desktop"),
            use("mcp__claude_ai_Canva__create", "claude-desktop"), use(f"mcp__{UUID}__read", "claude-desktop"))
    # Assistant's own: the terminal session and the streamed one
    log("assistant.jsonl", 100, listing(["mcp__claude_ai_Gmail__search_threads", "mcp__claude_ai_Canva__create", "mcp__claude-in-chrome__navigate", "WebSearch"], "cli"),
        use("mcp__claude_ai_Gmail__search_threads", "cli"))
    log("stream.jsonl", 200, listing(["mcp__claude_ai_Google_Drive__search"], "sdk-cli"))
    # a log that does not say who started it (an older Claude Code): read, but an id or a ccd_ name is still no connector
    log("old.jsonl", 300, listing([f"mcp__{UUID}__update", "mcp__ccd_directory__request_directory", "mcp__gmail__send"], None),
        use("mcp__ccd_directory__request_directory", None))

    r = subprocess.run(["node", "-e", JS, proj, UUID], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the connectors scan ran", False, (r.stderr or r.stdout)[-300:])
        return
    mine = ["claude-in-chrome", "claude_ai_Canva", "claude_ai_Gmail", "claude_ai_Google_Drive", "gmail"]
    check("only connectors a Assistant session can have are counted: no bare id, no ccd_ server of the desktop app", o["seen"] == mine, str(o["seen"]))
    check("...and none that only the desktop app's sessions list", "claude_ai_Notion" not in o["seen"], str(o["seen"]))
    check("a connector used in the desktop app is not one Assistant used", o["used"] == ["claude_ai_Gmail"] and o["tools"] == ["mcp__claude_ai_Gmail__search_threads"], str(o["used"]) + str(o["tools"]))
    check("the plan holds only those: what is left out", o["off"] == ["claude_ai_Canva", "claude_ai_Google_Drive", "gmail"] and sorted(o["on"]) == ["claude-in-chrome", "claude_ai_Gmail"], str(o["off"]) + str(o["on"]))
    check("...and so does what the mind is told was left out", o["addendum"] == "Canva, Google Drive, gmail" and UUID[:8] not in o["addendum"] and "ccd" not in o["addendum"], o["addendum"])
    check("the look at each start still finds his newest session behind the desktop app's newer ones", o["few"] == ["claude-in-chrome", "claude_ai_Canva", "claude_ai_Gmail", "claude_ai_Google_Drive"], str(o["few"]))
    check("names already written down by an earlier version are dropped when the file is read",
          o["loaded"] == [["claude_ai_Gmail"], ["claude_ai_Gmail"], ["mcp__claude_ai_Gmail__search_threads"]], str(o["loaded"]))
    check("the rule is narrow: an id alone or a name starting with ccd_, nothing that merely looks like one",
          o["own"] == [True, True, True, False, False, False, True, True], str(o["own"]))
    src = open(os.path.join(ROOT, "app", "features", "models", "claude-code", "index.js"), encoding="utf-8").read()
    check("the session is started as Assistant's own, never as the desktop app's (what the scan tells them apart by)", "CLAUDE_CODE_(?:CHILD_SESSION|ENTRYPOINT|" in src, "")
