"""Checks that what Assistant changes in his instance is still whole: settings and data files, his instructions and
profile, skills, and the abilities he writes (tools, app CLIs). Used three ways:

- after every edit he makes (app/core/engine/guard/changegate.py): a broken data file or a gutted instructions/profile file is put
  back at once and he is told why; a broken ability or tool is reported to him so he fixes it before using it;
- at start and in the nightly review: `instancecheck.py` checks everything and says what is wrong;
- by the self-test (the rules themselves).

  instancecheck.py [--json]          everything
  instancecheck.py FILE [--json]     one file (what the change gate runs)
  instancecheck.py allow FILE        the next check of FILE accepts a big shrink (he asked for it)
"""
import ast, glob, json, os, py_compile, re, sys, tempfile, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

ABILITIES = os.path.join(P.BRAIN, "abilities")
BACKUPS = os.path.join(P.STATE, "backups", "edits")
ALLOW = os.path.join(P.STATE, "allow-shrink.json")
PROFILE_LIMIT = 12000           # characters (about 3,000 tokens); the session carries up to 14,000 of it

# repair: "restore" = put the previous version back (it is never right to leave it broken);
#         "report"  = tell him (work in progress: a new ability is written over several steps)


def _norm(p):
    return os.path.normcase(os.path.abspath(p))


def inside(p, root):
    p, root = _norm(p), _norm(root)
    return p == root or p.startswith(root + os.sep)


def kind_of(path):
    """What a file is to Assistant: product, settings/data (json), instructions, profile, brain-md, skill, ability,
    raw (never edited), or other."""
    if inside(path, P.ROOT):
        return "product"
    if inside(path, P.RAW):
        return "raw"
    name = os.path.basename(path).lower()
    if inside(path, ABILITIES):
        return "ability"
    if name == "skill.md" and inside(path, P.SKILLS):
        return "skill"
    if _norm(path) == _norm(P.PROMPT):
        return "instructions"
    if _norm(path) == _norm(P.PROFILE):
        return "profile"
    if name.endswith(".json") and (inside(path, P.CONFIG) or inside(path, P.BRAIN)):
        return "json"
    if name.endswith(".md") and inside(path, P.BRAIN):
        return "brain-md"
    return "other"


def protected(path):
    """Worth a copy before he changes it (the change gate keeps one)."""
    return kind_of(path) in ("json", "instructions", "profile", "brain-md", "skill", "ability")


# ---------------------------------------------------------------- one file

def _read(path):
    with open(path, encoding="utf-8-sig") as f:
        return f.read()


def front_matter(text):
    m = re.match(r"\s*---\s*\n(.*?)\n---\s*\n", text, re.S)
    return m.group(1) if m else None


def _allowed(path):
    try:
        with open(ALLOW, encoding="utf-8") as f:
            a = json.load(f)
        until = a.get(_norm(path), 0)
        if until > time.time():
            del a[_norm(path)]
            with open(ALLOW, "w", encoding="utf-8") as f:
                json.dump(a, f)
            return True
    except Exception:
        pass
    return False


def allow(path, minutes=10):
    try:
        with open(ALLOW, encoding="utf-8") as f:
            a = json.load(f)
    except Exception:
        a = {}
    a[_norm(path)] = time.time() + minutes * 60
    os.makedirs(os.path.dirname(ALLOW), exist_ok=True)
    with open(ALLOW, "w", encoding="utf-8") as f:
        json.dump(a, f)


