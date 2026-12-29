"""27 Dec 2026: "dock Stremio" found no window: its program is stremio-shell-ng.exe, and a program's name was only taken
with letters and digits behind the app's. Stremio docks, is listed as "Stremio", and is undocked by that name, also when
it was docked before under its program's name. No real window is touched: the desktop is made up."""
import contextlib, importlib.util, io, json, os, shutil, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SHELL, OLD = "stremio-shell-ng.exe", [300, 200, 1500, 1000]


def module(name, *where):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, *where))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "abilities", "pc"))
    made = module("made_up_desk", "tests", "cases", "docked_apps_belong.py")
    D, Win = module("dock_for_stremio", "app", "features", "abilities", "pc", "dock.py"), made.Win
    home, keep = tempfile.mkdtemp(prefix="assistant-stremio-docks-"), sys.modules.get("undo")
    D.FILE, D.MARKS, D.OFF_STAMP = (os.path.join(home, f) for f in ("docked.json", "marks.json", "docked.off"))
    D.P = type("P", (), {"data": staticmethod(lambda *a: os.path.join(home, a[0])), "BRAIN": home})
    D.shell_mark, D.age, D.shortcut.names, started = lambda h, on: None, lambda pid: 60, set(), []
    D.start = lambda app: started.append(app) or False       # (never a real program; a window that is not found is "couldn't find")
    sys.modules["undo"] = type("U", (), {"note": staticmethod(lambda *a, **k: None)})      # (nothing here is for "undo that")
    with open(os.path.join(home, "canvas.json"), "w") as f:
        json.dump([.2, .02, .98, .98], f)
    d = made.Desk(); D.u32, D.dwm = d, made.Dwm(d)
    D.proc_name = lambda pid: next((w.proc for w in d.w.values() if w.pid == pid), "")

    def say(*a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = D.main(list(a))
        return code, out.getvalue().strip()
    names = lambda: [e["name"] for e in D.load()]
    try:
        d.add(30, Win("Stremio", SHELL, OLD, 7))
        d.add(31, Win("mpv smtc", SHELL, (0, 0, 2500, 1400), 7, visible=False, cls="mpv-smtc"))
        code, line = say("put", "stremio"); listed = say("list")[1]
        check("Stremio docks, and is listed as Stremio", code == 0 and names() == ["Stremio"] and D.on_stage(30) and "Stremio" in listed
              and "shell" not in listed and not started, f"{line} | {listed}")
        code, line = say("off", "the Stremio app")
        check("...and is undocked by that name, back where it was", code == 0 and names() == [] and d.w[30].rc == OLD, line)

        say("put", "stremio")
        items = D.entries()
        for e in items:
            e["name"] = "Stremio-shell-ng"
        D.write(D.FILE, items)
        code, line = say("off", "stremio")
        check("one docked before under its program's name is found as Stremio too", len(items) == 1 and code == 0 and names() == [] and D.nice("Stremio-shell-ng") == "Stremio", line)

        d.w[30].visible = False                              # (closed to the tray)
        found = D.hidden_main("stremio")
        check("closed to the tray, its own window is the one shown, not the larger helper for the media keys", bool(found) and found[0] == 30, str(found))
        d.w[30].visible = True

        d.add(32, Win("Library", "steamwebhelper.exe", OLD, 8)); d.add(33, Win("Something", "stremio-service.exe", OLD, 10))
        check("only that program is Stremio: not its service, not Steam",
              [w[0] for w in D.windows_of("stremio")] == [30] and [w[0] for w in D.windows_of("steam")] == [32], str(D.windows_of("stremio")))
    finally:
        sys.modules.pop("undo", None)
        if keep:
            sys.modules["undo"] = keep
        shutil.rmtree(home, ignore_errors=True)
