"""25 Dec 2026, the second test round of File Explorer: "rename report.docx to report v1.2" left a file without
.docx, because ".2" passed for an ending; "notes" could not become "Notes" ("already there"); and files.py moved a
.env, which the File Explorer ability refuses.

Now: the ending stays unless the new name ends in another known one, a change of capitals is a rename, and move and
rename leave alone keys and passwords, Windows' and programs' folders, the assistant's own and their main folders."""
import contextlib, importlib.util, io, os, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    spec = importlib.util.spec_from_file_location("files_tool", os.path.join(ROOT, "app", "features", "abilities", "pc", "files.py"))
    F = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(F)
    notes = []
    F.note = lambda kind, what, **d: notes.append((kind, d))

    def go(*a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = F.main(list(a))
        return code, out.getvalue().strip()

    with tempfile.TemporaryDirectory() as d:
        d = os.path.realpath(d)

        def make(name, text="x"):
            p = os.path.join(d, name)
            open(p, "w").write(text)
            return p
        go("rename", make("report.docx"), "report v1.2")
        check("a dot in the new name is not an ending: the ending stays", os.listdir(d) == ["report v1.2.docx"], str(os.listdir(d)))
        go("rename", os.path.join(d, "report v1.2.docx"), "Mr. Smith")
        check("nor is a word after a dot", os.listdir(d) == ["Mr. Smith.docx"], str(os.listdir(d)))
        go("rename", os.path.join(d, "Mr. Smith.docx"), "letter.txt")
        check("another known ending is meant", os.listdir(d) == ["letter.txt"], str(os.listdir(d)))
        go("rename", os.path.join(d, "letter.txt"), "LETTER.TXT")
        check("the same ending in capitals is not added twice", os.listdir(d) == ["LETTER.TXT"], str(os.listdir(d)))
        code, said = go("rename", os.path.join(d, "LETTER.TXT"), "Letter")
        check("capitals alone can change", code == 0 and os.listdir(d) == ["Letter.TXT"], f"{said} {os.listdir(d)}")
        make("other.txt")
        code, said = go("rename", os.path.join(d, "Letter.TXT"), "other")
        check("a name that another file has is still refused", code == 1 and sorted(os.listdir(d)) == ["Letter.TXT", "other.txt"], said)
        os.mkdir(os.path.join(d, "trip 2.5"))
        go("rename", os.path.join(d, "trip 2.5"), "trip 3.0")
        check("a folder gets no ending", os.path.isdir(os.path.join(d, "trip 3.0")), str(os.listdir(d)))
        check("each rename is noted for undo", len(notes) == 6, str(len(notes)))

        to = os.path.join(d, "to")
        os.mkdir(to)
        for name in (".env", "prod.env", "id_rsa", "site.pem", "vault.kdbx"):
            code, said = go("move", make(name), to)
            check(f"{name} is not moved", code == 1 and os.path.exists(os.path.join(d, name)) and not os.listdir(to), said)
            code, said = go("rename", os.path.join(d, name), "plain")
            check(f"{name} is not renamed", code == 1 and os.path.exists(os.path.join(d, name)), said)
        os.mkdir(os.path.join(d, ".ssh"))
        code, said = go("move", make(os.path.join(".ssh", "config")), to)
        check("nor a file in a folder of keys", code == 1 and not os.listdir(to), said)
        big = make("talk.key", "x" * 40000)
        code, said = go("move", big, to)
        check("a presentation called .key is theirs to move", code == 0 and os.listdir(to) == ["talk.key"], said)

    home = os.path.expanduser("~")
    for p, what in ((os.environ.get("SystemRoot", r"C:\Windows"), "Windows' folder"), (os.path.join(home, "AppData", "Roaming"), "programs' data"),
                    (ROOT, "the assistant's own folder"), (home, "their home folder")):
        check(f"{what} is left alone", bool(F.not_theirs(p)), p)
    check("an ordinary file in a temporary folder may be handled", F.not_theirs(os.path.join(tempfile.gettempdir(), "some", "notes.txt")) == "", "")
