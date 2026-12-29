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
    check("how a yes is asked for: the action in one sentence, then one short question they can answer with yes or no, last",
          "How you ask for their yes" in safety and "the question is your last words" in safety and "twelve words at most" in safety and "answer with yes or no" in safety, "")
    check("...never about what holds it", "Never mention a check, a guard, a marker, a confirmation" in safety, "")
    check("...one question for one action, and no either-or", "One question for one action" in safety and "never an either-or" in safety, "")
    check("...and an answer that did not count is not explained: the same plain question once more", "do not explain why" in safety, "")
    # (review, the same day: "not one for each step" read as one yes for several risky steps, where the guard holds
    # each command by itself; and twelve words are for the question, not for what is said before it)
    check("one question is not one yes for several things: the sentence names everything that needs their yes, and a step held afterwards is asked for by itself",
          "not one for each step" not in safety and "naming everything that needs their yes" in safety and "a step held afterwards is asked for by itself" in safety, "")
    check("the rule that the yes comes before the marker is as it was", "only after they say yes run the same command again with  # assistant-confirmed  appended" in safety
          and "Never add that marker before they agree." in safety and "a rewritten command is a new one and is held again" in safety, "")
    check("findings in code, git and files go on a page, with a verdict of two sentences said",
          "What you found in code, git or files" in t and "two sentences" in t[t.index("What you found in code, git or files"):][:400], "")
    check("the limit they asked for stays: seventy-five words", "the app cuts what goes beyond seventy-five" in t, "")
    # (the instructions of an instance nobody edited follow the product: starter/manifest.json knows this version)
    man = json.load(open(os.path.join(ROOT, "starter", "manifest.json"), encoding="utf-8"))
    h = hashlib.sha256(t.replace("\r\n", "\n").encode("utf-8")).hexdigest()
    known = json.dumps(man)
    check("this version of the instructions is in the seed manifest", h in known, h[:12])
