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


def tool_name(tool):
    """A connector's tool by the words of its name, whoever wrote it: sendMessage, SendMessage and send-message are send_message."""
    n = re.sub(r"([a-z0-9])([A-Z])|([A-Z])([A-Z][a-z])", lambda m: f"{m[1] or m[3]}_{m[2] or m[4]}", str(tool or "").split("__")[-1])
    return re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_")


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


_QUOTED = r"\"(?:\\[\s\S]|[^\"\\])*\"|'[^']*'"
# a program that only keeps or looks for the text it is given, and Python's -c (what is echoed may be run from where it
# lands); and what on the same line could run that text after all
_TEXT = re.compile(r"(?i)\s*(?:(?:rtk|proxy|then|do|else|if|!)\s+)*(?:git(?:\s+-C\s+\S+)?\s+(?:commit|tag|log|grep|notes)|[ef]?grep|rg|findstr|Select-String|(python[\d.]*|py)(?:\.exe)?)\s")
_RUNS = re.compile(r"(?i)(?<![\w.-])(?:(?:ba|da|z|k)?sh|powershell|pwsh|cmd|wsl|ssh|eval|source|xargs|parallel|tee|trap|alias|iex|Invoke-Expression)(?:\.exe)?\b|(?:^|[;&|\n])\s*\.\s|"
                   r">\s*(?![>&]|/dev/null)\S")


def _only_text(line):
    """-> a test for where a quoted piece of this line begins, and the piece: is it text, and no command anywhere?"""
    seen = re.sub(_QUOTED, lambda m: m[0] if re.search(r"(?i)^\S+$|sh(?:\.exe)?.$", m[0]) else "_" * len(m[0]), line.replace("\\\n", "  "))
    runs = bool(_RUNS.search(seen))

    def test(at, piece):
        m = None if runs else _TEXT.match(re.split(r"[;&|\n(){}`]", seen[:at])[-1])
        if not m:
            return False
        return not m[1] or bool(re.search(r"\s-c\s+$", seen[:at])) and not re.search(r"(?i)system|popen|subprocess|exec|spawn|open|write", piece)
    return test


def run_by_a_shell(c):
    """The parts of a command that a shell reads: the line itself, and the scripts it writes or hands to one. Not a note written with a
    heredoc, nor a text in quotes that is only kept or looked for (a commit message, a search)."""
    lines, found = heredocs(c)
    out, rest, at = [], [], 0
    for first, last, _tag, _col in found:
        rest += lines[at:first + 1]
        body = "\n".join(lines[first + 1:last])
        if re.search(r"(?i)(?<![\w-])(?:ba|da|z)?sh\b", lines[first]) or re.match(r"#!.*sh\b", body):
            out.append(body)
        at = last
    text = "\n".join(rest + lines[at:])
    is_text = _only_text(text)

    def piece(m):
        if not m[2] or re.search(r"`|\$\(", m[2]) and m[2][0] == '"':
            return m[0]
        return (m[1] or "") + "''" if re.search(r"\s", m[2]) and is_text(m.start(2), m[2]) else m[0] if m[1] or "\n" not in m[2] else " "
    text = re.sub(r"\\['\"]|(\s-\w*c\s+|\beval\s+)?(" + _QUOTED + ")", piece, text)
    return [text, *out]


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
