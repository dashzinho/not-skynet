"""Is there anything personal in this? The one check everything passes before it leaves his PC or goes into the
product: a learnt app's command line that is shared, a proposal for the product.

  from scrub import findings
  findings(text)            -> ["his name (line 12)", "a path in his home folder (line 40)", ...]   ([] = clean)
  findings_in(paths)        -> {path: [...]} for the files that are not clean (their names are checked too)

  scrub.py FILE [FILE ...]  prints one line of JSON: {"ok": true} or {"ok": false, "found": {file: [...]}}

It looks for: his home folder and user name, the instance folder, his name, city and work (config/profile.json), the
names of the people in his profile note, e-mail addresses, phone numbers, card and account numbers, and keys or
passwords. Names are found in any case, with or without their accents, inside identifiers (robin_chat, RobinChat)
and in text stored as \\u escapes or in another encoding. It only reports; what to do about a finding is the
caller's rule (a shared file is refused).

A name that is also an ordinary word (Mark, Page, Reading) is found wherever that word is written: list such words
under "not_personal" in config/personal.json to leave them out."""
import json, os, re, sys, unicodedata
import notskynet_paths as P  # noqa: E402  (app/core: found through notskynet.pth or PYTHONPATH)

EMAIL = re.compile(r"(?<![\w\\])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,10}\b(?!\()")
# written the way people write a phone number: an international prefix, or digits in groups
PHONE = re.compile(r"(?<![\w.,:/-])(?:(?:\+|00)\d{1,3}[ .-]?\(?\d{1,4}\)?(?:[ .-]?\d{2,4}){2,4}|0\d{1,4}[ -]\d{2,4}[ -]\d{2,4}(?:[ -]\d{2,4}){0,2}|\(\d{3}\) ?\d{3}-\d{4}|\d{3}[ -]\d{3}[ -]\d{4}|\d{3} \d{2} \d{3})(?![\w.,:/-])")
CARD = re.compile(r"(?<![\w.-])(?:\d{13,19}|(?:\d{4}[ -]){3}\d{4}|[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?|\d{3}-\d{2}-\d{4})(?![\w.-])")
SECRET = re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{20,}|\b(?:ghp|gho|ghs)_[A-Za-z0-9]{30,}|\bgithub_pat_\w{20,}|\bAIza[\w-]{20,}|\bxox[abp]-[A-Za-z0-9-]{20,}|\bAKIA[A-Z0-9]{16}\b"
                    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|Authorization:\s*Bearer\s+[\w.~+/-]{16,}"
                    r"|[\"']?[\w-]*(?:api[_-]?key|secret|token|password|passwd)[\"']?\s*[=:]\s*[\"'][^\"'\s{}$<>]{6,}[\"']", re.I)
# (a made-up user in an example is not a person: C:\Users\you\...)
NOBODY = r"(?!(?:Public|Default|All Users|you|me|name|user|username|someone|example|x)\b)"
USERS = re.compile(r"(?:[A-Za-z]:[\\/]+Users|/c/Users|/Users|/home)[\\/]+" + NOBODY + r"[\w.-]+", re.I)
# example addresses and numbers every tutorial uses are not his
HARMLESS = re.compile(r"@example\.(?:com|org|net)|@[\w.-]+\.example\.(?:com|org|net)|@users\.noreply|noreply@|127\.0\.0\.1|0\.0\.0\.0", re.I)
SEVERAL = {"family", "friends", "colleagues", "neighbours", "people"}      # (a page of a brain of its own that lists people, one a line)
RELATIONS = set("""people mum mom mother dad father brother sister wife husband partner girlfriend boyfriend friend friends son daughter uncle aunt cousin
grandmother grandfather grandma grandpa boss colleague flatmate neighbour neighbor doctor the and his her their lives works born birthday since with from nearby assistant claude dr mr mrs ms prof""".split())


