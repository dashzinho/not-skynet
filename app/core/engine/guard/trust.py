"""What Assistant does with their things without asking, kind of thing by kind of thing. He does what he was asked and says
so after; asked first are only what always needs their yes, and a kind they said no to or want to be asked about.
One sentence from them moves a kind.

    trust.py log AREA "KIND" yes|no      an answer to a question of his ("calendar" "tasks from mail" yes)
    trust.py can AREA "KIND"             prints act (do it, then tell them) or ask
    trust.py set AREA "KIND" act|ask     only on their word: "just do that from now on" / "ask me first for that"
    trust.py list                        a line to say, then every kind, and a page (trust.html)
    trust.py json                        (the app)
    trust.py --nudge                     (the app) the kind that is ripe to be proposed, and the sentence that accepts it

AREA: mail, calendar, tasks, parcels, shopping, files, pc, notes, money, messages, accounts. KIND: the same few
words every time ("tasks from mail", "label and mark read", "tidy downloads").

Some things can never be set to act: buying, paying or moving money, selling, installing, uninstalling, sending or
publishing as them, deleting for good, switching off a protection. This list keeps the manners; it is not the lock.
The locks are the safety check on commands (app/core/engine/guard/guard.py) and the check on connector tools that send
or delete (app/core/engine/guard/guard_send.py).
Kept in the brain (trust.json): theirs, never in the product."""
import html, json, re, sys, time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import notskynet_paths as P                      # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

FILE = P.data("tracking", "trust.json")
AREAS = ("mail", "calendar", "tasks", "parcels", "shopping", "files", "pc", "notes", "money", "messages", "accounts")
ALWAYS_ASK_AREAS = ("money", "messages")
# What always needs their yes, in any form of the word ("reorder", "resend"). What goes to the bin can be put back.
ALWAYS_ASK = re.compile(r"\b(?:re)?(?:buy|sell)|purchas|(?<!in )\b(?:re)?order|\bpay(?:s|ing|ments?)?\b|\btransfer\w* (?:money|funds)|\btrad(?:e|ing)\b|donat|\bbid\b|\bsubscri|\brenew|top ?up|restock|"
                        r"install|upgrad|\bupdat\w* (?:all|apps?|drivers?|windows|software|programs?)|"
                        r"\b(?:re)?send|\brepl(?:y|ies)|\bforward|\bmessag(?:e|ing) |\btext(?:ing)? |whatsapp|\bsms\b|\be? ?mail(?:s|ing)? (?:to|back|the .* to|it|them|him|her)\b|write (?:back|to)|respond|\banswer|invit|rsvp|"
                        r"\bpost(?:s|ing)?\b|publish|\bshar(?:e|es|ing)\b|tweet|\bupload|"
                        r"\bdelet|\beras|\bwipe|shred|\bpurg|permanent|\bempty\w* (?:the |my )?(?:recycle )?(?:bin|trash)|"
                        r"firewall|defender|antivirus|protection", re.I)
MAX_KIND = 60
RIPE = 5                 # yeses in a row before it is proposed
QUIET_DAYS = 14          # a no within these days: not proposed
E = lambda s: html.escape(str(s), quote=True)


def load():
    d = P.read_kept(FILE, {})
    d["kinds"] = {k: v for k, v in (d.get("kinds") or {}).items() if isinstance(v, dict)} if isinstance(d.get("kinds"), dict) else {}
    # (older files say "ask" of every kind that was only counted: "ask" is what they said no to, or want to be asked)
    for v in d["kinds"].values():
        v["level"] = "ask" if locked(v.get("area", ""), v.get("kind", "")) or v.get("level") != "act" and (v.get("set_at") or v.get("no_at")) else "act"
    return d


def save(d):
    P.write_kept(FILE, d)


def norm(kind):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", " ", str(kind).lower())).strip()


def key(area, kind):
    return f"{area}: {norm(kind)}"


