"""25 Dec 2026, their order: learnt tools asked before playing, opening and marking ("these safety checks are annoying"),
and the builder's check only looked whether a file had a gate somewhere. It now reads each command's own function: one that
sends, posts, buys, installs or deletes for good must take their yes; one that plays, shows, reads or sets a mark only they
see must not ask every time. One named thing to the recycle bin needs no question when its description says where it goes.
A made-up tool is read here, never run: nothing is opened."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

TOOL = r'''
import appkit as K
app = K.App("demo", process="demo.exe")
cli = K.Cli(app, __file__)
gate = K.Confirm("demo")


def _two_steps(a, do):
    if a.confirm:
        return gate.take(a.confirm, do=do)
    return gate.prepare({"do": do}, ask=f"{do}?")


@cli.command("send", "send a note to a person")
def send(a):
    K.press(a.button)
    return {"sent": True}


@cli.command("post", "post it for others to see: asks first")
def post(a):
    if a.confirm:
        what = gate.take(a.confirm, do="post")
        return {"posted": what}
    return gate.prepare({"do": "post"}, ask="Post it?")


@cli.command("forward", "forward a note: asks first")
def forward(a):
    return {"forwarded": _two_steps(a, "forward")}


@cli.command("play", "play a song")
def play(a):
    if not a.confirm:
        return gate.prepare({"do": "play"}, ask="Play it?")
    gate.take(a.confirm, do="play")
    return {"playing": True}


@cli.command("pause", "hold it")
def pause(a):
    what = _two_steps(a, "pause")
    return {"paused": what}


@cli.command("open", "open one of their notes; asks which when two fit")
def open_(a):
    hits = K.find(a.words)
    if len(hits) > 1:
        if not a.confirm:
            return gate.prepare({"do": "open", "which": hits}, ask="Which one?")
        gate.take(a.confirm, do="open")
    return {"opened": hits[0]}


@cli.command("show", "show a note")
def show(a):
    w = gate.take(a.confirm, do="show") if a.confirm else None
    if not w:
        return gate.prepare({"do": "show"}, ask="Show it?")
    return {"shown": True}


@cli.command("list", "their notes", safe=True, example=[])
def list_(a):
    return {"notes": []}


@cli.command("delete", "put one named note in the recycle bin (no question); several: asks once")
def delete(a):
    if len(a.names) > 1:
        if not a.confirm:
            return gate.prepare({"do": "delete", "names": a.names}, ask=f"Put {len(a.names)} notes in the recycle bin?")
        gate.take(a.confirm, do="delete")
    K.to_bin(a.names)
    return {"in_recycle_bin": a.names}


@cli.command("remove", "delete a note for good")
def remove(a):
    K.wipe(a.name)
    return {"gone": a.name}


@cli.command("remove-tag", "take a tag off a note (`add-tag` puts it back)")
def remove_tag(a):
    return {"removed": a.tag}


@cli.command("clear", "clear the search box")
def clear(a):
    return {"cleared": True}


@cli.command("empty", "empty the list of old notes: for good")
def empty(a):
    return {"emptied": True}


@cli.command("buy", "put it in the cart and open the checkout at once: paying is theirs")
def buy(a):
    return {"checkout": "open"}


@cli.command("open-torrent", "open a magnet link")
def open_torrent(a):
    return {"opened": a.link}


if __name__ == "__main__":
    cli.run()
'''

READ = r"""
import glob, importlib.util, json, os, sys
spec = importlib.util.spec_from_file_location("onboard", sys.argv[1]); O = importlib.util.module_from_spec(spec); spec.loader.exec_module(O)
src = open(sys.argv[2], encoding="utf-8").read()
problems, todo = [], []
O._ask_problems(src, problems, todo)
shipped = {}
for d in sorted(glob.glob(os.path.join(sys.argv[3], "*"))):
    try:
        tools = json.load(open(os.path.join(d, "ability.json"), encoding="utf-8-sig")).get("tools") or []
    except (OSError, ValueError):
        continue
    if tools and os.path.isfile(os.path.join(d, tools[0])) and any(O._asking(open(os.path.join(d, tools[0]), encoding="utf-8").read())):
        shipped[os.path.basename(d)] = O._asking(open(os.path.join(d, tools[0]), encoding="utf-8").read())
