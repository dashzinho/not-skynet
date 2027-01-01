"""Something sent through a connector at a later time: a mail at half past three, an answer to an invitation tomorrow.

5 Dec 2026: "why can you not schedule the sending of an email, as a task for you to do?" A message through his own
tools could be timed; a mail could not, because the lock on what goes out (guard_send.py) wants a yes given now.
The yes can be given now for later: he is asked once, in words, what goes out, to whom and when, and after his yes
this keeps exactly that call (the tool and its input, to the letter) with its time. At that time the mind is asked to
make that one call, and the lock lets through that call and nothing else, once, within three hours of its time.

  mailtimer.py add --at "2026-12-05 15:30" --tool TOOL --input '{"to": ["..."], "subject": "...", "body": "..."}' --what "the mail to Maria about the parcel"
      only after their yes to the question just asked (it must name who it goes to); says NOT ADDED otherwise
  mailtimer.py list
  mailtimer.py cancel ID
"""
import datetime as dt
import hashlib, json, os, re, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine", "settings"))
import notskynet_paths as P  # noqa: E402

FILE = P.data("send-timed.json")
SCHEDULE = os.path.join(P.CONFIG, "schedule.json")
LATE = 3 * 3600           # the call is let through up to this long after its time, never after
EARLY = 120


def key_of(tool, inp):
    return hashlib.sha256((tool + "\n" + json.dumps(inp, sort_keys=True, ensure_ascii=False)).encode("utf-8")).hexdigest()[:24]


def load():
    d = P.read_json(FILE, []) or []
    return [e for e in d if isinstance(e, dict)] if isinstance(d, list) else []


def save(items):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def due(tool, inp, now=None):
    """the waiting entry for exactly this call whose time has come (and not passed by more than three hours), or None"""
    now = now if now is not None else time.time()
    k = key_of(tool, inp)
    for e in load():
        if e.get("key") == k and e.get("state") == "waiting" and e.get("at", 0) - EARLY <= now <= e.get("at", 0) + LATE:
            return e
    return None


def mark(entry_id, state):
    items = load()
    for e in items:
        if e.get("id") == entry_id:
            e["state"] = state
            e["done"] = int(time.time())
    save(items)


def _schedule(change):
    try:
        raw = open(SCHEDULE, encoding="utf-8-sig").read()
        lst = json.loads(raw) if raw.strip() else []
    except OSError:
        lst = []
    if not isinstance(lst, list):
        raise ValueError("the schedule file is not a list")
    lst = change(lst)
    os.makedirs(os.path.dirname(SCHEDULE), exist_ok=True)
    tmp = SCHEDULE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(lst, f, ensure_ascii=False, indent=1)
    os.replace(tmp, SCHEDULE)


def recipients(x):
    import act
    return act.recipients(x)


