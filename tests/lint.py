"""A small static check with nothing to install: every name a Python file reads is bound somewhere in that file
(an import, an assignment, a def, an argument) or is a builtin. Scope is ignored on purpose: that misses a few real
mistakes and reports no false ones, and it catches the common ones (a missing import, a renamed variable, a typo)
before they are met at run time, in a branch that is rarely taken.

    lint.py [paths...]      prints file:line: name, one per finding; exit code 1 if there are any
    import lint; lint.undefined(path) -> [(line, name)]"""
import ast, builtins, glob, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KNOWN = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__builtins__", "__spec__", "__package__", "__path__", "__class__", "WindowsError"}


def undefined(path):
    try:
        tree = ast.parse(open(path, encoding="utf-8-sig").read(), path)
    except (SyntaxError, OSError, ValueError):
        return []                                  # (whether it parses is checked elsewhere)
    bound, star = set(KNOWN), False
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(n.name)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            a = n.args
            for x in a.posonlyargs + a.args + a.kwonlyargs + [y for y in (a.vararg, a.kwarg) if y]:
                bound.add(x.arg)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for al in n.names:
                if al.name == "*":
                    star = True
                bound.add((al.asname or al.name).split(".")[0])
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            bound.add(n.id)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            bound.update(n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            bound.add(n.name)
        elif isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name:
            bound.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            bound.add(n.rest)
        elif hasattr(ast, "TypeAlias") and isinstance(n, ast.TypeAlias):
            bound.add(n.name.id)
    if star:
        return []
    out = sorted({(n.lineno, n.id) for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in bound})
    return out


def files(paths=None):
    if paths:
        return [p for p in paths if p.endswith(".py")]
    out = []
    for top in ("app", "tests", "starter"):
        out += [p for p in glob.glob(os.path.join(ROOT, top, "**", "*.py"), recursive=True) if "node_modules" not in p and f"{os.sep}venv{os.sep}" not in p and "__pycache__" not in p]
    return sorted(out)


def main(a):
    bad = 0
    for f in files(a):
        for line, name in undefined(f):
            bad += 1
            print(f"{os.path.relpath(f, ROOT)}:{line}: {name} is never defined")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
