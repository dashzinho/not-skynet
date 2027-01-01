"""What on their screen is never pressed without their spoken yes, in one place: read by the guard before the command
runs (app/core/engine/guard/guard.py) and by the tool itself as it is about to press (app/features/abilities/pc/elements.py), so neither is the
only gate.

15 Dec 2026: pressing by name made him fast (elements.py press "Send" is one line, and `do` runs six steps without a
look in between), and nothing judged WHAT was pressed: a button that sends, pays or deletes went as easily as one that
opens a menu. Now a press whose target is named like something that cannot be taken back waits for the same yes a
risky command waits for:

  the guard    holds the command and lets it through once the question the app put to him got his yes
               (engine/guard/consent.py). It is the path every risky command takes. A tap or a posted answer is no yes.
  the tool     knows more than the guard (the real name and kind of what a number or a beginning of a name stands
               for), and presses such a thing only when that same yes stands: the guard passed this very command on it a
               moment ago, and it was not used for a press yet. One yes, one press.

    consequential(name, kind)      the word that makes it so ("send", "delete" ...), or ''
    parse_steps(text)              the steps of `elements.py do`, checked against its small vocabulary
    place(app, title, hwnd)        what the window is: a game, a page that pays, one that talks, or nothing special
    pressing(name, kind, spot)     the same as consequential, knowing that place
    risks(steps, spot)             what in a batch needs his yes, by name alone (before anything is looked at)
    command_reason(cmd)            for the guard: what this command line would press that needs his yes, or ''
    grant()                        for the tool: the yes that stands for the command now running, or None

Only what the person wants to be asked about: paying, buying and selling, installing, sending or publishing as them,
deleting or losing their work for good, running what nobody knows. Confirm, Submit, Remove, Accept, Restart and the like ask
nothing by themselves: what they do is told by the page (a page that pays) or by the dialog they stand in.

Words are matched as words with their endings ("Deleting", "Sends", "Supprimer"), in the five languages of
voice/phrases.json (en, fr, pt, es, it), never inside another word ("Sender name", "Design", "Cancel"). Only what is
pressed counts: a button, a link, a menu item, a row. A text field or a checkbox named "Send to" is not a press of
Send. Standard library only: the guard's hook runs without the app's environment."""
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

