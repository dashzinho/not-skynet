"""What on their screen is never pressed without their spoken yes, in one place: read by the guard before the command
runs (app/core/engine/guard/guard.py) and by the tool itself as it is about to press (app/features/abilities/pc/elements.py), so neither is the
only gate.

15 Dec 2026: pressing by name made him fast (elements.py press "Send" is one line, and `do` runs six steps without a
look in between), and nothing judged WHAT was pressed: a button that sends, pays or deletes went as easily as one that
opens a menu. Now a press whose target is named like something that cannot be taken back waits for the same yes a
risky command waits for:

  the guard    holds the command (BLOCKED in actions.log, the question on his stage), and lets the same command
               through with  # assistant-confirmed  only after his recorded, spoken yes (engine/guard/consent.py). Nothing new
               was invented for this: it is the path every risky command takes. A tap or a posted answer is no yes.
  the tool     knows more than the guard (the real name and kind of what a number or a beginning of a name stands
               for), and presses such a thing only when that same record holds: this very command was held, confirmed
               by the guard a moment ago, and his yes was said after the hold and after the last press it was used
               for. One yes, one command.

    consequential(name, kind)      the word that makes it so ("send", "delete" ...), or ''
    parse_steps(text)              the steps of `elements.py do`, checked against its small vocabulary
    pressing(name, kind, cart)     the same, but taking an item out of a shopping cart (cart: the page is one) is free
    in_cart(app, title)            is this window a shop's cart? (cart_page(title): by what its title says alone)
    risks(steps, cart)             what in a batch needs his yes, by name alone (before anything is looked at)
    command_reason(cmd)            for the guard: what this command line would press that needs his yes, or ''
    grant()                        for the tool: the yes that stands for the command now running, or None

Words are matched as words with their endings ("Deleting", "Sends", "Supprimer"), in the five languages of
voice/phrases.json (en, fr, pt, es, it), never inside another word ("Sender name", "Design", "Cancel"). Only what is
pressed counts: a button, a link, a menu item, a row. A text field or a checkbox named "Send to" is not a press of
Send. Standard library only: the guard's hook runs without the app's environment."""
import datetime as dt
import json
import os
import re
import time
import unicodedata

PRESSABLE = {"button", "link", "menu", "item"}          # elements.py's kinds whose press does what the name says
HARMLESS = {"edit", "check", "tab"}                     # --kind values under which no such thing can be pressed
MAX_STEPS = 6
MAX_WAIT = 3.0
FRESH = 120            # s: the guard's confirmation of the command now running is at most this old
WINDOW = 900           # s: how far back the hold of that command is looked for (as guard.py does)

