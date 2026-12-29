"""16 Dec 2026: his natural voice can chuckle, sigh and sound surprised (Chatterbox Turbo's own tags), and he was told
to, about one reply in four or five. In four weeks he did it nine times in some 4,800 replies. The line before told
him to write "no symbols or stage directions", and a tag looks like both; and nothing showed him what one is like.

Now the instructions say the tags are the one exception, where they go, and show four of them in a sentence."""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    ins = open(os.path.join(ROOT, "starter", "brain", "instructions.md"), encoding="utf-8").read()
    tags = set(re.findall(r"'([^']+)'", re.search(r"const TAGS = \[(.*?)\]", open(os.path.join(ROOT, "app", "core", "engine", "settings", "text.js"), encoding="utf-8").read()).group(1)))
    line = next((l for l in ins.split("\n") if l.startswith("- Your natural voice makes real sounds")), "")
    named = set(re.findall(r"\[([a-z ]+)\]", line))
    check("the line is there, and every sound it names is one the voice has", bool(line) and named and named <= tags, str(sorted(named - tags)))
    shown = re.findall(r'"\[([a-z ]+)\] [A-Z][^"]{8,60}"', line)
    check("four of them are shown in a sentence, at its start", len(shown) >= 4 and len(set(shown)) >= 4, str(shown))
    check("it says they are the exception to the rule against symbols and stage directions", "the one exception" in line and "stage directions (your voice's own sounds apart, below)" in ins, "")
    check("how often, and when never, are still said", "Every reply carries at least one" in line and "four at most" in line and "except in a sad or serious moment" in line, "")
    check("the line stays short (it is read with every request)", len(line) < 760, str(len(line)))
