"""22 Dec 2026, code review, phase two: what stopped someone who is not technical from getting to the first word. The
speech model came silently after "Done"; that a free Claude account does not work was learnt at the sign-in; 11 GB was
announced, not asked about; the long part was one line; the name, the sign-in and a service's key each took a terminal
or a JSON file.
25 Dec 2026: the settings window those three were put in is gone. The sign-in is a word in Settings, on the brain's
screen. The name is set by telling the assistant. A key is never typed through the app: it goes in the keys file by
their own hand (models_are_named_in_the_file.py)."""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
read = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8-sig").read()

SIGN = r"""
(() => {
const ROOT = process.argv[1], out = {};
const { EventEmitter } = require('events');
const world = (answers, extra = {}) => {
  const did = [], said = []; let n = 0;
  const J = Object.assign(new EventEmitter(), { harness: { signIn: { to: 'Halden', run: 'halden login', needs: 'a paid plan' }, signedIn: (cb) => cb(answers[Math.min(n++, answers.length - 1)]) },
    messages: [], onMessage(t) { this.messages.push(t); }, send: (m) => did.push('sent ' + m.t), log() {}, restartHarness: (w) => did.push('restart'), ...extra });
  require(ROOT + '/app/features/models/signin.js')(J, { every: 5, for: 200, open: (r) => did.push('open ' + r) });
  J.on('signin:changed', () => said.push(J.signin.state().yes));
  return { said, did, J };
};
const rest = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  let w = world([false]); out.first = w.J.signin.state(); w.J.signin.look(); w.J.signin.look(); out.look = [w.said, w.did, w.J.signin.state()];
  w = world([false, false, true]); w.J.signin.open(); await rest(80); out.open = [w.said, w.did];
  w = world([true]); w.J.signin.open(); await rest(30); out.already = [w.said, w.did];
  w = world([false, true], { awakenWaits: () => true }); w.J.signin.open(); await rest(60); out.meeting = [w.said, w.did];
  w = world([false], { harness: { signIn: undefined } }); w.J.signin.open(); out.none = [w.said, w.did, w.J.signin.state()];
  w = world([true, false]); w.J.signin.look(); w.J.emit('harness:switched'); out.moved = w.said;
  out.messages = w.J.messages;
  console.log(JSON.stringify(out)); process.exit(0);
})();
})();
"""


def node(js):
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=ROOT)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"err": (r.stderr or r.stdout)[-400:]}


def progress(tmp):
    """the installer's own two functions, on a log as uv writes it"""
    ins = read("install.ps1")
    p = ins[ins.index("$script:far = 0"):ins.index("# Everything written here is kept")]
    f = ins[ins.index("function Fetched {"):ins.index("# uv, waited for")]
    log = os.path.join(tmp, "uv.log")
    ps = os.path.join(tmp, "p.ps1")
    open(ps, "w", encoding="utf-8-sig").write(f"""{p}
$uvLog = '{log}'; $downloads = @()
{f}
Set-Content $uvLog "Resolved 3 packages`nDownloading numpy (10.0MiB)`nDownloading scipy (30.0MiB)`nDownloading tiny (512.0KiB)"; Fetched
Add-Content $uvLog " Downloaded numpy"; Fetched; Fetched
Add-Content $uvLog "Downloading cublas (1.0GiB)"; Fetched
Add-Content $uvLog " Downloaded scipy`n Downloaded tiny`n Downloaded cublas"; Fetched
Progress 100 'the end'
""")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps], capture_output=True, text=True, timeout=60)
    return [l.strip() for l in r.stdout.splitlines() if l.strip()], r.stderr


def options(tmp):
    """what the installer's lists of options reach a program as, on each kind of PC"""
    ins = read("install.ps1")
    line = lambda name: next(l.strip() for l in ins.splitlines() if l.strip().startswith(f"${name} = "))
    ps = os.path.join(tmp, "o.ps1")
    open(ps, "w", encoding="utf-8-sig").write("function Got { $args -join ' ' }\nforeach ($gpu in $true, $false) { foreach ($needVenv in $true, $false) {\n" + "\n".join(line(n) for n in ("speechArgs", "how", "card")) + "\n\"[$(Got @speechArgs)] [$(Got @how @card)]\" } }\n")
    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps], capture_output=True, text=True, timeout=60)
    return [l.strip() for l in r.stdout.splitlines() if l.strip()], r.stderr


