"""15 Dec 2026: pressing by name made him quick on their screen (elements.py press "Send" is one line; `do` runs six
steps without a look in between), and nothing judged WHAT was pressed: a button that sends, pays or deletes went as
easily as one that opens a menu. A risky command has always waited for their spoken yes (app/core/engine/guard/guard.py); a press
of "Send" was not a risky command.

Now (app/core/engine/guard/screenrisk.py): a press, by its name, of something that sends, posts, publishes, deletes, erases,
pays, buys, sells, orders, installs, empties the bin, discards or overwrites, in English, French, Portuguese, Spanish and Italian, alone
or among the steps of a batch, and text followed by Enter in a chat or a mail, is held by the guard the way a risky command
is, and goes through only on their yes to the question the app put to them. The tool looks at that yes again by itself, and
knows more than the guard: what a number or the beginning of a name really stands for.

Shown here with the real guard as a hook, a throwaway record and a made-up window: nothing real is pressed."""
import contextlib, io, json, os, subprocess, sys, time

import spoken

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB")

# every word of the list, in two forms
FORMS = {"send": ("Send", "Sends"), "post": ("Post", "Posting"), "publish": ("Publish", "Publishes"), "delete": ("Delete", "Deleting"),
         "erase": ("Erase", "Erasing"), "pay": ("Pay now", "Paying"), "buy": ("Buy", "Buying"), "purchase": ("Purchase", "Purchasing"), "sell": ("Sell", "List for sale"),
         "order": ("Order", "Place your orders"), "install": ("Install", "Installing"), "uninstall": ("Uninstall", "Uninstalls"), "unknown": ("Run anyway", "Keep anyway"),
         "empty": ("Empty Recycle Bin", "Emptying trash"), "discard": ("Discard", "Discarding"), "overwrite": ("Overwrite", "Overwriting")}
OTHER = ["Supprimer", "Envoyer", "Payer", "Acheter", "Publier", "Vider la corbeille", "Écraser", 
         "Enviar", "Eliminar", "Apagar", "Pagar", "Comprar", "Esvaziar a reciclagem", "Borrar", "Vaciar papelera",
         "Invia", "Elimina", "Cancella", "Paga", "Acquista", "Svuota cestino", "&Delete", "DELETE…", "Se&nd"]
NOT = ["Sender name", "Cancel", "Cancelled", "Design", "Postal code", "Signature", "Payment methods", "Reorder", "Page", "Information", "Report", "Compare", "Save", "Save as", "File",
       "Open", "Close", "Formation", "Present", "Buyer", "Emptiness", "Assign", "Resign", "Borrow", "Videos", "Sentence", "Signal", ""]


def N(ctype, name="", kids=(), **k):
    d = {"type": ctype, "name": name, "enabled": True, "offscreen": False, "password": False, "rect": (10, 10, 90, 30), "aid": "", "pats": {"invoke"}, "kids": list(kids)}
    d.update(k)
    return d


def window():
    """A made-up mail window."""
    return N(50032, "New message - Mail", pats=set(), kids=[
        N(50011, "File", pats={"expand"}, expand=0, rect=(0, 0, 40, 20)), N(50011, "Format", pats={"expand"}, expand=0, rect=(40, 0, 80, 20)),
        N(50004, "Send to", pats={"value"}, rect=(0, 30, 200, 50)), N(50002, "Delete after sending", pats={"toggle"}, toggle=0, rect=(0, 60, 200, 80)),
        N(50000, "Send", rect=(0, 90, 60, 110)), N(50000, "Attach", rect=(70, 90, 130, 110)), N(50005, "Delete draft", rect=(140, 90, 220, 110)),
        N(50000, "Pay now", pats=set(), rect=(0, 120, 60, 140)), N(50011, "Uninstall", pats={"expand"}, expand=0, rect=(0, 150, 60, 170)),
    ])


class World:
    def __init__(self):
        self.tree, self.hwnd, self.fg, self.windows, self.now = window(), 4242, 4242, {4242}, 0.0
        self.acted, self.clicked, self.typed, self.keyed, self.say, self.on_late, self.fail_expand = [], [], [], [], "", None, False

    def clock(self):
        return self.now

    def window(self, part):
        return self.hwnd, "mail.exe", "New message - Mail", ""

    def root(self, hwnd):
        return self.tree

    def children(self, node, expired):
        return list(node.get("kids") or [])

    def act(self, item, how):
        if how == "expand" and self.fail_expand:
            return "click"                                   # (it had no way to be opened after all)
        self.acted.append((how, item["name"]))
        return how

    def click(self, item, say):
        self.clicked.append(item["name"])
        print(say)
        return 0

    def click_quiet(self, item, say):
        self.clicked.append(item["name"])
        return 0, say

    def stopped(self):
        return ""

    def front(self):
        return self.fg

    def tops(self):
        return frozenset(self.windows)

    def check(self):
        return ""

    def done(self):
        pass

    def sleep(self, s):
        self.now += s

    def type(self, text):
        self.typed.append(text)
        return 0, f"typed {len(text)} characters into Mail"

    def key(self, combo):
        self.keyed.append(combo)
        return 0, f"pressed {combo}"

    def focused(self):
        return getattr(self, "focus", None)


