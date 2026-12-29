"""Several steps on their screen in one call: `elements.py do "press 'File'; press 'Save as'; type 'notes.txt'"`.
Not a tool itself: elements.py hands `do` to run() here, with itself and its window on Windows (or a test's).

15 Dec 2026: every press, key and typed word was a turn of the model of its own (about 2.7 s each: call the tool,
read its line, think, call the next), so opening a menu and choosing from it took longer than doing it by hand. The
steps he already knows go in one call now, and what must be looked at between two of them is looked at here, without
the model.

The vocabulary is small and fixed (engine/guard/screenrisk.py, parse_steps): press "name"|#N, type "text", key COMBO (a short
list of harmless combinations, anything else refuses the whole batch before it starts), wait SECONDS (3 at most),
expect "name" (is a thing with that name there and switched on: yes or no, never what a field holds), focus "name"
(the cursor into a text field), slide "name" = NUMBER (a slider set to that number through the app, no mouse). Six
steps at most.

What holds between two steps, each time:
- the mouse and the keyboard are still his (hands.py): if they took them back, it stops there, exit code 3
- the thing a step names is looked for afresh, in the same window, by its whole name (whatever its capitals, with or
  without the shortcut an app writes in brackets after it; never by a beginning). Two things with that name: nothing
  is pressed. A number (#N) is good only as `press N` is: for the window of the last list, while the thing is still
  there as it was listed
- it waits until the window has stopped changing (which windows are open, which is in front, what this one holds),
  a second and a half at most, looking at little
- the first step that fails ends it: nothing after it is run
- another window or a dialog came up, or the window in front is not the one it started with: it ends, and the steps
  left are "not run: the window changed". What comes next must be looked at, not assumed.
- a step that types, presses a key, scrolls or clicks for real puts the window of the batch in front first (25 Dec 2026:
  in a docked app he could do none of these while another window had the keyboard); that is no change of the window
- with his own screen in front and no window named, a press or a scroll goes to the app docked there; a key or a text
  is for nobody until the app is named: they may be typing in a terminal of that screen
- a thing that sends, pays, deletes ..., and text followed by Enter, need their spoken yes (engine/guard/screenrisk.py): by
  what is written, before the first step runs, and again by what the thing really is, as it is about to be pressed

It prints one line for each step (done / failed: why / not run) as that step ends (16 Dec 2026: all of them were
printed at the end, so a batch that was stopped from outside had said nothing of what it had already pressed), then the list of the window now in front, as
`elements.py list` prints it (at most 40 lines, a private window not read, no text of any field), so the next turn
needs no look of its own. Typing is typetext.py's own (its refusals, its undo); nothing typed is printed or logged.
Exit codes: 0 all done (also when it ended because the window changed), 1 a step failed, 2 refused, 3 stopped."""
import hashlib
import re
import sys
import time

import notskynet_paths                        # noqa: E402,F401  (found through notskynet.pth or PYTHONPATH; it finds the rest)
import screenrisk as R                        # noqa: E402
import look
import steplog

SETTLE, GAP, LIST = 1.5, 0.1, 40
FIELDS = {"edit", "combo"}
# 16 Dec 2026: a double-click on a file runs it, and a click at a point of a picture was judged by the name the planner
# gave the thing. What the window itself tells of the thing at that point is judged now (Real.at), and a double-click
# on something of the desktop or a folder, or on a thing named as a program is, waits for their yes.
RUNS = re.compile(r"(?i)\.(?:exe|bat|cmd|com|msi|msix|ps1|vbs|vbe|js|jse|wsf|wsh|scr|lnk|reg|hta|py|pyw|jar|url|cpl|msc|appref-ms)$")
OPENS = "open or run it"


def opens(app, things):
    """'' or OPENS: would a double-click on these (what the window tells is at the point, nearest first) start something?"""
    named = [t for t in things if t and t.get("name")]
    if any(RUNS.search(t["name"].strip()) for t in named):
        return OPENS
    return OPENS if str(app or "").lower().replace(".exe", "") == "explorer" and any(t.get("kind") == "item" for t in named) else ""


