"""Missions: a bigger job handed to Assistant, with a plan they can see, progress as it goes, the points where it needs
them, and a result. "Sort out my returns", "find me three flights under 200", "clean up my downloads folder and tell
me what you threw out". The work itself is done by Assistant (usually a helper in the background); this tool is the
plan and the record: what was to be done, what is done, what is waiting, what came of it. It survives a restart, so
a mission that was cut off is found again and carried on.

    mission.py start "GOAL" "step" "step" ...    a new mission with its plan (three to eight steps); prints its id
    mission.py step ID N doing|done|blocked|skipped ["what came of it"]
    mission.py add ID "step"                      a step that turned out to be needed
    mission.py note ID "finding"                  something worth keeping (a price, a name, a choice made)
    mission.py ask ID "question"                  it cannot go on without them: the mission waits, the question is shown
    mission.py answer ID "what they said"         they answered: it goes on
    mission.py finish ID "result"                 done, with the result in one or two sentences (see "A second look")
    mission.py stop ID ["why"]                    given up or called off
    mission.py show [ID]                          a line to say, and its page (the newest, or the one named)
    mission.py list                               the ones not finished
    mission.py json                               (the app)

Every change rewrites the mission's page (mission-ID.html), which updates in place on their screen while it is open.

How one goes (14 Dec 2026: moved here from his instructions, which now only say when a job is a mission): start it
with three to eight steps in their words, say in one sentence that you are on it and what the plan is, show its
page, and hand the work over with the mission id. Whoever does the work keeps the plan true as it goes (step, note,
add). Where it needs them (a choice, or one of the few things that need a yes and that their yes to the plan did not name): ask, and stop there;
they are told, and their answer comes back with a [Missions open: ...] note: answer, then carry on. At the end:
finish, and present the result. A mission left running by a restart is handed back to be carried on.

A second look (21 Dec 2026): before a mission closes, the app holds the plan, what each step returned, the notes and
the result against the goal, with a small model that did none of the work (mind/secondlook.js). If it does not see
something that was asked for, finish does not close the mission that once and says what it missed: do it and record
it (step, note), or finish again with a result that says plainly what was not done. The second finish always closes.
It reads only what is recorded here, so record what each step found. No verdict (the app is not running, it is
turned off, it took too long): the mission closes as it always did."""
import datetime as dt, html, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

DIR = P.data("missions")
MARK = {"todo": "", "doing": "now", "done": "done", "blocked": "blocked", "skipped": "skipped"}


def path_of(mid):
    return os.path.join(DIR, f"{mid}.json")


def load(mid):
    try:
        return json.load(open(path_of(mid), encoding="utf-8"))
    except (OSError, ValueError):
        return None


def all_missions():
    out = []
    try:
        for f in os.listdir(DIR):
            if f.endswith(".json"):
                m = load(f[:-5])
                if m:
                    out.append(m)
    except OSError:
        pass
    return sorted(out, key=lambda m: m.get("started", 0))


def newest(open_only=False):
    ms = [m for m in all_missions() if not open_only or m["status"] in ("running", "waiting")]
    return ms[-1] if ms else None


def save(m):
    os.makedirs(DIR, exist_ok=True)
    m["updated"] = round(time.time(), 1)
    tmp = path_of(m["id"]) + ".tmp"
    json.dump(m, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, path_of(m["id"]))
    h = page(m)
    try:                                           # the page opened by voice shows this mission: it follows along
        if open(os.path.join(DIR, "shown.txt"), encoding="utf-8").read().strip() == m["id"]:
            P.page("mission.html", h, quiet=True)
    except OSError:
        pass


def progress(m):
    steps = m["steps"]
    done = sum(1 for s in steps if s["state"] in ("done", "skipped"))
    return done, len(steps)


