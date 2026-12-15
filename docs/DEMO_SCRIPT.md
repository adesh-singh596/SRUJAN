# Demo script: the 3-minute path

This is the "definition of done" path from the scope document. It must run reliably in **under 3 minutes**.
Everything is offline except the optional Gemini chat (leave it off on stage). The data is synthetic (fictional company **QuickBite**, a food-delivery app): say so.

## Before the doors open (checklist)

- [ ] Wi-Fi OFF. Laptop charging. Notifications off. Browser zoom so the back row can read it (try 125%).
- [ ] API and dashboard started (see the root `README.md`, "Quick Start").
- [ ] `pytest tests -v` is green (the `xfail` lines are known issues, see `docs/OPEN_QUESTIONS_FOR_LEAD.md`). This wipes and reloads the data.
- [ ] In the dashboard sidebar, **Demo tools -> Reset demo data**. The dashboard shows **401 records** and the theme list is not empty.
- [ ] `sample_data/messy_import_test.csv` is on the Desktop so you can find it in two seconds.
- [ ] The notes from the table below are in a text file, ready to copy.
- [ ] Backup recording of the full path is on the Desktop and plays.
- [ ] A second person knows where Reset is and how to restart the API.

After every rehearsal press **Reset demo data** again. Rehearsal notes stay in the database otherwise.

## The five steps

| Time | Step | You do | You say | The screen shows |
|---|---|---|---|---|
| 0:00 | Frame | Point at the first screen | "Feedback from every source, including hallway conversations, in one place." | The one-line message and the Overview |
| 0:10 | 1. Messy CSV | **Upload CSV**: choose `messy_import_test.csv` | "A real export is messy. Watch what happens to bad rows." | Import report: **40 rows, 33 saved, 2 duplicates, 5 failed**. The failures are rows 17 and 38 (date not recognised: `not-a-date`, `yesterday`) and rows 29, 33 and 40 (text is empty), each with its reason |
| 0:50 | 2. Informal note | **Add feedback**: type the main note (below). Submit | "A colleague heard this in the corridor. Nobody would ever file a ticket for it." | The record appears in 2 to 3 seconds with category, sentiment, theme, and the label **employee_reported** |
| 1:20 | 3. Filters | **Records**: filter by trust level, then by theme, then by date | "Official and employee-reported stay separate. Informal feedback is never passed off as verified." | Table updates |
| 1:50 | 4. Evidence | **Themes and evidence**: open **app_performance** | "App crashes and freezes jump from 11 reports before 20 November to 37 from that day on, and 8 different colleagues reported it. Click any theme and you see the exact records behind it." | Trend chart with the spike, official and informal records side by side, strong-signal badge |
| 2:30 | 5. Re-upload | Upload the same CSV again | "Same file again: nothing changes. No double counting." | Report: **0 saved, 35 duplicates, 5 failed**. Totals unchanged |
| 2:50 | Close | | "Every insight links to real feedback. The data is synthetic, and we are validating the idea with a mentor." | |

Numbers on screen come from the real import. If they differ from the table, read what is on screen and tell the team (the tests compute these numbers from the files, so a difference means a file changed). Never quote a number you cannot see.

**If a judge asks about one customer:** open **C-1023** in the customer view (English, five problems in a month, ends with "I am uninstalling"). Every point in the insight cites the records behind it. C-1007 (Hinglish, payment → refund → support → fixed) and C-1015 (Marathi, Diwali delays) have real stories too; their themes are now read correctly (19 of 21 hero rows), but sentiment on Hinglish and Marathi is still mostly `uncertain`, so the offline summary says "0 negative". Use them when the AI is online.

Before you present, look at the **app_performance** trend chart once and confirm the spike date. The tests assume it starts on 20 November.

## Notes for visitors to type (all tested in `tests/test_demo_path.py`)

| Use | Text | Expected result |
|---|---|---|
| Main demo (English) | `Heard from three customers in Baner that the app keeps crashing since the update.` | theme app_performance, category bug, sentiment negative |
| Hinglish | `Refund abhi tak nahi aaya, 10 din ho gaye.` | refund_delay, sentiment may be **uncertain** |
| Hinglish | `Payment fail ho gaya UPI se, paise kat gaye.` | payment_failure |
| Marathi | `जेवण थंड आले` | food_quality, category and sentiment **uncertain** |

If something comes back `uncertain` on Hinglish or Marathi, that is the system being honest. Say: "We do not claim accuracy on Hinglish or Marathi, so unsure rows say so."
Do **not** use sarcasm as a live example: the analyzer is known to be fooled by some sarcastic lines (see open questions).

## If something goes wrong

| Problem | Do this | Say |
|---|---|---|
| Dashboard shows an error screen | Restart the API (command in the root `README.md`), then press Reset | "Let me restart the demo server." |
| Numbers look odd or the dashboard is empty | Press **Reset demo data** | nothing, it takes seconds |
| Visitor types something strange and the label is wrong | Keep calm and show the label | "That is a rules-based first pass. Suggested actions are advisory and a human reviews them." |
| Everything is broken | Play the backup recording | "Here is a recording of the same path." |
| A visitor asks about accuracy | Use the numbers in `docs/pitch/judge_qa.md` | read them as written, including the caveat |

## Recording the backup (do this on Day 7, after the last fix)

1. Reset the data, then record the screen with any screen recorder (Xbox Game Bar with Win+G, OBS).
2. Perform the five steps once, at normal speed, using the notes above. Keep it under 3 minutes.
3. Record a second take with voice-over. Keep both files and copy them to a USB stick and the phone.
4. Re-record if the UI changes after that.
