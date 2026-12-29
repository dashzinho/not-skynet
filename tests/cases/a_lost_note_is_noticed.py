"""23 Dec 2026: the nightly tidy is undone when recall gets worse, and recall was measured on the record too, which a
tidy never touches: a brain with every note deleted still passed 13 of its 21 checks. The checks now ask the notes and
the profile only. Here on an invented brain where everything in the notes was also said in conversation: each note
taken away in turn is noticed, two notes merged into one are not a loss, and a check that proves nothing is refused."""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOTES = {     # note -> (what it says, a question about it, what the answer holds)
    "notes/boiler.md": ("The boiler was fixed by Marek; the part that broke was the expansion valve.", "what broke in the boiler", "expansion valve"),
    "notes/garden.md": ("The garden shed gets a roof of bitumen felt, ordered in green.", "what goes on the shed roof", "bitumen felt"),
    "notes/bike.md": ("The gravel bike is a Kona Rove, frame size 54, bought used.", "which gravel bike did we choose", "Kona Rove"),
    "notes/piano.md": ("Piano lessons are on Tuesdays with Ilse, at the school by the river.", "who teaches the piano", "Ilse"),
    "research/kettles.md": ("Of the kettles compared, the Fellow Stagg pours best and holds its heat.", "which kettle was best", "Fellow Stagg"),
    "research/tents.md": ("For two people the lightest tent compared was the Durston X-Mid.", "which tent is the lightest", "Durston"),
}


def run(check):
    home = tempfile.mkdtemp(prefix="assistant-lostnote-")
    B = os.path.join(home, "brain")
    env = {**os.environ, "NOTSKYNET_HOME": home, "PYTHONUTF8": "1"}

    def write(rel, text):
        p = os.path.join(B, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8").write(text)

    def tool(name, *args):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "app", "core", "memory", "record", name), *args], capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
        return r.stdout.strip() or r.stderr[-300:]

    def note(rel, *said):
        write(rel, "---\nsources: [r-1]\nupdated: 2026-12-20\n---\n# " + os.path.basename(rel)[:-3] + "\n" + "\n".join(said) + "\n")

    write("profile.md", "# Sam\n- Lives in Oslo and likes to ask before he buys.\n")
    write("raw/2026-12-20.jsonl", "".join(json.dumps({"id": f"r-20261220-{i:06d}", "t": 1766200000 + i * 900, "kind": "turn", "role": "user", "text": f"{q}? {said}"}) + "\n"
                                          for i, (said, q, _e) in enumerate(NOTES.values())))
    write("journal/2026-12-20.md", "\n".join(f"- {said}" for said, _q, _e in NOTES.values()))
    for rel, (said, _q, _e) in NOTES.items():
        note(rel, said)
    added = [tool("checks.py", "add", q, e) for _s, q, e in NOTES.values()]
    whole = json.loads(tool("checks.py", "--json"))
    check("each check passes while its note is there", added == ["added"] * 6 and len(whole["ok"]) == 6, str([added, whole]))

    seen = []
    for rel, (said, q, _e) in NOTES.items():
        os.remove(os.path.join(B, *rel.split("/")))
        if q not in json.loads(tool("checks.py", "--json"))["ok"]:
            seen.append(rel)
        note(rel, said)
    check("a note taken away is noticed, though the record and the journal still say the same", len(seen) == 6, str(seen))

    os.remove(os.path.join(B, "notes", "garden.md")); os.remove(os.path.join(B, "notes", "boiler.md"))
    note("notes/house.md", NOTES["notes/garden.md"][0], NOTES["notes/boiler.md"][0])
    after = json.loads(tool("checks.py", "--json"))
    check("two notes merged into one lose nothing", sorted(after["ok"]) == sorted(whole["ok"]), str(after["failed"]))

    r = tool("checks.py", "add", "does he buy at once", "the")
    check("a check whose answer turns up for every other question is refused, and says why", r.startswith("not added") and "only this answer has" in r
          and json.loads(tool("checks.py", "--json"))["total"] == 6, r)

    note("notes/skates.md", "The ice skates are in the cellar behind the paint, size 43; they were sharpened last winter and the left lace is worn.")
    r = tool("checks.py")
    check("the notes no check would miss are named, so the next check can be about one", "no check would miss: notes/skates.md" in r, r)
