"""The browser and the calendar as something the brain reads: only on a yes in its own window, only what may leave, and all of
it can be taken back (a made-up browser, a made-up calendar; no AI, no network and no window)."""
import contextlib
import io
import json
import os
import re
import time
import unittest
from datetime import date, timedelta
from unittest import mock

from test_lookup import Lookup

import bench_history
from made_browser import MONDAY, made
from brain import __main__ as command
from brain import appointments, conversations, documents, history, locked, lookup, mail, settings, store, worker, write

ADDRESS = "https://cal.example/private-7f3ab2c9/basic.ics"
LAST = MONDAY - timedelta(7)
TODAY = date.today()


class Source(Lookup):
    NAME = ""

    def setUp(self):
        super().setUp()
        self.places = self.papers.parent / "browser"
        for of, name, new in ((history, "PLACES", {"Chrome": self.places}), (locked, "_windows", lambda data, lock: data[::-1])):
            p = mock.patch.object(of, name, new)
            p.start(), self.addCleanup(p.stop)
        lookup._looked.clear()

    def run_(self, *argv, says=True, typed="", keyboard=True):
        """-> (how it ended, what was printed, what the window said)"""
        shown = []
        with mock.patch.object(command.ask, "yes", lambda *text: shown.append("\n".join(text)) or says), mock.patch.object(command, "at_keyboard", lambda: keyboard), \
                mock.patch.object(command.getpass, "getpass", lambda asked: typed), mock.patch("builtins.input", lambda *a: "y"), contextlib.redirect_stdout(io.TextIOWrapper(io.BytesIO(), encoding="utf-8")) as out:
            code = command.main([*argv])
            out.flush()
            return code, out.buffer.getvalue().decode("utf-8"), "\n".join(shown)

    def yes(self, turn="nightly", **more):
        return self.run_("ask", self.NAME, turn, **more)

    def kept(self):
        """Everything in the settings folder but what is locked."""
        return "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in settings.folder().rglob("*") if f.is_file() and f.parent.name != "locked" and f.suffix != ".lock")


