"""Passwords and keys are no knowledge: they are left out before an AI reads a conversation, and before anything is written."""
import re

LEFT_OUT = "[left out]"
WORD = (r"(?:(?<![A-Za-z])|(?<=[a-z])(?=[A-Z])|(?=(?i:password|passwd|pwd)))"
        r"(?i:pass(?:word|wort|wd|phrase|code)|pwd|mdp|kennwort|mot de passe|palavra[- ]passe|senha|(?:api|access|private|secret|client)[ _-]?(?:key|secret)|secret|token|pin(?:[ _-]?code)?)(?![a-z])")
IS = r"(?i:is|ist|est|lautet|é)(?![\w])"
SIGNS = r"[\s\"'`*|]*"
KNOWN = re.compile(r"(?<![A-Za-z0-9])(?:sk|pk|rk|ghp|gho|ghs|github_pat|xox[a-z]|glpat|AKIA|AIza)[-_A-Za-z0-9]{12,}|\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]*"
                   r"|-----BEGIN[\s\S]*?(?:-----END[^\n]*|$)|(?<=://)[^\s/:@]+:[^\s/@]+(?=@)|(?i:\b(?:bearer|basic))\s+(?=[\w.~+/=-]*[\d=])[\w.~+/=-]{12,}")
VALUE = r"(?P<value>(?<=\")[^\"\n]+(?=\")|(?<=')[^'\n]+(?=')|(?<=`)[^`\n]+(?=`)|[^\s\"'`|]+)"
SET = re.compile(rf"{WORD}\w*{SIGNS}(?P<sign>=>?|:=?){SIGNS}{VALUE}")
SAID = re.compile(rf"{WORD}(?P<between>(?:[ \t]+[^\s.;:!?]+){{0,6}}?)[ \t]+{IS}[ \t]*:?{SIGNS}{VALUE}")
PASSWORD = re.compile(r"(?:(?<![A-Za-z])|(?<=[a-z])(?=[A-Z]))(?i:pass(?:word|wort|wd|phrase|code|e)?|pw|pwd|mdp|kennwort|mot de passe|senha|[a-z]*schl(?:ü|ue)ssel)(?![a-z])")
WEAK = re.compile(rf"(?<![A-Za-z])(?i:pass|pw)(?![a-z]){SIGNS}[:=]{SIGNS}{VALUE}")
FILE = re.compile(r"[\w./\\-]*\.[a-z]{2,4}|v?\d[\d.]*|\d{4}-\d\d-\d\d")
BARE = re.compile(rf"(?<![A-Za-z])(?i:passwd|password|passwort|kennwort|mdp|senha|pin)[ \t]+{VALUE}")


def _looks(value, least=5):
    """Like something made up to be typed, not like a word or a plain figure in a sentence."""
    value = value.rstrip(".,;:!?)")
    return len(value) >= least and bool(re.search(r"\d", value) and re.search(r"[A-Za-z]", value) or re.search(r"\w[!@#$%^&*_+=~?]+\w", value)) or bool(re.fullmatch(r"\d{4,8}", value))


def hide(text):
    def out(m, sure):
        return m[0][:m.start("value") - m.start()] + LEFT_OUT + m[0][m.end("value") - m.start():] if sure else m[0]

    def ends(m):
        return not re.match(r"[ \t]*[\w(]", m.string[m.end():])

    text = KNOWN.sub(LEFT_OUT, text)
    text = SET.sub(lambda m: out(m, m["sign"][0] == "=" or _looks(m["value"], 4) or m["value"][0] != "[" and ends(m)), text)
    text = SAID.sub(lambda m: out(m, _looks(m["value"]) or m.string[m.start("value") - 1] in "\"'`" or not m["between"] and ends(m) and len(m["value"]) > 7 and re.match(r"(?i)pass|kenn|mot|pala|senha|pwd|mdp", m[0]) is not None), text)
    text = WEAK.sub(lambda m: out(m, _looks(m["value"])), BARE.sub(lambda m: out(m, _looks(m["value"])), text))
    # However else it is put ("changed the password to X", X on the next line): what looks like one, close after the word.
    made, at = [], 0
    for m in PASSWORD.finditer(text):
        if m.end() < at:
            continue
        near = "\n".join(text[m.end():m.end() + 160].split("\n")[:2])
        for t in list(re.finditer(r"[^\s\"'`|]+", near))[:8]:
            value = t[0].strip("*(),;")
            if _looks(value) and not value.isdigit() and not FILE.fullmatch(value.rstrip(".:!?")) and "://" not in value and LEFT_OUT not in value:
                start = m.end() + t.start()
                made.append(text[at:start] + LEFT_OUT)
                at = start + len(t[0])
                break
    return "".join(made) + text[at:]