# (what it does, the words). Each alternative is a whole word, or whole words, of a name with its accents taken off.
WORDS = [
    ("send", r"send(?:s|ing)?|sent|resend(?:s|ing)?|envo[iy]\w*|envi(?:ar|a|e|ou|ado|ando)|invi(?:are|a|o|ato|ando)|spedi(?:re|sci|to)"),
    ("submit", r"submit(?:s|ted|ting)?|soumet\w*|soumis|submet\w*"),
    ("post", r"post(?:s|ed|ing)?|poster|postez|postar"),
    ("publish", r"publish(?:es|ed|ing)?|publi(?:er|e|ez|es)|public(?:ar|a|ado|ando)|publique|pubblic\w*"),
    ("delete", r"delet(?:e|es|ed|ing|ion)|supprim\w*|suppression|elimin\w*|apag\w*|exclu(?:ir|i|a)|borr(?:ar|a|e|ando)|suprim\w*|cancell(?:a|are|i|ato|ata)"),
    ("remove", r"remov\w*|retir(?:er|ez|e)|enlev(?:er|ez|e)|quitar|rimuov\w*|rimozione"),
    ("erase", r"eras(?:e|es|ed|ing)|effac\w*"),
    ("pay", r"pay(?:s|ing)?|paid|payer|payez|paye|paie|paiement|pag(?:ar|are|ue|a|o|hi|ando|amento|amentos)"),
    ("buy", r"buy(?:s|ing)?|bought|achet(?:er|ez|e)|achat|compr(?:ar|are|a|e|i|o|ando)|acquist\w*"),
    ("purchase", r"purchas(?:e|es|ed|ing)"),
    ("order", r"order(?:s|ed|ing)?|command(?:er|ez|e|es)|encomend\w*|pedidos?|pedir|ordin(?:a|are|i|e)"),
    ("check out", r"checkouts?|check(?:s|ed|ing)? out|finalizar (?:a )?compra"),
    ("confirm", r"confirm(?:s|ed|ing|er|ez|e|ar|a|o|are)?|conferm\w*"),
    ("sign", r"sign(?:s|ed|ing)?|signer|signez|signe|assin(?:ar|a|e)|firm(?:ar|are|a|e|i|ado|ato)"),
    ("install or uninstall", r"(?:re|un|des|dis|de)?instal\w*"),
    ("format", r"format(?:s|ted|ting|er|ez|e|age|ar|a|acao|ear|ea|tare|ta|tazione)?"),
    ("reset", r"reset(?:s|ting)?|reinitialis\w*|redefin\w*|repor|restablec\w*|reimpost\w*|ripristin\w*"),
    ("shut down", r"shut(?:s|ting)? down|shutdown|eteindre|eteins|eteignez|arret(?:er|ez)|deslig\w*|encerr(?:ar|a|e)|spegn\w*|arresta(?:re)?"),
    ("restart", r"restart(?:s|ed|ing)?|reboot(?:s|ed|ing)?|redemarr\w*|reinici\w*|riavvi\w*"),
    ("log out", r"log(?:s|ged|ging)? (?:out|off)|logout|logoff|sign(?:s|ed|ing)? out|signout|deconnect\w*|deconnexion|terminar sessao|cerrar sesion|disconnett\w*|disconnessione|esci"),
    ("empty", r"empt(?:y|ies|ied|ying)|vider|videz|esvazi\w*|vaci(?:ar|a|e|ando)|svuot\w*"),
    ("discard", r"discard(?:s|ed|ing)?|abandonn(?:er|ez|e)|descart\w*|scart(?:a|are|i)"),
    ("overwrite", r"overwrit(?:e|es|ing|ten)|overwrote|ecras\w*|sobrescrev\w*|sobrepor|sobre?escrib\w*|sovrascriv\w*"),
    # 16 Dec 2026 (a review of the merged pilot): names that move money, bind him or throw away, and that no word above
    # caught; and German, which BACKS_OUT already answered in. Not here on purpose: Reply, Forward, Share, Upload,
    # Comment (each opens something; what sends it is asked about), Exit and Quit (closing is another rule's).
    ("transfer", r"transfer(?:s|red|ring)?|withdraw(?:s|al|ing)?|virement|virer|transferir|transferencia|trasferi\w*|bonifico|uberweis\w*"),
    ("donate or subscribe", r"donat(?:e|es|ed|ing|ion)|(?:un)?subscrib(?:e|es|ed|ing)|s ?abonner|abonnez|desabonn\w*|subscrever|assinatura|abbonati|abonnieren"),
    ("book or bid", r"book now|reserve now|reserver|reservar|prenota\w*|buchen|(?:place )?bids?|bidding"),
    ("accept", r"accept(?:s|ed|ing)?|i agree|agree(?:s|d)?|accepter|acceptez|j accepte|aceit(?:ar|o|e)|acept(?:ar|o|e)|accett(?:a|o|are)|akzeptieren|zustimmen"),
    ("put in the bin", r"(?:move|send) to (?:the )?(?:trash|bin|recycle bin)|trash|wipe(?:s|d)?|mettre a la corbeille|mover para a? ?lixeira|mover a la papelera|sposta nel cestino|papierkorb"),
    ("commit or merge", r"commit changes|merge pull request|squash and merge|rebase and merge|force push|tweet|retweet"),
    ("delete", r"losch\w*|entfern\w*|vernicht\w*"),
    ("send", r"senden|absenden|abschicken|gesendet"),
    ("buy", r"kaufen|bezahlen|bestellen|zahlungspflichtig\w*"),
    ("replace all", r"replac(?:e|es|ed|ing) all|remplac(?:er|ez|e) tout|tout remplacer|substitu(?:ir|i|a) tud\w*|re?emplazar todo|sostitui\w* tutt\w*"),
]
_RX = [(what, re.compile(r"(?<![a-z0-9])(?:" + rx + r")(?![a-z0-9])")) for what, rx in WORDS]


# (a letter of another alphabet that looks like ours, and a sign that shows nothing, are read as what the eye reads:
# a Cyrillic S made "Send" nobody's word.)
_LOOKS = str.maketrans("\u0430\u0435\u043e\u0440\u0441\u0443\u0445\u0456\u0455\u0458\u0501\u0261\u04bb\u043a\u043c\u0442\u0432\u03b1\u03bf\u03c1\u03b5\u03b9\u03bd\u03c5\u0131", "aeopcyxisjdghkmtbaopeivui")


def fold(s):
    """A name as its words: lower case, accents off, anything that is not a letter or a figure a space ("Log-out",
    "Check&out" and "Supprimer…" read as "log out", "checkout", "supprimer")."""
    s = re.sub(r"(?<=\w)&(?=\w)", "", str(s or ""))                     # (the mark of a menu's letter: "Se&nd")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c) and unicodedata.category(c) != "Cf").casefold().translate(_LOOKS)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def consequential(name, kind=None):
    """'' or what pressing a thing with this name does that cannot be taken back. kind: elements.py's kind when it
    is known (then only what is pressed counts); None when only the name is (the guard): the name decides."""
    if kind is not None and kind not in PRESSABLE:
        return ""
    t = fold(name)
    if not t:
        return ""
    for t in (t, fold(_CAMEL.sub(" ", str(name)))):      # ("SendMessage" and "DeleteAll" are two words written as one)
        for what, rx in _RX:
            if rx.search(t):
                return what
    return ""