def locked(area, kind):
    """Asked every time, whatever was said before."""
    k = norm(kind)
    return area in ALWAYS_ASK_AREAS or bool(ALWAYS_ASK.search(k))


def ripe(d, now=None):
    """Kinds on 'ask' they have since said yes to RIPE times running, no refusal lately: the most yeses first."""
    now = now or time.time()
    out = []
    for k, v in d["kinds"].items():
        if v["level"] != "ask" or locked(v.get("area", ""), v.get("kind", "")):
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
    h = ["<h1>What I do without asking</h1><p class='muted'>Kind by kind, from your answers. Say \"ask me first for that\" and I ask.</p>",
         f'<div class="stats"><div class="stat" data-label="I do and tell you after" data-value="{len(acts)}"></div>'
         f'<div class="stat" data-label="I ask first" data-value="{len(rows) - len(acts)}"></div>'
         f'<div class="stat" data-label="Always asked" data-value="7" data-note="buying, selling, installing, uninstalling, sending, deleting for good, what weakens protection"></div></div>']
    if rows:
        h.append("<table><tr><th>Area</th><th>What</th><th>How</th><th>Your answers</th></tr>" + "".join(
            f"<tr><td>{E(v.get('area'))}</td><td>{E(v.get('kind'))}</td><td class='{'good' if v.get('level') == 'act' else ''}'>{'I do it, then tell you' if v['level'] == 'act' else 'always asked' if locked(v.get('area', ''), v.get('kind', '')) else 'I ask first'}</td>"
            f"<td class='num'>{v.get('yes', 0)} yes, {v.get('no', 0)} no</td></tr>" for _, v in rows) + "</table>")
    else:
        h.append('<div class="callout">Nothing noted: I do what you ask and tell you after.</div>')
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
    if cmd == "declined" and len(a) >= 3:                     # (the app) they said no to the proposal itself
        v = d["kinds"].get(key(a[1].lower(), " ".join(a[2:])))
        if v:
            v["declined"] = v.get("declined", 0) + 1; v["declined_at"] = round(time.time())
            save(d)
        return 0
    if cmd == "list":
        asks = [v for v in d["kinds"].values() if v["level"] == "ask" and not locked(v.get("area", ""), v.get("kind", ""))]
        print("I do what you ask and tell you after. I ask first only before I buy, sell, install, uninstall, send, delete for good or weaken your protection"
              + (", and for " + ", ".join(f"{v['kind']} ({v['area']})" for v in asks[:4]) + (f" and {len(asks) - 4} more" if len(asks) > 4 else "") if asks else "") + ".")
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
            print("ask" if locked(area, kind) or v and v["level"] == "ask" else "act"); return 0
        if v is None:
            v = d["kinds"][k] = {"area": area, "kind": kind, "level": "ask" if locked(area, kind) else "act", "yes": 0, "no": 0, "run": 0, "since": round(time.time())}
        if cmd == "log":
            ans = (a[3] if len(a) > 3 else "").lower()
            if ans not in ("yes", "no"):
                print("The answer is yes or no."); return 2
            if ans == "yes":
                v["yes"] = v.get("yes", 0) + 1; v["run"] = v.get("run", 0) + 1
            else:
                v["no"] = v.get("no", 0) + 1; v["run"] = 0; v["no_at"] = round(time.time())
                v["level"] = "ask"                               # (from then on he asks)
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
            print("That is asked every time and cannot be changed here: buying, selling, installing, uninstalling, sending, deleting for good and switching off a protection always need their yes."); return 1
        v["level"] = lvl; v["set_at"] = round(time.time())
        if lvl == "ask":
            v["run"] = 0; v["no_at"] = round(time.time())
        save(d); page(d)
        print(f"From now on: {kind} ({area}) is " + ("done without asking, and told after." if lvl == "act" else "asked first."))
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    try:
        with P.lock(FILE):
            sys.exit(main(sys.argv[1:]))
    except TimeoutError as e:
        print(f"Not done: {e}."); sys.exit(1)
