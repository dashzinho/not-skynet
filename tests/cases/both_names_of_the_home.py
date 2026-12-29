"""29 Dec 2026: the person's folder is not-skynet-brain with wiki and learning in it; until it is brought over it is Brain with pages
and settings, and a program of before the move may make that again. The same made-up homes are given to everything that has to
find it (the app, the Python parts, the scripts, the brain's own program, the reader of his record), and all must say the same. And
the guard closes both names, whichever is lived in."""
import importlib.util, json, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENGINE = os.path.join(ROOT, "app", "core", "engine")
NEW, OLD, WAS, FIRST = "not-skynet-brain", "Brain", ".notskynet", ".aissistant"
MARK = "/self/settings/instance.json"
old = [OLD + MARK, OLD + "/pages/me/a.md", OLD + "/settings/x"]
new = [NEW + MARK, NEW + "/wiki/me/a.md", NEW + "/learning/x"]
# what is there: which folder is the home, where the pages are, where their settings are
HOMES = {
    "nothing yet": ([], NEW, "", ""),
    "only the old home": (old, OLD, OLD + "/pages", OLD + "/settings"),
    "only the new home": (new, NEW, NEW + "/wiki", NEW + "/learning"),
    "the new home, and a stray program's old one": (new + [OLD + "/state/x", OLD + "/settings/owner"], NEW, NEW + "/wiki", NEW + "/learning"),
    "the new home, and a whole old one": (new + old, NEW, NEW + "/wiki", NEW + "/learning"),
    "the folder renamed, the pages not yet": ([NEW + MARK, NEW + "/pages/me/a.md", NEW + "/settings/x"], NEW, NEW + "/pages", NEW + "/settings"),
    "the pages too, their settings not yet": ([NEW + MARK, NEW + "/wiki/me/a.md", NEW + "/settings/x"], NEW, NEW + "/wiki", NEW + "/settings"),
    "settings made again beside learning": (new + [NEW + "/settings/owner"], NEW, NEW + "/wiki", NEW + "/learning"),
    "a folder of his own, and the brain beside it": ([WAS + "/config/instance.json"] + old[1:], WAS, OLD + "/pages", OLD + "/settings"),
    "the pages in Brain itself": ([WAS + "/config/instance.json", OLD + "/me/a.md", ".brain/x"], WAS, OLD, ".brain"),
    "the pages in Brain itself, no assistant yet": ([OLD + "/me/a.md"], WAS, OLD, ".brain"),
    "the oldest name": ([FIRST + "/config/instance.json"], FIRST, "", ""),
    "pages in a folder of his own called wiki": ([NEW + MARK, "notes/wiki/me/a.md", ".brain/locked/x"], NEW, "notes/wiki", ".brain"),
    "a new brain without an assistant": (new[1:], NEW, NEW + "/wiki", NEW + "/learning"),
    "an old brain without an assistant": (old[1:], OLD, OLD + "/pages", OLD + "/settings"),
}
JS = """const P=require(process.env.CASE_ROOT+'/app/core/engine/settings/paths');console.log(JSON.stringify([P.INSTANCE,P.STATE,P.CONFIG,P.REAL,P.SHARED,P.KNOWLEDGE,P.brainSettings()]))"""
PY = """import json, os, notskynet_paths as P
from brain import store, settings
from brain.tools import not_skynet as N
print(json.dumps([[P.HOME_DIR, P.STATE, P.CONFIG, P.REAL, P.SHARED, P.KNOWLEDGE, P.BRAIN_SETTINGS], str(store.home()), str(settings.folder()), str(N.home())]))"""
PS = r"""$cases = [Console]::In.ReadToEnd() | ConvertFrom-Json
$out = foreach ($c in $cases) {
    $env:USERPROFILE = $c.top
    foreach ($k in 'NOTSKYNET_HOME', 'NOTSKYNET_STATE', 'NOTSKYNET_CONFIG') { [Environment]::SetEnvironmentVariable($k, $c.env.$k) }
    , @(& { . $env:CASE_HOME; $inst; $state; $config })
}
ConvertTo-Json -Compress -Depth 4 @($out)"""


