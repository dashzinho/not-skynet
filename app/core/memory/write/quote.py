"""Is it really said there? What an AI claims to have read is compared with the words and the figures of the text itself."""
import re

from .write import words_kept

GAP = "['’., \\u00a0\\u202f]"
FIGURE = re.compile(rf"(?<!\d)\d{{1,3}}(?:{GAP}\d{{3}}(?!\d))+(?:[.,]\d{{1,2}}(?![\d]))?"        # 1'200  1 200.50
                    r"|(?<!\d)(?<!\d[.,])\d+[.,]\d{1,2}(?!\d|[.,]\d)"                              # 1.5  20.00, but not 31.12.2026
                    r"|\d+")
MONTHS = """jan januar january janvier janeiro|feb februar february fevrier fevereiro|mar marz march mars marco|apr april avril abril|may mai maio
|jun juni june juin junho|jul juli july juillet julho|aug august aout agosto|sep sept september septembre setembro|oct okt oktober october octobre outubro
|nov november novembre novembro|dec dez dezember december decembre dezembro"""
COUNTS = """one eins einem einen einer un une um uma|two zwei deux dois duas|three drei trois tres|four vier quatre quatro|five funf cinq cinco|six sechs seis
|seven sieben sept sete|eight acht huit oito|nine neun neuf nove|ten zehn dix dez|eleven elf onze|twelve zwolf douze doze"""
AS_FIGURE = {}
for _table in (MONTHS, COUNTS):
    for _n, _words in enumerate(_table.split("|"), 1):
        for _w in _words.split():
            AS_FIGURE.setdefault(_w, set()).add(str(_n))
for _n, _words in {"14": "fourteen vierzehn quatorze catorze", "15": "fifteen funfzehn quinze", "20": "twenty zwanzig vingt vinte", "30": "thirty dreissig trente trinta",
                   "60": "sixty sechzig soixante sessenta", "90": "ninety neunzig noventa"}.items():
    for _w in _words.split():
        AS_FIGURE[_w] = {_n}


ENGLISH = {w: str(n) for n, group in enumerate(MONTHS.split("|"), 1) for w in group.split() if w in "jan january feb february mar march apr april may jun june jul july aug august sep sept september oct october nov november dec december".split()}
COUNTED = {w: n for w, n in zip("two three four five six seven eight nine ten eleven twelve fourteen fifteen twenty thirty sixty ninety".split(), "2 3 4 5 6 7 8 9 10 11 12 14 15 20 30 60 90".split())}
_NAMES = "|".join(sorted(ENGLISH, key=len, reverse=True))
BY_FIGURE = re.compile(rf"\b({_NAMES})\b\.?,?\s+\d|\d(?:st|nd|rd|th)?\.?\s+(?:of\s+)?({_NAMES})\b")


def fold(text):
    return " ".join(words_kept(text.replace("’", "'")))


def _value(figure):
    cents = re.search(r"[.,](\d{1,2})$", figure)
    main = re.sub(r"\D", "", figure[:cents.start()] if cents else figure).lstrip("0") or "0"
    part = cents[1].rstrip("0") if cents else ""
    return f"{main}.{part}" if part else main


def claimed(text):
    """The figures a statement uses, also those it writes as a word: "31 March", "three months"."""
    out = {_value(m[0]) for m in FIGURE.finditer(text)}
    words_there = fold(text)
    out |= {ENGLISH[a or b] for a, b in BY_FIGURE.findall(words_there)}
    return out | {COUNTED[w] for w in re.findall(r"[a-z]+", words_there) if w in COUNTED}


def given(text):
    """The figures a text gives, in every way it may be read: "300 500" is two or one, "drei" is 3, "31.12.26" is in 2026."""
    out = set()
    for m in FIGURE.finditer(text):
        out.add(_value(m[0]))
        if re.search(r"[ \u00a0\u202f]", m[0]):
            out |= {_value(p) for p in re.split(r"[ \u00a0\u202f]", m[0])}
    low = fold(text)
    out |= {f"20{y}" for y in re.findall(r"\b\d{1,2}[./-](?:\d{1,2}|[a-z]{3,9})[./-](\d\d)\b", low)}
    money = re.search(r"%|€|\$|£|\b(?:chf|eur|euros?|usd|gbp|francs?|franken|fr|prozent|percent|pour cent)\b", low)
    for before, d, m in re.findall(r"(\b(?:am|den|dem|vom|zum|bis|ab|le|du|au)\s+)?(?<![\d.,])(\d{1,2})\.(\d{1,2})\.(?![\d-])", low):
        if 1 <= int(d) <= 31 and 1 <= int(m) <= 12 and (before or not money):      # 31.3. is a day, 1.5. may be a rate
            out |= {_value(d), _value(m)}
    out |= {str(int(n) + 12) for n in re.findall(r"\b(\d{1,2})(?:[.:]\d\d)?\s?p\.?m\b", low) if int(n) < 12}
    if re.search(r"\d\s?(?:h|uhr|heures|horas|am|pm)(?![a-z])|\d\s?h\s?\d\d\b", low):
        out |= {"0"} | {_value(p) for pair in re.findall(r"\b(\d{1,2})[.:h](\d\d)\b", low) for p in pair}
    for w in re.findall(r"[a-z]+", low):
        if w != "may" or BY_FIGURE.search(low):
            out |= AS_FIGURE.get(w, set())
    return out


def plain(text):
    """Only its letters and figures, so that spaces, line ends and quotes do not matter; but what stands between two
    figures stays, as one sign, since 20.00 is not 2000."""
    text = fold(re.sub(r"\s*[\n\r|]+\s*", " | ", text)).replace("–", "-")

    def sign(m):
        if not (text[m.start() - 1:m.start()].isdigit() and text[m.end():m.end() + 1].isdigit()):
            return ""
        return next((s for s in "|.,'-/:" if s in m[0]), "_").replace(",", ".")       # (| is a new line or cell: no figure goes on over it)
    return re.sub(r"[^a-z0-9%]+", sign, text)


def holds(text, quote):
    """Whether `text` has these words (both as `plain` gives them), and not from the middle of a figure."""
    flat, quote = text.replace("|", "_"), quote.replace("|", "_")
    at = flat.find(quote) if len(quote) >= 8 else -1
    while at >= 0:
        end = at + len(quote)
        cut_before = quote[0].isdigit() and re.search(r"[\d.']$" if not re.match(r"\d{3}(?!\d)", quote) else r"[\d.'_]$", text[max(0, at - 2):at])
        cut_after = quote[-1].isdigit() and re.match(r"\d|[.']\d|_\d{3}(?!\d)", text[end:end + 5])
        if not cut_before and not cut_after:
            return True
        at = flat.find(quote, at + 1)
    return False
