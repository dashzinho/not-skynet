"""18 Dec 2026: the wake word follows the name the person gave the assistant. It was one ready-made model for one
name, fetched for everybody. Now ears/wakeengine.py chooses what listens: a ready-made model when there is one for
the name, else a keyword engine that takes any typed name (measured before it was built: it caught 86 to 100 in 100
of eleven names said clearly in 28 voices and fired on no clip without the word, but on one person's own microphone
it caught far fewer than the ready-made model, so a ready-made model wins whenever there is one). ears/wakesetup.py
sets the name and fetches only what that name needs, and the installer asks for the name.

Here: which engine each name gets, what happens when the keyword engine is not installed, the setup tool on an
instance of its own, and the archive it unpacks."""
import io, json, os, subprocess, sys, tarfile, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PY = r"""import json, os, sys, tarfile, io
sys.path.insert(0, os.path.join(sys.argv[1], 'app', 'features', 'ears')); sys.path.insert(0, os.path.join(sys.argv[1], 'app', 'core', 'engine', 'settings'))
import wakeengine as W, wakesetup as S
tmp = sys.argv[2]
empty = os.path.join(tmp, 'nomodels'); os.makedirs(empty, exist_ok=True)
out = {}
out['ready'] = [W.choose(n, {}, empty)[:2] for n in ('Rhasspy', 'hey mycroft', 'Alexa', 'Mycroft')]
out['named'] = list(W.choose('Nova', {'wakeModel': 'hey_marvin_v0.1'}, empty))[:2]
out['none'] = list(W.choose('Nova', {}, empty))
out['forced_ready'] = list(W.choose('Nova', {'wakeEngine': 'ready'}, empty))[:2]
f = os.path.join(tmp, 'own.onnx'); open(f, 'wb').write(b'x')
out['file'] = list(W.choose('Nova', {'wakeModel': f}, empty))[:2] == ['ready', f]
out['gone_file'] = list(W.choose('Mycroft', {'wakeModel': os.path.join(tmp, 'no.onnx')}, empty))[:2]
out['phrases'] = [W.phrases('Nova'), W.phrases('  mary-ann 2 '), W.phrases('')]
out['said'] = W.said(name='Nova')
out['valid'] = [S.valid(n) for n in ('Nova', 'Mary Ann', 'J', '', 'x' * 40, 'rm -rf; x', '<b>N</b>', 'a_b')]
# the archive: only the model's own five files come out, whatever else it holds
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode='w:bz2') as t:
    def add(name, data=b'data'):
        i = tarfile.TarInfo(name); i.size = len(data); t.addfile(i, io.BytesIO(data))
    for k in W.KWS_FILES: add(W.KWS_DIR + '/' + k)
    add(W.KWS_DIR + '/README.md'); add('../outside.txt'); add(W.KWS_DIR + '/../../tokens.txt'); add('other/' + W.KWS_FILES[0])
arc = os.path.join(tmp, 'a.tar.bz2'); open(arc, 'wb').write(buf.getvalue())
W.KWS_URL = 'file:///' + arc.replace('\\', '/')
md = os.path.join(tmp, 'models', 'model'); os.makedirs(md)
S.fetch_keyword_model(md, say=lambda *_: None)
found = []
for d, _, fs in os.walk(os.path.join(tmp, 'models')):
    found += [os.path.relpath(os.path.join(d, x), md).replace('\\', '/') for x in fs]
out['unpacked'] = sorted(found); out['want'] = sorted(W.KWS_DIR + '/' + k for k in W.KWS_FILES)
out['outside'] = os.path.exists(os.path.join(tmp, 'outside.txt')) or os.path.exists(os.path.join(tmp, 'models', 'outside.txt'))
out['needs'] = [S.needs('Mycroft', empty) in ([], ['ready model']), 'keyword model' in S.needs('Nova', empty), 'keyword model' not in S.needs('Nova', md)]
print(json.dumps(out))
"""