_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])")
# 16 Dec 2026: a dialog that asks whether to write over a file, or whether to keep what was changed, holds none of
# the words above, and "Yes" replaced the file while "Don't save" (read as backing out) threw the changes away.
_WRITES_OVER = re.compile(r"(?<![a-z0-9])(?:replac\w*|remplac\w*|substitu\w*|reemplaz\w*|sostitui\w*|ersetz\w*|already exists?|existe deja|ja existe|ya existe|esiste gia|existiert bereits)(?![a-z0-9])")
_ASKS_TO_KEEP = re.compile(r"(?<![a-z0-9])(?:unsaved|(?:want|wish|like) to save|save (?:your |the |these )?changes|changes (?:you made )?(?:may|will|might) not be saved|enregistrer (?:les|vos) modifications|guardar (?:as |os |las |los )?(?:alteracoes|cambios)|salvar (?:as )?alteracoes|salvare le modifiche|anderungen speichern|leave (?:this )?(?:site|page)|quitter (?:le|ce) site|quitter (?:la|cette) page|sair d\w+ (?:site|pagina)|salir de\w* (?:sitio|pagina))(?![a-z0-9])")
_THROWS_AWAY = re.compile(r"(?:don ?t save|do not save|no|non|nao|nein|ne pas enregistrer|nao (?:guardar|salvar)|no guardar|non salvare|nicht speichern|leave|quitter|sair|salir|esci|verlassen|close without saving|exit without saving|reload|recharger|recarregar)")


# 15 Dec 2026: "OK" under "Delete 3 files?" deletes, and its own name says
# nothing of it. So does an icon whose only words are its tooltip. What backs out of a dialog is never asked about.
BACKS_OUT = re.compile(r"(?:cancel\w*|annul\w*|no|non|nao|nein|close|fermer|fechar|cerrar|chiudi|back|retour|voltar|volver|indietro|keep\b.*|don ?t\b.*|do not\b.*|not now|later|skip|ne pas\b.*|nao\b.*|help|aide|ajuda|ayuda|aiuto|minimi\w*|maximi\w*|(?:more|details?|show|learn)\b.*)")
_IN_A_TITLE = {"format", "confirm", "sign"}              # ("Format cells", "Confirm", "Sign in": words of harmless dialogs)


def around(name, kind, tip="", dialog="", cart=False):
    """'' or what a press does that cannot be taken back, told by its tooltip or by the dialog it stands in."""
    if kind not in PRESSABLE:
        return ""
    if cart and removes_item(name):                       # (in a cart too: "Remove" under "Remove your account?" is no item)
        return _more_than_removing(fold(tip)) or _more_than_removing(fold(dialog))
    what = consequential(tip, kind)
    if what or not dialog:
        return what
    t = fold(dialog)
    if _ASKS_TO_KEEP.search(t) and _THROWS_AWAY.fullmatch(fold(name)):
        return "discard"
    if BACKS_OUT.fullmatch(fold(name)):
        return ""
    return next((w for w, rx in _RX if w not in _IN_A_TITLE and rx.search(t)), "") or ("overwrite" if _WRITES_OVER.search(t) else "")


# 24 Dec 2026: taking things out of a shopping cart asks nothing any more (they asked for that: it is put back with one
# press, and costs nothing). Only that: the name must be a cart line's own ("Remove", "Remove all items", "Remove ...
# from cart") AND the page must be a cart by its title. The guard knows the title only as --window says it; the tool
# looks at the real one, and at the program, before it presses. Where neither tells of a cart, it is held as before.
NO_CART = "remove something, and nothing here says that it is a shopping cart"
CLAIMED = "remove (its window is no shopping cart)"             # (what the guard is told when --window said cart and the window is none)
_COUNT = r"(?:\s*\(?\d+(?:\s+(?:items?|articles?|artigos?|articulos?|articoli))?\)?)?"
_CART_PAGE = re.compile(r"(?:\(\d+\)\s*)?(?:"
                        r"(?:(?:your|my)\s+)?(?:[\w.&']+\s+)?shopping\s+(?:cart|basket|bag|trolley)|(?:(?:your|my)\s+)?(?:cart|basket)|your\s+bag"
                        r"|(?:(?:mon|votre)\s+)?panier(?:\s+d.achats?)?|(?:(?:o\s+)?(?:meu|seu)\s+)?carrinho(?:\s+de\s+compras)?"
                        r"|(?:(?:mi|tu)\s+)?(?:carrito|cesta)(?:\s+de\s+(?:la\s+)?compras?)?|(?:(?:il\s+)?(?:mio|tuo)\s+)?carrello(?:\s+(?:della\s+spesa|degli\s+acquisti))?"
                        r"|(?:(?:mein|ihr)\s+)?(?:warenkorb|einkaufswagen))" + _COUNT)
# (a mail, a document or a folder may be called "Shopping cart" too)
_NO_SHOP = re.compile(r"@|\b(?:\w*mail|outlook|inbox|messages?|messenger|whatsapp|slack|teams|discord|docs|sheets|slides|drive|onedrive|dropbox|sharepoint|word|excel|powerpoint|"
                      r"notion|trello|jira|confluence|figma|github|gitlab|calendar|keep|search|settings|account|admin|files?|explorer)\b|\.(?:docx?|xlsx?|pptx?|pdf|txt|md|html?|py|js|zip)\b")
