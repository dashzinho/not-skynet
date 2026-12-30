"""Where a shell line writes: each of its commands is read by itself, in the folder it would run in, and the files it would make,
change or remove are named. (30 Dec 2026: the gate looked for a word such as "rm" anywhere in a line that names the product. So a
text that only says "touch" was refused, and a write by a command standing in the product, or by a git with options, was not.)

It answers for lines it can cut where the shell cuts them (changegate.py, _commands); the rest is judged there, more strictly."""
import os, re

LAST = {"cp", "copy", "install", "rsync", "copy-item", "cpi", "ln"}                       # writes to the last file it names
BOTH = {"mv", "move", "move-item", "mi", "rename-item", "rni", "ren", "rename"}           # ...and takes the others away
EACH = {"rm", "del", "erase", "rmdir", "rd", "touch", "tee", "truncate", "mkdir", "md", "unlink", "remove-item", "ri", "new-item", "ni", "set-content", "sc",
        "add-content", "ac", "out-file", "clear-content", "clc", "shred", "chmod", "tee-object"}
SECOND = {"robocopy", "xcopy"}
PACK = {"npm", "pnpm", "yarn"}
WRAP = {"sudo", "time", "nohup", "command", "exec", "env", "do", "then", "else", "if", "while", "!", "{", "start", "call", "nice"}
SHELLS = {"bash", "sh", "zsh", "cmd", "powershell", "pwsh"}
# what git only looks with; any other verb changes a repository. ("push" sends it elsewhere: other rules ask about that)
LOOKS = {"status", "log", "diff", "show", "rev-parse", "ls-files", "ls-tree", "ls-remote", "grep", "blame", "describe", "cat-file", "shortlog", "reflog", "rev-list",
         "merge-base", "fetch", "help", "version", "name-rev", "for-each-ref", "var", "count-objects", "check-ignore", "whatchanged", "remote", "push", "archive", "config", ""}
VALUED = {"-value", "-encoding", "-itemtype", "-filter", "-include", "-exclude", "-m", "--mode", "-t", "--message"}


def _words(p):
    """[(word, was it in quotes)] and the targets of its redirects."""
    out, to, i, wants = [], [], 0, False
    for m in re.finditer(r"""\s*(?:(\d*>{1,2}|\*>{1,2}|<)|((?:"[^"]*"|'[^']*'|[^\s"'<>])+))""", p):
        if m[1]:
            wants = ">" if ">" in m[1] else "<"
            continue
        raw = m[2]
        if raw.startswith("#") and not wants:
            break
        w = re.sub(r"""["']""", "", raw)
        if wants:
            to += [w] if wants == ">" else []
            wants = False
        else:
            out.append((w, raw[:1] in "\"'"))
    return out, to


def _at(path, cwd):
    """The whole path of a word, forward slashes; None when nobody can say."""
    p = os.path.expandvars(os.path.expanduser(re.sub(r"(?i)^(?:\$home|\$env:userprofile|%userprofile%)(?=[\\/]|$)", "~", path))).replace("\\", "/")
    p = re.sub(r"^/([A-Za-z])(?=/|$)", r"\1:", p)
    if re.match(r"[A-Za-z]:$", p):
        p += "/"
    if not re.match(r"[A-Za-z]:/|/", p):
        if cwd is None or p.startswith("$"):
            return None
        p = cwd + "/" + p
    return os.path.normpath(p).replace("\\", "/")


