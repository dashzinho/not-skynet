"""What Assistant learned about them lately, for them to look over: every fact added to or changed in their profile and
every note written or updated, read from the brain's own history (each change there is a commit). They stay in charge
of what is remembered: a tap on a line asks Assistant to correct or remove it.

  learned.py [days=7]      the line to say, and a page (learned.html)
  learned.py --count [days]   how many facts and notes, nothing shown
  learned.py --nudge       for the nudger: one line, at most once a week, only when there is something to look over

Nothing here changes the brain. Forgetting goes through forget.py, which asks first."""
import html, os, re, subprocess, sys, time
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

STAMP = P.data("learned.last")
SKIP = (("log/",) if P.SHARED else ()) + ("journal/", "raw/", "abilities/", "skills/", "cloud-routines/", "proposals/")      # not facts about them
WEEK = 7 * 86400
NOT_NOTES = ("instructions.md", "BRAIN.md") + (("index.md", "AGENTS.md") if P.SHARED else ())
FRONT = ("---", "sources:", "updated:", "#") + (("from:", "type:", "summary:", "personal:") if P.SHARED else ())


def git(*a):
    try:
        r = subprocess.run(["git", "-C", P.KNOWLEDGE, "-c", "core.quotepath=false", *a], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=12)
    except (OSError, subprocess.SubprocessError):            # no git, or it hangs: nothing to show, never a crash
        return ""
    return r.stdout if r.returncode == 0 else ""


def base(days):
    """The brain as it was `days` ago: the last commit before then, or its very first one if it is younger."""
    b = git("log", "-1", f"--before={days} days ago", "--format=%H").strip()
    return b or (git("rev-list", "--max-parents=0", "HEAD").split() or [""])[0]


def changes(days):
    """{file: {"new": bool, "added": [lines]}} for the notes and the profile, since `days` ago."""
    b = base(days)
    if not b:
        return {}
    new = {l.split("\t", 1)[1].strip() for l in git("diff", "--name-status", "--diff-filter=A", b, "HEAD").splitlines() if "\t" in l}
    out, cur, diff = {}, None, git("diff", "--unified=0", "--no-color", b, "HEAD", "--", "*.md").splitlines()
    gone = {l[1:].strip() for l in diff if l.startswith("-") and not l.startswith("--- ")}
    for l in diff:
        if l.startswith("+++ "):
            cur = l[6:].rstrip("\t") if l.startswith("+++ b/") else None      # (git ends a name that has a space with a tab)
            if cur and (cur.startswith(SKIP) or cur in NOT_NOTES or cur.startswith("selfreview")):
                cur = None
            if cur:
                out[cur] = {"new": cur in new, "added": []}
        elif cur and l.startswith("+") and not l.startswith("+++"):
            t = l[1:].strip()
            if t and not t.startswith(FRONT) and t not in gone:         # (a line that only moved is nothing new)
                out[cur]["added"].append(t)
    return {f: v for f, v in out.items() if v["added"]}


def sections(text):
    """{fact line: the profile heading it stands under}"""
    sec, m = "", {}
    for l in text.splitlines():
        if l.startswith("#"):
            sec = l.lstrip("# ").strip()
        elif l.strip():
            m[l.strip()] = sec
    return m


def gather(days):
    ch = changes(days)
    where, added, held = {}, [], {}
    profile = [f for f in ch if f.startswith("me/")] if P.SHARED else [os.path.basename(P.PROFILE)]
    for prof in profile:
        try:
            with open(os.path.join(P.KNOWLEDGE, prof), encoding="utf-8") as f:
                where.update(sections(f.read()) if not P.SHARED else {l.strip(): title(prof) for l in f})
        except OSError:
            pass
        added += ch.get(prof, {}).get("added", [])
        held.update(dict.fromkeys(ch.get(prof, {}).get("added", []), prof))
    facts = []
    for t in added:
        if not t.startswith(("-", "*")) or t not in where:        # only a fact that is still there (not one since rewritten)
            continue
        m = re.search(r"\s*\((\d{4}-\d\d-\d\d)\)\s*$", t)
        facts.append({"text": (t[:m.start()] if m else t).lstrip("-* ").strip(), "when": m[1] if m else "", "section": where[t] or "About you", "file": held[t]})
    notes = [{"file": f, "new": v["new"], "lines": len(v["added"]), "title": title(f)} for f, v in sorted(ch.items()) if f not in profile]
    return facts, notes


def personal(rel):
    """Marked so in a brain of its own: never put on screen unasked."""
    try:
        with open(os.path.join(P.KNOWLEDGE, rel), encoding="utf-8") as f:
            return P.SHARED and bool(re.search(r"(?m)^personal:\s*true", f.read().split("\n---", 1)[0]))
    except OSError:
        return False


def title(rel):
    try:
        for l in open(os.path.join(P.KNOWLEDGE, rel), encoding="utf-8"):
            if l.startswith("# "):
                return l[2:].strip()
    except OSError:
        pass
    return os.path.splitext(os.path.basename(rel))[0].replace("-", " ").capitalize()


