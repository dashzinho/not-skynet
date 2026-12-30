"""Assistant health: how well he hears, answers and behaves, from his own logs.
- Writes the display page health.html (stats and day-by-day charts).
- Writes state/marks/selfreview-input.md: every failure with examples, his corrections, his feedback, the repairs Assistant did
  on himself and requests he repeats, for the nightly self-review (skill self-improve).
- analyse(since, until) is also used by fixguard.py to compare before and after a change.
Usage: selfreport.py [--days 7] [--no-page]    Prints a one-line summary to speak from.
--no-page is the nightly review's: no page; it prints the whole digest with what faults.py found, over every day since
the last review that counted. A review counts when its report holds the two codes that stand in the middle and at the
end of that digest. (A review that kept only the last lines of each tool, and never opened the digest, was over in no
time and reported that nothing was worth changing.)"""
import collections, datetime as dt, html, json, os, re, secrets, statistics, sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

CORR = re.compile(r"\b(i said|i meant|no,? (?:i|it'?s)|not what i (?:said|asked)|let me finish|you(?:'re| are) cutting me|that'?s wrong|you didn'?t (?:answer|hear)|why didn'?t you)\b", re.I)
REPEAT_SKIP = {"assistant", "could", "would", "please", "there", "about", "what", "that", "this", "with", "have", "your", "just", "like",
               "then", "they", "them", "show", "tell"}