class Browser(Source):
    NAME = "history"

    def setUp(self):
        super().setUp()
        self.visits = [("https://www.kestrel-boats.example/hulls?id=77", "Kestrel hulls", LAST, 6, 0), ("https://mybank.example/a", "Overview", LAST, 9, 0), ("https://accounts.shop.example/", "Sign in", LAST, 9, 0),
                       ("https://find.example/search?q=knee+pain", "knee pain - Find", LAST, 5, 0), ("https://frame.example/", "Ad", LAST, 9, 3), ("https://again.example/", "Again", LAST, 9, 8),
                       ("http://192.168.1.4/router", "Router", LAST, 9, 0), ("https://once.example/", "Once", LAST, 1, 0), ("https://now.example/", "Now", TODAY, 9, 0),
                       ("https://old.example/", "Old", MONDAY - timedelta(7 * 14), 9, 0)]
        self.marks = [("Boats", [("Kestrel 22 owners", "https://kestrel.example/owners?u=sam"), ("My payslips", "https://hr.example/x")]), ("Bank", [("Harbour", "https://harbour.example/")]),
                      ("knots - Find", "https://find.example/search?q=knots"), ("New one", "https://new.example/", 2024)]
        made(self.places / "Default", self.visits, self.marks)
        self.answers = [{"fact": "Looked at the Kestrel boats often", "quote": "kestrel-boats.example: 6 visits on 1 day", "page": 1, "on": ""}]

    def test_only_sites_and_how_often_leave_and_nothing_private(self):
        file = self.places / "Default/History"
        before = (file.read_bytes(), file.stat().st_mtime, sorted(self.papers.parent.rglob("*")))
        items = history.there(history.found())
        text = "\n".join(history.read(i)[1][1] for i in items.values())
        self.assertEqual((file.read_bytes(), file.stat().st_mtime, sorted(self.papers.parent.rglob("*"))), before)
        week = next(history.read(i)[1][1] for i in items.values() if "sites in" in i.name)
        self.assertEqual(week.splitlines()[1:], ["kestrel-boats.example: 6 visits on 1 day", "find.example: 5 visits on 1 day"])
        self.assertIn("Kestrel 22 owners (kestrel.example), in the folder Boats", text)
        self.assertIn("New one (new.example)", text)
        for never in ("bank", "accounts", "knee", "knots", "frame", "again", "192", "once.example", "now.example", "old.example", "payslips", "Harbour", "?", "hulls", "https"):
            self.assertNotIn(never, text, never)
        self.assertEqual(len(items), 3)

    def test_private_sites(self):
        for host in ("paypal.com", "mail.example.com", "id.example.org", "tinder.com", "steuern.example.ch", "service.gov.uk", "my.example.com", "web.whatsapp.com", "krankenkasse.example", "nas.local", "pornsite.example"):
            self.assertEqual(history.site(f"https://{host}/"), "", host)
        for host in ("video.example", "github.com", "de.wikipedia.org", "idealo.example"):
            self.assertEqual(history.site(f"https://www.{host}/x?y=1"), host)
        self.assertEqual([history.site(x) for x in ("file:///D:/made-up/a.html", "chrome://settings", "javascript:x", "https://localhost/")], [""] * 4)

    def test_nothing_without_a_yes_in_the_window_whoever_types(self):
        self.assertEqual(self.run_("sources", "history", "nightly", keyboard=False)[0], 1)
        for says in (False, None):
            code, said, shown = self.run_("sources", "history", "nightly", says=says)
            self.assertEqual((code, lookup.mode("history"), self.sent), (1, "", []))
        for told in ("every night?", "Chrome (Default)", "Claude (Anthropic)", "can miss one", "Never a whole address"):
            self.assertIn(told, shown)
        lookup._set(sources={"history": "nightly"})         # (written there by some program: there is no yes with it)
        with mock.patch.object(lookup, "reader", lambda: ("a model, on this PC", False)):
            self.night(1)
        self.assertEqual((self.sent, self.queue_()), ([], []))

    def queue_(self):
        return list(lookup._load("history")["queue"])

    def test_a_week_is_read_once_and_taken_back(self):
        before = self.everything()
        self.assertEqual(self.yes()[0], 0)
        self.go()
        self.assertEqual(len(self.sent), 3)
        self.assertIn("THE LIST is called Chrome (Default), sites in the week from", "".join(self.sent))
        self.assertIn("Kestrel boats often", self.body("from-your-browser"))
        made(self.places / "Default", self.visits[:1], self.marks)      # (the browser dropped some of it)
        self.night(2)
        self.assertEqual(len(self.sent), 3)
        made(self.places / "Default", self.visits, [*self.marks, ("Another", "https://another.example/", 2024)])
        self.night(3)
        self.assertEqual(len(self.sent), 4)                 # (that year alone)
        self.assertNotIn("kestrel", self.kept().lower())
        self.assertEqual(self.yes("remove")[0], 0)
        self.assertEqual((self.everything(), lookup.mode("history")), (before, "off"))

    def test_only_the_profiles_they_were_told_of(self):
        self.yes()
        self.go()
        made(self.places / "Profile 1", [("https://other-person.example/", "x", LAST, 9, 0)]), made(self.places / "Guest Profile", self.visits)
        self.assertEqual(history.found(), ["Chrome/Default", "Chrome/Profile 1"])
        self.night(2)
        self.assertNotIn("other-person", "".join(self.sent))

    def test_a_damaged_file_changes_nothing_and_says_nothing_of_itself(self):
        (self.places / "Default/History").write_bytes(b"SQLite format 3\0" + b"\7" * 5000)
        code, said, _ = self.yes()
        self.assertEqual((code, lookup.mode("history"), settings.load()["sources"]), (1, "", {}))
        self.assertIn("cannot be read now. Left as it is", said)
        made(self.places / "Default", self.visits)
        self.yes()
        (self.places / "Default/History").write_bytes(b"x")
        lookup._shown.clear()
        self.go()
        self.assertEqual((self.sent, len(self.queue_()), lookup.state("history")["why"]), ([], 3, history.DOWN))
        self.assertNotIn(str(self.places), "".join(self.told) + self.kept())

    def test_show_prints_what_would_be_sent_and_the_screen_offers_it_switched_off(self):
        said = self.run_("sources", "history", "show")[1]
        self.assertIn("kestrel-boats.example: 6 visits", said)
        self.assertEqual(self.run_("sources", "history", "show", keyboard=False)[0], 1)
        self.assertEqual(json.loads(self.run_("sources", "documents", "--json", "state", keyboard=False)[1])["others"], {"history": "", "calendar": "", "mail": ""})
        with contextlib.redirect_stdout(io.StringIO()) as out, mock.patch.dict(os.environ):
            self.assertEqual(bench_history.main(False), 0)
        self.assertIn("5 of 5", out.getvalue())


