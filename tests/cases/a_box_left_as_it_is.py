"""16 Dec 2026: "tick the Newsletter box", and it was ticked: the pilot pressed it, which unticked it, and said "ticked".
A press turns a box over whatever it was. So the planner has tick and untick, which say what the box shall be: one that
is so already is left alone, and saying so is an answer. Also here: a field for a number is a field (it was in no list,
so every number was put in by way of a picture), and giving up before a look at the window gets that look first."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    js = r"""const p=require(process.argv[1]);
const t=p.readTable('A - B\n1 check "News" checked\n2 check "Dark" unchecked\n3 button "Go"\n4 radio "Small" checked');
const o={};for(const l of ['tick #1 "News"','untick #1 "News"','tick #2 "Dark"','untick #2 "Dark"','tick #3 "Go"','tick "News"','tick #9 "x"','tick #1 "Dark"','press #1 "News"'])o[l]=p.parse(l,t);
o.sys=/tick #N "Name"/.test(p.SYSTEM)&&/never press something else to look for it/.test(p.SYSTEM);o.src=require('fs').readFileSync(process.argv[1],'utf8');
o.look=/closing\.verb === 'defer' && !this\.eyes && !this\.gaveUp/.test(o.src);o.done=/!this\.steps && this\.already\) this\.end\(\{ how: 'done'/.test(o.src);delete o.src;console.log(JSON.stringify(o));"""
    out = subprocess.run(["node", "-e", js, os.path.join(ROOT, "app", "core", "mind", "pilot.js")], capture_output=True, text=True, timeout=30)
    try:
        o = json.loads(out.stdout)
    except Exception:
        check("the pilot reads tick and untick", False, (out.stdout + out.stderr)[-400:])
        return
    check("a box that is ticked is left alone by tick", o['tick #1 "News"'].get("already") is True and "verb" not in o['tick #1 "News"'])
    check("...and one that is not is left alone by untick", o['untick #2 "Dark"'].get("already") is True)
    check("the other way round it is pressed, once", o['untick #1 "News"'] == {"verb": "press", "name": "News", "kind": "check"} and o['tick #2 "Dark"'].get("verb") == "press")
    check("only a box of the list is ticked: by its number, and its name must agree", all(o[k].get("rejected") for k in ('tick #3 "Go"', 'tick "News"', 'tick #9 "x"', 'tick #1 "Dark"')), json.dumps(o)[:400])
    check("a press of a box is still a press", o['press #1 "News"'].get("verb") == "press")
    check("the planner is told of it, and not to press other things in search of one that is not there", o["sys"])
    check("left as it was is an answer, and giving up comes after a look", o["done"] and o["look"])
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "abilities", "pc"))
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import elements as E
    check("a field for a number is a field", E.KIND.get(50016) == "edit")
