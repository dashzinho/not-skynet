"""30 Dec 2026: "volume down, please" went to the mind, for the comma in front of the please; "dock, Claude, Desktop" for the
commas in the name; and somebody who asked for something new right after a question of his met silence. All made up."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""const I = require('./app/core/mind/intents.js'), s = (t) => JSON.stringify(I.localIntent(t));
const same = ['volume down', 'mute yourself', 'unmute yourself', 'show me the brain', 'hide the brain', 'next song', 'low power mode', 'what time is it'].map((t) => [t, s(t + '.'), s(t + ', please.')]);
console.log(JSON.stringify({ same, name: [s('Dock Claude Desktop.'), s('Dock, Claude, Desktop.')] })); process.exit(0);"""


def run(check):
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as home:
        r = subprocess.run(["node", "-e", JS], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60, env=dict(os.environ, NOTSKYNET_HOME=home, NOTSKYNET_ROOT=ROOT))
    o = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 and r.stdout.strip() else {}
    check("a please behind a comma changes no command", bool(o) and all(a != "null" and a == b for _, a, b in o["same"]), r.stderr[-300:] or str(o.get("same"))[:500])
    check("a name said with a pause in it is that name", bool(o) and "claude" in o["name"][0] and o["name"][0] == o["name"][1], str(o.get("name")))
