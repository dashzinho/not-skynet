"""What they keep having to ask for: the evidence for taking things on unasked.

Reads the record of what they said ({BRAIN}/raw) over the last weeks, with no model, and prints the subjects that
come back on several different days: how often, on how many days, at what time of day, whether they ask to KNOW
something (a status, a recap, "anything new?": something Assistant could look at by himself and tell them) or to have
something DONE ("play", "open": at most a shortcut), a few of their own sentences, and whether something that runs
by itself already covers it (the schedule, an ability's check, a watch).

    habits.py [--days 21] [--min-days 3] [--json]

The nightly review reads this and turns what is asked to be known, again and again, into something he does himself
(see the self-improve skill: "Take it on yourself"). Nothing is changed by this tool."""
import collections, datetime as dt, glob, json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

# words that say nothing about the subject
STOP = set("""a an the this that these those it its is are was were be been being am do does did done doing have has had having i me my mine you your yours he him his she her they them their we us our
and or but so if then than as of for to in on at by from with about into over under up down out off not no yes yeah okay ok please just like can could would should will shall may might must
what which who whom whose when where why how any some all one two three first last next new more most other another same also too very really now today tonight tomorrow yesterday morning evening
tell show give get got go going goes went come take took make made let know think thought want wanted need needed say said see saw look looking check checking put use using try trying open opened
thing things stuff something anything everything nothing way time times bit lot right well actually maybe still again already ever never always here there assistant hey uh um er so yes
quick quickly kind sort type current currently whole full little much many sure fine good great nice thanks thank sorry mean means doing able ask asked asking going gonna wanna
yourself myself himself itself screen page window display voice say stop wait start run running work working fix fixed done
through because back though ahead app apps application without before after while until since during between against around across behind
talk talking speak speaking hear heard listen sound said saying told answer question reply respond word words sentence
day days week weeks month hour hours minute minutes second moment later soon early late yet
yep nope hmm huh oh ah wow hello bye test testing tested fact basically literally probably guess idea ideas point case example
side part rest end top bottom left middle front place number numbers name names list lists item items one ones both each every either neither
long short big small high low old same different better best worse worst easy hard fast slow free ready possible
call called calling keep kept keeping leave left feel felt seem seems happen happened happening change changed changing
remember forget forgot understand understood believe hope wonder care matter mind wrong correct true false real exactly
show showed shown tell give gave given find found send sent read write wrote set add added remove removed update updated
help helping please stuff okay alright sorry people person guy guys man someone anyone everyone nobody
doe ha wa thi hi""".split())
# asks to know (he could look by himself) / asks to have done
# (as the sentence opens, after "hey Assistant", "okay so", "can you": a "what" in the middle of a sentence asks nothing)
KNOW = re.compile(r"^(?:(?:hey |ok |okay |so |and |also |now |then |well |uh |um |alright )*(?:assistant[, ]+)?(?:(?:can|could|will|would) you |please )?(?:also |just |quickly )?)*"
                  r"(?:any|anything|what|how|when|where|which|who|is there|are there|is (?:my|the)|are (?:my|the)|did|has|have (?:i|you|we|they)|do i have|"
                  r"(?:do|run|give me|show me|tell me|check|go through|look at|take a look at|summari[sz]e|recap)\b[^.?!]{0,40}\b(?:brief\w*|recap|status|update|news|overview|summary|e-?mails?|inbox|cart|basket|portfolio|positions?|calendar|agenda|parcels?|orders?|prices?|weather|matches|scores?|deadline)|"
                  r"status|recap|update on)\b", re.I)
DO = re.compile(r"^(?:(?:can|could|will|would) you |please |hey assistant[, ]+|assistant[, ]+)*(?:play|open|close|launch|start|stop|pause|skip|send|put|dock|undock|turn|set|switch|restart|mute|unmute|type|move|snap|increase|lower|raise)\b", re.I)
PARTS = (("morning", 5, 12), ("afternoon", 12, 18), ("evening", 18, 23), ("night", 23, 29))


