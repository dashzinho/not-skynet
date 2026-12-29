"""23 Nov 2026: he told Assistant five times that Discord could be restarted and was asked again each time. The yes-check
(app/core/engine/guard/consent.py, shared by the safety guard and by app CLIs) only knew a short answer opening with a yes word:
permission given as a sentence did not count. Permission in so many words now counts; a no, a condition, a question or
a change in it still never does."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    sys.path.insert(0, os.path.join(ROOT, "app", "core", "engine", "settings"))
    import consent
    yes = ["Uh, you can restart Discord, by the way.",
           "Yes, you have my approval to force close Discord and launch it with the debugging switch on.",
           "I say yes.", "Say yes.", "Assistant, you have my permission.", "I approve.", "Approved.", "You may send it.",
           "Yes, go ahead and close it completely and reopen it, that is fine with me.", "yes", "Assistant, yes please", "podes"]
    no = ["You can tell me what it does.", "You can do it later.", "You can, but change the end.", "You cannot.", "You can't restart it.",
          "Yes, you have my approval if you save my work first.", "I don't approve.", "I approve only the first one.",
          "Say what?", "This again.", "Thank you very much.", "You can restart it? Really?", "Not approved.", "You may not.",
          "Okay so I was thinking about the weekend and what we could do with the parcel that arrives on Saturday",
          "Yes yes very nice and then I was thinking about the weekend and what we could do with the parcel that arrives on Saturday and the other one that is late and the shoes"]
    bad_yes = [t for t in yes if not consent.said_yes(t)]
    bad_no = [t for t in no if consent.said_yes(t)]
    check("permission given as a sentence is a yes (\"you can restart Discord\", \"yes, you have my approval to ...\", \"I say yes\")", not bad_yes, str(bad_yes))
    check("...and a no, a condition, a question, a putting-off or plain talk in it still is not", not bad_no, str(bad_no))
    # Answers to a question that wants a yes, as they are heard: the wake word misheard in front, a word doubled or
    # tacked on at the end. Every one of these is a yes, and a check that is too strict refuses some of them.
    his = ["A Assistant, yes.", "A Assistant? Yes.", "Eh Assistant? Yes.", "Hey Assistant, yes", "And Assistant, yes.", "Assistant, yes.", "I said yes.", "It is okay.", "Yes, I said that.",
           "Go ahead. Yes, I said yes. You can do it.", "Yes, send it, no.", "Assistant, yes, send, no.", "Yes and Now", "Yes, and now.", "Yes, you can.", "Yeah, do that, yes, please.",
           "Yeah, go ahead.", "Yep, go ahead.", "Assistant, yep, close it.", "Yes, go and do that.", "Okay, do it.", "Oh yes.", "Mm, yes.", "That's correct.",
           "Yes, that's right.", "I do.", "Just run it.", "Exactly.", "Hi Assistant, yes please", "Yes, Assistant, go ahead."]
    his_not = ["And Assistant, yes, and no.", "Assistant, yes, and, no.", "Yes and no.", "Yes, but you should only send a message if a parcel has been delivered.",
               "No, you can, you should only run for the next three days only. But yes, you are allowed to do that.",
               "Yeah but like again like this sort of stuff you should just send without my authorization",
               "Assistant, no, no need.", "Uh, no, no, no, no, it's okay, I'll buy it then.",
               "I don't know, I will wait.", "Yeah, but I'm not going to say for the time being.", "Assistant.", "Hey Assistant.", "Oh no.", "Assistant, what?", "I do not.", "Just run it later.",
               "A Assistant? No.", "Yes Assistant, but not now."]
    missed = [t for t in his if not consent.said_yes(t)]
    wrong = [t for t in his_not if consent.said_yes(t)]
    check("every plain yes is a yes, however the wake word in front of it was heard (\"A Assistant, yes.\", \"A Assistant? Yes.\", \"Oh yes\", \"That's correct\")", not missed, str(missed))
    check("...and an answer that is not a plain yes (a yes with a change, a yes and no, his name alone) still is not", not wrong, str(wrong))
