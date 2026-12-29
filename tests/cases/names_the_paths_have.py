"""26 Dec 2026: every search he made himself in his memory failed for some hours. It asked the paths for a name that only the
app's side of them has (paths.js), on a line no test came by. So: each name a program takes from the paths is there."""
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
import notskynet_paths as P  # noqa: E402


def run(check):
    seen, lost = 0, []
    for top in ("app",):
        for d, dirs, files in os.walk(os.path.join(ROOT, top)):
            dirs[:] = [x for x in dirs if x not in ("node_modules", "__pycache__")]
            for f in files:
                if not f.endswith((".py", ".pyw")):
                    continue
                with open(os.path.join(d, f), encoding="utf-8") as h:
                    text = h.read()
                if not re.search(r"(?m)^\s*import notskynet_paths as P\b|^from search import .*\bP\b", text):
                    continue
                seen += 1
                lost += [f"{f}: P.{n}" for n in sorted(set(re.findall(r"(?<![\w.])P\.([A-Za-z_]\w*)", text))) if not hasattr(P, n)]
    check("each name a program takes from the paths is there", seen > 20 and not lost, f"{seen} programs, " + ", ".join(lost))
