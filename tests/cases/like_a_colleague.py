"""3 Dec 2026: after eleven days his goals, his desk, the week plan and his standing were all empty: each waited for
them to start it. And what he told them was never followed up. He now brings up one thing a sitting himself, from his
own records (features/presence/colleague.py): a loose end, a view of his own, or the goal question; a no is kept."""
import datetime as dt, json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
T = lambda *p: os.path.join(ROOT, "app", *p)
C = T("features", "presence", "colleague.py")

JS = r"""const path = require('path');
const root = process.argv[1];
const P = require(path.join(root, 'app/core/engine/settings/paths.js'));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const hs = {}, logs = [];
  const J = { L: { isQuiet: () => false, busyNow: () => '' }, P, settings: {}, s: {}, log: (m) => logs.push(m), on: (e, f) => { (hs[e] = hs[e] || []).push(f); } };
  const K = require(path.join(root, 'app/features/presence/colleague.js'));
  K(J);
  const ask = async (text, quiet) => { const req = { text, prefix: [], wait: [], quiet: !!quiet }; (hs['request:compose'] || []).forEach((f) => f(req)); await Promise.all(req.wait); await sleep(400); return req.prefix.join(''); };
  const out = {};
  out.soon = await ask('what is on tomorrow then');                       // the app has just started: not a sitting of its own
  J.colleague.newSitting(); out.short = await ask('stop');
  J.colleague.newSitting(); J.L.busyNow = () => 'in a game'; out.busy = await ask('what is on tomorrow then'); J.L.busyNow = () => '';
  J.colleague.newSitting(); J.settings.colleague = false; out.off = await ask('what is on tomorrow then'); J.settings.colleague = true;
  J.colleague.newSitting(); out.first = await ask('what is on tomorrow then');
  out.again = await ask('and the day after that');
  J.colleague.newSitting(); out.nextSitting = await ask('what is on tomorrow then');     // within four hours of the last: the tool says no
  out.id = K.idIn('AWAY: about 5 hours.\nALSO: LOOSE END (l03e2f0a): "Dentist" was yesterday.');
  out.logs = logs;
  console.log(JSON.stringify(out));
  process.exit(0);
})().catch((e) => { console.log(JSON.stringify({ error: String(e && e.stack || e) })); process.exit(0); });
"""


