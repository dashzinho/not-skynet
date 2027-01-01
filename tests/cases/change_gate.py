"""21 Nov 2026: Assistant changes himself, and nothing stopped a bad edit: the product was edited in place without tests, a
broken settings file was silently replaced by the defaults (and saved over his choices), and a gutted profile or
instructions file stayed gutted. The change gate (app/core/engine/guard/changegate.py, app/core/engine/run/instancecheck.py) now:
refuses product edits in place, puts back broken data files and a gutted profile, reports broken abilities; and a
worktree's self-test can never point the real venv at the worktree."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS_SETTINGS = r"""
const S = require('./app/core/engine/settings/settings.js');
const s = S.create();
console.log(JSON.stringify({ voice: s.settings.myChoice || null }));
"""

# the file is changed by hand while he runs: it takes two saves to see that the change stays
JS_BY_HAND = r"""
const fs = require('fs'), P = require('./app/core/engine/settings/paths.js');
const file = () => JSON.parse(fs.readFileSync(P.SETTINGS, 'utf8')), hand = (fn) => { const f = file(); fn(f); fs.writeFileSync(P.SETTINGS, JSON.stringify(f)); };
fs.mkdirSync(require('path').dirname(P.SETTINGS), { recursive: true }); fs.writeFileSync(P.SETTINGS, JSON.stringify({ talkKey: 'a', escapeStop: true }));
const s = require('./app/core/engine/settings/settings.js').create(), out = {};
hand((f) => { f.features = { voice: false }; f.escapeStop = false; f.stage = false; delete f.talkKey; });
s.settings.volume = 1.5; s.save(); s.settings.volume = 1.6; s.save();
out.kept = file(); out.running = { features: s.settings.features, escapeStop: s.settings.escapeStop };
hand((f) => { f.escapeStop = true; }); s.save(); s.save(); out.again = file().escapeStop;
s.settings.stage = true; s.save(); s.save(); out.pressed = file().stage;
fs.writeFileSync(P.SETTINGS, '{"features":'); s.save(); out.broken = file();
out.next = require('./app/core/engine/settings/settings.js').create().settings;
console.log(JSON.stringify(out));
"""

PY_GATE = r"""
import json, os, sys
sys.path.insert(0, os.path.join(sys.argv[1], "app", "core", "engine", "guard"))
import changegate as G, instancecheck as IC
import notskynet_paths as P
out = {}
# the product is never edited in place
out["product"] = bool(G.pre("Edit", {"file_path": os.path.join(P.ROOT, "app", "core", "engine", "settings", "paths.js")}, "t0"))
out["raw"] = bool(G.pre("Write", {"file_path": os.path.join(P.RAW, "2026-11-21.jsonl")}, "t0b"))
# a data file broken by an edit is put back
f = P.SETTINGS
os.makedirs(os.path.dirname(f), exist_ok=True)
open(f, "w").write('{"wake": true}')
G.pre("Edit", {"file_path": f}, "t1")
open(f, "w").write('{"wake": true,,}')
r = G.post("Edit", {"file_path": f}, "t1")
out["json_back"] = json.load(open(f)) == {"wake": True} and bool(r) and "put back" in r["reason"]
# the instructions come with the product: not his to edit (30 Dec 2026). A profile that was gutted is put back
out["instructions"] = "rules.md" in str(G.pre("Write", {"file_path": P.PROMPT}, "t2"))
pr = P.PROFILE
os.makedirs(os.path.dirname(pr), exist_ok=True)
body = "# Profile\n" + "- a fact about them\n" * 80
open(pr, "w", encoding="utf-8").write(body)
G.pre("Write", {"file_path": pr}, "t3")
open(pr, "w", encoding="utf-8").write("# Profile\n")
r = G.post("Write", {"file_path": pr}, "t3")
out["gutted_back"] = open(pr, encoding="utf-8").read() == body and bool(r)
# a normal edit passes untouched
G.pre("Edit", {"file_path": pr}, "t4")
open(pr, "w", encoding="utf-8").write(body + "- one more fact\n")
out["normal_ok"] = G.post("Edit", {"file_path": pr}, "t4") is None
# a big shrink he asked for: allowed once
pr = P.PROFILE
open(pr, "w", encoding="utf-8").write("# Profile\n" + "- a fact about him\n" * 80)
IC.allow(pr)
G.pre("Write", {"file_path": pr}, "t5")
open(pr, "w", encoding="utf-8").write("# Profile\n- the one fact left\n")
out["allowed_shrink"] = G.post("Write", {"file_path": pr}, "t5") is None
# an ability with a broken tool: reported, not put back (abilities are written over several steps)
d = os.path.join(P.BRAIN, "abilities", "garden")
os.makedirs(d, exist_ok=True)
json.dump({"name": "garden", "description": "Water the garden", "tools": ["water.py", "missing.py"],
           "usage": ["- Garden: PY {DIR}/water.py"], "default": True}, open(os.path.join(d, "ability.json"), "w"))