def ics(*events, zone="Europe/Zurich"):
    return ("BEGIN:VCALENDAR\r\nX-WR-TIMEZONE:" + zone + "\r\n" + "".join("BEGIN:VEVENT\r\n" + "\r\n".join(e) + "\r\nEND:VEVENT\r\n" for e in events) + "END:VCALENDAR\r\n").encode()


D = f"{TODAY:%Y%m}"
SAID = f"{TODAY:%B %Y}"
CHOIR = ("SUMMARY:Choir with the harbour sin", " gers", f"DTSTART;TZID=Europe/Zurich:{D}05T190000", f"DTEND;TZID=Europe/Zurich:{D}05T210000", "LOCATION:Old Mill\\, Velden",
         "ATTENDEE;CN=\"Robin Vale\";PARTSTAT=ACCEPTED:mailto:robin@example.org", "ATTENDEE;CN=lee@example.org:mailto:lee@example.org",
         "DESCRIPTION:Join https://meet.example/j/99?pwd=abc passcode 482913", "BEGIN:VALARM", "SUMMARY:Alarm text", "END:VALARM")
EVENTS = [CHOIR,
          ("SUMMARY:Trip to Lisbon", f"DTSTART;VALUE=DATE:{D}10", f"DTEND;VALUE=DATE:{D}13"),
          ("SUMMARY:Call the yard", f"DTSTART;TZID=America/New_York:{D}11T090000", "LOCATION:https://meet.example/j/123?pwd=Zx81secret"),
          ("SUMMARY:Rowing", "DTSTART:20250107T180000Z", "RRULE:FREQ=WEEKLY;INTERVAL=2;BYDAY=TU,TH;UNTIL=20991231T000000Z"),
          ("SUMMARY:Old course", "DTSTART:20200107T180000Z", "RRULE:FREQ=WEEKLY;UNTIL=20200301"),
          ("SUMMARY:Cancelled dinner", f"DTSTART:{D}12T180000Z", "STATUS:CANCELLED"), ("SUMMARY:Surprise party", f"DTSTART:{D}12T180000Z", "CLASS:PRIVATE"),
          ("SUMMARY:Dr. Halden", f"DTSTART:{D}12T080000Z"), ("SUMMARY:Coffee", f"DTSTART:{D}12T090000Z", "LOCATION:City Hospital"), ("SUMMARY:Tax papers", f"DTSTART:{D}12T090000Z"),
          ("SUMMARY:Years ago", "DTSTART:20190112T090000Z"), ("SUMMARY:No such day", "DTSTART:20261399T090000Z")]


