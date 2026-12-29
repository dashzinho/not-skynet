"""What a colleague would bring up, and a tool would not: the one thing, per sitting, that Assistant raises himself.

Until 3 Dec 2026 everything he had for working with them (goals, a desk, a week plan, his standing) waited to be
started by them, and after eleven days all of it was empty. And what he said was never followed: "check for a
collection slip" one morning, nothing the next. A colleague asks how the appointment went, says that something has
sat for a week and what he would do about it, and asks once what you are actually trying to get done.

From his own records only, no model, nothing looked up. One line at most, as a fact for the mind:

  LOOSE END   something that had its time and was never heard of again: an appointment that passed (how did it go,
              anything from it to do), or something he told them that needed them (is it sorted)
  VIEW        something his records show, with what he would do about it: a decision that has sat on the desk for
              days, a goal nothing has moved on, nights past half past midnight, a renewal coming up
  GOAL        no goal is set: one question, once a week, three times at most, with what he has seen to make it
              concrete (never to answer it for them)

Rules that keep it from being nagging (studies of proactive assistants, 2024-25: a concrete fact is welcome, a
generic check-in is an interruption, and help nobody asked for can feel like being watched): one per sitting, two a
day, never when they seem worn, each thing raised once (a VIEW may return once, after a week), and a no is kept:
that kind of remark is quiet for a month.

    colleague.py [--json]            the one thing now, or nothing
    colleague.py raised ID           (the app) it was brought up
    colleague.py settled ID ["what they said"]     answered or done: never again
    colleague.py no ID               they do not want this kind of remark: quiet for thirty days
    colleague.py list                what he would bring up, in order, and what was settled lately

Kept in the instance (state/marks/colleague.json): what was raised and when, the appointments he saw on their calendar
(titles and times, so that yesterday's can be asked about), and the kinds they declined."""
import datetime as dt, hashlib, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FILE = P.data("colleague.json")
PER_DAY, GAP_H, QUIET_DAYS, GOAL_TIMES = 2, 4, 30, 3
NEEDS_THEM = re.compile(r"(?i)\b(?:check|collect|pick(?:ed)? up|pay|answer|reply|call|renew|sign|decide|confirm|book|cancel|return|send back|needs? you|waiting (?:for you|at|until)|"
                        r"by (?:mon|tues|wednes|thurs|fri|satur|sun)day|until|before|deadline|expires?|failed)\b")
SELF_TALK = re.compile(r"(?i)^(?:round done|inbox checked|nothing (?:needs|new)|all quiet)[^;:.]*[;:.]\s*|(?:the|a|your) note (?:about |on )?[^.;:]{0,60}?reached (?:your|their) phone[.;, ]*|"
                       r"your phone has the note:\s*|so nothing more to add\.?")
ROUTINE_EVENT = re.compile(r"(?i)\b(?:lunch|gym|commute|focus|block|stand-?up|daily|work|school run|birthday|delivery|parcel|pick ?up)\b")


def now():
    s = os.environ.get("NOTSKYNET_NOW")
    return dt.datetime.fromisoformat(s) if s else dt.datetime.now()


def read(path, default):
    try:
        return json.load(open(path, encoding="utf-8-sig"))
    except (OSError, ValueError):
        return default


jsonl = P.read_jsonl      # (16 Dec 2026: the one reader, notskynet_paths.read_jsonl)


def load():
    d = read(FILE, {})
    d = d if isinstance(d, dict) else {}
    for k, v in (("raised", {}), ("settled", {}), ("quiet", {}), ("seen", []), ("goal_asked", [])):
        if not isinstance(d.get(k), type(v)):
            d[k] = v
    return d


def save(d):
    t = now().timestamp()
    cut = t - 60 * 86400
    d["settled"] = {k: v for k, v in d["settled"].items() if v.get("t", 0) > cut}
    d["raised"] = {k: [t for t in v if t > cut] for k, v in d["raised"].items() if any(t > cut for t in v)}
    d["seen"] = [e for e in d["seen"] if e.get("end", 0) > t - 4 * 86400][-60:]
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
    os.replace(tmp, FILE)


