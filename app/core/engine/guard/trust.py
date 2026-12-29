"""How far they let Assistant go on his own, kind of thing by kind of thing. A new colleague asks before everything;
one you have worked with for a year does the routine and tells you after. This keeps that standing: every answer to
"shall I ...?" is noted, and a kind of thing they have said yes to again and again is proposed, once, to be done
without asking and reported afterwards. One sentence from them takes it back.

    trust.py log AREA "KIND" yes|no      an answer to a question of his ("calendar" "tasks from mail" yes)
    trust.py can AREA "KIND"             prints act (do it, then tell them) or ask
    trust.py set AREA "KIND" act|ask     only on their word: "just do that from now on" / "ask me again for that"
    trust.py list                        a line to say, then every kind, and a page (trust.html)
    trust.py json                        (the app)
    trust.py --nudge                     (the app) the kind that is ripe to be proposed, and the sentence that accepts it

AREA: mail, calendar, tasks, parcels, shopping, files, pc, notes, money, messages, accounts. KIND: the same few
words every time ("tasks from mail", "label and mark read", "tidy downloads").

Some things are asked every time, whatever was said before, and can never be set to act: sending a message or a
mail to anyone, answering an invitation, paying, buying or ordering, cancelling, deleting, installing, signing in
or changing an account. Only plainly harmless kinds (labelling, filing, noting, adding a task or an entry) can be
set to act at all. This list keeps the manners; it is not the lock. The locks are the safety check on commands
(app/core/engine/guard/guard.py) and the check on connector tools that send or delete (app/core/engine/guard/guard_send.py).
Kept in the brain (trust.json): theirs, never in the product."""
import html, json, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("tracking", "trust.json")
AREAS = ("mail", "calendar", "tasks", "parcels", "shopping", "files", "pc", "notes", "money", "messages", "accounts")
ALWAYS_ASK_AREAS = ("money", "messages", "accounts", "shopping")
# Asked every time. Stems, wherever they stand in a word ("reorder", "resend", "unsubscribe", "orders", "booked"):
# (2 Dec 2026 review: a list of whole words let "reorder the usual groceries", "answer routine mails", "clean out old
# downloads" and "invite people to meetings" be set to act.)
ALWAYS_ASK = re.compile(r"send|sent\b|repl[yi]|forward|messag|\btext|whatsapp|\bsms\b|^e? ?mail\b|\be? ?mail(?:s|ing)? (?:to|back|it|them|him|her)\b|mail\w* .* to\b|write back|writ\w* to\b|respond|answer|invit|rsvp|resched|"
                        r"\bpost|publish|share|tweet|upload|pay|buy|bought|purchas|order|check ?out|basket|cart\b|book|reserv|restock|subscri|cancel|transfer|trad(?:e|ing)|donat|bid\b|"
                        r"delet|remov|eras|wipe|empty|trash|purg|\bclear|clean|discard|overwrit|shred|recycl|\bbin\b|format|uninstall|install|upgrad|updat\w* (?:all|apps?|drivers?|windows|software|programs?)|"
                        r"renew|confirm|submit|top ?up|sign(?:ing|s)? ?(?:in|up)|log(?:ging|s)? ?in|login|password|credential|accept|declin|agree|\bkill|\brun\b|execut|\bdownload(?:ing|ed)?\b(?! folder)|archiv|unsubscri|block (?:a |the )?(?:sender|contact|number)", re.I)
# ...and what may be done unasked must also plainly be one of these harmless things (so a kind in another language,
# or in words nobody thought of, stays asked):
HARMLESS = re.compile(r"\b(?:label|mark|file|sort|tidy|note|add|create|put|close|rename|move|arrange|prepare|draft|open|track|log|remind|tag|group|pin|"
                      r"tasks?|events?|entr(?:y|ies)|reminders?|folders?|blocks?|notes?|lists?)\b", re.I)
MAX_KIND = 60
RIPE = 5                 # yeses in a row before it is proposed
QUIET_DAYS = 14          # a no within these days: not proposed
E = lambda s: html.escape(str(s), quote=True)