def lands(line, cut, inside, cwd=None, changes=None):
    """Does one of the commands of a line write inside? cut: line -> its commands, or None (not sure where they end).
    inside(path) says what is. changes(path of a script, its words) says whether running it changes it too.
    True, False, or None: not sure."""
    def go(line, cwd, deep):
        parts = cut(line)
        if parts is None or deep > 3:
            return None
        known, sure = {}, True
        for p in parts:
            for k in sorted(known, key=len, reverse=True):
                p = re.sub(r"(?i)\$" + re.escape(k) + r"(?!\w)", lambda _m, k=k: known[k], p)
            if m := re.match(r"""^\s*(?:export\s+|set\s+)?\$?(\w+)\s*=\s*("[^"]*"|'[^']*'|[^\s"']*)\s*$""", p):
                known[m[1]] = m[2].strip("\"'")
                continue
            words, to = _words(p.strip().lstrip("&").strip())
            if any(inside(_at(t, cwd)) for t in to):
                return True
            while words and (re.match(r"\w+=", words[0][0]) and not words[0][1] or words[0][0].lower() in WRAP):
                words = words[1:]
            if not words:
                continue
            verb = re.sub(r"\.(?:exe|cmd|bat)$", "", re.split(r"[\\/]", words[0][0])[-1].lower())
            args = [w for w, _q in words[1:]]
            names, skip = [], False
            for a in args:                                # (what is a file, as far as its place says)
                if skip:
                    skip = False
                elif a.lower() in VALUED:
                    skip = True
                elif not re.match(r"-|/[a-z?]{1,2}$", a.lower()):
                    names.append(a)
            into = lambda *flags: [args[i + 1] for i, a in enumerate(args[:-1]) if a.lower() in flags or a in flags]
            hit = lambda xs: any(inside(_at(x, cwd)) for x in xs)
            unknown = any(a.startswith("$") for a in names)
            here = inside(cwd)
            if verb in ("cd", "pushd", "set-location", "push-location", "sl", "chdir"):
                if names:
                    cwd = _at(names[-1], cwd)
            elif verb == "popd" or verb == "pop-location":
                cwd = None
            elif verb == "git":
                at, i = cwd, 0
                while i < len(args) and args[i].startswith("-"):
                    a = args[i]
                    if a in ("-C", "--git-dir", "--work-tree", "-c", "--namespace"):
                        if a != "-c" and i + 1 < len(args):
                            at = _at(args[i + 1], at)
                        i += 1
                    elif m := re.match(r"--(?:git-dir|work-tree)=(.*)", a):
                        at = _at(m[1], at)
                    i += 1
                v, rest = (args[i].lower() if i < len(args) else ""), args[i + 1:]
                plain = [x for x in rest if not x.startswith("-")]
                looks = v in LOOKS or v == "worktree" and plain[:1] in ([], ["list"]) or v == "stash" and plain[:1] in (["list"], ["show"])
                if v in ("branch", "tag"):                # (without a name, or asked to list, they only look)
                    looks = not plain or any(x in ("-l", "--list", "--contains", "--merged", "--no-merged", "--points-at") for x in rest)
                if v == "config":                         # (reading a setting names one thing, or says so)
                    looks = len(plain) < 2 or any(x.startswith(("--get", "-l", "--list")) for x in rest)
                if not looks and inside(at):
                    return True
            elif verb in LAST:
                goal = into("-t", "--target-directory", "-destination")
                if hit(goal or names[-1:]):
                    return True
            elif verb in SECOND:
                if hit(names[1:2]):
                    return True
            elif verb in BOTH:
                if hit(names + into("-destination", "-path", "-literalpath")):
                    return True
            elif verb in EACH:
                if hit(names):
                    return True
                sure = sure and not unknown
            elif verb in ("sed", "perl"):
                if any(re.match(r"-[A-Za-z]*i|--in-place", a) for a in args) and hit(names if any(a in ("-e", "-f", "--expression") for a in args) else names[1:] or names):
                    return True
            elif verb in ("curl", "wget", "tar", "unzip", "expand-archive", "patch", "7z", "iwr", "invoke-webrequest"):
                goal = into("-o", "--output", "--output-dir", "-P", "--directory-prefix", "-destinationpath", "-outfile") if verb not in ("tar", "patch", "unzip") else into("-C", "-d", "--directory")
                bare = here and not goal and (verb == "patch" or verb in ("unzip", "expand-archive", "7z") or verb == "wget" or verb == "curl" and any(re.match(r"-[a-zA-Z]*O|--remote-name", a) for a in args)
                                              or verb == "tar" and any(re.match(r"-?[a-z]*x", a) for a in args[:1]))
                if hit(goal) or bare or verb == "patch" and hit(names):
                    return True
            elif verb in PACK:
                if any(a in ("install", "i", "ci", "add", "remove", "uninstall", "update", "up", "link") for a in args[:3]) and (here or hit(into("--prefix", "-C", "--dir"))):
                    return True
            elif verb in SHELLS:
                for i, a in enumerate(args):              # (a shell in the shell: its own line)
                    if a.lower() in ("-c", "/c", "-command", "-lc", "/k") and i + 1 < len(args):
                        got = go(" ".join(args[i + 1:]) if verb != "bash" else args[i + 1], cwd, deep + 1)
                        if got:
                            return True
                        sure = sure and got is not None
                        break
            elif verb in ("xargs", "find", "for", "foreach", "foreach-object", "%"):
                # (what they are handed is not in the line: with the product anywhere in it, a write there is one in it)
                if (here or hit([w for x in parts for w, _q in _words(x)[0][1:]])) and any(
                        re.split(r"[\\/]", a)[-1].lower() in EACH | BOTH | LAST or a == "-delete" for a in args):
                    return True
            elif verb == "uv" or re.match(r"(?:python[\w.]*|py)$", verb):
                if verb == "uv":
                    args = args[1:]
                script = next((i for i, a in enumerate(args) if not a.startswith("-") and args[i - 1:i] not in (["-X"], ["-W"]) and not re.match(r"(?i)python[\w.]*$", a)), None)
                if script is not None and "-m" in args[:script] and args[script] in ("change", "fixguard"):
                    args[script] = "/app/core/evolve/" + args[script] + ".py"
                if script is not None and "-c" not in args[:script] and changes and changes(_at(args[script], cwd) or args[script].replace("\\", "/"), args[script + 1:]):
                    return True
        return False if sure else None
    return go(line, cwd, 0)