_SHOP_APPS = {"chrome", "msedge", "firefox", "brave", "opera", "vivaldi", "arc", "zen", "chromium", "librewolf", "steam", "steamwebhelper"}
_CART_NAME = re.compile(r"remove(?: (?:all|this|the|selected|\d+))*(?: (?:items?|products?|games?|articles?|everything))?(?: from (?:your |my |the )?(?:shopping )?(?:cart|basket|bag|trolley))?"
                        r"|remover(?: (?:tudo|todos|os|o|este))*(?: (?:itens|item|artigos?|produtos?))?(?: do (?:meu |seu )?carrinho)?"
                        r"|retirer(?: (?:tous|les|l|cet))*(?: (?:articles?|produits?))?(?: (?:du|de mon|de votre) panier)?"
                        r"|quitar(?: (?:todos|los|el|este))*(?: (?:articulos?|productos?))?(?: (?:del|de tu|de mi) (?:carrito|cesta)| de la cesta)?"
                        r"|rimuovi(?: (?:tutti|gli|l|questo))*(?: (?:articol[oi]|prodott[oi]))?(?: dal (?:mio |tuo )?carrello)?")
_CART_LINE = re.compile(r"remove (.{1,150}) from (?:your |my |the )?(?:shopping )?(?:cart|basket|bag|trolley)")
_NO_ITEM = re.compile(r"(?<![a-z0-9])(?:accounts?|subscriptions?|memberships?|cards?|payments?|address(?:es)?|users?|members?|devices?|files?|folders?|e ?mails?|mails?|messages?|photos?|profiles?|permissions?|access|apps?|"
                      r"conta|contas|compte|cuenta|assinaturas?|abonnements?|suscripcion(?:es)?|abbonament[oi])(?![a-z0-9])")


def _more_than_removing(t):
    """What else than removing, or what else than an item, folded words speak of: '' when nothing."""
    return next((w for w, rx in _RX if w != "remove" and w not in _IN_A_TITLE and rx.search(t)), "") or ("remove" if _NO_ITEM.search(t) else "")


def removes_item(name):
    """Is this the name of what takes a thing out of a cart, and of nothing else?"""
    t = fold(name)
    if _CART_NAME.fullmatch(t):
        return True
    m = _CART_LINE.fullmatch(t)
    return bool(m) and not any(rx.search(m[1]) for _, rx in _RX) and not _NO_ITEM.search(m[1])


def cart_page(title):
    """Does this title (or what --window says of it) name a shop's cart? One whole part of it must be the cart's own
    name ("Steam Shopping Cart - Google Chrome", "Shop | Your cart (2)"), never a word somewhere in it."""
    t = "".join(c for c in unicodedata.normalize("NFKD", str(title or "")) if not unicodedata.combining(c) and unicodedata.category(c) != "Cf").casefold().strip()
    if not t or len(t) > 300 or _NO_SHOP.search(t):
        return False
    return any(_CART_PAGE.fullmatch(p.strip()) for p in re.split(r"\s+[-\u2013\u2014\u00b7\u2022:]+\s+|\s*\|\s*|:\s+", t))


def in_cart(app, title):
    """For the tool, which knows the real window: a cart's page, in a browser or a shop's own program."""
    return re.sub(r"\.exe$", "", str(app or "").strip().lower()) in _SHOP_APPS and cart_page(title)


def still_cart(steps, i):
    """In a batch the title is read once, at its start: a step that may lead to another page ends what it said."""
    return all(st["verb"] in ("wait", "expect", "scroll") or (st["verb"] == "press" and "n" not in st and removes_item(st["arg"])) for st in steps[:i])


def pressing(name, kind=None, cart=False):
    """consequential(), knowing whether the page is a shopping cart."""
    what = consequential(name, kind)
    if what == "remove" and removes_item(name):
        return "" if cart else NO_CART
    return what


# The guard reads a command and sees "OK"; only the tool saw the dialog. So the tool leaves a note of the name it
# would not press and why, and for ten minutes the guard holds a press of that name as it holds "Delete". The note
# can only make the guard ask: it grants nothing, and no text of the window is in it but that name.
HINT_S = 600


def _hint_file():
    import notskynet_paths as P
    return P.data("screen-hold.json")


def hint(name, does, now=None):
    now = now if now is not None else time.time()
    try:
        got = [h for h in _hints(now) if h[0] != fold(name)][-7:] + [[fold(name), str(does)[:40], now]]
        with open(_hint_file(), "w", encoding="utf-8") as fh:
            json.dump(got, fh)
    except OSError:
        pass


def _hints(now=None):
    now = now if now is not None else time.time()
    try:
        with open(_hint_file(), encoding="utf-8") as fh:
            return [h for h in json.load(fh) if isinstance(h, list) and len(h) == 3 and 0 <= now - float(h[2]) <= HINT_S]
    except (OSError, ValueError, TypeError):
        return []


def hinted(name):
    n = fold(name)
    return next((h[1] for h in _hints() if n and h[0] == n), "")


# ---------------- the steps of a batch ----------------
_PATH = re.compile(r"(?:[A-Za-z]:\\|\\\\)\S*")


def newlines(text):
    """A typed text with its written \\n made new lines; but not inside a path: "C:\\data\\notes.txt" holds a
    backslash and an n, and was typed with an Enter in its middle (16 Dec 2026)."""
    out, at = [], 0
    for m in _PATH.finditer(text):
        out += [text[at:m.start()].replace("\\n", "\n"), m.group(0)]
        at = m.end()
    return "".join(out) + text[at:].replace("\\n", "\n")