def ident(kind, text):
    return kind[0].lower() + hashlib.sha256(re.sub(r"\W+", " ", str(text).lower()).strip().encode("utf-8")).hexdigest()[:7]


def when(t, n):
    d = (n.date() - t.date()).days
    day = "today" if d == 0 else "yesterday" if d == 1 else f"on {t:%A}"
    return day if (t.hour, t.minute) == (0, 0) else f"{day} at {t:%H:%M}"


def remember_calendar(d, n):
    """The timed appointments on their calendar as last read (features/presence/agenda.py), kept so that the ones that have
    passed can be asked about: the calendar he keeps at hand only holds today onwards."""
    known = {(e["title"], e["start"]) for e in d["seen"]}
    for e in (read(P.data("agenda.json"), {}) or {}).get("events", []):
        if not isinstance(e, dict) or e.get("allday") or e.get("task") or not e.get("title") or not e.get("start"):
            continue
        try:
            s = dt.datetime.fromisoformat(str(e["start"])[:16])
            en = dt.datetime.fromisoformat(str(e["end"])[:16]) if e.get("end") else s + dt.timedelta(hours=1)
        except ValueError:
            continue
        if (e["title"], s.isoformat()) not in known:
            d["seen"].append({"title": str(e["title"])[:120], "start": s.isoformat(), "end": en.timestamp()})
            known.add((e["title"], s.isoformat()))


def loose_ends(d, n):
    out, t = [], n.timestamp()
    for e in d["seen"]:
        if not (2 * 3600 <= t - e["end"] <= 40 * 3600) or ROUTINE_EVENT.search(e["title"]) or re.match(r"(?i)\s*(?:todo|done)\s*:", e["title"]):
            continue
        s = dt.datetime.fromisoformat(e["start"])
        out.append(("LOOSE END", ident("loose", e["title"] + e["start"]), "appointment",
                    f"\"{e['title']}\" was {when(s, n)} and you have heard nothing of it since. Ask how it went, in a few words, and whether anything from it is yours to do "
                    "(a follow-up, a date to keep, something to note). If they would rather not say, leave it."))
    for e in jsonl(P.data("unattended.jsonl"), t - 72 * 3600):
        if t - e.get("t", 0) < 10 * 3600:
            continue
        text = SELF_TALK.sub("", str(e.get("text") or "")).strip()
        text = text[:1].upper() + text[1:]
        if len(text) < 20 or not NEEDS_THEM.search(text) or (e.get("told") == "quiet" and "phone" not in str(e.get("text"))):
            continue
        ts = dt.datetime.fromtimestamp(e["t"])
        said = ""
        for s in re.split(r"(?<=[.!?;])\s+", text):               # whole sentences, as far as two hundred characters go
            if said and len(said) + len(s) > 200:
                break
            said = (said + " " + s).strip()
        out.append(("LOOSE END", ident("loose", text), "told",
                    f"{when(ts, n).capitalize()} you told them: \"{said[:260]}\" Nothing in your records says it was dealt with. Ask in one clause whether it is sorted; "
                    "if it is, close whatever still tracks it (a task, a reminder), and if not, offer the next step."))
    return out


