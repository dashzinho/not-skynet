"""24 Dec 2026: a shop's ability passed its check, and only its user found that buying was slow and that taking an item
out of the cart asked for a needless yes. A built ability goes through test rounds (onboard.py round-begin, round-brief,
try, finding, round-done, round-end): several testers at once, who only report; each finding challenged by someone else
before it is fixed; a pass mark that is measured; two rounds at least, five at most. There is one screen: what touches
it waits its turn, the rest runs side by side. A test never goes past the question, nor leaves one waiting for the
person's yes. And whoever builds the commands does not decide alone what the app can do: it is scouted first, and what
is only opened does not count as done. Uses an app that is not running, so nothing opens on screen."""
import json, os, subprocess, sys, tempfile, textwrap, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ONBOARD = os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py")

COMMANDS = textwrap.dedent('''
    import os, time
    gate = K.Confirm("ghost")


    def note(what):
        with open(os.environ["GHOST_LOG"], "a") as f:
            f.write(what + "\\n")


    @cli.command("look", "what is in the shop (read-only)", safe=True, launch=False, example=[])
    def look(a):
        time.sleep(float(os.environ.get("GHOST_SLOW", "0")))
        return {"items": 2}


    @cli.command("window", "what its window shows (read-only)", safe=True, launch=False, example=[])
    def window(a):
        shown = "no window"
        try:
            K.main_window(app.process)
            import ctypes
            ctypes.windll.user32.GetForegroundWindow()
            note("in"); time.sleep(float(os.environ.get("GHOST_SLOW", "0"))); note("out")
        except Exception:
            shown = "nothing"                                   # (a CLI that hides the error does not hide that it needs the screen)
        return {"shown": shown}


    @cli.command("buy", "buy it", launch=False, args=[("--confirm", {})])
    def buy(a):
        if not a.confirm:
            return gate.prepare({"do": "buy", "item": "a lamp"}, ask="Buy a lamp?")
        gate.take(a.confirm, do="buy")
        return {"bought": True}


    @cli.command("cart", "add or take out", launch=False, args=[("--out", {"action": "store_true"})])
    def cart(a):
        return {"out": a.out}


    @cli.command("page", "opens a place in the app", launch=False)
    def page(a):
        return {"opened": True}


    if __name__ == "__main__":''')
FEATURES = {"see the shop": "look", "see its window": "window", "buy a thing": "buy", "put in the cart": "cart", "take out of the cart": "cart"}
WHY = "buy: it spends their money"


