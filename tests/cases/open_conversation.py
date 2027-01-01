"""22 Dec 2026: "one of the biggest limits is me having to say his name often". Of 220 requests that needed the name in
three weeks, 153 came within five minutes of the one before. Open conversation (app/features/ears/openconv.py) is a way of being
spoken to that people choose in Settings: for some minutes after an exchange he answers without his name, also while he
works, but only the enrolled voice, only words that sound meant for him, and never a yes. "By name" stays the default."""
import json, os, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()

# the listener's own loop, with a microphone, a wake word, a recogniser and a voice made up here
LOOP = r'''
import sys, json, time, threading
sys.path[:0] = [r"%s/app/features/ears", r"%s/app/core/engine/settings"]
import numpy as np
import listener as L, speaker, wakename
wakename.current = lambda: "Nova"
wakename.heard_here = lambda: ()
out = []
L.emit = lambda e, **d: out.append((e, d))
class Wake:
    kind = "test"
    def score(self, c): return 0.0
    def reset(self): pass
L.wakeengine.make = lambda **k: Wake()
class Vad:
    def predict(self, c, frame_size=640): return 1.0 if abs(int(c[0])) > 100 else 0.0
    def reset_states(self): pass
L.VAD = Vad
say = {"text": "", "score": 0.9}
L.transcribe = lambda s, **k: say["text"]
speaker.enrolled = lambda: say["score"] is not None
speaker.score = lambda s: say["score"] or 0
speaker.score_enrolled = lambda s: say["score"] or 0
L.voiced_only = lambda s, floor=300.0: s[np.abs(s) > 100]
L.long_and_not_him = lambda s: False
L.mic_user = lambda: "a call" if say.get("call") else ""
L.pcaudio.from_speakers = lambda n: (say.get("pc", False), 0.9 if say.get("pc") else 0.0, 0.1)
L.save_clip = lambda *a, **k: out.append(("clip", {}))
L.turnend.prob = lambda s: None
for n in ("open_mic", "load_whisper", "game_watch", "device_watch", "sleep_watch", "warm_whisper", "start_echo", "chime", "set_idle", "read_commands", "drain"):
    if hasattr(L, n): setattr(L, n, (lambda *a, **k: True))
L.whisper = object()
L.CFG["silence"] = 0.8
class End(Exception): pass
script, results = [], {}
def step(name, text, score=0.9, before=(), pc=False, blocks=14, call=False):
    script.append((name, text, score, before, pc, blocks, call))
L.openconv.people = lambda: {"robin", "clara"}
step("closed", "What time is the match?")
step("request", "What time is the match?", before=["open 300 live"])
step("chat", "I think the soup needs salt")
step("yes", "Yes, go ahead")
step("asked: answer", "The possession one mostly", score=0.35, before=["answer 60"])
step("asked: once", "Yeah it is the one")
step("asked: yes", "Yes, go ahead", before=["answer 60"])
step("asked: short", "The second", before=["answer 60"], blocks=5)
step("asked: someone else", "Yeah it is the one", score=0.25, before=["answer 60"])
step("asked: he spoke since", "Yeah it is the one", before=["answer 60", "speaking 1", "speaking 0"])
step("a short sentence of theirs", "What time is the match?", score=0.47)
step("named yes", "Nova, yes, go ahead")
step("someone else", "What time is the match?", score=0.3)
step("the PC", "What time is the match?", score=0.49, pc=True)
step("over the PC", "What time is the match?", score=0.5, pc=True)
step("over the PC: answer", "The possession one mostly", before=["answer 60"], pc=True)
step("no voiceprint", "What time is the match?", score=None, before=["answer 0"])
L.openconv.JUST_SECS = 0        # (each step stands by itself, not on the heels of the one before)
step("trial", "What time is the match?", before=["open 300 trial"])
step("a call", "What time is the match?", before=["open 300 live"], call=True)
step("said: softly", "Next.", score=0.33, before=["expect 600 next|boiling"], blocks=5)
step("said: another word as softly", "The ferry is late.", score=0.36, blocks=11)
step("said: someone else", "Next.", score=0.05, blocks=5)
step("said: a call", "Next.", blocks=5, call=True)
step("said: over the PC", "Next.", blocks=5, pc=True)
step("said: a yes too", "Okay, ready.", before=["expect 600 ready"])
step("said: not a yes for it", "Yes, go ahead")
step("led", "The butter looks a bit brown.", before=["expect 600 next"])
step("lost", "The butter looks a bit brown.", score=0.55, before=["open 0", "open 300 live"])
step("asked after", "Can you hear me?")
def spoke(after=0):       # he has just said something; the wait stands for the seconds since
    return ["open 0", "open 300 live", "speaking 1", "speaking 0"]
step("talk: a correction", "The green kite is better, it never tears in the wind.", before=spoke())
step("talk: one look each time", "The neighbours painted their door.")
step("talk: not plainly theirs", "The green kite is better, it never tears in the wind.", score=0.5, before=spoke())
step("talk: the PC plays", "The green kite is better, it never tears in the wind.", before=spoke(), pc=True)
step("talk: told to wait", "The green kite is better, it never tears in the wind.", before=[*spoke(), "room waits"])
step("talk: back", "Okay, I'm off the phone.")
step("talk: a game", "The green kite is better, it never tears in the wind.", before=[*spoke(), "room busy"])
step("talk: no yes", "Yes, go ahead", before=[*spoke(), "room free"])
step("phone", "Hang on, phone's ringing.", before=["open 0", "open 300 live"])
step("so, name", "So, Nova, the green kite is better.", before=["open 0", "open 300 live"])
step("shut", "What time is the match?", before=["open 0"])
step("by name: shut lets go of the word", "Next.", before=["open 600 said"])
step("by name: the word", "Okay done, next step.", before=["expect 600 next|boiling"])
step("by name: anything else", "Open the map.")
step("by name: his question is open", "Next.", before=["answer 60"])
step("by name: any answer", "The green one, please", before=["answer 60"])
step("cut: open", "The soup needs salt.", before=["open 0", "open 300 live"])
step("cut: enough", "That's enough.", blocks=8)
step("cut: after it", "The blue one.", blocks=10)
step("cut: a television's stop", "Stop!", score=0.05, blocks=8)
step("cut: after that one", "The blue one.", blocks=10)
step("cut: stop", "Stop.", blocks=8)
step("cut: instead", "The blue one.", blocks=10)
step("cut: to Robin", "Robin, pass me the salt.", blocks=12)
step("call: bare wait", "Hang on.", before=["open 0", "open 300 live"], blocks=8)
step("call: no call", "No, the green one.", before=["room waits"], blocks=12)
step("call: it rings", "Hang on, phone's ringing.", before=["room free", "works 30"])
step("call: into it at once", "Thursday would suit me better.")
step("call: into it", "Thursday would suit me better.", before=["room waits"])
step("wait: theirs", "Hang on.", before=["open 0", "room free"], blocks=8)
step("wait: someone else", "Hang on.", score=0.2, blocks=8)
step("wait: a stop", "Stop.", blocks=8)
step("wait: a voice in the room", "The match was great.", score=0.1, before=["open 300 live"], blocks=20)
step("wait: in company", "Hang on.", blocks=8)
step("cut: stopped again", "Stop, please.", blocks=8)
step("cut: with company", "The blue one.", blocks=10)
step("wait: talk in company", "The green kite is better, it never tears in the wind.", before=spoke())
step("wait: back in company", "Okay, off the phone.", before=["room waits"])
def mic():
    for name, text, score, before, pc, blocks, call in script:
        if name.startswith(("cut", "call")): L.openconv.JUST_SECS = 8
        elif name.startswith("wait"): L.openconv.JUST_SECS = 0
        for c in before:
            L.commands.put(c)
        say.update(text=text, score=score, pc=pc, call=call)
        out.clear()
        for i in range(8 + blocks + 36):
            time.sleep(0.004)
            yield np.full(1280, 1000 if 8 <= i < 8 + blocks else 0, np.int16)
        results[name] = {"text": [d.get("trigger") for e, d in out if e == "text"], "bare": [bool(d.get("bareyes")) for e, d in out if e == "text"], "stop": [bool(d.get("theirs")) for e, d in out if e == "stop"], "led": [bool(d.get("led")) for e, d in out if e == "text"], "gone": [d.get("missed") for e, d in out if e == "text"], "asks": [bool(d.get("request")) for e, d in out if e == "text"], "open": [[d["meant"], d["why"], d["live"]] for e, d in out if e == "open"], "figures": [d for e, d in out if e == "open"],
                         "said": text in json.dumps([x for x in out if x[0] != "text"]), "clip": any(e == "clip" for e, d in out), "company": any(e == "company" for e, d in out)}
    raise End
m = mic()
L.get_chunk = lambda: next(m)
try: L.main()
except (End, StopIteration, RuntimeError): pass
print("RESULT" + json.dumps(results))
'''


