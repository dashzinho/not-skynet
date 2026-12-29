"""22 Dec 2026, code review: the start-up check of the safety files (engine/guard/guardcheck.js) goes by a list written by hand,
and files split off the guard later were never put on it: what a turn read from outside (guard_trust.py), the guard's own
records (guard_records.py), timed mails (mailtimer.py) and what he made himself (created.py) could be changed with
nothing said. Here the list is held against what the guards really import."""
import ast, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOOKS = ["app/core/engine/guard/guard.py", "app/core/engine/guard/guard_send.py", "app/core/engine/guard/changegate.py", "app/features/models/codex/guard.py"]      # what the harnesses start


def imports(rel, where):
    names = set()
    for n in ast.walk(ast.parse(open(os.path.join(ROOT, rel), encoding="utf-8").read())):
        if isinstance(n, ast.Import):
            names |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom):
            names |= {(n.module or "").split(".")[0]} | {a.name for a in n.names}
    return [where[n] for n in names if n in where]


def run(check):
    where = {}
    for d in ("app/core/mind", "app/core/engine/run", "app/core/engine/guard", "app/core/engine/plugs", "app/core/engine/settings", "app/core/evolve"):
        for f in os.listdir(os.path.join(ROOT, d)):
            if f.endswith(".py"):
                where[f[:-3]] = f"{d}/{f}"
    seen, todo = set(), list(HOOKS)
    while todo:
        f = todo.pop()
        if f not in seen:
            seen.add(f)
            todo += imports(f, where)
    listed = set(re.findall(r"'((?:app|starter)/[^']+)'", open(os.path.join(ROOT, "app", "core", "engine", "guard", "guardcheck.js"), encoding="utf-8").read().split("const FILES = [")[1].split("];")[0]))
    check("the guards' own imports are followed (the walk is not empty)", len(seen) > 12 and "app/core/engine/guard/guard_trust.py" in seen, str(sorted(seen)))
    check("every file a guard decides with is one whose change is noticed at the start", not seen - listed, "not watched: " + ", ".join(sorted(seen - listed)))
    check("...and so is the table that says where the guard's records are", "app/core/engine/settings/layout.json" in listed, "")
    check("...and every name on the list is there (git says nothing of one that is not)", not [f for f in listed if not os.path.exists(os.path.join(ROOT, f))], str([f for f in listed if not os.path.exists(os.path.join(ROOT, f))]))
    src = open(os.path.join(ROOT, "app", "core", "engine", "guard", "guardcheck.js"), encoding="utf-8").read()
    ours = ["app/core/memory/write/write.py", "app/core/memory/write/keys.py", "app/core/memory/write/quote.py", "app/core/memory/brain/__main__.py", "app/core/memory/read/store.py", "app/core/memory/learn/projects.py", "app/core/memory/write/outside.py", *(f"app/core/memory/learn/{n}.py" for n in ("ask", "lookup", "intake")), "app/features/sources"]
    check("...and what decides what may be written in the brain", all(f"'{f}'" in src and os.path.exists(os.path.join(ROOT, f)) for f in ours), "")
