# Open questions found while testing (Part D -> team lead)

Found on 10 December 2026 by running `pytest tests -v` and `python intelligence/evaluate.py` against `main` (commit `0e4f350`).
Each item says who owns the fix. Nothing here blocks the demo path; it all passes.

| # | Finding | Why it matters | Owner | Suggested fix |
|---|---|---|---|---|
| 1 | **All 100 texts in `labelled.csv` are also rows of `demo_feedback.csv`.** Also, both files are built from repeated sentence templates (about 84 different sentences in the 100 labelled rows, roughly half as many different sentences as rows in the demo file). | The 100% theme accuracy is "in-sample": the analyzer may have been tuned on the same text it is graded on. Saying "100% accurate" to a judge would not be honest. | D + lead | D writes about 50 fresh labelled rows (new sentences, not in the demo file); B points `evaluate.py` at them. Until then the pitch says "100%, but in-sample, treat as an upper bound" (already written that way). Test: `test_labelled_set_is_held_out_from_the_demo_data` (expected failure). |
| 2 | `analyze("Love how the checkout spinner gives me time to meditate.")` returns **positive, confidence 0.77**. It is sarcasm. | A confident wrong answer, in front of visitors. | B | Lower confidence or return `uncertain` for sentences with sarcasm cues, or just keep sarcasm out of live demos. Test: `test_sarcasm_is_not_called_positive_with_high_confidence` (expected failure, turns into XPASS when fixed). |
| 3 | CSV date `03/04/2026` is stored as **4 March**, but `13/04/2026` is stored as **13 April**. | Indian-style dates (day first) are silently read two different ways. Wrong dates move records on the trend chart. | A | `backend/pipeline/process.py`, `parse_created_at`: decide one rule (day first, or reject ambiguous dates as a failed row with a reason). ISO dates (`2026-04-03`) are always correct. |
| 4 | `GET /themes/{theme}/records` returns **50 records by default** (max 200). The theme `payment_failure` has 79 records. | If the dashboard calls it without `limit`, "every theme links to the original records" quietly shows only 50. | C | Pass `limit=200` or page through; show "showing 50 of 79". (Checked: the API pages correctly, `test_theme_records_paging_does_not_lose_or_repeat_records`.) I have not checked the dashboard code. |
| 5 | The repo root has two stray files: `bad.txt` (contains "hello") and `test_import.csv`. | Looks like leftovers. The brief wants `main` clean. | lead | Delete both in a separate small PR. Part D did not touch them. |
| 6 | `docs/PROJECT_BRIEF.md` still says `[COMPANY/DOMAIN]`. `taxonomy.json` says QuickBite (fictional food-delivery app). | Docs and data should name the same company. | lead | Replace with `QuickBite (fictional food-delivery app)`. |
| 7 | The brief lists 5 optional CSV columns, but the importer and the demo file also use `trust_level` and `reporter`; `POST /feedback/informal` accepts `reporter`; a repeated informal note returns **HTTP 409** `{"error": "Duplicate feedback", "details": []}`. | The behaviour is good, but the written contract does not say it. A new teammate or the future custom UI would not know. | lead | Add these to Contract 1 and 3 in `docs/PROJECT_BRIEF.md` (lead decides). Tests already check them: `test_csv_import.py`, `test_dedupe.py`. |

## Nice things that are confirmed by tests

- Demo reset loads **401** records from 413 CSV rows (12 duplicates, 0 failed).
- Messy upload after a reset: **11 rows, 7 saved, 1 duplicate, 3 failed** (empty text, `not-a-date`, `yesterday`). Re-upload: 0 saved, 8 duplicates, 3 failed.
- Informal notes are always `employee_reported`. "Keep me anonymous" overrides a typed name. Anonymous notes count as at most one reporter.
- Same person + same note + same day is a duplicate; different people are not.
- Every analyzed record is under the 200 ms limit (measured about 7 ms per record).