def fold(s):
    """Lower case, accents removed: how a name is compared ("Tromsø" is found as "tromso")."""
    s = unicodedata.normalize("NFKD", str(s)).replace("ø", "o").replace("Ø", "O").replace("ß", "ss").replace("æ", "ae").replace("đ", "d").replace("ł", "l")
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _term(word):
    """A name as a pattern over folded text: inside identifiers too (robin_chat, robinchat); a short one only as a whole word."""
    w = re.escape(fold(word))
    return re.compile(r"(?<![a-z])" + w + (r"" if len(word) >= 5 else r"(?![a-z])"))


def _path_rx(path):
    return re.compile(r"[\\/]+".join(re.escape(part) for part in re.split(r"[\\/]+", path.rstrip("\\/")) if part), re.I)


def personal_terms():
    """[(label, regex, folded)] for what is his: taken from the instance, never written here. `folded` patterns are
    matched against the folded line, the others against the line as written."""
    terms = []
    home = os.path.expanduser("~")
    user = os.path.basename(home.rstrip("\\/"))
    for label, path in (("his home folder", home), ("his assistant's folder", P.HOME_DIR)):
        if path and len(path) > 5:
            terms.append((label, _path_rx(path), False))
    if len(user) >= 3:
        terms.append(("his user name", re.compile(r"(?<![a-z0-9-])" + re.escape(fold(user)) + r"(?![a-z0-9-])"), True))
    plain, met = set(), []                 # (words a line of such a page may begin with, and the names within its sentences)
    skip = {fold(w) for w in (P.personal().get("not_personal") or [])} | RELATIONS | SEVERAL      # ("Family", the page of several, is nobody's name)
    pr = P.profile()

    def words(v, least):
        return [w.strip(" .'\"()") for w in re.split(r"[\s,;/]+", str(v or "")) if len(w.strip(" .'\"()")) >= least and not w.isdigit() and fold(w.strip(" .'\"()")) not in skip]
    # ("scrubAlso": the name and the city as they were before they were changed in Settings, engine/settings/settingsdesk.js. A press
    # there never makes this list of words shorter)
    for label, key, least in (("his name", "name", 2), ("his city", "city", 3), ("his work", "work", 4), ("his name or city, as it was", "scrubAlso", 2)):
        was = pr.get(key)
        for w in words(" ".join(str(x) for x in was) if isinstance(was, list) else was, least):
            terms.append((label, _term(w), True))
    try:                                   # the people in his profile note: every name in a section about people
        if P.SHARED_HOME:                  # (a page each there, the family on one)
            d, lines = os.path.join(P.SHARED_HOME, "people"), []
            if P.SHARED_LOST and not os.path.isdir(d):      # (nothing passes for clean while they cannot be known)
                terms.append(("cannot be checked: the brain with the names of the people he knows is out of reach", re.compile("^"), True))
            for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                with open(os.path.join(d, f), encoding="utf-8", errors="replace") as fh:
                    t = fh.read() if f.endswith(".md") else ""
                name = re.search(r"(?m)^#\s+(.+)$", t)
                name = name[1] if name else os.path.splitext(f)[0].replace("-", " ").title()
                several = bool(SEVERAL & set(fold(name).split()))
                if several:
                    met += re.findall(r"\b(?:with|and|,) ([A-ZÀ-Þ][\w'-]+)", "\n".join(re.findall(r"\bwith [A-ZÀ-Þ][^.:;(\n]*", t)))
                lines += [l for l in t.splitlines() if re.match(r"\s*[-*]\s", l)] if several else ["- " + name] if t else []
            txt = "## People\n" + "\n".join([*lines, *("- " + name for name in met)])
            # (25 Dec 2026: "Has dinner with Robin now and then" made a person of "Has": a word that the pages also write small is none)
            starts = {m[1] for l in lines if (m := re.match(r"\s*[-*]\s+([A-ZÀ-Þ][\w'-]+)\s+[a-z]", l))}
            often = dict.fromkeys(starts, 0)
            for top, _, names in os.walk(P.SHARED_HOME) if starts else []:
                if {"conversations", ".git", "files", "inbox"} & set(re.split(r"[\\/]", os.path.relpath(top, P.SHARED_HOME))):
                    continue
                for f in names:
                    if f.endswith(".md"):
                        with open(os.path.join(top, f), encoding="utf-8", errors="replace") as fh:
                            small = set(re.findall(r"(?<=\s)[\w'-]+(?=[\s.,;])", fh.read()))
                        for w in starts:
                            often[w] += bool({w.lower(), w.lower().removesuffix("s")} & small)
            plain = {fold(w) for w, n in often.items() if n > 1 or any(re.match(rf"\s*[-*]\s+{re.escape(w)} with\b", l) for l in lines)}
        else:
            txt = open(P.PROFILE, encoding="utf-8").read()
        for m in re.finditer(r"(?ms)^#{2,4}[^\n]*\bPeople\b[^\n]*$(.*?)(?=^#{1,4}\s|\Z)", txt):
            for line in m.group(1).splitlines():
                # the name a line is about: "- Kasper (brother)", "- **Ingrid Solheim**: partner", "- my brother Kasper",
                # "- Dr. Ingrid Solheim", "- Mum (Ingrid)"; not every capital in the sentence that follows
                head = re.match(r"\s*[-*]\s*\**\s*((?:(?:my|his|her|our|the)\s+)?(?:[\w.'-]+\s+){0,2}?)([A-ZÀ-Þ][\w'-]+(?:\s+[A-ZÀ-Þ][\w'-]+){0,2})", line)
                names = [w for w in re.findall(r"[A-ZÀ-Þ][\w'-]+", head.group(2)) if fold(w) not in plain] if head else []
                paren = re.match(r"\s*[-*][^(:\n]{0,30}\(([A-ZÀ-Þ][\w'-]+(?:\s+[A-ZÀ-Þ][\w'-]+)?)\)", line)
                names += re.findall(r"[A-ZÀ-Þ][\w'-]+", paren.group(1)) if paren else []
                for name in names:
                    if fold(name) not in skip and len(name) >= 3:
                        terms.append(("someone in his life", _term(name), True))
    except OSError:
        pass
    seen, out = set(), []
    for t in terms:
        if (t[0], t[1].pattern) not in seen:
            seen.add((t[0], t[1].pattern)); out.append(t)
    return out