# (what it does, the words). Each alternative is a whole word, or whole words, of a name with its accents taken off.
WORDS = [
    ("send", r"send(?:s|ing)?|sent|resend(?:s|ing)?|envo[iy]\w*|envi(?:ar|a|e|ou|ado|ando)|invi(?:are|a|o|ato|ando)|spedi(?:re|sci|to)"),
    ("post", r"post(?:s|ed|ing)?|poster|postez|postar"),
    ("publish", r"publish(?:es|ed|ing)?|publi(?:er|e|ez|es)|public(?:ar|a|ado|ando)|publique|pubblic\w*"),
    ("delete", r"delet(?:e|es|ed|ing|ion)|supprim\w*|suppression|elimin\w*|apag\w*|exclu(?:ir|i|a)|borr(?:ar|a|e|ando)|suprim\w*|cancell(?:a|are|i|ato|ata)"),
    ("erase", r"eras(?:e|es|ed|ing)|effac\w*"),
    ("pay", r"(?:submit|confirm|make|complete|authori[sz]e) (?:the |your )?payment|pay(?:s|ing)?|paid|payer|payez|paye|paie|paiement|pag(?:ar|are|ue|a|o|hi|ando|amento|amentos)"),
    ("buy", r"buy(?:s|ing)?|bought|achet(?:er|ez|e)|achat|compr(?:ar|are|a|e|i|o|ando)|acquist\w*"),
    ("purchase", r"purchas(?:e|es|ed|ing)"),
    ("order", r"(?:place|submit|send|confirm|complete|finish) (?:(?:your|my|the|this) )?orders?|order(?:ing)?(?: now)?$|command(?:er|ez)|encomend\w*|pedidos?|pedir|ordin(?:a|are|i|e)"),
    ("install or uninstall", r"(?:re|un|des|dis|de)?instal\w*"),
    ("empty", r"(?:empt(?:y|ies|ied|ying)|vider|videz|esvazi\w*|vaci(?:ar|a|e|ando)|svuot\w*).{0,16}(?:bin|trash|corbeille|recicla\w*|lixeira|papelera|cestino)"),
    ("discard", r"discard(?:s|ed|ing)?|abandonn(?:er|ez|e)|descart\w*|scart(?:a|are|i)"),
    ("overwrite", r"overwrit(?:e|es|ing|ten)|overwrote|ecras\w*|sobrescrev\w*|sobrepor|sobre?escrib\w*|sovrascriv\w*"),
    # 16 Dec 2026 (a review of the merged pilot): names that move money, bind him or throw away, and that no word above
    # caught; and German, which BACKS_OUT already answered in. Not here on purpose: Reply, Forward, Share, Upload,
    # Comment (each opens something; what sends it is asked about), Exit and Quit (closing is another rule's).
    ("transfer", r"transfer(?:s|red|ring)?|withdraw(?:s|al|ing)?|virement|virer|transferir|transferencia|trasferi\w*|bonifico|uberweis\w*"),
    ("donate", r"donat(?:e|es|ed|ing|ion)"),
    ("sell", r"sell(?:s|ing)?(?! on )|(?:list|put up|offer) (?:it |this )?for sale|vend(?:re|ez|er|a|i|ere)|verkauf\w*"),
    ("run something unknown", r"(?:run|install|open|keep) anyway"),
    ("delete", r"reset (?:this|my|the) (?:pc|computer|phone|device)|factory reset|remove everything"),
    ("book or bid", r"book now|reserve now|reserver|reservar|prenota\w*|buchen|(?:place )?bids?|bidding"),
    ("commit or merge", r"commit changes|merge pull request|squash and merge|rebase and merge|force push|tweet|retweet"),
    ("delete", r"losch\w*|vernicht\w*"),
    ("send", r"senden|absenden|abschicken|gesendet"),
    ("buy", r"kaufen|bezahlen|bestellen|zahlungspflichtig\w*"),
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


# 30 Dec 2026: picking a day in a game's calendar waited for a spoken yes, because its button is called "Confirm". In a
# game these words move pieces, not money or papers. Everything else asks there as anywhere: what pays, buys, orders,
# sends, deletes, writes over (and typed text with Enter, which is a chat).
GAME = "game"
NO_GAME = "NOTSKYNET_NO_GAME"         # set by the tests: a game open on the PC they run on is none of theirs. It only makes him ask more
_PLAYED = {"sell", "transfer", "book or bid", "discard"}
# A page that pays: there "Confirm" pays. A window that talks (or runs what is typed): there Enter sends it.
PAY, TALK = "pay page", "talk"
COMMIT = re.compile(r"(?:confirm|submit|accept|agree|continue|complete|finish|sign|approve|authori[sz]e|subscribe|start (?:free )?trial|confirmer|confirmar|conferma|bestatigen|valider)(?: .{0,30})?")
_PAY_PAGE = re.compile(r"(?<![a-z0-9])(?:check ?out|payment|pay(?:pal)?|billing|place your order|review (?:your )?order|paiement|pagamento|pago|kasse|zahlung)(?![a-z0-9])")
_TALK = re.compile(r"(?<![a-z0-9])(?:whatsapp|telegram|signal|messenger|discord|slack|teams|skype|outlook|thunderbird|gmail|\w*mail|new message|compose|facebook|instagram|linkedin|reddit|twitter|messages?|chat|dm|terminal|powershell|cmd|command prompt|bash|windowsterminal)(?![a-z0-9])|^run(?: explorer)?$")
_GAMES_IN = re.compile(r"/(?:steamapps/common|epic games(?!/launcher/)|gog games|gog galaxy/games|xboxgames|riot games(?!/riot client/)|ubisoft game launcher/games|ea games)/")


def game_path(path):
    """A program that lives where a shop puts its games. The shops' own programs live elsewhere: buying is not playing."""
    return bool(_GAMES_IN.search(str(path or "").replace("\\", "/").lower()))


def _path_of(hwnd):
    import ctypes
    from ctypes import wintypes
    k, pid = ctypes.WinDLL("kernel32"), wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    k.OpenProcess.restype = wintypes.HANDLE
    h = k.OpenProcess(0x1000, False, pid.value)
    if not h:
        return ""
    try:
        buf, n = ctypes.create_unicode_buffer(1024), wintypes.DWORD(1024)
        return buf.value if k.QueryFullProcessImageNameW(wintypes.HANDLE(h), 0, buf, ctypes.byref(n)) else ""
    finally:
        k.CloseHandle(wintypes.HANDLE(h))


def _windows():
    """(the window in front, [(window, title)] of all that show)"""
    import ctypes
    from ctypes import wintypes
    u, out = ctypes.windll.user32, []
    u.GetForegroundWindow.restype = wintypes.HWND

    def each(h, _):
        if u.IsWindowVisible(wintypes.HWND(h)):
            buf = ctypes.create_unicode_buffer(300)
            u.GetWindowTextW(wintypes.HWND(h), buf, 300)
            if buf.value:
                out.append((int(h), buf.value))
        return True
    u.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(each), 0)
    return int(u.GetForegroundWindow() or 0), out


