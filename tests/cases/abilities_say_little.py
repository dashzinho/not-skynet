"""23 Dec 2026: the lines about abilities were a fifth of the instructions the mind reads at every start (one ability
took 1,700 characters, the PC's own 7,500), mostly how each option works, which each tool says itself. A usage line now
says when to use a tool, with what call, and the rules the mind must know before it calls; the rest is in the tool's own
help or its skill. And what belongs to one person's copy of an ability is never in the product's."""
import glob, json, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LIMIT = 400                                             # characters of `usage`, all lines together
MORE = {"pc": 5400}                                     # (the screen, the files, Chrome, the terminal: 13 tools and their rules)


def run(check):
    for f in sorted(glob.glob(os.path.join(ROOT, "app", "features", "abilities", "*", "ability.json"))):
        d, m = os.path.dirname(f), json.load(open(f, encoding="utf-8"))
        name, n = m["name"], sum(len(u) for u in m.get("usage") or [])
        check(f"{name}: what the mind reads about it at every start is short", n <= MORE.get(name, LIMIT), f"{n} characters, at most {MORE.get(name, LIMIT)}: move how it works to its help or its SKILL.md")
        named = set(re.findall(r"\{DIR\}/([\w-]+\.\w+)", " ".join(m.get("usage") or [])))
        check(f"{name}: every tool its lines name is there", all(os.path.isfile(os.path.join(d, t)) for t in named), str(named))
        left = [os.path.basename(x) for p in ("NOTES.md", "features.json", "*.bak*", "*.cache.json") for x in glob.glob(os.path.join(d, p))]
        check(f"{name}: no notes, feature map, backup or cache of one PC is shipped with it", not left, str(left))
