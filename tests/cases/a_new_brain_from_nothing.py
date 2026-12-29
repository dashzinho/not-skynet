"""29 Dec 2026: "this must be the framework to create brains", and there are two root folders: the program, and the person's
brain. So: a home folder with nothing in it, the assistant started once, and there is a whole brain; what the person adds after
that (an app of their own, a routine) is a file in their Brain and works without a line of the program being touched."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const fs=require('fs'),path=require('path'),os=require('os');const P=require('./app/core/engine/settings/paths'),I=require('./app/core/engine/run/instance'),said=[];
I.ensure(P,(m)=>said.push(m));const made=I.newBrain(P,(m)=>said.push(m));const home=os.homedir(),ls=(d)=>{try{return fs.readdirSync(d).sort()}catch{return null}};
const out={made,said,home:ls(home).filter((n)=>n!=='AppData'&&n!=='.gitconfig'),brain:ls(path.join(home,'not-skynet-brain')),self:ls(P.BRAIN),pages:(ls(P.KNOWLEDGE)||[]).filter((n)=>!n.startsWith('.')),at:[P.BRAIN,P.CONFIG,P.STATE,P.KNOWLEDGE].map((d)=>path.relative(home,d).replace(/\\/g,'/'))};
const put=(f,t)=>{fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,t)};
put(path.join(P.BRAIN,'abilities','teatime','ability.json'),JSON.stringify({name:'teatime',description:'when the tea is ready',tools:['teatime.py'],usage:['- Tea: PY {DIR}/teatime.py'],default:true}));put(path.join(P.BRAIN,'abilities','teatime','teatime.py'),'print("ready")');
put(P.data('schedule.json'),JSON.stringify([{name:'Water the plants',at:'09:00',days:'mon',prompt:'say it'}]));
const A=require('./app/core/engine/plugs/abilities');out.app=A.enabled().some((a)=>a.name==='teatime');out.tool=String(A.tool('teatime.py')||'').startsWith(P.BRAIN);
(async()=>{try{const EE=require('events'),b=new EE(),H={};const J={P,settings:{},s:{},log(){},on:(...a)=>b.on(...a),emit:(...a)=>b.emit(...a),onMessage(){},onConnect(){},send(){},sendTo(){},hasRole:()=>false,api:{},routes:{},abilities:A};const R=require('./app/core/engine/run/runs');const r=R(J)||J.runs;const l=await (J.runs||r).list();out.routine=JSON.stringify(l).includes('Water the plants')}catch(e){out.routine=String(e.stack).slice(0,400)}
console.log(JSON.stringify(out));process.exit(0)})()"""


def run(check):
    if os.name != "nt" or os.path.isdir(os.path.join(ROOT, "data")):       # (a first start takes over what a very old install kept there)
        return
    lies = lambda: [sorted(n for n in os.listdir(d) if n != "__pycache__") for d in (ROOT, os.path.join(ROOT, "downloads")) if os.path.isdir(d)]
    with tempfile.TemporaryDirectory(prefix="assistant-new-", ignore_cleanup_errors=True) as home:
        env = {k: v for k, v in os.environ.items() if not k.startswith(("NOTSKYNET_", "BRAIN_")) and k not in ("HOMEDRIVE", "HOMEPATH")}
        env.update(USERPROFILE=home, HOME=home, APPDATA=os.path.join(home, "AppData", "Roaming"), LOCALAPPDATA=os.path.join(home, "AppData", "Local"), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
        before = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout, lies()
        r = subprocess.run(["node", "-e", JS], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=100)
        o = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
        if not o:
            return check("a new home starts", False, r.stderr[-600:])
        check("one start makes one folder in their home, and all of the brain is in it", o["home"] == ["not-skynet-brain"] and o["made"] and set(o["brain"]) == {"wiki", "self", "learning", "state"}, str([o["home"], o["brain"], o["said"]]))
        check("...each part in its place", o["at"] == ["not-skynet-brain/self", "not-skynet-brain/self/settings", "not-skynet-brain/state", "not-skynet-brain/wiki"] and o["pages"] and "instructions.md" in o["self"], str([o["at"], o["pages"], o["self"]]))
        check("an app of their own is a folder in their Brain", o["app"] and o["tool"], str(o))
        check("...and a routine a line in a file there", o["routine"] is True, str(o["routine"]))
        q = subprocess.run([os.path.join(ROOT, "venv", "Scripts", "python.exe"), "-m", "brain", "map"], cwd=os.path.join(ROOT, "app", "core", "memory"), env={**env, "BRAIN_HOME": os.path.join(home, "not-skynet-brain", "wiki")}, capture_output=True, text=True, encoding="utf-8", timeout=60)
        check("the new brain answers", q.returncode == 0 and "working-with-me" in q.stdout, (q.stdout + q.stderr)[-300:])
        # a brain that was there without him, by today's names: he lives beside it, and makes no second one
        second = os.path.join(home, "second"); os.makedirs(second)
        env.update({k: v.replace(home, second) for k, v in env.items() if k in ("USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA")})
        q = subprocess.run([os.path.join(ROOT, "venv", "Scripts", "python.exe"), "-m", "brain", "start"], cwd=os.path.join(ROOT, "app", "core", "memory"), env={**env, "BRAIN_HOME": os.path.join(second, "not-skynet-brain", "wiki")}, capture_output=True, text=True, encoding="utf-8", timeout=60)
        r = subprocess.run(["node", "-e", JS], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=100)
        o = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
        check("a brain that is there already, as wiki and learning, is the one he uses", o.get("home") == ["not-skynet-brain"] and o["made"] and o["at"] == ["not-skynet-brain/self", "not-skynet-brain/self/settings", "not-skynet-brain/state", "not-skynet-brain/wiki"]
              and sorted(os.listdir(os.path.join(second, "not-skynet-brain"))) == ["learning", "self", "state", "wiki"], str(o)[:600] + q.stderr[-300:] + r.stderr[-300:])
        g = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True)
        check("the program's folder is as it was", g.returncode == 0 and (g.stdout, lies()) == before, g.stdout[:300])
