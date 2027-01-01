"""Their assistant gets another name, and the brain follows (write/named.py). Made-up people, no AI."""
import json
import os
import re
import unittest
from datetime import date
from unittest import mock

from test_framework import Framework as Base

from brain import __main__ as command
from brain import checks, conversations, feed, lately, named, settings, store, tend, write
from brain.search import search

TODAY = date.today().isoformat()


class Named(Base):
    def setUp(self):
        super().setUp()
        self.page("systems/nova.md", "system", "How Sam wants Nova to work", "Nova", "- Nova never whispers. (2026-01-02)\n- Nova's voice is calm, as [[robin]] likes it. (2026-01-02)\n- The name Nova was Robin's idea. (2026-01-02)")
        self.page("me/home.md", "me", "The flat", "Home", "- [[nova]] may switch the lamps. (2026-01-02)\n- Saw the film Nova with Robin. (2026-01-02)\n- Ask [[nova|Nova]] or [[nova#voice]]. (2026-01-02)")
        self.commit()
        self.call("Nova")

    def commit(self):
        write.put(self.home / "index.md", store.index(store.pages()))
        self.git("-c", "core.autocrlf=false", "add", "-A"), self.git("-c", "user.name=brain", "-c", f"user.email={write.MAIL}", "commit", "-qm", "pages")

    def call(self, name, *was):
        write.put(settings.folder() / "owner", json.dumps({"pid": 1, "name": name, "was": was}))
        named.step()

    def sound(self):
        self.assertEqual([x for x in store.problems(store.pages()) if "nothing links" not in x and ": no " not in x], [])
        self.assertEqual(self.git("status", "--porcelain"), "")

    def body(self, name):
        return store.pages()[name].body

    def test_the_page_its_words_and_what_leads_to_it_follow_in_one_commit(self):
        head = self.git("rev-list", "--count", "HEAD")
        self.call("Clio")
        pages = store.pages()
        self.assertNotIn("nova", pages)
        self.assertEqual(pages["clio"].title, "Clio")
        self.assertEqual(pages["clio"].front["summary"], "How Sam wants Clio to work")
        for line in ("- Clio never whispers. (2026-01-02)", "- Clio's voice is calm, as [[robin]] likes it. (2026-01-02)", "- The name Nova was Robin's idea. (2026-01-02)", f"- It was called Nova until {TODAY}. ({TODAY})"):
            self.assertIn(line, pages["clio"].body.splitlines())
        self.assertEqual(pages["home"].body.strip().splitlines()[2:], ["- [[clio]] may switch the lamps. (2026-01-02)", "- Saw the film Nova with Robin. (2026-01-02)", "- Ask [[clio|Nova]] or [[clio#voice]]. (2026-01-02)"])
        self.assertEqual(search("how does Nova speak")[0]["page"], "clio")
        self.assertIn("nova", pages["clio"].front["also"])
        self.assertEqual(int(self.git("rev-list", "--count", "HEAD")), int(head) + 1)
        self.sound()
        named.step(), named.step()
        self.assertEqual(int(self.git("rev-list", "--count", "HEAD")), int(head) + 1)
        self.git("-c", "user.name=x", "-c", "user.email=x@x", "revert", "--no-edit", "HEAD")
        self.assertIn("nova", store.pages())

    def test_every_record_that_names_it_follows(self):
        write.put(self.home / "groups.jsonl", json.dumps({"name": "Nova things", "about": "Nova", "pages": ["home", "nova"], "finds": True, "theirs": {"name": True, "pages": ["nova"], "not": ["nova"]}}) + "\nnot json\n")
        write.put(self.home / "links.jsonl", json.dumps({"pages": ["nova", "sailing"], "why": "Nova reads the wind", "said": True}) + "\n" + json.dumps({"pages": ["about", "nova"], "why": "x", "said": False}) + "\n")
        write.put(self.home / "checks.jsonl", checks.text([{"q": "who never whispers", "expect": "Nova never whispers"}, {"q": "whose voice is calm", "expect": "Nova's voice is calm", "by": "upkeep", "page": "nova"}, {"q": "which film", "expect": "film Nova"}]))
        self.commit()
        write.put(settings.folder() / "tend.json", json.dumps({"seen": {"nova": [tend._mark(self.body("nova")), "2026-02-02"], "home": [tend._mark(self.body("home")), "2026-02-03"]}, "asked": {}, "failed": {"nova": 1},
                  "links": {"shown": {"nova": ["x", 1, 0]}, "named": {"nova sailing": 2}}, "mains": {"k": ["nova", "robin"], "j": 3},
                  "not": {"linked": [["nova", "robin"]], "names": ["nova"], "apart": [["nova", "nova"]], "gone": [["2026-01-01", "nova", "about", "nova"]], "put": [["nova", "robin", "about"]]}}))
        write.put(settings.folder() / "used.jsonl", '{"at": 1, "talk": "t", "pages": ["home", "nova"]}\nbroken\n')
        line = "- Nova never whispers. (2026-01-02)"
        settings.note(json.dumps({"k": lately.key("nova", line), "page": "nova", "said": "2026-01-02", "learnt": "2026-01-02T10:00", "by": "my-ai", "msg": "m1"}), "receipts.jsonl")
        self.call("Clio")
        pages = store.pages()
        self.assertEqual(store.groups(pages)["Nova things"], {"about": "Nova", "pages": {"home", "clio"}, "finds": True, "theirs": {"name": True, "pages": {"clio"}, "not": {"clio"}}})
        self.assertEqual({k: v["why"] for k, v in store.linked(pages).items()}, {("clio", "sailing"): "Nova reads the wind", ("about", "clio"): "x"})
        self.assertIn("not json", (self.home / "groups.jsonl").read_text(encoding="utf-8"))
        asked, failed = checks.run()
        self.assertEqual((failed, asked[1]["page"], asked[1]["expect"], asked[2]["expect"]), ([], "clio", "Clio's voice is calm", "film Nova"))
        t = tend._state()
        self.assertEqual([tend.was_seen(pages[n], t) for n in ("clio", "home")], ["2026-02-02", "2026-02-03"])
        self.assertEqual((t["failed"], t["links"]["shown"], t["links"]["named"], t["mains"]), ({"clio": 1}, {"clio": ["x", 1, 0]}, {"clio sailing": 2}, {"k": ["clio", "robin"], "j": 3}))
        self.assertEqual(t["not"], {"linked": [["clio", "robin"]], "names": ["nova"], "apart": [["clio", "nova"]], "gone": [["2026-01-01", "nova", "about", "clio"]], "put": [["clio", "robin", "about"]]})
        self.assertEqual((settings.folder() / "used.jsonl").read_text(encoding="utf-8"), '{"at": 1, "talk": "t", "pages": ["home", "clio"]}\nbroken\n')
        self.assertEqual(lately.receipt(lately.receipts(), "clio", "- Clio never whispers. (2026-01-02)")["msg"], "m1")

    def test_a_busy_brain_and_a_stop_in_the_middle_cost_nothing(self):
        with mock.patch.object(write, "lock", side_effect=write.Busy("busy")):
            self.call("Clio")
        self.assertIn("nova", store.pages())
        named.step()
        self.assertIn("clio", store.pages())
        self.call("Mira")
        # after the pages and before the notes: and by then it is called Clio again
        write.put(settings.folder() / named.FILE, json.dumps({"name": "Nova", "was": [], "left": [], "page": "mira"}))
        save = write.save

        def stops(*a):
            save(*a)
            raise KeyboardInterrupt
        with mock.patch.object(write, "save", stops), self.assertRaises(KeyboardInterrupt):
            self.call("Zed")
        count = self.git("rev-list", "--count", "HEAD")
        named.step()
        self.assertEqual(self.git("rev-list", "--count", "HEAD"), count)
        self.assertEqual(json.loads((settings.folder() / named.FILE).read_text(encoding="utf-8"))["left"], [])
        with mock.patch.object(named, "_notes", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            self.call("Clio")
        named.step()
        self.assertIn("clio", store.pages())
        with mock.patch.object(write, "save", stops), self.assertRaises(KeyboardInterrupt):
            self.call("Ada")
        self.call("Kit")
        self.assertIn("kit", store.pages())
        self.assertEqual([p.id for p in store.pages().values() if p.type == "system"], ["kit"])
        self.assertIn("[[kit]] may switch", self.body("home"))
        self.sound()

    def test_headings_the_upkeep_gave_it_are_still_its_own(self):
        self.page("systems/nova.md", "system", "How", "Nova", "- Nova waits. (2026-01-02)\n\n## How Nova speaks\n\n- Softly. (2026-01-02)")
        self.commit()
        write.put(settings.folder() / "tend.json", json.dumps({"seen": {}, "asked": {}, "failed": {}, "headed": {"nova": ["How Nova speaks"]}}))
        self.call("Clio")
        self.assertEqual(tend._state()["headed"], {"clio": ["How Clio speaks"]})
        self.assertIn("\n## How Clio speaks\n", self.body("clio"))

    def test_half_a_write_is_put_back_and_done_again(self):
        real = write.put

        def dies(path, text):
            if path.name == "home.md":
                raise KeyboardInterrupt
            real(path, text)
        # (the program is gone: nothing is put right by it)
        with mock.patch.object(write, "put", dies), mock.patch.object(write, "git", side_effect=write.git), self.assertRaises(KeyboardInterrupt):
            self.call("Clio")
        self.assertIn("nova", store.pages())
        self.sound()
        named.step()
        self.assertIn("clio", store.pages())
        self.sound()

    def test_several_names_in_a_row_while_nobody_looked_and_back_again(self):
        self.call("Mira", "Nova", "Clio")
        self.assertIn("Mira never whispers", self.body("mira"))
        self.call("Nova")
        self.assertIn("- Nova never whispers. (2026-01-02)", self.body("nova"))
        self.assertIn("- The name Nova was Robin's idea. (2026-01-02)", self.body("nova"))
        self.call("Clio"), self.call("Nova"), self.call("Nova")
        self.assertEqual([p for p in store.pages() if store.pages()[p].type == "system"], ["nova"])
        self.assertIn("[[nova]] may switch", self.body("home"))
        self.sound()

    def test_the_names_before_the_first_look_are_known_from_the_app(self):
        (settings.folder() / named.FILE).unlink()
        self.call("Clio", "Nova")
        self.assertIn("Clio never whispers", self.body("clio"))
        for damaged in ('{"name": 5}', '{"name": "Clio", "left": "x", "was": 7, "page": ["a"], "not": 4}'):
            write.put(settings.folder() / named.FILE, damaged)
            self.call("Mira", "Nova", "Clio")
            self.assertIn("Mira never whispers", self.body("mira"))
            self.call("Clio")

    def test_a_friend_a_list_or_another_ai_of_that_name_keeps_its_page(self):
        friend = self.text("robin")
        self.call("Robin")
        pages = store.pages()
        self.assertEqual(self.text("robin"), friend)
        self.assertEqual(pages["robin-assistant"].title, "Robin")
        self.assertIn("- [[robin-assistant]] may switch", pages["home"].body)
        self.assertIn("as [[robin]] likes it", pages["robin-assistant"].body)
        self.assertEqual(json.loads((settings.folder() / named.FILE).read_text(encoding="utf-8"))["page"], "robin-assistant")
        for name, its in (("Projects", "projects-assistant"), ("About", "about-assistant"), ("Con", "con-assistant"), ("Ирина", "assistant"), ("Zoë Prime", "zoe-prime"), ("Clio", "clio")):
            self.call(name)
            self.assertIn(f"{name} never whispers", self.body(its))
            self.assertEqual(self.text("robin"), friend)
        self.page("systems/codex.md", "system", "How they want codex", "codex", "- Codex is another one. (2026-01-02)")
        (self.home / "systems/codex.md").write_text(self.text("codex").replace("from: [test]", "from: [plugged in]"), encoding="utf-8")
        self.commit()
        other = self.text("codex")
        self.call("Codex"), self.call("Mira")
        self.assertEqual(self.text("codex"), other)
        self.assertIn("Mira never whispers", self.body("mira"))
        self.sound()

    def test_a_page_of_the_new_name_that_is_on_it_too_is_joined_and_another_is_not(self):
        self.page("systems/clio.md", "system", "What Clio is to do", "Clio", "- Clio, formerly Nova, tells no jokes. (2026-01-03)\n- Nova never whispers. (2026-01-02)\n- Nova never whispers.\n  Not at night either. (2026-01-02)\n\n## Mornings\n\n- Wakes [[robin]] at 7. (2026-01-03)")
        self.page("systems/mira.md", "system", "The pump in the cellar", "Mira", "- Mira runs at night. (2026-01-03)\n- Clio reads its level. (2026-01-03)")
        self.commit()
        pump = self.text("mira")
        self.call("Clio")
        body = self.body("clio")
        for line in ("tells no jokes", "- What Clio is to do", "- Wakes [[robin]] at 7. (2026-01-03)", "## Mornings"):
            self.assertIn(line, body)
        self.assertEqual(body.count("never whispers"), 2)
        self.assertIn("- Clio never whispers.\n  Not at night either. (2026-01-02)\n", body)
        self.sound()
        self.call("Mira")
        self.assertEqual(self.text("mira"), pump)
        self.assertIn("tells no jokes", self.body("mira-assistant"))
        self.sound()

    def test_something_else_of_its_name_is_never_taken_for_its_page(self):
        (self.home / "systems/nova.md").unlink()
        self.page("me/home.md", "me", "The flat", "Home", "- See [[mira]]. (2026-01-02)")
        self.page("systems/mira.md", "system", "The pump in the cellar", "Mira", "- Mira runs at night. (2026-01-03)")
        self.commit()
        pump = self.text("mira")
        self.call("Mira"), self.call("Zed")
        self.assertEqual(self.text("mira"), pump)
        self.page("systems/zed.md", "system", "How Sam wants Zed", "Zed", "- Zed hums. (2026-01-03)")      # (learnt later: that is its own)
        self.commit()
        self.call("Kit")
        self.assertIn("Kit hums", self.body("kit"))

    def test_a_page_in_capitals_is_found(self):
        (self.home / "systems/nova.md").unlink(), self.commit()
        self.page("systems/Nova.md", "system", "How Sam wants Nova", "Nova", "- Nova waits. (2026-01-02)")
        self.page("me/home.md", "me", "The flat", "Home", "- [[Nova]] may switch. (2026-01-02)")
        self.commit()
        self.call("Clio")
        self.assertIn("[[clio]] may", self.body("home"))
        self.sound()

    def test_words_that_only_look_like_the_name_stay(self):
        swap = lambda line, old="Nova", new="Clio", kind="": named._swap(line, {old: kind}, new)
        for line in ("- Plays Nova Scotia radio.", "- Likes Bossa Nova at night, loves Super Nova music.", "- See https://nova.test/Nova and C:/Nova/x.", "- Runs `Nova --quiet`.", "- A supernova, a Novation.", "- He calls it Nova.",
                     "- Answers to \"Nova\".", "- Nova means new star.", "- In March 2026 Nova spoke too fast. (2026-04-01)", "- It was called Ada and Bo and Cy and Nova until 2026-01-01.", "- Nova 3 is a phone.", "- mail nova@Nova.example.com"):
            self.assertEqual(swap(line), line)
        for line, now in (("- Tell Nova to wait.", "- Tell Clio to wait."), ("- **Nova** and (Nova), Nova.", "- **Clio** and (Clio), Clio."), ("- Nova’s own.", "- Clio’s own."), ("- Nova may use my name.", "- Clio may use my name."), ("- Wants Nova to ask first; on 2026-12-30 he agreed to more.", "- Wants Clio to ask first; on 2026-12-30 he agreed to more."), ("- No need to say \"Hey Nova\" twice, when he calls Nova.", "- No need to say \"Hey Clio\" twice, when he calls Clio.")):
            self.assertEqual(swap(line), now)
        self.assertEqual(swap("- Atlas' voice. Atlas is calm.", "Atlas"), "- Clio's voice. Clio is calm.")
        self.assertEqual(swap("- Nova Prime waits. Nova-Prime too.", "Nova Prime", "Zoë"), "- Zoë waits. Zoë too.")
        self.assertEqual(swap("- Will it rain? Tell Will to look. Will's voice.", "Will", kind="word"), "- Will it rain? Tell Clio to look. Clio's voice.")
        self.assertEqual(swap("- Quiet on Friday.", "Friday", kind="day"), "- Quiet on Friday.")
        self.assertEqual(named._common(["Will", "Friday", "Nova"], {"a": store.Page("a", None, {}, "I will go. Nova waits, the nova too. [[nova]]")}), {"Will": "word", "Friday": "day", "Nova": ""})

    def test_no_page_no_name_or_no_name_at_all_changes_nothing(self):
        (self.home / "systems/nova.md").unlink()
        self.page("me/home.md", "me", "The flat", "Home", "- Nova. (2026-01-02)")
        self.commit()
        head = self.git("rev-parse", "HEAD")
        for name in ("Clio", "Nova", "", "no_name", "x" * 30, "<b>", 7, None, settings.TAKEN):
            self.call(name)
        write.put(settings.folder() / "owner", "{")
        named.step()
        (settings.folder() / "owner").unlink()
        named.step()
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        self.sound()

    def test_the_page_it_is_plugged_in_by_says_the_new_name_too(self):
        write.put(self.home / "systems/not-skynet.md", (self.home / "systems/nova.md").read_text(encoding="utf-8").replace("# Nova", "# not-skynet").replace("[test]", "[plugged in]"))
        self.commit()
        self.call("Clio")
        self.assertEqual(store.pages()["not-skynet"].title, "not-skynet")
        self.assertIn("- Clio never whispers. (2026-01-02)", self.body("not-skynet"))
        self.assertNotIn("It was called", self.body("not-skynet"))
        (self.home / "systems/clio.md").unlink()
        self.page("me/home.md", "me", "The flat", "Home", "- Nothing. (2026-01-02)")
        self.commit()
        self.call("Mira")
        self.assertIn(f"It was called Clio until {TODAY}.", self.body("not-skynet"))
        self.assertEqual(search("what does Mira want")[0]["page"], "not-skynet")

    def test_what_is_learnt_later_goes_to_the_one_page_under_either_name(self):
        self.call("Clio")
        seen = []
        answer = {"facts": [{"page": "nova", "fact": "Speaks French at breakfast", "quote": "Nova, speak French at breakfast"}],
                  "new_pages": [{"type": "topic", "title": "Nova", "summary": "Clio, as it was called before", "facts": [{"fact": "Reads the news at noon", "quote": "read me the news at noon"}]},
                                {"type": "topic", "title": "Nova", "summary": "A film", "facts": [{"fact": "They liked the film about a star", "quote": "I liked the film about a star"}]}]}

        def ask(system, text):
            seen.append(text)
            return json.loads(json.dumps(answer)) if "THE CONVERSATION, of" in text else {}
        said = "Nova, speak French at breakfast. Clio, read me the news at noon. I liked the film about a star."
        with mock.patch.object(feed, "_elsewhere", lambda *a: None):
            feed.learn("my-ai", [{"who": "person", "text": said, "at": 1767600000}], "", ask)
        self.assertIn("THEIR ASSISTANT is called Clio, and was called Nova before.", seen[0])
        self.assertIn("on the page clio:", seen[0])
        self.assertIn("Speaks French", self.body("clio"))
        self.assertIn("Reads the news", self.body("clio"))
        self.assertEqual(store.pages()["nova"].type, "topic")       # (something else of that name)
        self.assertIn("about a star", self.body("nova"))

    def test_a_list_the_program_keeps_still_fits_its_mark(self):
        its = ["- [[nova]]", "- [[robin]]"]
        write.put(self.home / "topics/voices.md", f"---\ntype: topic\nsummary: All voices\nupdated: 2026-01-02\nfrom: [the pages]\nmain: true\n---\n# Voices\n\n## Looked up: What there is on Voices\n\nLooked up by upkeep on 2026-01-02 10:00, not said by the person (ref {store.ref('voices', its)}).\n\n" + "\n".join(its) + "\n\n## Known\n")
        self.commit()
        self.call("Clio")
        m = next(store.LOOKED.finditer(self.body("voices")))
        self.assertEqual(m["ref"], store.ref("voices", ["- [[clio]]", "- [[robin]]"]))

    def test_the_program_sees_to_it_and_an_ai_has_no_way_to(self):
        write.put(settings.folder() / "owner", json.dumps({"name": "Clio"}))
        with mock.patch.object(conversations, "gather"), mock.patch("builtins.print"):
            command.run(once=True)
        self.assertIn("clio", store.pages())
        for f in command.files().values():
            if f.name == "mcp.py":
                self.assertNotRegex(f.read_text(encoding="utf-8"), r"import [^\n]*\bnamed\b")

    def test_a_page_written_in_another_way_loses_nothing(self):
        raw = "---\ntype: system\nsummary: \"Nova, the voice\"\nodd key: kept\nupdated: 2026-01-02\nfrom: [x,y]\n---\n\n- Nova waits.\n```\nNova --run\n```\n"
        (self.home / "systems/nova.md").write_bytes(raw.replace("\n", "\r\n").encode("utf-8"))
        self.commit()
        self.call("Clio")
        text = self.text("clio")
        for part in ("odd key: kept", "from: [x,y]", "# Clio\n", "- Clio waits.", "\nNova --run\n"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()
