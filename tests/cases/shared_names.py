"""22 Nov 2026: engine/run/idle.js set J.idle to an object, overwriting J.idle() ("not busy", mind/requests.js) that the
memory and the harness call: "J.idle is not a function" every 30 seconds, his memory upkeep stopped. Every module
hangs its offers on the shared J; no two modules may claim the same name."""
import collections, glob, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def names(src):
    out = set(re.findall(r"^\s*J\.([A-Za-z_]\w*)\s*=(?!=)", src, re.M))
    for block in re.findall(r"Object\.assign\(J,\s*\{(.*?)\}\);", src, re.S):
        block = re.sub(r"\([^()]*\)|\{[^{}]*\}|'[^']*'|`[^`]*`", "", block)        # values, not keys
        for part in block.split(","):
            m = re.match(r"\s*([A-Za-z_]\w*)\s*(?::|$)", part)
            if m:
                out.add(m.group(1))
    return out


def run(check):
    owners = collections.defaultdict(list)
    for f in glob.glob(os.path.join(ROOT, "app", "**", "*.js"), recursive=True):
        if "node_modules" in f or os.sep + "web" + os.sep in f:
            continue
        src = open(f, encoding="utf-8", errors="replace").read()
        for n in names(src):
            owners[n].append(os.path.relpath(f, ROOT).replace("\\", "/"))
    # a module may set its own name in several places, and main.js sets the shared basics
    clash = {n: sorted(set(fs)) for n, fs in owners.items() if len(set(fs)) > 1 and n not in ("s", "settings")}
    check("no two modules put the same name on the shared J (22 Nov: idle.js overwrote J.idle())", not clash,
          "; ".join(f"J.{n}: {', '.join(fs)}" for n, fs in sorted(clash.items())))
    check("idle mode is J.idleMode, and J.idle() stays the 'not busy' check",
          "idleMode" in owners and owners.get("idle") and all("idle.js" not in f for f in owners.get("idle", [])), str(owners.get("idle")))
