"""He decides himself what is worth a look when they come in, looks at it beside the conversation (features/presence/lookaround.js,
mind/side.js) and tells it as the next thing of the same talk, with what he makes of it (features/presence/catchup.js, presence.js)."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const fs = require('fs'), os = require('os'), path = require('path'), EV = require('events'), R = process.argv[1], out = {};
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'look-')), real = Date.now; let skip = 0; Date.now = () => real() + skip;
const P = { data: (...a) => path.join(tmp, ...a), fwd: (p) => p.replace(/\\/g, '/'), readObject: (f) => { try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch { return null; } }, writeJson: (f, v) => fs.writeFileSync(f, JSON.stringify(v)), person: () => ({ he: 'they', him: 'them', his: 'their', is: 'are' }) };
const J = Object.assign(new EV(), { P, settings: {}, logs: [], log(t) { this.logs.push(t); }, delivered: [], turn: { deliver: (...a) => J.delivered.push(a) }, s: {}, over: false, meter: { over: () => J.over, record() {} }, runs: [],
  writeRoutinePrompt: () => 'x', harness: { id: 'x', side: (o) => { J.runs.push(o); return { stop() {} }; } } });
require(path.join(R, 'app/core/mind/side.js'))(J); require(path.join(R, 'app/features/presence/lookaround.js'))(J);
const got = []; J.on('looked', (f) => got.push(f)); const L = J.lookAround;
out.first = [L.start('back at the PC'), L.start('called', true), J.runs.length];
const q = J.runs[0].text; out.ask = [/^\[You look around/.test(q), /Decide yourself/.test(q), /this is the first look/.test(q), /TELL:|undefined/.test(q), /news again only when it has changed since/.test(q) && /no news at all is a good one/.test(q), J.runs[0].wall];
J.runs[0].onDone({ ok: true, calls: 4, text: 'Here:\n{"id":"Kite order","now":"shipped, 2 of 3","news":"Two of the three kites have left Bergen, 40 euros still to pay","view":"about time [yes, send it]"}\n{"id":"lamp price","now":"59 euros","news":"","view":""}\nnot json {oops}' });
out.found = [got[0], L.news().length, J.delivered.length, L.going()];
out.soon = L.start('called', true); skip = 65 * 60e3; J.over = true; out.over = [L.start('back at the PC'), L.start('called', true)];
out.compares = [/kite order \([^)]+\): shipped, 2 of 3/.test(J.runs[1].text), /lamp price/.test(J.runs[1].text)];
L.told([got[0][0].key]); out.told = L.news().length;
J.runs[1].onDone({ ok: false, why: 'broke', calls: 0 }); out.failed = [got[1], J.runs.length, J.delivered.length, L.going(), L.start('called', true)];
J.settings.lookAround = false; skip += 90 * 60e3; out.off = L.start('called', true);
{ // he was given nothing, nothing took it, the limit was reached: he can look again later
  J.settings.lookAround = true; const h = J.harness.side; J.harness.side = () => null; skip += 90 * 60e3; L.start('called', true); out.stuck = [L.going()];
  J.harness.side = h; skip += 90 * 60e3; J.usage = { out: () => false, ok() {} }; J.side.run('Tidy up', 'x', {}); let lim = false; J.usage.out = () => lim; L.start('called', true); lim = true; J.runs[J.runs.length - 1].onDone({ ok: true, text: 'x' }); out.stuck.push(L.going()); lim = false; }
{ // what they never came to hear of is still news at the next look
  skip += 90 * 60e3; L.start('called', true); J.runs[J.runs.length - 1].onDone({ ok: true, text: '{"id":"a","now":"1","news":"A is in"}' }); skip += 65 * 60e3; L.start('called', true); out.look = J.runs[J.runs.length - 1].env; J.runs[J.runs.length - 1].onDone({ ok: true, text: '{"id":"a","now":"1","news":""}\n{"id":"b","now":"2","news":"B is in"}' }); out.kept = L.news().map((n) => n.text); }
fs.rmSync(tmp, { recursive: true, force: true }); console.log(JSON.stringify(out)); process.exit(0);
"""