VERBS = ("press", "type", "key", "wait", "expect", "focus", "click", "double", "right", "drag", "scroll", "put", "slide")
POINTS = {"click", "double", "right", "drag"}            # at a point of the last picture of the window (app/features/abilities/pc/look.py)
# What a picture is told by: a sign has no name of its own, only what the planner calls it; and "OK" in a window that
# tells nothing may be the OK of anything, so it is asked about.
SEEN = re.compile(r"(?<![a-z0-9])(?:(?P<delete>trash\w*|(?:recycle |rubbish |waste )?bin|garbage|rubbish|wastebasket|corbeille|poubelle|lixeira|papelera|cestino)|(?P<send>paper (?:air)?plane|airplane)|(?P<agree>^(?:the )?(?:ok(?:ay)?|yes|allow|accept|agree|i agree|approve|sim|oui|si|aceitar|accepter|aceptar|accetta)(?: button)?$))(?![a-z0-9])")


def seen(name):
    m = SEEN.search(fold(name))
    return (m.lastgroup if m.lastgroup != "agree" else "agree to something I cannot read") if m else ""
_ALIAS = {"esc": "escape", "return": "enter", "pgup": "pageup", "pgdn": "pagedown", "pgdown": "pagedown", "control": "ctrl"}
KEYS = ({"enter", "tab", "shift+tab", "escape", "up", "down", "left", "right", "home", "end", "pageup", "pagedown", "f2", "f5", "ctrl+tab", "ctrl+shift+tab", "ctrl+plus", "ctrl+minus"}
        | {f"ctrl+{c}" for c in "acvxzsftwl"} | {f"alt+{c}" for c in "abcdefghijklmnopqrstuvwxyz"})


def key_name(text):
    """A combination as it is known here ("Ctrl + S" -> "ctrl+s", "page down" -> "pagedown"), or '' when it is not
    one of the few a batch may press. Deliberately few: nothing with the Windows key, no alt+f4, no delete, no
    ctrl+enter, no function key but rename and reload."""
    parts = [_ALIAS.get(p, p) for p in re.sub(r"\s*\+\s*", "+", str(text or "").strip().lower()).replace("page ", "page").split("+")]
    k = "+".join(parts)
    return k if k in KEYS else ""


def parse_steps(text):
    """(steps, '') or ([], why). A step: {"verb", "arg"} and, for press, "n" when it is a number of the last list.
    Steps are parted by ';'. What a step is given may stand in quotes of either kind, and then holds anything, a ';'
    or the other quote too: it ends at the quote that is followed by the end of its step."""
    text, steps, pos = str(text or ""), [], 0
    while True:
        while pos < len(text) and (text[pos].isspace() or text[pos] == ";"):
            pos += 1
        if pos >= len(text):
            break
        m = re.compile(r"[A-Za-z]+").match(text, pos)
        verb = m.group(0).lower() if m else ""
        if verb not in VERBS:
            return [], f"step {len(steps) + 1} is not one of {', '.join(VERBS)}"
        pos = m.end()
        while pos < len(text) and text[pos] in " \t":
            pos += 1
        spot = {}
        if verb in ("press", "focus"):                       # press @2 'Save': the second of the things with that name
            p = re.compile(r"@([1-9])\s+(?=[\"'])").match(text, pos)
            if p:
                spot, pos = {"nth": int(p[1])}, p.end()
        if verb == "put":                                    # put 'the field' = 'the text' (in the background: no keyboard)
            p = re.compile(r"([\"'])(.{1,200}?)\1\s*=\s*(?=[\"'])").match(text, pos)
            if not p:
                return [], f"step {len(steps) + 1}: put needs a field, = and a text"
            spot, pos = {"into": p[2]}, p.end()
        if verb == "slide":                                  # slide 'Volume' = 70 (16 Dec 2026: a slider was set by one
            p = re.compile(r"([\"'])(.{1,200}?)\1\s*=\s*(-?\d{1,9}(?:\.\d{1,6})?)\s*(?:;|$)").match(text, pos)     # click on it, "about 70")
            if not p:
                return [], f"step {len(steps) + 1}: slide needs a slider's name, = and a number"
            steps.append({"verb": "slide", "arg": p[2], "to": float(p[3])})
            pos = p.end()
            if len(steps) > MAX_STEPS:
                return [], f"more than {MAX_STEPS} steps: do {MAX_STEPS}, read the list that comes back, then go on"
            continue
        if verb in POINTS:
            p = re.compile(r"(\d{1,4}),(\d{1,4})" + (r">(\d{1,4}),(\d{1,4})" if verb == "drag" else "") + r"\s+(?=[\"'])").match(text, pos)
            if not p:
                return [], f"step {len(steps) + 1}: {verb} needs a point of the picture and the name of what is there"
            spot = {"at": (int(p[1]), int(p[2])), **({"to": (int(p[3]), int(p[4]))} if verb == "drag" else {})}
            pos = p.end()
        quoted = pos < len(text) and text[pos] in "\"'"
        if quoted:
            end = re.compile(re.escape(text[pos]) + r"\s*(?:;|$)").search(text, pos + 1)
            if not end:
                return [], f"step {len(steps) + 1}: its quote is not closed"
            arg, pos = text[pos + 1:end.start()], end.end()
        else:
            end = text.find(";", pos)
            end = len(text) if end < 0 else end
            arg, pos = text[pos:end].strip(), end + 1
        st = {"verb": verb, "arg": arg}
        n = len(steps) + 1
        if "nth" in spot:
            st["nth"] = spot["nth"]
        if verb == "put":
            st.update(spot)
            if re.search(r"[\x00-\x1f\x7f]", arg):
                return [], f"step {n}: a text that is put in holds no line break"
        elif verb in POINTS:
            st.update(spot)
            if not arg.strip():
                return [], f"step {n}: {verb} needs the name of what is there"
        elif verb == "scroll":
            s = re.fullmatch(r"(?i)(up|down|left|right)(?:\s+(\d{1,2}))?(?:\s+(\d{1,4}),(\d{1,4}))?", arg)
            if not s:
                return [], f"step {n}: scroll needs up, down, left or right"
            st.update(arg=s[1].lower(), by=max(1, min(10, int(s[2] or 4))), at=(int(s[3]), int(s[4])) if s[3] else None)
        if verb == "press" and not quoted and re.fullmatch(r"#?\d+", arg):
            st["n"] = int(arg.lstrip("#"))
        elif verb in ("press", "expect", "focus") and not arg.strip():
            return [], f"step {n}: {verb} needs a name"
        elif verb == "type":
            st["arg"] = newlines(arg)
            if not st["arg"]:
                return [], f"step {n}: type needs a text"
            if re.search(r"[\x00-\x09\x0b-\x1f\x7f]", st["arg"]):
                # (a Tab inside a text moves to another field or button unseen, and the next character presses it)
                return [], f"step {n}: a typed text holds no Tab or other control character: use key tab as a step of its own"
        elif verb == "key":
            st["arg"] = key_name(arg)
            if not st["arg"]:
                return [], f"step {n}: key \"{arg[:20]}\" is not one a batch may press (enter, tab, shift+tab, escape, arrows, home, end, page up/down, f2, f5, ctrl+a/c/v/x/z/s/f/t/w/l, alt+letter)"
        elif verb == "wait":
            try:
                st["arg"] = float(arg)
            except ValueError:
                return [], f"step {n}: wait needs seconds"
            if not 0 < st["arg"] <= MAX_WAIT:
                return [], f"step {n}: wait takes up to {MAX_WAIT:g} seconds"
        steps.append(st)
        if len(steps) > MAX_STEPS:
            return [], f"more than {MAX_STEPS} steps: do {MAX_STEPS}, read the list that comes back, then go on"
    if not steps:
        return [], "no step"
    return steps, ""