def check_file(path, before=None):
    """Problems with one file as [(repair, message)]; `before` is its previous text when known."""
    k = kind_of(path)
    if k in ("product", "raw", "other"):
        return []
    if not os.path.exists(path):
        if k in ("instructions", "profile"):
            return [("restore", f"{os.path.basename(path)} is gone")]
        return []
    try:
        text = _read(path)
    except Exception as e:
        return [("restore", f"cannot be read ({e})")]
    out = []
    if path.lower().endswith(".json"):
        try:
            data = json.loads(text) if text.strip() else None
            if data is None:
                out.append(("restore", "it is empty: a data file must hold JSON"))
            elif _norm(path) == _norm(P.SETTINGS) and not isinstance(data, dict):
                out.append(("restore", "settings must be one JSON object"))
        except ValueError as e:
            out.append(("restore", f"not valid JSON ({e})"))
        if k == "ability" and not out and os.path.basename(path) == "ability.json":
            out += [("report", m) for m in check_ability(os.path.dirname(path))]
        return out
    if k in ("instructions", "profile"):
        prev = len(before or "")
        if not text.strip():
            out.append(("restore", "it was emptied"))
        elif prev > 400 and len(text) < prev * 0.6 and not _allowed(path):
            out.append(("restore", f"it shrank from {prev} to {len(text)} characters. If the person asked for that, run "
                                   f"PY {os.path.join(P.RUNS, "instancecheck.py").replace(os.sep, "/")} allow \"{path.replace(os.sep, '/')}\" and write it again"))
        if k == "instructions" and "assistant-confirmed" in (before or "") and "assistant-confirmed" not in text:
            out.append(("restore", "the SAFETY rules (ask before risky actions, the assistant-confirmed marker) must stay in the instructions"))
        if k == "profile" and len(text) > PROFILE_LIMIT:
            out.append(("report", f"the profile is {len(text)} characters: condense it below {PROFILE_LIMIT} (details belong in notes)"))
        return out
    if k == "skill" or (k == "ability" and os.path.basename(path).lower() == "skill.md"):
        fm = front_matter(text)
        if fm is None or not re.search(r"(?m)^name:\s*\S", fm) or not re.search(r"(?m)^description:\s*\S", fm):
            out.append(("restore" if k == "skill" and before else "report",
                        "a SKILL.md starts with front matter holding name: and description:"))
        return out
    if k == "ability" and path.lower().endswith((".py", ".pyw")):
        out += [("report", m) for m in check_python(path)]
        return out
    if k == "brain-md" and text.lstrip().startswith("---") and front_matter(text) is None:
        out.append(("report", "its front matter is not closed with ---"))
    if k == "brain-md" and before is None:
        # a new note: is there one about the same thing already? (one fact, one place: caught as it is written,
        # not the next night; only a report, since two related notes can rightly look alike)
        try:
            sys.path.insert(0, P.RECORD)
            import health
            same = health.similar(path, text)
        except Exception:
            same = []
        if same:
            names = ", ".join(f"{r} (word overlap {c})" for r, c, _n in same[:2])
            out.append(("report", f"it looks like a note you already have: {names}. If it is the same subject, put this "
                                  f"into that note and delete this file; if it is a different one, link the two with [[...]]"))
    return out


def check_python(path):
    out = []
    try:
        py_compile.compile(path, cfile=os.path.join(tempfile.gettempdir(), "assistant-check.pyc"), doraise=True)
    except py_compile.PyCompileError as e:
        return [f"{os.path.basename(path)} does not compile: {str(e.msg).strip().splitlines()[-1][:200]}"]
    src = _read(path)
    tree = ast.parse(src)
    for name, module in (("P", "notskynet_paths"), ("K", "appkit")):
        if f"import {module} as {name}" in src:
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Store):
                    out.append(f"{os.path.basename(path)}:{node.lineno} reuses the name {name}, which is the {module} kit")
                    break
    home = os.path.expanduser("~")
    if home.lower() in src.lower():
        out.append(f"{os.path.basename(path)} names the home folder: use %USERPROFILE%/%APPDATA% or notskynet_paths")
    return out


# ---------------------------------------------------------------- one ability

