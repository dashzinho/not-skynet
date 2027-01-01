"""1 Jan 2027: a rename is followed by what listens. The new name used to be written first and fetched for after: the
listener started again in the middle of the download, found nothing for it, and listened for the product's own word until
the next start of the app. And a wake word model named in the settings for the OLD name went on deciding, so the renamed
assistant was woken by its old name only. Now what the new name needs comes first, and is tried, and the name is taken after
that; what belonged to the old name is put by with it. The real wakesetup.py on an instance of its own: nothing is
fetched from the web, the engines are stand-ins."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PY = r"""import contextlib, io, json, os, sys
root, tmp = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(root, 'app', 'features', 'ears')); sys.path.insert(0, os.path.join(root, 'app', 'core', 'engine', 'settings'))
import notskynet_paths as P, wakeengine as W, wakesetup as S, wakename as N
assert os.path.normcase(P.data('profile.json')).startswith(os.path.normcase(os.path.realpath(tmp))) or os.path.normcase(P.data('profile.json')).startswith(os.path.normcase(tmp)), P.data('profile.json')
P.MODEL = os.path.join(tmp, 'model'); os.makedirs(P.MODEL)
W.keyword_ready = lambda d: all(os.path.exists(os.path.join(d, W.KWS_DIR, f)) for f in W.KWS_FILES)
seen, web, broken = [], [False], [False]
def fetched(d, say=print):
    seen.append(P.assistant())
    if not web[0]: raise OSError('no way out')
    os.makedirs(os.path.join(d, W.KWS_DIR), exist_ok=True)
    for f in W.KWS_FILES: open(os.path.join(d, W.KWS_DIR, f), 'w').close()
S.fetch_keyword_model = fetched
def started(*a):
    if broken[0]: raise RuntimeError('it does not start')
W.Keyword = W.Ready = started
def model(name):
    f = os.path.join(tmp, name); open(f, 'w').close(); return f
def put(d): P.write_kept(P.SETTINGS, d)
def rename(name):
    b = io.StringIO(); b.reconfigure = lambda **k: None
    with contextlib.redirect_stdout(b): rc = S.main(['--name', name])
    return {'rc': rc, 'said': b.getvalue(), 'name': P.assistant(), 'settings': P.settings(), 'listens': list(W.choose(P.assistant(), P.settings(), P.MODEL))}