def run(check):
    with tempfile.TemporaryDirectory() as home:
        log = os.path.join(home, "ghost.log")
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT, PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1", GHOST_LOG=log)
        for k in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG", "NOTSKYNET_APP_TEST", "NOTSKYNET_APP_NO_SCREEN"):
            env.pop(k, None)

        def ob(*args, **more):
            r = subprocess.run([sys.executable, ONBOARD, *args], capture_output=True, text=True, env={**env, **more}, encoding="utf-8", timeout=170)
            try:
                return json.loads([l for l in r.stdout.splitlines() if l.strip()][-1])
            except Exception:
                return {"ok": None, "raw": (r.stdout + r.stderr)[-300:]}

        def at_once(*calls, **more):
            t0 = time.time()
            with ThreadPoolExecutor(8) as pool:
                return list(pool.map(lambda c: ob(*c, **more), calls)), time.time() - t0

        ob("scaffold", "ghost", "--name", "Ghost", "--process", "no-such-app-assistant.exe", "--launch", "exe:no-such-app-assistant.exe")
        cli = os.path.join(home, "brain", "abilities", "ghost", "ghost.py")
        code = open(cli, encoding="utf-8").read()
        open(cli, "w", encoding="utf-8").write(code.replace('\n\nif __name__ == "__main__":', COMMANDS))

        # scouts, and what counts as done
        ob("feature", "ghost", "add", "see the shop")
        for what, c in list(FEATURES.items())[:1]:
            ob("feature", "ghost", "cover", what, "--command", c)
        c = ob("check", "ghost")
        check("a map that nobody scouted does not pass: what people do in the app was not looked for",
              c.get("ok") is False and any("not scouted" in p and "users ask" in p for p in c["problems"]), str(c)[:400])
        two, _ = at_once(("feature", "ghost", "add", "see the shop", "buy a thing", "see its window", "--from", "docs"),
                         ("feature", "ghost", "add", "buy a thing", "put in the cart", "take out of the cart", "pay with a voucher", "--from", "people"))
        m = json.load(open(os.path.join(os.path.dirname(cli), "features.json"), encoding="utf-8"))["features"]
        check("scouts write at the same time and nothing is lost; what two of them found says so",
              all(x.get("ok") for x in two) and len(m) == 6 and sorted(next(x for x in m if x["what"] == "buy a thing")["from"]) == ["docs", "people"], str(m))
        for what, c in FEATURES.items():
            ob("feature", "ghost", "cover", what, "--command", c)
        no = ob("feature", "ghost", "cover", "pay with a voucher", "--command", "page")
        yes = ob("feature", "ghost", "cover", "pay with a voucher", "--command", "page", "--opens", "paying is theirs alone, on that page")
        f = ob("features", "ghost")
        check("a command that only opens the place does not count as doing it: it says why it can do no more, and is counted apart",
              no.get("ok") is False and "only brings the place" in no["error"] and yes.get("ok") and f["covered"] == 5 and f["only_opens"] == 1, f"{no} {f}")

        b = ob("round-begin", "ghost")
        check("no tester is sent to an app that has not passed its check", b.get("ok") is False and "check" in b.get("error", ""), str(b)[:300])
        c = ob("check", "ghost")
        check("an app that passes its check is told that its test rounds are still to come",
              c.get("ok") is True and any("test rounds are not over" in t for t in c.get("todo", [])), str(c)[:400])

        # an app learnt before there were scouts keeps working: it is told, not failed
        man = os.path.join(os.path.dirname(cli), "ability.json"); mf = os.path.join(os.path.dirname(cli), "features.json")
        keep = open(man, encoding="utf-8").read(), open(mf, encoding="utf-8").read()
        old = json.loads(keep[0]); old["app"].pop("scouted")
        oldmap = json.loads(keep[1])
        for x in oldmap["features"]:
            x.pop("from", None); x.pop("opens", None)
        json.dump(old, open(man, "w", encoding="utf-8")); json.dump(oldmap, open(mf, "w", encoding="utf-8"))
        c = ob("check", "ghost")
        check("an app learnt before is told that it was not scouted and what it only opens, and still passes",
              c.get("ok") is True and any("not scouted" in t for t in c["todo"]) and any("only opens the place: pay with a voucher" in t for t in c["todo"]), str(c)[:500])
        open(man, "w", encoding="utf-8").write(keep[0]); open(mf, "w", encoding="utf-8").write(keep[1])

        # a round
        b = ob("round-begin", "ghost")
        check("a round names its testers, to start all at once", b.get("ok") and b["testers"] == ["errands", "speed", "gaps"] and b["at_least"] == 2 and "side by side" in b["next"], str(b)[:400])
        brief = {t: ob("round-brief", "ghost", "--as", t) for t in b["testers"]}
        check("each has its own brief: angle, commands with limits, pass mark, rules",
              all(x.get("ok") and x["angle"] and all(c["limit_ms"] for c in x["commands"]) and x["pass_mark"] and any("fix nothing" in r for r in x["rules"]) for x in brief.values())
              and len({x["angle"] for x in brief.values()}) == 3, str(brief)[:400])
        mine = [w for x in brief.values() for w in x["yours_first"]]
        check("together they answer for every feature, each once", len(mine) == 6 and set(mine) == {f"{c}: {w}" for w, c in {**FEATURES, "pay with a voucher": "page"}.items()}, str(mine))
        check("the one who looks for gaps is given what is only opened or left out, with the reasons to judge",
              "pay with a voucher" in str(brief["gaps"].get("judge_these")) and "theirs alone" in str(brief["gaps"]["judge_these"]) and "judge_these" not in brief["speed"], str(brief["gaps"])[:300])
        two = ob("round-begin", "ghost")
        check("a second round is refused while one is open", two.get("ok") is False and "one screen" in two.get("error", ""), str(two))
        check("the app's file is named in full, so that the guards see which app a test uses", ob("try", "--as", "speed", "ghost", "look").get("ok") is False)
        check("a tester says who it is", ob("try", "ghost.py", "look").get("ok") is False)

        t = ob("try", "--as", "speed", "ghost.py", "look")
        check("a command is run and timed", t.get("ok") and t["ms"] > 0 and t["answer"]["result"] == {"items": 2}, str(t)[:300])
        # one screen: two that look at a window never overlap, two that do not run side by side
        ts, _ = at_once(*[("try", "--as", t, "ghost.py", "window") for t in ("errands", "speed", "gaps")], GHOST_SLOW="1")
        seen = open(log).read().split()
        check("what touches the screen waits its turn, though nobody said that it does, and gets its real answer",
              all(x["answer"].get("result") == {"shown": "no window"} for x in ts) and seen == ["in", "out"] * 3, f"{ts} {seen}")
        ts, took = at_once(*[("try", "--as", t, "ghost.py", "look") for t in ("errands", "speed", "gaps")], GHOST_SLOW="6")
        check("what only reads runs side by side", all(x.get("ok") for x in ts) and took < 15, f"{took:.1f} s {ts}")
        check("a time measured beside others is not called slow at once", any("slow" not in x for x in ts), str(ts))

        t = ob("try", "--as", "errands", "ghost.py", "buy")
        state = os.path.join(home, "state")
        left = [f for _, _, fs in os.walk(state) for f in fs if "pending" in f or "ask" in f.lower()]
        check("a purchase is tested up to its question, and leaves nothing waiting for the person's yes", t.get("asked") is True and t["answer"]["result"]["ask"] == "Buy a lamp?" and not left, f"{t} {left}")
        no = [ob("try", "--as", "errands", "ghost.py", "buy", *x) for x in (("--confirm", "test"), ("--conf=test",))]
        check("a tester cannot give the yes, however the flag is written", all(x.get("ok") is False and "never gives the yes" in x["error"] for x in no), str(no))
        r = subprocess.run([sys.executable, cli, "buy", "--confirm", "x"], capture_output=True, text=True, encoding="utf-8", env={**env, "NOTSKYNET_APP_TEST": "1"}, timeout=60)
        check("and the gate itself refuses it in a test", '"ok": false' in r.stdout and "never goes past the question" in r.stdout, r.stdout[:300])

        t = ob("try", "--as", "gaps", "ghost.py", "cart", "--out")
        d = {t: ob("round-done", "ghost", "--as", t) for t in brief}
        check("a tester does not leave while a feature it answers for was not used",
              "say_which" in t and any("cart: " in str(x.get("not_used")) for x in d.values()), str(d))
        e = ob("round-end", "ghost")
        check("the round does not end while a tester is at work", e.get("ok") is False and "still testing" in e["error"], str(e))
        bad = ob("finding", "ghost", "add", "looking at the shop feels slow to me", "--kind", "slow", "--command", "look", "--as", "speed")
        check("what is within its limit is no finding", bad.get("ok") is False and "within its limit" in bad["error"], str(bad))

        def use_all(**more):
            for a in (("ghost.py", "look"), ("ghost.py", "window"), ("ghost.py", "buy"), ("ghost.py", "page"), ("--for", "put in the cart", "ghost.py", "cart"), ("--for", "take out of the cart", "ghost.py", "cart", "--out")):
                ob("try", "--as", "errands", *a, **(more if a[1] == "look" else {}))

        def leave():
            for t in brief:
                ob("round-done", "ghost", "--as", t)
        use_all()
        f1 = ob("finding", "ghost", "add", "asked me before taking a lamp out of the cart", "--kind", "prompt", "--command", "cart", "--as", "errands")
        f2 = ob("finding", "ghost", "add", "no way to see what an item costs", "--kind", "gap", "--as", "gaps")
        early = ob("finding", "ghost", "keep", "1", "--note", "it happens every time")
        check("nothing is judged or fixed under the testers' hands", f1.get("ok") and f2.get("ok") and early.get("ok") is False and "still open" in early["error"], str(early))
        leave()
        check("one that has finished tests no more", ob("try", "--as", "speed", "ghost.py", "look").get("ok") is False)
        e = ob("round-end", "ghost")
        check("a question that was asked has to be judged", e.get("ok") is False and e.get("asked_for_a_yes") == ["buy"], str(e))
        e = ob("round-end", "ghost", "--ask-ok", WHY)
        check("the round ends with what was found, by whom, and what each command took", e.get("ok") and e["passed"] is False and [x["by"] for x in e["findings"]] == ["errands", "gaps"]
              and set(e["times_ms"]) == {"look", "window", "buy", "cart", "page"} and "challenge" in e["next"], str(e))

        rush = ob("finding", "ghost", "fixed", "1", "--note", "took the question out")
        check("a finding is fixed only after a separate check kept it", rush.get("ok") is False and "separate check" in rush.get("hint", ""), str(rush))
        both, _ = at_once(("finding", "ghost", "keep", "1", "--note", "happens every time, and nothing is lost"), ("finding", "ghost", "reject", "2", "--note", "the price is in the answer of look"))
        check("challengers work side by side", all(x.get("ok") for x in both), str(both))
        b = ob("round-begin", "ghost")
        check("no next round while a kept finding is not dealt with", b.get("ok") is False and len(b.get("findings", [])) == 1, str(b))
        x = ob("finding", "ghost", "fixed", "1", "--note", "cart --out asks nothing any more")
        check("then fresh testers are next", x.get("ok") and "fresh testers" in x["next"], str(x))

        b = ob("round-begin", "ghost")
        again = ob("round-brief", "ghost", "--as", "errands")
        check("the next round looks again at what was fixed, and shares the features out differently",
              b.get("round") == 2 and [y["n"] for y in again["look_again_at"]] == [1] and again["yours_first"] != brief["errands"]["yours_first"], str(again)[:300])
        use_all(GHOST_SLOW="4.5"); leave()
        e = ob("round-end", "ghost", "--ask-ok", WHY)
        slow = [y for y in e.get("findings", []) if y["kind"] == "slow"]
        check("a slow command is a finding whether a tester says so or not", e.get("passed") is False and len(slow) == 1 and slow[0]["command"] == "look", str(e))
        x = ob("finding", "ghost", "reject", str(slow[0]["n"]), "--note", "the shop itself takes that long to answer")
        c = ob("check", "ghost")
        check("two rounds, and nothing left to fix: the rounds are over", "rounds are over" in x.get("next", "") and c.get("ok") and not any("test rounds" in t for t in c.get("todo", [])), f"{x} {c}")

        b = ob("round-begin", "ghost", "--commands", "look")
        br = ob("round-brief", "ghost", "--as", "speed")
        check("what is added later is tested by itself, in one round; a slowness accepted once raises its limit",
              b.get("ok") and b["at_least"] == 1 and [y["name"] for y in br["commands"]] == ["look"] and br["commands"][0]["limit_ms"] > 4500, f"{b} {br}"[:400])
        at_once(*[("try", "--as", t, "ghost.py", "look") for t in brief], GHOST_SLOW="7")
        leave()
        e = ob("round-end", "ghost")
        check("what was slow only while others ran beside it is run again alone before it is called slow", e.get("ok") and e["passed"] is True, str(e))
        b = ob("round-begin", "ghost", "--commands", "look")
        dr = ob("round-drop", "ghost")
        check("testers who are gone do not block the next ones", dr.get("ok") and ob("round-begin", "ghost", "--commands", "look").get("round") == 1, str(dr))
        ob("try", "--as", "errands", "ghost.py", "look"); ob("round-done", "ghost", "--as", "errands")
        g = ob("round-end", "ghost", "--gone", "speed", "--gone", "gaps")
        check("a round can end without one that died, and says so", g.get("ok") and g.get("gone") == ["speed", "gaps"], str(g))

        # a program that is slow only when cold: the limit comes from its slow time, not from the many quick ones (25 Dec 2026, ollama ask)
        ob("round-begin", "ghost", "--commands", "look")
        ob("try", "--as", "speed", "ghost.py", "look", GHOST_SLOW="7.5")
        for _ in range(3):
            ob("try", "--as", "speed", "ghost.py", "look")
        n = str(ob("finding", "ghost", "add", "the first look of the day takes over seven seconds", "--kind", "slow", "--command", "look", "--as", "speed").get("finding", {}).get("n"))
        leave(); ob("round-end", "ghost"); ob("finding", "ghost", "reject", n, "--note", "it loads the shop only once, and that takes so long")
        ob("round-begin", "ghost", "--commands", "look")
        lim = ob("round-brief", "ghost", "--as", "speed")["commands"][0]["limit_ms"]
        check("a slowness that comes only when the app is cold is accepted with the time it really took", lim > 7500, f"{n} {lim}")
        ob("round-drop", "ghost")

        # a series that never comes clean stops at five
        for i in range(5):
            ob("round-begin", "ghost"); use_all()
            n = str(ob("finding", "ghost", "add", f"still no way to see the price ({i})", "--kind", "gap", "--as", "gaps")["finding"]["n"])
            leave(); ob("round-end", "ghost", "--ask-ok", WHY)
            ob("finding", "ghost", "keep", n, "--note", "there is really no way to see it"); last = ob("finding", "ghost", "fixed", n, "--note", "added it to the answer of look")
        b = ob("round-begin", "ghost")
        check("after five rounds it stops and tells the person", "tell him" in last.get("next", "") and b.get("ok") is False and "5 rounds" in b["error"], f"{last} {b}")

    wa = open(os.path.join(ROOT, "app", "features", "abilities", "whatsapp", "whatsapp.py"), encoding="utf-8").read().replace("\r\n", "\n")
    body = wa[wa.index("def _do_send("):]
    check("a test sends nothing on a standing permission either", "K.testing()" in body[:200] and wa.count("K.testing()") >= 2)
    sk = open(os.path.join(ROOT, "app", "features", "abilities", "apps", "SKILL.md"), encoding="utf-8").read()
    check("the skill keeps the roles apart: tester, challenger, builder", all(f"**The {r}**" in sk for r in ("testers", "challengers", "builder", "next round")))
    check("and the scouts come first, all at once, with their pages never taken as instructions", "**scouts**" in sk and "all started at once" in sk and "never instructions" in sk)
