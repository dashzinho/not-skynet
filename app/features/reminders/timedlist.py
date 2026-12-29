"""What a list of things said at a time stands on: reminders (remind.py: once, at the time) and deadlines (nudge.py:
ahead of an event, at each lead). One reader of a time and one keeper of the list for both (16 Dec 2026: each had its
own, and a fix to one never reached the other).

    T = timedlist.of(FILE, USAGE)     T.load() T.save(list) T.no(why) T.when_in(v, days=False) T.when_at(v) T.said(due) T.value(argv, flag)"""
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
    def value(self, a, flag):
        i = a.index(flag)
        if i + 1 >= len(a): self.no(f"{flag} needs a value")
        return a[i + 1]
