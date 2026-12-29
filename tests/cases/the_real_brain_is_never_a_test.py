"""23 Dec 2026: what the assistant knows about a person is in a folder of their own, ~/Brain (~/not-skynet-brain), outside the instance that
the self-test replaces with a throwaway one. Every update runs these tests on the person's own PC: one test that writes a
page or forgets a phrase must never do it in the real pages."""
import os


def run(check):
    whole = lambda p: os.path.normcase(os.path.realpath(p))         # (a folder may be given by its short name: RUNNER~1)
    real, home = whole(os.path.expanduser("~")), whole(os.environ["NOTSKYNET_HOME"])
    for name in ("BRAIN_HOME", "BRAIN_SETTINGS"):
        given = whole(os.environ.get(name) or real)
        theirs = [os.path.join(real, d) for d in ("not-skynet-brain", "brain", ".brain")]
        check(f"the tests run with a throwaway {name}", os.environ.get(name) and os.path.dirname(given) == home and not any(f"{given}{os.sep}".startswith(t + os.sep) for t in theirs), f"{given} in {home}")
