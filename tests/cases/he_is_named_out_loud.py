"""20 Dec 2026: the assistant's name was a question in the installer's terminal, before the person had heard a word
from him. Now the installer asks nothing about it: at their first meeting he introduces himself, asks what they want
to call him, takes the name, and answers to it from then on without a restart of the app."""
import json, os, re, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
read = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
JS = r"""
const fs = require('fs'), path = require('path'), os = require('os');
const home = process.argv[2], named = process.argv[3] === '1';
fs.mkdirSync(path.join(home, 'config'), { recursive: true });
fs.writeFileSync(path.join(home, 'config', 'profile.json'), JSON.stringify(named ? { assistant: 'Nova' } : {}));
process.env.NOTSKYNET_HOME = home;
const P = require(path.join(process.argv[1], 'app', 'core', 'engine', 'settings', 'paths.js'));
const sent = [], handlers = {};
const J = { P, s: {}, settings: {}, log() {}, on: (e, f) => { (handlers[e] = handlers[e] || []).push(f); }, emit() {}, onMessage() {}, route() {}, send() {},
  sendRequest: (t) => sent.push(t), ear: { proc: {}, ready: true, mic: 'm' }, tts: { ready: true }, sessionUp: () => true };
require(path.join(process.argv[1], 'app', 'features', 'presence', 'awaken.js'))(J);
J.awakenIntroduce();
console.log(JSON.stringify({ sent }));
process.exit(0);
"""


def first(named):
    with tempfile.TemporaryDirectory() as home:
        r = subprocess.run(["node", "-e", JS, ROOT, home, "1" if named else "0"], capture_output=True, text=True, timeout=60)
        try:
            return json.loads(r.stdout.strip().splitlines()[-1])["sent"]
        except (ValueError, IndexError, KeyError):
            return ["ERR " + r.stderr[-300:]]


def run(check):
    ins = read("install.ps1")
    check("the installer no longer asks what to call him", "What do you want to call your assistant" not in ins and ins.count("Read-Host") == 3, str(ins.count("Read-Host")))      # (what he thinks with, since 22 Dec 2026 his natural voice, and since the 24th whether he is wanted at all or only the brain)
    check("a name can still be given to it on its line, for who wants that", "[string]$Name = ''" in ins and "--name $Name" in ins, "")
    s = first(False)
    check("at the first meeting he is told he has no name of his own yet", len(s) == 1 and s[0].startswith("[First awakening") and "no name of your own yet" in s[0], str(s)[:300])
    s = first(True)
    check("one that was named already is not told so", len(s) == 1 and "no name of your own" not in s[0], str(s)[:300])
    skill = read("starter", "brain", "skills", "first-awakening", "SKILL.md")
    check("he asks what they want to call him, before anything else", "what they would like to call you" in skill and skill.find("what they would like to call you") < skill.find("what should you call them"), "")
    check("and takes the name with the tool that sets his wake word", "wakesetup.py --name" in skill and "Hey" in skill, "")
    check("someone with no wish gets the name he came with, and it is settled", "keep the name you came with" in skill, "")
    ear = read("app", "features", "ears", "ear.js")
    check("the name is heard from then on: the listener starts again when it changes", "his name was changed; the listener is started again" in ear and "E.healing = true" in ear and "P.assistant()" in ear, "")
    ws = read("app", "features", "ears", "wakesetup.py")
    check("and the tool no longer says it needs a restart", "Heard from the next start" not in ws, "")
