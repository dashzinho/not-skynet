---
name: arrival-briefing
description: Use when they say good morning, I'm back, I'm here, I'm at my desk, start my day, or ask for their briefing.
---

Spoken first, details on the display. No filler. Run the steps in parallel where you can, and skip any step whose
connector or tool is not available (say so in one short sentence at most).

## How to run it: in a helper, not in this conversation
(1 Dec 2026: the mail, calendar and news a briefing reads stayed in the conversation, and every later step that evening read them all again, several million tokens.)
1. Say one short line at once ("Putting your briefing together.").
2. Start ONE background helper (the Agent tool, run in the background) with this brief: "Read {BRAIN}/skills/arrival-briefing/SKILL.md and do everything it says from its first gathering section through its Display section yourself (you are the helper: do not start another, and skip 'How to run it'). Write the pages as it says, the overview last. Also write {STATE}/marks/briefing-notes.md: the facts behind each topic in at most 60 short lines, no mail bodies, for follow-up questions. Report back in at most 150 words: the overview's data-say, each topic's data-say in order, anything that needs their decision, and what you could not reach. Report progress in one line after each step." Put your PLACES list at the top of the brief, word for word (the helper does not have it), and any facts from your own records that came with the request.
3. End your turn so they can keep talking. When the helper reports, the overview appears as you start speaking: give the Spoken reply from its report, then the Self-review part below, which you do yourself.
4. A follow-up about the briefing: answer from the page (the [Context] line says what is on it) and from {STATE}/marks/briefing-notes.md. Fetch again only what neither holds.
If no helper can be started, do it here as before.

## Gather
- **Calendar:** today's events; the next timed one (`PY {PRODUCT}/app/features/presence/agenda.py refresh`).
- **Email:** the last day's received mail (three days on Mondays). Skip bulk mail. Pick out what needs them: a real
  person waiting for an answer, a deadline, a bill, a security alert. Read only, never reply, archive or delete.
- **Weather:** if they have a weather ability (see ABILITIES), its tool for their home city; otherwise skip it.
- **Reminders and deadlines** due today.
- **Anything they asked to hear about every morning:** see their routines in WHAT YOU KNOW, and their notes.

## Evening edition (started after five in the afternoon, or the request carries facts from your records)
They are coming home, not starting work: the day is behind them. The helper gets the facts that came with the request
(AWAY, FOUND, WAITING, DUE, COMING, EVENING, STATE) and builds the same overview in a different order:
- First topic, **Since you left**: what your routines found, what you handled, what is waiting for them (mail that
  needs an answer with the reply you drafted, a question of yours, paperwork due). Its data-say is the homecoming
  itself: what needs them, then what is handled.
- Then **Tonight and tomorrow**: what still has a time today, the first thing tomorrow, and one suggestion for the
  evening that moves the goal under EVENING (a piece of thirty to forty-five minutes), the rest theirs.
- Everything else shrinks to a tile, opened only if they ask. If STATE says to be short: two topics, two sentences.

## Display: an overview, then he chooses
The briefing is an overview he explores, not slides that run by (22 Nov 2026). One page, `{DISPLAY}/briefing.html`, written last: `<h1 data-view="small">` with a short title ("Sunday briefing"), then:
- `<section data-overview data-say="...">`: the whole day at a glance, one tile per topic with its key number (the next event, the mail that needs them, the weather, anything due), each tile marked `data-open="<topic>"`. Its data-say is the headline: a warm greeting and the overall picture in two or three sentences.
- One `<section data-detail="<topic>" data-title="<Topic>" data-say="...">` per topic worth it (two to five: today, mail, weather, reminders, or whatever the skill covers), holding the depth: the timeline, the mail that needs them, the tile. Its data-say is what you say when it opens, two or three sentences. Skip a topic with nothing worth saying. Mention on each tile and topic exactly the figures you say.
- A topic with parts (money as investments, budget and savings; mail as mail and parcels) holds one `<section data-sub="<part>" data-title="<Part>" data-say="one or two sentences">` per part inside its detail section: the topic shows a tile per part with its short summary, and each part opens on its own.
For a long report as well, write it first as its own page and put `<meta name="details" content="that-page.html">` in the overview, so "show me the details" opens it.

## Spoken reply
Your reply is the overview's data-say, then each topic's data-say in order, then one real offer when there is a natural next step ("Want a reminder for the parcel tomorrow?"). Only the headline is said at first, with a question asking where to start; each topic's sentences are said when it is opened. Say numbers the way the page shows them (rounded is fine: "about twelve thousand francs" for CHF 12,480). No lists, no paths.
## Self-review
Last, after everything they may have asked: run `{PY} {PRODUCT}/app/core/evolve/fixes.py waiting`. If it lists a fix, one short sentence: what goes wrong without the first one, that it is tested, and whether to keep it (the self-improve skill handles the answer). It is the only place that knows: never offer a fix from a note, a list of open problems or your memory, and say nothing of it when it lists none. If the review left a question for them (`{PY} {PRODUCT}/app/core/evolve/openitems.py due`, the ones marked needs_him), ask the first one, once.

## Make it theirs
This is a starting point. When they say what they want in their briefing (markets, sport, news on a topic, a
project's status), change this skill to match, and keep it short.