def run(check):
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([sys.executable, "-c", PY, ROOT, tmp], capture_output=True, text=True, timeout=120)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the wake engine and its setup load", False, (r.stderr or r.stdout)[-300:])
            return
        check("a name with a ready-made wake word gets that model", o["ready"] == [["ready", "hey_rhasspy_v0.1"], ["ready", "hey_mycroft_v0.1"], ["ready", "alexa_v0.1"], ["ready", "hey_mycroft_v0.1"]], str(o["ready"]))
        check("another name without the keyword engine installed: the ready-made word listens, and it says why", o["none"][:2] == ["ready", "hey_mycroft_v0.1"] and "not installed" in o["none"][2], str(o["none"]))
        check("the settings can name the engine, or a wake word model of the person's own; a file that is gone is not used", o["forced_ready"] == ["ready", "hey_mycroft_v0.1"] and o["file"] and o["gone_file"] == ["ready", "hey_mycroft_v0.1"], str(o))
        check("...or a model the wake word package publishes, by its name (19 Dec 2026)", o["named"] == ["ready", "hey_marvin_v0.1"], str(o["named"]))
        check("what is listened for is the name with and without 'hey'", o["phrases"] == [["HEY NOVA", "NOVA"], ["HEY MARY ANN TWO", "MARY ANN TWO"], []] and o["said"] == "Hey Nova", str(o["phrases"]))
        check("a name is a word or two and nothing else", o["valid"] == [True, True, False, False, False, False, False, False], str(o["valid"]))
        check("only the model's own files leave the archive, into its own folder", o["unpacked"] == o["want"] and not o["outside"], str(o["unpacked"]))
        check("the setup knows what a name still lacks", all(o["needs"]), str(o["needs"]))

        # the setup tool on an instance of its own: the name is written beside what was there, a bad one is refused
        home = os.path.join(tmp, "home"); os.makedirs(os.path.join(home, "config"))
        prof = os.path.join(home, "config", "profile.json")
        json.dump({"name": "Sam", "city": "Oslo"}, open(prof, "w", encoding="utf-8"))
        env = dict(os.environ, NOTSKYNET_HOME=home, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        tool = os.path.join(ROOT, "app", "features", "ears", "wakesetup.py")
        a = subprocess.run([sys.executable, tool, "--check", "--name", "Nova"], capture_output=True, text=True, env=env, timeout=60)
        kept = json.load(open(prof, encoding="utf-8"))
        check("asking what a name would need changes nothing", "assistant" not in kept and "Nova" in a.stdout and a.returncode in (0, 2), a.stdout[-200:] + a.stderr[-200:])
        b = subprocess.run([sys.executable, tool, "--name", "<script>"], capture_output=True, text=True, env=env, timeout=60)
        check("a name that is not a name is refused and nothing is written", b.returncode == 1 and "assistant" not in json.load(open(prof, encoding="utf-8")), b.stdout[-200:])
        c = subprocess.run([sys.executable, tool, "--name", "Alexa", "--check"], capture_output=True, text=True, env=env, timeout=60)
        check("a ready-made name is told as ready-made", "ready-made" in c.stdout, c.stdout[-200:])
        sys.path.insert(0, os.path.join(ROOT, "app", "features", "ears")); sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
        code = "import sys, os; sys.path.insert(0, sys.argv[1]); import notskynet_paths; import wakesetup as S; S.set_name('Nova'); import notskynet_paths as P; print(P.assistant())"
        d = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "app", "features", "ears")], capture_output=True, text=True, env=env, timeout=60)
        kept = json.load(open(prof, encoding="utf-8"))
        check("the name is written beside what the profile already held", kept == {"name": "Sam", "city": "Oslo", "assistant": "Nova"} and d.stdout.strip() == "Nova", str(kept) + d.stderr[-200:])

    src = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    check("the listener asks the engine, not one model by name", "wakeengine.make(" in src and "wake.score(chunk)" in src and 'wakeword_models=["hey_' not in src and "Model(wakeword_models" not in src)
    ins = open(os.path.join(ROOT, "install.ps1"), encoding="utf-8").read()
    check("the installer asks what to call the assistant and hands it to the setup", "wakesetup.py" in ins and "$Name" in ins and "Read-Host" in ins)
    check("the installer never asks when it runs unattended", "[Console]::IsInputRedirected" in ins or "UserInteractive" in ins)