def load():
    d = P.read_kept(FILE, {})
    # a kind that the rules above no longer allow to be done unasked is asked again, whatever the file says
    for v in (d.get("kinds") or {}).values() if isinstance(d.get("kinds"), dict) else []:
        if isinstance(v, dict) and v.get("level") == "act" and locked(v.get("area", ""), v.get("kind", "")):
            v["level"] = "ask"; d["_demoted"] = True
    d["kinds"] = {k: v for k, v in (d.get("kinds") or {}).items() if isinstance(v, dict)} if isinstance(d.get("kinds"), dict) else {}
    return d


def save(d):
    P.write_kept(FILE, d)


def norm(kind):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", str(kind).lower())).strip()


def key(area, kind):
    return f"{area}: {norm(kind)}"


def locked(area, kind):
    """Asked every time, whatever was said before: an area that is always asked, a kind that sends, pays, orders,
    deletes, installs or signs in (in any form of the word), or one that is not plainly a harmless thing."""
    k = norm(kind)
    return area in ALWAYS_ASK_AREAS or bool(ALWAYS_ASK.search(k)) or not HARMLESS.search(k)


def ripe(d, now=None):
    """Kinds they have said yes to RIPE times running, no refusal lately, still on 'ask': the most yeses first."""
    now = now or time.time()
    out = []
    for k, v in d["kinds"].items():
        if v.get("level", "ask") != "ask" or locked(v.get("area", ""), v.get("kind", "")):
            continue
        # (said no to the proposal itself: not again for two months; twice: never)
        if v.get("declined", 0) >= 2 or now - v.get("declined_at", 0) < 60 * 86400:
            continue
        if v.get("run", 0) >= RIPE and now - v.get("no_at", 0) > QUIET_DAYS * 86400:
            out.append((v.get("run", 0), k, v))
    return [(k, v) for _, k, v in sorted(out, key=lambda x: (-x[0], x[1]))]


def page(d):
    rows = sorted(d["kinds"].items(), key=lambda kv: (kv[1].get("level") != "act", kv[0]))
    acts = [v for _, v in rows if v.get("level") == "act"]
    h = ["<h1>What I do without asking</h1><p class='muted'>Kind by kind, from your answers. Say \"ask me again for that\" and I ask again.</p>",
         f'<div class="stats"><div class="stat" data-label="I do and tell you after" data-value="{len(acts)}"></div>'
         f'<div class="stat" data-label="I ask first" data-value="{len(rows) - len(acts)}"></div>'
         f'<div class="stat" data-label="Always asked" data-value="5" data-note="sending, paying, deleting, installing, accounts"></div></div>']
    if rows:
        h.append("<table><tr><th>Area</th><th>What</th><th>How</th><th>Your answers</th></tr>" + "".join(
            f"<tr><td>{E(v.get('area'))}</td><td>{E(v.get('kind'))}</td><td class='{'good' if v.get('level') == 'act' else ''}'>{'I do it, then tell you' if v.get('level') == 'act' else 'always asked' if locked(v.get('area', ''), v.get('kind', '')) else 'I ask first'}</td>"
            f"<td class='num'>{v.get('yes', 0)} yes, {v.get('no', 0)} no</td></tr>" for _, v in rows) + "</table>")
    else:
        h.append('<div class="callout">Nothing yet: I ask before I change anything of yours, and I keep count of your answers.</div>')
    P.page("trust.html", "".join(h), quiet=True)