def py(env, *args):
    r = subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, cwd=ROOT, timeout=90)
    return (r.stdout or "").strip() + ((" !! " + r.stderr.strip()[-300:]) if r.returncode and r.stderr else "")


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-colleague-")
    st, br = os.path.join(home, "state"), os.path.join(home, "brain")
    os.makedirs(st); os.makedirs(br)
    base = dict(os.environ, NOTSKYNET_HOME=home)
    for k in ("NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_AGENDA_NOW", "NOTSKYNET_ADMIN_TODAY"):
        base.pop(k, None)
    day0 = dt.datetime(2026, 11, 25, 10, 0)
    at = lambda d: dict(base, NOTSKYNET_NOW=d.isoformat())
    ts = lambda d: d.timestamp()
    wj = lambda path, rows: open(path, "w", encoding="utf-8").write("\n".join(json.dumps(x) for x in rows) + "\n")
    act = os.path.join(st, "logs", "activity.jsonl")

    check("with nothing in his records he brings up nothing", py(at(day0), C) == "", py(at(day0), C))
    wj(act, [{"t": ts(day0 - dt.timedelta(days=1, hours=2)), "app": "Code", "title": "x"}])
    check("nor does he ask about their goals in the first days", py(at(day0), C) == "", py(at(day0), C))

    # ---------- the goal question ----------
    wj(act, [{"t": ts(day0 - dt.timedelta(days=6)), "app": "Code", "title": "x"}, {"t": ts(day0 - dt.timedelta(hours=3)), "app": "Code", "title": "x"}])
    g = py(at(day0), C)
    check("no goal after a week together: one question, at the end, for the one thing they most want to move, and never answered for them",
          g.startswith("GOAL (goal): After 6 days together you still do not know what they are working towards") and "the one thing they most want to move this month" in g
          and "goals.py add it with its why" in g and "ask nothing more today" in g, g)
    py(at(day0), C, "raised", "goal")
    check("asked once, it is not asked again that week", py(at(day0 + dt.timedelta(days=3)), C) == "", py(at(day0 + dt.timedelta(days=3)), C))
    d8 = day0 + dt.timedelta(days=8)
    check("a week later it is asked again", py(at(d8), C).startswith("GOAL (goal): After 14 days"), py(at(d8), C))
    py(at(d8), C, "raised", "goal"); py(at(d8 + dt.timedelta(days=8)), C, "raised", "goal")
    check("three times at most, ever", py(at(d8 + dt.timedelta(days=30)), C) == "", py(at(d8 + dt.timedelta(days=30)), C))
    os.remove(os.path.join(st, "marks", "colleague.json"))
    no = py(at(day0), C, "no", "goal")
    check("\"stop asking me that\" ends the goal question for good", no.startswith("Noted: you will not bring up their goals for 30 days") and py(at(day0 + dt.timedelta(days=40)), C) == "", no)
    json.dump([{"id": "g1", "title": "Run ten kilometres", "status": "open", "added": ts(day0 - dt.timedelta(days=2)), "log": []}], open(os.path.join(br, "tracking", "goals.json"), "w"))
    os.remove(os.path.join(st, "marks", "colleague.json"))
    check("with a goal set there is nothing to ask", py(at(day0), C) == "", py(at(day0), C))

    # ---------- loose ends ----------
    wj(os.path.join(st, "logs", "unattended.jsonl"), [
        {"t": ts(day0 - dt.timedelta(hours=20)), "name": "Parcel tracking", "text": "The second parcel failed delivery yesterday, so check for a collection slip; the first one arrived Tuesday.", "told": "kept"},
        {"t": ts(day0 - dt.timedelta(hours=20)), "name": "Parcel tracking", "text": "The second parcel failed delivery yesterday, so check for a collection slip; the first one arrived Tuesday.", "told": "phone"},
        {"t": ts(day0 - dt.timedelta(hours=19)), "name": "Inbox watch", "text": "Inbox checked; nothing needs you.", "told": "quiet"},
        {"t": ts(day0 - dt.timedelta(hours=18)), "name": "Inbox watch", "text": "Inbox checked; your phone has the note: the gym asks you to confirm the new contract by Friday.", "told": "quiet"},
        {"t": ts(day0 - dt.timedelta(hours=2)), "name": "Daily round", "text": "The plumber needs an answer about Thursday; reply to him.", "told": "said"}])
    le = py(at(day0), C, "list")
    one = py(at(day0), C)
    check("what he told them that needed them comes back the next day as a question: is it sorted? In their words, once, and not what he told himself about staying silent",
          one.startswith('LOOSE END (l') and 'Yesterday at 14:00 you told them: "The second parcel failed delivery yesterday, so check for a collection slip; the first one arrived Tuesday."' in one
          and "Ask in one clause whether it is sorted" in one and le.splitlines()[0] == "2 things you would bring up, one per sitting:" and "The gym asks you to confirm the new contract by Friday." in le
          and "nothing needs you" not in le and "plumber" not in le, one + " || " + le)
    i1 = one.split("(")[1].split(")")[0]
    py(at(day0), C, "raised", i1)
    check("one thing a sitting: the next waits four hours, and the same one never returns",
          py(at(day0 + dt.timedelta(hours=1)), C) == "" and py(at(day0 + dt.timedelta(hours=5)), C).startswith("LOOSE END (l") and i1 not in py(at(day0 + dt.timedelta(hours=5)), C), py(at(day0 + dt.timedelta(hours=5)), C))
    i2 = py(at(day0 + dt.timedelta(hours=5)), C).split("(")[1].split(")")[0]
    py(at(day0 + dt.timedelta(hours=5)), C, "raised", i2)
    wj(os.path.join(st, "logs", "unattended.jsonl"), [{"t": ts(day0 - dt.timedelta(hours=12)), "name": "Inbox watch", "text": "The landlord asks you to sign the new lease by Monday.", "told": "kept"}])
    check("two a day at most, and never before seven or after eleven at night",
          py(at(day0 + dt.timedelta(hours=10)), C) == "" and py(at(dt.datetime(2026, 11, 26, 6, 30)), C) == "" and py(at(dt.datetime(2026, 11, 26, 9, 0)), C).startswith("LOOSE END"), py(at(day0 + dt.timedelta(hours=10)), C))
    i3 = py(at(dt.datetime(2026, 11, 26, 9, 0)), C).split("(")[1].split(")")[0]
    sd = py(at(dt.datetime(2026, 11, 26, 9, 0)), C, "settled", i3, "signed it last night")
    check("their answer closes it for good", sd.startswith("Settled") and py(at(dt.datetime(2026, 11, 26, 9, 0)), C) == "" and "signed it last night" in py(at(dt.datetime(2026, 11, 26, 9, 0)), C, "list"), sd)

    # an appointment that passed
    os.remove(os.path.join(st, "marks", "colleague.json")); os.remove(os.path.join(st, "logs", "unattended.jsonl"))
    json.dump({"events": [{"title": "Dentist", "start": "2026-11-25T15:00", "end": "2026-11-25T15:30", "allday": False, "task": False},
                          {"title": "Lunch", "start": "2026-11-25T12:00", "end": "2026-11-25T13:00", "allday": False, "task": False},
                          {"title": "Pick up parcel", "start": "2026-11-25T00:00", "allday": True, "task": True}]}, open(os.path.join(st, "marks", "agenda.json"), "w"))
    before = py(at(day0), C)
    json.dump({"events": []}, open(os.path.join(st, "marks", "agenda.json"), "w"))            # the next morning's calendar no longer holds yesterday
    nxt = dt.datetime(2026, 11, 26, 9, 30)
    ap = py(at(nxt), C)
    check("an appointment on their calendar is remembered, and the morning after he asks how it went; not lunch, not a to-do, not before it happened",
          before == "" and ap.startswith('LOOSE END (l') and '"Dentist" was yesterday at 15:00 and you have heard nothing of it since. Ask how it went' in ap and "Lunch" not in py(at(nxt), C, "list"), before + "|" + ap)
    ia = ap.split("(")[1].split(")")[0]
    json.dump({"events": [{"title": "Physio", "start": "2026-11-26T08:00", "end": "2026-11-26T08:45", "allday": False, "task": False}]}, open(os.path.join(st, "marks", "agenda.json"), "w"))
    py(at(dt.datetime(2026, 11, 26, 7, 30)), C)
    nope = py(at(nxt), C, "no", ia)
    check("\"don't ask me about my appointments\" is kept: that kind of question rests for thirty days, then may return",
          nope == "Noted: you will not bring up how an appointment went for 30 days." and "Physio" not in py(at(dt.datetime(2026, 11, 26, 15, 0)), C, "list")
          and "Dentist" not in py(at(dt.datetime(2026, 11, 26, 15, 0)), C, "list"), nope + py(at(dt.datetime(2026, 11, 26, 15, 0)), C, "list"))

    # ---------- a view of his own ----------
    os.remove(os.path.join(st, "marks", "colleague.json")); os.remove(os.path.join(st, "marks", "agenda.json"))
    json.dump([{"id": "d1", "q": "Renew the tram pass for a year?", "mine": "yes, the yearly one pays off after eight months", "at": ts(day0 - dt.timedelta(days=6)), "status": "open"},
               {"id": "d2", "q": "Answer Sam about Saturday?", "at": ts(day0 - dt.timedelta(days=1)), "status": "open"}], open(os.path.join(br, "tracking", "desk.json"), "w"))
    v = py(at(day0), C)
    check("a decision that has sat on the desk for days gets his view and a plain question: decide it, or drop it",
          v.startswith('VIEW (v') and '"Renew the tram pass for a year?" has waited on their desk for 6 days. What you would do: yes, the yearly one pays off after eight months.' in v
          and "decide it now, or drop it?" in v and "Sam" not in py(at(day0), C, "list"), v)
    iv = v.split("(")[1].split(")")[0]
    py(at(day0), C, "raised", iv)
    wk = day0 + dt.timedelta(days=8)
    check("a view he was not answered on may return once, a week later, and then rests", py(at(day0 + dt.timedelta(days=2)), C) == "" and iv in py(at(wk), C), py(at(wk), C))
    py(at(wk), C, "raised", iv)
    check("never a third time", py(at(wk + dt.timedelta(days=9)), C, "list").count(iv) == 0, py(at(wk + dt.timedelta(days=9)), C, "list"))
    os.remove(os.path.join(br, "tracking", "desk.json")); os.remove(os.path.join(st, "marks", "colleague.json"))
    json.dump([{"id": "g1", "title": "Run ten kilometres", "next": "run 5 km on Saturday", "status": "open", "added": ts(day0 - dt.timedelta(days=30)), "log": [{"t": ts(day0 - dt.timedelta(days=12)), "text": "3 km"}]}],
              open(os.path.join(br, "tracking", "goals.json"), "w"))
    gv = py(at(day0), C)
    check("a goal nothing has moved on gets said plainly, with a smaller step or the question whether to let it go",
          'Nothing has moved on "Run ten kilometres" for 12 days. Its next step is "run 5 km on Saturday".' in gv and "propose a smaller step of twenty minutes, or ask whether to let the goal go" in gv, gv)
    py(at(day0), C, "settled", gv.split("(")[1].split(")")[0], "too cold, moved to the gym")
    nights = [{"t": ts(dt.datetime(2026, 11, 20 + k, 23, 0)), "app": "Code", "title": "x"} for k in range(5)]
    nights += [{"t": ts(dt.datetime(2026, 11, 21 + k, 1, 10 + 10 * k)), "app": "Code", "title": "x"} for k in (0, 2, 3)]
    wj(act, sorted(nights, key=lambda e: e["t"]))
    nv = py(at(day0 + dt.timedelta(hours=5)), C)
    check("three nights past half past midnight in five: said once, as something he noticed, with what he would change, and a no is taken",
          "They were at the PC past half past midnight on 3 of the last 5 nights (the latest until 01:40)." in nv and "take a no without another word" in nv, nv)

    # ---------- where it rides ----------
    os.remove(os.path.join(st, "marks", "colleague.json"))
    json.dump([{"id": "d1", "q": "Renew the tram pass for a year?", "mine": "yes", "at": ts(day0 - dt.timedelta(days=6)), "status": "open"}], open(os.path.join(br, "tracking", "desk.json"), "w"))
    HC = T("features", "presence", "homecoming.py")
    back = py(at(day0 + dt.timedelta(hours=8)), HC, "back", "--away", "300")
    soon = py(at(day0 + dt.timedelta(hours=8)), HC, "back", "--away", "0")
    check("the homecoming and the briefing carry it as their last fact, with how to close it; a look at the evening without having been away does not",
          back.splitlines()[-1].startswith('ALSO: VIEW (v') and "colleague.py settled v" in back.splitlines()[-1] and "colleague.py no v" in back.splitlines()[-1] and "ALSO:" not in soon, back[-500:] + "||" + soon[-200:])
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", env=at(day0 + dt.timedelta(hours=8)), cwd=ROOT, timeout=120)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        o = {"error": (r.stdout + r.stderr)[-600:]}
    check("otherwise it rides on their first request of a sitting, after the answer: not on a command, not when busy, not when switched off",
          not o.get("error") and o["soon"] == "" and o["short"] == "" and o["busy"] == "" and o["off"] == ""
          and o["first"].startswith("[One thing to bring up yourself, after you have answered what they asked") and "VIEW: " in o["first"] and "settled v" in o["first"], str(o)[:700])
    check("once handed to the mind it is marked as brought up, so the same sitting and the next get nothing more",
          not o.get("error") and o["again"] == "" and o["nextSitting"] == "" and any(l.startswith("colleague: brought up v") for l in o["logs"]) and o["id"] == "l03e2f0a", str(o)[:500])
    src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()
    ins = src("starter", "brain", "instructions.md")
    check("his instructions say how: after what they asked, with his own opinion, their answer closes it, a no rests it for a month",
          "You bring things up, like a colleague." in ins and "you may disagree with them, once, and then help with what they chose" in ins and "colleague.py no ID" in ins
          and "If ALSO is there, it is the one thing you bring up yourself, last, in one sentence" in src("app", "features", "presence", "presence.js"), "")
    check("he is never the second thing when they seem worn: the tool asks how they seem first", "worn(n)" in src("app", "features", "presence", "colleague.py") and 'not r["state"]["short"]' in src("app", "features", "presence", "homecoming.py"), "")