bare = src.replace('gate = K.Confirm("demo")', "gate = None")
print(json.dumps({"asking": O._asking(src), "problems": problems, "todo": todo, "old": O._acting_unguarded(src), "shipped": shipped, "broken": O._asking("def (:")[0], "no gate": O._asking(bare),
                  "rules": [O._ask_rule(n, s) for n, s in (("send-file", ""), ("delete", "put it in the recycle bin"), ("delete", "delete it"), ("delete", "to the recycle bin; with --for-good it asks, for it cannot be put back"),
                            ("clear", "clear the clipboard"), ("install", "opens the store's own window: the last click is theirs"), ("start-with", ""), ("starter", ""), ("mark-read", ""), ("unmute-mic", ""), ("add-torrent", ""), ("rename", ""))],
                  "repair": [("never add a question to a must-not-ask command" in open(sys.argv[1], encoding="utf-8").read()), "never remove or loosen a confirmation" in open(sys.argv[1], encoding="utf-8").read()]}))
"""


def run(check):
    with tempfile.TemporaryDirectory() as home:
        tool = os.path.join(home, "demo.py")
        with open(tool, "w", encoding="utf-8") as f:
            f.write(TOOL)
        env = dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_APP_TEST="1", PYTHONPATH=os.path.join(ROOT, "app", "core", "engine", "settings"), PYTHONUTF8="1")
        r = subprocess.run([sys.executable, "-c", READ, os.path.join(ROOT, "app", "features", "abilities", "apps", "onboard.py"), tool, os.path.join(ROOT, "app", "features", "abilities")], capture_output=True, text=True, encoding="utf-8", timeout=90, env=env)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return check("the builder's check reads each command", False, r.stdout[-300:] + r.stderr[-900:])
    unguarded, always, unsure = o["asking"]
    check("a made-up tool: a send that does not ask is a problem though another command of the file does; so is a delete for good, an emptying for good and a torrent opened unasked",
          sorted(unguarded) == ["empty", "open-torrent", "remove", "send"] and o["old"] == unguarded and any("send" in p and "his yes" in p for p in o["problems"]), str(o["asking"]) + str(o["problems"])[:400])
    check("...a post and a forward that take their yes, in the function or in a helper it calls, pass", not {"post", "forward"} & set(unguarded), str(unguarded))
    check("a play that always asks is flagged, also when the question is in a helper", sorted(always) == ["pause", "play"] and any("play" in p and "must not" in p for p in o["problems"]) and len(o["problems"]) == 2, str([always, o["problems"]])[:600])
    check("...an open that asks only which one of two passes, and one that cannot be told simply is a line to look at, not a problem", "open" not in always + unsure and unsure == ["show"] and len(o["todo"]) == 1 and "show" in o["todo"][0], str([always, unsure, o["todo"]]))
    check("a delete that puts one thing in the recycle bin and asks only for several passes; so do a tag taken off, a box cleared and a cart whose paying is theirs",
          not {"delete", "remove-tag", "clear", "buy", "list"} & set(unguarded + always + unsure), str(o["asking"]))
    check("what a description declares tells \"to the bin\" from \"for good\", and whose the last step is", o["rules"] == ["ask", "", "ask", "ask", "", "", "free", "", "free", "free", "ask", ""], str(o["rules"]))
    check("a tool that cannot be read as code, or has no gate at all, does not pass by that", o["broken"] == [] and sorted(o["no gate"][0]) == ["empty", "forward", "open-torrent", "post", "remove", "send"], str([o["broken"], o["no gate"]]))
    check("none of the abilities shipped with the product is a problem by the new rule", o["shipped"] == {}, str(o["shipped"]))
    check("a repair is told the rule both ways: never loosen a must-ask, never add a question to a must-not-ask", o["repair"] == [True, False], str(o["repair"]))
