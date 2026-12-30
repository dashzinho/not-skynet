"""What went wrong by itself, as one plain list for the nightly review (the self-improve skill, step 1). The one place that
looks, at all three: the program, the wiki and the screen.

    faults.py [--days 1]

The program, from the app's own log and the record of repairs: checks and scheduled tasks that failed or were stopped, parts
restarted three times or more within an hour (so the restart did not help) or over their budget with no cure, the same thing
told them unasked three times or more in a day, and pages or files written more than fifty times in
a day. (26 Dec 2026: a check that had never once finished rewrote its page all day, and nothing in the night's input said so.)
The wiki, from what its own program notes of its readings and says is wrong: numbers, never a word of a page or a question.
The screen, from what it tells the log: errors, pages that did not fit, slowness, memory that grows.
figures() is the same two in numbers, for fixguard.py: a fix that made one of them worse is undone."""
import collections, datetime as dt, json, os, re, statistics, sys
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)
import selfreport as SR

MANY = 50
FAILED = re.compile(r'^(?:nudge check failed|watch: check failed|watch: could not be checked|schedule: "[^"]*" failed|notify: (?:not sent|no answer)|sentinel stopped|\w+ error )', re.I)
NUDGED = re.compile(r"^nudge(?: \([\w ]+\))?: (?!Heads up\. )")      # (what the nudger says by itself: no deadline of theirs, no goal of a match they follow)
REPORTED = "reported for the nightly review"               # (engine/run/footprint.js: over its budget, and a restart was no cure)
WRITTEN = re.compile(r"^display: (\S+) written ")
SCREEN = re.compile(r"^stage: (?:[\w-]+ in its own script|an update in place failed|.+ not painted after)|^stage failed ")
MISFIT = re.compile(r"^display: .+ did not fit the stage ")
SHOWN = re.compile(r"^stage: .+ \((?:full|over|detail)\)$")
PAINTED = re.compile(r"^stage: .+ painted \((\d+) ms\)$")
VITALS = "stage vitals: "
ENOUGH = 10                                                # pages, or looks at its memory, to say anything of the screen's speed or size
ACTION = re.compile(r"^(\d{4}-\d\d-\d\d) \d\d:\d\d:\d\d\s+(?:Write|Edit)\s+(.*)")


def counted(rows):
    """[(when, line)] -> one line for each failure, the most frequent first."""
    seen = {}
    for t, l in rows:
        k = re.sub(r"\d+", "#", l)[:90]                    # (the same failure with other numbers in it is the same failure)
        seen[k] = (seen.get(k, (0,))[0] + 1, l, t)
    return [f"failed {n} time{'s' if n != 1 else ''}, last {t:%d %b %H:%M}: {l[:200]}" for n, l, t in sorted(seen.values(), key=lambda x: -x[0])]


def faults(log, heals, actions, since):
    """log: [(when, line)]; heals: rows of heal.jsonl; actions: lines of actions.log."""
    out, writes, told = counted([(t, l) for t, l in log if t >= since and FAILED.match(l)]), collections.Counter(), collections.Counter()
    for t, l in log:
        if t < since:
            continue
        m = WRITTEN.match(l)
        if m:
            writes[(t.date().isoformat(), m[1])] += 1
        if NUDGED.match(l):
            told[(t.date().isoformat(), re.sub(r"\d+", "#", NUDGED.sub("", l))[:200])] += 1
    out += [f"told them {n} times on {day}, unasked: {line}" for (day, line), n in told.most_common() if n >= 3]
    parts, over = collections.defaultdict(list), collections.defaultdict(list)
    for h in heals:
        if h.get("t", 0) < since.timestamp():
            continue
        if str(h.get("action")).startswith(REPORTED):
            over[str(h.get("part"))].append(h)
        elif h.get("repair") is not False:
            parts[str(h.get("part"))].append(h)
    out += [f"over its budget, reported {len(hs)} time{'s' if len(hs) != 1 else ''}: {part}, last: {str(max(hs, key=lambda h: h['t']).get('why'))[:160]}" for part, hs in over.items()]
    for part, hs in parts.items():
        hs.sort(key=lambda h: h["t"])
        if any(b["t"] - a["t"] < 3600 for a, b in zip(hs, hs[2:])):
            out.append(f"restarts did not help: {part}, {len(hs)} repairs, last cause: {str(hs[-1].get('why'))[:160]}")
    for l in actions:
        m = ACTION.match(l.strip())
        if m and m[1] >= since.date().isoformat():
            writes[(m[1], os.path.basename(m[2].strip("'\"").replace("\\", "/")))] += 1
    out += [f"written {n} times on {day}: {name}" for (day, name), n in writes.most_common() if n > MANY]
    return out


def painted(log):
    """How long each page took to appear, in ms."""
    return [int(m[1]) for _, l in log if (m := PAINTED.match(l))]


def memory(log):
    """[(minutes since the screen started, MB its page holds)]"""
    out = []
    for _, l in log:
        try:
            v = json.loads(l[len(VITALS):]) if l.startswith(VITALS) else {}
        except ValueError:
            continue
        if v.get("heap"):
            out.append((v.get("mins") or 0, v["heap"]))
    return out