def exact(pool, want, E):
    """("one", item) | ("many", items) | ("none", []): the whole name, else the same whatever its capitals, else
    without the shortcut in brackets ("Source Control (Ctrl+Shift+G)"). A
    switched-off twin of a thing that can be pressed is no rival (as elements.find, without its "starts with")."""
    want = E.clean(want)
    named = [it for it in pool if it["name"]]
    for fits in (lambda n: n == want, lambda n: n.lower() == want.lower(), lambda n: E.plain(n).lower() == want.lower()):
        hits = [it for it in named if fits(it["name"])]
        if hits:
            live = [it for it in hits if it["enabled"]] or hits
            seen = [it for it in live if not it.get("offscreen")]
            if len(seen) == 1:                           # (the one they can see, not its twin scrolled out of sight)
                live = seen
            return ("one", live[0]) if len(live) == 1 else ("many", live)
    return "none", []


def glance(E, w, hwnd):
    """What is compared to tell that the screen has settled: the window in front, the windows that are open, and a
    fingerprint of the first few hundred things this window holds (a short look, not the whole list)."""
    try:
        items, _ = E.collect(w.root(hwnd), w.children, clock=w.clock, budget=0.25, max_nodes=400)
        inside = hashlib.sha256("|".join(E.sig(it) + it["state"] for it in items).encode("utf-8")).hexdigest()[:16]
    except Exception:
        inside = "?"
    pic = getattr(w, "gist", None)                       # (a window that tells nothing is settled when its picture is)
    return w.front(), w.tops(), inside, pic(hwnd) if pic else None


def settle(E, w, hwnd, most=SETTLE):
    """Waits until two looks in a row are the same, `most` seconds at the longest."""
    t0, last = w.clock(), None
    while True:
        now = glance(E, w, hwnd)
        if last and now[:3] == last[:3] and (now[3] is None or look.alike(now[3], last[3])) or w.clock() - t0 >= most:
            return
        last = now
        w.sleep(GAP)