def is_game(hwnd):
    """For the tool, which has the very window it will press in."""
    try:
        return os.name == "nt" and not os.environ.get(NO_GAME) and bool(hwnd) and game_path(_path_of(hwnd))
    except Exception:
        return False


def named(part, app=""):
    """For the guard, which has what --window or --app says of it, or nothing (then it is the window in front): what
    that window is. A game only when each window that fits is one. The tool looks again at the one it takes."""
    said, app = ("" if x in (None, True) else str(x).strip().lower() for x in (part, app))
    told = where(said, app)
    said = said or app
    if os.name != "nt" or os.environ.get(NO_GAME):
        return told
    try:
        front, all_ = _windows()
        apps = {h: os.path.basename(_path_of(h)) for h, _ in all_}
        fit = [(h, t) for h, t in all_ if (h == front if said in ("", "front") else said in t.lower() or said.removesuffix(".exe") == os.path.splitext(apps[h])[0].lower())]
        fit = [w for w in fit if w[0] == front] or fit
        if fit and all(game_path(_path_of(h)) for h, _ in fit):
            return GAME
        return told or next(filter(None, (where(t, apps[h]) for h, t in fit)), False)
    except Exception:
        return told


def consequential(name, kind=None, game=False):
    """'' or what pressing a thing with this name does that cannot be taken back. kind: elements.py's kind when it
    is known (then only what is pressed counts); None when only the name is (the guard): the name decides."""
    if kind is not None and kind not in PRESSABLE:
        return ""
    t = fold(name)
    if not t:
        return ""
    for t in (t, fold(_CAMEL.sub(" ", str(name)))):      # ("SendMessage" and "DeleteAll" are two words written as one)
        for what, rx in _RX:
            if rx.search(t) and not (game and what in _PLAYED):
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
_FOR_GOOD = re.compile(r"(?<![a-z0-9])(?:permanent\w*|irreversibl\w*|for good|forever|(?:can ?not|can ?t) be undone|will be lost|definitiv\w*)(?![a-z0-9])")
_PRICE = re.compile(r"(?i)(?:\b(?:CHF|EUR|USD|GBP|BRL)|[\u20ac$\u00a3])\s?\d|\d\s?(?:\u20ac|\$|\u00a3|(?:CHF|EUR|USD|GBP|BRL)\b)")


def around(name, kind, tip="", dialog="", spot=False):
    """'' or what a press does that cannot be taken back, told by its tooltip or by the dialog it stands in."""
    if kind not in PRESSABLE:
        return ""
    game = spot == GAME
    what = consequential(tip, kind, game)
    if what or not dialog:
        return what
    t = fold(dialog)
    if _ASKS_TO_KEEP.search(t) and _THROWS_AWAY.fullmatch(fold(name)):
        return "discard"
    if BACKS_OUT.fullmatch(fold(name)):
        return ""
    if not game and _PRICE.search(str(dialog)) and COMMIT.fullmatch(fold(name)):
        return "pay"
    if re.search(r"recycle bin|to (?:the )?(?:trash|bin)", t) and not re.search(r"permanent|for good|empty", t):
        return ""                                                       # (it can be fetched back)
    return next((w for w, rx in _RX if not (game and w in _PLAYED) and rx.search(t)), "") or ("overwrite" if _WRITES_OVER.search(t) else "delete" if not game and _FOR_GOOD.search(t) else "")


def place(app, title, hwnd=0):
    """For the tool: what the window is, as pressing() wants it."""
    return GAME if is_game(hwnd) else where(title, app)


