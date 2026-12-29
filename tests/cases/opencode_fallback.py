"""20 Nov 2026: "the opencode part doesn't work very well". With no model set OpenCode used a paid default ("requires
more credits"); the free tier has one shared usage cap, so once it ran out every request failed and he said "I can't
reach Claude"; a full stop inside a word (Zalando.fr, notes.txt) dropped the start of the sentence; a reply written as
several paragraphs lost its closing question; and the Claude skills were unknown to him. Now a free model is the
default, a request that runs out of free usage moves on to the next free model by itself, every word survives the
sentence split, prose paragraphs are spoken together, and the skills are listed in his OpenCode instructions."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const fs = require('fs'), os = require('os'), path = require('path');
const OC = require('./app/features/models/opencode/server'), L = require('./app/core/engine/run/local');
const r = {};
r.split = L.sentences('Done. I checked Zalando.fr in your size. Want more?');
r.short = L.shorten('Done. Created notes.txt with PONG.', 'open it', 1400);
r.join = OC.joinProse('Start with knives.\n\nPick one cuisine.\n\nWhat do you like?');
r.keep = OC.joinProse('Here it is.\n\n- one\n- two');
// fallback: the chosen model is out of free usage -> no error spoken, the session moves on and the request is sent again
const seen = [], calls = [];
const b = new OC.OpenCodeSession({ assistant: process.cwd(), log: () => {}, onEvent: (ev) => seen.push(ev), model: () => '' });
b.sid = 's1'; b.model = b.chosen();
b.server.request = (m, p, body) => { calls.push(m + ' ' + p + (body && body.model ? ' ' + body.model.providerID + '/' + body.model.id : '')); return Promise.resolve({}); };
(async () => {
  await b.send('hello');
  const S = 's1', ev = (type, data) => b.mapper.feed({ type, data: { sessionID: S, ...data } }, S);
  ev('session.inbox.enqueued', { inboxID: 'm1' });
  ev('session.step.ended', { finish: 'error' });
  ev('session.execution.failed', { error: { message: 'Free usage limit reached. Connect a provider' } });
  await new Promise((res) => setTimeout(res, 50));
  r.calls = calls; r.spoken = seen.filter((e) => e.k === 'text').map((e) => e.text); r.ends = seen.filter((e) => e.k === 'end').length;
  r.default = b.chosen();
  const f = path.join(os.tmpdir(), 'assistant-oc-fallback-config.json');
  const s = new OC.OpenCodeServer({ assistant: process.cwd(), cwd: process.cwd(), log: () => {}, system: () => 'x', model: () => '', noProxy: true, configPath: f });
  await s.configFile();
  const cfg = JSON.parse(fs.readFileSync(f, 'utf8'));
  r.cfgModel = cfg.model;
  r.search = cfg.agents.assistant.permissions.filter((x) => x.action === 'websearch').map((x) => x.effect);
  // a model on this PC that fails: said, and no online model is asked (23 Dec 2026)
  const own = [], said = [];
  const c = new OC.OpenCodeSession({ assistant: process.cwd(), log: () => {}, onEvent: (e) => said.push(e), model: () => 'ollama/some-model' });
  c.sid = 's2'; c.model = c.chosen();
  c.server.request = (m, p, body) => { own.push(p + (body && body.model ? ' ' + body.model.providerID : '')); return Promise.resolve({}); };
  await c.send('hello');
  c.mapper.feed({ type: 'session.inbox.enqueued', data: { sessionID: 's2', inboxID: 'm2' } }, 's2');
  c.mapper.feed({ type: 'session.execution.failed', data: { sessionID: 's2', error: { message: 'Unable to connect' } } }, 's2');
  await new Promise((res) => setTimeout(res, 50));
  r.own = own; r.said = said.filter((e) => e.k === 'text').map((e) => e.text);
  // it leaves the graphics card with the session, and OpenCode is told from the start where it is and what it takes in
  const http = require('http'), E = require('events'), real = http.request, sent = [];
  http.request = (url, o, cb) => { const q = new E(); q.destroy = () => {};
    q.end = (b) => { sent.push([String(url), JSON.parse(b)]); const a = new E(); a.statusCode = 200; a.setEncoding = () => {}; cb(a); a.emit('data', JSON.stringify({ parameters: 'top_k 64\nnum_ctx    65536' })); a.emit('end'); };
    return q; };
  c.stop(); b.stop();
  r.unloaded = sent.splice(0);
  const s2 = new OC.OpenCodeServer({ assistant: process.cwd(), cwd: process.cwd(), log: () => {}, system: () => 'x', model: () => 'ollama/some-model', noProxy: true, configPath: f });
  await s2.configFile();
  http.request = real;
  r.local = JSON.parse(fs.readFileSync(f, 'utf8')).providers.ollama;
  console.log(JSON.stringify(r));
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
    try:
        o = json.loads(r.stdout)
    except Exception:
        check("ran", False, (r.stderr or r.stdout)[-300:])
        return
    check("a full stop inside a word keeps the whole sentence", o["split"] == ["Done.", "I checked Zalando.fr in your size.", "Want more?"], str(o["split"]))
    check("shortening keeps file names whole", o["short"] == "Done. Created notes.txt with PONG.", o["short"])
    check("prose paragraphs are spoken together, closing question included", o["join"] == "Start with knives. Pick one cuisine. What do you like?", o["join"])
    check("a list stays out of the spoken part", o["keep"].startswith("Here it is.\n\n- one"), o["keep"])
    check("no model set means a free model, not OpenCode's paid default", o["default"].startswith("opencode/") and o["default"].endswith("-free") and o["cfgModel"] == o["default"], o["default"])
    switched = [c for c in o["calls"] if c.startswith("POST /session/s1/model")]
    prompts = [c for c in o["calls"] if c.startswith("POST /session/s1/prompt")]
    check("out of free usage: the session moves to the next free model", len(switched) == 1 and o["default"] not in switched[0], str(o["calls"]))
    check("and the same request is sent again", len(prompts) == 2, str(o["calls"]))
    check("nothing about the error is spoken while another model can answer", not o["spoken"] and o["ends"] == 0, str(o["spoken"]))
    srv = __import__("source").app_source()
    check("errors are said by the harness that failed, not always Claude", "J.harness.errorLine(ev.text)" in srv and "I can't reach the OpenCode model right now" in srv, "")
    check("his skills are listed for OpenCode", "function skillIndex(J)" in srv and "skillIndex(J) + ADDENDUM" in srv, "")
    check("a model on this PC that fails is said, and nothing is sent online", o["own"] == ["/session/s2/prompt"] and len(o["said"]) == 1, f"{o['own']} {o['said']}")
    check("it is unloaded with its session; an online one has nothing to unload", len(o["unloaded"]) == 1 and o["unloaded"][0][0].startswith("http://127.0.0.1:11434/")
          and o["unloaded"][0][1] == {"model": "some-model", "keep_alive": 0}, str(o["unloaded"]))
    check("OpenCode's own web search, which never answers, is off", o["search"] == ["deny"], str(o["search"]))
    lo = o["local"]
    check("a request right after the start knows how Ollama is spoken to", bool(lo.get("package")) and lo["settings"]["baseURL"] == "http://127.0.0.1:11434/v1", str(lo))
    check("OpenCode knows what the local model takes in", lo["models"]["some-model"]["limit"]["context"] == 65536, str(lo))
