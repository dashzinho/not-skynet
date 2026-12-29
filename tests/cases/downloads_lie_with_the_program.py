"""29 Dec 2026: the voice engines (4 GB) and the speech models are downloads, nothing of the person's: they lie in the program's
folder downloads/. They go there by themselves at a start, whole or not at all, and are found wherever they are."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const fs=require('fs'),path=require('path'),os=require('os');const {downloads}=require('./app/core/engine/run/moved.js');
const mk=()=>{const t=fs.mkdtempSync(path.join(os.tmpdir(),'assistant-down-')),P={REAL:true,ROOT:path.join(t,'app'),STATE:path.join(t,'state')};for(const f of ['app/.git/HEAD','app/model/spk.onnx','state/voice-engines/chatterbox/Scripts/python.exe','state/voice-engines/smart-turn/a.onnx','state/voice-engines/auto.json','state/voice-engines/twin-sample.wav']){const p=path.join(t,...f.split('/'));fs.mkdirSync(path.dirname(p),{recursive:true});fs.writeFileSync(p,'x')}
return {P,has:(f)=>fs.existsSync(path.join(t,...f.split('/'))),t}};const out={};
let a=mk();out.n=downloads(a.P).length;out.there=['app/downloads/model/spk.onnx','app/downloads/voice-engines/chatterbox/Scripts/python.exe','app/downloads/voice-engines/smart-turn/a.onnx','state/voice-engines/auto.json','state/voice-engines/twin-sample.wav'].map(a.has);out.gone=['app/model','state/voice-engines/chatterbox'].map(a.has);out.again=downloads(a.P).length;out.known=a.P.CHATTERBOX===path.join(a.P.ROOT,'downloads','voice-engines','chatterbox');
a=mk();const real=fs.renameSync;fs.renameSync=(x,y)=>{if(/chatterbox$/.test(x)){const e=new Error('x');e.code='EPERM';throw e}return real(x,y)};out.held=downloads(a.P).filter((s)=>/stays/.test(s)).length;fs.renameSync=real;out.stays=a.has('state/voice-engines/chatterbox/Scripts/python.exe');out.later=downloads(a.P).length;
a=mk();a.P.REAL=false;out.other=downloads(a.P).length;a=mk();fs.rmSync(path.join(a.P.ROOT,'.git'),{recursive:true});fs.writeFileSync(path.join(a.P.ROOT,'.git'),'gitdir: x');out.copy=downloads(a.P).length;console.log(JSON.stringify(out));"""


def run(check):
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    o = json.loads(r.stdout or "{}")
    check("they go there once, and what is not a download stays", o.get("n") == 3 and all(o["there"]) and not any(o["gone"]) and o["again"] == 0 and o["known"], r.stdout + r.stderr[-300:])
    check("one that is in use stays whole and goes at a later start", o.get("held") == 1 and o["stays"] and o["later"] == 1, r.stdout)
    check("never for an instance on trial, nor into a work copy", o.get("other") == 0 and o["copy"] == 0, r.stdout)
    with tempfile.TemporaryDirectory(prefix="assistant-") as home:
        env = {**os.environ, "NOTSKYNET_HOME": home, "NOTSKYNET_ROOT": ROOT, "PYTHONUTF8": "1", "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}
        for k in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG"):
            env.pop(k, None)
        import sys
        def at():
            py = subprocess.run([sys.executable, "-c", "import notskynet_paths as P; print(P.CHATTERBOX)"], env=env, cwd=home, capture_output=True, text=True, timeout=60).stdout.strip()
            js = subprocess.run(["node", "-e", "console.log(require('./app/core/engine/settings/paths').CHATTERBOX)"], env=env, cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.strip()
            return py, js
        new = os.path.join(ROOT, "downloads", "voice-engines", "chatterbox")
        got = at(); old = os.path.join(home, "state", "voice-engines", "chatterbox"); os.makedirs(old); then = at()
        check("both languages find it in downloads, or where it still lies", got == (new, new) and then == (old, old), str([got, then]))