def views(d, n):
    out, t = [], n.timestamp()
    for x in read(P.data("tracking", "desk.json"), []) or []:
        if not isinstance(x, dict) or x.get("status", "open") != "open" or not x.get("q"):
            continue
        days = int((t - (x.get("at") or t)) / 86400)
        if days >= 5:
            mine = f" What you would do: {x['mine']}." if x.get("mine") else ""
            out.append(("VIEW", ident("view", "desk" + x["q"]), "desk",
                        f"\"{x['q']}\" has waited on their desk for {days} days.{mine} Say that it has sat, what you would do and why in a clause, and ask: decide it now, or drop it?"))
    for g in read(P.data("tracking", "goals.json"), []) or []:
        if not isinstance(g, dict) or g.get("status", "open") != "open" or not g.get("title"):
            continue
        last = max([e.get("t", 0) for e in (g.get("log") or []) if isinstance(e, dict)] + [g.get("added") or 0])
        days = int((t - last) / 86400) if last else 0
        if days >= 10:
            step = f" Its next step is \"{g['next']}\"." if g.get("next") else " It has no next step."
            out.append(("VIEW", ident("view", "goal" + g["title"]), "goal",
                        f"Nothing has moved on \"{g['title']}\" for {days} days.{step} Say so plainly, and say what you think is in the way (the step is too big, or it stopped mattering); "
                        "propose a smaller step of twenty minutes, or ask whether to let the goal go."))
    late = late_nights(n)
    if late:
        out.append(("VIEW", ident("view", "late nights " + n.strftime("%G-%V")), "nights",
                    f"They were at the PC past half past midnight on {late[0]} of the last {late[1]} nights (the latest until {late[2]}). Say it once, as something you noticed, "
                    "with the one thing you would change (a time to stop, and you say it when it comes), and take a no without another word."))
    for x in read(P.data("tracking", "admin.json"), []) or []:
        if not isinstance(x, dict) or x.get("status", "open") != "open" or x.get("auto") is False or not x.get("due") or not x.get("amount"):
            continue
        try:
            left = (dt.date.fromisoformat(str(x["due"])[:10]) - n.date()).days
        except ValueError:
            continue
        if 2 <= left <= 12 and re.search(r"(?i)subscri|member|renew|plan|licen[cs]e", f"{x.get('kind', '')} {x.get('what', '')}"):
            out.append(("VIEW", ident("view", "renewal" + x["what"] + str(x["due"])), "renewal",
                        f"{x['what']} renews by itself in {left} days ({x['amount']}). Say whether you would keep it, from what you know of how much they use it, and ask: keep, or shall you prepare the cancellation?"))
    return out


def late_nights(n, days=5):
    """(nights past 00:30, nights looked at, the latest time) when it happened on three or more of them."""
    ev = [e for e in jsonl(P.data("activity.jsonl"), n.timestamp() - (days + 1) * 86400) if not e.get("idle")]
    latest = {}
    for e in ev:
        t = dt.datetime.fromtimestamp(e["t"])
        if (t.hour == 0 and t.minute >= 30) or 1 <= t.hour < 5:
            night = (t - dt.timedelta(hours=5)).date()
            latest[night] = max(latest.get(night, t), t)
    nights = {(dt.datetime.fromtimestamp(e["t"]) - dt.timedelta(hours=5)).date() for e in ev}
    recent = sorted(nights)[-days:]
    hit = [x for x in recent if x in latest]
    if len(hit) < 3:
        return None
    return len(hit), len(recent), max(latest[x] for x in hit).strftime("%H:%M")


def seen_of_them():
    """What his records show about their days, to make the goal question concrete (two things at most)."""
    bits = []
    try:
        import handwork
        hs, _ = handwork.handwork(21)
        top = next((h for h in hs if h["kind"] == "checked"), None)
        if top:
            bits.append(f"they come back to {top['name']} about {top['visits_a_day']:g} times a day")
    except Exception:
        pass
    try:
        import habits
        hb = [h for h in habits.habits(21, 3) if h.get("days", 0) >= 3]
        if hb:
            said = (hb[0].get("examples") or [hb[0].get("subject", "")])[0]
            bits.append(f"what they ask you for most is \"{str(said).strip().rstrip('.')[:60]}\"")
    except Exception:
        pass
    return bits[:2]


def goal_question(d, n):
    goals = read(P.data("tracking", "goals.json"), []) or []
    if any(isinstance(g, dict) for g in goals) or len(d["goal_asked"]) >= GOAL_TIMES:
        return []
    if d["goal_asked"] and n.timestamp() - d["goal_asked"][-1] < 7 * 86400:
        return []
    first = min([e.get("t", n.timestamp()) for e in jsonl(P.data("activity.jsonl"))[:1]] + [n.timestamp()])
    days = int((n.timestamp() - first) / 86400)
    if days < 3:
        return []
    seen = seen_of_them()
    return [("GOAL", "goal", "goal",
             f"After {days} days together you still do not know what they are working towards, so everything you do for them is guesswork. Ask one question, at the end, in one sentence: "
             "the one thing they most want to move this month. "
             + (f"What you have seen, to make the question concrete and never to answer it for them: {'; '.join(seen)}. " if seen else "")
             + "On an answer: goals.py add it with its why, say in a clause what you will do for it on your own, and ask nothing more today.")]


