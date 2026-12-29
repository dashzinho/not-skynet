"""24 Dec 2026: "Remove all items" in a shop's cart waited for a spoken yes like any other "Remove". They do not want to be
asked for that: nothing is lost by it. Every other removing, deleting, paying and buying is held as before, and so is a
"Remove" of which nothing says that it stands in a cart.

Shown with the real guard as a hook and a made-up window: nothing real is pressed."""
import contextlib, io, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PC = os.path.join(ROOT, "app", "features", "abilities", "pc")
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB")
CART = "Steam Shopping Cart - Google Chrome"


def N(name, ctype=50000, **k):
    return {"type": ctype, "name": name, "enabled": True, "offscreen": False, "password": False, "rect": (10, 10, 90, 30), "aid": "", "pats": {"invoke"}, "kids": [], **k}


class World:
    def __init__(self, title=CART, app="chrome.exe", kids=None):
        names = ("Remove all items", "Remove", "Remove Blue Lamp from cart", "Remove account", "Delete", "Pay now", "Account")
        self.title, self.app, self.acted, self.now = title, app, [], 0.0
        self.tree = N(title, 50032, pats=set(), kids=kids or [N(n) for n in names])

    def clock(self): return self.now
    def sleep(self, s): self.now += s
    def window(self, part): return 4242, self.app, self.title, ""
    def root(self, hwnd): return self.tree
    def children(self, node, expired): return list(node.get("kids") or [])
    def act(self, item, how): self.acted.append(item["name"]); return how
    def stopped(self): return ""
    def check(self): return ""
    def front(self): return 4242
    def tops(self): return frozenset({4242})
    def done(self): pass
    def focused(self): return None


