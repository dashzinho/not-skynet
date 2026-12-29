"""19 Dec 2026: which services can fill a part was written out in five places in two languages (engine/plugs/engines.py,
mind/helpermodel.js, voice/speech.js, engine/run/running.js, voice/tts_daemon.py), and the rules for an address (https
anywhere, plain http only on this PC or the home network, no name and password in it) once in Python and once in
JavaScript. The list is now one table both read (engine/plugs/catalogue.json); the rules cannot be shared between two
languages, so what is shared is the questions: one table of settings and hosts (tests/fixtures/model-settings.json)
asked of both, which must give the same answers."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import engines
    fx = json.load(open(os.path.join(ROOT, "tests", "fixtures", "model-settings.json"), encoding="utf-8"))
    cat = json.load(open(os.path.join(ROOT, "app", "core", "engine", "plugs", "catalogue.json"), encoding="utf-8"))

    # the Python side: hearing and voice
    bad = []
    for row in fx["settings"]:
        if row["part"] == "chat":
            continue
        try:
            got = engines.resolve(row["value"], row["part"]) if engines.remote(row["value"]) else None
            if got is None:
                raise engines.EngineError("not an engine somewhere else")
            if "error" in row or any(got.get(k) != v for k, v in row["ok"].items()):
                bad.append(f"{row['value']} -> {got}")
        except engines.EngineError as e:
            if "ok" in row:
                bad.append(f"{row['value']} refused: {e}")
    check("hearing and voice: every setting in the table means what the table says, or is refused", not bad, "; ".join(bad)[:400])
    hosts = {h: engines.local(h) for h in fx["hosts"]}
    check("...and so is every host (this PC and the home network, or not)", hosts == fx["hosts"], str({h: v for h, v in hosts.items() if v != fx["hosts"][h]}))

    # the JavaScript side: the helpers, and the same hosts
    js = r"""
const H = require('./app/core/mind/helpermodel'), C = require('./app/core/engine/plugs/catalogue'), fx = require('./tests/fixtures/model-settings.json');
const out = { bad: [], hosts: {}, kinds: { chat: C.kinds('chat'), hear: C.kinds('hear'), say: C.kinds('say') } };
for (const row of fx.settings) {
  if (row.part !== 'chat') continue;
  const got = H.remote(row.value) ? H.resolve(row.value) : { error: 'not a helper model somewhere else' };
  if (got.error ? !row.error : (row.error || Object.entries(row.ok).some(([k, v]) => got[k] !== v))) out.bad.push(row.value + ' -> ' + JSON.stringify(got));
}
for (const h of Object.keys(fx.hosts)) out.hosts[h] = H.local(h);
out.remote = [C.remote('openai:tts-1@alloy', 'say'), C.remote('kokoro', 'say'), C.remote('whisper:medium', 'hear'), C.remote('openrouter:x', 'say'), C.remote('', 'say')];
out.vendor = ['openai', 'openrouter', 'elevenlabs', 'local', 'server', 'nobody'].map((k) => C.vendor(k));
console.log(JSON.stringify(out));"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except ValueError:
        check("the JavaScript side ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("the helpers: every setting in the table means what the table says, or is refused", not o["bad"], "; ".join(o["bad"])[:400])
    check("...and every host is judged as the Python side judges it", o["hosts"] == fx["hosts"], str({h: v for h, v in o["hosts"].items() if v != fx["hosts"][h]}))
    check("a setting is a service's only when its first word is one that does that work", o["remote"] == [True, False, False, False, False], str(o["remote"]))
    # one list, read by both
    py_kinds = {d: [k for k, p in cat["providers"].items() if d in p["does"]] for d in ("chat", "hear", "say")}
    check("both sides read the same list of who does what", o["kinds"] == py_kinds and tuple(sorted(engines.REMOTE)) == tuple(sorted(set(py_kinds["hear"]) | set(py_kinds["say"]))), str(o["kinds"]))
    check("a key by the service's own name only for a service that has an address of its own and wants one",
          o["vendor"] == [True, True, True, False, False, False] and [engines.vendor(k) for k in ("openai", "openrouter", "elevenlabs", "local", "server", "nobody")] == o["vendor"], str(o["vendor"]))
    # nothing spells the list out again
    spelled = []
    for rel in ("app/features/voice/speech.js", "app/core/engine/run/running.js", "app/features/voice/tts_daemon.py", "app/features/ears/listener.py", "app/core/mind/helpermodel.js"):
        src = open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8").read()
        if "server|openai" in src or '("server", "openai"' in src or "api.openai.com" in src:
            spelled.append(rel)
    check("no other file spells the list of services out", not spelled, str(spelled))
    # every part names a setting, what it needs done, and where its key is
    parts_ok = all(p.get("setting") and p.get("does") in ("chat", "hear", "say") and p.get("key") and p.get("label") for p in cat["parts"].values())
    check("every part in the table has a setting, a kind of work, a key's name and a label", parts_ok and set(cat["parts"]) == {"hearing", "voice", "front", "lane", "pilot", "eyes", "look"}, str(list(cat["parts"])))