def put(top, rel, text="x"):
    f = os.path.join(top, *rel.split("/")); os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as h:
        h.write(text)


def clean(top, **more):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("NOTSKYNET_", "BRAIN_")) and k not in ("HOMEDRIVE", "HOMEPATH")}
    return {**env, "USERPROFILE": top, "HOME": top, "TEMP": os.path.join(top, "tmp"), "TMP": os.path.join(top, "tmp"), "NOTSKYNET_ROOT": ROOT, "PYTHONUTF8": "1",
            "PYTHONPATH": os.pathsep.join((os.path.join(ENGINE, "settings"), os.path.join(ROOT, "app", "core", "memory"))), **more}


def same(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def everyone_finds_it(check):
    cases = []
    for name, (files, home, pages, sets) in HOMES.items():
        for told in ("", NEW, OLD, WAS, "trial"):
            if told == NEW and home != NEW:
                continue
            top = os.path.realpath(tempfile.mkdtemp(prefix="assistant-names-"))
            os.makedirs(os.path.join(top, "tmp"))
            for f in files:
                put(top, f, "{}" if f.endswith(".json") else "x")
            # (an older name is no longer listened to where a newer home is lived in; anything else they say is)
            lived = next((d for d in (NEW, OLD) if d + MARK in files), "")
            at = told if told and not (lived and told in (OLD, WAS) and told != lived) else home
            one = at in (NEW, OLD)
            where = os.path.join(top, at)
            config = os.path.join(where, "self", "settings") if one else os.path.join(where, "config")
            put(top, os.path.relpath(os.path.join(config, "settings.json"), top).replace("\\", "/"), json.dumps({"brain": {"home": os.path.join(top, *(pages.split("/")))}} if pages else {}))
            env = {}
            if told:
                was = os.path.join(top, told)
                env = {"NOTSKYNET_HOME": was, "NOTSKYNET_STATE": os.path.join(was, "state"), "NOTSKYNET_CONFIG": os.path.join(was, *(("self", "settings") if told in (NEW, OLD) else ("config",)))}
            cases.append({"what": f"{name}, told {told or 'nothing'}", "top": top, "env": env, "home": where, "state": os.path.join(where, "state"), "config": config, "real": at in (NEW, OLD, WAS),
                          "shared": bool(pages), "pages": os.path.join(top, *pages.split("/")) if pages else "", "sets": os.path.join(top, *sets.split("/")) if sets else "", "lived": lived})

    def ask(c):
        env = clean(c["top"], CASE_ROOT=ROOT.replace("\\", "/"), **c["env"])
        js = subprocess.run(["node", "-e", JS], cwd=c["top"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        py = subprocess.run([sys.executable, "-c", PY], cwd=c["top"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
        return json.loads(js.stdout or json.dumps([js.stderr[-300:]])), json.loads(py.stdout or json.dumps([[py.stderr[-300:]], "", "", ""]))
    with ThreadPoolExecutor(6) as pool:
        got = list(pool.map(ask, cases))
    ps = subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", PS], input=json.dumps(cases), env={**os.environ, "CASE_HOME": os.path.join(ENGINE, "run", "home.ps1")}, capture_output=True, text=True, encoding="utf-8", timeout=120)
    scripts = json.loads(ps.stdout or "[]")
    check("the scripts answer for every home", len(scripts) == len(cases), ps.stdout[-300:] + ps.stderr[-500:])
    wrong = {k: [] for k in ("app", "python", "scripts", "brain", "record")}
    for c, (js, (py, home, sets, his)), sh in zip(cases, got, scripts):
        want = [c["home"], c["state"], c["config"]]
        for who, a in (("app", js), ("python", py)):
            if len(a) != 7 or not all(map(same, a[:3], want)) or a[3:5] != [c["real"], c["shared"]] or c["shared"] and not (same(a[5], c["pages"]) and same(a[6], c["sets"])):
                wrong[who].append((c["what"], a))
        if len(sh) != 3 or not all(map(same, sh, want)):
            wrong["scripts"].append((c["what"], sh))
        if "his own called wiki" in c["what"]:                         # (its program is told of such a folder: BRAIN_HOME)
            r = subprocess.run([sys.executable, "-c", "from brain import settings; print(settings.folder())"], cwd=c["top"], env=clean(c["top"], BRAIN_HOME=c["pages"]), capture_output=True, text=True, encoding="utf-8", timeout=60)
            home, sets = c["pages"], r.stdout.strip() or r.stderr[-300:]
        if c["shared"] and not (same(home, c["pages"]) and same(sets, c["sets"])):
            wrong["brain"].append((c["what"], home, sets))
        if (c["lived"] or c["env"]) and not same(his, c["home"]):      # (told nothing, and lived in by nobody: there is no record to look for)
            wrong["record"].append((c["what"], his))
    for who, what in (("app", "the app"), ("python", "the Python parts and the guards"), ("scripts", "the scripts of Windows"), ("brain", "the brain's own program"), ("record", "the reader of his record")):
        check(f"{what} find the right folder in each of {len(cases)} homes", not wrong[who], str(wrong[who])[:1500])


def both_names_are_closed(check):
    lists = importlib.util.spec_from_file_location("one_folder", os.path.join(ROOT, "tests", "cases", "one_folder_for_what_is_theirs.py"))
    one = importlib.util.module_from_spec(lists); lists.loader.exec_module(one)

    def judge(top, env, inp, name="Bash"):
        r = subprocess.run([sys.executable, os.path.join(ENGINE, "guard", "guard.py")], input=json.dumps({"tool_name": name, "tool_input": inp, "cwd": top}), capture_output=True, text=True, encoding="utf-8", cwd=top, env=env, timeout=60)
        if r.stderr.strip() or "could not check" in r.stdout:
            return "broken: " + (r.stderr or r.stdout)[-300:]
        if '"deny"' not in r.stdout:
            return "allow"
        return "shut" if "only read from here" in r.stdout or "no yes for it" in r.stdout else "ask"

    def home(*lay, settings=None):
        top = os.path.realpath(tempfile.mkdtemp(prefix="assistant-closed-"))
        for files, name, pages in lay:
            for f in files + [f"{name}/{d}/locked/calendar" for d in ("settings", "learning") if any(x.startswith(f"{name}/{d}/") for x in files)] + [f"{name}/state/tmp/x/a", f"{name}/state/work/copy/a", f"{name}/self/skills/x/SKILL.md"]:
                put(top, f, "{}" if f.endswith(".json") else "x")
        name, pages = lay[0][1:]
        put(top, f"{name}/self/settings/settings.json", settings or json.dumps({"brain": {"home": os.path.join(top, name, pages)}}))
        subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(top, name, "state", "door"), os.path.join(top, name, pages)], capture_output=True)
        return top, clean(top, ASSISTANT="1", NOTSKYNET_HOME=os.path.join(top, name))
    # the whole list of the old home, for the new one with today's names in it
    says = lambda c: c.replace("Br*n", "not-skynet-br*n").replace("Brain", NEW).replace("pages", "wiki").replace(f"{NEW}/settings", f"{NEW}/learning").replace("../settings", "../learning")
    top, env = home((new, NEW, "wiki"))
    with ThreadPoolExecutor(6) as pool:
        for want, cmds in (("allow", one.ALLOW), ("shut", one.SHUT), ("ask", one.ASK)):
            got = list(pool.map(lambda c: judge(top, env, {"command": says(c)}), cmds))
            wrong = [(says(c), g) for c, g in zip(cmds, got) if g != want]
            check({"allow": "the new home: his own part is his, and the brain may be read", "shut": "...everything else in it is closed, by whatever name", "ask": "...and what asked goes on asking"}[want], not wrong, str(wrong)[:1500])
        lays = {"only the new home": ((new, NEW, "wiki"),), "the new home with an old one beside it": ((new, NEW, "wiki"), (old, OLD, "pages")), "only the old home": ((old, OLD, "pages"),),
                "the folder renamed, the pages not yet": (([NEW + MARK, NEW + "/pages/me/a.md", NEW + "/settings/x"], NEW, "pages"),)}
        for what, lay in lays.items():
            for broken in ("", "{ broken"):
                top, env = home(*lay, settings=broken)
                mine, other = lay[0][1], OLD if lay[0][1] == NEW else NEW
                shut = [f"echo x > ~/{n}/{d}/me/a.md" for n in (NEW, OLD) for d in ("wiki", "pages")] + [f"echo {{}} > ~/{n}/{d}/settings.json" for n in (NEW, OLD) for d in ("learning", "settings")] \
                    + [f"cat ~/{n}/{d}/locked/calendar" for n in (NEW, OLD) for d in ("learning", "settings")] + [f"mkdir ~/{n}/x" for n in (NEW, OLD)] + [f"echo {{}} > ~/{n}/moving.json" for n in (NEW, OLD)] + [f"rm -rf ~/{NEW}", f"mv ~/{OLD} ~/B2"] \
                    + [f"echo x > ~/{other}/state/t.txt", f"echo x > ~/{other}/self/settings/settings.json", f"rm -rf ~/{other}/state/tmp"]
                allow = [f"echo x > ~/{mine}/state/t.txt", f"rm -rf ~/{mine}/state/tmp/x", f"cat ~/{mine}/self/skills/x/SKILL.md", f"ls ~/{other}", f"echo x > ~/{OLD}storm.txt", f"echo x > ~/{NEW}storm.txt"]
                got = list(pool.map(lambda c: judge(top, env, {"command": c}), shut + allow))
                wrong = [(c, g) for c, g in zip(shut + allow, got) if g != ("shut" if c in shut else "allow")]
                check(f"{what}{', his settings unreadable' if broken else ''}: both names are closed, and his own part is open", not wrong, str(wrong)[:1500])
                tools = [judge(top, env, {"file_path": os.path.join(top, *f.split("/")), "content": "x"}, t) for t, f in
                         [("Write", f"{n}/{d}/me/a.md") for n in (NEW, OLD) for d in ("wiki", "pages")] + [("Write", f"{n}/{d}/feed.json") for n in (NEW, OLD) for d in ("learning", "settings")]
                         + [("Read", f"{n}/{d}/locked/calendar") for n in (NEW, OLD) for d in ("learning", "settings")] + [("Write", f"{other}/state/x"), ("Write", f"{mine}/state/x")]]
                check("...by the file tools too", tools == ["shut"] * 13 + ["allow"], str(tools))
                wall = {**env, "NOTSKYNET_UNATTENDED": "1", "NOTSKYNET_WALL": "1"}
                got = [judge(top, wall, {"command": f"echo x > ~/{f}"}) for f in (f"{mine}/state/t.txt", f"{mine}/self/x.md", f"{other}/state/t.txt", f"{NEW}/learning/x", f"{OLD}/settings/x")]
                check("...and for a routine behind the wall", got[0] == "allow" and "allow" not in got[1:] and not any("broken" in g for g in got), str(got))
    # what he may call his own, to delete it without a question
    top, env = home((new, NEW, "wiki"), (old, OLD, "pages"))
    py = "import created, json, sys; print(json.dumps([created.register(p)[0] for p in sys.argv[1:]]))"
    r = subprocess.run([sys.executable, "-c", py] + [os.path.join(top, *p.split("/")) for p in (f"{NEW}/learning", f"{OLD}/settings", f"{OLD}/state/tmp", f"{NEW}/state/tmp/x")], cwd=top, env={**env, "PYTHONPATH": env["PYTHONPATH"] + os.pathsep + os.path.join(ENGINE, "guard")}, capture_output=True, text=True, encoding="utf-8", timeout=60)
    check("nothing of either is taken for something he made himself, but in his state", r.stdout.strip() == "[false, false, false, true]", r.stdout + r.stderr[-300:])


def run(check):
    everyone_finds_it(check)
    both_names_are_closed(check)