def run(check):
    sys.path.insert(0, PC)
    import elements as E, screenrisk as R
    import notskynet_paths as P

    # ---- which page is a cart, which name takes an item out of it ----
    carts = [CART, "Shopping Cart", "Amazon.com Shopping Cart - Mozilla Firefox", "Amazon.co.uk Shopping Basket", "Your Cart (3) | Lamps and more", "Cart - Lamps and more - Google Chrome",
             "Carrinho de compras - Loja", "Votre panier - Boutique", "Carrello | Negozio"]
    got = [t for t in carts if not R.cart_page(t)]
    check("a page whose title is a cart's own name is a cart, in the languages he knows", not got, str(got))
    others = ["", None, "Steam", "Steam - Google Chrome", "Inbox - Mail", "Your cart - someone@example.com - Gmail", "Shopping cart - Google Docs", "Shopping cart.docx - Word", "Cart - File Explorer",
              "How to build a shopping cart in ten steps - Blog", "Cartoon - Videos", "Subscriptions - Shop", "Shopping cart - Google Search", "Descartes - Shop"]
    got = [t for t in others if R.cart_page(t)]
    check("a mail, a document, a folder or a page about carts is none, and neither is a title that does not tell", not got, str(got))
    check("the tool also wants a browser or a shop's program: a folder called Cart is none", R.in_cart("chrome.exe", CART) and not R.in_cart("explorer.exe", "Cart") and not R.in_cart("", CART), "")
    items = ["Remove", "Remove all items", "Remove item", "REMOVE", "Remove from cart", "Remove Blue Lamp from cart", "Remover todos os itens", "Retirer du panier", "Quitar", "Rimuovi"]
    got = [n for n in items if R.pressing(n, "button", True)]
    check("in a cart, what takes an item out asks nothing", not got, str(got))
    got = [n for n in items if not R.pressing(n, "button", False) or not R.consequential(n, "button")]
    check("...and the same names anywhere else wait for their yes", not got, str(got))
    never = ["Remove account", "Remove card", "Remove subscription", "Remove payment method", "Remove address", "Remove device", "Remove file", "Remove my account from cart", "Remove and pay", "Remove all messages",
             "Delete", "Delete account", "Uninstall", "Unsubscribe", "Pay now", "Buy now", "Place your order", "Checkout", "Empty Recycle Bin", "Confirm"]
    got = [n for n in never if not R.pressing(n, "button", True)]
    check("in a cart everything else is held as before: another thing removed, deleting, uninstalling, paying, buying", not got, str(got))

    # ---- the guard ----
    home = os.environ["NOTSKYNET_HOME"]
    base = {**{k: v for k, v in os.environ.items() if k not in MARKS}, "ASSISTANT": "1", "NOTSKYNET_HOME": home, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}
    EL = os.path.join(PC, "elements.py").replace(chr(92), "/")

    def clean():
        for f in (P.data("actions.log"), P.data("screen-yes.json"), P.data("ask-pending.json"), R._hint_file()):
            with contextlib.suppress(OSError):
                os.remove(f)

    def hook(rest):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": f'python "{EL}" {rest}'}}),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=base, cwd=home, timeout=60)
        try:
            return "deny: " + json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        except Exception:
            return "allow" + (" !" + r.stderr[-200:] if r.stderr.strip() else "")

    def go(w, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = E.main(list(argv), world=w)
        return code, out.getvalue().strip()

    clean()
    try:
        for rest in (f'press "Remove all items" --window "{CART}"', 'press "Remove" --window "Shopping Cart"', f"do \"press 'Remove'; wait 1; press 'Remove all items'\" --window \"{CART}\""):
            a = hook(rest)
            check(f"the guard lets a cart's removing through: {rest[:45]}", a == "allow", a[:200])
        for rest in ('press "Remove all items"', 'press "Remove all items" --window "Steam"'):
            a = hook(rest)
            check(f"when it cannot tell that it is a cart it holds, and says so: {rest[-30:]}", a.startswith("deny:") and "nothing here says that it is a shopping cart" in a, a[:260])
        for rest in ('press "Remove" --window "Inbox - Mail"', f'press "Remove account" --window "{CART}"', f'press "Delete" --window "{CART}"', f'press "Pay now" --window "{CART}"', f'press "Uninstall" --window "{CART}"',
                     f"do \"press 'Remove'; press 'Pay now'\" --window \"{CART}\"", f"do \"press 'Account'; press 'Remove'\" --window \"{CART}\"", f'press "$x" --window "{CART}"; echo remove'):
            a = hook(rest)
            check(f"held as before: {rest[:60]}", a.startswith("deny:"), a[:200])

        # ---- the tool, which sees the real window ----
        for name in ("Remove all items", "Remove", "Remove Blue Lamp from cart"):
            w = World(); code, out = go(w, "press", name, "--window", CART)
            check(f"in a cart the tool presses \"{name}\" without a question", code == 0 and w.acted == [name], f"{code} {out[:200]}")
        for name in ("Remove account", "Delete", "Pay now"):
            w = World(); code, out = go(w, "press", name, "--window", CART)
            check(f"...and not \"{name}\"", code == 2 and w.acted == [] and "spoken yes" in out, f"{code} {out[:200]}")
        w = World(); code, out = go(w, "do", "press 'Remove'; press 'Remove all items'", "--window", CART)
        check("several items in one call go too", code == 0 and w.acted == ["Remove", "Remove all items"], f"{code} {out[:300]}")
        w = World(); code, out = go(w, "do", "press 'Account'; press 'Remove'", "--window", CART)
        check("a step that may lead to another page ends it: nothing is run", code == 2 and w.acted == [], f"{code} {out[:300]}")
        w = World(kids=[N("Your account", 50032, dialog=True, pats=set(), kids=[N("Remove your account?", 50020, pats=set()), N("Remove")])])
        code, out = go(w, "press", "Remove", "--window", CART)
        check("\"Remove\" under a question about an account is no item, on whatever page", code == 2 and w.acted == [], f"{code} {out[:200]}")
        clean()
        for title, app in (("Shared folder - Files", "chrome.exe"), ("Cart", "explorer.exe")):
            w = World(title, app); code, out = go(w, "press", "Remove", "--window", "Cart")
            check(f"a --window that says cart does not make {title!r} in {app} one: not pressed, and it says why", code == 2 and w.acted == [] and "nothing here says that it is a shopping cart" in out, f"{code} {out[:200]}")
        a = hook('press "Remove" --window "Cart"')
        check("...and the guard then holds that name too, so that their yes can be asked for", a.startswith("deny:"), a[:200])
        clean()
        w = World("Shared folder - Files"); code, out = go(w, "do", "press 'Remove all items'", "--window", "Cart")
        a = hook("do \"press 'Remove all items'\" --window \"Cart\"")
        check("the same for a batch", code == 2 and w.acted == [] and a.startswith("deny:"), f"{code} {out[:160]} | {a[:120]}")
    finally:
        clean()
