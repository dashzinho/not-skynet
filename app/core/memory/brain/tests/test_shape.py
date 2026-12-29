"""The shape the brain gives itself: app/core/memory/write/shape.py and read/measure.py. No AI is asked."""
import json
import os
import re
import sys
import subprocess
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(tmp.name) / "none"), str(Path(tmp.name) / "none")
from brain import conversations, feed, measure, search, settings, shape, start, store, tend, write  # noqa: E402
from life import Life  # noqa: E402
from test_brain import checked  # noqa: E402

BOAT, BREAD, JOB = ["boat", "mast", "sails", "engine"], ["dough", "oven", "mill"], ["offer", "salary", "letter"]


def change(out=(), **new):
    return {"out": list(out), "in": [{"name": n.replace("_", " "), "about": f"All about {n}", "pages": p} for n, p in new.items()]}


class Shape(unittest.TestCase):
    def setUp(self):
        checked(self)
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.dir.cleanup)
        os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(self.dir.name) / "Brain"), str(Path(self.dir.name) / "set")
        start.start()
        for p in BOAT + BREAD + JOB:
            write.create("topic", p, f"What is known of the {p}", ["Noted."], "x", "a test")
        self.asked = 0

    def talk(self, *uses, times=12):
        for _ in range(times):
            for u in uses:
                measure.used((p for p in u), f"talk {time.perf_counter_ns()}")

    def night(self, *changes):
        def ask(system, text):
            self.asked += 1
            self.text = text
            return {"changes": list(changes)}
        return shape.night(ask, lambda x: None)

    def groups(self):
        return {n: sorted(g["pages"]) for n, g in store.groups(store.pages()).items()}

    def test_a_group_that_use_bears_out_is_made_and_one_that_it_does_not_is_not(self):
        self.talk(BOAT[:3], BOAT[1:], BREAD)
        self.night(change(Mixed=["boat", "dough", "offer"]), change(The_boat=BOAT))
        self.assertEqual(self.groups(), {"The boat": sorted(BOAT)})
        self.assertNotIn("comes up", self.text)         # (the AI is not told what decides)

    def test_nothing_is_done_before_there_is_enough_to_judge_by(self):
        measure.used(BOAT, "one")
        self.assertEqual(self.night(change(The_boat=BOAT)), [])
        self.assertEqual(self.asked, 0)

    def test_a_group_is_split_joined_and_dropped(self):
        shape.save({"All": {"about": "x", "pages": {*BOAT, *BREAD}, "finds": False}, "Half": {"about": "x", "pages": {"offer", "salary"}, "finds": False}, "Rest": {"about": "x", "pages": {"letter", "mill"}, "finds": False}}, "t")
        self.talk(BOAT, BREAD, JOB)
        self.night(change(["All"], Boat=BOAT, Bread=BREAD), change(["Half", "Rest"], Work=JOB))
        self.assertEqual(self.groups(), {"Boat": sorted(BOAT), "Bread": sorted(BREAD), "Work": sorted(JOB)})
        shape.save({"Odd": {"about": "x", "pages": {"boat", "salary", "mill"}, "finds": False}}, "t")
        self.night(change(["Odd"]))
        self.assertIn("Odd", self.groups())             # (two changes of groups there are, that is all for this week)
        tend._note("shape", "recut", [(date.today() - timedelta(7)).isoformat()] * 2)
        shape.save({"Odd": {"about": "x", "pages": {"boat", "salary", "mill"}, "finds": False}}, "t")
        self.night(change(["Odd"]))
        self.assertEqual(self.groups(), {})

    def test_a_group_lies_in_a_wider_one_as_deep_as_it_goes_and_the_map_shows_it(self):
        g = lambda *p: {"about": "x", "pages": set(p), "finds": False}
        shape.save({"Wide": g(*BOAT, *BREAD), "Boat": g(*BOAT), "Rig": g("mast", "sails")}, "t")
        self.assertEqual(store.nested(store.groups(store.pages())), [((), "Wide"), (("Wide",), "Boat"), (("Wide", "Boat"), "Rig")])
        there = store.index(store.pages())
        self.assertLess(there.index("## Wide"), there.index("### Boat"))
        self.assertLess(there.index("### Boat"), there.index("#### Rig"))
        for p in BOAT + BREAD + JOB:
            self.assertEqual(there.count(f"[[{p}]]"), 1, p)

    def test_a_page_that_names_a_group_and_more_stands_over_it(self):
        write.create("topic", "crafts", "What they make", ["Boats: [[boat]], [[mast]].", "Bread: [[dough]].", "Once at [[offer]]."], "x", "a test")
        now = {"Boat": self.group(*BOAT, "crafts")}
        shape.save(now, "t")
        self.talk(BOAT, JOB)
        for no in (change(Crafts=[*BOAT, "crafts", "mill"]), change(Crafts=[*BOAT, "crafts"])):
            self.talk(BOAT, times=2)
            self.night(no)          # (the mill is named nowhere; the last is the group there is)
            self.assertEqual(self.groups(), {"Boat": sorted([*BOAT, "crafts"])})
        self.talk(BOAT, times=2)
        self.night(change(Crafts=[*BOAT, "crafts", "dough", "mill"]))      # (without the mill it is right)
        both = {"Boat": sorted(BOAT), "Crafts": sorted([*BOAT, "crafts", "dough"])}
        self.assertEqual(self.groups(), both)
        self.night()
        self.assertEqual(self.groups(), both)
        write.create("topic", "rudder", "Steers", ["Of the [[boat]] and the [[mast]]."], "x", "a test")
        self.talk([*BOAT, "rudder"], times=60)
        self.night()
        self.assertEqual([n for n, p in self.groups().items() if "rudder" in p], ["Boat", "Crafts"])

    def test_pages_in_no_group_that_are_linked_need_little_proof(self):
        write.create("person", "robin", "A friend", ["Works the [[mill]]."], "x", "a test")
        write.create("person", "sam", "A brother", ["Is there."], "x", "a test")
        write.create("topic", "flat", "Where they live", ["With [[robin]]."], "x", "a test")
        write.remember("Lives with [[robin]]; the brother is [[sam]].", "about", "x", "a test", True)
        shape.save({"Bread": self.group(*BREAD)}, "t")
        self.talk(BREAD, times=2)
        self.night(change(Home=["flat", "robin", "offer"]), change(Bakers=["robin", "mill"]))      # (the offer hangs on nothing, the mill has its group)
        self.assertEqual(list(self.groups()), ["Bread"])
        self.talk(BREAD)
        self.night(change(Home=["flat", "robin", "sam", "mill"]))
        self.assertEqual(self.groups(), {"Bread": sorted(BREAD), "Home": ["flat", "robin", "sam"]})

    def test_what_use_bears_out_is_not_cut_down_to_what_the_pages_say(self):
        write.create("topic", "chess", "A game", ["Old."], "x", "a test")
        write.create("topic", "games", "The games", ["One: [[boat]], [[mast]].", "Also [[chess]]."], "x", "a test")
        write.create("topic", "handheld", "To play on", ["For [[chess]]."], "x", "a test")
        shape.save({"Boat": self.group(*BOAT), "Bread": self.group(*BREAD)}, "t")
        self.talk(BOAT, times=30)
        self.talk(["boat", "mast", "games", "chess", "handheld"], times=20)
        self.talk(["offer", "salary", "mill"], times=40)
        self.night(change(Games=[*BOAT, "games", "chess", "handheld"]), change(Work=["offer", "salary", "mill"]))
        self.assertEqual({n: p for n, p in self.groups().items() if n != "Bread"}, {"Boat": sorted(BOAT), "Games": sorted([*BOAT, "games", "chess", "handheld"]), "Work": ["mill", "offer", "salary"]})

    def test_what_was_taken_back_does_not_come_by_way_of_a_group_within(self):
        shape.save({"Wide": self.group(*BOAT[:3], "dough", "mill"), "Rig": self.group("mast", "sails")}, "t")
        tend._note("not", "put", [["engine", *BOAT[:3], "dough", "mill"]])
        self.talk(["mast", "sails", "engine"], times=30)
        self.night()
        self.assertEqual(self.groups()["Wide"], sorted([*BOAT[:3], "dough", "mill"]))
        self.assertTrue(shape.refused_change({"out": ["Rig"], "in": [{"name": "Rig", "about": "x", "pages": {"mast", "sails", "engine"}}]}, store.groups(store.pages())))

    def test_a_page_that_stands_over_groups_leaves_them_at_every_depth(self):
        write.create("topic", "crafts", "What they make", ["Boats: [[boat]], [[mast]].", "Bread: [[dough]]."], "x", "a test")
        now = {"Boat": self.group(*BOAT, "crafts"), "Rig": self.group("mast", "sails", "crafts")}
        over = shape._over({"out": [], "in": [{"name": "Crafts", "about": "x", "pages": {*BOAT, "crafts", "dough"}}]}, now, shape.living(store.pages()))
        self.assertEqual(store.nested(shape.changed(now, over)), [((), "Crafts"), (("Crafts",), "Boat"), (("Crafts", "Boat"), "Rig")])

    def test_a_group_that_outgrows_the_wider_one_does_not_double_it(self):
        now = {"Wide": self.group(*BOAT[:3], "dough"), "Boat": self.group(*BOAT[:3])}
        after = shape.changed(now, {"out": ["Boat"], "in": [{"name": "Boat", "about": "x", "pages": {*BOAT, "dough"}}]})
        self.assertEqual(after["Wide"]["pages"], {*BOAT[:3], "dough"})

    def test_a_group_that_changes_stays_in_the_wider_one(self):
        shape.save({"Wide": self.group(*BOAT[:3], "dough"), "Boat": self.group(*BOAT[:3])}, "t")
        after = shape.changed(store.groups(store.pages()), change(["Boat"], Vessel={*BOAT}))
        self.assertEqual(store.nested(after), [((), "Wide"), (("Wide",), "Vessel")])

    def test_a_new_page_finds_its_group_only_when_it_is_clear(self):
        shape.save({"Boat": {"about": "x", "pages": {"boat", "mast", "sails"}, "finds": False}, "Bread": {"about": "x", "pages": set(BREAD), "finds": False}}, "t")
        self.talk(["engine", "boat", "mast"], ["engine", "sails"], times=8)
        self.talk(["offer", "boat"], ["offer", "dough"], times=8)
        self.night()
        self.assertEqual(self.groups(), {"Boat": sorted(BOAT), "Bread": sorted(BREAD)})

    def test_one_person_alone_does_not_say_where_a_page_belongs(self):
        write.create("person", "robin", "A friend", ["Is there."], "x", "a test")
        shape.save({"Home": self.group("robin", "dough", "mill"), "Boat": self.group(*BOAT)}, "t")
        self.talk(["offer", "robin"], ["salary", "dough"], times=8)
        self.night()
        self.assertEqual(self.groups()["Home"], ["dough", "mill", "robin", "salary"])        # (the same tie to a thing is enough)
        self.talk(["offer", "robin", "mill"], times=8)
        self.night()
        self.assertIn("offer", self.groups()["Home"])

    def test_a_page_between_the_parts_of_one_wider_group_lies_beside_them(self):
        shape.save({"Wide": self.group(*BOAT, *BREAD), "Boat": self.group(*BOAT), "Bread": self.group(*BREAD), "Job": self.group("salary", "letter")}, "t")
        self.talk(["offer", "boat", "mast"], ["offer", "dough", "oven"], times=8)
        self.night()
        self.assertEqual([n for n, p in self.groups().items() if "offer" in p], ["Wide"])
        shape.save({"Wide": self.group(*BOAT, *BREAD), "Boat": self.group(*BOAT), "Bread": self.group(*BREAD), "Job": self.group("salary", "letter")}, "t")
        self.talk(["offer", "salary", "letter"], times=8)        # (a rival that lies outside it)
        self.night()
        self.assertEqual([n for n, p in self.groups().items() if "offer" in p], [])

    def test_a_rival_that_lies_half_in_the_wider_group_is_one_too(self):
        shape.save({"Wide": self.group(*BOAT, *BREAD), "Boat": self.group(*BOAT), "Bread": self.group(*BREAD), "Job": self.group("salary", "letter", "mast")}, "t")
        self.talk(["offer", "boat", "mast"], ["offer", "dough", "oven"], times=8)
        self.night()
        self.assertEqual([n for n, p in self.groups().items() if "offer" in p], [])

    def test_a_group_and_a_page_or_two_more_is_that_group(self):
        shape.save({"Boat": self.group("boat", "mast")}, "t")
        self.talk(BOAT, BREAD)
        self.night(change(Vessel=BOAT))
        self.assertEqual(self.groups(), {"Boat": sorted(BOAT)})
        self.talk(BOAT, BREAD, times=4)
        self.night(change(Rig=BOAT[:2]), change(Baking=BREAD))         # (nor one within it that leaves it a page or two)
        self.assertEqual(self.groups(), {"Baking": sorted(BREAD), "Boat": sorted(BOAT)})
        # (a whole other group is no page or two more: the wider one stands over both)
        both = {"Boat": self.group(*BOAT), "Flour": self.group("dough", "mill")}
        wide = {"out": [], "in": [{"name": "Wide", "about": "x", "pages": {*BOAT, "dough", "mill"}}]}
        self.assertEqual(shape._same(wide, both), wide)

    def test_the_ai_is_not_asked_while_nothing_new_came_up(self):
        self.talk(BOAT, BREAD)
        self.night()
        measure.used(["boat"], "one page alone")
        self.night()
        self.assertEqual(self.asked, 1)
        self.talk(["boat", "mast"], times=1)
        self.night()
        self.assertEqual(self.asked, 2)

    def test_a_group_that_was_taken_apart_does_not_come_back_the_same_week(self):
        shape.save({"Sea": self.group("boat", "mast", "dough", "oven")}, "t")
        self.talk(BOAT, BREAD)
        self.night(change(["Sea"], Boat=BOAT, Bread=BREAD))
        self.assertEqual(sorted(self.groups()), ["Boat", "Bread"])
        now = store.groups(store.pages())
        back = lambda: shape.refused_change({"out": [], "in": [{"name": "sea", "about": "x", "pages": {"boat", "mast", "dough"}}]}, now)
        self.assertTrue(back())
        tend._note("not", "gone", [[(date.today() - timedelta(shape.APART)).isoformat(), *it[1:]] for it in tend.no("gone")])
        self.assertFalse(back())

    def test_what_the_pages_say_does_not_overrule_their_life(self):
        """A made-up life, and links that go by something else than what belongs together."""
        repaired = 0
        for seed in range(60):
            it = Life(seed, stray=.1)
            pages, wrong = dict.fromkeys(it.pages), {n: {"pages": p} for n, p in it.kinds(4).items() if len(p) > 1}
            right = {n: {"pages": p} for n, p in it.theme.items()}
            links = [{p, q} for g in wrong.values() for p in g["pages"] for q in g["pages"] if p < q]
            it.rnd.shuffle(links)
            few, talks = it.talks(8), it.talks(200)
            if len(few + links[:120]) and measure.clearly(*(measure.surprise(shape._sets(s), few + links[:120], pages) for s in (right, wrong))):
                self.assertFalse(shape.borne(right, wrong, few, pages), seed)
            self.assertFalse(shape.borne(right, wrong, talks, pages), seed)
            self.assertTrue(shape.borne(wrong, right, talks, pages), seed)
            repaired += measure.clearly(*(measure.surprise(shape._sets(s), talks + links[:40], pages) for s in (wrong, right)))
        self.assertGreater(repaired, 55)
        self.assertTrue(shape.borne({"A": {"pages": {"a", "b"}}}, {"A": {"pages": {"a", "b", "c"}}}, [{"a", "b"}] * 9, dict.fromkeys("abcdef")))         # (c never came up: life says nothing of it)

    def test_a_group_that_is_there_twice_becomes_one(self):
        (store.home() / "checks.jsonl").write_text('{"q": "maritime", "expect": "dough"}\n', encoding="utf-8")
        twice = {"Wide": self.group(*BOAT), "Boat": self.group(*BOAT[:3]), "All bread": self.group(*BREAD), "Maritime": self.group(*BREAD[:2], finds=True),
                 "Work": self.group(*JOB), "Mine": {**self.group(*JOB[:2]), "theirs": {"name": True, "pages": set(), "not": set()}}}
        shape.save(twice, "t")
        self.talk(BOAT, BREAD, JOB)
        ask = lambda s, t: {}
        conversations.tidy(0, lambda x: None, ask)
        # (a question would lose its answer; the person named it)
        self.assertEqual(self.groups(), {n: sorted(g["pages"]) for n, g in twice.items() if n != "Boat"})
        self.assertTrue(conversations.undo().ok)
        self.talk(BOAT, times=4)
        conversations.tidy(0, lambda x: None, ask)
        self.assertEqual(sorted(self.groups()), sorted(twice))

    def test_what_was_tried_in_vain_is_not_measured_again_before_there_is_more(self):
        self.talk(BREAD)
        measure.used(["mill", "offer"], "stray")
        bad = change(Mixed=["mill", "offer"])
        self.night(bad)
        self.night(bad)
        self.assertEqual(self.asked, 1)
        self.assertIn(shape._key({"out": [], "in": [{"name": "Mixed", "pages": {"mill", "offer"}}]}), tend._state()["shape"])

    def test_answers_of_an_ai_that_make_no_sense_change_nothing(self):
        self.talk(BOAT)
        for odd in (None, "x", [1], [{"out": ["No such"], "in": []}], [{"out": [], "in": [{"name": "A", "about": "b", "pages": ["boat"]}]}], [{"out": [], "in": [{"name": "A", "about": "b", "pages": ["boat", "nothing"]}]}],
                    [{"out": [], "in": [{"name": "", "about": "b", "pages": BOAT}]}], [{"out": [], "in": [{"name": "A", "about": "b", "pages": BOAT}, {"name": "a", "about": "b", "pages": BOAT}]}], [{"in": 3, "out": 4}]):
            (settings.folder() / "tend.json").unlink(missing_ok=True)
            self.assertEqual(shape.night(lambda s, t: {"changes": odd}, lambda x: None), [], odd)
        self.assertEqual(self.groups(), {})

    def test_no_page_is_touched_and_undo_takes_it_back_for_good(self):
        self.talk(BOAT)
        before = {p.id: p.path.read_bytes() for p in store.pages().values()}
        ask = lambda s, t: {"changes": [change(The_boat=BOAT)]} if s == shape.PROPOSE else {}
        conversations.tidy(0, lambda x: None, ask)
        self.assertEqual(list(self.groups()), ["The boat"])
        self.assertEqual(before, {p.id: p.path.read_bytes() for p in store.pages().values()})
        self.assertTrue(conversations.undo().ok)
        self.assertEqual(self.groups(), {})
        self.talk(BOAT, BREAD)
        conversations.tidy(0, lambda x: None, lambda s, t: {"changes": [change(Boats=BOAT[:3]), change(Bread=BREAD)]} if s == shape.PROPOSE else {})
        self.assertEqual(list(self.groups()), ["Bread"])

    def test_a_name_helps_the_search_only_where_it_puts_no_answer_lower(self):
        shape.save({"Maritime": {"about": "x", "pages": set(BOAT), "finds": True}, "Culinary": {"about": "x", "pages": set(BREAD), "finds": False}}, "t")
        self.assertEqual({h["page"] for h in search.search("maritime")}, set(BOAT))
        self.assertEqual(search.search("culinary"), [])

    def test_forgetting_reaches_it(self):
        write.create("person", "Miller", "A neighbour", ["Lends tools."], "x", "a test")
        measure.used(["miller", "boat"], "one")
        shape.save({"Miller things": {"about": "x", "pages": {"boat", "mast"}, "finds": False}}, "t")
        page = store.pages()["miller"].path
        with write.lock():
            write.save({page: None}, "brain", "gone")
        self.assertTrue(write.forget("Miller", "person", True).ok)
        self.assertNotIn("iller", (settings.folder() / "used.jsonl").read_text(encoding="utf-8"))
        self.assertEqual(self.groups(), {})

    def test_a_full_page_gets_a_page_for_a_part_that_is_guarded_as_it_is(self):
        write.create("me", "Health", "Doctors", ["Fact."], "x", "a test", personal=True)
        page = store.pages()["health"]
        with write.lock():
            write.save({page.path: write.render(page.front, "# Health\n\n" + "\n".join(f"- Weight on day {n} was fine. (2026-01-01)" for n in range(200)))}, "brain", "t")
        shape.save({"Body": {"about": "x", "pages": {"health", "boat"}, "finds": False}}, "t")
        old, said = store.pages()["health"].body, "My knee hurts when I run downhill"
        ask = lambda s, t: {"new_pages": [{"type": "topic", "title": "Knee", "summary": "", "part_of": "health", "facts": [{"fact": "The knee hurts when running downhill", "quote": said}]}]}
        feed.learn("claude-code", [{"who": "person", "text": said, "at": 1.7e9}], "", ask)
        knee, now = store.pages()["knee"], store.pages()["health"].body
        self.assertEqual((knee.type, knee.front.get("personal")), ("me", "true"))
        self.assertIn("health", knee.links)
        self.assertTrue(now.startswith(old.rstrip()) and "[[knee]]" in now)
        self.assertEqual(self.groups()["Body"], ["boat", "health", "knee"])
        self.assertEqual([x for x in store.problems(store.pages()) if "knee" in x], [])


    def group(self, *pages, finds=False):
        return {"about": "x", "pages": set(pages), "finds": finds}

    def test_a_conversation_is_noted_by_the_night_and_not_by_the_plug(self):
        (store.home() / "conversations/claude-code").mkdir(parents=True, exist_ok=True)
        (settings.folder()).mkdir(parents=True, exist_ok=True)
        (settings.folder() / "feed.json").write_text(json.dumps({"other": {"since": 0, "heard": []}}), encoding="utf-8")
        talk = store.home() / "conversations/other/abc.jsonl"
        talk.parent.mkdir(parents=True)
        talk.write_text("".join(json.dumps({"at": 1.7e9 + n * 86400, "who": "person", "text": f"The mast has {n + 2} spots and the engine is loud on day {n}"}) + "\n" for n in range(3)), encoding="utf-8")
        def ask(system, text):
            n = next(n for n in (2, 1, 0) if f"on day {n}" in text)
            q = f"The mast has {n + 2} spots and the engine is loud on day {n}"
            return {"facts": [{"page": "mast", "fact": f"Has {n + 2} spots", "quote": q}, {"page": "engine", "fact": f"Loud on day {n}", "quote": q}]}
        self.assertEqual(conversations.night(lambda x: None, ask), 1)
        self.assertEqual([u for _, u in measure.uses(store.pages())], [{"mast", "engine"}])           # (one conversation, in however many stretches)
        call = lambda page: json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "read", "arguments": {"page": page}}}) + "\n"
        subprocess.run([sys.executable, "-m", "brain", "mcp", "--as", "other"], input=call("boat") + call("sails"), text=True, capture_output=True, cwd=Path(__file__).resolve().parents[2], timeout=60)
        self.assertEqual([u for _, u in measure.uses(store.pages())], [{"mast", "engine"}])           # (what an AI opens says nothing about the pages: 26 Dec 2026)

    def test_the_page_on_the_person_is_in_no_group_and_speaks_for_none(self):
        self.talk(["about", *BOAT])
        self.night(change(Boat=["about", *BOAT]))
        self.assertEqual(self.groups(), {"Boat": sorted(BOAT)})

    def test_a_stray_mention_puts_no_page_where_it_costs_the_others_more(self):
        shape.save({"Boat": self.group(*BOAT)}, "t")
        self.talk(BOAT, times=30)
        self.talk(["dough", "boat", "mast"], times=2)
        self.night()
        self.assertEqual(self.groups(), {"Boat": sorted(BOAT)})

    def test_what_no_use_speaks_for_does_not_come_along_with_a_good_group(self):
        self.talk(BOAT)
        self.night(change(Boat=BOAT + ["letter"], Junk=["offer", "salary"]))
        self.assertEqual(self.groups(), {"Boat": sorted(BOAT)})

    def test_it_goes_on_when_there_are_more_conversations_than_count(self):
        self.addCleanup(setattr, measure, "LATELY", measure.LATELY)
        measure.LATELY = 24
        self.talk(BREAD, times=24)
        self.night(change(Boat=BOAT))
        self.assertEqual(self.groups(), {})
        self.talk(BOAT, times=24)
        self.night(change(Boat=BOAT))
        self.assertEqual(self.groups(), {"Boat": sorted(BOAT)})

    def test_no_change_and_no_new_name_costs_a_question_its_answer(self):
        (store.home() / "checks.jsonl").write_text('{"q": "maritime", "expect": "boat"}\n{"q": "nautical", "expect": "boat"}\n', encoding="utf-8")
        shape.save({"Maritime": self.group(*BOAT, *BREAD, finds=True)}, "t")
        self.talk(BOAT, BREAD)
        self.night(change(["Maritime"], Boat=BOAT, Bread=BREAD), change(["Maritime"], Nautical=BOAT + BREAD))
        self.assertEqual(list(self.groups()), ["Maritime"])

    def test_what_was_changed_while_the_ai_thought_is_not_written_over(self):
        shape.save({"Boat": self.group("boat", "mast"), "Secret": self.group("offer", "salary")}, "t")
        self.talk(BREAD)
        def ask(s, t):
            shape.save({"Boat": self.group("boat", "mast")}, "forgotten meanwhile")
            return {"changes": [change(Bread=BREAD)]}
        shape.night(ask, lambda x: None)
        self.assertNotIn("Secret", self.groups())

    def test_undo_holds_for_what_was_put_in_and_dropped_too_and_only_for_that(self):
        shape.save({"Boat": self.group("boat", "mast", "sails"), "Mix": self.group("offer", "dough")}, "t")
        self.talk(BOAT, BREAD, JOB)
        first = lambda s, t: {"changes": [change(["Mix"])]} if s == shape.PROPOSE else {}
        conversations.tidy(0, lambda x: None, first)
        self.assertEqual(self.groups(), {"Boat": sorted(BOAT)})
        self.assertTrue(conversations.undo().ok)
        self.talk(BOAT, BREAD, JOB, times=20)
        conversations.tidy(0, lambda x: None, first)
        self.assertEqual(self.groups()["Boat"], ["boat", "mast", "sails"])
        self.assertIn("Mix", self.groups())
        self.assertFalse(shape.refused("made", {"boat", "mast", "sails"}))         # (the group itself was never refused)

    def test_an_undone_change_stays_undone_when_the_group_keeps_its_name(self):
        for start, change_to in (({"Boat": self.group(*BOAT, "offer")}, change(["Boat"], Boat=BOAT)),
                                 ({"Boat": self.group("boat", "mast", "sails"), "Rig": self.group("engine", "boat")}, change(["Boat", "Rig"], Boat=BOAT)),
                                 ({"Boat": self.group(*BOAT, "offer")}, change(["Boat"], Vessel=BOAT)),
                                 ({"Boat": self.group("boat", "mast")}, change(["Boat"], Boat=BOAT)), ({"Boat": self.group("boat", "mast")}, change(["Boat"], Vessel=BOAT))):
            shape.save(start, "t")
            before = self.groups()
            self.talk(BOAT, BREAD, JOB, times=15)
            ask = lambda s, t: {"changes": [change_to]} if s == shape.PROPOSE else {}
            conversations.tidy(0, lambda x: None, ask)
            self.assertNotEqual(self.groups(), before)
            self.assertTrue(conversations.undo().ok)
            self.assertEqual(self.groups(), before)
            self.talk(BOAT, times=4)
            conversations.tidy(0, lambda x: None, ask)
            self.assertEqual(self.groups(), before)
            (settings.folder() / "tend.json").unlink()

    def test_pages_that_find_a_group_hide_no_answer(self):
        old = {"Boat": self.group("boat", "mast", "sails", finds=True)}
        new = {"Boat": self.group(*BOAT, finds=True)}
        self.addCleanup(setattr, shape, "findable", shape.findable)
        shape.findable = lambda a, b, *_: not b["Boat"]["finds"]
        self.assertFalse(shape._answering(old, new, store.pages())["Boat"]["finds"])
        shape.findable = lambda *_: False
        self.assertIsNone(shape._answering(old, new, store.pages()))

    def test_a_conversation_through_everything_says_nothing(self):
        self.addCleanup(setattr, measure, "MANY", measure.MANY)
        measure.MANY = 5
        self.talk(BOAT + BREAD, times=2)
        self.talk(BOAT, times=1)
        self.assertEqual([u for _, u in measure.uses(store.pages())], [set(BOAT)])

    def test_forgetting_finds_a_name_as_pages_are_called(self):
        write.create("person", "Zoë Müller", "A neighbour", ["Lends tools."], "x", "a test")
        measure.used(["zoe-muller", "boat"], "one")
        shape.save({"Harbour": self.group("boat", "mast", "zoe-muller")}, "t")
        tend._note("not", "made", [["zoe-muller", "boat"]])
        write.remember("More about it is on [[zoe-muller]].", "boat", "x", "a test", True)
        with write.lock():
            write.save({store.pages()["zoe-muller"].path: None}, "brain", "gone")
        self.assertTrue(write.forget("Zoë Müller", "person", True).ok)
        left = [f for d in (store.home(), settings.folder()) for f in d.rglob("*") if f.is_file() and ".git" not in f.parts and b"zoe-muller" in f.read_bytes()]
        self.assertEqual(left, [])
        self.assertEqual(self.groups(), {"Harbour": ["boat", "mast"]})
        self.assertNotIn("zoe-muller", write.git("log", "--all", "-p")[1])

    def full(self, kind, title, personal=False, line="Weight on day {n} was fine."):
        write.create(kind, title, "Much of it", ["Fact."], "x", "a test", personal=personal)
        page = store.pages()[write.slug(title)]
        with write.lock():
            write.save({page.path: write.render(page.front, f"# {title}\n\n" + "\n".join(f"- {line.format(n=n)} (2026-01-01)" for n in range(200)))}, "brain", "t")
        return write.slug(title)

    def learn(self, said, title, part, kind="topic", who="person", facts=None):
        ask = lambda s, t: {"new_pages": [{"type": kind, "title": title, "summary": "", "part_of": part, "facts": facts or [{"fact": said, "quote": said}]}]}
        return feed.learn("claude-code", [{"who": "person", "text": "Go on" if who == "ai" else said, "at": 1.7e9}, {"who": "ai", "text": said if who == "ai" else "Yes", "at": 1.7e9 + 1}], "", ask)

    def holding(self, words):
        return [p.id for p in store.pages().values() if words in p.body]

    def test_no_fact_for_a_part_is_lost_and_none_loses_its_guard(self):
        self.full("project", "House")
        self.learn("The mast of the house is green", "Mast", "house")                  # (that page is there, and is another kind)
        self.assertEqual(self.holding("mast of the house is green"), ["mast"])
        self.full("topic", "Divorce", personal=True)
        self.learn("The lawyer wants a letter by Friday", "Letter", "divorce")           # (that one is there and is open)
        self.assertEqual(self.holding("lawyer wants a letter"), ["divorce"])
        self.full("me", "Health", personal=True)
        for part in ("health", "Health", "[[health]]", "health.md", "health (me, FULL)", "no such page"):
            self.learn("Your knee is surely torn", "Knee", part, who="ai")
            self.assertEqual(self.holding("knee is surely torn"), [], part)
        self.learn("My elbow is sore", "Elbow", "no such page")
        self.assertEqual(store.pages()["elbow"].front.get("personal"), "true")

    def test_a_part_that_can_have_no_page_and_a_whole_that_is_none_lose_nothing(self):
        self.full("project", "House")
        with write.lock():
            write.save({store.home() / "documents/roof-plan.md": write.render({"type": "document", "summary": "A paper", "updated": "2026-01-01", "personal": "false", "from": ["x"]}, "# Roof plan\n\n- A paper.")}, "brain", "t")
        self.assertEqual(self.learn("The roof gets green tiles", "Roof plan", "house")[1], 0)
        self.assertEqual(self.holding("roof gets green tiles"), ["house"])
        for n, part in enumerate(("none", "null", "-", "My sailing")):
            self.learn(f"The boat has colour{n} now", "Boat", part)
            self.assertEqual(self.holding(f"colour{n} now"), ["boat"], part)

    def test_forgetting_knows_names_with_signs_in_them(self):
        for name in ("Johnson & Johnson", "Łukasz Nowak", "H&M Store"):
            write.create("organisation", name, "A name", ["Is there."], "x", "a test")
            write.remember(f"More about it is on [[{write.slug(name)}]].", "boat", "x", "a test", True)
            shape.save({"Harbour": self.group("boat", "mast", write.slug(name))}, "t")
            measure.used([write.slug(name), "boat"], name)
            with write.lock():
                write.save({store.pages()[write.slug(name)].path: None}, "brain", "gone")
            self.assertTrue(write.forget(name, "person", True).ok)
            left = [f for d in (store.home(), settings.folder()) for f in d.rglob("*") if f.is_file() and ".git" not in f.parts and write.slug(name).encode() in f.read_bytes()]
            self.assertEqual((name, left), (name, []))

    def test_a_paper_called_by_a_plain_word_takes_only_its_own_notes(self):
        settings.folder().mkdir(parents=True, exist_ok=True)
        (settings.folder() / "taken-back.txt").write_text("- The lease allows a dog.\n", encoding="utf-8")
        (settings.folder() / "intake.log").write_text("scan.pdf: filed as lease, 3 facts.\nx.pdf: filed as lease-car, 3 facts.\n", encoding="utf-8")
        tend._note("seen", "lease", "x")
        tend._note("seen", "lease-car", "x")
        settings.unnote("scan.pdf", "lease")
        self.assertIn("allows a dog", (settings.folder() / "taken-back.txt").read_text(encoding="utf-8"))
        self.assertEqual((settings.folder() / "intake.log").read_text(encoding="utf-8"), "x.pdf: filed as lease-car, 3 facts.\n")
        self.assertEqual(list(tend._state()["seen"]), ["lease-car"])

    FILES = {"intake.log": "x.pdf: The blue heron flies.\ny.pdf: filed as lease, 3 facts.\n", "missed.txt": "blue heron cup\nthe hedge\n", "taken-back.txt": "- A Blue  Heron. (2026-01-02)\n",
             "used.jsonl": '{"at": 1, "talk": "blue heron", "pages": ["boat"]}\n{"at": 2, "talk": "b", "pages": ["boat"]}\n', "nights.jsonl": '{"at": 1, "read": 2}\n{"at": 2, "why": {"x": ["blue heron"]}}\n',
             "account.jsonl": '{"at": 1, "tool": "x", "id": "a", "became": "read", "why": "The blue heron", "lines": ["blue heron", "a hedge"], "more": {"blue heron": 1}}\n',
             "tend.json": '{"links": {"a b": "the blue heron", "c d": "a hedge"}, "not": {"blue heron": 1}}', "later/some-new-file.txt": "blue heron\nkept\n", "new.json": '["blue heron", {"why": "\\u0062lue heron", "n": 3}]', "now": "reading blue heron"}

    def test_forgetting_reaches_every_file_beside_the_pages_but_the_listed(self):
        """26 Dec 2026: a file it does not know was passed over without a word."""
        for name, text in {**self.FILES, **{n: '{"blue heron": 1}' for n in settings.LEFT if n != "held"}, "held/x/text.md": "blue heron"}.items():
            write.put(settings.folder() / name, text)
        done = write.forget("blue heron", "person", True)
        self.assertTrue(done.ok, done.say)
        left = {f.relative_to(settings.folder()).as_posix() for f in settings.folder().rglob("*") if f.is_file() and re.search(r"blue\s+heron", f.read_text(encoding="utf-8").replace("\\u0062", "b"), re.I)}
        self.assertEqual(left, {*settings.LEFT} - {"held"} | {"held/x/text.md"})
        self.assertTrue(all(settings.LEFT.values()))
        read = lambda name: (settings.folder() / name).read_text(encoding="utf-8")
        self.assertEqual((read("used.jsonl"), read("nights.jsonl"), read("later/some-new-file.txt")), ('{"at": 2, "talk": "b", "pages": ["boat"]}\n', '{"at": 1, "read": 2}\n', "kept\n"))
        self.assertEqual(json.loads(read("account.jsonl")), {"at": 1, "tool": "x", "id": "a", "became": "read", "why": settings.TAKEN, "lines": ["a hedge"], "more": {}})
        self.assertEqual(json.loads(read("tend.json")), {"links": {"a b": settings.TAKEN, "c d": "a hedge"}, "not": {}})
        self.assertEqual(json.loads(read("new.json")), [{"why": settings.TAKEN, "n": 3}])

    def test_a_line_with_a_link_is_forgotten_as_it_is_read(self):
        """26 Dec 2026: such a line went from its page, and stayed in taken-back.txt as the upkeep had copied it there."""
        lines = ["- Lent [[boat]] nine hundred for the bail. (2026-01-02)", "- Lent [[sails|boat]] nine hundred more."]
        write.put(settings.folder() / "taken-back.txt", "\n".join([*lines, "- The hedge is high."]) + "\n")
        write.put(settings.folder() / "tend.json", json.dumps({"x": [*lines, "a hedge"], "y": {"z": lines[1]}}))
        self.assertTrue(write.forget("Lent boat nine hundred", "person", True).ok)
        self.assertEqual((settings.folder() / "taken-back.txt").read_text(encoding="utf-8"), "- The hedge is high.\n")
        self.assertEqual(tend._state()["x"], ["a hedge"])
        self.assertEqual(tend._state()["y"], {"z": settings.TAKEN})

    def test_a_name_that_is_kept_in_another_form_is_forgotten_too(self):
        """The names of groups are kept as their words in order (tend.key), and two pages as one text (links.py)."""
        tend.never("names", tend.key("Robin divorce papers"))
        tend.never("names", tend.key("Paper boats"))
        tend.never("apart", ["mill", tend.key("Robin divorce papers")])
        tend._note("about", tend.key("Robin divorce papers"), True)
        tend._note("links", "named", {"boat zoe": 2, "boat zoe-muller": 3, "boat mill": 1})
        self.assertTrue(write.forget("Robin divorce papers", "person", True).ok)
        self.assertEqual((tend.no("names"), tend.no("apart"), tend._state()["about"]), ([tend.key("Paper boats")], [["mill"]], {}))
        self.assertEqual(len(tend._state()["links"]["named"]), 3)
        self.assertTrue(write.forget("Zo\u00eb", "person", True).ok)
        self.assertEqual(tend._state()["links"]["named"], {"boat mill": 1})

    def test_a_write_that_was_cut_off_is_looked_through_as_what_it_was_to_be(self):
        write.put(settings.folder() / "tend.json.tmp", json.dumps({"x": "Zo\u00eb M\u00fcller owes", "y": 1}))
        self.assertTrue(write.forget("Zo\u00eb M\u00fcller", "person", True).ok)
        self.assertEqual(json.loads((settings.folder() / "tend.json.tmp").read_text(encoding="utf-8")), {"x": settings.TAKEN, "y": 1})
        write.put(settings.folder() / "tend.json.tmp", '{"x": "Zo')
        self.assertIn("tend.json.tmp (it is damaged)", write.forget("Zo\u00eb M\u00fcller", "person", True).say)

    def test_a_file_that_cannot_be_looked_through_is_told(self):
        write.put(settings.folder() / "good.txt", "blue heron\n")
        write.put(settings.folder() / "cut.json", '{"a": "blue her')
        (settings.folder() / "picture.bin").write_bytes(b"\x00\x01blue heron")
        done = write.forget("blue heron", "person", True)
        self.assertFalse(done.ok)
        for part in ("Nothing in the brain holds that.", "cut.json (it is damaged)", "picture.bin (it is no text)", str(settings.folder())):
            self.assertIn(part, done.say)
        self.assertNotIn("good.txt", done.say)
        self.assertEqual((settings.folder() / "good.txt").read_text(encoding="utf-8"), "")
        real = Path.read_bytes
        with mock.patch.object(Path, "read_bytes", lambda p: (_ for _ in ()).throw(PermissionError(13, "held")) if p.name == "good.txt" else real(p)):
            self.assertIn("good.txt (PermissionError)", write.forget("blue heron", "person", True).say)

    def test_forgetting_takes_nothing_that_only_looks_alike(self):
        write.create("topic", "Vitamin C", "A pill", ["Is sour."], "x", "a test")
        write.remember("Takes [[vitamin-c]] on Mondays.", "letter", "x", "a test", True)
        settings.folder().mkdir(parents=True, exist_ok=True)
        (settings.folder() / "taken-back.txt").write_text("- The hedge is high (2025-12-03)\n", encoding="utf-8")
        for phrase in ("C++", "12:30", "12 €"):
            write.forget(phrase, "person", True)
        self.assertEqual(self.holding("[[vitamin-c]]"), ["letter"])
        self.assertIn("hedge", (settings.folder() / "taken-back.txt").read_text(encoding="utf-8"))

    def test_a_part_may_say_a_figure_of_the_whole_and_take_many_facts(self):
        self.full("topic", "Money", line="The loan was 4500 on day {n}.")
        said = "The car loan is paid off " + " ".join(f"and item{n} too" for n in "abcdefghijkl")
        self.learn(said, "Car loan", "money", facts=[{"fact": "The car loan of 4500 is paid off", "quote": "The car loan is paid off"}] + [{"fact": f"Also item{n} is paid", "quote": f"item{n} too"} for n in "abcdefghijkl"])
        body = store.pages()["car-loan"].body
        self.assertIn("4500", body)
        self.assertTrue(all(f"item{n}" in body for n in "abcdefghijkl"))

    def test_pages_that_are_read_by_name_take_everything_themselves(self):
        for name in ("what-to-keep", "about", "working-with-me"):
            page = store.pages()[name]
            self.assertFalse(feed.full(store.Page(name, page.path, {**page.front, "from": ["x"]}, "a" * 9000)), name)
        self.assertFalse(feed.full(store.Page("claude-code", page.path, {"type": "system"}, "a" * 9000)))

    def test_half_an_emoji_in_a_name_stops_nothing(self):
        self.talk(BOAT, BREAD)
        self.night(change(**{"Boat\ud83d": BOAT}), change(Bread=BREAD))
        self.assertEqual(sorted(self.groups()), ["Boat", "Bread"])


