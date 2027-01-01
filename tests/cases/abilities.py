"""21 Nov 2026: abilities. Everything optional Assistant can do is a folder with an ability.json, shipped in abilities/ or
written by him in his brain (brain/abilities, which wins by name). Settings switch them on and off; only enabled ones
reach the instructions, the skills, the instant commands and the nudges."""
import json, os, subprocess, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

JS = r"""
const fs = require('fs'), path = require('path');
process.env.NOTSKYNET_HOME = process.argv[1];
const A = require('./app/core/engine/plugs/abilities'), P = require('./app/core/engine/settings/paths');
const out = {};
const names = () => A.enabled().map((a) => a.name);
out.shipped = A.list().map((a) => a.name);
out.gone = A.list().flatMap((a) => (a.manifest.tools || []).filter((t) => !fs.existsSync(path.join(a.dir, t))));
out.defaults = names();
out.quotes = !!A.tool('news.py') && A.tool('news.py').includes(path.join('app', 'features', 'abilities', 'web'));
out.unknown = A.tool('../evil.py') === null && A.tool('nothing.py') === null;
out.block = A.promptBlock();
// switch one off, one on
fs.mkdirSync(P.CONFIG, { recursive: true });
fs.writeFileSync(P.SETTINGS, JSON.stringify({ abilities: { web: false } }));
out.afterSettings = names();
out.quotesOff = A.tool('news.py') === null;
// one of his own, overriding nothing, with a nudge and a skill; and his own version of a shipped one
const own = path.join(P.BRAIN, 'abilities', 'garden');
fs.mkdirSync(own, { recursive: true });
fs.writeFileSync(path.join(own, 'water.py'), 'print("Water the tomatoes.")');
fs.writeFileSync(path.join(own, 'SKILL.md'), '---\nname: garden\ndescription: the garden\n---\n');
fs.writeFileSync(path.join(own, 'ability.json'), JSON.stringify({ name: 'garden', tools: ['water.py'], usage: ['- Garden: PY {DIR}/water.py'], skill: 'SKILL.md', default: true,
  nudges: [{ run: ['water.py'], every: 60, hours: [7, 9] }] }));
const mine = path.join(P.BRAIN, 'abilities', 'weather');
fs.mkdirSync(mine, { recursive: true });
fs.writeFileSync(path.join(mine, 'weather.py'), 'print("mine")');
fs.writeFileSync(path.join(mine, 'ability.json'), JSON.stringify({ name: 'weather', tools: ['weather.py'], usage: ['- My weather'], default: true }));
out.own = A.get('garden') && A.get('garden').own;
out.ownWins = A.tool('weather.py') === path.join(mine, 'weather.py');
out.ownUsage = A.promptBlock().includes('- Garden: PY ' + own.split(path.sep).join('/') + '/water.py') && A.promptBlock().includes('- My weather');
out.skills = A.allSkills().map((s) => s.name);
out.nudges = A.nudges().map((n) => [n.ability, path.basename(n.run[0]), n.hours]);
console.log(JSON.stringify(out));
"""


def run(check):
    with tempfile.TemporaryDirectory() as home:
        r = subprocess.run(["node", "-e", JS, home], capture_output=True, text=True, cwd=ROOT, encoding="utf-8")
        try:
            o = json.loads(r.stdout)
        except Exception:
            check("abilities checks ran", False, (r.stderr or r.stdout)[-300:])
            return
        check("the product ships the basic abilities and a few that anyone may want: the rest are each person's own",
              set(o["shipped"]) == {"apps", "pc", "web", "weather", "trains", "spotify", "vscode", "whatsapp", "match", "connect"}, str(o["shipped"]))
        check("every tool an ability names is there", o["gone"] == [], str(o["gone"]))
        # (Spotify and VS Code only where they are installed, trains only in Switzerland: abilities_on_and_off.py)
        check("the basic abilities and the weather are on by default, WhatsApp is not", [n for n in o["defaults"] if n not in ("spotify", "vscode")] == ["apps", "connect", "match", "pc", "weather", "web"], str(o["defaults"]))
        check("a tool is found by file name, only plain names", o["quotes"] and o["unknown"], str(o))
        check("the instructions list what enabled abilities offer", "ABILITIES" in o["block"] and "news.py" in o["block"] and "pcctl.py" in o["block"], o["block"][:200])
        # 14 Dec 2026, two weeks of sessions: 87% of tool steps carried one tool, and 98 times a Chrome step was followed
        # by another Chrome step, each costing a second or two. The browser row names the tool that takes them together.
        row = next((l for l in o["block"].splitlines() if l.startswith("- Chrome:")), "")
        check("the browser row says that known steps in a row go in one browser_batch call, by the tool's exact name",
              "one browser_batch call (mcp__claude-in-chrome__browser_batch)" in row and "not one call each" in row, row[:200])
        check("settings switch abilities on and off", "web" not in o["afterSettings"] and o["quotesOff"], str(o["afterSettings"]))
        check("his own abilities live in his brain and win by name", o["own"] and o["ownWins"] and o["ownUsage"], str(o))
        check("skills come from enabled abilities too", "garden" in o["skills"], str(o["skills"]))
        check("an ability can ask to be heard now and then", ["garden", "water.py", [7, 9]] in o["nudges"], str(o["nudges"]))
