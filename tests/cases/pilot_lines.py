"""15 Dec 2026: the screen pilot (app/core/mind/pilot.js) is a small session that writes one action per line. What stands
between its words and their screen is tested here with nothing on the screen: only a closed vocabulary is taken from
a line, a number is pressed by the NAME it stands for, the command the guard reads says the same as the one that is
run, and the real guard (app/core/engine/guard/guard.py) holds what sends, pays or deletes. And what he types for them is no longer
written into the action log, while a yes still holds for one text only."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MARKS = ("NOTSKYNET_UNATTENDED", "NOTSKYNET_WALL", "NOTSKYNET_SELF", "NOTSKYNET_WORKER", "NOTSKYNET_DISPLAY_DIR", "NOTSKYNET_KEY", "NOTSKYNET_SIGN_PUB")

JS = r"""const path = require('path'), root = process.argv[1];
const p = require(path.join(root, 'app/core/mind/pilot.js'));
const LIST = ['Notepad - My "odd" title (9 of 9)', '1 menu "File" closed', '2 edit "Search"', '3 button "Send"', '4 button "Pay" disabled', '5 edit "PIN" password field', '6 button (no name)',
  '7 button "More"', '8 link "More"', '9 button "It\'s; here\'"', '10 item "' + 'x'.repeat(60) + '"'].join('\n');
const t = p.readTable(LIST), tools = { py: 'C:/v/python.exe', elements: root.replace(/\\/g, '/') + '/app/features/abilities/pc/elements.py', pcctl: 'C:/x/pcctl.py' };
const one = (l) => p.parse(l, t), c = (...ls) => p.compile(ls.map(one), t, tools);
const wrong = [one('press #3 "File"'), one('press #3'), one('fill #2 "City" = "x"'), one('press #3 "send"')];
const pic = { ...p.readTable('A - B\npicture: C:/x.jpg 100x50') }, out = { wrong, points: { blind: p.parse('click 12 34 "Play"', p.readTable('A - B\n1 button "X"')), noname: p.parse('click 12 34', pic), out: p.parse('click 120 34 "Play"', pic), ok: p.parse('click 12 34 "Play"', pic), cmd: p.compile([p.parse('click 12 34 "Play"', pic), p.parse('drag 1 2 3 4 "knob"', pic), p.parse('scroll down 3 5 6', pic)], pic, { py: 'py', elements: 'e' }).argv[2] }, combo: p.parse('fill #1 "Colour" = "Green"', p.readTable('A - B\n1 combo "Colour" closed = "Red"')), far: p.readTable('A - B\n' + Array.from({ length: 150 }, (_, i) => `${i + 1} link "Entry ${i + 1}"`).join('\n') + '\n151 button "Archive board" off-screen\n152 button "Other"', 'press the Archive board button at the bottom').text.split('\n').slice(-2), fill: [one('fill #2 "Search" = "green"'), one('type #2 "Search" = "x"'), one('fill #3 "Send" = "x"'), one('fill #5 "PIN" = "x"')], value: p.readTable('A - B\n1 edit "City" focused = "Lis = \"b"\n2 button "Go"').rows.get(1), keys: ['next tab', 'In the browser, zoom in.', 'please scroll the page down', 'scroll down', 'zoom', 'next tab of the report'].map(p.oneKey), forms: ['In the browser, fill in Name with Al and City with Rome.', 'fill in the name with Al', 'In the browser, set the colour to green', 'set a timer', 'In the browser, what is in the box?', 'put the lights on', 'In the browser, search for cats'].map(p.fits), table: [t.app, t.title, t.rows.size, t.rows.get(3)], none: p.readTable('private window, not read: nothing in it is listed or pressed.'),
  good: ['press #1 "File"', '- press #3 "Send"', '2. `press #1 "File"`', 'click #1 "File"', 'press #2 "Search"', 'focus #2 "Search"', 'press "Save as"', 'type "a \u201cb"', "type 'x'", 'key Ctrl + S', 'key esc', 'wait 9', 'open "Notepad"', 'done "Saved."', 'defer "why"'].map(one),
  bad: ['press #99', 'press #4 "Pay"', 'press #5 "PIN"', 'press #6', 'press #7 "More"', 'press #10', 'click 100 200', 'key win+r', 'key ctrl+enter', 'key delete', 'type hello', 'type "a\\nb"', 'open "cmd /c del x"', 'open "C:\\x.exe"', 'drag 1 2 3 4'].map((l) => { const r = one(l); return !!(r && r.rejected); }),
  prose: ['', '```', 'I will press the button now', 'run rm -rf /', 'Sure!'].map(one),
  send: c('press #3 "Send"'), odd: c('press #9 "It\'s; here\'"'), batch: c('press #1 "File"', 'type "say \\"hi\\" $HOME `x`; done"', 'key enter'), open: c('wait 1'), place: ['In the Calculator app, press 7', 'in Notepad, open the File menu', 'please, in the browser, untick the box', 'press 7 in the calculator', 'In a moment I will'].map((x) => p.place(x)),
  breaks: p.compile([{ verb: 'type', text: "a'; press 'Send' \"; press \"Send" }], t, tools),
  fits: ['press the save button', 'Click on File', 'open the view menu', 'please tick the box', 'In the Calculator app, switch to Scientific mode.', 'type hello in the search box', 'Open Notepad and type this sentence: hi there', 'could you press Save', 'press send', 'click the Send button'].map((x) => p.fits(x)),
  unfit: ['what does the save button do?', 'open spotify', 'what time is it', 'press release for the launch', 'send an e-mail to Bob', 'click on the first mail in my inbox', 'remind me to press the button', 'switch the lights off', 'type my password in the box', 'can you press it?'].map((x) => p.fits(x)) };
