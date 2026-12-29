"""Thirty made-up questions, in three languages, to a made-up brain (26 Dec 2026). They were written and fixed before the search
was changed: a change that finds fewer of them is not kept.
26 is what an answer of six passages found of them, with no other wordings: those are the AI's own to give."""
import unittest

from test_framework import Framework

from brain import mcp

PAGES = [
    ("me/home.md", "me", "The flat on Quay Street", "Home", "- The rent is 1450 a month, due on the first. (2026-02-01)\n- The boiler is serviced every October. (2025-10-04)\n- The landlord is [[harbour-lets]]. (2026-02-01)\n- The spare key is with [[robin]]. (2026-03-03)"),
    ("me/health.md", "me", "Teeth, knees and allergies", "Health", "- Is allergic to penicillin. (2025-05-05)\n- The knee was operated on in Bergen. (2025-07-12)\n- The dentist is Dr Imre Falk. (2026-01-20)"),
    ("me/money.md", "me", "Accounts and savings", "Money", "- Saves 300 a month for the boat. (2026-01-09)\n- The savings account is with Nordlys Bank. (2025-11-02)"),
    ("people/robin.md", "person", "Sam's flatmate Robin", "Robin", "- Moved in with Sam in May 2024. (2026-01-02)\n- Plays the cello in the town orchestra. (2026-04-14)\n- Does not eat fish. (2026-04-20)"),
    ("people/ada-lind.md", "person", "Sam's sister", "Ada Lind", "- Lives in Porto with two children. (2026-02-11)\n- Her birthday is on 9 August. (2026-02-11)"),
    ("organisations/harbour-lets.md", "organisation", "Lets the flat", "Harbour Lets", "- Repairs are reported by phone before noon. (2026-02-02)\n- Notice is three months. (2026-02-02)"),
    ("organisations/fjord-mutual.md", "organisation", "The insurer", "Fjord Mutual", "- Glasses are covered up to 200 a year. (2026-03-15)\n- The policy ends on 31 December. (2026-03-15)"),
    ("projects/kestrel.md", "project", "Restoring the old boat", "Kestrel restoration", "## Where it stands\n\n- The hull is sanded and primed. (2026-06-18)\n- The mast still has to be varnished. (2026-06-18)\n\n## Known\n\n- The engine is a Volvo Penta from 1998. (2026-05-02)\n- The sails were sewn by [[ada-lind]]. (2026-05-09)"),
    ("projects/bread-shop.md", "project", "A stall for bread at the market", "Bread stall", "## Where it stands\n\n- The permit for the Saturday market is granted. (2026-06-01)\n- The oven is not bought yet. (2026-06-01)\n\n## Known\n\n- Rye sells better than wheat. (2026-05-20)"),
    ("topics/bread.md", "topic", "How Sam bakes", "Bread", "- The dough rests a night in the fridge. (2026-01-30)\n- The starter is called Gustav. (2026-01-30)\n- Bakes at 240 degrees for forty minutes. (2026-02-14)"),
    ("topics/lisbon-trip.md", "topic", "The holiday in Portugal", "Trip to Lisbon", "- Flew from Oslo on 3 April. (2026-03-28)\n- The hotel was the Casa Azul in Alfama. (2026-04-08)\n- The tram was too full to be worth it. (2026-04-08)"),
    ("topics/coffee-machine.md", "topic", "Which machine and which beans", "Coffee machine", "- Chose the Lelit PL41 over the Gaggia because it heats faster. (2026-05-11)\n- Descale it every three months. (2026-05-11)"),
    ("topics/garden.md", "topic", "The balcony and the plants", "Garden", "- Tomatoes do badly on the north side. (2025-08-30)\n- The lemon tree comes in before the first frost. (2025-10-20)"),
    ("systems/printer.md", "system", "The printer in the study", "Printer", "- Takes the black cartridge 305XL. (2026-02-19)\n- Prints only after it is woken by the button. (2026-02-19)"),
]
# (what is asked, what the answer must hold, other wordings an AI would give with it)
ASKED = [
    ("rent flat month", "1450", ["lease cost"]), ("boiler service", "every October", ["heating maintenance"]), ("spare key", "with [[robin]]", ["second key"]),
    ("penicillin allergy", "allergic to penicillin", ["medicine reaction"]), ("knee operation where", "Bergen", ["surgery"]), ("dentist name", "Imre Falk", ["teeth doctor"]),
    ("savings bank account", "Nordlys", ["money bank"]), ("Robin instrument", "cello", ["music plays"]), ("what does Robin not eat", "fish", ["food"]),
    ("sister birthday", "9 August", ["Ada Lind"]), ("where does Ada live", "Porto", ["sister lives"]), ("landlord notice period", "three months", ["Harbour Lets notice"]),
    ("glasses insurance cover", "200 a year", ["Fjord Mutual"]), ("when does the policy end", "31 December", ["insurance ends"]), ("boat mast", "varnished", ["Kestrel"]),
    ("boat engine", "Volvo Penta", ["motor"]), ("who made the sails", "ada-lind", ["sewn sails"]), ("market permit", "is granted", ["bread stall Saturday"]),
    ("sourdough starter name", "Gustav", ["bread starter"]), ("oven temperature bread", "240 degrees", ["bakes degrees"]), ("hotel Lisbon", "Casa Azul", ["Alfama"]),
    ("which espresso machine did we choose", "Lelit PL41", ["coffee machine"]), ("printer ink", "305XL", ["cartridge"]), ("tomatoes balcony", "north side", ["garden"]),
    ("loyer de l'appartement", "1450", ["rent flat"]), ("date d'anniversaire d'Ada", "9 August", ["birthday"]), ("quel hotel a Lisbonne", "Casa Azul", ["hotel Lisbon"]),
    ("qual o motor do barco", "Volvo Penta", ["boat engine"]), ("alergia a penicilina", "allergic to penicillin", ["penicillin allergy"]), ("quando acaba a apolice do seguro", "31 December", ["insurance policy ends"]),
]