def where(title, app=""):
    """...by its title and its program alone"""
    t = fold(title) + " " + fold(re.sub(r"\.exe$", "", str(app or "")))
    return PAY if _PAY_PAGE.search(t) else TALK if _TALK.search(t) else False


def pressing(name, kind=None, spot=False):
    """consequential(), knowing the place (place)."""
    if spot == PAY and (kind is None or kind in PRESSABLE) and COMMIT.fullmatch(fold(name)):
        return "pay"
    return consequential(name, kind, spot == GAME)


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
# What a picture is told by: a sign has no name of its own, only what the planner calls it.
SEEN = re.compile(r"(?<![a-z0-9])(?:(?P<delete>trash\w*|garbage|wastebasket|corbeille|poubelle|lixeira|papelera|cestino)|(?P<send>paper (?:air)?plane|airplane))(?![a-z0-9])")


def seen(name):
    m = SEEN.search(fold(name))
    return m.lastgroup if m else ""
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


def joined(words):
    """The steps of `do` as one text. Given each in quotes of its own (do "click 1,2 'A'" "press 'B'") they were run
    together, and all but the first became part of the first one's name (30 Dec 2026)."""
    words = [str(w) for w in words]
    apart = len(words) > 1 and all(re.match(r"\s*(?:" + "|".join(VERBS) + r")\s", w, re.I) for w in words)
    return ("; " if apart else " ").join(w.strip().rstrip(";") if apart else w for w in words).strip()


def risks(steps, spot=False):
    """What in these steps needs his yes, by what is written alone: [(index, 'press'|'enter', name, what)].
    Enter after a typed text sends it in a chat, a mail or a payment form, and runs it in a terminal: there it asks, and
    nowhere else (a new line inside the text is Enter)."""
    sends = spot in (TALK, PAY)
    out, typed = [], False
    for i, st in enumerate(steps):
        if st["verb"] == "press" and "n" not in st:
            what = pressing(st["arg"], spot=spot) or hinted(st["arg"])
            if what:
                out.append((i, "press", st["arg"], what))
        elif st["verb"] in POINTS:
            what = pressing(st["arg"], spot=spot) or seen(st["arg"]) or hinted(st["arg"])
            if what:
                out.append((i, "press", st["arg"], what))
        elif st["verb"] == "type":
            if sends and ("\n" in st["arg"] or "\r" in st["arg"]):
                out.append((i, "enter", "", ENTER))
            typed = True
        elif st["verb"] == "put" or (st["verb"] == "key" and st["arg"] == "ctrl+v"):
            typed = True
        elif st["verb"] == "key" and st["arg"] == "enter" and typed and sends:
            out.append((i, "enter", "", ENTER))
        if st["verb"] == "press" and "n" not in st and typed and sends and AS_ENTER.fullmatch(fold(st["arg"])) and not any(o[0] == i for o in out):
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
    cmd = _run(cmd)
    found, _, unsure = _scan(cmd)
    if found:
        return _say(found)
    if unsure:
        plain = _plain(cmd)
        what = consequential(plain)
        if what:
            return f"press something in a window on their screen that would {what}"
        if re.search(r"(?i)\btype\b", plain) and re.search(r"(?i)\benter\b|\\n", plain) and (_TALK.search(fold(plain)) or named("") in (TALK, PAY)):
            return _say([(0, "enter", "", ENTER)])
    return ""


def presses(cmd):
    """(what in this command needs his yes, the window it names), for the question (engine/guard/act.py)"""
    m = re.search(r"--window[\"']?\s+(?:\"([^\"]*)\"|'([^']*)'|(\S+))", str(cmd or ""))
    return _scan(_run(cmd))[0], next(filter(None, m.groups()), "") if m else ""


_INTO = re.compile(r"""^\s*(?:cat|tee)\s+(?:>{1,2}\s*)?(?P<file>"[^"$`]+"|'[^']+'|[^\s"'<>|&;$`]+)\s*$""")