out, old, trained = {}, model('hey_nova.onnx'), model('hey_clio_v2.onnx')
P.write_kept(P.data('profile.json'), {'name': 'Sam', 'assistant': 'Nova'})
first = {'wakeModel': old, 'wakeHeard': ['Nover'], 'wakeEngine': 'ready', 'volume': 7}
put(first)
out['offline'] = rename('Clio')
web[0] = broken[0] = True
out['broken'] = rename('Clio')
broken[0] = False
out['done'] = rename('Clio')
out['seen'] = seen
put({**P.settings(), 'wakeModel': trained})
out['trained'] = list(W.choose(P.assistant(), P.settings(), P.MODEL))
out['back'] = rename('Nova')
out['again'] = rename('Clio')
put({'wakeModel': trained}); P.write_kept(P.data('profile.json'), {'assistant': 'Nova'})
out['beforehand'] = rename('Clio')
put({}); out['same'] = rename('clio'); out['two'] = rename('Mary  Ann'); out['common'] = rename('Friday'); out['accent'] = rename('Zoë')
def begin(name, d): P.write_kept(P.data('profile.json'), {'assistant': name}); put(d)
both = model('hey_mary_ann.onnx')
begin('Mary Ann', {'wakeModel': both}); out['shorter'] = rename('Mary')
begin('Mary', {'wakeModel': both}); out['longer'] = rename('Mary Ann')
begin('Nova', {'wakeHeard': ['Nover']}); os.chmod(P.data('profile.json'), 0o444); out['locked'] = rename('Clio'); os.chmod(P.data('profile.json'), 0o644)
get = S.fetch
def slow(*a): S.fetch = get; rename('Robin'); put({**P.settings(), 'wakeHeard': ['Robyn']})
S.fetch = slow; out['overtaken'] = rename('Clio')
begin('Zoë', {})
out['letters'] = rename('\u042e\u043b\u044f')
out['phrases'] = [W.phrases(n) for n in ('Zoë', 'Søren', 'Łucja', 'Mary-Ann', 'An\u044f', 'K9')]
out['hears'] = [N.addressed(t, 'Zoë', ())[0] for t in ('Zoe, stop', 'Hey Zoë, stop', 'Zola, stop')]
print('RESULT' + json.dumps(out))
"""
# the app runs on with the settings it read at its start, and saves them after the rename
APP = r"""const fs = require('fs'), path = require('path'), P = require(path.join(process.argv[1], 'app/core/engine/settings/paths.js'));
const S = require(path.join(process.argv[1], 'app/core/engine/settings/settings.js')), make = S.create || S;
fs.mkdirSync(path.dirname(P.SETTINGS), { recursive: true }); fs.writeFileSync(P.SETTINGS, JSON.stringify({ wakeModel: 'hey_nova.onnx', volume: 1 }));
const s = make(); const f = JSON.parse(fs.readFileSync(P.SETTINGS, 'utf8')); delete f.wakeModel; f.wakeWas = { nova: { wakeModel: 'hey_nova.onnx' } }; fs.writeFileSync(P.SETTINGS, JSON.stringify(f));
s.settings.volume = 0.5; s.save(); const now = JSON.parse(fs.readFileSync(P.SETTINGS, 'utf8'));
fs.writeFileSync(P.data('profile.json'), JSON.stringify({ assistant: 'Zoë' }));
const I = require(path.join(process.argv[1], 'app/core/mind/intents.js'));
console.log('RESULT' + JSON.stringify({ now, known: ['Zoe, wait', 'Yes, Zoë.', 'Zola, wait'].map((t) => P.asKnown(t)), sleep: I.localIntent('Zoe, go to sleep') })); process.exit(0);
"""


def run(check):
    def result(cmd, home):
        env = {k: v for k, v in os.environ.items() if k not in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG")}
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90, cwd=ROOT, env={**env, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"})
        line = next((x for x in r.stdout.splitlines() if x.startswith("RESULT")), "")
        return json.loads(line[6:]) if line else {"error": (r.stderr or r.stdout)[-700:]}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        os.makedirs(os.path.join(tmp, "home", "config"))
        o = result([sys.executable, "-c", PY, ROOT, tmp], os.path.join(tmp, "home"))
    if "error" in o:
        check("the setup of a new name runs", False, o["error"])
        return
    a = o["offline"]
    check("what the new name needs cannot be fetched: the old name stays, and so does what listens for it", a["rc"] == 3 and a["name"] == "Nova" and a["settings"]["wakeModel"].endswith("hey_nova.onnx") and "wakeWas" not in a["settings"]
          and a["listens"][1].endswith("hey_nova.onnx"), str(a))
    check("...and it says so plainly", "not renamed" in a["said"] and "Still called Nova" in a["said"] and "again" in a["said"], a["said"])
    check("...the same when it is there and does not start", o["broken"]["rc"] == 3 and o["broken"]["name"] == "Nova", str(o["broken"]))
    check("while it is fetched the old name is still the name", o["seen"] and set(o["seen"]) == {"Nova"}, str(o["seen"]))
    b = o["done"]
    check("then the new name is taken and listened for, whatever model the settings named for the old one", b["rc"] == 0 and b["name"] == "Clio" and b["listens"][:2] == ["keyword", "Clio"] and "put by" in b["said"], str(b))
    check("what was only for the old name is put by with it, the rest stays", b["settings"] == {"volume": 7, "wakeWas": {"nova": {k: b["settings"].get("wakeWas", {}).get("nova", {}).get(k) for k in ("wakeModel", "wakeEngine", "wakeHeard")}}}
          and b["settings"]["wakeWas"]["nova"]["wakeHeard"] == ["Nover"], str(b["settings"]))
    check("a model they train for the new name afterwards is used", o["trained"][0] == "ready" and o["trained"][1].endswith("hey_clio_v2.onnx"), str(o["trained"]))
    check("the old name given back has its own again, and the other way round", o["back"]["listens"][1].endswith("hey_nova.onnx") and o["back"]["settings"]["wakeHeard"] == ["Nover"] and o["again"]["listens"][1].endswith("hey_clio_v2.onnx"), str((o["back"], o["again"]))[:600])
    check("a model named for the new name before the rename stays", o["beforehand"]["rc"] == 0 and o["beforehand"]["listens"][1].endswith("hey_clio_v2.onnx"), str(o["beforehand"]))
    check("any name: another case of the same one, two words, a common word, one with an accent", [o[k]["name"] for k in ("same", "two", "common", "accent")] == ["clio", "Mary Ann", "Friday", "Zoë"]
          and all(o[k]["rc"] == 0 and o[k]["listens"][0] == "keyword" for k in ("same", "two", "common", "accent")), str([o[k] for k in ("same", "two", "common", "accent")])[:700])
    check("one that cannot be listened for at all is not taken, and it says why", o["letters"]["rc"] == 1 and o["letters"]["name"] == "Zoë" and "A to Z" in o["letters"]["said"], str(o["letters"]))
    check("a model for the longer old name does not stay with the shorter new one; one made for the longer new name does", o["shorter"]["listens"][:2] == ["keyword", "Mary"] and o["longer"]["listens"][1].endswith("hey_mary_ann.onnx"), str((o["shorter"], o["longer"])))
    check("the name cannot be written: nothing is changed, and it says so", o["locked"]["rc"] == 3 and o["locked"]["name"] == "Nova" and o["locked"]["settings"] == {"wakeHeard": ["Nover"]} and "not renamed" in o["locked"]["said"], str(o["locked"]))
    check("renamed again while the first was still fetching: each name keeps its own", o["overtaken"]["name"] == "Clio" and o["overtaken"]["settings"] == {"wakeWas": {"nova": {"wakeHeard": ["Nover"]}, "robin": {"wakeHeard": ["Robyn"]}}}, str(o["overtaken"]))
    check("accents and digits: accents are left out of what is listened for, never letters", o["phrases"] == [["HEY ZOE", "ZOE"], ["HEY SOREN", "SOREN"], ["HEY LUCJA", "LUCJA"], ["HEY MARY ANN", "MARY ANN"], [], ["HEY K NINE", "K NINE"]], str(o["phrases"]))
    check("...and the name is known written either way", o["hears"] == [True, True, False], str(o["hears"]))

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        os.makedirs(os.path.join(tmp, "config"))
        j = result(["node", "-e", APP, ROOT], tmp)
    check("the app that runs does not write the old name's model back", "wakeModel" not in (j.get("now") or {"wakeModel": 1}) and j["now"]["wakeWas"] and j["now"]["volume"] == 0.5, str(j))
    check("its own phrases know a name with an accent written without", j.get("known") == ["assistant, wait", "Yes, assistant.", "Zola, wait"] and (j.get("sleep") or {}).get("pcmode") == "idle", str(j))
