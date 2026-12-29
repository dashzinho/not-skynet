"""What every hook shares: reading the event it was handed, and reading a command without the text it carries.

11 Dec 2026, fourth review. Two faults were in every copy:
   - The event was read through the console's code page. A send whose text held certain accented letters or an emoji
     became a string Python could not encode again, the hook ended with an error, and a hook that ends with an
     error stops nothing: the send went out with no question. The event is UTF-8 and is read as bytes.
   - The pattern that takes a heredoc's body out of a command took a time that grew with the cube of its length:
     a command padded with thirty thousand characters outlasted the hook. It is read line by line here."""
import bisect, json, re, sys

HEREDOC = re.compile(r"<<-?\s*['\"]?(\w+)['\"]?")
_LEAD = re.compile(r"\w+")


def read_event():
    """the event as a dict, or None when what came was not one (the caller decides what that means)"""
    try:
        raw = sys.stdin.buffer.read()
    except Exception:
        return None
    try:
        d = json.loads(raw.decode("utf-8", "replace"))
    except Exception:
        return None
    return d if isinstance(d, dict) else None


def heredocs(c):
    """[(first line index, last line index, tag)] of each heredoc in the command, and its lines. A body runs from the
    line after the one that opens it to the line that starts with its tag."""
    lines = str(c).split("\n")
    starts = {}                                   # the word a line starts with -> the lines that start with it
    for i, line in enumerate(lines):
        m = _LEAD.match(line)
        if m:
            starts.setdefault(m.group(0), []).append(i)
    found, i = [], 0
    while i < len(lines):
        m = HEREDOC.search(lines[i])
        if m:
            at = starts.get(m.group(1), [])
            k = bisect.bisect_right(at, i)
            if k < len(at):
                found.append((i, at[k], m.group(1), m.start()))
                i = at[k] + 1
                continue
        i += 1
    return lines, found


def _written_out(w):
    for m in re.finditer(r"(?<!\$)\{([^{}]*)\}", w):
        run = re.fullmatch(r"(\w)\.\.(\w)", m[1])
        each = [chr(n) for n in range(min(map(ord, run.groups())), max(map(ord, run.groups())) + 1)] if run else m[1].split(",")
        if len(each) > 1:
            return [w[:m.start()] + a + w[m.end():] for a in each]
    return [w]


def braces(c):
    """The command as bash runs it, with {a,b} written out: x{a,b} is xa xb (29 Dec 2026: not-skynet{-brain,}/x names both
    folders, and neither was seen). In quotes, and in a heredoc that no shell reads, it is text and stays."""
    kept = []

    def keep(t):
        kept.append(t)
        return f"\x02{len(kept) - 1}\x02"

    def word(m):
        ws = [m[0]]
        while (more := [x for w in ws for x in _written_out(w)]) != ws:
            if len(more) > 2000:
                raise ValueError("too many braces")
            ws = more
        return " ".join(ws)
    lines, found = heredocs(str(c).replace("\x02", ""))
    for first, last, _tag, col in reversed(found):
        if last > first + 1 and not re.search(r"\b(?:ba|da|z)?sh\b", lines[first][:col]):
            lines[first + 1:last] = [keep("\n".join(lines[first + 1:last]))]
    c = re.sub(r"\\[\s\S]|\"(?:\\[\s\S]|[^\"\\])*\"|'[^']*'", lambda m: keep(m[0]), "\n".join(lines))
    c = re.sub(r"[^\s;|&<>()]+", lambda m: word(m) if "{" in m[0] else m[0], c)
    while "\x02" in c:
        c = re.sub(r"\x02(\d+)\x02", lambda m: kept[int(m[1])], c)
    return c


def short_name(text, folders):
    """Whether a text says one of these folders by its short Windows name (NOT-SK~2 for not-skynet-brain). Its number goes by
    which folder was made first, so it is not worked out."""
    text = re.sub(r"[\"'`^]", "", text)
    for d in folders:
        n = re.sub(r"[ .]", "", re.split(r"[\\/]", d.rstrip("\\/"))[-1])
        if n and re.search(rf"(?i)(?<![\w-])(?:{re.escape(n[:6])}|{re.escape(n[:2])}[0-9a-f]{{4}})\\?~\d+(?:\.\w{{1,3}})?(?![\w.~-])", text):
            return True
    return False


def scrub(c):
    """The command itself, without the text it carries: heredoc bodies and quoted strings are code or messages being
    written somewhere (a script that mentions "rm", a commit message), not commands that run."""
    lines, found = heredocs(c)
    if found:
        out, at = [], 0
        for first, last, tag, col in found:
            out.extend(lines[at:first])
            out.append(lines[first][:col] + " " + lines[last][len(tag):])
            at = last + 1
        out.extend(lines[at:])
        c = "\n".join(out)
    for a, b in (("@'", "'@"), ('@"', '"@')):                              # PowerShell here-strings
        if a in c and b in c:
            out, at = [], 0
            while True:
                i = c.find(a, at)
                j = c.find(b, i + 2) if i >= 0 else -1
                if j < 0:
                    break
                out.append(c[at:i] + " ")
                at = j + 2
            c = "".join(out) + c[at:]
    return re.sub(r"'[^'\n]*'|\"[^\"\n]*\"", " ", c)