class Calendar(Source):
    NAME = "calendar"

    def setUp(self):
        super().setUp()
        self.raw, self.asked = ics(*EVENTS), []
        for name, new in (("fetch", self.fetch), ("connected", lambda: False)):
            p = mock.patch.object(appointments, name, new)
            p.start(), self.addCleanup(p.stop)
        self.answers = [{"fact": f"Sings with Robin Vale at the Old Mill on 5 {SAID}", "quote": f"5 {SAID}, 19:00 to 21:00: Choir with the harbour singers, at Old Mill, Velden, with Robin Vale", "page": 1, "on": ""}]

    def fetch(self, address):
        self.asked.append(address)
        if isinstance(self.raw, Exception):
            raise self.raw
        return self.raw

    def connect(self, typed=ADDRESS, **more):
        return self.run_("sources", "calendar", "connect", typed=typed, **more)

    def test_what_leaves_and_what_does_not(self):
        text = "\n".join("\n".join(lines) for lines in appointments._pages(ics(*EVENTS).decode()).values())
        for line in (f"5 {SAID}, 19:00 to 21:00: Choir with the harbour singers, at Old Mill, Velden, with Robin Vale", f"10 {SAID} to 12 {SAID}: Trip to Lisbon",
                     f"11 {SAID}, 09:00 (America/New_York time): Call the yard, at [link]", "every 2 weeks on Tuesday, Thursday, until 31 December 2099, from "):
            self.assertIn(line, text)
        self.assertEqual(len(text.splitlines()), 4)
        for never in ("@", "482913", "pwd", "http", "meet.example", "Alarm", "Cancelled", "Surprise", "Halden", "Hospital", "Tax", "Years ago", "Old course", "No such"):
            self.assertNotIn(never, text, never)

    def test_connecting_reads_nothing_and_a_no_keeps_nothing(self):
        self.assertEqual(self.connect(keyboard=False)[0], 1)
        self.assertEqual(self.asked, [])
        self.assertEqual((self.connect(says=False)[0], self.connect(says=None)[0], locked.get("calendar")), (1, 1, ""))
        code, said, shown = self.connect("webcal" + ADDRESS[5:])
        self.assertEqual((code, locked.get("calendar"), lookup.mode("calendar")), (0, ADDRESS, "off"))
        self.assertIn("cal.example", shown)
        self.assertNotIn("7f3ab2c9", said + shown)
        self.go(), self.night(1)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.connect("http://cal.example/x.ics")[0], 1)
        self.raw = b"<html>no"
        code, said, _ = self.connect(ADDRESS + "x")
        self.assertEqual((code, locked.get("calendar")), (1, ADDRESS))
        self.assertNotIn("7f3ab2c9", said)

    def test_it_is_read_every_night_only_where_it_changed_and_taken_back(self):
        before = self.everything()
        self.assertIn("First give it", self.yes()[1])
        self.connect()
        code, _, shown = self.yes()
        self.assertEqual(code, 0)
        for told in ("every night?", "the calendar at cal.example", "Claude (Anthropic)", "can miss one", "never read"):
            self.assertIn(told, shown)
        self.go()
        self.assertEqual(len(self.sent), 2)         # (this month, and what repeats)
        self.assertIn("Old Mill", self.body("from-your-calendar"))
        self.night(2)
        self.assertEqual(len(self.sent), 2)
        self.raw = ics(*EVENTS, ("SUMMARY:Regatta", f"DTSTART;VALUE=DATE:{D}20"))
        self.night(3)
        self.assertEqual(len(self.sent), 3)
        self.assertEqual(self.body("from-your-calendar").count("Sings with Robin"), 1)
        everything = self.kept() + "".join(self.told) + "".join(self.sent) + self.run_("sources", "calendar", "--json", "state")[1] + self.run_("sources")[1]
        for never in ("7f3ab2c9", "cal.example"):
            self.assertNotIn(never, everything)
        code, said, _ = self.yes("remove")
        self.assertEqual((code, self.everything(), locked.get("calendar"), lookup.mode("calendar")), (0, before, "", "off"))

    def test_through_their_claude_no_address_is_needed(self):
        day, asked = f"{D[:4]}-{D[4:6]}-", []
        events = [{"summary": "Choir at the Old Mill", "start": {"dateTime": f"{day}05T12:00:00Z"}, "end": {"dateTime": f"{day}05T13:00:00Z"}, "status": "confirmed", "description": "door code 482913",
                   "attendees": [{"displayName": "Robin Vale", "email": "r@example.org"}, {"displayName": "Themself", "self": True}], "htmlLink": "https://cal.example/x"},
                  {"summary": "Trip to Lisbon", "start": {"date": f"{day}10"}, "end": {"date": f"{day}13"}}, {"summary": "Surprise", "visibility": "private", "start": {"date": f"{day}11"}},
                  {"summary": "Dentist", "start": {"date": f"{day}12"}}, {"summary": "Gone", "status": "cancelled", "start": {"date": f"{day}12"}}]
        full = [True]

        def answer(tool, args):
            asked.append((tool, args))
            if full and full.pop():
                return {"events": [], "nextPageToken": "more"}
            return {"events": events if len(asked) < 3 else []}
        with mock.patch.object(appointments, "connected", lambda: True), mock.patch.object(worker, "connector", answer):
            state = json.loads(self.run_("sources", "calendar", "--json", "state")[1])
            self.assertEqual((state["ready"], state["connect"], asked), (True, "", []))      # (to look at it fetches nothing)
            self.assertEqual((self.yes(says=False)[0], asked), (1, []))
            code, _, shown = self.yes()
            self.assertEqual((code, lookup.mode("calendar")), (0, "nightly"))
            self.assertIn("through the connection your Claude has", shown), self.assertIn("fetches the appointments whole", shown)
            self.assertEqual({t for t, _ in asked}, {appointments.EVENTS})
            self.assertEqual([a["startTime"] == b["endTime"] for a, b in [(asked[2][1], asked[1][1])]], [True])        # (too much for one answer: in halves)
            self.go()
            text = "".join(self.sent)
            for line in (f"5 {SAID}, ", "Choir at the Old Mill, with Robin Vale", f"10 {SAID} to 12 {SAID}: Trip to Lisbon"):
                self.assertIn(line, text)
            for never in ("482913", "Surprise", "Dentist", "Gone", "Themself", "example"):
                self.assertNotIn(never, text)
            self.assertNotIn("address", self.yes("off")[2])
        with mock.patch.object(appointments, "connected", lambda: True), mock.patch.object(worker, "connector", mock.Mock(side_effect=worker.Unavailable("no"))):
            code, said, _ = self.yes()
            self.assertEqual((code, lookup.mode("calendar")), (1, "off"))
            self.assertIn("Is Google Calendar connected", said)

    def test_an_account_switched_off_for_the_assistant_is_off_here_too(self):
        owner, server = settings.folder() / "owner", appointments.EVENTS.split("__")[1]
        self.assertFalse(settings.switched_off(server))         # (without an assistant nothing is)
        write.put(owner, "4711")                                # (as it was written before)
        self.assertFalse(settings.switched_off(server))
        write.put(owner, json.dumps({"pid": 1, "off": [server]}))
        self.assertTrue(settings.switched_off(server)), self.assertFalse(settings.switched_off("claude_ai_Gmail"))
        with mock.patch.object(appointments, "connected", lambda: True), mock.patch.object(worker.subprocess, "Popen", mock.Mock(side_effect=AssertionError("it was started"))):
            with self.assertRaises(worker.Unavailable):
                worker.connector(appointments.EVENTS, {})
            code, said, shown = self.yes()
            self.assertEqual((code, shown, lookup.mode("calendar")), (1, "", ""))
            self.assertIn("switched off", said)
            lookup._set(sources={"calendar": "nightly"})
            lookup.nightly(1, self.told.append)
            self.assertEqual((self.told, lookup.state("calendar")["off"], bool(lookup.barred("calendar"))), ([], True, True))
        write.put(owner, "{")                                   # (it cannot be read: off until it can)
        self.assertTrue(settings.switched_off(server))
        write.put(owner, json.dumps({"pid": 1, "off": []}))
        self.assertEqual(lookup.switched_off("calendar"), "")

    def test_only_the_one_answer_to_the_one_question_is_taken(self):
        ask = {"calendarId": "primary"}
        use = lambda name, words, n: json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": n, "name": name, "input": words}]}})
        got = lambda n, text, **more: json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": n, "content": [{"type": "text", "text": text}], **more}]}})
        self.assertEqual(worker._answer(["no json", use("other", ask, "1"), got("1", '{"a": 1}'), use("list", {"calendarId": "x"}, "2"), got("2", '{"a": 2}'), use("list", ask, "3"), got("3", '{"a": 3}')], "list", ask), {"a": 3})
        for lines, wrong in (([use("list", ask, "1"), got("1", "cut off {")], worker.Unclear), ([use("list", ask, "1"), got("1", "{}", is_error=True)], worker.Unclear), ([use("other", ask, "1"), got("1", "{}")], worker.Unavailable)):
            with self.assertRaises(wrong):
                worker._answer(lines, "list", ask)

    def test_run_now_looks_at_what_is_on_every_night_and_leaves_the_night_its_turn(self):
        self.connect(), self.yes(), self.go()
        night, sent = lookup._load("calendar")["night"], len(self.sent)
        self.raw = ics(*EVENTS, ("SUMMARY:Regatta", f"DTSTART;VALUE=DATE:{D}20"))
        lookup.nightly(0, self.told.append, True), self.go()
        self.assertEqual((len(self.sent), lookup._load("calendar")["night"]), (sent + 1, night))
        with mock.patch.object(conversations.health, "running", lambda: True), mock.patch.object(conversations, "_night", lambda: {"done": 0}):
            code, said, shown = self.yes("now")
        self.assertEqual((code, shown, conversations.asked()), (0, "", True))
        self.assertIn("It reads what is new now", said)

    def test_who_invites_can_be_what_is_private(self):
        text = str(appointments._pages(ics(("SUMMARY:Appointment", f"DTSTART:{D}12T080000Z", "ORGANIZER;CN=\"City Cancer Clinic\":mailto:a@example.org"),
                                           ("SUMMARY:Lunch", f"DTSTART:{D}13T110000Z", "ORGANIZER;CN=\"Robin Vale\":mailto:r@example.org")).decode()))
        self.assertIn("Lunch", text), self.assertNotIn("Appointment", text)

    def test_what_repeats_is_one_thing_whatever_the_year(self):
        self.assertIn((0, 0), appointments._pages(self.raw.decode()))

    def test_once_is_not_made_every_night_by_a_program(self):
        self.connect(), self.yes("once"), self.go()
        sent = len(self.sent)
        lookup._set(sources={"calendar": "nightly"})
        self.raw = ics(*EVENTS, ("SUMMARY:New plan", f"DTSTART;VALUE=DATE:{D}21"))
        self.night(3)
        self.assertEqual(len(self.sent), sent)

    def test_another_address_and_another_reader_need_another_yes(self):
        self.connect(), self.yes()
        with mock.patch.object(lookup, "reader", lambda: ("Another (Firm)", True)):
            self.go()
        self.assertEqual(self.sent, [])
        locked.put("calendar", ADDRESS + "2")        # (put there by some other way)
        self.asked.clear(), lookup._shown.clear()
        self.go(), self.night(5)
        self.assertEqual((self.sent, self.asked), ([], []))
        self.connect(ADDRESS + "3")
        self.assertEqual((lookup.mode("calendar"), lookup._load("calendar")["named"], lookup._load("calendar")["queue"]), ("off", [], {}))

    def test_when_it_cannot_be_fetched(self):
        self.connect()
        self.raw = OSError(f"no way to {ADDRESS}")
        code, said, _ = self.yes()
        self.assertEqual((code, lookup.mode("calendar")), (1, "off"))
        self.raw = ics(*EVENTS)
        self.yes()
        self.raw = ValueError(f"bad {ADDRESS}")
        lookup._shown.clear()
        self.go()
        self.night(4)
        self.assertEqual((self.sent, lookup.state("calendar")["why"]), ([], appointments.DOWN))
        self.assertNotIn("7f3ab2c9", said + "".join(self.told) + self.kept())
        self.raw = ics(*EVENTS)
        with lookup._notes("calendar") as at:
            at["after"] = 0
            for q in at["queue"].values():
                q["after"] = 0
        self.go()
        self.assertEqual(len(self.sent), 2)

    def test_off_deletes_the_address_also_when_nothing_was_read(self):
        for turn in ("off", "remove"):
            self.connect()
            code, said, shown = self.yes(turn)
            self.assertEqual((code, locked.get("calendar"), lookup.mode("calendar")), (0, "", "off"))
            self.assertIn("address kept here is deleted", shown)

    def test_nothing_that_looks_private_can_be_released(self):
        self.assertEqual(self.run_("sources", "calendar", "release", "abc")[0], 1)
        self.assertEqual(self.run_("sources", "documents", "connect", typed=ADDRESS)[0], 1)