def worn(n):
    try:
        import homecoming
        return bool(homecoming.state(n).get("short"))
    except Exception:
        return False


def candidates(d, n):
    c = loose_ends(d, n) + views(d, n) + goal_question(d, n)
    t = n.timestamp()
    out, had = [], set()
    for kind, i, sub, text in c:
        if i in had or i in d["settled"] or d["quiet"].get(sub, 0) > t:
            continue
        had.add(i)
        r = d["raised"].get(i, [])
        if kind == "LOOSE END" and r:
            continue
        if kind == "VIEW" and (len(r) >= 2 or (r and t - r[-1] < 7 * 86400)):
            continue
        if kind == "GOAL" and r and t - r[-1] < 7 * 86400:
            continue
        out.append((kind, i, sub, text))
    return out


def pick(n=None, d=None, keep=True):
    """The one thing to bring up now: (kind, id, text) or None. The calendar as read today is remembered on the way."""
    n = n or now()
    own = d is None
    d = d if d is not None else load()
    before = len(d["seen"])
    remember_calendar(d, n)
    if own and keep and len(d["seen"]) != before:
        save(d)
    t = n.timestamp()
    recent = sorted(x for v in d["raised"].values() for x in v)
    today = [x for x in recent if dt.datetime.fromtimestamp(x).date() == n.date()]
    if len(today) >= PER_DAY or (recent and t - recent[-1] < GAP_H * 3600) or not (7 <= n.hour < 23) or worn(n):
        return None
    c = candidates(d, n)
    return (c[0][0], c[0][1], c[0][3]) if c else None


def line(p):
    return f"{p[0]} ({p[1]}): {p[2]}" if p else ""


def main(a):
    d, n = load(), now()
    if a[:1] == ["raised"] and len(a) == 2:
        d["raised"].setdefault(a[1], []).append(n.timestamp())
        if a[1] == "goal":
            d["goal_asked"].append(n.timestamp())
        save(d)
        return 0
    if a[:1] == ["settled"] and len(a) >= 2:
        d["settled"][a[1]] = {"t": n.timestamp(), "said": " ".join(a[2:])[:200]}
        save(d)
        print("Settled: it will not come up again.")
        return 0
    if a[:1] == ["no"] and len(a) == 2:
        sub = next((s for _k, i, s, _t in loose_ends(d, n) + views(d, n) + goal_question(d, n) if i == a[1]), "goal" if a[1] == "goal" else None)
        d["settled"][a[1]] = {"t": n.timestamp(), "said": "they did not want it brought up"}
        if sub:
            d["quiet"][sub] = n.timestamp() + QUIET_DAYS * 86400
        if a[1] == "goal":
            d["goal_asked"] += [n.timestamp()] * GOAL_TIMES
        save(d)
        names = {"appointment": "how an appointment went", "told": "whether something you told them is sorted", "desk": "what waits on their desk", "goal": "their goals",
                 "nights": "their late nights", "renewal": "a renewal coming up"}
        print(f"Noted: you will not bring up {names.get(sub, 'that')} for {QUIET_DAYS} days." if sub else "Noted.")
        return 0
    if a[:1] == ["list"]:
        remember_calendar(d, n)
        c = candidates(d, n)
        print(f"{len(c)} thing{'s' if len(c) != 1 else ''} you would bring up, one per sitting:" if c else "Nothing you would bring up by yourself right now.")
        for kind, i, _s, text in c:
            print(f"- {kind} ({i}): {text[:160]}")
        for i, v in sorted(d["settled"].items(), key=lambda kv: -kv[1].get("t", 0))[:5]:
            print(f"  settled {dt.datetime.fromtimestamp(v['t']):%d %b}: {i} {('- ' + v['said']) if v.get('said') else ''}")
        save(d)
        return 0
    p = pick(n, d)
    save(d)
    if "--json" in a:
        print(json.dumps({"kind": p[0], "id": p[1], "text": p[2]} if p else {}, ensure_ascii=False))
    elif p:
        print(line(p))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
