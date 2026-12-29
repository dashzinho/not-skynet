"""29 Dec 2026: "I was using him with voice but now I can't make noise, I want to keep talking but I have to type", and "he
doesn't understand something I am saying and I need to type it, because it is some weird acronym". One conversation, spoken
and written: what was said stands in the window, typing alone does not silence him, and one light does."""
import json, os, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
JS = r"""
const EE=require('events'),bus=new EE(),H={},sent=[],learnt=[];let muted=false;const conv=[{t:1,role:'user',text:'what is on'},{t:2,role:'assistant',text:'Two things.'},{t:3,role:'user',text:'[note to himself] x'}];
const J={s:{},on:(e,f)=>bus.on(e,f),emit:(...a)=>bus.emit(...a),onMessage:(t,f)=>{if(H[t])throw new Error('taken: '+t);H[t]=f},onConnect:()=>{},hasRole:()=>true,isMuted:()=>muted,setMuted:(v,by)=>{muted=v;sent.push(['mute',v,by])},sendTo:(r,m)=>sent.push(m),brain:{recentTurns:()=>conv},knowWords:(w)=>learnt.push(...w),settings:{},log(){},say(){},submit:(t,o)=>sent.push(['submit',t,o.typed])};
const W=require('./app/features/writing/writing.js');require('./app/features/socket.js')(J);J.socket.voice='own';W(J);const stage={role:'stage'},out={};
bus.emit('turn:logged',{t:4,role:'user',text:'before it was open'});out.shut=sent.length;
H.talkopen({on:true},{role:'popup'});out.other=sent.length;H.talkopen({on:true},stage);out.first=sent.pop();
bus.emit('turn:logged',{t:5,role:'assistant',text:'Moved.'});out.next=sent.pop();bus.emit('turn:logged',{t:6,role:'user',text:'[his own note]'});out.own=sent.length;
H.typed({text:'what is ISIN'},stage);out.cold=[...learnt];out.sub=sent.pop();bus.emit('ear:state','transcribing');H.typed({text:'I mean the ISIN, not Lisbon'},stage);out.learnt=[...learnt];out.muted=muted;sent.length=0;
H.talkquiet({on:true},{role:'popup'});out.not=muted;H.talkquiet({on:true},stage);out.quiet=[muted,sent.at(-1).quiet];H.talkquiet({on:false},stage);out.loud=muted;
H.talkopen({on:false},stage);sent.length=0;bus.emit('turn:logged',{t:7,role:'assistant',text:'x'});out.closed=sent.length;
out.odd=['GPT-5 and eSIM','HELLO CAN YOU HEAR ME','the UBS card','Lisbon tomorrow','R2 D2','3000 euro','the wifi password is Summer2026','my key is Ab3dE9xQ','do NOT send it','see you at 10AM OK','it is Ab3dE9xQ'].map(W.oddWords);
const L=require('./app/core/mind/screen-words');const f=typeof L==='function'?L:(L.words||L.screenWords||Object.values(L).find((x)=>typeof x==='function'));
out.words=['let me type','i want to type','open the conversation',"i can't talk",'open codex in budget','start an opencode terminal','open claude code in budget','type hello','i can\'t talk to ingrid today','show me the conversation with ingrid',"i'll write it down",'i have to write','open the chat','let me write to you','open conversation','switch to open conversation'].map((t)=>{const r=f(t);return r?(r.skynet||r):null});
// "stop" is acted on and not kept, and still stands there; what is kept is not there twice
H.talkopen({on:true},stage);sent.length=0;J.submit=()=>{};H.typed({text:'stop'},stage);setImmediate(()=>{out.stop=sent.flatMap((m)=>m.lines||[]).map((l)=>l.text);sent.length=0;J.submit=(t)=>bus.emit('turn:logged',{t:8,role:'user',text:t});H.typed({text:'go on'},stage);setImmediate(()=>{out.once=sent.flatMap((m)=>m.lines||[]).map((l)=>l.text);
console.log(JSON.stringify(out));process.exit(0)})})"""


def run(check):
    r = subprocess.run(["node", "-e", JS], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=60)
    o = json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip() else {}
    if not o:
        return check("the writing part starts", False, r.stderr[-800:])
    check("opened, it has what was said out loud, and none of his notes to himself", o["other"] == o["shut"] == 0 and o["first"]["all"] and [(x["who"], x["text"]) for x in o["first"]["lines"]] == [("you", "what is on"), ("him", "Two things.")], str(o["first"]))
    check("...and every line from then on, until it is shut", [x["text"] for x in o["next"]["lines"]] == ["Moved."] and o["own"] == 0 and o["closed"] == 0, str(o))
    check("typed words are a request like spoken ones, and typing alone does not silence him", o["sub"] == ["submit", "what is ISIN", True] and o["muted"] is False, str(o))
    check("an acronym typed right after he was spoken to is known to his ears from then on, other words are not", o["cold"] == [] and o["learnt"] == ["ISIN"], str(o["learnt"]))
    check("...which goes by how it is written", o["odd"] == [["GPT-5", "eSIM"], [], ["UBS"], [], ["R2", "D2"], [], [], [], [], [], []], str(o["odd"]))
    check("Quiet is his mute, on and off, and only from his own screen", o["not"] is False and o["quiet"] == [True, True] and o["loud"] is False, str(o))
    w = o["words"]
    check("it opens by asking", all(x and x["do"] == "write" for x in w[:4]) and w[7] is None and w[8] is None and w[9] is None and w[10] is None and w[11] is None and w[12] is None and w[13] == {"do": "write"} and w[14] is None and w[15] is None, str(w))
    check("Codex and OpenCode have a terminal as Claude has", w[4] == {"do": "open", "kind": "codex", "where": "budget"} and w[5] == {"do": "open", "kind": "opencode"} and w[6]["kind"] == "claude", str(w[4:7]))
    check("whatever they type stands there, once", o["stop"][-1:] == ["stop"] and o["once"] == ["go on"], str([o["stop"], o["once"]]))
    src = open(os.path.join(ROOT, "app", "core", "mind", "requests.js"), encoding="utf-8").read()
    check("one typed word is not taken for a scrap while he is at work, and a long line comes back whole", "short && !opts.typed" in src and "full: plain" in open(os.path.join(ROOT, "app", "core", "memory", "record", "index.js"), encoding="utf-8").read(), "")