def stem(w):
    w = w.lower()
    for suf in ("ings", "ing", "ies", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[:-len(suf)] + ("y" if suf == "ies" else "")
    return w


def said(days):
    """[(day 'YYYY-MM-DD', hour, text)] of what they said, bracketed notes left out."""
    out, since = [], time.time() - days * 86400
    for f in sorted(glob.glob(os.path.join(P.RAW, "*.jsonl"))):
        try:
            if os.path.getmtime(f) < since - 86400:
                continue
            for ln in open(f, encoding="utf-8", errors="replace"):
                try:
                    d = json.loads(ln)
                except ValueError:
                    continue
                t = str(d.get("text") or "").strip()
                if d.get("role") != "user" or d.get("kind", "turn") != "turn" or not t or t.startswith("[") or d.get("t", 0) < since:
                    continue
                when = dt.datetime.fromtimestamp(d["t"])
                out.append((when.strftime("%Y-%m-%d"), when.hour, t))
        except OSError:
            pass
    return out


def covered_by():
    """Names and texts of everything that already runs by itself: [(name, words)]."""
    out = []

    def read(p, default):
        try:
            return json.load(open(p, encoding="utf-8-sig"))
        except (OSError, ValueError):
            return default
    for e in read(os.path.join(P.CONFIG, "schedule.json"), []):
        if isinstance(e, dict) and e.get("name"):
            out.append((e["name"], f"{e['name']} {e.get('prompt') or ''}"))
    for a in P.abilities():
        m = a["manifest"]
        if a["on"] and m.get("nudges"):
            out.append((f"the {a['name']} check", f"{a['name']} {m.get('description') or ''} " + " ".join(str(g.get("name") or "") for g in m["nudges"])))
    for w in read(P.data("watches.json"), []):
        if isinstance(w, dict):
            out.append((f"the watch on {w.get('name')}", str(w.get("name") or "")))
    # what he has already taken on and written down (brain/tracking/duties.md), and the briefing that starts by itself
    try:
        for ln in open(P.data("tracking", "duties.md"), encoding="utf-8"):
            if ln.startswith("- ") and ":" in ln:
                out.append((ln[2:].split(":")[0].strip(), ln))
    except OSError:
        pass
    if (read(os.path.join(P.CONFIG, "settings.json"), {}) or {}).get("autoBriefing") is True:
        out.append(("the briefing on arrival", "brief briefing onboarding"))
    return [(n, {stem(x) for x in re.findall(r"[a-z]{3,}", t.lower())}) for n, t in out]


def habits(days=21, min_days=3):
    rows = said(days)
    used_days = sorted({d for d, _, _ in rows})
    by = collections.defaultdict(list)
    for day, hour, t in rows:
        # (contractions are no subject: "I'm", "don't", "it's")
        words = [stem(w) for w in re.findall(r"(?<![A-Za-z'])[A-Za-z][A-Za-z&-]{2,}(?![A-Za-z']*')", re.sub(r"\b\w+['\u2019]\w+\b", " ", t)) if w.lower() not in STOP]
        words = [w for w in words if w not in STOP and len(w) >= 3]
        if len(t.split()) < 4 or not words:
            continue
        for w in set(words):
            by[w].append((day, hour, t))
    cover = covered_by()
    out = []
    for w, hits in by.items():
        ds = {d for d, _, _ in hits}
        if len(ds) < min_days:
            continue
        know = sum(1 for _, _, t in hits if KNOW.search(t) and not DO.search(t))
        do = sum(1 for _, _, t in hits if DO.search(t))
        know_days = len({d for d, _, t in hits if KNOW.search(t) and not DO.search(t)})
        if know_days < min_days and do < 3:
            continue                                         # mentioned in passing on several days, never really asked for
        hours = collections.Counter(next(n for n, a, b in PARTS if a <= (h if h >= 5 else h + 24) < b) for _, h, _ in hits)
        part, part_n = hours.most_common(1)[0]
        usual = round(sorted(h for _, h, _ in hits)[len(hits) // 2])
        ex = []
        asked_first = sorted(hits, key=lambda x: (not (KNOW.search(x[2]) and not DO.search(x[2])), len(x[2])))
        for _, _, t in asked_first:
            if 4 <= len(t.split()) <= 20 and not any(t.lower()[:25] == e.lower()[:25] for e in ex):
                ex.append(t[:140])
            if len(ex) == 3:
                break
        out.append({"subject": w, "requests": len(hits), "days": len(ds), "of_days": len(used_days), "last": max(ds), "mostly": part, "share": round(part_n / len(hits), 2),
                    "usual_hour": usual, "kind": "know" if know_days >= min_days and know >= do else "do" if do > know else "mixed", "know": know, "do": do, "know_days": know_days,
                    "covered_by": [n for n, ws in cover if w in ws][:3], "examples": ex})
    # one subject per group of sentences: a word whose sentences are nearly all another, more frequent word's is left out
    out.sort(key=lambda h: (h["kind"] != "know", -h.get("know_days", 0), -h["days"], -h["requests"], h["subject"]))    # (the same order every run)
    kept = []
    for h in out:
        mine = {t for _, _, t in by[h["subject"]]}
        if any(len(mine & {t for _, _, t in by[k["subject"]]}) >= 0.7 * len(mine) for k in kept):
            continue
        kept.append(h)
    return kept, len(used_days), len(rows)


def main(a):
    num = lambda flag, d: int(a[a.index(flag) + 1]) if flag in a and a.index(flag) + 1 < len(a) and a[a.index(flag) + 1].isdigit() else d
    days, min_days = num("--days", 21), num("--min-days", 3)
    hs, used, n = habits(days, min_days)
    if "--json" in a:
        print(json.dumps({"days_used": used, "requests": n, "habits": hs}, ensure_ascii=False)); return 0
    if not hs:
        print(f"Nothing comes back on {min_days} or more days yet ({n} requests on {used} days)."); return 0
    print(f"What they asked for on {min_days} or more different days ({n} requests on {used} days of use, last {days} days):")
    for h in hs[:25]:
        kind = {"know": "asks to KNOW (you could look by yourself and tell them)", "do": "asks to have DONE (a shortcut at most)", "mixed": "both asked about and asked for"}[h["kind"]]
        cov = f"already runs by itself: {', '.join(h['covered_by'])}" if h["covered_by"] else "NOTHING runs by itself for it yet"
        print(f"- {h['subject']}: asked about on {h.get('know_days', 0)} days, {h['requests']} requests on {h['days']} of {h['of_days']} days, mostly in the {h['mostly']} (around {h['usual_hour']}h), last {h['last']}. {kind}; {cov}.")
        for e in h["examples"]:
            print(f"    \"{e}\"")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