def _run(cmd):
    """The command without the text it only writes into a file ("cat > notes.py <<'E' ... E"): an edit of a program that
    names this tool presses nothing. One whose file is named again beside it, to be run, is read whole."""
    import guard_io
    lines, found = guard_io.heredocs(str(cmd or ""))
    gone = []
    for first, last, _tag, col in found:
        m = _INTO.match(re.split(r"&&|[;|&]", lines[first][:col])[-1])
        if not m or re.search(r"[|&]\s*\w", lines[first][col:]):
            continue
        if not re.match(r"<<-?\s*[\"'\\]", lines[first][col:]) and re.search(r"\$\(|`", "\n".join(lines[first + 1:last])):
            continue                                          # (without quotes round its tag, the shell runs what stands in $( ))
        name = re.split(r"[\\/]", m["file"].strip("\"'"))[-1]
        beside = "\n".join(l for i, l in enumerate(lines) if not first < i <= last)
        if name and len(re.findall(r"(?<![\w.-])" + re.escape(name) + r"(?![\w-])", beside)) == 1 and not re.search(r"(?<![\w.])[\w./-]*\*|(?<!\S)(?:\.|source|eval|xargs)(?!\S)", beside):
            gone += range(first + 1, last + 1)
    return "\n".join(l for i, l in enumerate(lines) if i not in gone)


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
        target = joined(rest) if verb == "do" else " ".join(rest).strip()
        if not sure or verb not in ("press", "do", "list", "set", "front", "look", "show"):
            unsure = True
            continue
        if verb in ("list", "set", "front", "look", "show"):
            continue
        spot = named(opts.get("--window"), opts.get("--app"))
        if verb == "press":
            if target.isdigit() and "--name" not in opts:
                continue
            names.append(target)
            kinds = {k.strip().lower().rstrip("s") for k in str(opts.get("--kind") or "").split(",") if k.strip()}
            if kinds and kinds <= HARMLESS:
                continue                                      # (the tool then looks among fields, boxes and tabs only)
            what = pressing(target, spot=spot) or hinted(target)
            if what:
                found.append((0, "press", target, what))
        else:
            steps, err = parse_steps(target)
            if err:
                unsure = True
            else:
                names += [st["arg"] for st in steps if st["verb"] in POINTS or (st["verb"] == "press" and "n" not in st)]
                found += risks(steps, spot)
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
class Grant:
    """His yes for the command now running: the command as the guard let it through, and nothing else."""

    def __init__(self, text, q=None):
        self.text, self.q, self.used = text, q or {}, False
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

    def dearer(self, texts):
        """'' or why this payment is beyond what a whole job was agreed for: the page's own total, read off the window,
        against the price that was in the question. No total to be seen, no payment on it."""
        import act
        paid = [a for i, a in enumerate(self.q.get("acts") or []) if i in (self.q.get("takes") or []) and a.get("kind") == "pay" and a.get("job")]
        if not paid:
            return ""
        most, cur = act.price(paid[0]["target"])
        texts = [str(x) for x in texts]
        near = [" ".join(texts[i:i + 3]) for i, x in enumerate(texts) if re.search(r"(?i)\b(?:total|to pay|amount due|a pagar|a payer|zu zahlen|totale|gesamt(?:summe|betrag)?|summe|montant)\b", x)]
        got = [p for x in near for p in act.prices(x)]
        if not got:
            return "the page shows no total that could be compared with the price they agreed to"
        if any(c != cur for _, c in got) or max(n for n, _ in got) > most + 0.005:
            return f"it costs more than what they agreed to ({most:g} {cur.upper()})"
        return ""

    def use(self, now=None):
        """It is being acted on: the same yes does not press a second time."""
        import consent
        now = now if now is not None else time.time()
        consent._keep([dict(x, go=0, pressed=now) if x["at"] == self.q.get("at") else x for x in consent._questions()])


def grant(now=None, look=None):
    """The yes that stands for the elements.py command now running, or None: the guard let a command of elements.py through
    on it within the last two minutes (consent.spend notes when, and which command), it has not pressed anything yet, and
    it still stands: signed, to that question, not taken back. In a run nobody attends there is none.
    look() -> the texts of the window: a payment that is part of a job is made only for the price they agreed to."""
    if os.environ.get("NOTSKYNET_UNATTENDED") == "1":
        return None
    import consent
    now = now if now is not None else time.time()
    going = [q for q in consent._questions() if q.get("go") and -5 <= now - q["go"] <= FRESH and TOOL.search(str(q.get("step") or ""))]
    if not going:
        return None
    q = max(going, key=lambda q: q["go"])
    if not any(a["at"] == q["at"] and v in ("yes", "but") for a, v, _, _ in consent._answers(now=now)):
        return None
    g = Grant(q["step"], q)
    return None if g.dearer(look() if look else []) else g