# the talk itself, with everything around it made up (its home is given: without one it stops, for it takes files away)
TALK = r"""const path=require('path'),fs=require('fs'),cp=require('child_process');
const root=process.argv[1];if(!process.env.NOTSKYNET_HOME)process.exit(3);
const P=require(path.join(root,'app/core/engine/settings/paths.js'));
const real=setTimeout;let skew=0;const now0=Date.now;Date.now=()=>now0()+skew;
global.setTimeout=(f,ms,...a)=>real(()=>{skew+=ms||0;f(...a);},Math.min(ms||0,ms>=9000?700:3));
const tick=setInterval;global.setInterval=(f,ms,...a)=>tick(f,5,...a);
cp.execFile=(e,a,o,cb)=>{real(()=>cb&&cb(null,/homecoming/.test(a[0])?JSON.stringify({text:'AWAY: 4 hours.'}):''),5);};
P.firstName=()=>'Sam';P.writeJson=P.writeJson||((f,v)=>fs.writeFileSync(f,JSON.stringify(v)));
const rest=async(n=60)=>{for(let i=0;i<n;i++)await new Promise(r=>real(r,2));};
const wipe=()=>{for(const f of ['caught-up.json','looked.json','outside.json'])try{fs.unlinkSync(P.data(f));}catch{}};
function world(o={}){const hs={},c={said:[],notes:[],pages:[],logs:[],mail:o.mail||[],runs:[],go:0,present:true,out:false,over:false};
 const N=require(path.join(root,'app/features/reminders/nudger.js'));class Q{constructor(){this.lastNudge=0}tick(){}greet(){}}class B{constructor(f){c.back=f}tick(){}}
 const J=c.J={route(){},L:{...require(path.join(root,'app/features/voice/phrasing.js')),...N,Nudger:Q,Presence:B,isQuiet:()=>false,busyNow:()=>'',recentActivity:()=>[],pickFresh:l=>l[0]},P,settings:{...o.settings},s:{earState:'standby',lastSubmit:0},log:m=>c.logs.push(m),on:(e,f)=>{(hs[e]=hs[e]||[]).push(f)},emit:(e,a)=>(hs[e]||[]).forEach(f=>f(a)),say:t=>{c.said.push(t);return true},isSpeaking:()=>false,isMuted:()=>false,present:()=>c.present,sessionUp:()=>true,sessionReady:()=>true,offer(){},showNow:(n,h)=>c.pages.push(h),screenSeen:()=>true,abilities:{catchup:()=>[],allSkills:()=>[]},usage:{out:()=>c.out,ok(){}},meter:{over:()=>c.over,record(){}},turn:{deliver(){},reachable(){}},
 incoming:{get:async w=>({ok:true,data:w==='inbox'?c.mail:[]})},ear:{},tts:{},browserExists:()=>true,harnessDescribe:()=>'x',writeRoutinePrompt:()=>'x',harness:{id:'x',side:o.side||(r=>{c.runs.push(r);return{stop(){}}})},
 sendRequest:t=>{const g=/^\[They said nothing/.test(t);if(g)c.go++;else c.notes.push(t);J.emit('request',{raw:t,text:t});if(!g)J.emit('reply',{text:o.line||'The parcel came.'});J.emit('turn:end');}};
 for(const m of ['core/mind/side','features/presence/presence','features/presence/lookaround','features/presence/catchup'])require(path.join(root,'app',m+'.js'))(J);J.homecoming.sayHealth=()=>false;return c;}
const F=(id,n)=>({ok:true,calls:2,text:JSON.stringify({id,now:n,news:'NEWS '+id+' '+n,view:'nice'})});
const mail=()=>[{id:'m'+Math.random(),at:Date.now()-36e5,from:'Harbour',subject:'Parcel',snippet:''}];
const looked=c=>c.notes.filter(n=>/NEWS order/.test(n)).length;
(async () => {
  const out = {}; let c;
  const talk = async (act) => { wipe(); skew += 36e5 * 30; c = world({ mail: mail() }); c.J.catchUp('called'); await rest(40); if (act) act(c); await rest(5); c.runs[0].onDone(F('order', 'x')); await rest(60); return looked(c); };
  const says = (t) => (x) => x.J.emit('heard:passed', t);
  out.goes = await talk(); out.ends = [await talk(says('Thanks, that is enough')), await talk(says('Good night')), await talk(says('Play some jazz')), await talk((x) => x.J.emit('voice:hushed')), await talk((x) => x.J.emit('cancelled')), await talk((x) => { x.present = false; })];
  wipe(); skew += 36e5 * 30; c = world({ settings: { autoBriefing: true } }); c.over = true; c.J.catchUp('back', 500, true); out.budget = c.runs.length;
  console.log(JSON.stringify(out)); process.exit(0);
})();
"""