def run(check):
    sys.path[:0] = [os.path.join(ROOT, "app", "features", "ears"), os.path.join(ROOT, "app", "core", "engine", "settings")]
    import numpy as np
    import openconv as O
    import threading
    for t in ["Can you open Chrome?", "What time is the match?", "Open Spotify.", "Okay, so show me the plan.", "In the meantime, can you open the calendar?",
              "Once you're done with the update, launch the game.", "I told you to go through the mail.", "So I am playing, how do I check if it works?"]:
        check(f"sounds meant for him: {t!r}", O.meant(t) == (True, "meant"), str(O.meant(t)))
    for t in ["I'm so tired today, honestly.", "We are the champions, my friend.", "And I will always love you.", "No way, that was offside.", "Oh my god.",
              "Babe, can you bring me the charger?", "Mum, what time is dinner?", "I think the soup needs more salt.", "Peux-tu fermer la porte ?", "Thanks for watching.", "", "Play"]:
        check(f"does not: {t!r}", not O.meant(t)[0], str(O.meant(t)))
    for t in ["Yes.", "Yes, send it.", "Go ahead.", "Okay, do it.", "Sure.", "You can delete it."]:
        check(f"a yes is never taken without his name: {t!r}", not O.meant(t)[0], str(O.meant(t)))
    wakename_was, O.wakename.current, people_was, O.people = O.wakename.current, lambda: "Nova", O.people, lambda: {"robin", "clara"}
    nexts = ("Um, next one please mate.", "Next one.", "Right, next.", "Next please, cheers.", "Done, next one mate.", "Mate, next one.", "Erm, next one now please man.", "Cool, next one.", "Next, um.", "Hm, next bit please.")
    check("a word he waits for is taken in whatever way it is said", all(O.meant(t, words=["next"]) == (True, "said") for t in nexts), str([t for t in nexts if O.meant(t, words=["next"]) != (True, "said")]))
    follow = ("Hm, what did Robin want again?", "Hmm, what did Robin want again?", "Mm, when was that?", "Right-o, who sent it?", "Hang on a minute, when is that?", "Aha, so where is the ferry?", "Good to know, when does it close?", "Blimey, does it cost that much?",
              "What did Robin want again, mate?", "Is there a boat to Lisbon, Portugal?", "Tomatoes, do I peel them?", "Sorry, what was the other one?")
    check("a question of theirs does not hang on what stands in front of it", all(O.meant(t)[0] for t in follow), str([t for t in follow if not O.meant(t)[0]]))
    named = ("Robin, next one please.", "Next one please, Robin.", "Clara, what's next?", "Mum, what's next?", "Robin, can you pass me the salt?", "Is it done, Clara?", "Hey Robin, what do you think?", "Oh Robin, did you lock the door?", "Robin, taste that.", "What time are you leaving, Robin?")
    who = ("Remind me to call my brother, Robin.", "Remind me at six to call my sister, Clara.", "Did I reply to my boss, Robin?", "What time is lunch with my sister, Clara?", "Any news from my sister, Clara?", "Call my sister, Clara.",
           "Write to my old boss, Robin.", "Text my brother's wife, Clara.", "Add dinner with our neighbour, Robin.", "Write to his teacher, Clara.", "When is my cousin, Robin?", "Put down lunch with my best friend, Clara.", "Remind me to thank our plumber, Robin.",
           "Call the dentist, Clara.", "Find the last mail from my landlord, Robin.", "Did my daughter, Clara, write?", "Is there a message from my flatmate, Robin?", "Tell my uncle, Robin.", "Remind me to text Clara's brother, Robin.", "Remind me to ring my mother-in-law, Clara.", "Show me the photo of my niece, Clara.", "Cancel dinner with my in-laws and my aunt, Clara.")
    check("a name behind \"my brother\" says who he is, and calls nobody", all(O.meant(t)[0] for t in who), str([t for t in who if not O.meant(t)[0]]))
    theirs = ("Pass me my glass, Robin.", "Call your sister, Clara.", "Can you open the door, Robin?", "Is that my coat, Clara?", "Pass me the big one, Robin.", "Did you feed the cat, Clara?", "Tell me about your boss, Robin.", "Put the kites away, Robin.", "Are you hungry, Clara?", "Come here, Robin.")
    check("...and one they are talking to is still that", not any(O.meant(t)[0] for t in theirs) and not any(O.meant(t, company=1)[0] for t in ("Shall we ring the dentist, Clara?", "Can you give this to my mum, Robin?", "Could you ask my dad, Robin?", "Please wake my son, Robin."))
          and O.meant(who[0], company=1)[0] and not O.meant("Where's mum, Robin?")[0], str([t for t in theirs if O.meant(t)[0]]))
    check("an \"mm\" written \"Amen.\" is nothing said", not any(O.says_something(t) or O.to_him(t, 1) or O.meant(t, answer=True)[0] for t in ("Amen.", "Mmh.", "Hum.", "Mm, amen.")) and O.says_something("Amen to that, and turn it up."), "")
    check("...and what is put to somebody by name is theirs, whatever he waits for and however lately they spoke to him", not any(O.meant(t, words=["next"])[0] or O.to_him(t, 1) for t in named), str([t for t in named if O.meant(t, words=["next"])[0] or O.to_him(t, 1)]))
    first = ("Fantastic, can you play it again?", "Gotcha, what's next?", "Oops, can you undo that?", "Super, show me the map.", "True, what about the ferry?", "Mushrooms, can you add them to the list?", "Lisbon, can you check the weather there?",
             "Spotify, can you open it?", "Is it far, Porto?", "Turn up the volume, Spotify.", "Sweet, next one please.", "Bingo, next one.")
    check("...a capital letter in front of a comma is no person", all(O.meant(t, words=["next"])[0] and O.to_him(t, 1) for t in first), str([t for t in first if not O.meant(t, words=["next"])[0] or not O.to_him(t, 1)]))
    guest = "Maren, can you pass me the salt?"
    check("...a name he has no page for is one once they are talking with somebody", not O.to_other(guest) and not O.to_other(guest, 1) and O.to_other(guest, 2) and not O.meant(guest, company=2)[0])
    O.people = people_was
    with tempfile.TemporaryDirectory() as td:
        import notskynet_paths as P
        os.makedirs(os.path.join(td, "people")); open(os.path.join(td, "people", "zoe-hill.md"), "w").close()
        was, P.KNOWLEDGE = P.KNOWLEDGE, td
        try:
            check("...and the names are those there are pages for", O.to_other("Zo\u00eb, can you pass me the salt?") and not O.to_other(guest), str(O.people()))
        finally:
            P.KNOWLEDGE = was
    O.wakename.current = wakename_was
    go = ("Okay, carry on.", "Go on.", "Continue.", "Yeah, keep going please.", "Where were we?", "Sorry, you were saying?")
    more = ("Oh, and Robin is vegetarian.", "And not too far from the river.")
    check("a detail put to what they have just asked is for him, and only just after it", all(O.meant(t, adding=True)[0] and not O.meant(t)[0] for t in more), str([(t, O.meant(t, adding=True), O.meant(t)) for t in more]))
    check("...nor a yes, one word, or words for somebody else", not any(O.meant(t, adding=True)[0] for t in ("And yes.", "Oh, no.", "Oh, and mum, the ferry is late.", "She said the ferry is late.", "And then she missed the ferry.", "But he never came home.", "No, I already fed the cat.", "Oh, that is so funny.")), "")
    right = ("Know the green lamp.", "The green lamp.", "No, leave it.", "Not Oslo, Bergen.", "Just the kites.", "A little faster.", "Never mind.")
    his = ["Guide me through folding a kite.", "Dim the lamp.", "Teach me a word of Finnish.", "Please open the map.", "Okay, dim the lamp."]
    others = ["Yesterday the bus was late.", "Paid the bill this morning.", "Channel two has the match.", "Gave me a fright.", "Record heat this week.", "Pass me the salt.", "Load the dishwasher.", "Hide the presents.", "Help me with the bags.", "Follow me to the car.",
              "Please send it.", "Okay, send the mail.", "Okay, delete the file.", "Okay, send now.", "Please continue now.", "Okay, please."]
    check("an order is for him whatever its verb, and politely too; what is told, asked of hands, or may be a yes is not", all(O.meant(t)[0] for t in his) and not any(O.meant(t)[0] for t in others),
          str([t for t in his if not O.meant(t)[0]] + [t for t in others if O.meant(t)[0]]))
    ear = open(os.path.join(ROOT, "app", "features", "ears", "ear.js"), encoding="utf-8").read()
    check("...and such a request is never heard as the answer to a question of the guard", "!m.request && !(next && m.trigger === 'open') && J.asking.hear(" in ear, "")
    check("a reminder asked for after its day is a request", O.meant("On Mondays at nine, remind me to water the ferns.")[0] and not O.meant("On Mondays at nine, the ferns get water.")[0])
    check("right after they asked, whatever they add is for him", all(O.to_him(t) for t in right), str([t for t in right if not O.to_him(t)]))
    check("...one real word too, where their voice was judged first", [O.to_him(t, 1) for t in ("Beans.", "Tomorrow.", "Okay.", "Yes.", "Mhm.", "It", "Haha.", "Awesome.")] == [True, True] + [False] * 6)
    check("...but not a yes, a word of listening, or words for somebody else", not any(O.to_him(t) for t in ("Yes, do it.", "Oh, nice.", "Haha, nice.", "Aha, okay.", "Oh, that is so funny.", "Okay.", "No.", "Um.", "Mum, the kettle is on.", "Yeah, I see.")), "")
    family = ("Remind me to call my mum on Sunday.", "What time is dad's flight?", "Did the baby monitor go off?", "Did I miss a call from mum?", "Put mum's birthday in the calendar.", "Is dad home yet?", "Tell mum I'm late.", "Book a table for mum and me.", "Call mum.")
    called = ("Mum, what time is dinner?", "Mum, send it to Clara.", "Can you help me, dad?", "Can you help me dad?", "Okay dad, give me a minute.", "Dad! Open the door.")
    check("one of the family who is spoken of is no listener; one who is called is", all(O.meant(t, company=c)[0] for t in family for c in (0, 1)) and not any(O.meant(t)[0] or O.to_him(t) for t in called), str([t for t in family if not O.meant(t)[0]] + [t for t in called if O.meant(t)[0] or O.to_him(t)]))
    check("...in a talk with somebody else also without the comma, and one of a list is not called", not any(O.meant(t, company=2)[0] for t in ("Can you pass the salt mum?", "Where are my keys dad?", "Dad can you help me with the lamp?")) and O.meant("Text mum, dad, and Robin that the ferry is late.")[0] and O.meant("Remind me to call my mum.", company=2)[0])
    caller = ("Hi, yeah, I'm back.", "Sorry, I'm back.", "Anyway, where was I?", "We're back now.")
    check("what ends a wait, with another voice heard, is only that the call is over", all(O.meant(t, waiting=True)[0] and not O.meant(t, company=1, waiting=True)[0] for t in caller) and all(O.meant(t, company=c, waiting=True)[0] for c in (0, 1, 2) for t in ("Okay, off the phone.", "Right, I'm off the call.", "The call is over.")), str([(t, O.meant(t, waiting=True), O.meant(t, company=1, waiting=True)) for t in caller]))
    told = []; w = O.OpenWatcher(lambda e, **d: told.append(e), None, None); w.room = "waits"; w.somebody(); calls = list(told); w.room = ""; w.somebody()
    check("a voice from the phone, while he was told to wait, is nobody in the room", calls == [] and told == ["company"], str([calls, told]))
    def heard(text, after):
        now = [100.0]; w = O.OpenWatcher(lambda e, **d: None, lambda s, a: ("", 0.7, False), lambda s: text, clock=lambda: now[0])
        w.open(300, True); w.asked = now[0]; now[0] += after
        for i in range(40):
            now[0] += 0.08; r = w.feed(i < 10, np.ones(O.BLOCK, np.int16)); threading.Event().wait(0.002)
            if r:
                return True
        return False
    def short(blocks, after):
        now = [100.0]; w = O.OpenWatcher(lambda e, **d: None, lambda s, a: ("", 0.7, False), lambda s: "And cheese.", clock=lambda: now[0])
        w.open(300, True); w.asked = now[0]; now[0] += after; w.follow([np.ones(O.BLOCK, np.int16)] * blocks)
        for i in range(30):
            now[0] += 0.08; r = w.feed(False, np.zeros(O.BLOCK, np.int16)); threading.Event().wait(0.002)
            if r:
                return True
        return False
    check("...a third of a second of it too, over the end of his first line", short(6, 1) and not short(6, 10))
    check("...and only then: ten seconds later the same words are the room's", [heard("Know the green lamp.", s) for s in (1, 10)] == [True, False], "")
    check("...one word is enough in those seconds (\"Indoors.\"), not a word of listening", [heard("Indoors.", 1), heard("Indoors.", 10), heard("Lovely.", 1)] == [True, False, False], "")
    w = O.OpenWatcher(lambda e, **d: None, lambda s, a: ("", 0.7, False), lambda s: "But keep the lamp.")
    w.open(300, True); w.follow([np.ones(O.BLOCK, np.int16)] * 6); out = None
    for i in range(40):
        out = out or w.feed(i < 6, np.ones(O.BLOCK, np.int16)); threading.Event().wait(0.002)
    check("begun over his last words and ended after them, it is one sentence", out is not None and len(out.chunks) >= 12 and out.text in (None, "But keep the lamp."), str(out and (len(out.chunks), out.text)))
    check("a question after \"while you do that\" is for him", O.meant("While you do that, what's still open between us?")[0], "")
    check("after \"wait\", \"okay, carry on\" is to him without his name", all(O.meant(t, words=["carry on"])[0] for t in go), str([t for t in go if not O.meant(t, words=["carry on"])[0]]))
    check("...a yes by itself still is not, nor is carrying on with something else", not any(O.meant(t, words=["carry on"])[0] for t in ("Yes.", "Okay.", "Yes, do it.", "Okay, you can delete it.")) and not O.meant("Okay, carry on.")[0], "")
    # a word he told them to say, and what is said on the way to what they want
    words, nxt = ["next", "boiling"], ("Next.", "Okay done, next step.", "The butter has melted with the pepper. What's next?", "It's boiling.")
    check("a word he told them to say is to him, at the end of what they say", all(O.meant(t, words=words) == (True, "said") for t in nxt), str([(t, O.meant(t, words=words)) for t in nxt]))
    check("a word of ordinary talk he waits for counts alone or in a few words, not at the end of what they tell somebody else",
          all(O.expected(t, [w]) for t, w in (("Back.", "back"), ("Okay, I'm back.", "back"), ("We're all done now.", "done"), ("Yeah, it's ready", "ready")))
          and not any(O.expected(t, [w]) for t, w in (("Robin is back.", "back"), ("Put the milk back.", "back"), ("Clara, I'm back.", "back"), ("Is it ready?", "ready"), ("Ready?", "ready"), ("The kites are done.", "done"))), "")
    check("...only that word, only there, not to somebody else, and only when he asked for it", not any(O.expected(t, words) for t in ("So I'll see you next week.", "Yes.", "Mum, is it boiling?", "I told Clara on the ferry about the choir and the kites and all of what comes next.", "Next. Yes, do it."))
          and not any(O.meant(t)[0] for t in nxt if "What" not in t), "")
    more = ("Next. Oh, and I'm out of parsley, what else could I use?", "Done. Boiling. What now?")
    check("...also as a sentence of its own, whatever comes with it", all(O.meant(t, words=words) == (True, "said") for t in more), str([O.meant(t, words=words) for t in more]))
    lead = ("Okay, done. Oh, and I've got no parsley, does that matter?", "The butter looks a bit brown.", "What?", "Done.")
    check("while he leads them step by step, what their voice says goes to him", all(O.meant(t, words=words)[0] for t in lead) and not any(O.meant(t)[0] for t in lead[1:]), str([(t, O.meant(t, words=words), O.meant(t)) for t in lead]))
    check("...not a yes, a word of listening, or words plainly to somebody else; nor while another word is awaited",
          not any(O.meant(t, words=words)[0] for t in ("Yes.", "Yes, send it.", "Okay.", "Oh, nice.", "Mum, the butter looks brown.")) and not any(O.meant(t, words=[w])[0] for t in lead[1:3] for w in ("ready", "carry on")), "")
    check("asked to say it again is for him", O.meant("Sorry, say that again?")[0] and O.meant("Say it in Dutch.")[0])
    named = ("That wasn't for you, Nova. Only answer when I say your name.", "That wasn't for you Nova.", "Not now, Nova, we have guests.")
    wakename_was, O.wakename.current = O.wakename.current, lambda: "Nova"
    check("his name set off from the rest is to him wherever it stands", all(O.meant(t) == (True, "named") for t in named), str([O.meant(t) for t in named]))
    check("...not when it is only spoken of, not a yes with it, and it wakes nobody",
          not any(O.meant(t)[0] for t in ("I told Nova.", "I was talking to Nova about it.")) and not any(O.wakename.addressed(t)[0] for t in named), "")
    last = ("There's somebody here now Nova.", "Right, we finished eating, Nova.", "Right, go on Nova.", "We're done with the lamps, Nova.", "I can't hear you Nova.", "The kites are in the hall, Nova", "Well that was a long day Nova.",
            "Clara's here, Nova. Keep it down a bit.", "That's too loud Nova!", "Dinner's ready Nova.", "No not that one Nova.", "Thanks for that Nova.", "It's only me Nova.", "Alright, we're home Nova.", "My hands are full Nova.",
            "Yeah, we're back Nova.", "Fine, leave it there Nova.", "Good night Nova.", "Robin went home, Nova.", "Yes, send it, Nova.")
    check("his name as the last word is to him, with or without the comma, whatever the sentence opens with", all(O.meant(t)[0] for t in last), str([t for t in last if not O.meant(t)[0]]))
    about = ("Robin, this is Nova.", "I asked Nova.", "She was talking about Nova.", "Clara, say hello to Nova.", "We bought a new one and called it Nova.", "Robin, that's our assistant, Nova.", "My sister loves Nova.", "I got it from Nova.",
             "He lives with Nova.", "The kids were asking Nova.", "Well, that was Nova.", "It's like Nova.", "I made Nova.", "I showed my mum Nova.", "We have Nova.", "Everybody here knows Nova.", "I have to fix Nova.", "I built Nova.", "I turned off Nova.",
             "Robin broke Nova.", "Just ignore Nova.", "I named it Nova.", "It was all Nova.", "He's funny, that Nova.", "He's broken Nova.")
    check("...but not where it is him they speak of", not any(O.meant(t)[0] for t in about), str([t for t in about if O.meant(t)[0]]))
    O.wakename.current = lambda: "Friday"
    day = ("We leave Friday.", "The choir sings Friday.", "I will see Robin Friday.", "Shall we go Friday?", "The ferry goes Friday.", "Mum is here Friday.", "I have the dentist Friday.", "It's on again Friday.")
    check("...and a name that is a day needs its comma", not any(O.meant(t)[0] for t in day) and O.meant("Mum is here, Friday.") == (True, "named"), str([t for t in day if O.meant(t)[0]]))
    O.wakename.current = wakename_was
    friends = ("Did you see the match last night?", "So are you coming on Friday?", "You said it was at seven.")
    still = ("Can you open the map?", "What time is the ferry?", "Tell me what you did.", "Open the map.")
    check("while they talk with somebody else, what \"you\" did or are is as likely to them: that takes his name, a request does not",
          all(O.meant(t)[0] and not O.meant(t, company=2)[0] for t in friends) and all(O.meant(t, company=2)[0] for t in still), str([(t, O.meant(t, company=2)) for t in friends + still]))
    check("...nor does what asks whether he heard them, nor what comes right after his own words, nor any of it when the other voice is nobody they talk to",
          all(O.meant(t, company=2)[0] for t in ("Did you hear me?", "Are you there? I said the oven is cold.")) and all(O.meant(t, company=2, adding=True)[0] and O.meant(t, company=1)[0] for t in friends))
    check("...and with another voice about, only what sounds meant for him is, also while he leads them", not any(O.meant(t, words=words, company=1)[0] for t in lead[1:]) and all(O.meant(t, words=words, company=1)[0] for t in ("Next.", "What time is the ferry?")))
    def room(script):
        """Each: (words, score, seconds since the one before). What was taken, and the watcher."""
        now, say, took = [100.0], {}, []; w = O.OpenWatcher(lambda e, **d: None, lambda s, a: ("" if say["score"] > 0.45 else "voice", say["score"], False), lambda s: say["text"], clock=lambda: now[0])
        w.open(900, True)
        for text, score, gap in script:
            say.update(text=text, score=score); now[0] += gap; got = False
            for i in range(50):
                now[0] += 0.08; got = bool(w.feed(i < 16, np.ones(O.BLOCK, np.int16))) or got; threading.Event().wait(0.002)
            took.append(got)
        return took, w
    ask = "Did you see the match?"
    check("...as long as that voice was heard within two minutes, and it was no weak moment of their own",
          [room([("", s, 30), ("The oven is still cold though.", 0.7, 5), (ask, 0.7, gap)])[0][2] for s, gap in ((0.1, 30), (0.1, 130), (0.35, 30))] == [False, True, True])
    check("...and only once they have said something to it: a television is no company", room([("", 0.1, 30), (ask, 0.7, 30)])[0][1])
    def named_only(first):
        """By name, his word awaited: a remark, two thirds of a second, the word."""
        now, say, took = [100.0], {"text": first}, []; w = O.OpenWatcher(lambda e, **d: None, lambda s, a: ("", 0.7, False), lambda s: say["text"], clock=lambda: now[0])
        w.open(600, False); w.expect(600, ["next"])
        for i in range(60):
            if i == 25:
                say["text"] = first + " Okay, next."
            now[0] += 0.08; r = w.feed(i < 16 or 25 <= i < 35, np.ones(O.BLOCK, np.int16)); threading.Event().wait(0.002)
            if r:
                took.append((i, r.why)); break
        return took
    check("By name, a remark right before the word he waits for does not lose it, and is not taken itself", all([(i > 25, y) for i, y in named_only(t)] == [(True, "said")] for t in ("Mmm, that smells good already.", "Can you pass me the salt?")), str(named_only("Mmm, that smells good already.")))
    lost = [("I've got no parsley left here.", 0.7, 30), ("The kites are in the shed.", 0.1, 5)]
    check("what he let go in their voice is given back when they ask whether he heard it", room(lost)[1].missed("Did you hear me? No parsley.") == lost[0][0], str(room(lost)[1].left))
    check("...only when that is what they ask", not any(O.ASKS_AFTER.search(t) for t in ("Have you heard from Clara?", "What have you heard about the ferry?", "I heard it rains tomorrow.", "I said to Robin we'd be there at eight.", "I asked Sam to bring the kite.", "Did you hear that Clara is moving?", "Is there a train?"))
          and all(O.ASKS_AFTER.search(t) for t in ("Didn't you hear me?", "Can you hear me?", "Did you hear what I said?", "Are you there?", "Are you even listening?", "I just said that.", "Hallo, hörst du mich?")))
    w = room(lost)[1]
    check("...once, with no other words, never another voice's, and not after two minutes",
          [w.missed("What time is it?"), w.missed("Did you hear me?"), room(lost + [("The lamp is on the shelf.", 0.1, 130)])[1].missed("Did you hear me?")] == ["", "", ""])
    def expecting(after, live=True, seconds=600):
        now, seen = [100.0], []; w = O.OpenWatcher(lambda e, **d: seen.append(d), lambda s, a: ("", 0.7, False), lambda s: "Next.", clock=lambda: now[0])
        w.open(900, live); w.expect(seconds, words); now[0] += after
        for i in range(40):
            now[0] += 0.08; r = w.feed(i < 5, np.ones(O.BLOCK, np.int16)); threading.Event().wait(0.002)
            if r:
                return r.why
        return len(seen)
    check("...for as long as he waits for it, in By name too, where nothing is noted once it is over", [expecting(500), expecting(500, False), expecting(700), expecting(700, False)] == ["said", "said", 0, 0], str([expecting(500), expecting(500, False), expecting(700), expecting(700, False)]))
    fixes = ("No, sorry, make it ten to nine.", "Hang on, spell the street.", "Actually, erm, no, not three, make that four.", "And, erm, set a timer for the kites.", "Sorry, it's a kite, not the big one. Fix that.")
    check("a correction is for him, whatever is said on the way to it", all(O.meant(t)[0] for t in fixes), str([t for t in fixes if not O.meant(t)[0]]))
    late = ("I meant Thursday.", "The ferry, I mean, not the bus.", "Sorry, tomorrow I mean, not tonight.")
    check("...also said after it, in the seconds after they asked", all(O.meant(t, adding=True)[0] and not O.meant(t)[0] for t in late), str([(t, O.meant(t, adding=True), O.meant(t)) for t in late]))
    rest = ("Sorry, do it.", "Not now, send it.", "Hang on, go ahead.", "The ferry was late. Yes, do it.", "No, I already fed the cat.", "Sorry, I was on the phone.", "I mean, it was a great match.", "Not today, I'm tired.")
    check("...and no yes comes of it, nor what is told to somebody else", not any(O.meant(t)[0] for t in rest) and not any(O.meant(t, adding=True)[0] for t in ("You know what I mean.", "It was late, if you know what I mean.")), str([t for t in rest if O.meant(t)[0]]))
    check("another language counts only when the conversation is in it", O.meant("Peux-tu ouvrir le calendrier ?", "fr")[0] and not O.meant("Peux-tu ouvrir le calendrier ?", "en")[0])
    check("English counts in any of them", all(O.meant(t, l)[0] for l in ("fr", "pt", "es", "de") for t in ("Open Spotify.", "What time is the match?")))

    code = LOOP.replace("%s", ROOT.replace("\\", "/"))
    with tempfile.TemporaryDirectory() as td:
        f = os.path.join(td, "loop.py")
        open(f, "w", encoding="utf-8").write(code)
        p = subprocess.run([sys.executable, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT")), None)
    o = json.loads(line[6:]) if line else {}
    check("the listener's loop runs with it", len(o) == 67, (p.stderr or p.stdout)[-600:])
    if len(o) != 67:
        return
    check("after a stop, what they want instead is for him; not when the stop ended the talk, for somebody named, or with somebody else about",
          [len(o["cut: " + k]["text"]) for k in ("after it", "instead", "to Robin", "after that one", "with company")] == [0, 1, 0, 0, 0] and len(o["cut: stop"]["stop"]) == 1, str({k: v for k, v in o.items() if k.startswith("cut")}))
    check("a closed conversation hears nothing without the name", o["closed"]["text"] == [] and o["closed"]["open"] == [], str(o["closed"]))
    check("an open one takes a request, once", o["request"]["text"] == ["open"] and o["request"]["open"] == [[True, "meant", True]], str(o["request"]))
    check("not talk that is not for him", o["chat"]["text"] == [] and o["chat"]["open"] == [[False, "words", True]], str(o["chat"]))
    check("not a yes", o["yes"]["text"] == [] and o["yes"]["open"] == [[False, "yes", True]], str(o["yes"]))
    check("but a yes that comes with his name", o["named yes"]["text"] == ["open"], str(o["named yes"]))
    check("the answer to his question is taken, whatever its form, at the bar of short answers", o["asked: answer"]["text"] == ["open"] and o["asked: answer"]["open"] == [[True, "answer", True]] and o["asked: answer"]["bare"] == [False], str(o["asked: answer"]))
    check("one answer to one question", o["asked: once"]["text"] == [], str(o["asked: once"]))
    check("a yes to his question is taken and marked as no permission", o["asked: yes"]["text"] == ["open"] and o["asked: yes"]["bare"] == [True], str(o["asked: yes"]))
    check("a very short answer too", o["asked: short"]["text"] == ["open"], str(o["asked: short"]))
    check("not another voice's", o["asked: someone else"]["text"] == [] and o["asked: someone else"]["open"] == [[False, "voice", True]], str(o["asked: someone else"]))
    check("nor once he has said something else since", o["asked: he spoke since"]["text"] == [], str(o["asked: he spoke since"]))
    check("a request at the usual bar is theirs", o["a short sentence of theirs"]["text"] == ["open"], str(o["a short sentence of theirs"]))
    check("not another voice", o["someone else"]["text"] == [] and o["someone else"]["open"] == [[False, "voice", True]], str(o["someone else"]))
    check("not the PC's own sound", o["the PC"]["text"] == [] and o["the PC"]["open"] == [[False, "speakers", True]], str(o["the PC"]))
    check("but their own voice over it is heard, though it rises and falls with it", o["over the PC"]["text"] == ["open"], str(o["over the PC"]))
    check("only for words meant for him, also as an answer", o["over the PC: answer"]["text"] == [] and o["over the PC: answer"]["open"] == [[False, "words", True]], str(o["over the PC: answer"]))
    f = o["the PC"]["figures"][0]
    check("a refusal says the voice's score, the PC's sound and how long after him", f["voice"] == 0.49 and f["pc"] is True and f["after"] >= 0, str(f))
    check("while another app is recording (a call) nothing is taken without his name, neither a request nor a word he asked for", all(o[k]["text"] == [] and o[k]["open"] == [[False, "call", True]] for k in ("a call", "said: a call")), str([o["a call"], o["said: a call"]]))
    check("a word he told them to say is taken as softly as a short answer, and only that word", o["said: softly"]["text"] == ["open"] and o["said: softly"]["open"] == [[True, "said", True]]
          and o["said: another word as softly"]["text"] == [] and o["said: another word as softly"]["open"] == [[False, "voice", True]], str([o["said: softly"], o["said: another word as softly"]]))
    check("...not in another voice, nor over the PC's own sound", not o["said: someone else"]["text"] and not o["said: over the PC"]["text"], str([o["said: someone else"], o["said: over the PC"]]))
    check("...and one that is a yes too is no permission, nor does it let a yes through", o["said: a yes too"]["text"] == ["open"] and o["said: a yes too"]["bare"] == [True] and o["said: not a yes for it"]["text"] == [], str([o["said: a yes too"], o["said: not a yes for it"]]))
    check("what is heard only because he leads them is no answer to a question of the guard, and no permission", o["led"]["text"] == ["open"] and o["led"]["open"] == [[True, "led", True]] and o["led"]["bare"] == o["led"]["asks"] == [True], str(o["led"]))
    check("...and the event says so; other words of theirs do not", o["led"]["led"] == [True] and o["request"]["led"] == [False], str([o["led"], o["request"]]))
    check("a \"wait\" with no name says when it was in their voice, with nobody else about: only then is it for his work", [o["wait: " + k]["stop"] for k in ("theirs", "someone else", "a stop", "in company")] == [[True], [False], [False], [False]], str({k: v["stop"] for k, v in o.items() if k.startswith("wait")}))
    took = lambda k: o[k]["text"] == ["open"]
    check("right after he spoke, alone with him and plainly their voice, words of any form go to his mind, as no permission, and once each time he speaks",
          took("talk: a correction") and o["talk: a correction"]["bare"] == o["talk: a correction"]["led"] == [True] and not took("talk: one look each time"), str([o["talk: a correction"], o["talk: one look each time"]]))
    check("...not in a voice that is only like theirs, over what the PC plays, while he was told to wait, over a game, or with somebody else about; and never a yes",
          not any(took(k) for k in ("talk: not plainly theirs", "talk: the PC plays", "talk: told to wait", "talk: a game", "wait: talk in company", "talk: no yes")), str([k for k in o if k.startswith("talk") and took(k)]))
    check("told to wait, \"I'm off the phone\" reaches him; a wait with its reason does too, and so does his name behind \"So,\"", took("talk: back") and took("phone") and took("so, name"), str([o["talk: back"], o["phone"], o["so, name"]]))
    check("...also when a voice was heard during the call", took("wait: back in company"), str(o["wait: back in company"]))
    check("what follows a call he was told of is for the caller, also in the first seconds; what follows a bare wait is for him", took("call: no call") and took("call: it rings") and not took("call: into it") and not took("call: into it at once"), str({k: v["text"] for k, v in o.items() if k.startswith("call")}))
    check("another voice in the room is told to the app, theirs and what the PC plays is not", o["wait: a voice in the room"]["company"] and not any(o[k]["company"] for k in ("request", "chat", "the PC", "over the PC", "no voiceprint")), str([k for k in o if o[k]["company"]]))
    check("what was let go comes with the question whether he heard it, and with nothing else", o["lost"]["text"] == [] and not o["lost"]["said"] and o["asked after"]["gone"] == ["The butter looks a bit brown."] and o["named yes"]["gone"] == [None], str([o["lost"], o["asked after"]]))
    n = {k: o["by name: " + k] for k in ("the word", "his question is open", "anything else", "any answer", "shut lets go of the word")}
    check("in By name that word is taken too, also while a question of his is open", all(n[k]["text"] == ["open"] and n[k]["open"] == [[True, "said", False]] for k in ("the word", "his question is open")), str(n))
    check("...and nothing else is, or is noted anywhere", not any(n[k]["text"] or n[k]["open"] or n[k]["said"] or n[k]["clip"] for k in ("anything else", "any answer", "shut lets go of the word")), str(n))
    check("nobody at all until a voice is enrolled", o["no voiceprint"]["text"] == [] and o["no voiceprint"]["open"] == [[False, "no voice", True]], str(o["no voiceprint"]))
    check("the trial counts and answers nothing", o["trial"]["text"] == [] and o["trial"]["open"] == [[True, "meant", False]], str(o["trial"]))
    check("and it can be shut", o["shut"]["text"] == [] and o["shut"]["open"] == [], str(o["shut"]))
    check("what was not for him leaves no words and no recording", not any(o[k]["said"] or o[k]["clip"] for k in ("chat", "yes", "someone else", "the PC", "no voiceprint", "trial", "asked: someone else", "said: another word as softly", "said: a call", "a call")), str(o))

    js = r"""
const L = require('./app/core/mind/intents.js'), S = require('./app/core/engine/settings/settings.js'), E = require('./app/features/ears/ear.js');
const t = (x) => { const r = L.localIntent(x); return r && r.talk || null; };
console.log(JSON.stringify({ open: ['Open conversation.', 'switch to open conversation', "Let's have an open conversation"].map(t), name: ['by name', 'Go back to by name', 'turn off open conversation', 'only listen when I say your name'].map(t),
  other: ['open the conversation with Sam', 'open Chrome', 'what is his name'].map(t), mins: S.TUNING.openMinutes,
  bye: ["Thanks, that's all.", 'Good night.', 'Goodbye'].map((x) => E.GOODBYE.test(x)), notbye: ["Is that all?", "That's all the files, now zip them", 'What a good night it was'].map((x) => E.GOODBYE.test(x)) }));"""
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    o = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
    check("it is turned on by saying so", o.get("open") == ["open"] * 3, str(o or p.stderr[-300:]))
    check("and off", o.get("name") == ["name"] * 4, str(o))
    check("other sentences with those words are left alone", o.get("other") == [None] * 3, str(o))
    check("a goodbye ends it", o.get("bye") == [True] * 3 and o.get("notbye") == [False] * 3, str(o))
    # which rules the listener is told to run
    js = r"""
const { EventEmitter } = require('events'), bus = new EventEmitter(), settings = {}, told = [];
const J = { settings, log() {}, on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), onMessage() {}, onConnect() {}, route() {}, send() {}, save() {}, s: {}, healer: {},
  P: { assistant: () => 'Nova', data: () => process.execPath, EARS: '', PY: '' } };
const mic = new EventEmitter();       // (the listener's own process, made up here)
require('child_process').spawn = () => ({ stdin: { writable: true, write: (l) => told.push(l.trim()) }, stdout: mic, stderr: new EventEmitter(), on() {} });
require('./app/features/ears/ear.js')(J); J.startEar(); told.length = 0;
const hears = (m) => mic.emit('data', JSON.stringify({ e: 'text', ...m }) + '\n');
for (const s of [{ talk: 'open' }, { talk: 'open', openTrial: true }]) {
  for (const k in settings) delete settings[k];
  Object.assign(settings, s);
  J.setTalk('open');
}
const live = told.splice(0);
// a word he asks for: told to the ears, awaited again each time it comes, and never the answer to a question of the guard
const now = Date.now, asked = [], got = []; let shift = 0; Date.now = () => now() + shift;
Object.assign(J, { isSpeaking: () => false, lastSayAt: () => 0, speechEndedAt: () => 0, submit: (t, o) => got.push([t, o.noConsent]), fx() {}, asking: { hear: (t) => { asked.push(t); return false; } } });
settings.talk = 'name'; delete settings.openTrial; J.closeTalk('x'); told.length = 0;
bus.emit('spoken', { text: "I'll shout when it's done." }); const promise = told.splice(0);
bus.emit('spoken', { text: "Say next when it's boiling." }); const line = told.splice(0);
const say = ['Next.', 'Okay done, next step.', "What's next?", 'It is boiling.', 'See you next week.', 'Open the map.'];
shift = 5 * 60e3; const five = say.map(J.toldToSay);
shift = 9 * 60e3; hears({ text: 'Okay done, next step.', trigger: 'open', bareyes: true }); const again = told.splice(0);
hears({ text: 'Next.', trigger: 'wake' }); const named = asked.splice(0);
shift = 17 * 60e3; const renewed = J.toldToSay('Next.'); shift = 20 * 60e3; const over = J.toldToSay('Next.');
// a whole recipe: he says it with the first step only. Each "next" and each remark keeps it going, for the ears and for his own news alike
const recipe = []; let min = 40; const at = (m) => { shift = (min += m) * 60e3; }, mark = () => recipe.push(J.toldToSay('Next.') && J.midStep());
at(0); told.length = 0; bus.emit('spoken', { text: 'Chop the leek, then say next.' });
for (const [does, his] of [['Next.', 'Melt the butter.'], ['How much butter?', 'Thirty grams.'], ['Okay, next.', "Fry them, and tell me when they're golden."], ['Next.', 'Add the stock.']]) { at(8); hears({ text: does, trigger: 'open' }); bus.emit('spoken', { text: his }); mark(); }
const ears = told.filter((l) => /^expect/.test(l)).pop(); at(8); mark(); at(3); const ended = J.midStep();
// ...typed too; a talk that goes on without it ends the wait half an hour after the last one; a goodbye at once
bus.emit('spoken', { text: 'Say next.' }); at(8); bus.emit('heard', 'next'); at(8); const typed = J.midStep(); const chat = []; bus.emit('spoken', { text: 'Say next.' });
for (let i = 0; i < 5; i++) { at(8); hears({ text: 'Open the map.', trigger: 'open' }); chat.push(J.midStep()); }
bus.emit('spoken', { text: 'Say next.' }); hears({ text: 'Goodbye.', trigger: 'open' }); const bye = J.midStep();
bus.emit('spoken', { text: 'Stir it in, then say next.' }); const step = ["I'm done.", "Great, that's it.", "That's it for today."].map((t) => { at(3); hears({ text: t, trigger: 'open' }); return J.toldToSay('Next.'); });
const once = []; bus.emit('spoken', { text: "Let me know when it's here." }); for (let i = 0; i < 2; i++) { at(6); hears({ text: 'Open the map.', trigger: 'open' }); once.push(J.midStep()); }
const A = require('./app/core/engine/settings/text.js').awaits;
// (a voice the guard's own question would not take for theirs: the words go on, but as no permission)
const from = got.length; J.asking.theirs = (v) => v.score >= v.bar;
for (const [text, score] of [['Yeah, go on then.', 0.35], ['Yeah, go on then.', 0.7], ['What time is the ferry?', 0.35]]) { mic.emit('data', JSON.stringify({ e: 'speaker', score, need: 0.3 }) + '\n'); hears({ text, trigger: 'followup' }); }
const quiet = got.slice(from).map((x) => x[1]);
console.log(JSON.stringify({ quiet, live, promise, line, five, again, named, got: got.slice(0, 2), renewed, over, recipe, ears, ended, typed, chat, bye, step, once,
  some: ["Say next when it's boiling.", 'Chop the leek, then say "next".', "Tell me when they're ready.", 'Just say done.'].map(A),
  none: ["They say next week is worse.", "I'd say go for the red one.", 'Say the word.', 'Ask him to say when he is home.', "I'll say when it's boiling."].map(A) }));
process.exit(0);"""
    p = subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    o = json.loads(p.stdout or "{}")
    check("Open conversation is told as live, with openTrial left on too", o.get("live") == ["open 300 live", "open 300 live"], p.stdout + p.stderr[-300:])
    check("a line that asks for a word is told to the ears, in By name too, and not what he promises to say himself", o.get("line") == ["open 600 said", "expect 600 next|boiling"] and o.get("promise") == [], str(o))
    check("...read from the line as it was said", o.get("some") == [["next", "boiling"], ["next"], ["ready"], ["done"]] and o.get("none") == [[]] * 5, str(o))
    check("...minutes later it is still that word, and not what only has it in it", o.get("five") == [True, True, True, True, False, False], str(o))
    check("...each time it comes the ten minutes start again", o.get("again") == ["open 600 said", "expect 600 next|boiling"] and o.get("renewed") is True and o.get("over") is False, str(o))
    check("a yes in a voice that is not plainly theirs is no permission, whoever asked", o.get("quiet") == [True, False, False], str(o.get("quiet")))
    check("...and it goes to him, never as the answer to a question of the guard", o.get("got") == [["Okay done, next step.", True], ["Next.", False]] and o.get("named") == ["Next."], str(o))
    check("told once, \"next\" is waited for through the whole recipe: a step without it, a remark and another word to wait for end nothing",
          o.get("recipe") == [True] * 5 and o.get("ears") == "expect 600 next|golden" and o.get("ended") is False, str(o))
    check("...typed as well; half an hour of other talk ends it, and a goodbye", o.get("typed") is True and o.get("chat") == [True, True, True, True, False] and o.get("bye") is False, str(o))
    check("...\"I'm done\" and \"that's it\" are said of a step and end nothing", o.get("step") == [True, True, False], str(o))
    check("a single \"let me know when it's here\" keeps its ten minutes, whatever else they talk of", o.get("once") == [True, False], str(o))
    # what the nightly review reads: each decision and what followed it
    import datetime as dt
    import selfreport
    t0, log = dt.datetime(2026, 12, 22, 20, 0, 0), []
    def ev(at, e, **d):
        log.append((t0 + dt.timedelta(seconds=at), "ear " + json.dumps({"e": e, **d})))
    ev(0, "open", meant=False, why="words", voice=0.6, pc=False); ev(8, "wake", score=0.9); ev(10, "text", text="play the second one")
    ev(100, "open", meant=False, why="words", voice=0.5, pc=False)
    ev(200, "open", meant=True, live=True, why="meant", voice=0.7, pc=False); ev(202, "text", text="play the second one"); ev(210, "bargein")
    ev(300, "open", meant=True, live=True, why="meant", voice=0.8, pc=True); ev(302, "text", text="play the second one"); ev(330, "text", text="louder")
    ev(400, "open", meant=True, live=True, why="answer", voice=0.7, pc=False); ev(402, "cancelled", why="open"); ev(406, "wake", score=0.9); ev(409, "text", text="play the second one")
    ev(500, "open", meant=True, live=False, why="meant", voice=0.7, pc=False); ev(505, "wake", score=0.9); ev(508, "text", text="play the second one")
    ev(600, "open", meant=True, live=False, why="said", voice=0.4, pc=False); ev(602, "text", text="play the second one")
    r = "\n".join(selfreport.open_lines(log))
    check("the review counts what was refused and then said with his name", "| refused: words | 2 | 0.55 | 0 | 1 | 0 | 0 | 1 |" in r, r)
    check("and what was taken and then cut in on, or came to nothing more", "| taken: meant | 2 | 0.75 | 1 | 0 | 1 | 0 | 1 |" in r, r)
    check("a take that came to nothing, and was then said with his name", "| taken: answer | 1 | 0.70 | 0 | 1 | 0 | 0 | 0 |" in r, r)
    check("the trial takes nothing, so the name that follows is counted", "| would have taken: meant | 1 | 0.70 | 0 | 1 | 0 | 0 | 0 |" in r, r)
    check("...but a word he had asked for is taken in By name too", "| taken: said | 1 | 0.40 |" in r and "undercounted" in r, r)
    check("with none of their words", "second" not in r.lower(), r)
    # a refusal counts however softly it was heard, and nothing that could be a yes comes in with it
    r = subprocess.run(["node", "-e", "const {refuses:f}=require('./app/features/ears/ear');console.log(JSON.stringify(process.argv.slice(1).map(f)))", *(no := ("No.", "No, don't.", "Stop.", "Leave it.", "Cancel that.", "Don't send it.", "Never mind, wait.", "No, leave the message.", "Please don't tell Robin.", "Okay, not that one.")),
                        *("Yes.", "Yes, cancel it.", "Don't ask me again.", "Stop asking me.", "Please delete the letters, not the lamps.", "Okay, forget that, please tell Robin I'm late.", "Please forget the lamps and text Robin.", "No, please call Clara.", "Go ahead.", "No problem, do it.", "Nice.")], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
    got = json.loads(r.stdout or "[]")
    check("a refusal is signed whatever the voice's score, and nothing that could open the guard", got == [True] * len(no) + [False] * 11, str(got) + r.stderr[-300:])
    # the app's side: somebody else was heard, a refusal and a yes in a voice that is not sure, and what the ears are told of the room
    js = r"""const { EventEmitter } = require('events'), tick = setInterval; global.setInterval = (f, ms, ...a) => tick(f, 5, ...a);
const bus = new EventEmitter(), told = [], out = { company: [], signed: [] }; let waits = true;
const J = { settings: { talk: 'open' }, log() {}, on: (e, f) => bus.on(e, f), emit: (e, ...a) => bus.emit(e, ...a), onMessage() {}, onConnect() {}, route() {}, send() {}, save() {}, s: {}, healer: {}, L: { busyNow: () => '' },
  P: { assistant: () => 'Nova', data: () => process.execPath, EARS: '', PY: '' }, fx() {}, isSpeaking: () => false, lastSayAt: () => 0, speechEndedAt: () => 0, company: (on) => out.company.push(on), toldToWait: () => waits, submit: (t, o) => out.signed.push(!o.noConsent) };
const mic = new EventEmitter(); require('child_process').spawn = () => ({ stdin: { writable: true, write: (l) => told.push(l.trim()) }, stdout: mic, stderr: new EventEmitter(), on() {} });
require('./app/features/ears/ear.js')(J); J.startEar(); const ev = (m) => mic.emit('data', JSON.stringify(m) + '\n');
ev({ e: 'ready' }); ev({ e: 'company' }); for (const text of ['Yes, go ahead.', "No, don't."]) ev({ e: 'text', text, bareyes: true, trigger: 'open' });
setTimeout(() => { waits = false; setTimeout(() => { out.room = told.filter((x) => /^room/.test(x)); console.log(JSON.stringify(out)); process.exit(0); }, 80); }, 80);"""
    p = subprocess.run(["node", "-e", js], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30)
    got = json.loads(p.stdout.strip().splitlines()[-1]) if p.stdout.strip() else {}
    check("the app hears of somebody else, signs a refusal where a yes is not signed, and tells the ears when they wait and when no more", got == {"company": [True], "signed": [False, True], "room": ["room waits", "room free"]}, str(got) + p.stderr[-400:])
    # the record of a bare yes: written, and no yes to the one place that decides (engine/guard/consent.py)
    req, sp = src("app", "core", "mind", "requests.js"), src("app", "features", "voice", "speech.js")
    check("a bare yes is written as not said for a permission", "opts.noConsent ? 'app'" in req and "noConsent: (!!m.bareyes || doubted) && !refuses(m.text)" in src("app", "features", "ears", "ear.js"))
    import consent, spoken, time
    with tempfile.TemporaryDirectory() as td, spoken.with_key():
        import datetime
        f = os.path.join(td, datetime.date.today().isoformat() + ".jsonl")
        since = time.time() - 1; consent.note_ask("guard", key="k", acts=[{"kind": "send", "target": "Sam"}], state=td)
        q = consent._questions(td)[-1]
        for extra, want in (({"via": "api"}, False), ({}, True)):
            open(f, "w", encoding="utf-8").write(json.dumps(spoken.line({"kind": "turn", "role": "user", "text": f"[yes {q['at']:.3f} {consent.mark(q)}] Yes, go ahead", "t": round(time.time() + 1), **extra})) + "\n")
            check(f"the guard reads it as {'a yes' if want else 'no yes'}", consent.answered_yes_since(since, td, state=td, mine=lambda k: k == "k")[0] is want)
    ear0 = src("app", "features", "ears", "ear.js")
    check("while something waits for a yes, a bare one is not passed on", 0 < ear0.index("J.asking.hear(m.text") < ear0.index("J.submit(m.text, { barge"))
    p = subprocess.run(["node", "-e", "const m = /asked = waits \\|\\| forThem \\|\\| (\\/.*\\/i)\\.test/.exec(require('fs').readFileSync('app/features/voice/speech.js', 'utf8')), r = eval(m[1]); console.log(JSON.stringify(['Shall I?', 'If you want it moved, say so.', 'Just say the word.', \"I'd say so.\", 'They say so.', 'The ferry is late.'].map((x) => r.test(x))))"], capture_output=True, text=True, encoding="utf-8", cwd=ROOT)
    check("\"say so\" asks as a question does, \"I'd say so\" does not", json.loads(p.stdout or "0") == [True, True, True, False, False, False], p.stdout + p.stderr[-300:])
    check("the ears are told that he asked", "if (asked) J.emit('asked')" in sp and "tellEar('answer 60')" in ear0)
    st, ear, page, desk = src("app", "core", "engine", "settings", "settings.js"), src("app", "features", "ears", "ear.js"), src("app", "features", "screen", "os", "web", "settings.js"), src("app", "core", "engine", "settings", "settingsdesk.js")
    check("By name is what everyone has until they choose", "if (s.talk !== 'open') s.talk = 'name'" in st)
    check("without a voiceprint it is not turned on", "voiceprint.npy" in ear and "ok: false" in ear)
    check("both are in Settings, under their names, with how long it stays open; the desk asks the ears, and a refusal is said on the line",
          "pick('talk', " in page and "['name', 'By name each time'," in page and "['open', 'Open conversation'" in page and "measure('openMinutes', 'Stays open'" in page
          and "const r = J.setTalk(v === 'open' ? 'open' : 'name'); if (!r.ok) return 'It must know your voice first." in desk)