def run(E, w, o, text):
    began = steplog.born()
    steps, err = R.parse_steps(text)
    if err:
        print(f"Not done: {err}. Nothing was run. Steps are parted by ';': press \"name\" | type \"text\" | key ctrl+s | wait 1 | expect \"name\" | focus \"name\" | slide \"name\" = 70.")
        return 1
    hwnd, app, title, err = E.window_of(w, o)
    if err:
        print(err)
        return 1
    if E.T.is_private(app, title):
        print("private window, not read: nothing in it is listed, pressed or typed.")
        return 2
    if getattr(w, "on_stage", False) and any(st["verb"] in ("type", "key") for st in steps):
        on = [d["name"] for d in E.T.docked()] or [E.nice(app)]
        print(f"Not done: your own screen is in front. For a key or a text name the app: --window \"{on[0]}\"" + (f" (or {', '.join(on[1:])})" if on[1:] else "") + ". Nothing was run.")
        return 1
    dry, back = o["dry"], bool(o.get("back"))
    pointing = any(st["verb"] in R.POINTS or st["verb"] == "scroll" for st in steps)
    w.gist = (lambda h: look.gist(w, h)) if pointing or o.get("look") else None
    # their spoken yes, by what is written, before anything runs: half a batch is worse than none
    cart = R.in_cart(app, title)                         # (taking an item out of a shopping cart asks nothing: by the real title)
    need = {i: (kind, name, does) for i, kind, name, does in R.risks(steps, cart)}
    if not cart and R.cart_page(o["window"]):
        for kind, name, does in need.values():
            if does == R.NO_CART:
                R.hint(name, R.CLAIMED)                  # (--window said cart, the window is none: the guard holds it from now on)
    yes = None
    if need and not dry:
        yes = R.grant()
        for i, (kind, name, does) in sorted(need.items()):
            if not (yes and (yes.covers(name) if kind == "press" else yes.covers_enter())):
                print((f"Not done: step {i + 1} would press \"{name[:60]}\" (it would {does})" if kind == "press" else
                       f"Not done: step {i + 1} is Enter after a typed text, which sends it in a chat, a mail or a form")
                      + ", and that waits for their spoken yes. Nothing was run. Say in one sentence what you are about to do; the guard holds this "
                      "command and tells you how to go on after the yes. A yes that was already used does not count again.")
                return 2
    # In the background: the window stays where it is and they go on working in theirs. Only what the app can be asked
    # for directly: a press through its own pattern, a field given its content. Never the mouse, a key or the cursor.
    if back and any(st["verb"] not in ("press", "put", "wait", "expect", "slide") for st in steps):
        print("Not done: in the background only press, put, slide, wait and expect. Nothing was run.")
        return 2
    if not back and any(st["verb"] == "put" for st in steps):
        print("Not done: put is for the background (--back): focus the field and type. Nothing was run.")
        return 2
    w.quiet = back
    fg0, tops0, last = w.front(), w.tops(), E.load()
    out, code, ended, used = [], 0, "", False
    count = {"run": 0, "failed": 0, "not_run": 0}

    def tell(line):                                      # (each line as its step ends: see the top)
        out.append(line)
        try:
            print(line)
            sys.stdout.flush()
        except OSError:                                  # (nobody reads any more: the steps go on all the same)
            pass

    def late(say):                                       # (the app took a press and has not answered: a dialog of it is open)
        print("\n".join([f"{len(out) + 1} done: {say}"] + [f"{k + 1} not run: the window changed" for k in range(len(out) + 1, len(steps))]))
        print("\nLook again before going on: elements.py list")
    w.on_late = late

    def find(st, kinds=None):
        """(item, '', 0) or (None, why, code): the thing this step names, looked for now."""
        try:
            items, cut = E.collect(w.root(hwnd), w.children, clock=w.clock)
        except Exception:
            return None, f"{E.nice(app)} cannot be read that way here: look at the screen instead (screen.py shot active)", 1
        if "n" in st:
            if not last or last.get("hwnd") != int(hwnd):
                return None, f"number {st['n']} is not of a recent list of this window: list again", 1
            rec = next((r for r in last.get("items") or [] if r.get("n") == st["n"]), None)
            it = E.by_number(rec, items) if rec else None
            return (it, "", 0) if it else (None, f"number {st['n']} is " + ("not in the last list" if not rec else "no longer there as it was listed") + ": list again", 1)
        pool = [it for it in items if not kinds or it["kind"] in kinds]
        got, hit = exact(pool, st["arg"], E)
        if got == "none":
            return None, f"nothing named \"{st['arg'][:60]}\" in {E.nice(app)}" + (" (the look was cut short: it may still be there)" if cut else ""), 1
        if got == "many" and st.get("nth"):
            # (16 Dec 2026: two "Save" buttons, and the one of the second part was meant: counted from the top among
            # those of that name that can be seen and pressed, as the list they were chosen from shows them)
            seen = [it for it in hit if not it.get("offscreen")]
            if st["nth"] <= len(seen):
                return seen[st["nth"] - 1], "", 0
        if got == "many":
            return None, f"{len(hit)} things are named \"{st['arg'][:60]}\" in {E.nice(app)}: none was pressed. List, and say which by its number", 1
        return hit, "", 0

    def lift():
        """'' or why not: the batch's window in front, for the keyboard, the wheel and a real click. Only a window that
        was named, or the one docked on his own screen, and only while in front is still what was at the start."""
        nonlocal fg0, tops0
        now = w.front()
        if now == int(hwnd):
            return ""
        if now != fg0 or not (o["window"] or getattr(w, "on_stage", False)):
            return f"{E.nice(app)} is not the window in front, so nothing was typed or clicked"
        if not w.bring(hwnd):
            return f"{E.nice(app)} is not the window in front and Windows did not let it come there, so nothing was typed or clicked"
        w.sleep(GAP)
        fg0, tops0 = int(hwnd), w.tops()
        return ""

    def press(st, kinds=None):
        """(ok, line, code, acted)"""
        nonlocal yes, used
        it, why, c = find(st, kinds)
        if not it:
            return False, why, c, False
        how = E.plan(it)
        what = f"{it['kind']} \"{it['name'][:60]}\"" if it["name"] else f"{it['kind']} (no name)"
        if how == "password":
            return False, f"{what} is a password field: never read, pressed or typed in", 2, False
        if how == "disabled":
            return False, f"{what} is disabled (greyed out)", 2, False
        if how in ("click", "focus") and not dry and not back and w.front() != int(hwnd):
            why = lift()
            return (False, why, 1, False) if why else press(st, kinds)       # (looked for again: one that was minimised has its place only now)
        if how == "click" and it["offscreen"]:
            return False, f"{what} can only be clicked, and it is not on the screen: scroll to it first", 2, False
        if back and how in ("click", "focus"):
            return False, f"{what} cannot be pressed without the mouse, and this is in the background", 1, False
        does = E.needs_yes(it, how, here)
        if dry:
            return True, f"would press {what} ({E.WAY[how]})" + (f"; it would {does}: only after their spoken yes" if does else ""), 0, False

        def allowed(does):
            nonlocal yes, used
            if not does:
                return True
            yes = yes or R.grant()
            if not (yes and yes.covers(it["name"])):
                return False
            yes.use()
            used = True
            return True
        if not allowed(does):
            return False, E.ASK.format(what=what, does=does, name=it["name"][:60])[len("Not pressed: "):], 2, False
        w.say = E.said(it, how, app)
        if how != "click":
            E.show_act(w, it)
        try:
            did = w.act(it, how)
        except E.Unsure as e:
            return False, f"{E.nice(app)} took the press of {what} but did not confirm it ({e}): it may be done, look before trying again", 1, True
        if did == "click" and back:
            return False, f"{what} cannot be pressed without the mouse, and this is in the background", 1, False
        if did == "click":
            if it["offscreen"]:
                return False, f"{what} can only be clicked, and it is not on the screen: scroll to it first", 2, False
            why = lift()
            if why:
                return False, why, 1, False
            does = E.needs_yes(it, "click", here)
            if not allowed(does):
                return False, E.ASK.format(what=what, does=does, name=it["name"][:60])[len("Not pressed: "):], 2, False
            say = E.said(it, "click", app)
            c, line = w.click_quiet(it, say)
            if c == 0:
                E.noted(it, "click", say)
            return c == 0, line or say, c, c == 0
        E.noted(it, did, w.say)
        return True, w.say, 0, True

    def spot(st, i):
        """(ok, line, code, acted): the mouse, at a point of the last picture of this window (look.py)."""
        nonlocal yes, used
        verb, name = st["verb"], st["arg"]
        if dry:
            return True, f"would {verb} \"{name[:60]}\"" + (": only after their spoken yes" if i in need else ""), 0, False
        why = lift()
        if why:
            return False, why, 1, False
        if verb == "scroll":
            if st["at"]:
                m, why = look.last(hwnd)
                at, why = look.point(w, hwnd, m, *st["at"], same=False) if m else (None, why)
            else:
                _, r = w.picture(hwnd)
                at, why = ((r[0] + r[2]) // 2, (r[1] + r[3]) // 2), ""
                if w.window_at(*at) != int(hwnd):
                    at, why = None, "another window lies over the middle of it"
            if not at:
                return False, why, 1, False
            c, line = w.point(name, *at, by=st["by"])
            return c == 0, line or f"scrolled {name}", c, c == 0
        m, why = look.last(hwnd)
        at = to = None
        if m:
            at, why = look.point(w, hwnd, m, *st["at"])
            if at and verb == "drag":
                to, why = look.point(w, hwnd, m, *st["to"], same=False)
        if why:
            return False, why, 1, False
        try:
            items, _ = E.collect(w.root(hwnd), w.children, clock=w.clock)
        except Exception:
            items = []
        for p in (at, to):
            it = look.under(items, *p) if p else None
            there = [t for t in (w.at(*p) if p and hasattr(w, "at") else []) if t.get("name") or t.get("password")]
            if (it and it["password"]) or any(t.get("password") for t in there):
                return False, "a password field is there: never read, pressed or typed in", 2, False
            does, real = "", it
            if verb != "right":
                does = E.needs_yes(it, "click", here) if it and it["name"] else ""
                for t in there:                              # (what the window tells at the point itself, the list aside)
                    if does:
                        break
                    if t["name"] and len(t["name"]) <= 60 and (t.get("kind") or t.get("type") in (50020, 50006, 50026)):
                        does, real = R.pressing(t["name"], t.get("kind") or "button", here), {"kind": t.get("kind") or ("text" if t.get("type") == 50020 else "thing"), "name": t["name"]}
                if not does and verb == "double" and p is at:
                    does = opens(app, ([it] if it else []) + there)
                    real = next((t for t in ([it] if it else []) + there if t and t.get("name")), real)
            if does and i not in need:
                yes = yes or R.grant()
                if not (yes and yes.covers(name)):
                    R.hint(name, does)
                    return False, f"\"{name[:60]}\" is {real.get('kind') or 'thing'} \"{real['name'][:60]}\" and would {does}, and that waits for their spoken yes", 2, False
                yes.use()
                used = True
        if i in need:
            yes.use()
            used = True
        before = look.gist(w, hwnd)
        c, line = w.point(verb, *at, to=to)
        if c:
            return False, line, c, False
        say = {"click": "clicked", "double": "double-clicked", "right": "right-clicked", "drag": "dragged"}[verb] + f" \"{name[:60]}\""
        E.noted({"name": name}, "click", say)
        w.sleep(0.15)
        if w.front() == int(hwnd) and look.alike(before, look.gist(w, hwnd)):
            w.sleep(0.35)
            if w.front() == int(hwnd) and look.alike(before, look.gist(w, hwnd)):
                say += " (nothing in the window looks different)"
        return True, say, 0, True

    def keys(st, i):
        """(ok, line, code, acted): typed text or a key, into the window the batch is for and no other."""
        nonlocal yes, used
        if dry:
            return True, (f"would type {len(st['arg'])} characters" if st["verb"] == "type" else f"would press {st['arg']}") + (": only after their spoken yes" if i in need else ""), 0, False
        why = lift()
        if why:
            return False, why, 1, False
        # A key can press what a name would have been asked for: Enter presses the button the keyboard is on, Alt and
        # a letter the thing that letter belongs to. Where the window tells which thing that is, it is judged as a
        # press of it. (Where it does not tell, the key is one of the short list, as before.)
        hit = None
        if st["verb"] == "key" and st["arg"] == "enter":
            f = w.focused()
            hit = {"name": f[0], "kind": f[1]} if f and f[0] and f[1] else None
        elif st["verb"] == "key" and st["arg"].startswith("alt+"):
            try:
                items, _ = E.collect(w.root(hwnd), w.children, clock=w.clock)
            except Exception:
                items = []
            hit = next((it for it in items if it["enabled"] and it["key"].replace(" ", "").lower() in (st["arg"], st["arg"][4:]) and R.consequential(it["name"], it["kind"])), None)
        does = R.consequential(hit["name"], hit["kind"]) if hit else ""
        # (16 Dec 2026: a letter typed while a dialog's button holds the keyboard presses the button of that letter:
        # "y" answered "Delete this file?". So a text is typed only where a field or a document holds the keyboard,
        # when a dialog that cannot be taken back is in the window.)
        lettered = st["verb"] == "type" and (lambda f: bool(f and f[1] and f[1] not in ("edit", "document", "combo")))(w.focused() if hasattr(w, "focused") else None)
        if not does and (lettered or (st["verb"] == "key" and (st["arg"] == "enter" or st["arg"].startswith("alt+")))):
            # (in a dialog that deletes, Enter presses its button, whatever that is called)
            try:
                items, _ = E.collect(w.root(hwnd), w.children, clock=w.clock)
            except Exception:
                items = []
            box = next((it for it in items if it.get("dialog") and R.around("ok", "button", "", " ".join(it["dialog"]))), None)
            if box and not (hit and R.BACKS_OUT.fullmatch(R.fold(hit["name"]))):
                return False, f"{'a typed letter' if lettered else st['arg']} would answer a dialog that asks about something that cannot be taken back: press its button by its name instead", 2, False
        if does:
            yes = yes or R.grant()
            if not (yes and yes.covers(hit["name"])):
                return False, (f"{st['arg']} would press {hit['kind']} \"{hit['name'][:60]}\", which would {does}, and that waits for their spoken yes. Say what you are "
                               f"about to press and ask, then press it alone and by its name: elements.py press \"{hit['name'][:60]}\""), 2, False
            yes.use()
            used = True
        if i in need:
            yes.use()                                    # (asked for before the first step: see above)
            used = True
        c, line = w.type(st["arg"]) if st["verb"] == "type" else w.key(st["arg"])
        if c == 0 and st["verb"] == "type" and hasattr(w, "shows"):
            # (where the window lets it be read, what was typed is looked for: said only once it is there)
            seen = w.shows(st["arg"])
            for _ in range(4):
                if seen is not False:
                    break
                w.sleep(0.15)
                seen = w.shows(st["arg"])
            if seen is False:
                return False, f"typed {len(st['arg'])} characters, but they are not in the window: it was not ready, or the cursor was elsewhere. Look before typing again", 1, True
        return c == 0, line, c, True

    for i, st in enumerate(steps):
        n, verb, here = i + 1, st["verb"], cart and R.still_cart(steps, i)      # (here: is it still the cart's page?)
        if ended:
            tell(f"{n} not run" + (": the window changed" if ended == "window" else ""))
            count["not_run"] += 1
            continue
        t0, acted = time.time(), False
        why = "" if dry else w.check()
        if why:
            tell(f"{n} {why}")
            code, ended = 3, "stopped"
            count["failed"] += 1
            steplog.note("do", verb, t0, ok=False, step=n)
            continue
        if verb == "press":
            ok, line, c, acted = press(st)
        elif verb == "put":
            it, why, c = find({"arg": st["into"]}, {"edit"})
            if it and it["password"]:
                ok, line, c = False, "a password field: never read, pressed or typed in", 2
            elif it and not it["enabled"]:
                ok, line, c = False, f"\"{it['name'][:60]}\" is disabled", 2
            elif it and dry:
                ok, line, c = True, f"would fill \"{it['name'][:60]}\"", 0
            elif it:
                E.show_act(w, it)
                c, line = w.put(it, st["arg"])
                ok = acted = c == 0
            else:
                ok, line = False, why
        elif verb == "slide":
            it, why, c = find(st, {"slider"})
            if it and not it["enabled"]:
                ok, line, c = False, f"slider \"{it['name'][:60]}\" is disabled", 2
            elif it and dry:
                ok, line, c = True, f"would set slider \"{it['name'][:60]}\" to {st['to']:g}", 0
            elif it:
                E.show_act(w, it)
                c, line = w.slide(it, st["to"])
                ok = acted = c == 0
            else:
                ok, line = False, why
        elif verb == "focus":
            ok, line, c, acted = press(st, FIELDS)
        elif verb in R.POINTS or verb == "scroll":
            try:
                ok, line, c, acted = spot(st, i)
            except Exception as e:
                ok, line, c, acted = False, f"no picture of this window: {str(e)[:80]}", 1, False
        elif verb in ("type", "key"):
            ok, line, c, acted = keys(st, i)
        elif verb == "wait":
            if not dry:
                w.sleep(st["arg"])
            ok, line, c = True, f"waited {st['arg']:g} s", 0
        else:                                            # expect
            it, why, c = find(st)
            ok = bool(it) and it["enabled"]
            line = f"yes, \"{st['arg'][:60]}\" is there" if ok else f"no, {why}" if not it else f"no, \"{st['arg'][:60]}\" is there but disabled"
            c = 0 if ok else 1
        posted = time.time()
        if line.startswith("stopped:"):
            tell(f"{n} {line}")
            c = 3
        else:
            tell(f"{n} done: {line}" if ok else f"{n} failed: {line}")
        if dry:
            continue
        if back and acted and w.front() == int(hwnd) != fg0:   # (an app that came forward all the same: theirs back in front)
            w.bring(fg0)
        if acted and verb in ("press", "focus", *R.POINTS, "scroll"):
            w.done()                                     # (his own last action, noted at once: what they do from here on is theirs)
        settled = None
        if ok:
            settle(E, w, hwnd)
            settled = time.time()
            if w.front() == int(hwnd) and not back:
                fg0 = int(hwnd)                          # (the step itself brought it forward: that is where it was wanted)
            if (w.front() != fg0 and not back) or w.tops() - tops0:
                ended = "window"
        else:
            code, ended = c or 1, "failed"
        count["run" if ok else "failed"] += 1
        steplog.note("do", verb, t0, posted, settled, ok=ok, step=n)
    w.on_late = None
    if not dry:
        steplog.note("do", "batch", began, None, time.time(), ok=code == 0, steps=len(steps), boot_ms=steplog.ms(began, steplog.LOADED), **count)
    # the window now in front, as `list` shows it: the next turn starts from this
    print("")
    hwnd2, app2, title2, err2 = w.window(o["window"] if back else None)
    if getattr(w, "on_stage", False) and o["window"] and hwnd2 != hwnd:      # (two apps are docked: the one this was about)
        again = E.window_of(w, o)
        if again[0]:
            hwnd2, app2, title2, err2 = again
    if err2:
        print(err2)
    elif E.T.is_private(app2, title2):
        print("Now in front: a private window, not read.")
    else:
        try:
            says = []
            items, cut = E.collect(w.root(hwnd2), w.children, clock=w.clock, says=says)
            most = int(o["max"]) if E.Real.values and str(o["max"]).isdigit() else LIST           # (the pilot asks for more: it has no other look)
            shown, left = E.listing(items, None, max(1, min(300, most)))
            E.save(hwnd2, shown, items)
            print(E.render(app2, title2, shown, left, cut, len(items), says))
        except Exception:
            print("The window now in front cannot be read that way: look at it instead (screen.py shot active).")
        if o.get("look"):
            try:
                print(("" if E.Real.values else "\n") + f"{E.nice(app2)} - {title2[:60]}\n" + look.take(w, hwnd2))
            except Exception as e:
                print(f"No picture of this window: {str(e)[:120]}")
    return code
