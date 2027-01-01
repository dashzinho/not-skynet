"""16 Dec 2026: the person had to say "Hey" and the name (heard as "A" and the name); the bare name should wake him
too. A near miss of the wake-word model is now transcribed and woken on only when the words call him by name at their
start (app/features/ears/wakename.py), so the name in passing ("I told Nova") still does not wake him. 19 Dec 2026: the ways
one name was misheard were written in the code; they are now the person's own list ("wakeHeard" in the settings)."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "features", "ears"))
    import wakename as W
    H = ["Nover", "Nofa", "No va"]
    for t in ["Nova", "Nova.", "nova?", "Novah", "Novaa", "Hey Nova", "A Nova", "a, Nova!", "ok Nova", "Hey, Nover.", "Nofa", "no va"]:
        check(f"wakes on {t!r}", W.addressed(t, "Nova", H)[0], t)
    ok, rest = W.addressed("Nova, open Spotify.", "Nova", H)
    check("the name then a request wakes and keeps the request", ok and rest.lower().startswith("open spotify"), rest)
    for t in ["", "I told Nova that", "the Nova app is open", "no way", "novel", "November", "Novak", "nervous", "over", "notable"]:
        ok = W.addressed(t, "Nova", H)[0]
        check(f"does not wake on {t!r}", not ok, t)
    ok, rest = W.addressed("That's all for today. Nova, open Spotify.", "Nova", H)
    check("wakes at the start of a later sentence of what was heard, and keeps what follows", ok and rest.lower().startswith("open spotify"), rest)
    for t in ["That's it. I told Nova.", "Are you coming with Nova? Or not."]:
        check(f"...not in the middle of one: {t!r}", not W.addressed(t, "Nova", H)[0], t)
    check("without the person's list only the name itself wakes", W.addressed("Nover", "Nova", [])[0] is False and W.addressed("Nova", "Nova", [])[0] is True)
    check("the list is the person's own, read from their settings", "wakeHeard" in open(os.path.join(ROOT, "app", "features", "ears", "wakename.py"), encoding="utf-8").read())
    check("a near miss is checked", W.near_miss(0.1, 0.35) and not W.near_miss(0.02, 0.35) and not W.near_miss(0.4, 0.35))
    check("...told to sleep, a fainter one too", W.near_miss(0.02, 0.35, True) and not W.near_miss(0.004, 0.35, True))
    src = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    # 22 Dec 2026: the check read 1.6 s, so "are you coming on Friday, or" reached it as "Friday, or"
    after = {"Nova what time is it?": "what time is it?", "is the kite dry. Nova, open the map.": "open the map.", "What time is it?": "What time is it?", "Hey what time is it": "Hey what time is it", "Robin told Nova": "Robin told Nova"}
    check("a request in one breath with the name keeps its first words, and what stood before the name is not in it", all(W.after_call(t, "Nova", H) == x for t, x in after.items()), str({t: W.after_call(t, "Nova", H) for t in after}))
    check("the words before the name are heard too: over a second of them", W.BLOCKS * 0.08 - 8 * 0.08 - 0.6 >= 1.2 and "else wakename.BLOCKS):], None, time.monotonic()" in src)
    import wakeengine as E
    low = 0.1                                    # the most sensitive the settings allow (engine/settings/settings.js)
    check("a name without a trained wake word is only checked by its words, at every sensitivity", W.near_miss(E.NEAR_HIT, low) and "sensitivity: [0.35, 0.1, 0.9]" in open(os.path.join(ROOT, "app", "core", "engine", "settings", "settings.js"), encoding="utf-8").read())
    check("the listener uses the name check", "wakename.addressed(" in src and "wakename.near_miss(" in src)
