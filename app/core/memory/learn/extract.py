"""The text of a paper, page by page, on this PC. A page that gave no text is a picture or a scan: it is named, never
passed over."""
import csv
import html
import io
import re
import zipfile
from email import message_from_bytes, policy
from pathlib import Path
from xml.etree import ElementTree

MOST = 40_000_000       # characters a packed file may unfold to
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


MARK = {W + "tab": "\t", W + "br": "\n", W + "cr": "\n", W + "noBreakHyphen": "-"}


class Unreadable(Exception):
    pass


def pages(path: Path) -> list:
    """The text of each page (a file without pages is one)."""
    kind = path.suffix.lower()
    read = {".pdf": _pdf, ".docx": _docx, ".xlsx": _xlsx, ".eml": _eml, ".html": _html, ".htm": _html,
            ".csv": _csv, ".txt": _text, ".md": _text, ".json": _text, ".log": _text}.get(kind)
    if not read:
        raise Unreadable(f"{kind or 'a file without an ending'} cannot be read yet")
    try:
        out = [re.sub(r"[ \t]+\n", "\n", p.replace("\r\n", "\n").replace("\0", "")).strip() for p in read(path)]
    except Unreadable:
        raise
    except ImportError as e:        # nothing wrong with the paper: it waits
        raise OSError(f"{e.name} is not installed (pip install {e.name})") from e
    except Exception as e:      # a damaged or locked file must not stop the others
        raise Unreadable(f"it could not be opened ({type(e).__name__})") from e
    if not any(len(p) > 20 for p in out):
        raise Unreadable("there is no text in it: a scan or a picture")
    return out


def _pdf(path):
    import pypdfium2
    pdf = pypdfium2.PdfDocument(path)
    try:
        return [page.get_textpage().get_text_range().replace("\ufffe", "") for page in pdf]     # (a word cut at the end of a line)
    finally:
        pdf.close()


def _docx(path):
    with zipfile.ZipFile(path) as z:
        names = [n for n in z.namelist() if re.fullmatch(r"word/(document|footnotes|endnotes|comments|header\d*|footer\d*)\.xml", n)]
        if sum(z.getinfo(n).file_size for n in names) > MOST:
            raise Unreadable("it is too large")
        out = []
        for n in sorted(names, key=lambda n: n != "word/document.xml"):
            raw = z.read(n)
            if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
                raise Unreadable("it holds something a letter does not")
            for p in ElementTree.fromstring(raw).iter(W + "p"):
                out.append("".join(t.text or "" if t.tag == W + "t" else MARK[t.tag] for t in p.iter() if t.tag in MARK or t.tag == W + "t"))
    return ["\n".join(out)]


def _xlsx(path):
    import openpyxl
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        out, size = [], 0
        for sheet in book.worksheets:
            lines = [sheet.title]
            for row in sheet.iter_rows(values_only=True):
                if any(c is not None for c in row):
                    lines.append(" | ".join("" if c is None else str(c) for c in row))
                    size += len(lines[-1])
                if size > MOST:
                    raise Unreadable("it is too large")
            out.append("\n".join(lines))
        return out
    finally:
        book.close()


def _decode(raw):
    for how in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(how)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", "replace")


def _text(path):
    return [_decode(path.read_bytes())]


def _csv(path):
    text = _decode(path.read_bytes())
    top = text.partition("\n")[0]
    return ["\n".join(" | ".join(row) for row in csv.reader(io.StringIO(text), delimiter=max(",;\t", key=top.count)))]      # (Excel writes ; where the comma is the decimal sign)


def _strip(page):
    page = re.sub(r"(?is)<(script|style)\b.*?</\1>|<!--.*?-->", " ", page)
    return html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<(br|/p|/div|/li|/tr|/h\d)\b[^>]*>", "\n", page)))


def _html(path):
    return [_strip(_decode(path.read_bytes()))]


def _eml(path):
    mail = message_from_bytes(path.read_bytes(), policy=policy.default)
    body = mail.get_body(preferencelist=("plain", "html"))
    text = body.get_content() if body else ""
    if body and body.get_content_type() == "text/html":
        text = _strip(text)
    also = [a.get_filename() or "one without a name" for a in mail.iter_attachments()]
    return ["\n".join(f"{k}: {mail[k]}" for k in ("From", "To", "Date", "Subject") if mail[k]) + f"\n\n{text}"
            + (f"\n\nAttached, not read here: {', '.join(also)}" if also else "")]
