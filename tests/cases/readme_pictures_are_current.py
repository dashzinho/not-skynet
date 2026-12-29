"""19 Dec 2026: the README showed a window that had been gone for a month, and nothing could make its pictures
again. They are made from the pages themselves now (docs/shots.js, with made-up data), and the README may only show
a picture that exists."""
import os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    shown = re.findall(r'<img src="(docs/[^"]+)"', readme)
    missing = [p for p in shown if not os.path.isfile(os.path.join(ROOT, p))]
    check("every picture the README shows is in the repository", len(shown) >= 5 and not missing, str(missing))
    kept = sorted(f for f in os.listdir(os.path.join(ROOT, "docs")) if f.endswith((".png", ".webp", ".gif", ".jpg", ".svg")))
    unused = [f for f in kept if "docs/" + f not in shown]
    check("and no picture is kept that nothing shows", not unused, str(unused))
    check("each has a description for who cannot see it", len(re.findall(r'<img src="docs/[^"]+" alt="[^"]{20,}"', readme)) == len(shown), "")
    # (the two maps are drawn, not photographed: they are kept true by what they name)
    drawn = {p: open(os.path.join(ROOT, p), encoding="utf-8").read() for p in shown if p.endswith(".svg")}
    core = [d for d in ("mind", "memory", "engine", "evolve") if os.path.isdir(os.path.join(ROOT, "app", "core", d))]
    there = sorted(d for d in os.listdir(os.path.join(ROOT, "app", "core")) if os.path.isdir(os.path.join(ROOT, "app", "core", d)) and not d.startswith("_"))
    check("the map of the architecture names the parts the core has, and no other", sorted(core) == there and all(d.capitalize() + "<" in drawn.get("docs/architecture.svg", "") for d in core), str(there))
    check("a drawing loads nothing from elsewhere and runs nothing", drawn and not any(re.search(r"<script|<foreignObject|https?://(?!www\.w3\.org)", t) for t in drawn.values()), "")
    js = open(os.path.join(ROOT, "docs", "shots.js"), encoding="utf-8").read()
    made = re.findall(r"'([a-z-]+\.(?:png|webp))'", js)
    check("every picture the README shows is made by the script, and no other: none is left from an older look (29 Dec 2026: two were six weeks old)", sorted("docs/" + m for m in made) == sorted(p for p in shown if not p.endswith(".svg")), str(made))
    # (a brain of the person's own must not be reached by any of the ways the screen finds one: the folder, the setting, the variable)
    check("it works on a throwaway home and a brain of made-up pages, never on a real assistant or a real brain", "process.env.NOTSKYNET_HOME = home" in js and "mkdtempSync" in js
          and "brain = path.join(home, 'brain')" in js and "'shots-brain.txt'" in js and "'--home', home, '--brain', brain" in js and "BRAIN_HOME: brain" in js, "")
    r = subprocess.run(["node", "--check", os.path.join(ROOT, "docs", "shots.js")], capture_output=True, text=True, timeout=60)
    check("and it is sound JavaScript", r.returncode == 0, r.stderr[:200])
