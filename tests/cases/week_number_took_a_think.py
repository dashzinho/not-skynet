"""14 Dec 2026: "what is the date and week number" took 2.7 s on the live benchmark, against 0.9 to 1.4 s for any other
answer that needs no tool: the note that goes with every request gave the day and the time, and the model had to work
the week out. The note now says it (ISO 8601: weeks start on Monday, week 1 holds the year's first Thursday)."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    disp = open(os.path.join(ROOT, "app", "features", "screen", "display.js"), encoding="utf-8").read()
    i = disp.find("const isoWeek = (d) => {")
    if i < 0:
        check("the note with every request says the week", False, "no isoWeek in display.js")
        return
    j = disp.index("};", i) + 2
    js = disp[i:j] + """
const w = (y, m, d) => isoWeek(new Date(y, m - 1, d, 12, 0));
console.log(JSON.stringify([w(2026, 12, 14), w(2027, 1, 3), w(2027, 1, 4), w(2026, 1, 1), w(2024, 12, 30), w(2021, 1, 3), w(2026, 12, 31), isoWeek(new Date(2027, 0, 3, 23, 59)), isoWeek(new Date(2027, 0, 4, 0, 1))]));"""
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8").stdout.strip()
    try:
        o = json.loads(out)
    except Exception:
        o = []
    check("14 Dec 2026 is in week 51", o[:1] == [51], out)
    check("Sunday 3 Jan 2027 still belongs to week 53, Monday 4 Jan is week 1", o[1:3] == [53, 1], out)
    check("the other ends of a year: 1 Jan 2026 week 1, 30 Dec 2024 week 1, 3 Jan 2021 week 53, 31 Dec 2026 week 53", o[3:7] == [1, 1, 53, 53], out)
    check("by the day on their own clock, to the minute around midnight", o[7:9] == [53, 1], out)
    check("the week goes with the time in the note of every request, the short one included",
          disp.count("[Context: It is ${now}.") == 2 and "week ${isoWeek(" in disp.split("[Context: It is ${now}.")[0][-900:], "")