def add(at, tool, inp, what, now=None, raw_dir=None):
    now = now if now is not None else time.time()
    try:
        when = dt.datetime.strptime(at.strip(), "%Y-%m-%d %H:%M")
    except ValueError:
        return False, 'NOT ADDED: the time must be written "YYYY-MM-DD HH:MM".'
    if when.timestamp() < now + 60:
        return False, "NOT ADDED: that time has passed. If it should go now, send it now."
    if when.timestamp() > now + 14 * 86400:
        return False, "NOT ADDED: more than two weeks ahead is not kept; ask again nearer the day."
    if not tool.startswith("mcp__") or not isinstance(inp, dict) or not inp:
        return False, "NOT ADDED: give the connector tool's full name and the exact input it will be called with."
    import consent
    import act
    import guard_io
    name = guard_io.tool_name(tool)
    if not re.search(r"(?:^|_)(?:send|reply|forward|respond|rsvp)(?:_|$)", name) or re.search(r"order|delete|trash", name):
        return False, "NOT ADDED: only something that is sent (a mail, an answer) can be timed."
    if act._draft(name, inp):                # (it could be changed between their yes and its time)
        return False, "NOT ADDED: a draft's number tells them neither who gets it nor what it says. Give the receiver, the subject and the whole text, and no draft's number."
    # (6 Dec 2026: "Shall I schedule it?", "Schedule it." was refused and he was asked a second time "in one go")
    ok, asked, words = consent.asked_then_yes("later", raw_dir=raw_dir, now=now, names=recipients(inp), also=consent.SCHEDULE_IT, mine=lambda key: "mailtimer" in key) if not act.hidden(name, inp) else (False, "", "")
    said_time, hour12 = when.strftime("%H:%M"), when.strftime("%I").lstrip("0")
    numbers = "zero one two three four five six seven eight nine ten eleven twelve".split()
    spoken = [said_time, said_time.lstrip("0"), f"{hour12} ", f"at {hour12}", f" {numbers[int(hour12)]}", "half past", "quarter", "o'clock", "noon", "midnight", "tomorrow", "tonight", "morning",
              "evening", "afternoon"]
    if ok and any(s in asked.lower() for s in spoken):              # (a question that did not say when is none to this)
        consent.used_up(raw_dir=raw_dir)
    else:                            # the app asks, and this very command goes on their yes (engine/guard/consent.py)
        asked = f"{act.letter(name, inp)}{',' if act.hidden(name, inp) else ''} on {when.strftime('%A %d %B')} at {said_time}?"
        how, words = consent.decide(f"mailtimer {key_of(tool, inp)} {at.strip()}", [{"kind": "send", "target": "", "what": "send something later"}], shown=json.dumps(inp, ensure_ascii=False)[:4000], text=asked)
        if how != "go":
            return False, "NOT ADDED. " + words
    entry = {"id": hashlib.sha256(f"{tool}{now}".encode()).hexdigest()[:8], "key": key_of(tool, inp), "tool": tool, "input": inp, "at": int(when.timestamp()),
             "what": str(what or "")[:200], "yes": words[:120], "asked": asked[-300:], "state": "waiting", "made": int(now)}
    items = [e for e in load() if e.get("state") == "waiting" or now - e.get("done", e.get("made", 0)) < 14 * 86400]
    save(items + [entry])
    name = f"Timed send {entry['id']}"
    prompt = (f"They approved this earlier, for now: {entry['what'] or 'something to send'}. Call the tool {tool} once with exactly this input, changing nothing: "
              f"{json.dumps(inp, ensure_ascii=False)} . It is approved for this time and the safety lock lets exactly this call through; do not ask again and send nothing else. "
              "Then answer TELL: and one sentence saying it went, or that it did not and why.")
    _schedule(lambda lst: lst + [{"name": name, "at": said_time, "on": when.strftime("%Y-%m-%d"), "prompt": prompt, "side": False, "essential": True, "anytime": True}])
    return True, f"Added ({entry['id']}): it goes at {said_time} on {when.strftime('%A %d %B')}, or as soon after as I am free, and not later than three hours past that."


def cancel(entry_id):
    hit = [e for e in load() if e.get("id") == entry_id and e.get("state") == "waiting"]
    if not hit:
        return False, "Nothing waiting under that id."
    mark(entry_id, "cancelled")
    _schedule(lambda lst: [e for e in lst if not (isinstance(e, dict) and e.get("name") == f"Timed send {entry_id}")])
    return True, f"Cancelled: {hit[0].get('what') or entry_id} will not go."


def main(argv):
    def opt(name):
        return argv[argv.index(name) + 1] if name in argv and argv.index(name) + 1 < len(argv) else ""
    cmd = argv[0] if argv else "list"
    if cmd != "list" and os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        print("Not from a run that nobody attends: a timed send is theirs to approve, in the conversation.")
        return 1
    if cmd == "add":
        try:
            inp = json.loads(opt("--input"))
        except ValueError:
            print("NOT ADDED: --input is not JSON."); return 1
        ok, msg = add(opt("--at"), opt("--tool"), inp, opt("--what"))
        print(msg); return 0 if ok else 1
    if cmd == "cancel":
        ok, msg = cancel(argv[1] if len(argv) > 1 else "")
        print(msg); return 0 if ok else 1
    now = time.time()
    rows = [e for e in load() if e.get("state") == "waiting" or now - e.get("done", 0) < 2 * 86400]
    if not rows:
        print("Nothing is waiting to be sent later.")
    for e in rows:
        t = dt.datetime.fromtimestamp(e.get("at", 0)).strftime("%a %d %b %H:%M")
        late = e.get("state") == "waiting" and now > e.get("at", 0) + LATE
        print(f"{e.get('id')}  {t}  {'NOT SENT (its time passed)' if late else e.get('state')}  {e.get('what', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
