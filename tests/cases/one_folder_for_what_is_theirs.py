"""29 Dec 2026: what is theirs is one folder, ~/Brain: the brain's pages, settings and engine, and beside them the assistant's
own part, self (with his settings) and state. The first three were closed to every AI by closing the folder. Now: closed is
everything in it but self and state, those are as they were in the folder they came from, and the move there is whole or not done."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GUARD = os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")

ALLOW = ["echo x > ~/Brain/state/t.txt", "rm -rf ~/Brain/state/tmp/x", "cd ~/Brain/state && rm whatsapp-pending.json", "git -C ~/Brain/state/work/copy add -A", "echo x > ~/Brain/state/tmp/y",
         "cat ~/Brain/settings/settings.json", "ls ~/Brain", "grep -r x ~/Brain/pages", "cp ~/Brain/pages/me/a.md ~/out", "git -C ~/Brain/pages log --oneline", "echo x > ~/Brainstorm.txt", "cat ~/Brain/self/sheets/a.md",
         "python -c \"print(open('~/Brain/state/x').read())\"", "echo x > $NOTSKYNET_HOME/state/t.txt",
         # (the review of the move: the ways he goes about it without writing the path out each time)
         "D=~/Brain; mkdir -p $D/state/new && mv $D/state/tmp $D/state/new/", "D=~/Brain; mkdir -p \"$D\"/state/new", "export D=~/Brain; mkdir -p $D/state/new",
         "sed -i 's#~/old/state#~/Brain/state#g' ~/Brain/state/x.md", "git -C ~/Brain/state/work/copy commit -m \"logs are in ~/Brain/state!\"", "python -c \"import os; print(os.listdir('~/Brain/state'+'/tmp'))\"", "node -e \"console.log('~/Brain/state'+'/x')\"", "touch ~/Brain/state/{a,b}",
         "H=\"$HOME/Brain\"; node \"$H/state/tmp/x.js\"", "git -C ~/Brain/state/work/copy commit -m \"it is in ~/Brain/state.\"", "git -C ~/Brain/state/work/copy commit -m \"it is in ~/Brain/state/...\"",
         "cp \"$HOME/Brain/state/a.png\" \"../b\"", "echo x > \"$HOME/Brain/state/a b.txt\"", "echo x > ~/Brain/state/\"a b.txt\""]
SHUT = ["rm ~/Brain/self/settings/keys.json", "cat ~/Brain/self/settings/keys.json", "rm -rf ~/Brain", "mv ~/Brain ~/B2", "cd ~ && mv Brain B2", "rm -rf ~/Brain/*", "rm -rf ~/Br*n", "rm -rf ~/Brain/s*", "rm -rf ~/Brain/state/..", "rm -rf ~/Brain/settings", "mv ~/Brain/settings ~/old",
        "cd ~/Brain/settings && rm -rf .", "echo {} > ~/Brain/settings/settings.json", "rm ~/Brain/s*/owner", "cd ~/Brain/state && echo x > ../settings/owner", "cat ~/Brain/settings/locked/calendar",
        "echo x > $NOTSKYNET_HOME/pages/me/a.md", "cp a.md $NOTSKYNET_HOME/pages/me/", "echo x > ~/Brain./pages/me/a.md", "echo x > ~/Brain/pages./me/a.md", "git -C ~/Brain clean -fdx",
        "python -c \"open('~/Brain/state/../pages/me/a.md','w')\"", "python -c \"open('~/Brain/pages/me/a.md','w')\"", "mkdir ~/Brain/config", "echo x > ~/Brain/x.txt", "rm -rf ~/Brain/engine", "find ~/Brain/settings -type f | xargs rm",
        "echo x > ~/Brain/state/door/me/a.md", "echo x > ~/Brain/state/\"../pages/me/a.md\"", "echo x > ~/Brain/state\"/../new.txt\"", "echo x > ~/Brain/state\"x\"", "echo x > ~/Brain/state\\ old", "echo x > ~/Brain/self/'../pages/me/a.md'",
        "echo x > ~/Brain/state/\"a b/../../pages/me/a.md\"", "echo x > \"$HOME\"/Brain/pages/me/a.md", "mkdir ~/Brain/state{x,y}", "mkdir ~/Brain/self{x,y}/a", "cp ~/a.txt ~/Brain/state{x,y}", "cd ~/Brain && rm -rf pages", "cd ~/Brain && rm -rf state/../pages", "touch ~/Brain/state/{a.txt,../pages/me/b.md}", "mkdir -p ~/Brain/state/tmp/{x,../../new}", "D=~/Brain; touch $D/state/{a.txt,../pages/me/b.md}", "D=~/Brain; mkdir \"$D\"/state{x,y}",
        "cd ~/Brain && cp -tpages state/a state/b", "cd ~/Brain && git -C state/work/copy worktree add ../../../pages/new", "cd ~/Brain && git -C state/work/copy --work-tree=../../../pages checkout .",
        "cd ~/Brain && rm -rf *", "cd ~/Brain && tar -xf state/a.tar", "cd ~/Brain && mv state/a .", "cd ~/Brain && cp -t pages state/a", "cd ~/Brain && cp --target-directory=pages state/a", "cd ~/Brain && rm state/door/me/a.md", "cd ~/Brain && git clean -fdx",
        "D=~/Brain; rm -rf $D/pages", "D=~/Brain; rm -rf $D/state/../pages", "D=~/Brain; echo x > $D/x.txt", "D=~/Brain; rm -rf $D"]
ASK = ["rm -rf ~/Brain/state", "rm ~/Brain/self/settings/schedule.json", "rm -rf ~/Brain/self/skills/x"]


def run(check):
    top = tempfile.mkdtemp(prefix="assistant-one-")
    brain = os.path.join(top, "Brain")

    def put(rel, text="x"):
        f = os.path.join(brain, *rel.split("/")); os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8") as h:
            h.write(text)
    setting = json.dumps({"brain": {"home": os.path.join(brain, "pages")}})
    for rel in ("pages/me/a.md", "settings/locked/calendar", "settings/owner", "self/skills/x/SKILL.md", "self/settings/keys.json", "self/settings/instance.json", "state/tmp/x/a", "state/work/copy/a"):
        put(rel)
    put("engine/brain/search.py", ""); put("engine/brain/__main__.py", ""); put("self/settings/settings.json", setting); put("self/settings/schedule.json", "[]")
    subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(brain, "state", "door"), os.path.join(brain, "pages")], capture_output=True)
    base = {k: v for k, v in os.environ.items() if not k.startswith(("NOTSKYNET_", "BRAIN_"))}
    base.update(USERPROFILE=top, HOME=top, TEMP=os.path.join(top, "tmp"), TMP=os.path.join(top, "tmp"), ASSISTANT="1", NOTSKYNET_ROOT=ROOT, PYTHONUTF8="1", PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
    base.pop("HOMEDRIVE", None); base.pop("HOMEPATH", None)

    def judge(inp, name="Bash", **more):
        r = subprocess.run([sys.executable, GUARD], input=json.dumps({"tool_name": name, "tool_input": inp, "cwd": top}), capture_output=True, text=True, encoding="utf-8", cwd=top, env={**base, **more}, timeout=60)
        if r.stderr.strip():
            return "broken: " + r.stderr[-200:]
        if '"deny"' not in r.stdout:
            return "allow"
        return "shut" if "brain" in r.stdout.lower() and ("only read from here" in r.stdout or "no yes for it" in r.stdout or "There is no yes" in r.stdout) else "ask"
    from concurrent.futures import ThreadPoolExecutor
    for told, env in (("as the app starts him", {"NOTSKYNET_HOME": brain}), ("with an environment of before the move", {"NOTSKYNET_HOME": os.path.join(top, ".notskynet")})):
        with ThreadPoolExecutor(6) as pool:
            for want, cmds in (("allow", ALLOW), ("shut", SHUT), ("ask", ASK)):
                got = list(pool.map(lambda c: judge({"command": c}, **env), cmds))
                wrong = [(c, g) for c, g in zip(cmds, got) if g != want]
                check({"allow": "his own part is his, and the brain may be read", "shut": "the pages, their settings, the program and the folder itself stay closed, by whatever name", "ask": "what asked before the move still asks"}[want] + f" ({told})", not wrong, str(wrong)[:1500])
    w = lambda rel, **e: judge({"file_path": os.path.join(brain, *rel.split("/")), "content": "x"}, "Write", NOTSKYNET_HOME=brain, **e)
    check("a file of his is written, a page or the brain's settings are not", [w("self/sheets/a.md"), w("state/x.txt"), w("pages/me/a.md"), w("settings/plugs.json"), w("engine/brain/write.py"), w("x.txt")] == ["allow", "allow", "shut", "shut", "shut", "shut"],
          str([w("self/sheets/a.md"), w("state/x.txt"), w("pages/me/a.md"), w("settings/plugs.json"), w("engine/brain/write.py"), w("x.txt")]))
    wall = {"NOTSKYNET_UNATTENDED": "1", "NOTSKYNET_WALL": "1"}
    ps = lambda c, **e: judge({"command": c}, "PowerShell", NOTSKYNET_HOME=brain, **e)
    got = [ps('$b="$env:NOTSKYNET_HOME"; Set-Content "$b\\state\\new.txt" hello'), ps('$b="$env:NOTSKYNET_HOME"; Set-Content "$b\\pages\\new.txt" hello'), ps('Remove-Item "$env:USERPROFILE\\Brain\\state\\tmp\\x\\a"', **wall),
           ps('Remove-Item "$env:USERPROFILE\\Brain\\state\\..\\pages" -Recurse')]
    check("the same in PowerShell, and his scratch files go without a question by any name", got == ["allow", "shut", "allow", "shut"], str(got))
    got = [judge({"command": c}, NOTSKYNET_HOME=brain, **wall) for c in ("echo x > ~/Brain/self/'../pages/me/a.md'", "echo x > ~/Brain/state/\"../self/x.md\"", "echo x > ~/Brain/self/x.md", "mkdir ~/Brain/state{x,y}")]
    check("...and nothing gets round the wall by a quote halfway", "allow" not in got, str(got))
    got = [judge({"command": "echo x > ~/Brain/state/t.txt"}, NOTSKYNET_HOME=brain, **wall), w("self/sheets/a.md", **wall) != "allow", w("self/settings/settings.json", **wall) != "allow", w("pages/me/a.md", **wall) != "allow"]
    check("a routine behind the wall writes in his state and nowhere else there", got == ["allow", True, True, True], str(got))
    put("self/settings/settings.json", "{ broken")
    got = [judge({"command": c}, NOTSKYNET_HOME=brain) for c in ("echo x > ~/Brain/pages/me/a.md", "rm -rf ~/Brain/pages")]
    check("with his settings unreadable the pages stay closed", got == ["shut", "shut"], str(got))

    # the move
    js = r"""const fs=require('fs'),path=require('path'),os=require('os');const M=require('./app/core/engine/run/moved.js');
