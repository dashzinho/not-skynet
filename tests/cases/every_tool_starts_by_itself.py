"""29 Dec 2026: batch.py (several clicks and keys in one go) did not start for some hours: it asked for a module of the engine
before notskynet_paths, which says where the engine's folders are. Whatever asks for one of those asks for that first."""
import ast, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# (these are loaded by a part that has done so)
LOADED_BY = {"consent": "openconv.py", "engines": "sapi.py"}


def imports(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            yield from ((n.lineno, a.name.split(".")[0]) for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            yield n.lineno, n.module.split(".")[0]


def run(check):
    app, where = os.path.join(ROOT, "app"), {}
    for d, ds, fs in os.walk(app):
        ds[:] = [x for x in ds if x not in ("node_modules", "__pycache__", "tests")]
        for f in fs:
            if f.endswith((".py", ".pyw")):
                where.setdefault(os.path.splitext(f)[0], []).append(d)
    kits = os.path.join(app, "features", "abilities", "apps")            # (on the path by itself: notskynet.pth)
    wrong = []
    for name, dirs in where.items():
        if name == "notskynet_paths":
            continue
        for d in dirs:
            path = next(p for p in (os.path.join(d, name + e) for e in (".py", ".pyw")) if os.path.exists(p))
            with open(path, encoding="utf-8-sig") as f:
                found = list(imports(ast.parse(f.read())))
            # (the kit for apps, and any module beside it that does, has asked by then)
            first = min([line for line, m in found if m in ("notskynet_paths", "appkit")
                         or any(x == d and "import notskynet_paths" in open(os.path.join(d, m + ".py"), encoding="utf-8-sig").read() for x in where.get(m, ()) if os.path.exists(os.path.join(x, m + ".py")))] or [10 ** 9])
            for line, m in found:
                homes = where.get(m, [])
                if homes and line < first and d not in homes and kits not in homes and m not in sys.stdlib_module_names \
                        and m not in ("brain", "notskynet_paths") and LOADED_BY.get(m) != os.path.basename(path):
                    wrong.append(f"{os.path.relpath(path, ROOT)}:{line} {m}")
    check("a part that uses the engine's modules asks first where they are", not wrong, str(wrong))
