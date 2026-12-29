"""26 Dec 2026, "the voice transcription is misunderstanding my words quite a lot": on the saved clips the same model hears far
more of them right when it is told what is often said. What it is told also pulls unclear words towards it, so nothing in
there may be a yes: an unclear "Uh, yes..." had become "Yes, go ahead", a consent nobody gave."""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def run(check):
    src = open(os.path.join(ROOT, "app", "features", "ears", "listener.py"), encoding="utf-8").read()
    part = src[src.index("OFTEN = "):src.index('HOTWORDS_FILE = P.data("hotwords.txt")')]

    def told(name, words):
        env = {"wakename": type("W", (), {"spellings": staticmethod(lambda: name)}), "BASE_HOTWORDS": f"{name} {words}"}
        exec(part, env)
        return env["expect"]()
    one = told("Nova", "Spotify dock undock")
    check("the model is told his name, what is often said, and the person's own words",
          all(w in one for w in ("request to Nova,", "node", "auto mode", "low mode", "how long until it is done", "Spotify, dock, undock.")), one)
    check("a name of two words stays whole", "open Hey Nova, brain" in told("Hey Nova", "Spotify"), told("Hey Nova", "Spotify"))
    yes = re.compile(r"\b(yes|yeah|yep|ok|okay|sure|go ahead|do it|confirm\w*|send|delete|buy|stop it|proceed|please|go on|switch|turn)\b", re.I)
    check("nothing it is told is a yes, or lets something go", not yes.search(one), one)
    check("...and it is told so in English only, by both that listen: the first time and the second (other_hearing)", src.count('initial_prompt=expect() if lang == "en" else None') == src.count("initial_prompt=") == 2)