@spoken.with_key()
def run(check):
    sys.path.insert(0, PC)
    try:
        import screenrisk as R
        import elements as E
        import notskynet_paths as P
        import consent
    except Exception as e:
        check("there is one place that says what on their screen waits for their spoken yes (app/core/engine/guard/screenrisk.py)", False, repr(e)[:200])
        return

    # ---- the words ----
    for word, forms in FORMS.items():
        got = [R.consequential(f, "button") for f in forms]
        check(f"\"{word}\": a button named {forms[0]!r} or {forms[1]!r} waits for their yes", all(got), str(got))
    missed = [n for n in OTHER if not R.consequential(n, "button")]
    check("...and the same in French, Portuguese, Spanish and Italian, with or without accents, a menu's letter mark or dots", not missed, str(missed))
    caught = [n for n in NOT if R.consequential(n, "button")]
    check("a word is matched as a word with its endings, never inside another (\"Sender name\", \"Cancel\", \"Design\", \"Signature\", \"Formation\")", not caught, str(caught))
    kinds = {k: R.consequential("Send to", k) for k in ("button", "link", "menu", "item", "edit", "combo", "check", "radio", "tab")}
    check("only what is pressed counts: a button, a link, a menu item, a row; a text field, a checkbox or a tab named after it is not a press of it",
          all(kinds[k] for k in ("button", "link", "menu", "item")) and not any(kinds[k] for k in ("edit", "combo", "check", "radio", "tab")), str(kinds))
    check("when only the name is known (the guard), the name decides", R.consequential("Send") == "send" and R.consequential("Attach") == "", "")

    # ---- the guard: the same hold, the same question, the same record of their words ----
    home = os.environ["NOTSKYNET_HOME"]                          # (the throwaway home of this run: the tool below reads the same record)
    base = {k: v for k, v in os.environ.items() if k not in MARKS}
    base.update(ASSISTANT="1", NOTSKYNET_HOME=home, NOTSKYNET_SIGN_PUB=spoken.PUB, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"))
    for f in (P.data("actions.log"), P.data("ask-pending.json")):
        try:
            os.remove(f)
        except OSError:
            pass

    def hook(cmd, tool="Bash", agent=None, **env):
        ev = {"tool_name": tool, "tool_input": {"command": cmd}}
        if agent:
            ev["agent_id"] = agent
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps(ev), capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env={**base, **env}, cwd=home, timeout=60)
        try:
            return "deny: " + json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        except Exception:
            return "allow" + (" !" + r.stderr[-200:] if r.stderr.strip() else "")

    def said(text, via=None):
        os.makedirs(P.RAW, exist_ok=True)
        e = {"kind": "turn", "role": "user", "t": time.time(), "text": text}
        if via:
            e["via"] = via
        with open(os.path.join(P.RAW, time.strftime("%Y-%m-%d") + ".jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(spoken.line(e)) + "\n")

    def answer(words="Yes.", how="yes"):
        spoken.answer(P.STATE, P.RAW, words, how)
        consent.clear_ask()

    EL = os.path.join(PC, "elements.py").replace(chr(92), "/")
    held = {
        "a press by its name": f'python "{EL}" press "Send"',
        "the path without quotes": f"python {EL} press Send",
        "as a module": 'python -m elements press "Delete draft"',
        "in PowerShell's words": f"& python '{EL}' press 'Pay now' --window Mail",
        "in French": f'python "{EL}" press "Supprimer"',
        "one step of a batch among harmless ones": f"python \"{EL}\" do \"press 'File'; press 'Delete draft'; expect 'OK'\"",
        "a batch in single quotes": f"python \"{EL}\" do 'press \"File\"; press \"Send\"'",
        "text and then Enter in one batch": f"python \"{EL}\" do \"focus 'Message'; type 'on my way'; key enter\" --window Mail",
        "text that ends in a new line (Enter)": f"python \"{EL}\" do \"type 'on my way\\n'\" --window Mail",
        "Enter after a wait after the text": f"python \"{EL}\" do \"type 'on my way'; wait 1; key Enter\" --window Mail",
        "the tool named through a variable": f'$e="{EL}"; python $e press "Send"',
        "the steps in a variable": f"s=\"press 'Send'\"; python \"{EL}\" do \"$s\"",
        "the press handed to Python as code": "python -c \"import elements; elements.main(['press', 'Send'])\"",
        "after a harmless call of the same tool": f'python "{EL}" list; python "{EL}" press "Send"',
        "a script written and run in one command": f"cat > D:/made-up/e.sh <<'E'\npython {EL} press Delete\nE\nbash D:/made-up/e.sh",
        "a text handed on to a shell": f"cat <<'E' | bash\npython {EL} press Delete\nE",
        "a written text the shell runs a part of": f"cat > D:/made-up/e.txt <<E\n$(python {EL} press Delete)\nE",
        "a press beside a written text": f"cat > D:/made-up/e.txt <<'E'\nhello\nE\npython {EL} press Delete",
    }
    for what, cmd in held.items():
        consent.clear_ask()
        a = hook(cmd)
        check(f"the guard holds {what}, and the app asks", a.startswith("deny:") and "needs their yes" in a and consent.waiting(), f"{cmd[-70:]} -> {a[:120]}")
    consent.clear_ask()
    free = {
        "a press of something harmless": f'python "{EL}" press "Attach"',
        "a program edited through a file, whose text names the tool": f"cat > D:/made-up/edit_kites.py <<'E'\npc = '{EL}'  # press play; the erased ones stay out\nE\necho ok; grep -n pc D:/made-up/kites.py",
        "a batch of harmless steps": f"python \"{EL}\" do \"press 'File'; press 'Save as'; type 'notes.txt'; key ctrl+s\"",
        "the list": f'python "{EL}" list --kind button',
        "a field that is only named like it": f'python "{EL}" press "Sender name"',
        "a press among text fields only (--kind edit)": f'python "{EL}" press "Send to" --kind edit',
        "typed text that speaks of sending (a text is not a press)": f"python \"{EL}\" do \"type 'please send me the file and delete the old one'\"",
        "Enter with no text before it in the batch": f"python \"{EL}\" do \"press 'File'; key enter\"",
        "text and Enter where nobody is written to": f"python \"{EL}\" do \"type 'red kites'; key enter\" --window \"Pictures\"",
        "a press by a number (the tool judges what the number stands for)": f'python "{EL}" press 3',
    }
    for what, cmd in free.items():
        a = hook(cmd)
        check(f"...and not {what}", a == "allow", f"{cmd[-70:]} -> {a[:160]}")
    click = hook(f'python "{EL[:-11]}screen.py" click 300 200')
    check("a click at a place of the screen, which names nothing, passes as it did before", click == "allow", click[:160])
    a = hook(f'python "{EL}" press "Send"', agent="a1")
    check("a helper's press is held too: the app asks, and it is told how to wait for the answer", a.startswith("deny:") and "askctl.py wait" in a and (consent.waiting() or {}).get("helper") is True, a[:160])
    consent.clear_ask()
    u = hook(f'python "{EL}" press "Send"', NOTSKYNET_UNATTENDED="1")
    check("a run nobody attends is refused outright, and nothing is asked for it", u.startswith("deny:") and "their screen" in u and not consent.waiting(), u[:160])

    # the path of a yes, with the real guard and a made-up window
    def go(w, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = E.main(list(argv), world=w)
        return code, out.getvalue().strip()

    cmd = f'python "{EL}" press "Send"'
    w = World(); code, out = go(w, "press", "Send")
    check("the tool refuses by itself what was never asked: it is not pressed, and it says to say what is about to be pressed and ask", code == 2 and w.acted == [] and "spoken yes" in out and "press \"Send\"" in out, f"{code} {out[:200]}")
    first, q = hook(cmd), consent.waiting() or {}
    check("held, the question waits like any other the guard asks", first.startswith("deny:") and q.get("text") == "Press Send?" and q.get("source") == "guard", str(q)[:200])
    said("yes", via="tap")
    said("yes, send it")
    early = hook(cmd + " # assistant-confirmed")
    w = World(); code, out = go(w, "press", "Send")
    check("a tapped yes, a yes that answered no question and the old marker open nothing, at the guard or at the tool", early.startswith("deny:") and code == 2 and w.acted == [], early[:120])
    answer("Yes, send it.")
    w = World(); code, out = go(w, "press", "Send")
    check("their yes alone is not enough for the tool: the guard must have passed this very command", code == 2 and w.acted == [], f"{code} {out[:120]}")
    passed = hook(cmd)
    w = World(); code, out = go(w, "press", "Send")
    check("after their yes the same command passes the guard, and the tool presses it", passed == "allow" and code == 0 and w.acted == [("invoke", "Send")] and out == 'pressed button "Send" in Mail', f"{passed[:100]} | {code} {out[:160]}")
    w = World(); code, out = go(w, "press", "Send")
    check("one yes presses once: the same yes does not press a second time", code == 2 and w.acted == [] and "already used" in out, f"{code} {out[:200]}")
    w = World(); code, out = go(w, "press", "Pay now")
    check("...and it is a yes to what was asked, not to another thing that needs one", code == 2 and w.acted == [] and w.clicked == [], f"{code} {out[:120]}")
    check("...nor does it let the guard pass a second press", hook(cmd).startswith("deny:"), "")
    answer("No, leave it.", "no")
    check("a no is a no, and it is not asked again", "They said no" in hook(cmd) and not consent.waiting(), "")
    old = os.environ.get("NOTSKYNET_UNATTENDED")
    os.environ["NOTSKYNET_UNATTENDED"] = "1"
    try:
        none = R.grant()
    finally:
        os.environ.pop("NOTSKYNET_UNATTENDED", None) if old is None else os.environ.__setitem__("NOTSKYNET_UNATTENDED", old)
    check("for a run nobody attends no yes stands, whatever the record holds", none is None, "")

    # ---- what the tool knows and the guard cannot ----
    w = World(); go(w, "list")
    nums = {r.split('"')[1]: r.split(" ")[0] for r in go(w, "list")[1].splitlines()[1:] if '"' in r}
    code, out = go(w, "press", nums["Send"])
    check("by its number such a thing is not pressed: the tool knows what the number stands for and asks for it by name", code == 2 and w.acted == [] and "spoken yes" in out, f"{code} {out[:160]}")
    code, out = go(w, "press", "Delete dr")
    check("...nor by the beginning of its name", code == 2 and w.acted == [] and "spoken yes" in out, f"{code} {out[:160]}")
    w = World(); code, out = go(w, "press", "Send to")
    check("a text field named like it gets the cursor without a question: that is no press of Send", code == 0 and w.acted == [("focus", "Send to")], f"{code} {out[:160]}")
    w = World(); code, out = go(w, "press", "Delete after sending")
    check("...and a checkbox is switched", code == 0 and w.acted == [("toggle", "Delete after sending")], f"{code} {out[:160]}")
    w = World(); code, out = go(w, "press", nums["Format"])
    check("a menu that only opens is opened: opening \"Format\" formats nothing", code == 0 and w.acted == [("expand", "Format")], f"{code} {out[:160]}")
    w = World(); w.fail_expand = True; code, out = go(w, "press", nums["Uninstall"])
    check("...but when it turns out it can only be clicked, the click is a press and waits for the yes", code == 2 and w.clicked == [] and "spoken yes" in out, f"{code} {out[:160]} {w.clicked}")
    w = World(); code, out = go(w, "press", "Send", "--dry")
    check("--dry presses nothing and says that it would need their yes", code == 0 and w.acted == [] and "spoken yes" in out, out[:200])

    # ---- a batch hides nothing ----
    w = World(); code, out = go(w, "do", "press 'File'; press 'Send'")
    check("a batch with such a press and no yes runs nothing at all, not even the harmless steps before it", code == 2 and w.acted == [] and "Nothing was run" in out and "spoken yes" in out, f"{code} {out[:200]} {w.acted}")
    w = World(); code, out = go(w, "do", f"press 'File'; press #{nums['Send']}; press 'Attach'")
    check("a number in a batch that stands for such a thing: that step is refused as it is reached, and nothing after it runs",
          code == 2 and w.acted == [("expand", "File")] and "2 failed" in out and "spoken yes" in out and "3 not run" in out, f"{code} {out[:300]} {w.acted}")
    for steps in ("type 'on my way'; key enter", "type 'on my way\\n'", "type 'a'; press 'File'; key enter"):
        w = World(); code, out = go(w, "do", steps)
        check(f"text and Enter in one batch ({steps[:22]}) with no yes: nothing is typed", code == 2 and w.typed == [] and w.keyed == [] and "Enter" in out, f"{code} {out[:160]}")
    w = World(); w.focus = ("Send", "button"); code, out = go(w, "do", "key tab; key enter")
    check("Enter while the keyboard is on such a button is a press of it: not without their yes", code == 2 and w.keyed == ["tab"] and "2 failed" in out and "spoken yes" in out, f"{code} {out[:200]} {w.keyed}")
    w = World(); w.focus = ("Send to", "edit"); code, out = go(w, "do", "key enter")
    check("...in a field that is only named like one, Enter is Enter", code == 0 and w.keyed == ["enter"], f"{code} {out[:160]}")
    w = World(); w.tree["kids"][4]["key"] = "Alt+S"; code, out = go(w, "do", "key alt+s")
    check("Alt and the letter that the window says presses such a button: not without their yes either", code == 2 and w.keyed == [] and "spoken yes" in out, f"{code} {out[:200]}")
    w = World(); w.tree["kids"][0]["key"] = "Alt+F"; code, out = go(w, "do", "key alt+f")
    check("...the letter of a harmless menu is a key like the others", code == 0 and w.keyed == ["alt+f"], f"{code} {out[:160]}")
    w = World(); code, out = go(w, "do", "type 'a\tb'")
    check("a Tab hidden in a typed text (it would move to a button unseen) refuses the batch", code == 1 and w.typed == [] and "Nothing was run" in out, f"{code} {out[:160]}")
    w = World(); code, out = go(w, "do", "press 'File'; key enter")
    check("Enter with no text before it in the batch is a key like the others", code == 0 and w.keyed == ["enter"], f"{code} {out[:160]}")
    bcmd = f"python \"{EL}\" do \"press 'File'; type 'on my way'; key enter; press 'Delete draft'\" --window Mail"
    b1 = hook(bcmd)
    answer("Yes, go ahead.")
    b2 = hook(bcmd)
    w = World(); code, out = go(w, "do", "press 'File'; type 'on my way'; key enter; press 'Delete draft'")
    check("held and then said yes to, the whole batch runs: the yes was to all that was said",
          b1.startswith("deny:") and b2 == "allow" and code == 0 and w.acted == [("expand", "File"), ("invoke", "Delete draft")] and w.typed == ["on my way"] and w.keyed == ["enter"], f"{b1[:60]} | {b2[:60]} | {code} {out[:300]}")
    tcmd = f"python \"{EL}\" do \"type 'delete the pay now offer'; key enter; press #{nums['Pay now']}\" --window Mail"
    t1 = hook(tcmd); answer(); t2 = hook(tcmd)
    w = World(); go(w, "list"); code, out = go(w, "do", f"type 'delete the pay now offer'; key enter; press #{nums['Pay now']}")
    check("a yes to text and Enter is no yes to a press the same batch hides behind a number, though the text names it",
          t1.startswith("deny:") and t2 == "allow" and code == 2 and w.typed == ["delete the pay now offer"] and w.keyed == ["enter"] and w.clicked == [] and w.acted == [] and "3 failed" in out, f"{t2[:60]} | {code} {out[:300]}")
    w = World(); code, out = go(w, "do", "press 'File'; press 'Send'")
    check("...and to nothing else: another batch, with a press that was not in it, runs nothing", code == 2 and w.acted == [], f"{code} {out[:160]}")
    log = ""
    try:
        log = open(P.data("actions.log"), encoding="utf-8").read()
    except OSError:
        pass
    check("the hold is in the record of what he did, with the reason on a line of its own", "BLOCKED: " in log and "'screen: press \"Send\"" in log.replace('\\"', '"') and "Bash*" in log, log[-300:])
    # ---- a payment within a whole job: for the price they agreed to, and no more ----
    consent.note_ask("ask", key="job", acts=[{"kind": "pay", "target": "20 chf, lamps.example", "job": True}])
    answer("Yes, all of it.")
    pcmd = f'python "{EL}" press "Pay now" --window "Checkout - lamps.example"'
    paid = hook(pcmd)
    seen = {t: bool(R.grant(look=lambda t=t: [t])) for t in ("Total: CHF 19.90", "Total: CHF 24.90", "Total: EUR 19.90", "Thank you")}
    check("a yes to a job with a price: the payment goes for that price, never for more, in another currency or with no total to be seen",
          paid == "allow" and list(seen.values()) == [True, False, False, False], f"{paid[:160]} {seen}")
    check("the file that says so is among those whose change is noticed", "app/core/engine/guard/screenrisk.py" in open(os.path.join(ROOT, "app", "core", "engine", "guard", "guardcheck.js"), encoding="utf-8").read(), "")