def line(m):
    """One sentence on where it stands."""
    done, n = progress(m)
    goal = m["goal"].rstrip(".")
    if m["status"] == "done":
        return f"{goal}: done. {m.get('result') or ''}".strip()
    if m["status"] == "stopped":
        return f"{goal}: stopped{', ' + m['why'] if m.get('why') else ''}, with {done} of {n} steps done."
    if m["status"] == "waiting":
        return f"{goal}: {done} of {n} steps done, and it is waiting for you: {m.get('question') or ''}".strip()
    cur = next((s for s in m["steps"] if s["state"] == "doing"), None) or next((s for s in m["steps"] if s["state"] == "todo"), None)
    blocked = next((s for s in m["steps"] if s["state"] == "blocked"), None)
    return f"{goal}: {done} of {n} steps done" + (f", now on: {cur['text'].rstrip('.')}" if cur else "") + (f". Stuck on: {blocked['text'].rstrip('.')}" if blocked else "") + "."


def page(m):
    E = lambda s: html.escape(str(s))
    done, n = progress(m)
    status = {"running": "In progress", "waiting": "Waiting for you", "done": "Done", "stopped": "Stopped"}[m["status"]]
    h = [f"<h1>{E(m['goal'])}</h1><p class='muted'>{status}, {done} of {n} steps. Started {dt.datetime.fromtimestamp(m['started']):%a %H:%M}.</p>"]
    h.append(f'<div class="progress" data-value="{done}" data-max="{max(1, n)}" data-label="{done} of {n}"></div>')
    if m["status"] == "waiting" and m.get("question"):
        h.append(f'<div class="callout"><b>Needs you:</b> {E(m["question"])}</div>')
    if m["status"] == "done" and m.get("result"):
        h.append(f'<div class="callout"><b>Result:</b> {E(m["result"])}</div>')
    if m["status"] == "done" and m.get("unshown"):
        h.append(f"<p class='muted'>A second look did not find this in the record: {E('; '.join(m['unshown']))}.</p>")
    if m["status"] == "stopped":
        h.append(f'<div class="callout">Stopped{": " + E(m["why"]) if m.get("why") else "."}</div>')
    h.append("<table><tr><th></th><th>Step</th><th></th></tr>" + "".join(
        f"<tr><td class='num'>{i}</td><td>{'<b>' if s['state'] == 'doing' else ''}{E(s['text'])}{'</b>' if s['state'] == 'doing' else ''}"
        + (f"<br><span class='muted'>{E(s['note'])}</span>" if s.get("note") else "") + f"</td><td><span class='tag'>{MARK[s['state']]}</span></td></tr>" if MARK[s["state"]] else
        f"<tr><td class='num'>{i}</td><td>{E(s['text'])}</td><td></td></tr>" for i, s in enumerate(m["steps"], 1)) + "</table>")
    if m.get("notes"):
        h.append("<h2>Found so far</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in m["notes"][-8:]) + "</ul>")
    P.page(f"mission-{m['id']}.html", "".join(h), quiet=True)
    return "".join(h)


def second_look(m, result):
    """What the app's second look makes of this result: the list of what it does not see, [] when it sees it all,
    None when there is no verdict."""
    try:
        r = P.call_app("/look", {"mission": m["id"], "result": result}, timeout=35, as_json=True)
    except Exception:
        return None
    if not isinstance(r, dict) or r.get("verdict") not in ("met", "gaps"):
        return None
    return [re.sub(r"\s+", " ", str(x)).strip()[:160] for x in (r.get("missing") or []) if str(x).strip()][:3] if r["verdict"] == "gaps" else []


def find(ref):
    ref = str(ref).strip()
    m = load(ref)
    if m:
        return m
    if ref in ("last", "latest", "it", "newest"):
        return newest(open_only=True) or newest()        # ("stop the mission" is about the one that is running)
    hits = [x for x in all_missions() if ref.lower() in x["goal"].lower()]
    return hits[-1] if hits else None


def main(a):
    if not a:
        print(__doc__); return 0
    cmd = a[0]
    if cmd == "start" and len(a) >= 2:
        goal = re.sub(r"\s+", " ", a[1]).strip()
        steps = [re.sub(r"\s+", " ", s).strip() for s in a[2:] if s.strip()]
        if len(goal) < 6 or not steps:
            print("A mission needs its goal and its plan: mission.py start \"GOAL\" \"step\" \"step\" ..."); return 1
        running = [m for m in all_missions() if m["status"] in ("running", "waiting")]
        if len(running) >= 3:
            print(f"Three missions are open already ({'; '.join(m['goal'][:40] for m in running)}). Finish or stop one first."); return 1
        mid = "m" + time.strftime("%m%d%H%M%S")
        m = {"id": mid, "goal": goal, "status": "running", "started": round(time.time(), 1), "steps": [{"text": s, "state": "todo"} for s in steps[:12]], "notes": []}
        save(m)
        print(f"Mission {mid} started: {goal} ({len(m['steps'])} steps).")
        print(f"Display page written: mission-{mid}.html")
        return 0
    if cmd == "list":
        ms = [m for m in all_missions() if m["status"] in ("running", "waiting")]
        print("No mission is open." if not ms else " ".join(line(m) for m in ms))
        return 0
    if cmd == "json":
        print(json.dumps([m for m in all_missions() if m["status"] in ("running", "waiting")], ensure_ascii=False)); return 0
    if cmd == "show":
        m = find(a[1]) if len(a) > 1 else (newest(open_only=True) or newest())
        if not m:
            print("There is no mission."); return 0
        P.page("mission.html", page(m), quiet=True)          # (the one asked about by voice: a page with a fixed name)
        try:
            open(os.path.join(DIR, "shown.txt"), "w", encoding="utf-8").write(m["id"])     # kept fresh by save() from now on
        except OSError:
            pass
        print(line(m))
        print(f"Display page written: mission-{m['id']}.html")
        return 0
    if len(a) < 2:
        print(__doc__); return 1
    m = find(a[1])
    if not m:
        print(f"There is no mission {a[1]}."); return 1
    rest = a[2:]
    if cmd == "step" and len(rest) >= 2 and rest[0].isdigit() and rest[1] in MARK:
        i = int(rest[0]) - 1
        if not 0 <= i < len(m["steps"]):
            print(f"It has {len(m['steps'])} steps."); return 1
        if rest[1] == "doing":
            for s in m["steps"]:
                if s["state"] == "doing":
                    s["state"] = "todo"
        m["steps"][i]["state"] = rest[1]
        if len(rest) > 2:
            m["steps"][i]["note"] = " ".join(rest[2:])[:300]
        if m["status"] == "waiting" and rest[1] in ("doing", "done"):
            m["status"] = "running"; m.pop("question", None)
        save(m); print(line(m)); return 0
    if cmd == "add" and rest:
        m["steps"].append({"text": " ".join(rest)[:200], "state": "todo"}); save(m); print(line(m)); return 0
    if cmd == "note" and rest:
        m.setdefault("notes", []).append(" ".join(rest)[:400]); save(m); print("Noted."); return 0
    if cmd == "ask" and rest:
        m["status"], m["question"] = "waiting", " ".join(rest)[:300]; save(m); print(line(m)); return 0
    if cmd == "answer" and rest:
        m.setdefault("notes", []).append(f"They said: {' '.join(rest)[:300]}")
        m["status"] = "running"; m.pop("question", None); save(m); print(line(m)); return 0
    if cmd == "finish":
        result = " ".join(rest)[:600]
        gaps = second_look(m, result) if m["status"] in ("running", "waiting") else None
        if gaps and not m.get("looked"):                 # held back once, never twice: the look can be wrong
            m["looked"] = {"at": round(time.time(), 1), "missing": gaps}
            save(m)
            print(f"Not closed yet. A second look at the plan and this result does not see: {'; '.join(gaps)}. "
                  "It read only what is recorded in this mission and can be wrong. Either do what is missing and record it "
                  f"(step, note), or finish again with a result that says plainly what was not done. The next finish closes it.")
            return 1
        m["status"], m["result"] = "done", result
        m.pop("unshown", None)
        if gaps:
            m["unshown"] = gaps
        for s in m["steps"]:
            if s["state"] in ("todo", "doing"):
                s["state"] = "done" if s["state"] == "doing" else "skipped"
        m["finished"] = round(time.time(), 1)
        save(m); print(line(m))
        if gaps:
            print(f"Closed. A second look still does not see: {'; '.join(gaps)}. Say so plainly when you present the result.")
        return 0
    if cmd == "stop":
        m["status"], m["why"] = "stopped", " ".join(rest)[:200]
        m["finished"] = round(time.time(), 1)
        save(m); print(line(m)); return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
