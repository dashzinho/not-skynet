"""14 Dec 2026: on the live benchmark a look-up on the PC took 2.5 to 3.1 s (a step of the model to ask for the tool,
its hooks, PowerShell, a second step to answer), three times the 0.9 s of an answer that needs no tool. "How much disk
space is left" is asked often and Node knows the answer in a fraction of a millisecond: when a request asks about the
space on the disks, in any of his five languages, what the app measures at that moment goes with it as a note, and
the mind answers in one step. Nothing is started for it. A request that does not ask gets no note. The battery is not
in it: Node cannot read it without starting a program."""
import json, os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""const cp = require('child_process'); let spawned = 0;
for (const k of ['spawn', 'spawnSync', 'exec', 'execSync', 'execFile', 'execFileSync']) { const was = cp[k]; cp[k] = function () { spawned++; return was.apply(this, arguments); }; }
const F = require('./app/core/mind/facts');
const GB = 2 ** 30, calls = [];
const statfs = (p) => { calls.push(p); if (/^C/i.test(p)) return { bsize: 4096, blocks: 931 * GB / 4096, bavail: 212 * GB / 4096, bfree: 300 * GB / 4096 }; if (/^D/i.test(p)) return { bsize: 512, blocks: 8.4 * GB / 512, bavail: 0.52 * GB / 512, bfree: 0 }; throw new Error('no such drive'); };
const mk = (deps) => { const h = {}; const J = { settings: {}, log: () => {}, L: {}, on: (e, f) => { (h[e] = h[e] || []).push(f); } }; F(J, deps); return (text, quiet) => { const req = { text, prefix: [], wait: [], quiet: !!quiet }; (h['request:compose'] || []).forEach((f) => f(req)); return req; }; };
const ask = mk({ statfs, drives: ['C', 'D', 'E'] });
const out = {};
out.en = ask('how much disk space do I have left?').prefix;
out.fr = ask("Combien d'espace disque il me reste ?").prefix;
out.pt = ask('Quanto espaço livre tenho no disco?').prefix;
out.es = ask('¿Cuánto espacio libre queda en el disco?').prefix;
out.it = ask('Quanto spazio libero ho sul disco?').prefix;
out.more = ['is my hard drive full', 'how much storage is left', 'free space on the c drive', 'le disque dur est plein ?', 'o disco está cheio?'].map((t) => ask(t).prefix.length);
out.none = ['how are you today', 'what a day', 'play some music', 'give me some space please', 'drive me home', 'open the downloads folder', 'what time is it', 'is the battery charging', 'tell me about hard disk drives'].map((t) => ask(t).prefix.length);
out.quiet = ask('how much disk space is left', true).prefix.length;
out.wait = ask('how much disk space is left').wait.length;
const t0 = process.hrtime.bigint(); for (let i = 0; i < 200; i++) ask('how much disk space is left'); out.ms = Number(process.hrtime.bigint() - t0) / 1e6 / 200;
out.broken = mk({ statfs: () => { throw new Error('x'); }, drives: ['C'] })('how much disk space is left').prefix;
out.old = mk({ statfs: null, drives: ['C'] })('how much disk space is left').prefix;
// the real thing, on this machine: the system drive, at once
const real = mk({ drives: [(process.env.SystemDrive || 'C:')[0]] }); const t1 = process.hrtime.bigint(); out.real = real('how much disk space is left').prefix; out.realMs = Number(process.hrtime.bigint() - t1) / 1e6;
out.spawned = spawned; out.src = require('fs').readFileSync('./app/core/mind/facts.js', 'utf8').includes('child_process');
out.main = require('fs').readFileSync('./app/core/engine/run/main.js', 'utf8').includes("'../../mind/facts',");
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-facts-")
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the facts at hand ran", False, (r.stderr or r.stdout)[-400:])
        return
    n = (o["en"] or [""])[0]
    check("a request about disk space carries what the app measured", len(o["en"]) == 1 and n.startswith("[PC now: C: 212 GB free of 931 GB; D: 0.5 GB free of 8.4 GB") and n.endswith("]"), n)
    check("...the space he can use, a drive that is not there left out", "E:" not in n and "300" not in n, n)
    check("...said to be the app's own measure of this moment, to answer from with no tool", "measured by the app" in n and "no tool" in n, n)
    check("asked in French and in Portuguese", len(o["fr"]) == 1 and len(o["pt"]) == 1 and o["fr"][0] == n and o["pt"][0] == n, f'{o["fr"]} {o["pt"]}')
    check("asked in Spanish and in Italian", len(o["es"]) == 1 and len(o["it"]) == 1, f'{o["es"]} {o["it"]}')
    check("asked in other words", o["more"] == [1] * 5, str(o["more"]))
    check("small talk and other requests get no note (the battery neither: it cannot be read without starting a program)", o["none"] == [0] * 9, str(o["none"]))
    check("a routine's own request gets none", o["quiet"] == 0, "")
    check("the request does not wait for it, and it takes well under 20 ms", o["wait"] == 0 and o["ms"] < 5 and o["realMs"] < 20, f'{o["ms"]} ms, real {o["realMs"]} ms')
    check("a disk that cannot be read, or a Node that cannot read disks: no note, no error", o["broken"] == [] and o["old"] == [], f'{o["broken"]} {o["old"]}')
    check("on this PC: the system drive, in numbers", len(o["real"]) == 1 and re.match(r"^\[PC now: [A-Z]: [\d.]+ GB free of [\d.]+ GB", o["real"][0]) is not None, str(o["real"]))
    check("nothing is started for it, ever", o["spawned"] == 0 and o["src"] is False, str(o["spawned"]))
    check("the app loads it", o["main"] is True, "")
