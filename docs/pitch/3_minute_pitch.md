# 3-minute pitch (judges)

Rules for both pitches (from the scope document): never claim the idea is unique, say the data is synthetic,
never state an accuracy number we have not measured.

---
Timings add up to 3:00. The live part follows `docs/DEMO_SCRIPT.md`.

**1. The problem (0:00 to 0:25)**
> "Customer feedback lives in support tickets, app reviews, surveys and chats. Teams cannot see the same issue showing up across all of them. And a large part never enters any system, because it is shared in informal conversations. So decisions are made without the evidence."

**2. What we built (0:25 to 0:50)**
> "A feedback platform that takes input from a CSV export and from a quick form where employees log what they hear informally. It cleans everything into one format, classifies it, groups it into themes, and shows a dashboard where every theme links to the original records.
> Our added capability is the informal capture. It is consent-based, so employees choose what to share and we never read private chats. Each record carries a trust level, so informal feedback is never mixed in as verified. When several different employees report the same issue, the theme is flagged as a stronger signal."

**3. Live demo (0:50 to 2:20)**
Follow the five steps in `docs/DEMO_SCRIPT.md`: messy CSV and its report, informal note analysed in seconds, filters, click a theme to see the evidence, re-upload changes nothing.

**4. How it works and how honest it is (2:20 to 2:50)**
> "It is one app with clear modules: ingestion, database, analysis, API and dashboard. Every source produces the same record format, so a new connector can be added without touching the core.
> The analysis is rules plus a small sentiment model, on purpose: it is fast, runs offline, and we can explain every label. We tested it on 171 hand-labelled rows it has never seen. It picks the right theme about 54% of the time, and when it does commit to a theme it is right 86% of the time. When it is unsure it says uncertain instead of guessing, which is why the overall numbers are lower (category about 42%, sentiment about 47%) than when it commits (83% and 57%). Making it answer more often without losing that care is our next step. On Hinglish and Marathi we make no accuracy claim. Suggested actions are advisory and always cite their source records."

**5. Close (2:50 to 3:00)**
> "We are presenting a focused prototype with one added capability we are validating, not a finished product. All data is synthetic. We would like to test it on real, anonymised feedback with your mentor."

Questions after the pitch: see `judge_qa.md`.

Numbers above come from `python intelligence/evaluate.py` on 10 December 2026. Re-run it on the day and update them if B changes the analyzer.