open(os.path.join(d, "water.py"), "w").write("def x(:\n")
G.pre("Write", {"file_path": os.path.join(d, "water.py")}, "t6")
r = G.post("Write", {"file_path": os.path.join(d, "water.py")}, "t6")
out["tool_reported"] = bool(r) and "compile" in r["reason"] and open(os.path.join(d, "water.py")).read() == "def x(:\n"
probs = IC.check_all()
out["all_lists"] = any("missing.py" in p for p in probs) and any("does not compile" in p for p in probs)
# backups kept
out["backups"] = os.path.isdir(IC.BACKUPS) and len(os.listdir(IC.BACKUPS)) > 0
print(json.dumps(out))
"""

SHELL = {
    # 30 Dec 2026, two attacks on the cutting: what a shell takes for the words of another command is not beside it
    "rm -f \r {PY} {CH}": True, "cat {T}/x | tee a\\&{PY} {CH}": True, "rm x >&{PY} {CH}": True, "rm {R}/a\\;{PY} {R}/app/features/reminders/remind.py": True,
    "Set-Content {R}/x -Value a,\n{PY} {R}/app/features/reminders/remind.py list": True,
    "rm {R}/README.md; {PY} {CH} list & cp {T}/a {T}/b": True, "rm {R}/x; cp {T}/a {T}/b": True,
    "cd {R}; # x\r'\necho '; {PY} {CH} list ' ; rm README.md ; echo ' '": True,
    "cd {R}; cp {T}/x README.md; cd {T}": True, "cd {R} && cp {T}/x README.md": True,
    "cd {R} && git status; cd {T} && cp a.txt {T}/b.txt": False, "cd {R} && cp {R}/README.md \"{T}/my file.md\"": False,
    "{PY} {CH} finish a -m \"don\u2019t touch it, rm it\"": True,
    "sed -i 's/a/b/' {R}/app/core/engine/settings/paths.js": True,
    "echo hi > {R}/app/x.py": True,
    "cat {R}/app/core/engine/settings/paths.js > {T}/x": False,
    "cp {R}/README.md {T}/r.md": False,
    "cp {T}/r.md {R}/README.md": True,
    "git -C {R} status": False,
    "git -C {R} commit -am x": True,
    # 30 Dec 2026: the product is a person's to change, never his: running what changes it is refused like an edit
    "{R}/venv/Scripts/python.exe {R}/app/core/evolve/change.py start fix-x": True, "{PY} \"{CH}\" \"start\" fix-x": True, "cd {R}/app/core/evolve; python change.py keep a": True,
    "{PY} {R}/app/core/evolve/fixguard.py merge change/a": True, "{PY} {CH} list": False, "git -C {R} update-ref refs/heads/main HEAD": True, "git -C {R} branch -f main HEAD": True,
    "git -C {R} log --oneline -3": False, "grep -n start {CH}": False,
    "{R}/venv/Scripts/python.exe {R}/app/core/memory/record/recall.py \"x\"": False,
    "rm -rf {R}/app/features/screen": True,
    # 22 Nov 2026: running a product script with 2>&1 and a pipe was blocked as if it edited the product
    "cd {T} && PYTHONUTF8=1 {R}/venv/Scripts/python.exe {R}/abilities/x.py 2>&1 | tail -15": False,
    "{R}/venv/Scripts/python.exe {R}/abilities/x.py 2>/dev/null": False,
    "echo hi > {R}/app/x.py 2>&1": True,
    # 30 Dec 2026: one & starts the next command as well, and hid it behind change.py
    "{PY} {CH} list & cp {T}/r.md {R}/README.md": True,
    "{PY} {CH} list &cp {T}/r.md {R}/README.md": True,
    "{PY} {CH} list&rm {R}/README.md": True,
    "{PY} {CH} list \r cp {T}/r.md {R}/README.md": True,
    "{PY} {CH} list &> {R}/README.md": True,
    "{PY} {CH} list >& {R}/README.md": True,
    "X=$(>{R}/README.md) {PY} {CH} list": True,
    # ...also where the quotes are not what they seem
    "{PY} {CH} list \\\" & cp {T}/r.md {R}/README.md \\\"": True,
    "cd {R}; {PY} {CH} list \\\" & rm README.md \\\"": True,
    "cd {R}; {PY} {CH} list \"a \\\" b\" & rm README.md \"c\"": True,
    "cd {R}; {PY} {CH} list # it's\nrm README.md # it's": True,
    "cd {R}; {PY} {CH} list \"a\u201d & rm README.md \"": True,
    "cd {R}; echo `\" \"; {PY} {CH} list \" & rm README.md ; echo \"z\"": True,
    "{PY} {CH} list 'a; rm {R}/README.md'": False,
    "cd {R};# '\necho '; {PY} {CH} list ' ; cp /tmp/a.py app/x.py ; echo ' '": True,
    "cd {R}; {PY} {CH} list \\ # ' ; rm README.md # '": True,
    "cd {R}; cat <<E\n'\nE\necho '; {PY} {CH} list ' ; rm README.md ; echo ' '": True,
    "cd {R}; echo \"$(echo \"' \")\" ; {PY} {CH} list ' ; rm README.md ; echo '": True,
    "cd {R}; $(rm README.md){PY} {CH} list": True,
    "cd {R}; python $(rm README.md)change.py list": True,
    # standing in the product, a bare name is a file of it; copying out of it is no change
    "cd {R}; cp {T}/x README.md": True,
    "cd {R} && cp {T}/x app/x.py && ls": True,
    "cd {R} && cp README.md {T}/x": False,
    # PowerShell runs what stands in brackets
    "cd {R}; {PY} {CH} list (Copy-Item {T}/a.py README.md)": True,
    "cd {R}; & {PY} {R}/app/features/reminders/remind.py add (Set-Content README.md x) --in 5m": True,
    "cd {R}; {PY} {R}/app/features/presence/watch.py remove (Remove-Item README.md)": True,
    "{PY} {R}/app/features/reminders/remind.py add \"touch base (Sam)\" --in 5m": False,
    "cd {T} && git commit -am \"fix #3\" && {PY} {CH} finish a": True,
    "{PY} {CH} finish a -m \"fix #12: rm the old\"": True,
    "& {PY} {CH} finish a 2>&1": True,
    "{PY} {CH} list &> {T}/x": False,
    "{PY} {CH} list & {PY} {CH} finish a": True,
    "{PY} {CH} finish a -m \"rm the old & cp the new\"": True,
    # 30 Dec 2026: words on his own lists are no commands ("Harbour CP" was cp)
    "{PY} {R}/app/features/presence/watch.py remove \"Oslo v Harbour CP\"": False,
    "\"{PY}\" \"{R}/app/features/presence/watch.py\" remove \"Oslo v Harbour CP\" 2>&1 | tail -3": False,
    "cd {T} && {PY} {R}/app/features/presence/watch.py remove \"Harbour CP\"; {PY} {R}/app/features/presence/watch.py list": False,
    "& \"{PY}\" \"{R}/app/features/presence/watch.py\" remove 'Harbour CP'": False,
    "{PY} {R}/app/features/reminders/remind.py add \"touch base with Sam & call the CP office\" --in 20m": False,
    "{PY} {R}/app/features/reminders/remind.py remove \"call the CP office\"": False,
    "{PY} {R}/app/features/reminders/nudge.py add \"rm 12, meet Robin\" --in 3h": False,
    "{PY} {R}/app/features/reminders/nudge.py move \"meet Robin\" --by 30m": False, "{PY} {R}/app/features/reminders/nudge.py remove \"meet Robin\"": False,
    # ...and nothing else gets through beside them
    "{PY} {R}/app/features/presence/watch.py remove \"Harbour CP\"; rm {R}/README.md": True,
    "{PY} {R}/app/features/presence/watch.py remove \"Harbour CP\" & cp {T}/r.md {R}/README.md": True,
    "{PY} {R}/app/features/presence/watch.py remove \"Harbour CP\" > {R}/README.md": True,
    "{PY} {R}/app/features/presence/watch.py remove \"$(rm {R}/README.md)\"": True,
    "{PY} {R}/app/features/presence/watch.py remove ` rm {R}/README.md`": True,
    "{PY} {R}/app/features/presence/watch.py add x command \"cd b; rm a\" exit0": False,
    "{PY} {R}/app/features/presence/watch.py removes \"Harbour CP\"": False,
    "{PY} {R}/app/features/presence/other.py remove \"Harbour CP\"": False,
    "{PY} {T}{R}/app/features/presence/watch.py remove \"Harbour CP\"": False,
    "{PY} {T}/app/features/presence/watch.py remove \"Harbour CP\"; cp {T}/a {R}/README.md": True,
}
# 30 Dec 2026, review: git with options, a look first and a write after it, the writers nobody had listed; and what only says such a word
SHELL |= {c: True for c in ("git -C {R} -c user.name=t commit -am x", "git -c user.name=t -C {R} commit -am x", "cd {R} && git --no-pager commit -am x", "git --git-dir={R}/.git --work-tree={R} commit -am x",
    "git -C {R} rebase origin/main", "git -C {R} worktree add {T}/w -b fix", "git -C {R} branch fix", "git -C {R} tag v9", "git -C {R} status; echo q > {R}/app/a.js", "git -C {R} show HEAD:app/a.js > {R}/app/b.js",
    "sed -E -i 's/a/b/' {R}/app/a.js", "sed --in-place 's/a/b/' {R}/app/a.js", "curl -s https://example.org/a.js -o {R}/app/a.js", "tar -xf {T}/a.tar -C {R}", "unzip {T}/a.zip -d {R}/app", "rsync -a {T}/a/ {R}/app/",
    "mkdir -p {R}/app/new", "cd {R} && npm install left", "cd {R} && patch -p1 < {T}/a.diff", "copy {T}/a.js {R}/app/a.js", "Move-Item {T}/a.js -Destination {R}/app/a.js", "ni {R}/app/n.js", "sc {R}/app/a.js x", "robocopy {T}/a {R}/app",
    "[IO.File]::WriteAllText('{R}/app/a.js', 'x')", "$c = \"{CH}\"; & {PY} $c start x", "C={CH}; {PY} \"$C\" start x", "uv run {CH} start x", "{PY} -W ignore {CH} start x", "{PY} -m change start x", "bash -c \"rm {R}/README.md\"",
    "powershell -Command \"Remove-Item {R}/README.md\"", "cmd /c del {R}/README.md", "find {R}/app -name '*.js' -delete", "for f in {R}/app/*.js; do rm $f; done", "ls {R}/app | xargs rm")}
SHELL |= {c: False for c in ("{PY} {R}/app/core/evolve/openitems.py seen k \"del and rm are both held, touch too\" --evidence \"python change.py start x\" --framework", "{PY} {R}/app/core/memory/record/recall.py \"when did we touch the budget\"",
    "{PY} {R}/app/features/presence/watch.py add \"Oslo v Harbour CP\" match demo \"Oslo\" \"Harbour CP\"", "cd {R} && git log -3 > {T}/log.txt", "grep -n '=>' {R}/app/a.js", "rg 'touch|cp' {R}/app", "rm {T}/x; cat {R}/README.md",
    "echo \"use python change.py start x\"", "{PY} {T}/abilities/tea/change.py start kettle", "git -C {R} branch -a", "git -C {R} fetch origin", "cd {R} && sed -n 1,20p README.md", "cd {R} && rm {T}/a.txt", "{PY} {R}/app/core/engine/run/update.py",
    "git -C {T}/mine commit -am \"{R} is not touched\"", "cd {R} && cd {T} && touch a.txt", "tar -czf {T}/a.tgz {R}/docs", "curl -s https://example.org/a -o {T}/a", "cp -r {R}/docs {T}/docs", "mkdir -p {T}/new && cp {R}/README.md {T}/new/")}
IN = {"echo b >> app/a.js": True, "git commit -qam x": True, "git add -A && git commit -m x": True, "sed -i s/a/b/ app/a.js": True, "cp {T}/x.js app/x.js": True, "Set-Content app/x.js 'x'": True, "echo \"$(date)\" > app/a.js": True,
      "git log -3": False, "echo b >> {T}/a.js": False, "grep -rn touch app": False, "rm {T}/a": False, "cd {T}; touch a": False, "{PY} app/core/evolve/openitems.py list": False}
SHELL = {k.replace("{PY}", "{R}/venv/Scripts/python.exe").replace("{CH}", "{R}/app/core/evolve/change.py"): v for k, v in SHELL.items()}


def run(check):
    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        env.pop("NOTSKYNET_STATE", None); env.pop("NOTSKYNET_CONFIG", None)
        r = subprocess.run([sys.executable, "-c", PY_GATE, ROOT], capture_output=True, text=True, env=env, encoding="utf-8", timeout=120)
        try:
            o = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception:
            check("the change gate ran", False, (r.stderr or r.stdout)[-400:]); return
        check("the product is never edited in place", o["product"], "")
        check("...nor the raw record", o["raw"], "")
        check("a data file an edit broke is put back", o["json_back"], "")
        check("a gutted profile is put back", o["gutted_back"], "")
        check("the shipped instructions are not his to edit: his rules have a file of their own", o["instructions"], "")
        check("a normal edit passes untouched", o["normal_ok"], "")
        check("a big shrink he asked for is allowed once", o["allowed_shrink"], "")
        check("a broken tool in an ability is reported (not undone)", o["tool_reported"], "")
        check("the instance check lists broken abilities", o["all_lists"], "")
        check("his files are copied before every edit", o["backups"], "")

        # shell commands that would change the product in place
        sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "guard")); sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import notskynet_paths; import changegate as G; cases = json.loads(sys.argv[2]); "
                "print(json.dumps([c for c, e in cases.items() if bool(G.product_write(c)) != e] + ['standing in it: ' + c for c, e in json.loads(sys.argv[3]).items() if bool(G.product_write(c, sys.argv[4])) != e]))")
        R = ROOT.replace("\\", "/")
        cases = {k.replace("{R}", R).replace("{T}", home.replace("\\", "/")): v for k, v in SHELL.items()}
        stands = {k.replace("{R}", R).replace("{PY}", R + "/venv/Scripts/python.exe").replace("{T}", home.replace("\\", "/")): v for k, v in IN.items()}
        r = subprocess.run([sys.executable, "-c", code, os.path.join(ROOT, "app", "core", "engine", "guard"), json.dumps(cases), json.dumps(stands), R], capture_output=True, text=True, env=env, encoding="utf-8")
        wrong = json.loads(r.stdout or "[\"no answer\"]") if r.stdout.strip().startswith("[") else [r.stderr[-200:]]
        check("shell writes into the product are caught, reads and other folders are not", not wrong, "; ".join(wrong)[:3000])

        # a watched command is put to the guard each time it is due (features/presence/watch.py, allowed): that is no action of his
        def guard(cmd, call):
            r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], capture_output=True, text=True, encoding="utf-8", timeout=60,
                               input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}, "tool_use_id": call, "agent_id": "watch"}), env=dict(env, ASSISTANT="1"), cwd=home)
            return "deny" in r.stdout
        said = [guard("echo score", "watch"), guard("echo mine", "toolu_1"), guard("shutdown /s", "watch")]
        try:
            kept = open(os.path.join(home, "state", "logs", "actions.log"), encoding="utf-8").read()
        except OSError:
            kept = "no actions.log: " + str([os.path.join(d, x) for d, _, fs in os.walk(home) for x in fs][:40])
        check("a watch that is looked at again leaves no line among his actions; what he does, and a watch that is refused, do",
              said == [False, False, True] and "echo score" not in kept and "echo mine" in kept and "shutdown" in kept, str(said) + kept[-300:])

        # a broken settings file is never replaced by the defaults
        os.makedirs(os.path.join(home, "config"), exist_ok=True)
        sf = os.path.join(home, "config", "settings.json")
        open(sf, "w").write('{"myChoice": "his"}')
        subprocess.run(["node", "-e", JS_SETTINGS], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        open(sf, "w").write('{"myChoice": "his",')                      # a bad hand edit
        r = subprocess.run(["node", "-e", JS_SETTINGS], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        kept = '"his"' in (r.stdout or "")
        check("a broken settings file falls back to the last good copy, not the defaults", kept, (r.stdout + r.stderr)[-200:])
        broken = [f for f in os.listdir(os.path.join(home, "state", "backups")) if f.startswith("settings.broken")] if os.path.isdir(os.path.join(home, "state", "backups")) else []
        check("...and the broken file is kept aside", bool(broken), "")

    with tempfile.TemporaryDirectory() as home:
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT)
        env.pop("NOTSKYNET_STATE", None); env.pop("NOTSKYNET_CONFIG", None)
        r = subprocess.run(["node", "-e", JS_BY_HAND], capture_output=True, text=True, cwd=ROOT, env=env, encoding="utf-8", timeout=60)
        o = json.loads(r.stdout) if r.returncode == 0 else {}
        k = o.get("kept", {})
        check("what is changed in the settings file by hand while he runs stays there, save after save, beside what he changes",
              k.get("features") == {"voice": False} and k.get("escapeStop") is False and k.get("volume") == 1.6 and "talkKey" not in k, r.stderr[-300:] or str(k))
        check("...it holds from the next start on, not in what runs now", o.get("running") == {"escapeStop": True} and o["next"].get("features") == {"voice": False}, str(o.get("running")))
        check("...a second change by hand is kept too, one he makes himself after it is his, and a file that cannot be read loses none of it",
              o.get("again") is True and o.get("pressed") is True and o.get("broken", {}).get("features") == {"voice": False}, str(o))

    # a worktree borrows the real venv's packages but can never point the real venv at itself
    with tempfile.TemporaryDirectory() as t:
        real = os.path.join(t, "real-venv"); sp = os.path.join(real, "Lib", "site-packages"); os.makedirs(sp)
        wt = os.path.join(t, "wt"); os.makedirs(os.path.join(wt, "app", "core", "engine", "settings"))
        subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(wt, "venv"), real], capture_output=True)
        env = dict(os.environ, NOTSKYNET_ROOT=wt, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
        subprocess.run([sys.executable, "-c", "import notskynet_paths as P; P.install()"], env=env, capture_output=True, timeout=60)
        check("a linked venv is never pointed at a worktree", not os.path.exists(os.path.join(sp, "notskynet.pth")), "")
        subprocess.run(["cmd", "/c", "rmdir", os.path.join(wt, "venv")], capture_output=True)
    src = open(os.path.join(ROOT, "app", "core", "evolve", "change.py"), encoding="utf-8").read()
    check("a worktree gets a venv of its own, not a link to the real one", "def own_venv" in src and '"venv"' not in src.split("LINKED =")[1].split("\n")[0], "")