class Answers(Framework):
    def setUp(self):
        super().setUp()
        for path, *rest in PAGES:
            self.page(path, *rest)

    def found(self, words=False):
        """How many of them the answer holds, and the longest answer's characters."""
        said = [(mcp._search({"question": q, **({"words": more} if words else {})}).partition("\n\nMORE:")[0], wants) for q, wants, more in ASKED]
        return [q for (text, wants), (q, *_) in zip(said, ASKED) if wants not in text], sum(len(text) for text, _ in said) // len(said)

    def test_it_finds_as_many_as_before(self):
        missed, _ = self.found()
        self.assertGreaterEqual(len(ASKED) - len(missed), 26, missed)
        missed, _ = self.found(words=True)
        self.assertGreaterEqual(len(ASKED) - len(missed), 30, missed)

    def test_it_says_how_old_what_else_and_what_it_did_not_find(self):
        said = mcp._search({"question": "boat varnish zeppelin", "k": 1})
        self.assertIn("--- kestrel (project, 2026-06-18)", said)
        self.assertRegex(said, r"\nMORE: .*\[\[sailing\]\]")
        self.assertRegex(said, r"\nNEAR: .*\[\[ada-lind\]\]")
        self.assertTrue(said.endswith("Not found in what I may show you: zeppelin"), said)
        self.page("topics/kite.md", "topic", "A kite", "Kite", "It is red.")
        self.assertIn("--- kite (topic, undated)", mcp._search({"question": "kite"}))
        self.assertIn("[[home]]", mcp._search({"question": "notice repairs phone"}))
        self.assertEqual(mcp._search({"question": "zeppelin"}).count("zeppelin"), 1)


if __name__ == "__main__":
    unittest.main()
