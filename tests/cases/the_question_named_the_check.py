"""26 Dec 2026, a week of his own logs: "His messages are very confusing." Of fourteen questions asked for their yes
by voice, ten spoken lines were about what held the action ("my safety check", "the guard", a confirmation that had
"lapsed") and not about the action; they said twice that they did not follow. Four actions each took four to six
exchanges: a question nobody could answer with a yes ("is that a yes, or ...?"), then the same thing asked again in
other words. The words came from the mind's own instructions, which named the check and did not say how to ask.
And in talk about code, 8 of the week's 15 cuts for length fell in ten minutes: five to seven sentences of file and
commit names, read out. The instructions now say how a yes is asked for, and that such findings go on a page.
The guard itself, and what counts as a yes, are untouched: this is wording for the mind."""
import hashlib, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    t = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    safety = t[t.index("\nSAFETY"):]
    check("the mind is no longer handed the words for what holds an action", "A safety check blocks" not in t and '"for the safety check"' not in t, "")
    check("the app asks for a yes, never he: he does the step, says nothing about it and ends his turn", "the app itself asks them, hears the answer and tells you. NEVER ask for a yes yourself: say nothing about it and end your turn" in safety, "")
    check("where he does ask himself: one plain sentence they can answer with yes or no, never about what holds it", "one plain sentence, twelve words at most, answered by yes or no, never an either-or" in safety and "Never mention a check, a guard, or that something was held" in safety, "")
    check("one question for a whole job, put before it begins", "BEFORE you begin, in one question" in safety and "askctl.py job --act" in safety and "One yes covers it to the end" in safety, "")
    check("the old marker opens nothing, and he is told so", "The old marker # assistant-confirmed does nothing" in safety and "run it again with the marker" not in safety, "")
    check("findings in code, git and files go on a page, with a verdict of two sentences said",
          "What you found in code, git or files" in t and "two sentences" in t[t.index("What you found in code, git or files"):][:400], "")
    check("he knows the limits: forty words, seventy-five when they cannot see the screen", "the app cuts what goes beyond forty (seventy-five when they cannot see your screen)" in t, "")
    # (the instructions of an instance nobody edited follow the product: starter/manifest.json knows this version)
    man = json.load(open(os.path.join(ROOT, "starter", "manifest.json"), encoding="utf-8"))
    h = hashlib.sha256(t.replace("\r\n", "\n").encode("utf-8")).hexdigest()
    known = json.dumps(man)
    check("this version of the instructions is in the seed manifest", h in known, h[:12])