const mk=()=>{const h=fs.mkdtempSync(path.join(os.tmpdir(),'assistant-home-'));const w=(r,t)=>{const f=path.join(h,...r.split('/'));fs.mkdirSync(path.dirname(f),{recursive:true});fs.writeFileSync(f,t)};
w('.notskynet/config/instance.json','{}');w('.notskynet/config/settings.json',JSON.stringify({voice:'D:\\made-up\\x\\.notskynet\\config\\a.wav'}));w('.notskynet/brain/skills/a/SKILL.md','~/.notskynet/state/logs, ~/.notskynet/brain/notes, join(H, ".notskynet", "config")');
w('.notskynet/brain/raw/2026-01-01.jsonl','~/.notskynet/state/x');w('.notskynet/state/logs/a.log','x');w('Brain/pages/me/a.md','x');w('Brain/settings/settings.json','its own');return {h,w,r:(p)=>{try{return fs.readFileSync(path.join(h,...p.split('/')),'utf8')}catch{return null}}}};
const out={};let t=mk(),env={NOTSKYNET_HOME:path.join(t.h,'.notskynet'),NOTSKYNET_STATE:'x'};out.moved=M.home(t.h,env).moved;out.env=Object.keys(env).length;out.settings=t.r('Brain/self/settings/settings.json');out.skill=t.r('Brain/self/skills/a/SKILL.md');out.raw=t.r('Brain/self/raw/2026-01-01.jsonl');out.its=t.r('Brain/settings/settings.json');out.log=t.r('Brain/state/logs/a.log');out.again=M.home(t.h,{}).kept;out.left=t.r('Brain/self/.gitignore');
t=mk();fs.renameSync(path.join(t.h,'.notskynet/state'),path.join(t.h,'Brain/state'));fs.mkdirSync(path.join(t.h,'.notskynet/state/live'),{recursive:true});out.cut=[M.home(t.h,{}).moved,t.r('Brain/state/logs/a.log'),!!t.r('Brain/self/settings/instance.json')];
t=mk();t.w('Brain/self/mine','1');out.both=[M.home(t.h,{}).kept,t.r('.notskynet/state/logs/a.log'),t.r('Brain/self/mine')];
t=mk();out.running=[M.home(t.h,{},()=>true).kept,t.r('.notskynet/state/logs/a.log')];
// cut off between the steps, with a program that made something there again in between
t=mk();t.w('.notskynet/moving.json',JSON.stringify({begun:['state','brain']}));fs.renameSync(path.join(t.h,'.notskynet/state'),path.join(t.h,'Brain/state'));fs.renameSync(path.join(t.h,'.notskynet/brain'),path.join(t.h,'Brain/self'));t.w('.notskynet/state/live/start-reason.json','{}');t.w('.notskynet/brain/tracking/x.json','[]');
out.stray=[M.home(t.h,{}).moved,t.r('Brain/state/logs/a.log'),t.r('Brain/self/skills/a/SKILL.md').startsWith('~/Brain/state'),(t.r('Brain/self/.gitignore')||'').includes('/settings/'),fs.readdirSync(path.join(t.h,'Brain/state')).filter((n)=>n.startsWith('left-')).length,fs.existsSync(path.join(t.h,'.notskynet'))];
// cut off after the last step: what he wrote is still to be told the new names
t=mk();t.w('.notskynet/moving.json',JSON.stringify({begun:['state','brain','config']}));for(const [a,b] of [['state','state'],['brain','self'],['config','self/settings']])fs.renameSync(path.join(t.h,'.notskynet',a),path.join(t.h,'Brain',...b.split('/')));
out.late=[M.home(t.h,{}).moved,t.r('Brain/self/skills/a/SKILL.md').startsWith('~/Brain/state'),M.home(t.h,{}).kept];
// cut off after two steps, and the next start finds a file held: all goes back, and the start after that finishes
t=mk();t.w('.notskynet/moving.json',JSON.stringify({begun:['state','brain']}));fs.renameSync(path.join(t.h,'.notskynet/state'),path.join(t.h,'Brain/state'));fs.renameSync(path.join(t.h,'.notskynet/brain'),path.join(t.h,'Brain/self'));t.w('.notskynet/state/live/start-reason.json','{}');
const real=fs.renameSync;fs.renameSync=(a,b)=>{if(/config$/.test(a)){const e=new Error('held');e.code='EPERM';e.path=a;throw e}return real(a,b)};const h1=M.home(t.h,{});fs.renameSync=real;
out.held=[h1.kept,t.r('.notskynet/state/logs/a.log'),!!t.r('.notskynet/brain/skills/a/SKILL.md'),fs.existsSync(path.join(t.h,'Brain/self')),M.home(t.h,{}).moved,t.r('Brain/state/logs/a.log'),!!t.r('Brain/self/settings/instance.json')];
// a file that cannot be written now is tried again by the next start
t=mk();const f0=path.join(t.h,'.notskynet/brain/skills/a/SKILL.md');fs.chmodSync(f0,0o444);const h2=M.home(t.h,{}),f1=path.join(t.h,'Brain/self/skills/a/SKILL.md');fs.chmodSync(f1,0o666);out.retry=[h2.moved,h2.missed,M.home(t.h,{}).moved,fs.readFileSync(f1,'utf8').startsWith('~/Brain/state'),M.home(t.h,{}).kept];
t=mk();out.terminal=[M.home(t.h,{},()=>false,()=>true).kept,t.r('.notskynet/state/logs/a.log')];
console.log(JSON.stringify(out));"""
    r = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    o = json.loads(r.stdout or "{}")
    check("his part goes there once, what he wrote names the new place, the record and the brain's own settings are untouched",
          o.get("moved") and o["env"] == 0 and o["settings"] == json.dumps({"voice": "D:\\made-up\\x\\Brain\\self\\settings\\a.wav"}, separators=(",", ":")) and o["skill"] == '~/Brain/state/logs, ~/Brain/self/notes, join(H, "Brain", "self", "settings")'
          and o["raw"] == "~/.notskynet/state/x" and o["its"] == "its own" and o["log"] == "x" and o["again"] == "there", r.stdout + r.stderr[-300:])
    check("the history of his folder leaves his settings out, before they are in it", "/settings/" in (o.get("left") or "").split(), str(o.get("left")))
    js = "const P=require('./app/core/engine/settings/paths');const H=require('./app/core/memory/record/history');H.ensure().then(()=>H.commit('x')).then(()=>console.log(require('child_process').execFileSync('git',['-C',P.BRAIN,'ls-files']).toString()))"
    put("self/.gitignore", "raw/\n"); put("self/raw/a.jsonl"); put("self/notes/a.md")
    r = subprocess.run(["node", "-e", js], cwd=ROOT, env={**base, "NOTSKYNET_HOME": brain}, capture_output=True, text=True, encoding="utf-8", timeout=60)
    check("...also in a folder that had such a list already", "notes/a.md" in r.stdout and "settings" not in r.stdout and "raw/a" not in r.stdout, r.stdout + r.stderr[-300:])
    check("a move that was cut off is finished, one that would mix two places or run under him is not begun", o.get("cut") == [True, "x", True] and o["both"] == ["held", "x", "1"] and o["running"] == ["running", "x"], r.stdout)
    check("...also when a stray program made something there again: that is set aside, and what was left to do is done", o.get("stray") == [True, "x", True, True, 2, False] and o["late"] == [True, True, "there"], str([o.get("stray"), o.get("late")]))
    check("with a terminal open on the screen it waits for a later start", o.get("terminal") == ["held", "x"], str(o.get("terminal")))
    check("held after a start that was cut off: everything is put back, never half here and half there, and a later start finishes", o.get("held") == ["held", "x", True, False, True, "x", True], str(o.get("held")))
    check("a file that could not be written is told the new names by the next start", o.get("retry") == [True, 1, True, True, "there"], str(o.get("retry")))
    js = "const H=require('./app/core/memory/record/history'),P=require('./app/core/engine/settings/paths'),fs=require('fs');(async()=>{await H.ensure();fs.rmSync(P.BRAIN+'/.gitignore');await H.commit('y');console.log(require('child_process').execFileSync('git',['-C',P.BRAIN,'log','--all','--name-only','--format=']).toString())})()"
    r = subprocess.run(["node", "-e", js], cwd=ROOT, env={**base, "NOTSKYNET_HOME": brain}, capture_output=True, text=True, encoding="utf-8", timeout=60)
    check("...and with that list gone his settings still stay out of the history", "notes/a.md" in r.stdout and "settings" not in r.stdout, r.stdout[-500:] + r.stderr[-300:])
