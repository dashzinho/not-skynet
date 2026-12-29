"""Testing as the user: after a restart Assistant said "Robin got your message last night" about a message
sent an hour before. The recap of the last exchanges had no times, and nothing told him the time (the model knows
only the date). Now every request says what time it is, and each recapped exchange carries its time."""
import os, re, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    disp = open(os.path.join(ROOT, "app", "features", "screen", "display.js"), encoding="utf-8").read()
    check("every request says what time it is", "[Context: It is ${now}." in disp and "hour: '2-digit'" in disp, "")
    mem = open(os.path.join(ROOT, "app", "core", "memory", "record", "index.js"), encoding="utf-8").read()
    check("each recapped exchange carries its time", "(${stamp(c.t)})" in mem and "yesterday ${hm}" in mem, "")
    # the stamp itself, on fixed times
    i = mem.index("const stamp = (t) => {"); j = mem.index("};", i) + 2
    js = mem[i:j] + """
const now = Date.now() / 1000, d = new Date(); d.setHours(12, 30, 0, 0);
const y = new Date(d.getTime() - 864e5), old = new Date(d.getTime() - 5 * 864e5);
console.log(JSON.stringify([stamp(d.getTime() / 1000), stamp(y.getTime() / 1000), stamp(old.getTime() / 1000)]));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8").stdout.strip()
    ok = re.fullmatch(r'\["12:30","yesterday 12:30","\d{1,2} \w{3} 12:30"\]', out or "")
    check("today shows the time, yesterday says yesterday, older the date", bool(ok), out)
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    check("his instructions say the context line has the time", "[Context: ...] says what time it is now" in ins, "")