ENTER = "type a text and press Enter"
# 16 Dec 2026: a text typed into the Run box and a press of "OK" ran a program with no yes: the button Enter would
# have pressed, pressed by its name. And a pasted text is a typed one.
AS_ENTER = re.compile(r"ok|okay|go|run|open|search|submit|enter|execute|start|apply|done|next|continue|reply|comment|executer|ouvrir|rechercher|valider|suivant|continuer|executar|abrir|pesquisar|procurar|seguinte|ejecutar|buscar|siguiente|esegui|apri|cerca|avanti|ausfuhren|offnen|suchen|weiter")


def risks(steps, cart=False):
    """What in these steps needs his yes, by what is written alone: [(index, 'press'|'enter', name, what)].
    cart: the window the batch is for is a shopping cart when it starts.
    Enter after typed text sends it in any chat, mail or payment form, and which window that is cannot be told for
    certain from a title: so text followed by Enter, in one batch, always asks (a new line inside the text is Enter)."""
    out, typed = [], False
    for i, st in enumerate(steps):
        if st["verb"] == "press" and "n" not in st:
            what = pressing(st["arg"], cart=cart and still_cart(steps, i)) or hinted(st["arg"])
            if what:
                out.append((i, "press", st["arg"], what))
        elif st["verb"] in POINTS:
            what = pressing(st["arg"], cart=cart and still_cart(steps, i)) or seen(st["arg"]) or hinted(st["arg"])
            if what:
                out.append((i, "press", st["arg"], what))
        elif st["verb"] == "type":
            if "\n" in st["arg"] or "\r" in st["arg"]:
                out.append((i, "enter", "", ENTER))
            typed = True
        elif st["verb"] == "put" or (st["verb"] == "key" and st["arg"] == "ctrl+v"):
            typed = True
        elif st["verb"] == "key" and st["arg"] == "enter" and typed:
            out.append((i, "enter", "", ENTER))
        if st["verb"] == "press" and "n" not in st and typed and AS_ENTER.fullmatch(fold(st["arg"])) and not any(o[0] == i for o in out):
            out.append((i, "press", st["arg"], ENTER))
    return out


# ---------------- the guard's side: a command line ----------------
TOOL = re.compile(r"(?i)\belements(?:\.py)?\b[\"']?")
_OPTS = {"--app": 1, "--window": 1, "--kind": 1, "--max": 1, "--budget": 1, "--wait": 1, "--look": 0, "--back": 0, "--values": 0, "--dry": 0, "--name": 0}


