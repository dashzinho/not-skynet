"""What Assistant made or downloaded himself, so he may delete exactly that without asking (and nothing else).

    created.py register PATH [PATH ...]   right after making a folder or after a browser download completes
    created.py list
    created.py scratch                    prints the scratch folder (TEMP/assistant-work), made if missing

The list is kept in the instance's state (created.json). Only paths made in the last day can be registered, and never
the home folder, a drive, his brain or config, or a folder that holds any of them: an old file of his cannot be
passed off as Assistant's own. The guard (app/core/engine/guard/guard.py) lets a plain delete through only when every target lies in a
registered path or a scratch folder (see deletable())."""
import json, os, re, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import notskynet_paths as P  # noqa: E402

FRESH = 24 * 3600
DELETE_VERBS = {"rm", "del", "erase", "rmdir", "rd", "remove-item", "ri"}


def _real(p):
    return os.path.normcase(os.path.realpath(os.path.abspath(p)))


def manifest():
    return P.data("created.json")


def scratch_dirs():
    return [_real(os.path.join(tempfile.gettempdir(), "assistant-work")), _real(os.path.join(P.STATE, "tmp"))]


def _protected():
    return [_real(x) for x in (os.path.expanduser("~"), P.BRAIN, P.SHARED_HOME or P.BRAIN, P.CONFIG, P.HOME_DIR, P.ROOT, *P.BRAIN_ROOTS, *P.BRAIN_SETS)]


def _under(q, base):
    return q == base or q.startswith(base.rstrip("\\/") + os.sep)


def load():
    try:
        with open(manifest(), encoding="utf-8") as f:
            v = json.load(f)
        return [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
    except Exception:
        return []


def register(path):
    """-> (ok, message)"""
    if re.search(r"[*?\[\]]", path) or ".." in re.split(r"[\\/]", path):
        return False, "no wildcards or '..' in a path to register"
    if not os.path.isabs(os.path.expanduser(path)):
        return False, "give the full path"
    q = _real(os.path.expanduser(path))
    if not os.path.exists(q):
        return False, "it does not exist"
    if os.path.dirname(q) == q:
        return False, "a whole drive cannot be registered"
    if any(_under(k, q) for k in _protected()) or _under(q, _real(P.BRAIN)) or _under(q, _real(P.SHARED_HOME or P.BRAIN)) or _under(q, _real(P.CONFIG)) \
            or any(_under(q, _real(d)) for d in (*P.BRAIN_ROOTS, *P.BRAIN_SETS)) and not any(_under(q, _real(d)) for d in P.BRAIN_OPEN):
        return False, "that is (or holds) the home folder, the product or his brain/config"
    st = os.stat(q)
    made = getattr(st, "st_birthtime", None) or (st.st_ctime if os.name == "nt" else st.st_mtime)
    if time.time() - made > FRESH:
        return False, "it was not made in the last day, so it is not something Assistant just made"
    have = load()
    have = [x for x in have if os.path.exists(x)]
    if q not in have:
        have.append(q)
    os.makedirs(os.path.dirname(manifest()), exist_ok=True)
    with open(manifest(), "w", encoding="utf-8") as f:
        json.dump(have, f, indent=1)
    return True, q


def _tokens(cmd):
    return [a or b or c for a, b, c in re.findall(r'"([^"]*)"|\'([^\']*)\'|(\S+)', cmd)]


def deletable(cmd):
    """True only when cmd is one plain delete whose every target is in a registered path or a scratch folder."""
    c = re.sub(r"#\s*assistant-confirmed\s*$", "", cmd).strip()
    if not c or re.search(r"[;&|<>`\n]|\$|%\w+%", c):
        return False
    t = _tokens(c)
    if not t or t[0].lower() not in DELETE_VERBS:
        return False
    cmdstyle = t[0].lower() in ("del", "erase", "rmdir", "rd")
    allowed = load() + scratch_dirs()
    targets = []
    for a in t[1:]:
        if a.startswith("-") and not targets:
            continue                                     # -rf, -Recurse, -Force, -LiteralPath
        if a.startswith("-"):
            if re.fullmatch(r"-\w+", a):
                continue
            return False
        if cmdstyle and re.fullmatch(r"/[a-zA-Z]", a):
            continue                                     # /s /q
        targets.append(a)
    if not targets:
        return False
    for a in targets:
        if re.search(r"[*?\[\]]", a) or ".." in re.split(r"[\\/]", a) or a.startswith("~") and not re.match(r"~[\\/]", a):
            return False
        a = os.path.expanduser(a)
        a = re.sub(r"^/([a-zA-Z])/", r"\1:/", a)
        if not re.match(r"[a-zA-Z]:[\\/]", a):
            return False                                 # full paths only
        q = _real(a)
        if any(_under(k, q) for k in _protected()):
            return False
        if not any(_under(q, base) and q != base or q == base and base not in scratch_dirs() for base in allowed):
            return False
    return True


def main(argv):
    if len(argv) >= 2 and argv[0] == "register":
        bad = 0
        for p in argv[1:]:
            ok, msg = register(p)
            print(("registered " if ok else f"not registered {p}: ") + msg)
            bad += not ok
        return 1 if bad else 0
    if argv[:1] == ["list"]:
        print("\n".join(load()) or "(none)")
        return 0
    if argv[:1] == ["scratch"]:
        d = scratch_dirs()[0]
        os.makedirs(d, exist_ok=True)
        print(d)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