def run(check):
    ins = read("install.ps1")
    asks = ins.index("What this takes: about")
    check("what it takes is said before anything is fetched or asked", asks < ins.index("What should he think with?") and asks < ins.index('Say "4. Installing'), "")
    check("...and that a free Claude account does not work, in the installer, the window and the README", all("free Claude account does not work" in t or "free account does not work" in t for t in (ins, read("setup", "Setup.cs").replace('" +\n                       "', ""), read("README.md"))) , "")
    check("the speech model is fetched before the installer is done", ins.index("$speechTool @speechArgs 2>") < ins.index('Say "Done in'), "")
    check("the natural voice's 11 GB is a question when someone is there, and never when nobody is", re.search(r"elseif \(\$attended .*?Read-Host \"  Your graphics card", ins, re.S) is not None and "NOTSKYNET_INSTALL_VOICE" in read("setup", "Setup.cs"), "")

    sys.path[:0] = [os.path.join(ROOT, "app", "features", "ears"), os.path.join(ROOT, "app", "core", "engine", "settings")]
    import speechmodel as S
    check("the big model and the small one with a card, the small one without", S.wanted(True) == [S.BIG, S.SMALL] and S.wanted(False) == [S.SMALL], "")
    check("a size the person chose is the one fetched; a service that hears needs none", S.wanted(True, "whisper:medium") == ["medium", S.SMALL] and S.wanted(True, "openai:whisper-1") == [], "")
    lis = read("app", "features", "ears", "listener.py")
    check("the listener loads the same ones", "GPU_MODEL = speechmodel.BIG" in lis and "WHISPER_MODEL = speechmodel.SMALL" in lis, "")

    o = node(SIGN)
    if "err" in o:
        check("the sign-in button's side ran", False, o["err"])
    else:
        check("Settings is told whether they are signed in, once and not at every look, and looking opens nothing", o["first"] == {"can": True, "needs": "a paid plan", "yes": None}
              and o["look"] == [[False], [], {"can": True, "needs": "a paid plan", "yes": False}], str((o["first"], o["look"])))
        check("the word opens the sign-in, waits for it, and starts its session again", o["open"] == [[False, True], ["open halden login", "restart"]], str(o["open"]))
        check("...signed in already: nothing is opened", o["already"] == [[True], []], str(o["already"]))
        check("...before their first meeting the session is started by that, not twice", o["meeting"] == [[False, True], ["open halden login"]], str(o["meeting"]))
        check("...where what it thinks with has no sign-in, there is none to open", o["none"] == [[], [], {"can": False, "needs": "", "yes": None}], str(o["none"]))
        check("...moved to something else to think with, it is looked at again", o["moved"] == [True, False], str(o["moved"]))
        check("no window sends it a message, and it sends none: the desk of Settings asks it", o["messages"] == [], str(o["messages"]))


    desk, page = read("app", "core", "engine", "settings", "settingsdesk.js"), read("app", "features", "screen", "os", "web", "settings.js")
    check("the sign-in is a word in Settings, shown only while they are not signed in, and the desk hands it to the part that opens it",
          "door('Sign in', () => { signing = true; press('signin'); })" in page and "t.signed === 'no'" in page and "J.signin.open(); return '';" in desk and "if (J.signin) J.signin.look();" in desk, "")
    check("...and the top of the window says it, with a word that leads there", "list.push(['thinking', `${v.name} is not signed in, so it cannot answer`" in page, "")
    ear, meet = read("app", "features", "ears", "ear.js"), read("starter", "brain", "skills", "first-awakening", "SKILL.md")
    check("its name is set by telling it, with the one tool for that, and the listener follows", "J.onMessage('name'" not in ear and 'wakesetup.py --name "THE NAME"' in meet and "his name was changed; the listener is started again" in ear, "")

    if os.name == "nt":
        with tempfile.TemporaryDirectory() as tmp:
            lines, err = progress(tmp)
            opts, oerr = options(tmp)
        check("each option reaches its program whole (a list of one was passed letter by letter: the big speech model was never asked for)",
              opts == ["[--card] [--python 3.12 --group gpu]", "[--card] [--inexact --group gpu]", "[] [--python 3.12]", "[] [--inexact]"], f"{opts} {oerr[-200:]}")
        far = [int(re.match(r"\[\s*(\d+)%\]", l).group(1)) for l in lines if re.match(r"\[\s*\d+%\]", l)]
        check("the long part says how far it is, in between too, never back, and 100 only at the end", far == [5, 17, 55, 99], f"{lines} {err[-200:]}")
