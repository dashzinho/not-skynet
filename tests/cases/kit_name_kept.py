"""21 Nov 2026: the orb imported the shared kit as P, then later set P = ctypes.c_void_p for its window calls. Every
status request then failed quietly, the orb thought the app was down, and it stayed hidden. No file that imports the
kit as P (or appkit as K) may give that name another meaning anywhere."""
import ast, glob, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HOME = os.environ.get("NOTSKYNET_READONLY_HOME") or os.environ.get("NOTSKYNET_HOME") or os.path.join(os.path.expanduser("~"), ".notskynet")   # (read only)


def rebinds(tree, name, module):
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, (ast.Store, ast.Del)):
            out.append(node.lineno)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name:
            out.append(node.lineno)
        elif isinstance(node, ast.arg) and node.arg == name:
            out.append(node.lineno)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                if (a.asname or a.name) == name and not (isinstance(node, ast.Import) and a.name == module):
                    out.append(node.lineno)
    return out


def run(check):
    files = []
    for base in (ROOT, os.path.join(HOME, "self" if os.path.isdir(os.path.join(HOME, "self")) else "brain", "abilities")):
        for ext in ("py", "pyw"):
            files += glob.glob(os.path.join(base, "**", f"*.{ext}"), recursive=True)
    bad = []
    for f in files:
        if any(part in f for part in (os.sep + "venv" + os.sep, "node_modules", "__pycache__", "data.migrated", os.path.join(ROOT, "downloads") + os.sep)):
            continue
        try:
            src = open(f, encoding="utf-8-sig").read()
            tree = ast.parse(src)
        except Exception:
            continue
        for name, module in (("P", "notskynet_paths"), ("K", "appkit")):
            if f"import {module} as {name}" in src:
                lines = rebinds(tree, name, module)
                if lines:
                    bad.append(f"{os.path.relpath(f, ROOT) if f.startswith(ROOT) else f}:{lines[0]} ({name})")
    check("nothing gives the kit's name another meaning", not bad, "; ".join(bad[:5]))
