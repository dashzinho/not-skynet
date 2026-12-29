"""Git Bash (MSYS) turns an argument that begins with "/" into a path under its own folder: "/letter" reaches a program
as "C:/Program Files/Git/letter". For the tools that type what they are given, this gives the written form back."""
import os, re


def typed_args(args, env=os.environ):
    """The arguments as they were written. Only one that begins with Git's own folder, followed by a name that is not
    in it, is changed: "C:/Program Files/Git/bin/bash.exe" is a path somebody means."""
    if not env.get("MSYSTEM") or "MSYS_NO_PATHCONV" in env or env.get("MSYS2_ARG_CONV_EXCL") == "*":
        return args
    at = env.get("EXEPATH") or os.path.dirname(env.get("SHELL") or "")     # (its bin folder, or the one above)
    root = re.sub(r"(?i)/(?:(?:usr|mingw32|mingw64)/bin|bin|cmd)$", "", at.replace("\\", "/").rstrip("/"))
    if not re.match(r"[A-Za-z]:/.", root):
        return args

    def back(a):
        first = re.match(r"/([^\s/:,;\"']+)", a[len(root):]) if a.lower().startswith(root.lower()) else None
        return a[len(root):] if first and not os.path.exists(root + first.group(0)) else a
    return [back(a) for a in args]