FREE = "@" + "gmail.com"        # (made-up people at a firm that gives addresses to everybody)
ME = "me.myself" + FREE


class Mail(Source):
    NAME = "mail"

    def setUp(self):
        super().setUp()
        self.asked, self.pages = [], [self.letters()]
        for of, name, new in ((appointments, "connected", lambda: True), (worker, "connector", self.answer)):
            p = mock.patch.object(of, name, new)
            p.start(), self.addCleanup(p.stop)
        self.answers = [{"fact": f"Wrote with Robin Vale about the choir on 5 {SAID}", "quote": f'5 {SAID}: "Choir at the Old Mill", with Robin Vale', "page": 1, "on": ""}]

    def answer(self, tool, args):
        self.asked.append((tool, args))
        if isinstance(self.pages, Exception):
            raise self.pages
        n = int(args.get("pageToken") or 0)
        return {"threads": self.pages[n], **({"nextPageToken": str(n + 1)} if n + 1 < len(self.pages) else {})}

    def letter(self, subject, to, name="", day="05", n=1, month=f"{D[:4]}-{D[4:6]}", **more):
        return {"messageCount": n, "viewUrl": "https://mail.example/x", "messages": [{"subject": subject, "sender": ME, "toRecipients": [to], "date": f"{month}-{day}T12:00:00Z", "labelIds": ["SENT"], "snippet": "door code 482913",
                                                                                   "addressDisplayNames": [{"emailAddress": to, "displayName": name or to}, {"emailAddress": ME, "displayName": "Themself"}], **more}]}

    def letters(self):
        return [self.letter("Re: AW: Choir at the Old Mill", "r.vale" + FREE, "Robin Vale", n=3), self.letter("Berth 14", "office@harbour-velden.example.org", day="06"),
                self.letter("Berth 15", "kim.marsh" + FREE, day="07"), self.letter("My blood test", "a@b.example.org", "Alex"), self.letter("Hello", "desk@velden-clinic.example.org"), self.letter("Hello", "x@y.example.org", "Velden Bank"),
                self.letter("Accepted: Regatta", "o@p.example.org", "Olga"), self.letter("Note for later", ME), self.letter("", "q@r.example.org", "Quinn"), self.letter("Broken", "s@t.example.org", "Sam", date="no day"),
                self.letter("Old boat", "u@v.example.org", "Uma", month="2025-02", labelIds=["INBOX"], sender="u@v.example.org", toRecipients=[ME])]

    def test_only_subject_day_and_names_leave(self):
        text = "\n".join(mail.read(i)[1][1] for i in mail.there([mail.GMAIL]).values())
        for line in (f'5 {SAID}: "Choir at the Old Mill", with Robin Vale, 3 mails', f'6 {SAID}: "Berth 14", with somebody at harbour-velden.example.org', f'7 {SAID}: "Berth 15"\n', '5 February 2025: "Old boat", with Uma'):
            self.assertIn(line, text + "\n")
        for never in ("@", "482913", "mail.example", "gmail", "kim", "blood", "clinic", "Bank", "Regatta", "Note for later", "Quinn", "Broken", "Themself", "myself"):
            self.assertNotIn(never, text, never)
        (tool, args), = self.asked
        self.assertEqual(tool, mail.THREADS)
        self.assertRegex(args["query"], r"^in:sent after:\d{4}/\d\d/01$")

    def test_all_pages_are_fetched_and_a_month_that_is_not_whole_is_left(self):
        self.pages = [[self.letter("Berth 1", "a@x.example.org", month="2026-06")], [self.letter("Berth 2", "a@x.example.org", month="2026-05")], [self.letter("Berth 3", "a@x.example.org", month="2026-04")]]
        self.assertEqual(sorted(i.name for i in mail.there([mail.GMAIL]).values()), ["Mail, April 2026", "Mail, June 2026", "Mail, May 2026"])
        with mock.patch.object(mail, "MOST", 2):
            self.assertEqual([i.name for i in mail.there([mail.GMAIL]).values()], ["Mail, June 2026"])

    def test_it_is_read_on_a_yes_then_only_where_it_changed_and_taken_back(self):
        before = self.everything()
        state = json.loads(self.run_("sources", "mail", "--json", "state")[1])
        self.assertEqual((state["ready"], state["connect"], state["others"]["mail"], self.asked), (True, "", "", []))       # (to look at it fetches nothing)
        self.assertEqual((self.yes(says=False)[0], self.asked, lookup.mode("mail")), (1, [], ""))
        code, _, shown = self.yes()
        self.assertEqual((code, lookup.mode("mail")), (0, "nightly"))
        for told in ("every night?", "through the connection your Claude has", "first words", "Never what a mail says", "nothing is sent", "Claude (Anthropic)", "can miss one"):
            self.assertIn(told, shown)
        self.go()
        sent = len(self.sent)
        self.assertEqual(sent, 2)           # (this month, and the old one)
        self.assertIn("Robin Vale", self.body("from-your-mail"))
        self.night(2)
        self.assertEqual(len(self.sent), sent)
        self.pages = [[*self.letters(), self.letter("Regatta", "o@p.example.org", "Olga", day="08")]]
        self.night(3)
        self.assertEqual(len(self.sent), sent + 1)
        self.assertNotIn("482913", self.kept() + "".join(self.sent))
        self.assertEqual((self.yes("remove")[0], self.everything(), lookup.mode("mail")), (0, before, "off"))

    def test_the_screen_can_tell_whether_it_reads_and_when_it_last_did(self):
        going = lambda: json.loads(self.run_("sources", "documents", "--json", "state")[1])["going"]
        self.assertEqual((going()["queue"], going()["talks"], going()["stuck"], going()["last"]), ({}, False, False, 0))
        self.yes()
        self.assertEqual((going()["queue"], going()["last"]), ({"mail": [0, 2]}, 0))
        with mock.patch.object(lookup, "_one", lambda *a: lookup._later("mail", list(lookup._load("mail")["queue"]), "away", 900)):
            lookup.step(self.told.append)
        self.assertTrue(going()["stuck"])
        with lookup._notes("mail") as at:
            for q in at["queue"].values():
                q["after"] = 0
        self.go()
        self.assertEqual((going()["queue"], going()["stuck"]), ({}, False))
        self.assertLess(abs(time.time() - going()["last"]), 60)
        with mock.patch.object(conversations, "asked", lambda: True):
            self.assertTrue(going()["talks"])

    def test_without_the_connection_it_says_what_is_missing(self):
        self.pages = worker.Unavailable("no")
        code, said, _ = self.yes()
        self.assertEqual((code, lookup.mode("mail")), (1, ""))
        self.assertIn("Is Gmail connected", said)
        with mock.patch.object(appointments, "connected", lambda: False):
            self.assertIn("This needs Claude", self.yes()[1])