def _tokens(cmd, pos):
    """The words that follow in this one command, quotes opened the way bash and PowerShell open them, and whether
    that could be done for certain (False: a variable, a sub-command, an escape that the two shells read differently)."""
    out, cur, have, sure, n = [], [], False, True, len(cmd)
    while pos < n:
        c = cmd[pos]
        if c in "\r\n;|&":
            break
        if c in " \t":
            if have:
                out.append("".join(cur)); cur, have = [], False
            pos += 1
            continue
        if c == "#" and not have:
            break                                             # (a comment: the marker of a confirmed command is one)
        have = True
        if c == "'":
            pos += 1
            while True:
                end = cmd.find("'", pos)
                if end < 0:
                    return out, False
                cur.append(cmd[pos:end])
                if cmd[end + 1:end + 2] == "'":               # PowerShell's '' inside '...'
                    cur.append("'"); pos = end + 2; sure = False
                    continue
                pos = end + 1
                break
        elif c == '"':
            pos += 1
            while True:
                if pos >= n:
                    return out, False
                d = cmd[pos]
                if d == '"':
                    pos += 1
                    break
                if d in "\\`" and pos + 1 < n and cmd[pos + 1] in "\"\\`$":
                    cur.append(cmd[pos + 1]); pos += 2; sure = sure and cmd[pos - 1] == '"'
                    continue
                if d in "$`":
                    sure = False
                cur.append(d); pos += 1
        else:
            if c in "$`\\(){}<>":
                sure = False
            cur.append(c); pos += 1
    if have:
        out.append("".join(cur))
    return out, sure


def _say(found):
    names = [f"\"{n[:40]}\"" for _, kind, n, _ in found if kind == "press"]
    if names:
        return ("press " + " and ".join(dict.fromkeys(names)) + " in a window on their screen (it would " + found[[k for _, k, _, _ in found].index("press")][3] + ")"
                + (", and press Enter after a typed text" if any(k == "enter" for _, k, _, _ in found) else ""))
    return "type into a window on their screen and press Enter, which sends it in a chat, a mail or a form"


def command_reason(cmd):
    """'' or what this command would do on their screen that needs his yes: a press, by its name, of something that
    sends, pays, deletes ..., alone or among the steps of `do`; or text typed and Enter after it in one batch.
    A press by a number tells nothing here: the tool, which knows what the number stands for, refuses that one and
    asks for it by name. When the command cannot be read for certain (a variable, code handed to Python), the words
    anywhere in it decide: asked once too often, never once too few."""
    found, _, unsure = _scan(cmd)
    if found:
        return _say(found)
    if unsure:
        plain = _plain(cmd)
        what = consequential(plain)
        if what:
            return f"press something in a window on their screen that would {what}"
        if re.search(r"(?i)\btype\b", plain) and re.search(r"(?i)\benter\b|\\n", plain):
            return _say([(0, "enter", "", ENTER)])
    return ""


def _plain(cmd):
    """The command without what is a path in it (a folder may be called anything)."""
    return " ".join(t for t in re.split(r"\s+", str(cmd or "")) if not re.search(r"[\\/]|\.py\b", t))


def _scan(cmd):
    """(what needs his yes, the names of everything pressed by name, could it not be read for certain) of every use
    of elements.py in a command line."""
    cmd = str(cmd or "")
    found, names, unsure = [], [], False
    for m in TOOL.finditer(cmd):
        toks, sure = _tokens(cmd, m.end())
        if not toks:
            unsure = unsure or bool(re.match(r"\s*[;|&\r\n]", cmd[m.end():]) and re.search(r"(?i)\b(?:press|do)\b", cmd))
            continue
        verb, rest, opts, i = toks[0].lower(), [], {}, 1
        while i < len(toks):
            if toks[i] in _OPTS:
                opts[toks[i]] = toks[i + 1] if _OPTS[toks[i]] and i + 1 < len(toks) else True
                i += _OPTS[toks[i]]
            else:
                rest.append(toks[i])
            i += 1
        target, cart = " ".join(rest).strip(), cart_page(opts.get("--window"))
        if not sure or verb not in ("press", "do", "list", "set", "front", "look", "show"):
            unsure = True
            continue
        if verb in ("list", "set", "front", "look", "show"):
            continue
        if verb == "press":
            if target.isdigit() and "--name" not in opts:
                continue
            names.append(target)
            kinds = {k.strip().lower().rstrip("s") for k in str(opts.get("--kind") or "").split(",") if k.strip()}
            if kinds and kinds <= HARMLESS:
                continue                                      # (the tool then looks among fields, boxes and tabs only)
            what = pressing(target, cart=cart) or hinted(target)
            if what:
                found.append((0, "press", target, what))
        else:
            steps, err = parse_steps(target)
            if err:
                unsure = True
            else:
                names += [st["arg"] for st in steps if st["verb"] in POINTS or (st["verb"] == "press" and "n" not in st)]
                found += risks(steps, cart)
    return found, names, unsure and bool(re.search(r"(?i)\b(?:press|do)\b", cmd))


# ---------------- what a command types is not written down ----------------
_TYPES = re.compile(r"(?i)\b(?:typetext(?:\.py)?[\"']?\s+(?:type|replace)|screen(?:\.py)?[\"']?\s+type)\s+")
_ARGS = re.compile(r"""(?:(?:\"(?:\\.|[^\"\\])*\"|'[^']*'|[^\s;&|\"'#])+[ \t]*)+""")
_STEP = re.compile(r"""(?i)(?P<head>(?:^|[\s;"'])(?:type|put\s+(?:\\?["'])[^"']{1,200}(?:\\?["'])\s*=)\s+)(?P<q>\\?["'])(?P<text>.*?)(?P=q)(?=\s*(?:;|\\?["']|$|\s--|\s#))""", re.S)