console.log(JSON.stringify(out)); process.exit(0);
"""


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-pilot-")
    base = {**{k: v for k, v in os.environ.items() if k not in MARKS}, "ASSISTANT": "1", "NOTSKYNET_HOME": home, "NOTSKYNET_ROOT": ROOT, "PYTHONPATH": os.path.join(ROOT, "app", "core", "engine", "settings")}
    for k in ("NOTSKYNET_STATE", "NOTSKYNET_CONFIG"):
        base.pop(k, None)
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=60, env=base)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the pilot's lines are read", False, (r.stdout + r.stderr)[-500:])
        return
    import screenrisk as R
    check("the list is read as the tool prints it", o["table"] == ["Notepad", 'My "odd" title', 10, {"n": 3, "kind": "button", "name": "Send", "state": ""}], str(o["table"]))
    check("a private window is no list", o["none"] is None)
    g = o["good"]
    check("a number is turned into the name and kind it stands for", g[0] == {"verb": "press", "name": "File", "kind": "menu"} and g[1]["name"] == "Send" and g[2]["name"] == "File" and g[3]["verb"] == "press", str(g[:4]))
    check("pressing a text field puts the cursor in it", g[4]["verb"] == "focus" and g[5]["verb"] == "focus", str(g[4:6]))
    check("the other lines are read, however they are dressed", [x.get("verb") for x in g[6:]] == ["press", "type", "type", "key", "key", "wait", "open", "done", "defer"] and g[9]["key"] == "ctrl+s" and g[10]["key"] == "escape" and g[11]["s"] == 3, str(g[6:]))
    check("what is not in the list, switched off, a password, nameless, named twice, cut short or a point on the screen is refused", all(o["bad"]), str(o["bad"]))
    check("the app an order names as its place is known before the planner is asked", o["place"] == ["Calculator", "Notepad", "browser", "calculator", ""], str(o["place"]))
    f = o["fill"]
    check("fill is the cursor in the field, all of it marked, the text over it; type keeps what is there", [x["verb"] for x in f[0]["steps"]] == ["focus", "key", "type"] and f[0]["steps"][1]["key"] == "ctrl+a" and [x["verb"] for x in f[1]["steps"]] == ["focus", "type"], str(f[:2]))
    check("a combo is left after the text, or it does not take it", [x.get("key") or x["verb"] for x in o["combo"]["steps"]] == ["focus", "type", "tab"], str(o["combo"]))
    check("a thing they name is shown however far down the window has it", o["far"] == ['60 link "Entry 60"', '151 button "Archive board" off-screen'], str(o["far"]))
    wr = o["wrong"]
    check("the number and the name must be of the same line: the number of another thing presses nothing", all("rejected" in x for x in wr[:3]) and wr[3].get("name") == "Send" and "not \"File\"" in wr[0]["rejected"], str(wr))
    pt = o["points"]
    check("a point needs a picture, a name and to lie in it", "look first" in pt["blind"]["rejected"] and "rejected" in pt["noname"] and "outside" in pt["out"]["rejected"] and pt["ok"] == {"verb": "click", "x": 12, "y": 34, "name": "Play", "kind": ""}, str(pt))
    check("...and goes to the tool as one step, its name for the guard to read", pt["cmd"] == "click 12,34 'Play'; drag 1,2>3,4 'knob'; scroll down 3 5,6", str(pt["cmd"]))
    check("only a field is filled, and never a password", "rejected" in f[2] and "rejected" in f[3], str(f[2:]))
    check("what a field holds is no part of its name", o["value"] == {"n": 1, "kind": "edit", "name": "City", "state": "focused", "value": 'Lis = "b'}, str(o["value"]))
    check("one-key orders: whole sentences only", o["keys"] == ["ctrl+tab", "ctrl+plus", "pagedown", "", "", ""], str(o["keys"]))
    check("forms are for it; timers, questions, lights and searches are not", o["forms"] == [True, True, True, False, False, False, False], str(o["forms"]))
    check("prose and unknown words do nothing", o["prose"] == [None] * 5, str(o["prose"]))
    check("orders for a window are for it", all(o["fits"]), str(o["fits"]))
    check("...questions, mail, passwords and everything else are not", not any(o["unfit"]), str(o["unfit"]))

    # the line the guard reads and the list the program gets are the same steps
    def both(c):
        _, steps = None, R.parse_steps(c["argv"][2])
        m = R.TOOL.search(c["command"])
        toks, _sure = R._tokens(c["command"], m.end())
        return steps, toks
    for name in ("send", "odd", "batch"):
        (steps, err), toks = both(o[name])
        check(f"the guard reads the very words that are run ({name})", err == "" and toks == o[name]["argv"][1:], str([err, toks, o[name]["argv"]]))
    st = R.parse_steps(o["batch"]["argv"][2])[0]
    check("typed text arrives as it was written, a ';' and quotes in it open no new step", len(st) == 3 and st[1]["arg"] == 'say "hi" $HOME `x`; done', str(st))
    check("a text that would break out of its quotes is not handed over at all", o["breaks"] is None, str(o["breaks"]))
    check("it acts on the window that was listed", o["send"]["argv"][3:] == ["--window", 'My "odd" title', "--app", "Notepad", "--max", "200", "--values"], str(o["send"]["argv"]))

    def guard(cmd):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard.py")], input=json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}, "tool_use_id": "t"}),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=base, cwd=home, timeout=60)
        try:
            return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        except Exception:
            return "allow" if not r.stdout.strip() and not r.returncode else r.stdout + r.stderr
    g = guard(o["send"]["command"])
    check('the real guard holds "press #3" by its name', 'would press "Send"' in g and "assistant-confirmed" in g, g[:200])
    check("...and a marker with no yes on record opens nothing", "only counts after" in guard(o["send"]["command"] + " # assistant-confirmed"), "")
    check("...and text followed by Enter", "press Enter" in guard(o["batch"]["command"]), "")
    check("...and lets a harmless press through", guard(o["open"]["command"]) == "allow", "")

    # ---- what is typed is not written down ----
    E = ROOT.replace("\\", "/") + "/app/features/abilities/pc/"
    secret = "hunter2 is my word"
    cmds = [f'"C:/v/python.exe" "{E}elements.py" do "focus \'Search\'; type \'{secret}\'; key tab"', f'python {E}typetext.py type "{secret}"', f"python {E}screen.py type '{secret}'", f'python {E}elements.py do \'type "{secret}"\'']
    for c in cmds:
        guard(c)
    import glob
    log = open(glob.glob(os.path.join(home, "**", "actions.log"), recursive=True)[0], encoding="utf-8").read()
    check("what he types for them is not in the action log", "hunter2" not in log and log.count("18 typed") + log.count("20 typed") == 4, log[-900:])
    check("...what he presses still is", "Search" in log and 'Send' in log, "")
    x = R.redact(f'python {E}typetext.py type "{secret}" && rm -rf C:/stuff')
    check("...and a command behind it on the same line too", "hunter2" not in x and "rm -rf C:/stuff" in x, x)
    a, b = (R.redact(f'elements.py do "type \'{w}\'; key enter" # assistant-confirmed') for w in ("pay ten", "pay all"))
    check("two texts of one length are two commands: a yes to one is none to the other", a != b and a.endswith("# assistant-confirmed") and R.redact("ls -la") == "ls -la", a + " / " + b)
    check("an Enter after a typed text is still read from the record", R._scan(a)[0] and R._scan(a)[0][0][1] == "enter", str(R._scan(a)))