class Measure(unittest.TestCase):
    def test_the_right_shape_costs_least_and_chance_costs_more_than_none(self):
        for seed in range(12):
            life = Life(seed)
            talks = life.talks(120)
            cost = lambda s: sum(measure.surprise(s, talks, life.pages))
            right, none = cost(life.theme), cost({})
            self.assertLess(right, none)
            self.assertLess(right, cost(life.halved()))
            self.assertLess(right, cost(life.misplaced()))
            self.assertGreater(cost(life.shuffled()), none)
            self.assertAlmostEqual(cost({"all": set(life.pages)}), none, delta=0.01 * none)

    def test_a_conversation_through_too_much_counts_by_its_largest_stretch(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, mock.patch.dict(os.environ, {"BRAIN_SETTINGS": d}):
            names = [f"p{i}" for i in range(30)]
            for some in (names[:3], names[3:13], names[13:30]):
                measure.used(some, "one talk")
            measure.used(names[:13], "all at once")
            self.assertEqual([u for _, u in measure.uses(names)], [set(names[3:13])])

    def test_one_conversation_alone_decides_nothing(self):
        self.assertFalse(measure.clearly([50.0] + [3.0] * 20, [1.0] + [3.0] * 20))
        self.assertFalse(measure.clearly([5.0] * 5, [1.0] * 5))
        self.assertTrue(measure.clearly([5.0] * 20, [4.0] * 20))


if __name__ == "__main__":
    unittest.main()