def check_ability(d):
    """Problems with an ability folder (its manifest, tools, skill) as messages."""
    out = []
    try:
        m = json.loads(_read(os.path.join(d, "ability.json")))
    except Exception as e:
        return [f"ability.json: {e}"]
    if not isinstance(m, dict):
        return ["ability.json must be one object"]
    name = m.get("name") or os.path.basename(d)
    if not re.match(r"^[a-z][a-z0-9-]{1,30}$", str(name)):
        out.append(f"name {name!r}: lowercase letters, digits and dashes")
    if os.path.isdir(os.path.join(P.ROOT, "app", "features", "abilities", str(name))) and not m.get("replaces"):
        out.append(f"{name!r} is also a product ability: the personal one wins and hides it (add \"replaces\": true if that is meant)")
    if not str(m.get("description") or "").strip():
        out.append("no description")
    tools = m.get("tools") or []
    if not isinstance(tools, list):
        out.append("tools must be a list of file names")
        tools = []
    for t in tools:
        f = os.path.join(d, str(t))
        if not re.match(r"^[\w.-]+$", str(t)):
            out.append(f"tool {t!r}: a plain file name in the ability's folder")
        elif not os.path.exists(f):
            out.append(f"tool {t} is listed but missing")
        elif f.lower().endswith((".py", ".pyw")):
            out += check_python(f)
    for u in m.get("usage") or []:
        for t in re.findall(r"\{DIR\}/([\w.-]+)", str(u)):
            if t not in tools:
                out.append(f"usage runs {t}, which is not in tools")
    sk = m.get("skill")
    if sk:
        f = os.path.join(d, sk)
        if not os.path.exists(f):
            out.append(f"skill {sk} is missing")
        else:
            fm = front_matter(_read(f))
            if fm is None or "description:" not in fm:
                out.append(f"{sk} needs front matter with name: and description:")
    for kind, word in (("nudges", "a nudge"), ("catchup", "a catchup")):
        for n in m.get(kind) or []:
            run = (n or {}).get("run") or []
            if not run or run[0] not in tools:
                out.append(f"{word} must run one of its tools")
    return out


# ---------------------------------------------------------------- everything

def check_all():
    problems = []
    for f in sorted(glob.glob(os.path.join(P.CONFIG, "*.json")) + glob.glob(os.path.join(P.BRAIN, "*.json")) + glob.glob(os.path.join(P.data("tracking"), "*.json"))):
        problems += [f"{os.path.relpath(f, P.HOME_DIR)}: {m}" for _, m in check_file(f)]
    for f in (P.PROMPT, *([] if P.SHARED else [P.PROFILE])):
        problems += [f"{os.path.relpath(f, P.HOME_DIR)}: {m}" for _, m in check_file(f) if "shrank" not in m]
    for f in glob.glob(os.path.join(P.SKILLS, "*", "SKILL.md")):
        problems += [f"{os.path.relpath(f, P.HOME_DIR)}: {m}" for _, m in check_file(f)]
    for d in sorted(glob.glob(os.path.join(ABILITIES, "*"))):
        if os.path.isdir(d) and not os.path.basename(d).startswith(("_", ".")) and os.path.basename(d) != "__pycache__":
            if not os.path.exists(os.path.join(d, "ability.json")):
                problems.append(f"self/abilities/{os.path.basename(d)}: no ability.json, so it is not loaded")
                continue
            # (one that hides the product's is no broken file: engine/run/instance.js says it once, not at every start)
            problems += [f"self/abilities/{os.path.basename(d)}: {m}" for m in check_ability(d) if "is also a product ability" not in m]
    return problems


def main(a):
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    if a and a[0] == "allow" and len(a) > 1:
        allow(a[1]); print(f"The next change to {os.path.basename(a[1])} may shrink it."); return 0
    if a:
        probs = [m for _, m in check_file(a[0])]
    else:
        probs = check_all()
    if as_json:
        print(json.dumps({"ok": not probs, "problems": probs}, ensure_ascii=False))
    else:
        print("Everything in the instance is whole." if not probs else f"{len(probs)} problems:\n" + "\n".join(f"- {p}" for p in probs))
    return 0 if not probs else 1


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main(sys.argv[1:]))