def screen(log, since):
    """log: all there is of it: what is slow or grows shows only beside the days before."""
    new, old = [x for x in log if x[0] >= since], [x for x in log if x[0] < since]
    out = counted([x for x in new if SCREEN.match(x[1]) or MISFIT.match(x[1])])
    now, was = painted(new), painted(old)
    if len(now) >= ENOUGH:
        ms, before = statistics.median(now), statistics.median(was) if len(was) >= ENOUGH else 0
        if ms > 2000 or before and ms > before * 1.5 + 200:
            out.append(f"slow: a page takes {ms:.0f} ms to appear" + (f", {before:.0f} ms in the days before" if before else ""))
    life = []                                              # (since it was last started: a new start begins small again)
    for mins, mb in memory(log):
        life = [*life, (mins, mb)] if life and mins >= life[-1][0] else [(mins, mb)]
    if memory(new) and len(life) >= ENOUGH and life[-1][0] - life[0][0] >= 12 * 60:
        q = len(life) // 4
        a, b = (statistics.median(mb for _, mb in part) for part in (life[:q], life[-q:]))
        if b > a * 1.5 and b - a > 50:
            out.append(f"memory grows: {a:.0f} MB, then {b:.0f} MB after {life[-1][0] / 60:.0f} hours")
    return out


def readings(since, until=None):
    """The counts of the wiki's readings in that time (learning/nights.jsonl)."""
    rows = SR.jl(os.path.join(P.BRAIN_SETTINGS, "nights.jsonl")) if P.SHARED else []
    return [n for n in rows if isinstance(n, dict) and since.timestamp() <= n.get("at", 0) < (until or dt.datetime.now()).timestamp()]


def its_program():
    """The wiki's own program, for what it says of itself; None without a wiki of its own."""
    if not P.SHARED:
        return None
    os.environ.update(BRAIN_HOME=P.SHARED_HOME, BRAIN_SETTINGS=P.BRAIN_SETTINGS)
    if P.SHARED_CODE not in sys.path:
        sys.path.append(P.SHARED_CODE)
    import brain
    return brain


def wiki(since):
    if not its_program():
        return []
    from brain import checks, health
    # (why a reading failed is another program's words, and may hold what it read: cut off)
    out = [re.sub(r" \(.*|(?<=\d\d:\d\d): .*", "", w, flags=re.S) for w in health.state()["wrong"]]
    had = readings(since)
    for key, what in (("lost", "memory questions lost their answer in a reading"), ("aside", "conversations were set aside, not understood")):
        if n := sum(r.get(key) or 0 for r in had):
            out.append(f"{n} {what}")
    asked, failed = checks.run()
    if len(failed) * 10 > len(asked):
        out.append(f"{len(failed)} of {len(asked)} memory questions are not answered")
    return out


def figures(since, until=None):
    """The wiki and the screen in numbers, each with how much it was counted on. What was not used has none."""
    until, out = until or dt.datetime.now(), {}
    try:
        log = [x for x in SR.read_log() if since <= x[0] < until]
        n = lambda rx: sum(1 for _, l in log if rx.match(l))
        if shown := n(SHOWN):
            out |= {"pages shown": shown, "screen errors /100 pages": round(100 * n(SCREEN) / shown, 1), "screen misfits /100 pages": round(100 * n(MISFIT) / shown, 1)}
        if took := painted(log):                           # (not its memory: that goes by how long it has been on)
            out |= {"pages painted": len(took), "screen ms": round(statistics.median(took), 1)}
        had = readings(since, until)
        aside = sum(r.get("aside") or 0 for r in had)
        if talks := aside + sum(r.get("read") or 0 for r in had):
            out |= {"conversations": talks, "wiki set aside %": round(100 * aside / talks, 1)}
        if its_program():
            from brain import checks
            asked, failed = checks.run()                   # (as it is now: there is no other)
            if asked:
                out |= {"questions": len(asked), "wiki unanswered %": round(100 * len(failed) / len(asked), 1)}
    except Exception as e:                                 # (no merge fails, nor its judgement, because of this)
        print(f"(the wiki or the screen could not be measured: {type(e).__name__})", file=sys.stderr)
    return out


def look(days=1):
    """All of it, one line each (also for the review's digest: selfreport.py)."""
    try:
        with open(P.data("actions.log"), encoding="utf-8", errors="replace") as f:
            actions = f.read().splitlines()
    except OSError:
        actions = []
    log, since = SR.read_log(), dt.datetime.now() - dt.timedelta(days=days)
    l = []
    for part, look in (("program", lambda: faults(log, SR.jl(P.data("heal.jsonl")), actions, since)), ("wiki", lambda: wiki(since)), ("screen", lambda: screen(log, since))):
        try:
            l += [f"{part}: {x}" for x in look()]
        except Exception as e:                             # (one that cannot be looked at hides neither of the others)
            l.append(f"{part}: could not be looked at ({type(e).__name__})")
    return l


def main(a):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    l = look(int(a[a.index("--days") + 1]) if "--days" in a else 1)
    print("\n".join(f"- {x}" for x in l) if l else "Nothing failed by itself.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