def run(check):
    r = subprocess.run(["node", "-e", JS, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60)
    try:
        o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        check("the parts run", False, (r.stderr or r.stdout)[-600:])
        return
    check("he looks once, however often he is called meanwhile", o["first"] == [True, False, 1], str(o["first"]))
    check("he is asked to decide himself, in a run that writes and tells nothing", o["ask"] == [True, True, True, False, True, True], str(o["ask"]))
    f = o["found"][0]
    check("what is different is told, with what he makes of it; what stands as it stood is not", len(f) == 1 and "40 euros" in f[0]["text"] and f[0]["view"] == "about time (yes, send it)" and o["found"][1:] == [1, 0, False], str(o["found"]))
    check("not again within the hour; over the day's budget only when they call him", not o["soon"] and o["over"] == [False, True], str([o["soon"], o["over"]]))
    check("the next look knows how it all stood, also what was no news", o["compares"] == [True, True], str(o["compares"]))
    check("what was told is over; a look that failed is no news, is not tried at once again and bothers nobody", o["told"] == 0 and o["failed"] == [[], 2, 0, False, False], str([o["told"], o["failed"]]))
    check("it can be switched off", o["off"] is False, "")
    check("a run that never began, or was given back at the limit, does not keep him from looking again", o["stuck"] == [False, False], str(o["stuck"]))
    check("what they never came to hear of is still news after the next look", o["kept"] == ["B is in", "A is in"], str(o["kept"]))
    ask = lambda name, inp, **env: subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "engine", "guard", "guard_send.py")], input=json.dumps({"tool_name": f"mcp__mail__{name}", "tool_input": inp}), capture_output=True, text=True,
        env={**os.environ, "NOTSKYNET_UNATTENDED": "1", "ASSISTANT": "1", "NOTSKYNET_HOME": tempfile.gettempdir() + "/look-guard", **env}, timeout=30).stdout
    look = {"NOTSKYNET_LOOK": "1"}
    check("he only looks: no draft, no label, no entry in the calendar, which another routine may", o["look"] == look and all("deny" in ask(n, i, **look) and "deny" not in ask(n, i) for n, i in (("create_draft", {"body": "x"}), ("label_thread", {"labelIds": ["A"]}), ("unlabel_thread", {"labelIds": ["UNREAD"]})))
          and "deny" not in ask("search_threads", {"query": "x"}, **look) and "deny" not in ask("list_labels", {}, **look), str(o["look"]))
    js = r"""const src = require('fs').readFileSync(process.argv[1] + '/app/features/presence/presence.js', 'utf8'), a = src.indexOf('const opens ='), b = src.indexOf('// what the brain did by itself is told once');
const HOME = new Function('span', src.slice(a, b) + '; return HOME;')(() => '3 hours'), t = HOME(0, 'F', 'looked'); console.log(JSON.stringify([/you looked around for them/.test(t), /No hello/.test(t), /this first turn opens it/.test(t), /have something to say about it/.test(t), /well done/.test(HOME(0, 'F', 'said')), t.endsWith(']\nF\n')]));"""
    r = subprocess.run(["node", "-e", js, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=30)
    check("his mind gets it as the next thing of the same talk, with a view of its own", r.stdout.strip() == "[true,true,false,true,false,true]", (r.stdout + r.stderr)[-300:])
    with tempfile.TemporaryDirectory() as home:
        r = subprocess.run(["node", "-e", TALK, ROOT], capture_output=True, text=True, encoding="utf-8", timeout=60, env={**os.environ, "NOTSKYNET_HOME": home})
    try:
        t = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        t = {"goes": (r.stderr or r.stdout)[-400:]}
    check("what he finds while they talk is told once, as the next thing", t["goes"] == 1, str(t))
    check("...and not after thanks, good night, another order, when he was hushed or stopped, or to an empty room", t.get("ends") == [0] * 6, str(t))
    check("a return that nobody spoke at stays within the day's budget", t.get("budget") == 0, str(t))
    c = open(os.path.join(ROOT, "app", "features", "presence", "catchup.js"), encoding="utf-8").read()
    check("it begins when they sit down, and when they call him", "J.lookAround.start('back at the PC')" in c and "J.lookAround.start(how, how !== 'back')" in c and "J.on('looked'" in c, "")
