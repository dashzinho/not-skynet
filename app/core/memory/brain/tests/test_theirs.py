"""How the person sees it: their word on a group, and the views that lie across the subjects."""
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
_tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(_tmp.name) / "Brain"), str(Path(_tmp.name) / "set")
from brain import conversations, feed, links, measure, projects, settings, shape, start, store, tend, theirs, write  # noqa: E402
from test_brain import checked  # noqa: E402

PAGES = {"money": "me", "trading-bot": "project", "budget-app": "project", "games": "me", "team-finder": "project", "chess": "topic", "family": "person",
         "robin": "person", "house-purchase": "project", "health": "me"}
DAY, LATER = "2026-05-02", "2026-06-10"


class Theirs(unittest.TestCase):
    def setUp(self):
        checked(self)
        self.dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.dir.cleanup)
        os.environ["BRAIN_HOME"], os.environ["BRAIN_SETTINGS"] = str(Path(self.dir.name) / "Brain"), str(Path(self.dir.name) / "set")
        start.start()
        for p, kind in PAGES.items():
            write.create(kind, p.replace("-", " ").capitalize(), f"What is known of {p}", ["Noted."], "x", "a test")
        shape.save({"Money": self.group("money", "trading-bot", "budget-app", "house-purchase"), "Games": self.group("games", "team-finder", "chess"), "Family": self.group("family", "robin")}, "t")

    def group(self, *pages, **more):
        return {"about": "x", "pages": set(pages), "finds": False, **more}

    def groups(self):
        return {n: sorted(g["pages"]) for n, g in store.groups(store.pages()).items()}

    def say(self, quote, group, pages=(), day=DAY, **more):
        return theirs.heard([{"group": group, "pages": list(pages), "quote": quote, **more}], day)

    def projects(self, **more):
        return self.say("How are my projects going?", "projects", ["trading-bot", "budget-app", "team-finder", "house-purchase"], **more)

    def test_the_way_they_speak_makes_a_view_and_takes_no_page_from_its_subject(self):
        before = self.groups()
        self.assertEqual(self.projects(), ["projects"])
        self.assertEqual(self.groups(), {**before, "projects": ["budget-app", "house-purchase", "team-finder", "trading-bot"]})
        self.assertIn("view", store.groups(store.pages())["projects"])
        there = store.index(store.pages())
        self.assertIn("- projects: [[budget-app]]", there)
        self.assertIn("## Money", there)

    def test_a_name_that_is_not_their_word_or_too_little_makes_none(self):
        before = self.groups()
        self.say("How are my projects going?", "Ventures", ["trading-bot", "budget-app", "team-finder"])
        self.say("How are my projects going?", "projects", ["trading-bot", "team-finder"])
        self.say("How is my money doing?", "money", ["trading-bot", "health", "chess"])
        self.say("How are my projects going?", "", ["trading-bot", "budget-app", "team-finder"])
        for odd in ({"group": "projects"}, {"group": None, "pages": None}, {"group": "projects", "pages": [None, 3, {}, "nowhere"]}):
            theirs.heard([{"quote": "my projects", **odd}], DAY)
        self.assertEqual(self.groups(), before)

    def test_another_word_for_it_is_another_name_and_not_another_group(self):
        self.projects()
        self.say("I look at my future building again", "future building", ["trading-bot", "budget-app", "team-finder", "house-purchase"], day=LATER)
        self.assertEqual([n for n in self.groups() if n not in ("Money", "Games", "Family")], ["future building"])
        self.say("Call future building my workshop from now on", "workshop", day=LATER, instead_of="future building", wish=True)
        self.projects(day=LATER)            # (they gave it a name: only another wish changes that)
        self.assertEqual([n for n in self.groups() if n not in ("Money", "Games", "Family")], ["workshop"])
        self.say("Money should be called finances", "finances", instead_of="Money", wish=True)
        self.assertIn("finances", self.groups())
        self.assertNotIn("Money", self.groups())

    def test_what_belongs_with_what_is_their_word_and_the_night_keeps_to_it(self):
        self.say("The house purchase belongs with family", "Family", ["house-purchase", "family"], wish=True)
        self.assertEqual((self.groups()["Family"], self.groups()["Money"]), (["family", "house-purchase", "robin"], ["budget-app", "money", "trading-bot"]))
        for _ in range(40):
            measure.used(["house-purchase", "money", "budget-app"], f"talk {time.perf_counter_ns()}")
            measure.used(["family", "robin"], f"talk {time.perf_counter_ns()}")
        apart = {"changes": [{"out": ["Family"], "in": [{"name": "Family", "about": "x", "pages": ["family", "robin"]}]}]}
        shape.night(lambda s, t: apart, lambda x: None)
        self.assertEqual(self.groups()["Family"], ["family", "house-purchase", "robin"])
        self.say("No, the house purchase is no family thing", "Family", wish=True, **{"not": ["house-purchase"]})
        self.assertEqual(self.groups()["Family"], ["family", "robin"])
        shape.night(lambda s, t: {"changes": [{"out": ["Family"], "in": [{"name": "Family", "about": "x", "pages": ["family", "robin", "house-purchase"]}]}]}, lambda x: None)
        self.assertEqual(self.groups()["Family"], ["family", "robin"])

    def test_a_group_stands_over_others_when_they_say_so(self):
        before = self.groups()
        quote = "Games and family should be in some sort of leisure group"
        self.assertEqual(self.say(quote, "Leisure", over=["games"], wish=True), [])                          # (one alone is the same twice)
        self.assertEqual(self.say(quote, "Leisure", over=["games", "Family"]), [])                            # (only spoken of)
        self.assertEqual(self.say(quote, "Boring", over=["games", "Family"], wish=True), [])                  # (not their word)
        self.assertEqual(self.groups(), before)
        self.assertEqual(self.say(quote, "Leisure", over=["games", "Family", "nowhere", 3], wish=True), ["Leisure"])
        self.assertEqual({n: g for n, g in self.groups().items() if n != "Leisure"}, before)
        nested = lambda: store.nested(store.groups(store.pages()))
        self.assertIn((("Leisure",), "Games"), nested())
        self.assertIn((("Leisure",), "Family"), nested())
        self.assertEqual(self.say("Games should be over leisure", "Games", over=["Leisure"], wish=True), [])  # (it lies in that one)
        # (what comes into a part later is in the whole, and the night does not take it apart)
        self.say("Health belongs with family", "Family", ["health"], wish=True)
        self.assertIn("health", self.groups()["Leisure"])
        shape.night(lambda s, t: {"changes": [{"out": ["Leisure"], "in": []}]}, lambda x: None)
        self.assertIn("Leisure", self.groups())
        # (the newest word counts)
        self.say("Family belongs under money", "Money", over=["Family"], wish=True)
        self.assertIn((("Money",), "Family"), nested())
        self.assertNotIn("robin", self.groups().get("Leisure", []))

    def test_one_an_ai_made_gets_their_name_and_their_parts(self):
        shape.save({**store.groups(store.pages()), "Free time": self.group(*self.groups()["Games"], *self.groups()["Family"])}, "t")
        self.say("Games and family should be under hobbies, not free time", "Hobbies", over=["Games", "Family"], instead_of="Free time", wish=True)
        self.assertNotIn("Free time", self.groups())
        self.assertIn((("Hobbies",), "Games"), store.nested(store.groups(store.pages())))

    def test_the_brain_grows_a_wider_group_by_itself_when_it_says_so_twice(self):
        before, asked = self.groups(), []
        wide = lambda *groups, name="Leisure", pages=(): {"wider": [{"name": name, "about": "What is done for fun", "groups": list(groups), "pages": list(pages)}]}
        def grow(*answers):
            left = list(answers)
            tend._note("wider", "looked", "")
            return shape.grow(lambda s, t: asked.append(t) or left.pop(0))
        for one, two in ((wide("Games", "Family"), wide("Games", "Money")), (wide("Games"), wide("Games")), (wide("Games", "Family", "Money"),) * 2, (wide("Games", "nowhere"),) * 2,
                         (wide("Games", "Family", name="Money"),) * 2, ({"wider": "x"},) * 2, ({"wider": [3, {"groups": 4}]},) * 2, (wide("Games", "Family", name=""),) * 2):
            self.assertEqual(grow(one, two), [], one)
        self.assertEqual(self.groups(), before)
        self.assertEqual(grow(wide("Games", "Family", pages=["health", "money"]), wide("Family", "Games", name="Fun", pages=["health"])), ["Leisure"])
        self.assertEqual(self.groups(), {**before, "Leisure": sorted({*before["Games"], *before["Family"], "health"})})
        n = len(asked)
        self.assertEqual(shape.grow(lambda s, t: asked.append(t) or {"wider": []}), [])      # (what it made of them is looked at once)
        self.assertIn("- Leisure: What is done for fun", asked[-1])
        self.assertEqual(shape.grow(lambda s, t: asked.append(t)), [])      # (nothing new to look at)
        self.assertEqual(len(asked), n + 2)
        head = write.git("rev-parse", "HEAD")[1]
        self.assertTrue(conversations.undo_groups(f"{write.git('rev-parse', 'HEAD~1')[1]}", head).ok)
        self.assertEqual(self.groups(), before)
        self.assertEqual(grow(wide("Games", "Family"), wide("Games", "Family")), [])      # (taken back once)

    def test_what_came_later_goes_into_the_group_there_is(self):
        before = self.groups()
        def grow(*answers):
            left = list(answers)
            tend._note("wider", "looked", "")
            return shape.grow(lambda s, t: left.pop(0))
        into = lambda name, pages=(), groups=(): {"wider": [], "under": [{"in": name, "pages": list(pages), "groups": list(groups)}]}
        lone = sorted(shape.living(store.pages()).keys() - {p for g in before.values() for p in g})[0]
        placed = before["Family"][0]
        for one, two in ((into("Games", [lone]), into("Family", [lone])), (into("Games", ["nowhere", 4]),) * 2, (into("Games", [placed]),) * 2, (into("None", [lone]),) * 2, ({"wider": [], "under": "x"},) * 2,
                         (into("Games", groups=[n for n in before if n != "Games"]),) * 2):         # (only one says it; no such page; it has a group; no such group; all in one)
            self.assertEqual(grow(one, two), [], one)
        self.assertEqual(self.groups(), before)
        self.assertEqual(grow(into("Games", [lone]), into("Games", [store.pages()[lone].title, placed])), ["Games"])       # (by name or by title)
        self.assertEqual(self.groups(), {**before, "Games": sorted([*before["Games"], lone])})
        self.assertEqual(grow(into("Games", groups=["Family"]), into("Games", groups=["Family"])), ["Games"])
        self.assertIn((("Games",), "Family"), store.nested(store.groups(store.pages())))

    def test_a_group_that_is_too_full_gets_parts_within_it(self):
        for n in range(6):
            write.create("topic", f"Garden {n}", "The garden", [f"Bed number {n} has beans."], "t", "t")
            write.create("topic", f"Boat {n}", "The boat", [f"Sail number {n} is white."], "t", "t")
        garden, boat = ([f"{what}-{n}" for n in range(6)] for what in ("garden", "boat"))
        shape.save({**store.groups(store.pages()), "Outside": self.group(*garden, *boat)}, "t")
        before, asked = self.groups(), []
        def grow(*answers):
            left = list(answers)
            tend._note("wider", "looked", "")
            return shape.grow(lambda s, t: asked.append(t) or left.pop(0))
        part = lambda pages, name="Garden", within="Outside": {"wider": [], "parts": [{"in": within, "name": name, "about": "What grows", "pages": pages}]}
        for one, two in ((part(garden), part(boat)), (part(garden[:2]),) * 2, (part([*garden, *boat]),) * 2, (part(garden, within="Games"),) * 2, (part(garden, "Games"),) * 2, (part(garden, ""),) * 2):
            self.assertEqual(grow(one, two), [], one)
        self.assertIn("FULL, 12 pages side by side", asked[0])
        self.assertEqual(self.groups(), before)
        self.assertEqual(grow(part(garden), part([*garden[1:], "boat-1"], "Beds")), ["Garden"])
        self.assertEqual(self.groups(), {**before, "Garden": garden[1:]})         # (what both said, and the whole keeps every page)
        self.assertIn((("Outside",), "Garden"), store.nested(store.groups(store.pages())))

    def test_a_group_that_became_full_by_what_went_under_it_is_offered_parts_the_next_night(self):
        for n in range(8):
            write.create("topic", f"Garden {n}", "The garden", [f"Bed number {n} has beans."], "t", "t")
        shape.save({**store.groups(store.pages()), "Outside": self.group(*(f"garden-{n}" for n in range(7)))}, "t")
        asked, under = [], {"wider": [], "under": [{"in": "Outside", "pages": ["garden-7"], "groups": []}]}
        self.assertEqual(shape.grow(lambda s, t: asked.append(t) or under), ["Outside"])
        self.assertNotIn("FULL", asked[-1])
        self.assertEqual(shape.grow(lambda s, t: asked.append(t) or {"wider": []}), [])
        self.assertIn("FULL, 8 pages side by side", asked[-1])

    def test_a_page_whose_links_all_lead_elsewhere_is_not_put_where_none_leads(self):
        write.create("topic", "Ledger", "A book of sums", ["Kept for [[money]] and the [[budget-app]]."], "t", "t")
        write.create("topic", "Cards", "A deck", ["Played like [[chess]], for [[money]]."], "t", "t")
        write.create("topic", "Dice", "Six sides", ["Old."], "t", "t")
        for n in range(6):
            write.create("topic", f"Garden {n}", "The garden", [f"Bed number {n} has beans, as the [[trading-bot]] knows." if n == 0 else f"Bed number {n} has beans."], "t", "t")
            write.create("topic", f"Boat {n}", "The boat", [f"Sail number {n} is white."], "t", "t")
        garden, boat = ([f"{what}-{n}" for n in range(6)] for what in ("garden", "boat"))
        shape.save({**store.groups(store.pages()), "Outside": self.group(*garden, *boat)}, "t")
        before, asked = self.groups(), []
        said = {"wider": [], "under": [{"in": "Games", "pages": ["ledger", "cards", "dice"], "groups": []}], "parts": [{"in": "Outside", "name": "Garden", "about": "What grows", "pages": garden}]}
        self.assertEqual(shape.grow(lambda s, t: asked.append(t) or said), ["Games", "Garden"])
        self.assertEqual(self.groups(), {**before, "Games": sorted([*before["Games"], "cards", "dice"]), "Garden": garden[1:]})
        self.assertIn("- ledger: Ledger. A book of sums Linked with: Budget app, Money.", asked[0])
        self.assertIn("- dice: Dice. Six sides\n", asked[0] + "\n")

    def test_a_group_with_a_part_is_offered_more_parts_sooner(self):
        for n in range(6):
            write.create("topic", f"Garden {n}", "The garden", [f"Bed number {n} has beans."], "t", "t")
        for n in range(3):
            write.create("topic", f"Boat {n}", "The boat", [f"Sail number {n} is white."], "t", "t")
        garden, boat = [f"garden-{n}" for n in range(6)], [f"boat-{n}" for n in range(3)]
        asked, part = [], lambda pages: {"wider": [], "parts": [{"in": "Outside", "name": "Beds", "about": "What grows", "pages": pages}]}
        def grow(groups, answer):
            shape.save({"Family": self.group("family", "robin"), **groups}, "t")
            tend._note("wider", "looked", "")
            return shape.grow(lambda s, t: asked.append(t) or answer)
        self.assertEqual(grow({"Outside": self.group(*garden, boat[0])}, part(garden[:3])), [])                        # (seven side by side and no part)
        self.assertEqual(grow({"Outside": self.group(*garden[:5], *boat), "Boats": self.group(*boat)}, part(garden[:3])), [])      # (five beside the part)
        self.assertNotIn("FULL", asked[-1])
        self.assertEqual(grow({"Outside": self.group(*garden, *boat), "Boats": self.group(*boat)}, part(garden[:3])), ["Beds"])
        self.assertIn("FULL, 6 pages side by side", asked[-1])
        self.assertEqual(self.groups()["Beds"], garden[:3])
        self.assertEqual(grow({"Outside": self.group(*garden[:5], boat[0])}, part(garden[:4])), [])            # (it would leave two beside the only part)

    def test_a_group_they_do_not_want_goes_and_an_ai_does_not_bring_it_back(self):
        self.projects()
        self.say("I do not want a group of projects", "projects", wish=True, gone=True)
        self.assertNotIn("projects", self.groups())
        self.assertEqual(theirs.night([self.view("Ventures", "trading-bot", "budget-app", "team-finder", "house-purchase")]), [])
        self.assertEqual(self.projects(day=LATER), [])                  # (nor does the word in passing)
        self.assertEqual(self.projects(day=LATER, wish=True), ["projects"])

    def view(self, name, *pages, out=()):
        return {"out": list(out), "in": [{"name": name, "about": f"All {name}", "pages": list(pages)}]}

    def test_an_ai_may_propose_a_view_and_divide_one(self):
        before = self.groups()
        for no in (self.view("Few", "trading-bot", "chess"), self.view("One subject", "money", "trading-bot", "budget-app"), self.view("Money", "trading-bot", "chess", "robin"), self.view("Again money", "money", "trading-bot", "budget-app", "house-purchase", "chess")):
            self.assertEqual(theirs.night([no]), [], no)
        self.assertEqual(self.groups(), before)
        self.projects()
        theirs.night([self.view("Code", "trading-bot", "budget-app", "team-finder")], date(2026, 5, 3))       # (mostly the same pages: that would be two names for one)
        self.assertNotIn("Code", self.groups())
        theirs.night([{"out": [], "in": [{"name": "Apps", "about": "x", "pages": ["trading-bot", "team-finder"]}, {"name": "Buying", "about": "x", "pages": ["house-purchase", "robin", "health"]}]}], date(2026, 5, 3))
        self.assertIn((("projects",), "Apps"), store.nested(store.groups(store.pages())))

    def test_no_more_than_a_few_are_tried_at_a_time(self):
        names = [n for n in PAGES]
        for i in range(8):
            theirs.night([self.view(f"V{i}", names[i % 10], names[(i * 3 + 1) % 10], names[(i * 7 + 4) % 10])])
        self.assertLessEqual(sum("view" in g for g in store.groups(store.pages()).values()), theirs.OPEN)

    def test_a_view_that_is_not_used_goes_and_one_that_is_stays(self):
        self.projects()
        theirs.night([self.view("Waiting", "robin", "chess", "health")], date(2026, 5, 3))
        theirs.night([], date(2026, 5, 2) + timedelta(theirs.TRIAL))
        self.assertIn("projects", self.groups())
        self.projects(day="2026-06-16")
        theirs.night([], date(2026, 6, 25))
        self.assertEqual([n for n in self.groups() if n in ("projects", "Waiting")], ["projects"])
        theirs.night([self.view("Pending", "robin", "chess", "health")], date(2026, 6, 25))       # (tried in vain, whatever it is called)
        self.assertNotIn("Pending", self.groups())
        theirs.night([], date(2026, 6, 16) + timedelta(theirs.REST + 1))
        self.assertNotIn("projects", self.groups())

    def test_what_they_asked_for_stays_however_long_it_is_not_spoken_of(self):
        self.say("Make a group called projects with the trading bot and the team finder", "projects", ["trading-bot", "team-finder"], wish=True)
        theirs.night([], date(2029, 1, 1))
        self.assertIn("projects", self.groups())
        theirs.night([self.view("Ventures", "trading-bot", "team-finder", out=["projects"])], date(2029, 1, 1))
        self.assertIn("projects", self.groups())

    def test_use_across_the_subjects_counts_and_chance_does_not(self):
        shape.save({**store.groups(store.pages()), "Odd": self.group("robin", "chess", "health", view={"since": "2026-05-01", "seen": ""}), "Work": self.group("trading-bot", "team-finder", "house-purchase", view={"since": "2026-05-01", "seen": ""})}, "t")
        with mock.patch.object(measure.time, "time", lambda: time.mktime((2026, 5, 20, 12, 0, 0, 0, 0, -1))):
            for i in range(12):
                measure.used(["trading-bot", "team-finder"] if i % 2 else ["house-purchase", "team-finder", "trading-bot"], f"a{i}")
                measure.used(["money", "budget-app", *(["robin"] if i % 6 == 0 else [])], f"b{i}")
                measure.used(["games", "chess"], f"c{i}")
        theirs.night([], date(2026, 5, 25))
        now = store.groups(store.pages())
        self.assertEqual((now["Work"]["view"]["seen"], now["Odd"]["view"]["seen"]), ("2026-05-25", ""))

    def test_forgetting_and_undo_reach_it(self):
        self.say("Robin belongs to my projects, the chess does not", "projects", ["robin", "trading-bot", "team-finder"], wish=True, **{"not": ["chess"]})
        for name in ("chess", "robin"):
            with write.lock():
                write.save({store.pages()[name].path: None}, "brain", "gone")
            self.assertTrue(write.forget(name, "person", True).ok)
        text = (store.home() / "groups.jsonl").read_text(encoding="utf-8")
        self.assertNotIn("robin", text)
        self.assertNotIn("chess", text)
        self.assertEqual(self.groups()["projects"], ["team-finder", "trading-bot"])
        self.assertEqual(store.groups(store.pages())["projects"]["theirs"]["not"], set())

    def test_the_views_do_not_count_where_subjects_are_judged(self):
        self.projects(day=date.today().isoformat())
        self.assertEqual(sorted(shape.subjects(store.groups(store.pages()))), ["Family", "Games", "Money"])
        for _ in range(20):
            measure.used(["family", "robin"], f"talk {time.perf_counter_ns()}")
        views = store.groups(store.pages())["projects"]
        shape.night(lambda s, t: {"changes": [{"out": [], "in": [{"name": "Projects", "about": "x", "pages": ["family", "health"]}]}], "views": "none"}, lambda x: None)
        self.assertEqual(store.groups(store.pages())["projects"], views)

    def test_the_reader_brings_it_and_only_their_own_words_count(self):
        turns = [{"who": "person", "text": "How are my projects going? The trading bot first.", "at": 1777716000}, {"who": "ai", "text": "Your ventures are fine. The chess belongs with family.", "at": 1777716060}]
        answer = {"groups": [{"group": "projects", "pages": ["trading-bot", "budget-app", "team-finder"], "quote": "How are my projects going?", "wish": False},
                             {"group": "Family", "pages": ["chess", "family"], "quote": "The chess belongs with family.", "wish": True}, "x", {"group": "projects"}]}
        shown = []
        feed.learn("some-ai", turns, ask=lambda s, t: shown.append(t) or answer)
        self.assertIn("GROUPS NOW\n- Family: family, robin", shown[0])
        self.assertEqual((self.groups()["projects"], self.groups()["Family"]), (["budget-app", "team-finder", "trading-bot"], ["family", "robin"]))

    # ---------- their word holds, whatever comes after it ----------
    def use(self, *pages, times=40):
        for _ in range(times):
            measure.used(list(pages), f"talk {time.perf_counter_ns()}")

    def shaped(self, out, **groups):
        return shape.night(lambda s, t: {"changes": [{"out": out, "in": [{"name": n, "about": "x", "pages": p} for n, p in groups.items()]}]}, lambda x: None)

    def test_what_does_not_belong_stays_out_until_they_name_it(self):
        some = ["trading-bot", "team-finder", "budget-app"]
        self.say("Make a group projects with the trading bot, team finder and budget app, not chess", "projects", some, wish=True, **{"not": ["chess"]})
        self.say("How are my projects going?", "projects", [*some, "chess"], day=LATER)
        self.say("Call my projects ventures", "ventures", [*some, "chess"], day=LATER, instead_of="projects", wish=True)
        self.assertEqual(self.groups()["ventures"], sorted(some))
        self.assertEqual(store.groups(store.pages())["ventures"]["theirs"]["not"], {"chess"})
        self.say("The chess is one of my ventures after all", "ventures", ["chess"], day=LATER, wish=True)
        self.assertIn("chess", self.groups()["ventures"])

    def test_a_second_group_they_ask_for_is_a_second_one(self):
        self.say("Make a group called projects with the trading bot, the team finder and the budget app", "projects", ["trading-bot", "team-finder", "budget-app"], wish=True)
        self.say("Make a group called apps with the team finder and the budget app", "apps", ["team-finder", "budget-app"], wish=True)
        self.assertEqual((self.groups()["projects"], self.groups()["apps"]), (["budget-app", "team-finder", "trading-bot"], ["budget-app", "team-finder"]))

    def test_another_spelling_is_a_name_too(self):
        self.projects()
        self.assertEqual(self.say("Call it Project, not projects", "Project", instead_of="projects", wish=True), ["Project"])
        self.assertNotIn("projects", self.groups())
        self.assertTrue(store.groups(store.pages())["Project"]["theirs"]["name"])

    def test_a_wider_group_keeps_to_its_own_word_and_nothing_gets_stuck(self):
        shape.save({**store.groups(store.pages()), "Life": self.group("family", "robin", "health")}, "t")
        self.say("Health belongs in life", "Life", ["health"], wish=True)
        self.say("Chess is no part of life", "Life", wish=True, **{"not": ["chess"]})
        self.say("Chess belongs with family", "Family", ["chess", "family"], wish=True)
        self.assertEqual((self.groups()["Family"], self.groups()["Life"]), (["chess", "family", "robin"], ["family", "health", "robin"]))
        self.use("money", "house-purchase"), self.use("trading-bot", "budget-app")
        self.assertEqual(self.shaped(["Money"], Trade=["trading-bot", "budget-app"], Cash=["money", "house-purchase"]), ["Trade and Cash instead of Money"])

    def test_an_ai_does_not_get_round_it_with_another_name(self):
        self.say("The house purchase is not family", "Family", wish=True, **{"not": ["house-purchase"]})
        self.use("family", "robin", "house-purchase")
        self.assertEqual(self.shaped(["Family"], Home=["family", "robin", "house-purchase"]), [])
        self.assertNotIn("theirs", store.groups(store.pages())["Games"])

    def test_a_group_that_got_too_small_is_not_made_again_as_it_was(self):
        shape.save({"Money": self.group("money", "trading-bot", "budget-app"), "Family": self.group("family", "house-purchase")}, "t")
        self.say("The house purchase is not family", "Family", wish=True, **{"not": ["house-purchase"]})
        self.use("family", "house-purchase"), self.use("money", "budget-app")
        self.shaped([], Family=["family", "house-purchase"])
        self.assertNotIn("Family", self.groups())

    # ---------- views in the night ----------
    def take_back(self):
        c = write.git("rev-parse", "HEAD")[1]
        self.assertTrue(write.git("revert", "--no-edit", c, by="person")[0])
        tend.undone([c])

    def test_what_they_took_back_of_a_view_is_not_done_again(self):
        self.projects()
        four = ["trading-bot", "budget-app", "team-finder", "house-purchase"]
        more = lambda: theirs.night([self.view("projects", *four, "chess", out=["projects"])], date(2026, 5, 3))
        self.assertTrue(more())
        self.take_back()
        self.assertEqual(more(), [])
        gone = date(2026, 5, 2) + timedelta(theirs.TRIAL + 1)
        self.assertEqual(theirs.night([], gone), ["no more projects: it was not used"])
        self.take_back()
        self.assertEqual(theirs.night([], gone + timedelta(1)), [])
        self.assertIn("projects", self.groups())

    def test_their_view_of_the_projects_gains_each_project_and_loses_nothing(self):
        before = self.groups()
        projects.view()
        self.assertEqual(self.groups(), before)         # (they have no such view: none is made)
        self.say("How are my projects going?", "projects", ["trading-bot", "budget-app", "chess"])
        self.say("The team finder is none of my projects", "projects", wish=True, **{"not": ["team-finder"]})
        was = store.groups(store.pages())["projects"]
        projects.view()
        # (what they put there beside the projects stays, and what they said is none of them stays out)
        self.assertEqual(self.groups(), {**before, "projects": ["budget-app", "chess", "house-purchase", "trading-bot"]})
        self.assertEqual(store.groups(store.pages())["projects"], {**was, "pages": was["pages"] | {"house-purchase"}})
        self.assertTrue(write.git("log", "-1", "--format=%s")[1].startswith(shape.MARK))
        head = write.git("rev-parse", "HEAD")[1]
        projects.view()
        self.assertEqual(write.git("rev-parse", "HEAD")[1], head)       # (nothing new: nothing written)
        write.create("project", "Tide clock", "A clock for the tides", ["Noted."], "x", "a test")
        projects.view()
        self.assertIn("tide-clock", self.groups()["projects"])
        self.take_back()
        projects.view()
        self.assertEqual(self.groups()["projects"], ["budget-app", "chess", "house-purchase", "trading-bot"])        # (taken out again: not put back)

    def test_an_ai_takes_no_project_out_of_their_view_of_the_projects(self):
        self.projects()
        four = ["trading-bot", "budget-app", "team-finder", "house-purchase"]
        self.assertEqual(theirs.night([self.view("projects", *four[:3], "chess", out=["projects"])], date(2026, 5, 3)), [])
        self.assertEqual(self.groups()["projects"], sorted(four))
        self.assertTrue(theirs.night([self.view("projects", *four, "chess", out=["projects"])], date(2026, 5, 3)))      # (it may gain)

    def test_what_their_view_of_the_projects_gains_is_told_and_goes_with_the_night(self):
        self.say("How are my projects going?", "projects", ["trading-bot", "budget-app", "chess"])
        before, told, nothing = self.groups()["projects"], [], lambda system, text: {}
        conversations.tidy(0, told.append, nothing)
        self.assertEqual(self.groups()["projects"], sorted([*before, "house-purchase", "team-finder"]))
        self.assertIn("Shape: house-purchase, team-finder in their view of every project", told)
        self.assertTrue(conversations.undo().ok)
        self.assertEqual(self.groups()["projects"], before)
        conversations.tidy(0, told.append, nothing)         # (taken out again: not put back)
        self.assertEqual(self.groups()["projects"], before)

    def test_taking_a_night_back_puts_nothing_into_their_view_of_the_projects(self):
        self.say("How are my projects going?", "projects", ["trading-bot", "budget-app", "chess"])
        projects.night()
        before, n = self.groups()["projects"], conversations._night()
        conversations._keep({**n, "from": write.git("rev-parse", "HEAD")[1], "by": [tend.BY], "open": False})
        tie = {"links": [{"a": "chess", "b": "health", "why": "Played to rest"}]}
        self.assertEqual(links.night(lambda system, text: tie, lambda line: None), 1)
        self.assertTrue(conversations.undo().ok)
        self.assertEqual(self.groups()["projects"], before)
        self.assertEqual(write.git("log", "-1", "--format=%an")[1], "person")

    def test_an_ai_says_what_a_group_they_named_is_about_once_and_no_other_line(self):
        self.projects(day=date.today().isoformat())
        about = lambda: {n: g["about"] for n, g in store.groups(store.pages()).items()}
        was, shown = store.groups(store.pages()), shape.shown(store.groups(store.pages()), shape.living(store.pages()))
        self.assertIn(f"- projects (no line yet): {theirs.NO_LINE}projects Pages: ", shown)
        self.assertIn("- Money: x Pages: ", shown)
        self.assertIn('"no line yet"', shape.PROPOSE)
        said = [{"group": "projects", "about": "What he builds himself"}, {"group": "Money", "about": "All of it"}, {"group": "projects", "about": "x" * 151},
                {"group": ["projects"], "about": "y"}, "projects", {"group": "Games"}]
        for _ in range(20):
            measure.used(["family", "robin"], f"talk {time.perf_counter_ns()}")
        told = []
        shape.night(lambda s, t: {"changes": [], "about": said}, told.append)
        self.assertEqual(told, ["Shape: projects has a line on what it is about"])
        self.assertEqual(store.groups(store.pages()), {**was, "projects": {**was["projects"], "about": "What he builds himself"}})      # (its name, its pages and every other line as they were)
        self.assertEqual(theirs.about([{"group": "projects", "about": "Something else"}]), [])       # (a line there is stays)
        self.take_back()
        self.assertEqual(about()["projects"], f"{theirs.NO_LINE}projects")
        self.assertEqual(theirs.about(said), [])        # (what they took back is not written again)
        self.assertEqual(about()["projects"], f"{theirs.NO_LINE}projects")

    def test_an_ai_neither_changes_their_word_for_it_nor_goes_back_and_forth(self):
        self.projects()
        four = ["trading-bot", "budget-app", "team-finder", "house-purchase"]
        self.assertTrue(store.groups(store.pages())["projects"]["finds"])
        self.assertEqual(theirs.night([self.view("Ventures", *four, out=["projects"])], date(2026, 5, 3)), [])
        self.assertEqual(theirs.night([self.view("projects", *four, out=["projects"])], date(2026, 5, 3)), [])
        self.assertTrue(store.groups(store.pages())["projects"]["finds"])
        some = ["robin", "chess", "health"]
        night = lambda name, out=(): bool(theirs.night([self.view(name, *some, out=out)], date(2026, 5, 3)))
        self.assertEqual([night("Waiting"), night("Pending", ["Waiting"]), night("Waiting", ["Pending"])], [True, True, False])

    def test_one_set_of_pages_is_one_view_and_one_subject_is_not_two(self):
        some = ["health", "chess", "robin"]
        self.assertEqual(theirs.night([{"out": [], "in": [{"name": n, "about": "x", "pages": some} for n in ("A", "B")]}], date(2026, 5, 3)), [])
        shape.save({**store.groups(store.pages()), "Life": self.group("money", "trading-bot", "budget-app", "house-purchase", "health")}, "t")
        self.assertEqual(theirs.night([self.view("Papers", "money", "budget-app", "house-purchase")], date(2026, 5, 3)), [])

    def test_a_view_that_had_its_time_does_not_stand_in_the_way_of_a_subject(self):
        self.say("How are my projects going?", "projects", ["trading-bot", "budget-app", "house-purchase"])
        self.assertTrue(theirs.night([], date(2026, 7, 1)))
        self.use("health", "money", "trading-bot", "budget-app", "house-purchase", times=60), self.use("family", "robin")
        shape.night(lambda s, t: {"changes": []}, lambda x: None)
        self.assertIn("health", self.groups()["Money"])

    def test_a_group_that_is_there_again_after_undo_can_grow(self):
        self.say("I do not want a group money", "Money", wish=True, gone=True)
        self.assertTrue(tend._state()["not"]["made"])
        self.take_back()
        self.assertEqual(tend._state()["not"]["made"], [])

    def test_the_screen_keeps_a_view_apart_from_the_subjects(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "features" / "screen" / "os"))
        import reader
        self.say("Make a group called list with health and chess", "list", ["health", "chess"], wish=True)
        there = {p["id"]: p for p in reader.Brain().fresh().map()["pages"]}
        self.assertEqual([(there[p]["group"], there[p]["within"], there[p]["groups"]) for p in ("health", "chess")], [("", "", ["list"]), ("Games", "Games", ["Games", "list"])])

    # ---------- told, and taken back ----------
    def head(self):
        return write.git("rev-parse", "HEAD")[1]

    def night_from(self, at):
        settings.folder().mkdir(parents=True, exist_ok=True)
        write.put(settings.folder() / "night.json", json.dumps({"done": 1777716000, "after": 0, "from": at, "by": ["some-ai", tend.BY], "tries": {}}))

    def waiting(self, name="Waiting", *pages):
        self.assertTrue(theirs.night([self.view(name, *(pages or ("robin", "chess", "health")))], date(2026, 5, 3)))

    def test_what_an_ai_did_is_taken_back_and_their_own_word_stays(self):
        at, before = self.head(), self.groups()
        self.night_from(at)
        self.assertEqual(conversations.news("")["lines"], [])
        self.say("Money should be called finances", "finances", instead_of="Money", wish=True)
        self.assertEqual((conversations.news(at)["lines"], conversations.news(at)["asked"]), ([], ["Money is called finances now"]))
        self.assertFalse(conversations.undo_groups().ok)
        self.waiting()
        write.remember("Runs on Mondays", "health", "some-ai", "a talk")
        told = conversations.news(at)
        self.assertEqual((told["lines"], told["asked"]), (["a new group, Waiting: Chess and 2 more"], ["Money is called finances now"]))
        self.assertEqual(conversations.news(told["until"])["lines"], [])
        self.assertTrue(conversations.undo_groups().ok)
        self.assertEqual(self.groups(), {"finances": before["Money"], "Games": before["Games"], "Family": before["Family"]})
        self.assertIn("Runs on Mondays", store.pages()["health"].body)
        self.assertFalse(conversations.undo_groups().ok)
        self.assertEqual(theirs.night([self.view("Pending", "robin", "chess", "health")], date(2026, 5, 3)), [])
        self.assertTrue(conversations.undo().ok)          # (the rest of the night can still go too)
        self.assertNotIn("Runs on Mondays", store.pages()["health"].body)
        self.assertEqual(self.groups(), before)

    def test_it_is_what_they_were_told_of_that_goes_whatever_came_after(self):
        at = self.head()
        self.waiting()
        told = conversations.news(at)
        self.night_from(self.head())
        self.projects()
        self.waiting("Learning", "health", "team-finder", "family")
        self.assertTrue(conversations.undo_groups(told["since"], told["until"]).ok)
        self.assertEqual([n for n in ("Waiting", "projects", "Learning") if n in self.groups()], ["projects", "Learning"])
        self.assertTrue(conversations.undo_groups().ok)
        self.assertEqual([n for n in ("Waiting", "projects", "Learning") if n in self.groups()], [])
        self.assertEqual(self.projects(), [])
        self.assertEqual(conversations.news("0" * 40)["lines"], [])

    def as_ai(self, out, **groups):
        """A change that an AI made, whatever spoke for it."""
        now = store.groups(store.pages())
        new = shape._carried(now, shape.changed(now, {"out": out, "in": [{"name": n, "about": "x", "pages": set(p)} for n, p in groups.items()]}))
        shape.save(new, " and ".join(groups), now, views=True)

    def test_what_they_ask_of_a_group_outlives_the_undo_of_how_it_came(self):
        self.say("The house purchase is not family", "Family", wish=True, **{"not": ["house-purchase"]})
        at = self.head()
        self.as_ai(["Family"], Home=["family", "robin", "health"])
        told = conversations.news(at)
        self.say("Chess belongs in Home", "Home", ["chess"], wish=True)
        self.assertIn("builds on that", conversations.undo_groups(told["since"], told["until"]).say)
        self.assertIn("chess", self.groups()["Home"])

    def test_a_page_they_moved_since_does_not_come_back_with_the_old_group(self):
        at = self.head()
        self.as_ai(["Money"], Finances=["money", "trading-bot", "budget-app", "house-purchase", "health"])
        told = conversations.news(at)
        self.say("The house purchase belongs with family", "Family", ["house-purchase"], wish=True)
        self.assertTrue(conversations.undo_groups(told["since"], told["until"]).ok)
        self.assertEqual((self.groups()["Money"], self.groups()["Family"]), (["budget-app", "money", "trading-bot"], ["family", "house-purchase", "robin"]))
        self.waiting()
        self.assertEqual(conversations.news(told["until"])["lines"], ["a new group, Waiting: Chess and 2 more"])      # (not their own undo)

    def test_two_nights_taken_back_at_once_do_not_return(self):
        at = self.head()
        now = store.groups(store.pages())
        shape.save({**now, "Family": self.group("family", "robin", "health", "chess")}, "2 pages found a group", now, views=True)
        self.as_ai(["Family"], Home=["family", "health", "chess"])
        self.assertTrue(conversations.undo_groups(at, self.head()).ok)
        self.assertEqual(self.groups()["Family"], ["family", "robin"])
        self.assertTrue(shape.refused_change({"out": ["Family"], "in": [{"name": "Home", "about": "x", "pages": {"family", "health", "chess"}}]}, store.groups(store.pages())))
        self.assertIn("nothing left", conversations.undo_groups(at, self.head()).say)

    def test_a_group_whose_change_was_taken_back_is_as_free_as_before(self):
        self.use("health", "money", "trading-bot", "budget-app", "house-purchase", times=60), self.use("family", "robin")
        for change in (lambda: self.say("Money should be called finances", "finances", instead_of="Money", wish=True),
                       lambda: self.say("How are my finances", "finances", ["money", "trading-bot", "budget-app"]),
                       lambda: shape.save({**{n: g for n, g in store.groups(store.pages()).items() if n != "Money"}, "Wealth": self.group("money", "trading-bot", "budget-app")}, "Wealth instead of Money")):
            change()
            self.take_back()
        self.assertTrue(shape.refused_change({"out": ["Money"], "in": [{"name": "Riches", "about": "x", "pages": {"money", "trading-bot", "budget-app", "house-purchase"}}]}, store.groups(store.pages())))
        shape.night(lambda s, t: {"changes": []}, lambda x: None)
        self.assertIn("health", self.groups()["Money"])

    def test_what_they_do_not_want_does_not_come_back_with_more_pages(self):
        self.projects()
        self.say("I do not want a group projects", "projects", wish=True, gone=True)
        self.assertEqual(theirs.night([self.view("Project", "trading-bot", "budget-app", "team-finder", "house-purchase", "health", "robin", "games", "chess")], date(2026, 5, 3)), [])
        self.say("Robin is not family", "Family", wish=True, **{"not": ["robin"]})
        self.use("family", "robin", "health", "games")
        self.shaped([], Family=["family", "robin", "health", "games"])
        self.assertNotIn("Family", self.groups())
        self.say("Make a group family with health and family", "Family", ["family", "health", "robin"], wish=True)
        self.assertNotIn("robin", self.groups()["Family"])

    def test_only_the_app_and_a_person_take_groups_back(self):
        from brain import __main__ as main
        with mock.patch.object(main, "at_keyboard", lambda: False), mock.patch.object(conversations, "undo", lambda: self.fail("all of it")):
            self.assertEqual(main.main(["undo", "--as", "app"]), 1)
            self.assertEqual(main.main(["undo", "--groups"]), 1)
            with mock.patch.object(conversations, "undo_groups") as back:
                back.return_value = write.Done(True, "back")
                self.assertEqual(main.main(["undo", "--groups", "--as", "app"]), 0)
                self.assertEqual(main.main(["undo", "--groups", "a..b", "--as", "app"]), 0)
                self.assertEqual([c.args for c in back.call_args_list], [("", ""), ("a", "b")])

    def test_a_forgotten_person_is_in_no_mark_either(self):
        write.create("person", "Zo\u00eb Miller", "A friend", ["Noted."], "x", "a test")
        self.say("Make a group called crew with zoe miller and robin", "crew", ["zoe-miller", "robin"], wish=True)
        self.say("I do not want a group crew", "crew", wish=True, gone=True)
        with write.lock():
            write.save({store.pages()["zoe-miller"].path: None}, "brain", "gone")
        write.forget("Zo\u00eb", "person", True)
        self.assertNotIn("zoe", (settings.folder() / "tend.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