def _hidden(text):
    """What stands in the record for a typed text: how long it was and a mark that tells it from another one, so a
    yes given for one text is none for the next. A line break in it is kept as a sign: it is an Enter."""
    import hashlib
    return f"[{len(text)} typed, {hashlib.sha256(text.encode('utf-8', 'replace')).hexdigest()[:8]}]" + ("\\n" if "\n" in text or "\\n" in text else "")


def redact(cmd):
    """The command as it may be written down. 15 Dec 2026: the action log holds the first 300 characters of every
    command, and with them whatever he typed into a window for them. Nothing else of the command is changed."""
    cmd = str(cmd or "")
    tail = re.search(r"\s*#\s?assistant-confirmed\s*$", cmd)
    end = cmd[tail.start():] if tail else ""
    body = cmd[:tail.start()] if tail else cmd
    m = _TYPES.search(body)
    if m:
        # (what this one command is given, and no further: what stands after it on the line is another command, and is kept)
        a = _ARGS.match(body, m.end())
        stop = a.end() if a else len(body)
        return body[:m.end()] + _hidden(body[m.end():stop]) + redact(body[stop:]) + end
    if TOOL.search(body):
        body = _STEP.sub(lambda k: k["head"] + k["q"] + _hidden(k["text"]) + k["q"], body)
    return body + end


# ---------------- the tool's side: is his yes on record for the command now running? ----------------
def _norm(c):
    return re.sub(r"\s+", " ", c.replace("# assistant-confirmed", "").replace("#assistant-confirmed", "")).strip()


def _log_lines(path):
    """(time, kind, text) of the last lines of actions.log, oldest first (the guard writes repr(text[:300]))."""
    import ast
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()[-400:]
    except OSError:
        return out
    for line in lines:
        m = re.match(r"(\S+ \S+)  (\S+)  (.*)$", line)
        if not m:
            continue
        try:
            text = ast.literal_eval(m.group(3))
            t = dt.datetime.strptime(m.group(1), "%Y-%m-%d %H:%M:%S").timestamp()
        except Exception:
            continue
        if isinstance(text, str):
            out.append((t, m.group(2), text))
    return out


def _used_file():
    import notskynet_paths as P
    return P.data("screen-yes.json")


class Grant:
    """His yes for the command now running: the command as the guard confirmed it, and nothing else."""

    def __init__(self, text):
        self.text = text
        found, names, self.unsure = _scan(text)
        self.names = {fold(n) for n in names}
        self.enter = any(kind == "enter" for _, kind, _, _ in found)
        self.words = fold(_plain(text))

    def covers(self, name):
        """This press was in the command they said yes to, by its own whole name. (A word of a text that the same
        command types is not a press: "type 'delete'" covers no Delete.) Only where the command could not be read
        for certain, and the guard asked for the words it found anywhere in it, do those words count."""
        n = fold(name)
        if not n:
            return False
        return n in self.names or (self.unsure and re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", self.words) is not None)

    def covers_enter(self):
        return self.enter or (self.unsure and (re.search(r"(?<![a-z0-9])enter(?![a-z0-9])", self.words) is not None or "\\n" in self.text))

    def use(self, now=None):
        """It is being acted on: the same yes does not press a second time."""
        try:
            f = _used_file()
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(f, "w", encoding="utf-8") as fh:
                json.dump({"used": now if now is not None else time.time()}, fh)
        except OSError:
            pass


def grant(now=None, log=None, raw_dir=None):
    """The yes that stands for the elements.py command now running, or None. All of it must be on record: the guard
    confirmed a command of elements.py by voice within the last two minutes (a line "Bash*" of actions.log), that
    very command was held before (BLOCKED), and his recorded words since the hold, and since the last press a yes
    was used for, are a clear yes (engine/guard/consent.py: spoken, signed by the app, never a tap or a posted line). In a
    run nobody attends there is none."""
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        return None
    import consent
    import notskynet_paths as P
    now = now if now is not None else time.time()
    lines = _log_lines(log or P.data("actions.log"))
    ok = [(t, text) for t, kind, text in lines if kind.endswith("*") and -5 <= now - t <= FRESH and TOOL.search(text)]
    if not ok:
        return None
    text = ok[-1][1]
    want, held = _norm("BLOCKED: " + text)[:290], None
    for t, kind, x in lines:
        if kind.endswith("?") and x.startswith("BLOCKED: ") and _norm(x)[:290] == want and 0 <= now - t <= WINDOW:
            held = t
            break                                             # (the first hold, as the guard counts: guard.py, blocked_at)
    if held is None:
        return None
    used = 0.0
    try:
        with open(_used_file(), encoding="utf-8") as fh:
            used = float((json.load(fh) or {}).get("used") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    if not consent.answered_yes_since(max(held, used), raw_dir, now=now, mine=lambda key: _norm("BLOCKED: " + key)[:290] == want)[0]:
        return None
    return Grant(text)
