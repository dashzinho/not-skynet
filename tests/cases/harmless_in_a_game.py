"""30 Dec 2026: clicks in a game were asked about one by one. The button that picks a day is
called "Confirm", so it waited for a yes like a purchase; "yes, do all three, you don't have to ask me again" was
read as a no for its "don't"; two short yeses were a hair under the voice bar; and the steps, each given in quotes of its
own, were read as one long name. In a game, what only plays asks nothing. What pays, buys, sends or deletes asks there
as anywhere, once, and the first yes counts.

No window is looked at: which one is in front, and whose it is, is made up here."""
import os, sys, time

import asking

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "guard"))
    import consent, screenrisk as R

    game, shop, mail = "D:/made-up/steamapps/common/Harbour Manager/harbour.exe", "D:/made-up/Steam/steam.exe", "D:/made-up/Mail/mail.exe"
    check("a program is a game by the folder a shop keeps games in, and the shop itself is none",
          R.game_path(game) and R.game_path(r"D:\made-up\XboxGames\Kite\kite.exe") and not any(R.game_path(p) for p in (shop, mail, "", None, "D:/made-up/Epic Games/Launcher/x.exe")), "")

    old = R._windows, R._path_of, os.name
    shut = os.environ.pop(R.NO_GAME, None)
    try:
        at = {1: game, 2: mail, 3: shop}
        names = [(1, "Harbour Manager"), (2, "Inbox - Mail"), (3, "Harbour Manager on Steam")]
        look = lambda front: setattr(R, "_windows", lambda: (front, names))     # noqa: E731
        R._path_of = lambda h: at.get(h, "")
        if os.name != "nt":
            R.os.name = "nt"
        tool = "python elements.py "
        steps = 'do "click 10,20 \'8 July\'" "click 30,40 \'Confirm date\'" "click 50,60 \'Home venue\'" --look'
        look(1)
        got = [c for c in (steps, "press 'Sell player'", "press 'Transfer'", "press 'Discard'", "do \"type 'left back'; key enter\"", "press 'Submit offer'", "press 'Accept'", "press 'Sign player'", "press 'Confirm' --window \"Harbour Manager\"", "press 'Confirm' --app harbour") if R.command_reason(tool + c)]
        check("in a game, picking a day, making an offer, selling a player or typing a name asks nothing", not got, str(got))
        got = [n for n in ("Buy coins", "Confirm purchase", "Submit payment", "Pay now", "Send message", "Delete save", "Overwrite", "Uninstall") if not R.command_reason(f"{tool}press '{n}'")]
        check("...and what pays, buys, sends or deletes asks there too, also behind a word that plays", not got, str(got))
        sale = "press 'Sell player'"
        look(2)
        check("anywhere else selling asks", bool(R.command_reason(tool + sale)), "")
        check("...also when the window named fits a game and something else", bool(R.command_reason(tool + sale + " --window \"Harbour Manager\"")), "")
        check("...and typed text with Enter in a window that talks, named or in front", all(R.command_reason(tool + "do \"type 'hello'; key enter\"" + w) for w in ("", " --window Inbox")), "")
        look(1)
        check("...and when a game is in front and another window is named", bool(R.command_reason(tool + sale + " --window \"Inbox\"")), "")
        look(3)
        check("...and in a shop's own window", bool(R.command_reason(tool + sale)), "")
        R._windows = lambda: 1 / 0
        check("where nothing can be told, it asks", bool(R.command_reason(tool + sale)), "")
    finally:
        R._windows, R._path_of = old[0], old[1]
        R.os.name = old[2]
        if shut:
            os.environ[R.NO_GAME] = shut
    check("a test sees no game that is open on the PC it runs on", bool(shut) and not R.named("") and not R.is_game(1), str(shut))

    check("a dialog in a game: what plays is free, what deletes is not",
          not R.around("ok", "button", "", "Transfer him now?", R.GAME) and R.around("ok", "button", "", "Delete this save?", R.GAME) == "delete" and bool(R.around("ok", "button", "", "Transfer it now?")), "")
    steps, err = R.parse_steps(R.joined(["click 10,20 'A'", "click 30,40 'Confirm; B'", "wait 1"]))
    check("steps given each in quotes of its own are steps, not one name", not err and [s["arg"] for s in steps][:2] == ["A", "Confirm; B"] and len(steps) == 3, str(steps) + err)
    check("...and one text, or loose words, stay as they were", R.joined(["press 'A'; wait 1"]) == "press 'A'; wait 1" and R.joined(["press", "A"]) == "press A", "")

    yes = ["um yes do all three, like, you really don't have to ask me again", "Yes, you don't have to ask me again.", "Go ahead, no need to ask.", "Yes, do it, and stop asking.",
           "Yes, you don't need to ask for my permission", "Yes. Don't ask me every time."]
    no = ["You don't need my yes for this.", "No, and don't ask me again.", "Don't.", "Yes, but you don't need to send it.", "I don't need it.", "Yes, I don't need the last one.", "Stop asking.", "You don't need to do it.",
          "Yes, don't ask Sam.", "Don't ask me, ask Sam.", "Yes, don't do it, no need to ask."]
    got = [t for t in yes if not consent.said_yes(t)]
    check("\"you don't need my yes for this\" next to a yes is a yes", not got, str(got))
    got = [t for t in no if consent.said_yes(t)]
    check("...alone it answers nothing, and what refuses still does", not got, str(got))
    check("...and said after a yes it takes nothing back, where a no does", not consent.takes_back("you don't need my yes for this") and consent.takes_back("don't send it"), "")

    with asking.App() as app:
        def heard(what, **v):
            app.do("press", yes=False)
            app.guard(f"rm -rf D:/made-up/{what}")
            return app.hear("Yes, go ahead.", score=0.43, **v)["ask"] is None       # (the bar is 0.45)
        now = time.time() * 1000
        got = {"soon": heard("one", plainAt=now - 20e3), "late": heard("two", plainAt=now - 200e3), "never": heard("three"), "open": heard("four", plainAt=now - 20e3, bareyes=True)}
    check("a short yes the ears took counts when a sentence plainly theirs was heard in the last two minutes", got["soon"], str(got))
    check("...later than that, with none heard, or in the open conversation, it needs the full bar", not (got["late"] or got["never"] or got["open"]), str(got))