def jl(p):
    try:
        return [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    except (OSError, ValueError):
        out = []
        try:
            for l in open(p, encoding="utf-8"):
                try:
                    out.append(json.loads(l))
                except ValueError:
                    pass
        except OSError:
            pass
        return out


DAY_MARK = re.compile(r"\d\d:\d\d:\d\d --- day (\d{4}-\d\d-\d\d)\s*$")
TIMED = re.compile(r"([01]\d|2[0-3]):([0-5]\d):([0-5]\d) ")
ROLL_BACK = 600      # a line this many seconds before the one above it is a new day; less is two writers out of order


def _secs(t):
    return int(t[:2]) * 3600 + int(t[3:5]) * 60 + int(t[6:8])


def _mark(line):
    """The date a "--- day" line carries, or None (also for a message that only looks like one, or a wrong date)."""
    m = DAY_MARK.match(line)
    if not m:
        return None
    try:
        return dt.date.fromisoformat(m.group(1))
    except ValueError:
        return None


def dated(lines, end_day):
    """[(datetime, text)] for log lines that carry only a time of day.
    From the first "--- day YYYY-MM-DD" line on (written at every start and whenever the date changes), the date lines
    alone decide: a clock set back an hour, or a line from another writer, never moves a day.
    A stretch before the first one (an older Assistant wrote it) gets a new day only where the clock really jumps back,
    a late line from just before midnight staying on its own day; it is then counted back from the first date line
    (from end_day, the file's last change, when the file has none)."""
    rows = [l for l in lines if TIMED.match(l)]
    first = next((i for i, l in enumerate(rows) if _mark(l)), len(rows))
    days = [None] * len(rows)
    # the old stretch: day numbers relative to its first line
    off, last = 0, None
    rel = []
    for l in rows[:first]:
        t = _secs(l[:8])
        if last is None:
            last = t
        elif last - t > ROLL_BACK:
            off += 1; last = t
        elif t - last > 86400 - 2 * ROLL_BACK:
            rel.append(off - 1); continue              # written just before midnight, landed just after it
        else:
            last = max(last, t)
        rel.append(off)
    if first < len(rows):
        anchor = _mark(rows[first])
        if rel and last is not None and last - _secs(rows[first][:8]) > ROLL_BACK:
            anchor -= dt.timedelta(days=1)              # the old stretch ended later in the day than the date line: the day before
    else:
        anchor = end_day
    for i, r in enumerate(rel):
        days[i] = anchor - dt.timedelta(days=(rel[-1] if rel else 0) - r) if rel else anchor
    day = None
    for i in range(first, len(rows)):
        day = _mark(rows[i]) or day
        days[i] = day
    out = []
    for l, d in zip(rows, days):
        if _mark(l) or d is None:
            continue
        out.append((dt.datetime.combine(d, dt.time.fromisoformat(l[:8])), l[9:]))
    return out


def read_log():
    log = []
    for p in [P.LOG_OLD, P.LOG]:
        if not os.path.exists(p):
            continue
        lines = open(p, encoding="utf-8", errors="replace").read().splitlines()
        log += dated(lines, dt.datetime.fromtimestamp(os.path.getmtime(p)).date())
    return log


def analyse(since, until=None):
    """Everything health knows about one stretch of time, as a dict (counts, examples, rates per 100 requests)."""
    until = until or dt.datetime.now() + dt.timedelta(minutes=1)
    inside = lambda t: since <= t < until
    sys.path.insert(0, P.RECORD)
    import raw
    conv = [c for c in raw.turns() if inside(dt.datetime.fromtimestamp(c.get("t", 0)))]
    feedback = [dict(f, kind=f.get("what", "")) for f in raw.entries(kinds=["feedback"]) if inside(dt.datetime.fromtimestamp(f.get("t", 0)))]
    heals = [h for h in jl(P.data("heal.jsonl")) if inside(dt.datetime.fromtimestamp(h.get("t", 0)))]
    log = [x for x in read_log() if inside(x[0])]
    per_day = collections.defaultdict(collections.Counter)
    examples = collections.defaultdict(list)

    def add(kind, when, text=""):
        per_day[when.date().isoformat()][kind] += 1
        if text and len(examples[kind]) < 8:
            examples[kind].append(f"{when:%d %b %H:%M}  {text[:160]}")
    def ear(l):
        """The listener's event on this line, or None (only a line the listener wrote: never his words or a reply that
        happen to mention a failure; 23 Nov 2026: asking "why was that a false cut-in?" counted as one)."""
        if not l.startswith("ear {"):
            return None
        try:
            e = json.loads(l[4:])
            return e if isinstance(e, dict) else None
        except ValueError:
            return None
    evs = [ear(l) for _, l in log]
    echo = []                                # (seconds he spoke, dB his voice was quieter at the microphone): app/features/ears/echo.py
    for i, (t, l) in enumerate(log):
        e = evs[i]
        if e is not None:
            k = e.get("e")
            if k == "wakeignored":
                add("false wakes (not his voice)", t)        # not answered at all (ears/listener.py not_him)
            elif k == "wake":
                # (after an idle wake the voice score comes several lines later)
                vs = next((x for x in evs[i + 1:i + 10] if x and x.get("e") == "wakevoice"), None)
                voice = vs["score"] if vs and isinstance(vs.get("score"), (int, float)) else None
                if voice is not None and voice < 0.25:
                    add("false wakes (not his voice)", t); continue
                nothing = False
                for x in evs[i + 1:i + 14]:
                    if x and x.get("e") == "text":
                        break
                    if x and x.get("e") == "cancelled" and "voice" not in json.dumps(x):
                        nothing = True; break
                # A wake word not clearly his that then heard nothing was not him missed: it was the television
                # (24 Nov 2026: "16 of 115 wake-ups heard nothing" sent a review after a fault that was not there;
                # none of the 34 logged had his voice on the wake word).
                if nothing and voice is not None and voice < 0.5:
                    add("false wakes (not his voice)", t); continue
                add("wakes", t)
                if nothing:
                    add("wake heard nothing", t)
            elif k == "rejected": add("rejected as not him", t, str(e.get("text") or ""))
            elif k == "filtered" and e.get("why") == "loop": add("trimmed as a loop", t, l)
            elif k == "filtered" and e.get("why") == "caption": add("dropped as a subtitle credit", t, str(e.get("text") or ""))
            elif k == "text": add("requests heard", t)
            elif k == "echo" and isinstance(e.get("quieter_db"), (int, float)) and (e.get("seconds") or 0) >= 1:
                echo.append((float(e["seconds"]), float(e["quieter_db"]), e.get("over_room_db") if isinstance(e.get("over_room_db"), (int, float)) else None))
            elif k == "error" and "echo cancellation" in str(e.get("message") or ""): add("echo cancellation stopped", t, str(e.get("message"))[:120])
        elif l.startswith("false cut-in"): add("false cut-ins", t, l)
        elif l.startswith(("harness error", "claude error")): add("Claude errors", t, l)
        elif l.startswith("ear exited"): add("listener restarts", t)
        elif l.startswith("--- server start"): add("server starts", t)
        elif l.startswith("not spoken"): add("replies not spoken", t, l)
        elif l.startswith("closing a leftover session"): add("leftover sessions", t)
    # (only what he repaired: a row with "repair": false is a report, e.g. a page that did not fit or a schedule entry
    # missed while the PC was off. 15 Dec 2026: every row was counted, and fixguard.py judges a merge by this rate.
    # Rows from before the field count as they did.)
    for h in heals:
        if h.get("repair") is False:
            continue
        add("self-repairs", dt.datetime.fromtimestamp(h["t"]), f'{h.get("part")}: {h.get("why")} -> {h.get("action")}')

    lat, corrections, repeats = [], [], collections.Counter()
    for i, c in enumerate(conv):
        if c.get("role") != "user":
            continue
        nxt = next((p for p in conv[i + 1:i + 4] if p.get("role") == "assistant"), None)
        if nxt and 0 <= nxt["t"] - c["t"] < 600:
            lat.append(nxt["t"] - c["t"])
        if CORR.search(c.get("text", "")):
            prev = next((p["text"] for p in reversed(conv[max(0, i - 3):i]) if p.get("role") == "assistant"), "")
            corrections.append(f'{dt.datetime.fromtimestamp(c["t"]):%d %b %H:%M}  he said: "{c["text"][:140]}"  after Assistant: "{prev[:100]}"')
        k = " ".join(w for w in re.findall(r"[a-z]{4,}", c.get("text", "").lower()) if w not in REPEAT_SKIP)[:40]
        if len(k.split()) >= 2:
            repeats[" ".join(sorted(set(k.split()))[:3])] += 1
    tot = collections.Counter()
    for v in per_day.values():
        tot.update(v)
    n = tot["requests heard"]
    per100 = lambda x: round(100 * x / n, 1) if n else 0.0
    rates = {
        "requests": n,
        "wakes": tot["wakes"],
        "wake miss %": round(100 * tot["wake heard nothing"] / tot["wakes"], 1) if tot["wakes"] else 0.0,
        "rejected %": round(100 * tot["rejected as not him"] / max(1, tot["wakes"]), 1) if tot["wakes"] else 0.0,
        "false cut-ins /100": per100(tot["false cut-ins"]),
        "Claude errors /100": per100(tot["Claude errors"]),
        "corrections /100": per100(len(corrections)),
        "listener restarts /100": per100(tot["listener restarts"]),
        "self-repairs /100": per100(tot["self-repairs"]),
    }
    if echo:                                 # how much of his own voice the microphone no longer hears, weighted by how long he spoke
        rates["echo quieter dB"] = round(sum(s * d for s, d, _ in echo) / sum(s for s, _, _ in echo), 1)
    return {"per_day": per_day, "examples": examples, "tot": tot, "lat": lat, "corrections": corrections, "repeats": repeats,
            "feedback": feedback, "heals": heals, "rates": rates, "echo": echo}


def sessions_cost(since, home=None):
    """What his sessions cost and how fast they were, from Claude Code's own transcripts of Assistant's sessions (it runs
    in his home folder): per session the context at the start and the end, the cache rebuilds (a large cache write
    after the first call: the conversation written again, after a pause past the cache's hour or a change early in it),
    the tools used most, and the turns that took longest. For the nightly review: where tokens and seconds go."""
    import glob
    home = home or os.path.expanduser("~")
    d = os.path.join(home, ".claude", "projects", re.sub(r"[^A-Za-z0-9]", "-", home))
    out = []
    for f in sorted(glob.glob(os.path.join(d, "*.jsonl")), key=os.path.getmtime):
        if dt.datetime.fromtimestamp(os.path.getmtime(f)) < since:
            continue
        calls, seen, tools, prompts, waits, pend, used = [], set(), collections.Counter(), 0, [], None, False
        reqs, cur, run, runs = [], None, [], []         # per request: its words and cost; runs of browser steps
        for line in open(f, encoding="utf-8", errors="replace"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            t = o.get("timestamp")
            if o.get("type") == "user" and isinstance((o.get("message") or {}).get("content"), str) and not o.get("isMeta"):
                prompts += 1
                pend, used = t, False
                words = re.sub(r"\[[^\]]*\]\s*", "", o["message"]["content"]).strip()[:80]   # without his context lines
                cur = {"text": words, "cost": 0.0}
                reqs.append(cur)
                if len(run) >= CHROME_RUN:
                    runs.append(run)
                run = []
            elif o.get("type") == "assistant":
                m = o.get("message") or {}
                u = m.get("usage") or {}
                if u and m.get("id") not in seen:
                    seen.add(m.get("id"))
                    calls.append((u.get("cache_read_input_tokens", 0), u.get("cache_creation_input_tokens", 0), u.get("input_tokens", 0), u.get("output_tokens", 0)))
                    if cur is not None:
                        cur["cost"] += equiv(*calls[-1])
                for c in m.get("content") or []:
                    if c.get("type") == "tool_use":
                        n = c.get("name", "")
                        if n.startswith("mcp__"):
                            n = n.split("__")[1] + ":" + n.split("__")[-1]
                        tools[n] += 1
                        used = True
                        if "chrome" in n or "Browser" in n:
                            url = str((c.get("input") or {}).get("url") or "")
                            run.append(re.sub(r"^https?://(?:www\.)?([^/]+).*$", r"\1", url) if url else "")
                        elif len(run) >= CHROME_RUN:
                            runs.append(run)
                            run = []
                        else:
                            run = []
                    elif c.get("type") == "text" and pend and t:
                        try:
                            waits.append(((dt.datetime.fromisoformat(t.replace("Z", "+00:00")) - dt.datetime.fromisoformat(pend.replace("Z", "+00:00"))).total_seconds(), used))
                        except ValueError:
                            pass
                        pend = None
        if len(run) >= CHROME_RUN:
            runs.append(run)
        if not calls or prompts < 1:
            continue
        ctx = [r + w + i for r, w, i, _ in calls]
        rebuilds = [w for _, w, _, _ in calls[1:] if w > 8000]
        out.append({"file": os.path.basename(f)[:8], "start": dt.datetime.fromtimestamp(os.path.getmtime(f)), "prompts": prompts,
                    "calls": len(calls), "ctx_start": ctx[0], "ctx_end": ctx[-1], "written": sum(w for _, w, _, _ in calls),
                    "read": sum(r for r, _, _, _ in calls), "out": sum(o for _, _, _, o in calls), "rebuilds": rebuilds,
                    "tools": tools, "waits": waits, "reqs": reqs,
                    "runs": [(len(r), max(set(x for x in r if x) or {"?"}, key=r.count)) for r in runs]})
    return out


CHROME_RUN = 8             # browser steps in a row for one request: a candidate for a command line of its own


def equiv(read, write, fresh, output):
    """A call's cost in input-token equivalents: a cache write ~1.25x, a cache read ~0.1x, output ~5x."""
    return fresh + 1.25 * write + 0.1 * read + 5 * output


def cost_lines(sess):
    """The cost section of the review input: totals, the biggest sessions, rebuilds, heavy tools, slow first answers."""
    if not sess:
        return ["- (no Claude Code sessions in this stretch)"]
    calls = sum(s["calls"] for s in sess)
    written, read = sum(s["written"] for s in sess), sum(s["read"] for s in sess)
    # in input-token equivalents: a cache write costs ~1.25-2x an input token, a read ~0.1x
    lines = [f"- {len(sess)} sessions, {sum(s['prompts'] for s in sess)} requests, {calls} model calls; context at a session's start "
             f"{statistics.median([s['ctx_start'] for s in sess]) / 1000:.0f}k tokens (median), at its end {statistics.median([s['ctx_end'] for s in sess]) / 1000:.0f}k",
             f"- cache written {written / 1e6:.2f}M tokens, read {read / 1e6:.1f}M: writes cost ~15x a read, so rebuilds below are the waste to cut",
             f"- calls per request: {calls / max(1, sum(s['prompts'] for s in sess)):.1f} (each one re-reads the whole context)"]
    rb = [(s, w) for s in sess for w in s["rebuilds"]]
    if rb:
        lines.append(f"- cache rebuilds (conversation written again): {len(rb)}, {sum(w for _, w in rb) / 1000:.0f}k tokens; most in "
                     + ", ".join(f"{s['file']} ({s['start']:%d %b %H:%M}, {len(s['rebuilds'])}x)" for s in sorted(sess, key=lambda s: -len(s["rebuilds"]))[:3] if s["rebuilds"]))
    big = sorted(sess, key=lambda s: -s["read"])[:3]
    lines.append("- costliest sessions: " + "; ".join(f"{s['file']} {s['start']:%d %b %H:%M}: {s['prompts']} requests, {s['calls']} calls, "
                                                     f"{s['ctx_start'] / 1000:.0f}k->{s['ctx_end'] / 1000:.0f}k" for s in big))
    tools = collections.Counter()
    for s in sess:
        tools.update(s["tools"])
    lines.append("- tools used most (a long run of clicks or screenshots on one page is a candidate for a CLI or a skill): "
                 + ", ".join(f"{n} {c}" for n, c in tools.most_common(10)))
    reqs = [r for s in sess for r in s.get("reqs", []) if r["cost"] > 0]
    if reqs:
        lines.append(f"- cost per request: {statistics.mean(r['cost'] for r in reqs) / 1000:.1f}k input-token equivalents on "
                     f"average (median {statistics.median(r['cost'] for r in reqs) / 1000:.1f}k); the costliest: "
                     + "; ".join(f'"{r["text"][:50]}" {r["cost"] / 1000:.0f}k' for r in sorted(reqs, key=lambda r: -r["cost"])[:3]))
    runs = collections.Counter()
    for s in sess:
        for n, site in s.get("runs", []):
            runs[site] += n
    if runs:
        lines.append("- long runs of browser steps for one request (each step re-reads the whole context; a site done this way "
                     "again and again wants a command line of its own, the onboard-app skill): "
                     + ", ".join(f"{site} {n} steps" for site, n in runs.most_common(5)))
    both = [w for s in sess for w in s["waits"] if 0 <= w[0] < 900]
    waits = sorted(w for w, _ in both)
    if waits:
        plain, tooled = [w for w, u in both if not u], [w for w, u in both if u]
        lines.append(f"- time to the first words of an answer: median {statistics.median(waits):.1f} s, slowest "
                     + ", ".join(f"{w:.0f} s" for w in waits[-3:][::-1])
                     + (f"; answers that needed no tool: median {statistics.median(plain):.1f} s ({len(plain)})" if plain else "")
                     + (f"; answers after tools: median {statistics.median(tooled):.1f} s ({len(tooled)}): the silence he sits "
                        f"through, cut it with a spoken first line, fewer steps, or a one-call tool" if tooled else ""))
    loads = tools.get("ToolSearch", 0)
    if loads:
        lines.append(f"- tool loads (ToolSearch): {loads} model calls spent only on loading tools; skill loads (Skill): {tools.get('Skill', 0)}")
    if statistics.median([s["ctx_start"] for s in sess]) > START_BUDGET:
        lines.append(f"- over budget: a session starts at {statistics.median([s['ctx_start'] for s in sess]) / 1000:.0f}k tokens "
                     f"(budget {START_BUDGET // 1000}k): something that is not his (other skills, connectors, instructions) "
                     f"is riding along on every call")
    return lines


START_BUDGET = 62000       # tokens a fresh session may weigh before its first words. Raised from 42k on 12 Dec 2026: measured 59k median, about 22k of it his own prompt (instructions, abilities, profile, journal, notes) and the rest Claude Code's tools, skills and connectors; nothing redundant enough to cut 17k without losing rules


def heard_lines(log):
    """How long he waits between finishing a sentence and Assistant acting on it (the listener reports it with each request)."""
    waits = []
    for _t, l in log:
        if l.startswith("ear ") and '"e": "text"' in l:
            try:
                w = json.loads(l[4:]).get("waited")
            except ValueError:
                w = None
            if isinstance(w, (int, float)):
                waits.append(w)
    if not waits:
        return []
    waits.sort()
    return [f"- after he stops talking, his request is taken after {statistics.median(waits):.1f} s (median; {waits[int(len(waits) * .9)]:.1f} s "
            f"for the slowest tenth, {len(waits)} requests): under about one second feels like a person"]


def open_lines(log):
    """Open conversation (app/features/ears/openconv.py): each decision without his name, judged by what they did next. A
    table by reason, numbers only; the log has no words of what was refused."""
    evs = []
    for t, l in log:
        if l.startswith("ear {"):
            try:
                evs.append((t, json.loads(l[4:])))
            except ValueError:
                pass
        elif l.startswith("open conversation: closed (they said goodbye)"):
            evs.append((t, {"e": "goodbye"}))
    rows = collections.defaultdict(list)
    for i, (t, e) in enumerate(evs):
        if e.get("e") != "open":
            continue
        after = [(x, (u - t).total_seconds()) for u, x in evs[i + 1:] if (u - t).total_seconds() <= 60]
        what = "refused" if not e.get("meant") else "taken" if e.get("live") else "would have taken"
        if what == "taken":                     # (the first of these after it is what came of the take itself)
            own = next((k for k, (x, _) in enumerate(after) if x.get("e") in ("text", "cancelled")), -1)
            after = after[own + 1:]
        within = lambda s, *kinds: any(x.get("e") in kinds and d <= s for x, d in after)
        rows[(what, str(e.get("why")))].append({
            "voice": e.get("voice"), "pc": e.get("pc"), "soon": e.get("soon"), "named": within(15, "wake"),
            "stopped": within(15, "bargein", "stop"), "bye": within(60, "goodbye"), "alone": not within(60, "text")})
    if not rows:
        return []
    lines = ["", "## Open conversation: what was taken or refused without his name, and what they did next",
             "| | times | voice (median) | the PC's sound alike | his name within 15 s | cut in or stopped within 15 s | goodbye within 60 s | nothing more within 60 s |",
             "|---|---|---|---|---|---|---|---|"]
    n = lambda v, k: sum(1 for r in v if r[k])
    for (what, why), v in sorted(rows.items()):
        voice = [r["voice"] for r in v if isinstance(r["voice"], (int, float))]
        lines.append(f"| {what}: {why} | {len(v)} | {f'{statistics.median(voice):.2f}' if voice else '-'} | {n(v, 'pc')} | {n(v, 'named')} | {n(v, 'stopped')} | {n(v, 'bye')} | {n(v, 'alone')} |")
    asked = [r for (what, _), v in rows.items() if what == "refused" for r in v if r["soon"] is not None]
    if asked:
        would = [r for r in asked if r["soon"]]
        lines.append(f"- any words in the first minute (\"openSoon\") would have taken {len(would)} of {len(asked)} refused for their words, {n(would, 'named')} of which were followed by his name")
    lines.append("- a refusal followed by his name was probably wrong; a wrong take shows only if they stop him, which they rarely do, so wrong takes are "
                 "undercounted: this compares rules, it does not show that one is safe")
    return lines


def silence_lines(rows, since):
    """What he sits through: from his last word to the first sound of an answer (state/logs/turns.jsonl, mind/timing.js).
    Lines before v 2 are left out: their sound_ms was the moment a line was handed to the voice."""
    both = sorted(r["waited_ms"] + r["sound_ms"] for r in rows if r.get("v", 0) >= 2 and r.get("t", 0) >= since.timestamp()
                  and r.get("waited_ms") is not None and r.get("sound_ms") is not None)
    if not both:
        return []
    return [f"- from his last word to the first sound: {statistics.median(both) / 1000:.1f} s (median; {both[int(len(both) * .9)] / 1000:.1f} s "
            f"for the slowest tenth, {len(both)} requests)"]


def brain_lines(rows, now):
    """How often an answer had the brain beside it, over the last week (turns.jsonl: recalled, looked). To see, not to steer
    by: more is not by itself better, so no merge is judged by it."""
    first = min((r["t"] for r in rows if r.get("recalled") or r.get("looked")), default=0)      # (older lines do not know)
    week = [r for r in rows if first and max(first, (now - dt.timedelta(days=7)).timestamp()) <= r.get("t", 0) < now.timestamp()]
    if not week:
        return []
    n = lambda *ks: sum(1 for r in week if any(r.get(k) for k in ks))
    return [f"- the brain in a week of answers: in {round(100 * n('recalled', 'looked') / len(week))}% of {len(week)} requests "
            f"(pages came along with {n('recalled')}, it was looked at in {n('looked')})"]


# the two forms that name one fault each: a yes that was not taken, a word that was misheard. ("I said" and "no, I" are ordinary speech.)
AGAIN = {"a yes that was not taken": re.compile(r"\bi (?:already |just )?said,? (?:yes|yeah|yep|sure|go ahead)\b", re.I),
         "a word misheard": re.compile(r"\bi meant\b", re.I)}
AGAIN_DAYS, AGAIN_ON = 14, 3


def again_lines(turns, now):
    """A correction that comes back: on three days or more of the last fourteen. (In two days of evidence
    one that returns every few days looks like a one-off each time.)"""
    out, turns = [], list(turns)
    for what, rx in AGAIN.items():
        said = [(dt.datetime.fromtimestamp(c["t"]), c["text"]) for c in turns if c.get("role") == "user" and rx.search(c.get("text") or "")]
        said = [x for x in said if now - dt.timedelta(days=AGAIN_DAYS) <= x[0] < now]
        days = {t.date() for t, _ in said}
        if len(days) >= AGAIN_ON:
            out.append(f"- {what}: they said so on {len(days)} days of the last {AGAIN_DAYS}, so it is no one-off. The latest: "
                       + "; ".join(f'{t:%d %b %H:%M} "{text[:120]}"' for t, text in said[-2:]))
    return out


# The nights: [{at, codes, done}] in the brain's upkeep. done: its report held both codes.
NIGHTS, KEEP_NIGHTS = P.data("upkeep", "selfreview-nights.json"), 40


def nights():
    try:
        with open(NIGHTS, encoding="utf-8") as f:
            return [r for r in json.load(f) if isinstance(r, dict) and r.get("at") and len(r.get("codes") or []) == 2]
    except (OSError, ValueError, TypeError):
        return []


def counted(rows):
    """The nights, each with whether its evidence was read: the last one is judged by the report as it stands now."""
    if rows and not rows[-1].get("done"):
        try:
            with open(P.data("selfreview-latest.md"), encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            text = ""
        rows[-1]["done"] = all(re.search(rf"\b{re.escape(c)}\b", text) for c in rows[-1]["codes"])
    return rows


def begin_night(now):
    """-> (how many days to look back, the two codes, whether the last one counted: None when there was none)"""
    rows = counted(nights())
    last = rows[-1]["done"] if rows else None
    if rows and not last and now.timestamp() - rows[-1]["at"] < 6 * 3600:      # (asked for again in the same run)
        row = rows.pop()
        last = rows[-1]["done"] if rows else None
    else:
        row = {"at": round(now.timestamp()), "codes": [secrets.token_hex(3), secrets.token_hex(3)], "done": False}
    since = next((r["at"] for r in reversed(rows) if r["done"]), rows[0]["at"] - 86400 if rows else now.timestamp())
    os.makedirs(os.path.dirname(NIGHTS), exist_ok=True)
    P.write_kept(NIGHTS, [*rows, row][-KEEP_NIGHTS:])
    return min(7, max(2, -int(-(now.timestamp() - since) // 86400))), row["codes"], last


def nights_line(now):
    """What came of the nights: how many reviews counted, and how the fixes that were made of them stand."""
    rows = counted(nights())
    if not rows or len(rows) == 1 and not rows[0]["done"]:       # (the very first night has nothing to tell yet)
        return ""
    first = max(dt.datetime.fromtimestamp(rows[0]["at"]).date(), now.date() - dt.timedelta(days=13))
    done = {dt.datetime.fromtimestamp(r["at"]).date() for r in rows if r["done"]}
    until = now.date() if now.date() in done else now.date() - dt.timedelta(days=1)      # (today's may still be reading, or to come)
    if until < first:
        return ""
    line = f"The nightly review counted on {sum(1 for d in done if d >= first)} of {(until - first).days + 1} days since {first:%d %b}."
    try:
        import fixes
        states = collections.Counter(x["state"] for x in fixes.load()["fixes"])
        if states:
            line += " Fixes on its record: " + ", ".join(f"{n} {s}" for s, n in states.most_common()) + "."
    except Exception as e:                       # (a record that cannot be read says so where the fixes are listed)
        line += f" Its fixes could not be counted ({type(e).__name__})."
    return line


def parts_lines(since):
    """What each part of Assistant took from the PC while nobody was using him (state/logs/parts.jsonl, sampled by the
    app): the footprint that must never be felt."""
    rows = [r for r in jl(P.data("logs", "parts.jsonl")) if r.get("t", 0) >= since.timestamp() and r.get("idle")]
    if not rows:
        # (said, not silent: a problem carried from earlier nights must see that there was nothing to judge it on)
        return ["- while idle: no samples in this period, so no part's idle budget could be judged"]
    by = collections.defaultdict(lambda: {"mb": [], "cpu": []})
    for r in rows:
        for name, v in (r.get("parts") or {}).items():
            by[name]["mb"].append(v.get("mb", 0)); by[name]["cpu"].append(v.get("cpu", 0))
    # (their own terminal on the stage and what they run in it is not his footprint)
    tot_mb = [sum(v.get("mb", 0) for n, v in (r.get("parts") or {}).items() if n != "terminal") for r in rows]
    tot_cpu = [sum(v.get("cpu", 0) for n, v in (r.get("parts") or {}).items() if n != "terminal") for r in rows]
    lines = [f"- while idle ({len(rows)} samples): {statistics.median(tot_mb) / 1024:.1f} GB of memory and {statistics.median(tot_cpu):.0f}% of one "
             f"processor core in all; by part (memory MB, % of a core): "
             + ", ".join(f"{n} {statistics.median(v['mb']):.0f} MB {statistics.median(v['cpu']):.0f}%"
                         for n, v in sorted(by.items(), key=lambda kv: -statistics.median(kv[1]["mb"]))[:8])]
    over = collections.Counter(n for r in rows for n in (r.get("over") or []))
    if over:
        last = {n: r["t"] for r in rows for n in (r.get("over") or [])}
        lines.append("- over their idle budget: " + ", ".join(
            f"{n} ({c} samples, last {dt.datetime.fromtimestamp(last[n]):%d %b %H:%M})" for n, c in over.most_common()))
    else:
        # (1 Dec 2026: "idle memory over budget" was carried three nights on samples from 24-25 Nov that were already
        # fixed; with no line saying so the review could never close it)
        lines.append(f"- every part within its idle budget ({len(rows)} idle samples): an open item about idle memory can be closed as fixed")
    return lines


def voice_lines(since):
    """His voice and the PC (state/logs/voice.jsonl, from the voice daemon): the natural voice's share of what he said
    (the number to maximise), every line his twin or Kokoro said and why, how fast replies started sounding, and the
    PC: level changes, games, modes."""
    ev = [e for e in jl(P.data("logs", "voice.jsonl")) if e.get("t", 0) >= since.timestamp()]
    if not ev:
        return ["- (nothing recorded yet)"]
    made = [e for e in ev if e.get("e") == "made" and e.get("by")]
    lines = []
    if made:
        nat = sum(1 for e in made if e["by"].startswith("chatterbox"))
        lines.append(f"- the natural voice said {nat} of {len(made)} lines ({100 * nat / len(made):.0f}%; "
                     f"{sum(1 for e in made if e['by'] == 'chatterbox-cache')} straight from its cache)")
        why = collections.Counter(f"{e['by']}: {e.get('why') or 'Kokoro chosen in settings'}" for e in made if not e["by"].startswith("chatterbox"))
        if why:
            lines.append("- said in another voice instead: " + "; ".join(f"{w} ({n})" for w, n in why.most_common(6)))
    first = collections.defaultdict(list)
    for e in ev:
        if e.get("e") == "first" and e.get("ms") is not None:
            first[e.get("by") or "?"].append(e["ms"] / 1000)
    if first:
        lines.append("- time from a reply's text to its first sound: " + "; ".join(
            f"{by} median {statistics.median(v):.2f} s, slowest {max(v):.1f} s ({len(v)})" for by, v in sorted(first.items())))
    res = [e for e in ev if e.get("e") == "resources"]
    if res:
        games = sorted({e.get("game") for e in res if e.get("game")})
        levels = collections.Counter(e.get("level") for e in res)
        modes = sorted({e.get("mode") for e in res if e.get("mode") not in (None, "auto")})
        lines.append(f"- the PC: {len(res)} changes; levels reached {dict(sorted((k, v) for k, v in levels.items() if k is not None))}"
                     + (f"; games {', '.join(games)}" if games else "") + (f"; modes {', '.join(modes)}" if modes else ""))
    eng = [e for e in ev if e.get("e") == "engine" and e.get("why")]
    if eng:
        lines.append("- the natural voice was let go: " + "; ".join(f"{dt.datetime.fromtimestamp(e['t']):%d %b %H:%M} {e['why']}" for e in eng[-5:]))
    return lines


def fit(lines, most=26000):
    """The digest as it is printed: whole, or its longest lines cut until it fits in one answer of a shell (30,000 characters;
    what is longer lands in a file such a run may not open)."""
    cut = max((len(l) for l in lines), default=0)
    while cut > 60 and sum(min(len(l), cut) + 5 for l in lines) > most:
        cut = int(cut * .85)
    short = [l if len(l) <= cut or l.startswith("READ, ") else l[:cut] + " ..." for l in lines]
    n = sum(a != b for a, b in zip(lines, short))
    return short if not n else [short[0], f"({n} lines are shortened here, each ends in \" ...\": whole in {P.data('selfreview-input.md')})", *short[1:]]


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 7
    now, night, codes, before = dt.datetime.now(), "--no-page" in sys.argv, None, None
    if night:
        back, codes, before = begin_night(now)
        days = max(back, days) if "--days" in sys.argv else back
    a = analyse(now - dt.timedelta(days=days))
    per_day, examples, tot, lat, corrections, repeats = a["per_day"], a["examples"], a["tot"], a["lat"], a["corrections"], a["repeats"]
    med = statistics.median(lat) if lat else 0
    p90 = sorted(lat)[int(len(lat) * .9)] if lat else 0
    summary = (f"Last {days} days: {tot['requests heard']} requests, replies after {med:.0f} s typically ({p90:.0f} s at worst for most). "
               f"{tot['wake heard nothing']} of {tot['wakes']} wake-ups heard nothing, {tot['rejected as not him']} rejected as not him, "
               f"{tot['false cut-ins']} false cut-ins, {tot['Claude errors']} Claude errors, {len(corrections)} corrections from him"
               + (f", and he repaired himself {tot['self-repairs']} times." if tot["self-repairs"] else "."))
    if a.get("echo"):
        # A small cut is a fault only where there was something to cut: his voice well above the room (15 dB). With a
        # film on or the person talking over him, what is left in the microphone is theirs. Stretches logged before the
        # room was measured are not judged.
        # (and only stretches of four seconds or more: the canceller needs a moment to adapt, so a one-second "Okay."
        # always measures poorly. 1 Dec 2026: six of seven "poor" stretches were one to four seconds long, the
        # seventh was him talking over Assistant.)
        low = sum(1 for s, d, over in a["echo"] if d < 8 and over is not None and over >= 15 and s >= 4)
        loud = sum(1 for _, d, over in a["echo"] if d < 8 and over is not None and over < 15)
        summary += (f" Echo cancellation: his own voice reached the microphone {a['rates']['echo quieter dB']:.0f} dB quieter over {len(a['echo'])} spoken stretches"
                    + (f" ({low} of them under 8 dB in a quiet room: look at those)" if low else "")
                    + (f" ({loud} under 8 dB with other sound in the room, where there is little to remove)" if loud and not low else "")
                    + (f"; it stopped {tot['echo cancellation stopped']} times." if tot["echo cancellation stopped"] else "."))

    dates = sorted(per_day)
    series = lambda k: ",".join(str(per_day[d][k]) for d in dates)
    labels = ",".join(dt.date.fromisoformat(d).strftime("%a") for d in dates)
    came = nights_line(now)
    page = [f'<h1 data-view="window">Assistant health</h1>', f'<p class="muted">Last {days} days · from his own logs · {dt.datetime.now():%a %d %b %H:%M}</p>', '<div class="stats">',
            f'<div class="stat" data-label="Requests" data-value="{tot["requests heard"]}" data-spark="{series("requests heard")}"></div>',
            f'<div class="stat" data-label="Typical reply" data-value="{med:.0f} s" data-note="p90 {p90:.0f} s"></div>',
            f'<div class="stat" data-label="Missed wake-ups" data-value="{tot["wake heard nothing"]} of {tot["wakes"]}" data-tone="{"warn" if tot["wakes"] and tot["wake heard nothing"] / tot["wakes"] > .15 else ""}"></div>',
            f'<div class="stat" data-label="Corrections" data-value="{len(corrections)}" data-tone="{"warn" if corrections else ""}"></div>',
            f'<div class="stat" data-label="Self-repairs" data-value="{tot["self-repairs"]}"></div>', "</div>"]
    if tot["wakes"]:
        heard = max(0, tot["wakes"] - tot["wake heard nothing"] - tot["rejected as not him"])
        page.append(f'<div class="chart" data-type="ring" data-title="Wake-ups that worked" data-value="{heard}" data-max="{tot["wakes"]}" data-centre="of {tot["wakes"]}"></div>')
    if dates:
        page.append(f'<div class="chart" data-type="bar" data-title="Problems per day" data-labels="{labels}" data-series=\'{json.dumps([{"name": k, "values": [per_day[d][k] for d in dates]} for k in ("wake heard nothing", "rejected as not him", "false cut-ins", "Claude errors")])}\'></div>')
        page.append(f'<div class="chart" data-type="line" data-title="Requests per day" data-labels="{labels}" data-values="{series("requests heard")}"></div>')
    if any(x.get("repair") is not False for x in a["heals"]):
        page.append("<h2>Repairs he did on himself</h2><ul>" + "".join(f'<li>{html.escape(dt.datetime.fromtimestamp(h["t"]).strftime("%a %H:%M"))} · {html.escape(h.get("part", ""))}: {html.escape(h.get("why", ""))} → {html.escape(h.get("action", ""))}</li>' for h in [x for x in a["heals"] if x.get("repair") is not False][-8:]) + "</ul>")
    if came:
        page.append(f'<p class="muted">{html.escape(came)}</p>')
    page.append("<h2>Latest corrections</h2><ul>" + "".join(f"<li>{html.escape(c)}</li>" for c in corrections[-6:]) + "</ul>" if corrections else "")
    if not night:                            # no window popping up at night
        P.page("health.html", "\n".join(page), quiet=True)

    md = [f"# Assistant self-review input ({dt.datetime.now():%Y-%m-%d %H:%M}, last {days} days)", "", summary, ""]
    if came and night:
        md += [came + (" THE LAST REVIEW DID NOT COUNT: its report lacks the two codes of what it was given to read. Its days are looked at again here." if before is False else ""), ""]
    if night:
        import faults
        md += ["## What went wrong by itself (faults.py; explain each, whether or not they noticed it)", *[f"- {x}" for x in faults.look(days) or ["nothing"]], ""]
    md += ["## Rates", *[f"- {k}: {v}" for k, v in a["rates"].items()], "", "## Counts per day"]
    for d in dates:
        md.append(f"- {d}: " + ", ".join(f"{k} {v}" for k, v in per_day[d].most_common()))
    for k, ex in examples.items():
        md += ["", f"## {k} (examples)"] + [f"- {e}" for e in ex]
    md += ["", "## His corrections and complaints (most telling: fix the cause)"] + [f"- {c}" for c in corrections[-25:]]
    try:
        sys.path.insert(0, P.RECORD)
        import raw
        md += again_lines(raw.turns(), now)
    except Exception as e:
        md += [f"- (corrections of the last two weeks could not be counted: {type(e).__name__})"]
    if night:
        md += ["", f"READ, code 1 of 2: {codes[0]}"]
    md += ["", "## His explicit feedback"] + [f'- {dt.datetime.fromtimestamp(f["t"]):%d %b %H:%M} {f.get("kind")}: "{f.get("about", "")[:140]}"' for f in a["feedback"][-25:]]
    md += ["", "## Repairs he did on himself, and what he reported (a part that keeps needing it has a cause to fix)"] + [f'- {dt.datetime.fromtimestamp(h["t"]):%d %b %H:%M} {"(report) " if h.get("repair") is False else ""}{h.get("part")}: {h.get("why")} -> {h.get("action")}{(" [what it said: " + str(h["detail"])[:300] + "]") if h.get("detail") else ""}' for h in a["heals"][-25:]]
    try:
        import openitems
        oi = openitems.open_items()
        if oi:
            md += ["", "## Open from earlier nights (openitems.py: seen again tonight? count it; three nights or waiting for him: act)"] + [
                f'- {x["key"]} ({len(x.get("nights", []))} night{"s" if len(x.get("nights", [])) != 1 else ""}, since {x.get("first")}'
                f'{", waits for his decision" if x.get("needs_him") else ""}): {x["problem"]}' + (f' [{x["evidence"][-1]}]' if x.get("evidence") else "") for x in oi]
    except Exception as e:
        md += ["", f"## Open from earlier nights: could not be read ({e})"]
    try:
        import fixes
        fx = fixes.waiting()
        md += ["", "## Your own fixes (from their record, evolve/fixes.py; nothing else says how a fix stands)", f'- {fx["say"]}'] + [
            f'- test again first: {x["key"]}: {x["why"]}' for x in fx.get("not_offered_test_again_first", [])] + [
            f'- they said no, for good: {x["key"]}: {x.get("problem")}' for x in fixes.refused(fixes.load())]
    except Exception as e:
        md += ["", f"## Your own fixes: {e}"]
    md += ["", "## Requests he repeats (candidates for an instant command in data/shortcuts.json, or a one-call tool)"] + [f"- {k}: {n} times" for k, n in repeats.most_common(15) if n >= 3]
    try:
        md += ["", "## Cost and speed of his sessions (tokens: every call re-reads the whole context)"] + cost_lines(sessions_cost(dt.datetime.now() - dt.timedelta(days=days)))
        md += ["", "## His voice and the PC (the natural voice's share is the number to maximise; the PC must never feel him)"] + voice_lines(dt.datetime.now() - dt.timedelta(days=days))
        since_ = dt.datetime.now() - dt.timedelta(days=days)
        log = [x for x in read_log() if x[0] >= since_]
        turns = jl(P.data("logs", "turns.jsonl"))
        md += heard_lines(log) + silence_lines(turns, since_) + brain_lines(turns, now) + parts_lines(since_) + open_lines(log)
    except Exception as e:                    # the transcripts are Claude Code's format: never let a change there stop the review
        md += ["", f"## Cost and speed: could not be read ({e})"]
    try:
        reps = [json.loads(l) for l in open(os.path.join(P.STATE, "apps", "repairs", "repairs.jsonl"), encoding="utf-8") if l.strip()]
        since = (dt.datetime.now() - dt.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S")
        reps = [r for r in reps if r.get("at", "") >= since]
    except (OSError, ValueError):
        reps = []
    if reps:
        md += ["", "## App CLIs he repaired while using them (check each kept repair was right; a rollback means the app still needs work)"] +             [f'- {r.get("at", "")[:16]} {r.get("app")}: {r.get("result")}: {r.get("what", "")[:140]}'
             + (f' (problems: {"; ".join(r.get("problems", [])[:2])[:160]})' if r.get("problems") else "")
             + (f' (not yet confirmed by a real run: {", ".join(r.get("untested"))})' if r.get("untested") else "") for r in reps[-15:]]
    md += ["", "## Things the listener dropped as noise (check none was really him)"] + [f"- {e}" for e in examples.get("dropped as a subtitle credit", [])] if tot["dropped as a subtitle credit"] else []
    os.makedirs(os.path.dirname(P.data("selfreview-input.md")), exist_ok=True)       # a fresh instance has no state yet
    if night:
        md += ["", f"READ, code 2 of 2: {codes[1]}. Both codes go on the first line of your report: without them this night does not count."]
    with open(P.data("selfreview-input.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    if night:
        print("\n".join(fit(md)))
        return
    print(summary + (" " + came if came else ""))
    print("Display page written: health.html; review digest: state/marks/selfreview-input.md")


if __name__ == "__main__":
    main()