def main(a):
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__); return 0 if a else 2
    cmd, d = a[0], load()
    if cmd == "json":
        print(json.dumps(d["kinds"], ensure_ascii=False)); return 0
    if cmd == "--nudge":
        r = ripe(d) if (P.settings() or {}).get("offers") is not False else []
        if r:
            k, v = r[0]
            print(f"You say yes every time I ask about {v['kind']} in your {v['area']}. Shall I just do it from now on and tell you after?")
            print(f"OFFER: Yes. From now on do this without asking and tell me after: {v['kind']} ({v['area']}). Record it with trust.py set {v['area']} \"{v['kind']}\" act, and confirm in one short sentence.")
            print(f"DECLINE: declined {v['area']} {v['kind']}")
        return 0
    if d.pop("_demoted", None):
        save(d)
    if cmd == "declined" and len(a) >= 3:                     # (the app) they said no to the proposal itself
        v = d["kinds"].get(key(a[1].lower(), " ".join(a[2:])))
        if v:
            v["declined"] = v.get("declined", 0) + 1; v["declined_at"] = round(time.time())
            save(d)
        return 0
    if cmd == "list":
        acts = [v for v in d["kinds"].values() if v.get("level") == "act"]
        if not d["kinds"]:
            print("I ask before I change anything of yours. As you answer, I learn what I can simply do.")
        elif acts:
            print(f"I do {len(acts)} kind{'s' if len(acts) != 1 else ''} of thing without asking and tell you after: " + ", ".join(f"{v['kind']} ({v['area']})" for v in acts[:4])
                  + (f" and {len(acts) - 4} more" if len(acts) > 4 else "") + ". Sending, paying and deleting I always ask.")
        else:
            print("So far I ask first for everything. Sending, paying and deleting I will always ask.")
        for k, v in sorted(d["kinds"].items()):
            print(f"- {k}: {v.get('level', 'ask')}, {v.get('yes', 0)} yes, {v.get('no', 0)} no, {v.get('run', 0)} in a row")
        page(d)
        print("Display page written: trust.html")
        return 0
    if cmd in ("log", "can", "set"):
        if len(a) < 3 or a[1].lower() not in AREAS:
            print(f"usage: trust.py {cmd} AREA \"KIND\"" + (" yes|no" if cmd == "log" else " act|ask" if cmd == "set" else "") + f"   (AREA: {', '.join(AREAS)})"); return 2
        area, kind = a[1].lower(), norm(a[2])
        if not kind:
            print("Say what kind of thing in a few words."); return 2
        if len(kind) > MAX_KIND:                              # (never cut: the end of a long kind may be what makes it one to ask about)
            print(f"A kind is a few words ({MAX_KIND} letters at most), the same every time: \"tasks from mail\", \"label and mark read\"."); return 2
        k = key(area, kind)
        v = d["kinds"].get(k)
        if cmd == "can":
            print("ask" if locked(area, kind) or not v or v.get("level") != "act" else "act"); return 0
        if v is None:
            v = d["kinds"][k] = {"area": area, "kind": kind, "level": "ask", "yes": 0, "no": 0, "run": 0, "since": round(time.time())}
        if cmd == "log":
            ans = (a[3] if len(a) > 3 else "").lower()
            if ans not in ("yes", "no"):
                print("The answer is yes or no."); return 2
            if ans == "yes":
                v["yes"] = v.get("yes", 0) + 1; v["run"] = v.get("run", 0) + 1
            else:
                v["no"] = v.get("no", 0) + 1; v["run"] = 0; v["no_at"] = round(time.time())
                if v.get("level") == "act":                      # a no to something he did by himself: he asks again
                    v["level"] = "ask"
            v["last"] = round(time.time())
            save(d); page(d)
            left = RIPE - v["run"]
            print(f"Noted: {ans} to {kind} ({area})." + (" That one is asked every time, whatever the count." if locked(area, kind) else
                                                        " You do it yourself and tell them after." if v["level"] == "act" else
                                                        " It is ripe: it will be proposed to them once, by itself." if left <= 0 and ans == "yes" else ""))
            return 0
        lvl = (a[3] if len(a) > 3 else "").lower()
        if lvl not in ("act", "ask"):
            print("act (do it, then tell them) or ask."); return 2
        if lvl == "act" and locked(area, kind):
            print("That is asked every time and cannot be changed here: sending, paying, ordering, deleting, installing and accounts always need their yes, "
                  "and only plainly harmless kinds (labelling, filing, noting, adding a task or an entry) can be done unasked."); return 1
        v["level"] = lvl; v["set_at"] = round(time.time())
        if lvl == "ask":
            v["run"] = 0; v["no_at"] = round(time.time())
        save(d); page(d)
        print(f"From now on: {kind} ({area}) is " + ("done without asking, and told after." if lvl == "act" else "asked first again."))
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    try:
        with P.lock(FILE):
            sys.exit(main(sys.argv[1:]))
    except TimeoutError as e:
        print(f"Not done: {e}."); sys.exit(1)