class Kept(unittest.TestCase):
    def test_the_sources_are_the_ones_the_pages_know(self):
        self.assertEqual(list(lookup.SOURCES), list(store.SOURCES))
        self.assertEqual(list(lookup.SOURCES.items()), [("documents", documents), ("history", history), ("calendar", appointments), ("mail", mail)])
        self.assertTrue(all((s.NAME, s.MINE) == (n, store.SOURCES[n][1]) for n, s in lookup.SOURCES.items()))

    @unittest.skipUnless(os.name == "nt", "Windows locks it")
    def test_what_is_locked_opens_again_and_does_not_stand_there(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, {"BRAIN_SETTINGS": t}):
            self.assertEqual(locked.get("calendar"), "")
            locked.put("calendar", ADDRESS)
            raw = (settings.folder() / "locked/calendar").read_bytes()
            self.assertEqual((locked.get("calendar"), b"7f3ab2c9" in raw, "locked" in settings.LEFT), (ADDRESS, False, True))
            (settings.folder() / "locked/calendar").write_bytes(b"x" + raw)
            self.assertRaises(OSError, locked.get, "calendar")
            locked.drop("calendar"), locked.drop("calendar")
            self.assertEqual(locked.get("calendar"), "")

    def test_only_https_is_fetched_and_no_other_way_is_followed(self):
        for address in ("http://cal.example/a", "file:///D:/made-up/a.ics", "ftp://cal.example/a"):
            self.assertRaises(OSError, appointments.fetch, address)
        for to in ("http://cal.example/a", "file:///D:/made-up/a.ics"):
            self.assertRaises(OSError, appointments._Safe().redirect_request, None, None, 302, "", {}, to)


if __name__ == "__main__":
    unittest.main()
