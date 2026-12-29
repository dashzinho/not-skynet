"""16 Dec 2026: "open amazon.com" went to the model, because the instant "open" knew apps and folders only. A site
named by its address is opened at once now; and in a browser "reload the page" and "new tab" are one key, with no planner
asked (only while a browser is the window in front)."""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PY = sys.executable


def run(check):
    asks = ["open amazon.com", "Open Amazon.com.", "go to bbc.co.uk", "open the wikipedia.org website", "open notes.txt", "open setup.exe", "open readme.md",
            "open amazon.com and search for socks", "open my.bank.example.com/login", "open com.apple.mail", "open spotify", "open a.b.c.d.e.com", "open example.notatld"]
    r = subprocess.run(["node", "-e", "const I=require('./app/core/mind/intents.js');console.log(JSON.stringify(" + json.dumps(asks) + ".map((s)=>{const x=I.localIntent(s);return x&&x.run?x.run.slice(1):null})))"],
                       capture_output=True, text=True, cwd=ROOT, timeout=60)
    try:
        o = dict(zip(asks, json.loads(r.stdout.strip().splitlines()[-1])))
    except Exception as e:
        check("the instant layer runs", False, (str(e) + r.stdout + r.stderr)[-600:]); return
    check("a site by its address is opened at once", o["open amazon.com"] == ["open", "https://amazon.com"], str(o["open amazon.com"]))
    check("as it is heard, with its capital and its full stop", o["Open Amazon.com."] == ["open", "https://amazon.com"], str(o["Open Amazon.com."]))
    check("an ending of two parts", o["go to bbc.co.uk"] == ["open", "https://bbc.co.uk"], str(o["go to bbc.co.uk"]))
    check("'the ... website'", o["open the wikipedia.org website"] == ["open", "https://wikipedia.org"], str(o["open the wikipedia.org website"]))
    for a in ("open notes.txt", "open setup.exe", "open readme.md", "open com.apple.mail", "open example.notatld", "open a.b.c.d.e.com"):
        check(f"no site: {a}", not (o[a] and str(o[a][-1]).startswith("https://")), str(o[a]))
    check("more than opening is not for it", o["open amazon.com and search for socks"] is None, str(o["open amazon.com and search for socks"]))
    check("a path after the address is not for it", o["open my.bank.example.com/login"] is None, str(o["open my.bank.example.com/login"]))
    # the tool: only https, only a host
    pc = os.path.join(ROOT, "app", "features", "abilities", "pc", "pcctl.py")
    d = lambda a: subprocess.run([PY, pc, "open", a, "--dry"], capture_output=True, text=True, timeout=30).stdout.strip()
    check("the tool opens an https address", d("https://amazon.com") == "opened https://amazon.com", d("https://amazon.com"))
    for bad in ("http://amazon.com", "https://amazon.com/x?y=1", "file://c/x", "https://a b.com", "javascript:alert(1)", "https://amazon.com & calc"):
        check(f"and nothing else that looks like one: {bad}", d(bad).startswith("unknown app"), d(bad))
    # one key, in a browser only
    js = r"""const p=require('./app/core/mind/pilot.js');console.log(JSON.stringify(['reload the page','refresh this page','new tab','open a new tab','next tab','reload the config','refresh'].map((t)=>[p.oneKey(t),p.browserKey(t)])))"""
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, cwd=ROOT, timeout=60)
    try:
        k = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception as e:
        check("the pilot's keys are told", False, (str(e) + r.stdout + r.stderr)[-600:]); return
    check("reload and new tab are one key, marked as a browser's", k[:4] == [["f5", True], ["f5", True], ["ctrl+t", True], ["ctrl+t", True]], str(k))
    check("next tab stays any window's, and other words are no key", k[4] == ["ctrl+tab", False] and k[5] == ["", False], str(k))
