"""What a list of things said at a time stands on: reminders (remind.py: once, at the time) and deadlines (nudge.py:
ahead of an event, at each lead). One reader of a time and one keeper of the list for both (16 Dec 2026: each had its
own, and a fix to one never reached the other).

    T = timedlist.of(FILE, USAGE)     T.load() T.save(list) T.no(why) T.when_in(v, days=False) T.when_at(v) T.said(due) T.lasts(secs) T.value(argv, flag)
    T.by(argv, days=False) takes --by 10m|-10m out of argv: seconds     T.pick(list, argv, verb, what, more) the one they mean     T.shifted(due, by)"""
import json, os, re, sys, time, datetime as dt


class of:
    def __init__(self, file, usage):
        self.F, self.USAGE = file, usage

    def load(self):
        # (a file that is there but cannot be read is not "nothing": it is kept aside, and said. 11 Dec 2026: the next
        # add wrote one entry over all the others.)
        try:
            with open(self.F, encoding="utf-8") as f: return json.load(f)      # (closed before it is moved aside: Windows moves no open file)
        except FileNotFoundError: return []
        except Exception:
            try:
                bad = self.F + time.strftime(".%Y%m%d-%H%M%S.bad"); os.replace(self.F, bad)
                print("warning: the list could not be read; it was kept as", os.path.basename(bad), "and a new one started")
            except OSError: pass
            return []
    def save(self, x):
        tmp = self.F + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f: json.dump(x, f)
        os.replace(tmp, self.F)
    def no(self, why):
        # (15 Dec 2026: "--in 20min", "--at 5pm" and a date ended in a stack trace, which the mind read as nothing at all)
        print(f"Not set: {why}. Use: {self.USAGE}"); sys.exit(2)
    def when_in(self, v, days=False):
        m = re.fullmatch(r"(\d+)\s*(s|secs?|seconds?|m|mins?|minutes?|h|hrs?|hours?" + ("|d|days?" if days else "") + ")", v.strip().lower())
        if not m or not int(m[1]): self.no(f'--in takes a number and s, m or h (20m, 2h, 45s), not "{v}"')
        return time.time() + int(m[1]) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[m[2][0]]
    def when_at(self, v):
        v = " ".join(v.strip().lower().split()); now = dt.datetime.now()
        m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)[ t](\d{1,2}):(\d\d)", v)
        if m:                                               # a day and a time: exactly then, never moved
            try: t = dt.datetime(*map(int, m.groups()))
            except ValueError: self.no(f'"{v}" is not a date and time')
            if t <= now: self.no(f"{t:%d %b %H:%M} is already past")
            return t.timestamp()
        m = re.fullmatch(r"(\d{1,2})(?:[:.](\d\d))?\s*([ap])\.?m\.?", v)
        if m:
            h, mi = int(m[1]), int(m[2] or 0)
            if not 1 <= h <= 12 or mi > 59: self.no(f'"{v}" is not a time')
            h = h % 12 + (12 if m[3] == "p" else 0)
        else:
            m = re.fullmatch(r"(\d{1,2}):(\d\d)", v)
            if not m or int(m[1]) > 23 or int(m[2]) > 59:
                self.no(f'--at takes a time on the 24-hour clock (17:30), with am or pm (5pm, 5:30pm), or a day and a time ("2026-12-24 09:00"), not "{v}"')
            h, mi = int(m[1]), int(m[2])
        t = now.replace(hour=h, minute=mi, second=0, microsecond=0)
        if t.timestamp() < time.time(): t += dt.timedelta(days=1)
        return t.timestamp()
    def said(self, due):
        """When it is for, with the day whenever that is not today (a time that had passed was moved to tomorrow in silence)."""
        d, today = dt.datetime.fromtimestamp(due), dt.date.today()
        day = "" if d.date() == today else "tomorrow " if d.date() == today + dt.timedelta(days=1) else d.strftime("%a %d %b ")
        return day + d.strftime("%H:%M")
    def lasts(self, secs):
        """A length as people say it: 9 minutes, 1 hour 30 minutes, 45 seconds."""
        s = max(1, round(secs)); h, m, s = s // 3600, s % 3600 // 60, s % 60
        return " ".join(f"{n} {w}{'' if n == 1 else 's'}" for n, w in ((h, "hour"), (m, "minute"), (0 if h or m > 9 else s, "second")) if n)
    def by(self, a, days=False):
        # ("one more minute" on a running one: a new one, set for a whole minute of the clock, came some seconds later)
        if "--by" not in a: self.no("move takes --by 1m (later) or --by -5m (sooner); for a new time, remove it and add it again")
        k, v = a.index("--by"), self.value(a, "--by"); del a[k:k + 2]
        return round((self.when_in(v.lstrip("+-"), days) - time.time()) * (-1 if v.startswith("-") else 1))
    def shifted(self, due, by):
        left = due - time.time()
        if left + by <= 0: self.no(f"that would be past: it is due in {self.lasts(left)}" if left > 0 else f"it was due {self.lasts(-left)} ago")
        return due + by
    def pick(self, L, a, verb, what, more=lambda q: ""):
        """The one that a[1:] names, by its words (the list has no numbers): the one called exactly that, else the only one that has them as whole
        words ("tea" is not in "call the team"); one that only comes near is named, not taken. --at: which one, when two say the same."""
        which, day = (self.when_at(self.value(a, "--at")), "-" in self.value(a, "--at")) if "--at" in a else (0, False)
        if which: k = a.index("--at"); del a[k:k + 2]
        q = " ".join(a[1:]).strip().lower(); words = lambda x: str(x.get("text", "")).strip().lower()
        if not q: self.no("say which one, by its words")
        hit = [x for x in L if words(x) == q] or [x for x in L if re.search(rf"(?<!\w){re.escape(q)}(?!\w)", words(x))]
        if which: hit = [x for x in hit if abs(x["due"] - which) < 60 or not day and self.said(x["due"])[-5:] == self.said(which)[-5:]]
        if not hit:
            near = [f'{self.said(x["due"])} {x["text"]}' for x in L if q in words(x)][:5]
            print(f'No {what} with "{q}"' + (f", none {verb}. Near it: " + "; ".join(near) if near else ".") + more(q)); sys.exit(1)
        # (two that say the same at two times are two: moving one took the other with it)
        if len(hit) > 1 and len({(words(x), x["due"]) for x in hit}) > 1:
            print(f'{len(hit)} {what}s have "{q}", none {verb}: ' + "; ".join(f'{self.said(x["due"])} {x["text"]}' for x in hit[:5]) + ". Say which: its words, or --at its time"); sys.exit(1)
        return hit
    def calendar(self):
        """features/presence/agenda.py (by its file: another module has that name)"""
        import importlib.util
        import notskynet_paths as P
        spec = importlib.util.spec_from_file_location("notskynet_calendar", os.path.join(P.PRESENCE, "agenda.py")); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        return m
    def also(self, hit):
        """Taken off one list, a thing was still said from another: the calendar does not say it at that hour either, and what may be the same is named."""
        for x in hit:
            try: quiet, near = self.calendar().done_with(x["text"], x["due"])
            except Exception: continue
            if quiet: print("Nothing is said from their calendar either of: " + "; ".join(quiet) + " (the entry stays)")
            if near: print("Still to be said that day. If it is the same thing, take it off too: " + "; ".join(near))
    def value(self, a, flag):
        i = a.index(flag)
        if i + 1 >= len(a): self.no(f"{flag} needs a value")
        return a[i + 1]
