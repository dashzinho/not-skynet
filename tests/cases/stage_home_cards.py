"""5 Dec 2026: the markets card shows up to four quotes (crypto such as "Bitcoin USD $43,909" too), and a prefetch job
with "home": "<title>" puts its own card on the home screen, one row per output line, cells split by " | "."""
import json, os, subprocess, tempfile

from cases.stage_space import on_screen

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    d = tempfile.mkdtemp(prefix="assistant-home-cards-")
    js = r"""const path = require('path'), D = process.argv[1];
const cache = { markets: { at: Date.now(), say: 'S&P 500 7,297 (-1.47%); NASDAQ Composite 24,187 (-2.37%); Bitcoin USD $43,909 (-13.95%).' },
  pos: { at: Date.now(), out: 'XYZUSDT | Long | 100 | 80 | 20.0% | -$5.00\r\nDisplay page written: x.html\r\n' },
  old: { at: Date.now() - 10 * 3600e3, out: 'A | B' } };
const jobs = [{ key: 'markets' }, { key: 'pos', every: 5, home: 'Positions', cols: ['Sym', 'Side'] }, { key: 'old', every: 5, home: 'Old' }, { key: 'plain' }];
const J = { P: { data: (f) => path.join(D, f) }, prefetch: { read: (k) => cache[k] || null, jobs: () => jobs }, route: () => {} };
require('./app/features/screen/home.js')(J); console.log(JSON.stringify(J.home.state()));"""
    r = subprocess.run(["node", "-e", js, d], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("home loads", False, r.stderr[-300:]); return
    m = o["markets"] or []
    check("three quotes, bitcoin included", [x["name"] for x in m] == ["S&P 500", "NASDAQ", "Bitcoin"], str(m))
    check("bitcoin's price and change", m[-1:] and m[-1]["value"] == "$43,909" and m[-1]["change"] == "-13.95%", str(m))
    c = o.get("cards") or []
    check("a job's own card, without the display line, stale ones left out", len(c) == 1 and c[0]["title"] == "Positions"
          and c[0]["rows"] == [["XYZUSDT", "Long", "100", "80", "20.0%", "-$5.00"]] and c[0]["cols"] == ["Sym", "Side"], str(c))
    s = on_screen("""tell({ t: 'home', h: { cards: [...%s, { title: 'Short', cols: ['A', 'B', 'C'], rows: [['1', '+2%%'], ['4', '5', '6']] }] } });
      out.cards = $('home').children.map((c) => { const t = c.all('div').find((d) => d.className === 'tbl'); return [c.all('h2')[0].textContent, t.style.gridTemplateColumns, t.children.map((x) => x.textContent), t.children.map((x) => x.className)]; });""" % json.dumps(c))
    a, b = s.get("cards") or [["", "", [], []]] * 2
    check("the screen draws the cards, a loss marked as one", a[0] == "Positions" and a[2][6:] == c[0]["rows"][0] and a[3][-1] == "down", str(s))
    check("a card with columns is a table: each heading over its own column, short rows filled out",
          a[1] == "repeat(6,auto)" and a[2][:6] == ["Sym", "Side", "", "", "", ""] and b[1] == "repeat(3,auto)" and b[2] == ["A", "B", "C", "1", "+2%", "", "4", "5", "6"]
          and ".tbl { display: grid;" in open(os.path.join(ROOT, "app", "features", "screen", "os", "web", "look.css"), encoding="utf-8").read(), str(s))