TOPICS = 5            # at most this many topics to open: the smallest parts of the profile share one, "Other"
PER_TOPIC = 8         # lines shown in a topic (the rest are counted)


def page(facts, notes, days, say=""):
    """An overview with a tile per part of the profile, each opening its facts (screen/explore.js): however much was
    learned, what is on screen at once stays a handful of lines that can be read and tapped."""
    e = html.escape
    by = {}
    for f in facts:
        by.setdefault(f["section"], []).append(f)
    groups = sorted(by.items(), key=lambda kv: -len(kv[1]))
    room = TOPICS - (1 if notes else 0)
    if len(groups) > room:
        groups = groups[:room - 1] + [("Other", [f for _, fs in groups[room - 1:] for f in fs])]
    keys = {sec: f"p{i + 1}" for i, (sec, _) in enumerate(groups)}          # (never from the heading: two can read alike, one can be called Notes)
    key = lambda name: keys[name]
    h = ["<h1>What I learned about you</h1>"]
    if not facts and not notes:
        return h[0] + f'<p class="muted">The last {days} days</p><div class="callout">Nothing new was written down in that time.</div>'
    tiles = [f'<div class="stat" data-label="{e(sec, quote=True)}" data-value="{len(fs)}" data-note="new or changed" data-open="{key(sec)}"></div>' for sec, fs in groups]
    if notes:
        tiles.append(f'<div class="stat" data-label="Notes" data-value="{len(notes)}" data-note="written or updated" data-open="notes"></div>')
    h.append(f'<section data-overview data-say="{e(say, quote=True)}"><p class="muted">The last {days} days. Open a part, then tap a line to correct or remove it.</p>'
             f'<div class="stats">{"".join(tiles)}</div></section>')
    for sec, fs in groups:
        n = len(fs)
        h.append(f'<section data-detail="{key(sec)}" data-title="{e(sec, quote=True)}" data-say="{n} thing{"s" if n != 1 else ""} here. Tap one that is wrong."><ul>')
        for f in fs[:PER_TOPIC]:
            ask = e(f'About what you noted on me: "{f["text"][:220]}". That is not right.', quote=True)
            h.append(f'<li data-ask="{ask}">{e(f["text"])}</li>')
        h.append("</ul>" + (f'<p class="muted">And {n - PER_TOPIC} more: ask me for the rest.</p>' if n > PER_TOPIC else "") + "</section>")
    if notes:
        h.append(f'<section data-detail="notes" data-title="Notes" data-say="{len(notes)} note{"s" if len(notes) != 1 else ""}. Tap one to read it."><div class="cards">')
        for n in notes[:PER_TOPIC]:
            ask = e(f'Show me your note "{n["title"]}" ({n["file"]}).', quote=True)
            h.append(f'<div class="card" data-ask="{ask}"><h3>{e(n["title"])}</h3><p>{"New" if n["new"] else "Updated"}, {n["lines"]} line{"s" if n["lines"] != 1 else ""}</p></div>')
        h.append("</div>" + (f'<p class="muted">And {len(notes) - PER_TOPIC} more: ask me for the rest.</p>' if len(notes) > PER_TOPIC else "") + "</section>")
    return "".join(h)


def line(facts, notes, days):
    if not facts and not notes:
        return f"I wrote down nothing new about you in the last {days} days."
    span = "This week" if days == 7 else f"In the last {days} days"
    f = f"{len(facts)} thing{'s' if len(facts) != 1 else ''} about you" if facts else ""
    n = f"{len(notes)} note{'s' if len(notes) != 1 else ''}" if notes else ""
    got = f"I noted {f}" + (f" and worked on {n}" if n else "") if f else f"I worked on {n}"
    return f"{span} {got}. Tell me if any of it is wrong."


def main(a):
    days = next((int(x) for x in a if x.isdigit()), 7)
    days = max(1, min(90, days))
    if "--nudge" in a:
        try:
            last = float(open(STAMP, encoding="utf-8").read().strip())
        except (OSError, ValueError):
            last = 0.0
            with open(STAMP, "w", encoding="utf-8") as f:           # the first week starts now: nothing to look over on day one
                f.write(str(time.time()))
            return 0
        if time.time() - last < WEEK:
            return 0
        since = max(7, min(90, int((time.time() - last) / 86400) + 1))      # everything since the last offer: a quiet week is not lost
        facts, notes = ([x for x in found if not personal(x["file"])] for found in gather(since))
        if not facts:
            return 0                                                         # nothing yet: asked again later, offered when there is
        say = f"I've put what I learned about you {'this week' if since <= 8 else 'lately'} on screen: {len(facts)} thing{'s' if len(facts) != 1 else ''}. Tell me if any of it is wrong."
        P.page("learned.html", page(facts, notes, since, say), quiet=True)
        with open(STAMP, "w", encoding="utf-8") as f:                        # only once the page is there
            f.write(str(time.time()))
        print(say)
        return 0
    facts, notes = gather(days)
    if "--count" in a:
        print(f"{len(facts)} facts, {len(notes)} notes"); return 0
    say = line(facts, notes, days)
    print(say)
    P.page("learned.html", page(facts, notes, days, say))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
