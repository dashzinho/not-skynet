"""Which sends in a piece of code certainly stay on this PC (used by guard_code.py, before it says "send data out").

25 Dec 2026: a player's tool that sets up its own server on 127.0.0.1 and reads a catalogue on the web was "sending data
out of this PC" at every command, "pause" too: any web address in the file counted, not the one the data went to.

    without_local_sends(code)   # the code with the name of each such call taken out, so that only the others are found

Only what is certain is taken out: a urllib call whose address is written there, or is a name given one value in the
whole file, with a "/" written right after the port. One send that is not certain, and nothing is taken out."""
import ast
import re

HERE = re.compile(r"http://(?:127\.0\.0\.1|localhost|\[::1\])(?::\d{1,5})?", re.I)
# other ways out, or ways to change a name unseen: with one of these in it, a file is judged as a whole, as before
OTHER_WAY = re.compile(r"\bhttp\.client\b|\bsocket\b|\bwebsockets?\b|\brequests\b|\bhttpx\b|\baiohttp\b|\burllib3\b|\b(?:ftp|smtp|telnet)lib\b|\bcurl\b|\bwget\b|"
                       r"Invoke-(?:WebRequest|RestMethod)|\.data\s*=(?!=)|\.method\s*=(?!=)|\.full_url\b|\bset_proxy\b|\bProxyHandler\b|"
                       r"\bsetattr\s*\(|\bexec\s*\(|\beval\s*\(|\bvars\s*\(|\blocals\s*\(|__dict__|\bimport\s*\*", re.I)


def _text(n):
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


def _names(nodes):
    """How often each name is given a value, anywhere in the file."""
    bound = {}
    for n in nodes:
        x = None
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            x = n.id
        elif isinstance(n, ast.arg):
            x = n.arg
        elif isinstance(n, ast.alias):
            x = (n.asname or n.name).split(".")[0]
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler, ast.MatchAs, ast.MatchStar)):
            x = n.name
        elif isinstance(n, ast.MatchMapping):
            x = n.rest
        if x:
            bound[x] = bound.get(x, 0) + 1
    return bound


def _globals_only_read(nodes):
    """globals()["name"] that is read changes nothing; globals used in any other way might."""
    read = {id(n.value) for n in nodes if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load) and isinstance(n.slice, ast.Constant)}
    named = [n for n in nodes if isinstance(n, ast.Name) and n.id == "globals"]
    calls = [n for n in nodes if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "globals"]
    return len(named) == len(calls) and all(id(c) in read for c in calls)


def _stays(n, fixed):
    """This address is certainly this PC. fixed: names that hold one written address of this PC, and nothing else."""
    if _text(n) is not None:
        m = HERE.match(n.value)
        return bool(m) and n.value[m.end():][:1] in ("", "/")
    if isinstance(n, ast.JoinedStr) and n.values:
        first = n.values[0]
        if _text(first) is not None:                 # the "/" is written, before anything that is put in
            m = HERE.match(first.value)
            return bool(m) and first.value[m.end():][:1] == "/"
        if not isinstance(first, ast.FormattedValue) or first.conversion != -1 or first.format_spec is not None:
            return False
        name, after = first.value, _text(n.values[1]) if len(n.values) > 1 else "/"
    elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        name, after = n.left, _text(n.right)
    else:
        name, after = n, "/"
    return isinstance(name, ast.Name) and name.id in fixed and (after or "").startswith("/")


def without_local_sends(code):
    if OTHER_WAY.search(code):
        return code
    code = code.replace("\r\n", "\n").replace("\r", "\n")
    try:
        tree = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return code
    nodes = list(ast.walk(tree))
    if not _globals_only_read(nodes):
        return code
    bound = _names(nodes)
    fixed = {n.targets[0].id for n in tree.body if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
             and bound.get(n.targets[0].id) == 1 and HERE.fullmatch(_text(n.value) or "")}
    lines = [x.encode("utf-8") for x in code.split("\n")]
    for n in nodes:
        if not isinstance(n, ast.Call):
            continue
        f = n.func
        if (f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else "") not in ("Request", "urlopen"):
            continue
        if len(n.args) < 2 and not any(k.arg in (None, "data", "method") for k in n.keywords) and not any(isinstance(a, ast.Starred) for a in n.args):
            continue                                 # it only reads
        if not n.args or not _stays(n.args[0], fixed) or f.lineno != f.end_lineno:
            return code
        x = lines[f.lineno - 1]                      # (only the name of the call: a send among its arguments is still seen)
        lines[f.lineno - 1] = x[:f.col_offset] + b" " * (f.end_col_offset - f.col_offset) + x[f.end_col_offset:]
    return b"\n".join(lines).decode("utf-8", "replace")
