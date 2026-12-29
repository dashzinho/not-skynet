"""24 Nov 2026: "every now and then the image seems to slow down as if it ran out of memory". It had: the stage asked
the app for its state 7 to 16 times a second, all day, and every question left about 3 KB behind in its browser
process (measured: 63,000 questions, +180 MB, a straight line; drawing the orb as often left nothing). Overnight,
with nobody using him, it reached 1.8 GB. The stage is now told its state over its socket, only when it changed.
Also here, from the same look at what costs him: the connector tools he uses again and again are loaded together
early (a tool loaded late sends the whole conversation again: 468k tokens in two days), a conversation that never
pauses is still refreshed once it is very long, his own self-test runs below normal priority, and the health report
says how much of his own voice the microphone still hears."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from the_screen_on_its_own import page  # noqa: E402

USUAL = r"""
const CN = require(process.argv[1]);
const now = Date.now(), day = 86400e3, st = { seen: {}, used: {}, tools: {} };
for (let i = 0; i < 5; i++) CN.count(st, 'mcp__cal__list_events', now - day);
for (let i = 0; i < 3; i++) CN.count(st, 'mcp__mail__search', now - 2 * day);
CN.count(st, 'mcp__mail__once', now);                              // used once: not a habit
for (let i = 0; i < 9; i++) CN.count(st, 'mcp__old__thing', now - 30 * day);   // a habit of last month
for (let i = 0; i < 4; i++) CN.count(st, 'mcp__gone__tool', now);  // its connector is left out of the session
CN.count(st, 'Bash', now);                                         // not a connector tool
for (let i = 0; i < 20; i++) for (let k = 0; k < 3; k++) CN.count(st, `mcp__big__t${String(i).padStart(2, '0')}`, now);
console.log(JSON.stringify({ usual: CN.usual({ ...st, tools: Object.fromEntries(Object.entries(st.tools).filter(([k]) => !k.startsWith('mcp__big'))) }, ['gone'], now),
  capped: CN.usual(st, [], now).length, bash: 'Bash' in st.tools }));
"""


def run(check):
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    dk = src("app", "features", "screen", "desktop.js")
    check("the stage is told its state over its socket, and only when it changed (at rest nothing is sent)",
          "J.sendTo('stage', { t: 'state', d })" in dk and "if (s === stageSent) return;" in dk and "d.level = d.ear === 'listening' ? r2(d.level) : 0" in dk)
    check("...a stage that connects is told at once", "if (ws.role === 'stage') stageSent = '';" in dk)
    s, err = page("""await app({ t: 'state', d: { ear: 'listening', level: .2 } }); out.told = document.body.dataset.state; await app({ t: 'state', d: { muted: true } }); await pass(120000);
      const was = [net.asked.length, sent.length]; await pass(600000); out.asked = net.asked.slice(was[0]); out.sent = sent.slice(was[1]);""")
    check("the page takes what it is told and never asks for it; all it asks for, every few seconds, is whether the brain has changed and, more rarely, what is plugged in",
          s and s["told"] == "listening" and s["asked"].count("/api/brain?have=v1") <= 150 and s["asked"].count("/api/plugs") <= 30 and set(s["asked"]) == {"/api/brain?have=v1", "/api/plugs"}, err or str(s)[:400])
    check("...and at rest it tells the app next to nothing: what it has done, and once a minute whether there is something for a glance",
          s and len(s["sent"]) <= 20 and {m["t"] for m in s["sent"]} == {"home", "stagevitals"}, err or str(s)[-400:])
    check("what every window is sent (the microphone's level, the voice's state: eleven messages a second at rest) is not sent to the stage",
          "c.role !== 'stage') c.send(j" in src("app", "core", "engine", "run", "server.js"))
    vitals = [m for m in s["sent"] if m["t"] == "stagevitals"] if s else []
    check("the screen's page says once a minute how it is (whether it draws, its memory, how much is on it), for the log and the review",
          len(vitals) == 10 and all(m["rest"] is True and {"mins", "heap", "nodes"} <= set(m) for m in vitals) and "J.onMessage('stagevitals'" in dk, str(vitals[:2]))
    r = subprocess.run(["node", "-e", USUAL, os.path.join(ROOT, "app", "features", "models", "claude-code", "connectors.js")], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {"error": (r.stderr or r.stdout)[-300:]}
    check("the connector tools he uses again and again: three times or more, within two weeks, from connectors in the session, most used first",
          o.get("usual") == ["mcp__cal__list_events", "mcp__mail__search"] and o.get("bash") is False, str(o))
    check("...never a long list (each one rides along from then on)", o.get("capped") == 14, str(o))
    ix = src("app", "features", "models", "claude-code", "index.js")
    check("the session is told to load them together, in its first tool load", "TOOLS YOU USUALLY NEED" in ix and "promptAddendum: () => usualTools() +" in ix and "if (ev.k === 'tool') used(ev.name)" in ix and "if (talk) CN.count(conn, tool)" in ix)
    mem = src("app", "core", "memory", "record", "index.js")
    check("a conversation that never pauses for minutes is still refreshed once it is very long (not while a question waits for his yes)",
          "hugeGrowth: 80000, hugeIdleSec: 75" in mem and "(big || huge || cooling)" in mem and "!(J.pendingAsk && J.pendingAsk())" in mem)
    check("his own self-test runs below normal priority: it never makes the screen stutter",
          "0x00004000 | 0x08000000" in src("app", "core", "evolve", "change.py") and "creationflags=low" in src("app", "core", "evolve", "change.py"))

    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    rep = src("app", "core", "evolve", "selfreport.py")
    check("the health report says how much quieter his own voice reaches the microphone, and counts the stretches where it barely was",
          'rates["echo quieter dB"]' in rep and "under 8 dB" in rep and '"echo cancellation stopped"' in rep)