def findings(text, terms=None):
    terms = personal_terms() if terms is None else terms
    out, seen = [], set()

    def add(label, n):
        if (label, n) not in seen:
            seen.add((label, n)); out.append(f"{label} (line {n})" if n else f"{label} (in its name)")
    text = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), str(text))      # "Troms\u00f8" is Tromsø
    for n, line in enumerate(text.splitlines(), 1):
        if len(out) >= 60:
            break
        low = fold(line)
        for label, rx, folded in terms:
            if rx.search(low if folded else line):
                add(label, n)
        if USERS.search(line):
            add("a path in someone's user folder", n)
        if SECRET.search(line):
            add("a key or password", n)
        clean = HARMLESS.sub("", line)
        if EMAIL.search(clean):
            add("an e-mail address", n)
        if CARD.search(clean):
            add("a card or account number", n)
        elif PHONE.search(clean):
            add("a phone number", n)
    return out


def read_text(path):
    """A file's text whatever it was saved as (UTF-8, or UTF-16 as old PowerShell writes it)."""
    with open(path, "rb") as f:
        b = f.read()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff") or (len(b) > 3 and b[1:2] == b"\x00" and b[3:4] == b"\x00"):
        return b.decode("utf-16", "replace")
    return b.decode("utf-8-sig", "replace")


def findings_in(paths, terms=None):
    terms = personal_terms() if terms is None else terms
    found = {}
    for p in paths:
        try:
            got = findings(read_text(p), terms)
        except OSError as e:
            got = [f"could not be read ({e})"]
        named = [x.replace(" (line 1)", " (in its name)") for x in findings(re.sub(r"[_.-]+", " ", os.path.basename(p)), [t for t in terms if t[2]])]
        if got or named:
            found[p] = named + got
    return found


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    f = findings_in(sys.argv[1:])
    print(json.dumps({"ok": not f, **({"found": f} if f else {})}, ensure_ascii=False))
    sys.exit(0 if not f else 1)
