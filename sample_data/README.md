# sample_data/ (Part D notes)

All data is **synthetic**. Fictional company: **QuickBite**, a food-delivery app. Files are UTF-8 (Devanagari and emoji are fine).
These files were created by the team lead and are not changed by Part D. `tests/test_sample_data.py` checks them.

| File | What it is | Used by |
|---|---|---|
| `demo_feedback.csv` | 413 rows, 5 sources (`support_ticket` 160, `app_review` 107, `informal` 60, `survey` 56, `social_post` 30). Columns: `text, created_at, source, customer, product_area, source_record_id, trust_level, reporter`. 22 October to 2 December 2026. | `POST /demo/reset`, the dashboard |
| `taxonomy.json` | 10 themes (`payment_failure, late_delivery, app_performance, refund_delay, coupon_offers, food_quality, order_accuracy, delivery_partner, app_features, customer_support`) with keywords in English, Hinglish and Devanagari. | `intelligence/themes.py` (loaded when the app starts) |
| `labelled.csv` | 100 rows with the right answers: `text, true_category, true_sentiment, true_theme, language`. | `intelligence/evaluate.py` |
| `messy_import_test.csv` | 11 rows for the live "messy upload" demo step. | `docs/DEMO_SCRIPT.md`, `tests/test_demo_path.py` |

## What the numbers should be

| Action | Expected |
|---|---|
| Reset demo data | **401 loaded** (413 rows - 12 duplicates) |
| Upload `messy_import_test.csv` right after a reset | total 11, **saved 7, duplicates 1, failed 3** (row 8 empty text, row 9 `not-a-date`, row 10 `yesterday`) |
| Upload the same file again | saved 0, duplicates 8, failed 3 |

The tests do not hard-code these. They predict them from the files (`helpers.expected_load`), so if someone edits a CSV the tests stay correct and the new numbers must go into `docs/DEMO_SCRIPT.md`.

## The story in the demo data

- `app_performance` (crashes, freezes): about 10 reports before 20 November, about 50 after.
- `late_delivery`: busy early (about 59), calm later (about 12).
- `payment_failure`: the biggest theme (79 records) all the way through.
- 60 informal notes from 11 reporters (including `anonymous`). Themes with 3+ notes from 3+ reporters get the "strong signal" badge.

## Known weak spots

See `docs/OPEN_QUESTIONS_FOR_LEAD.md` item 1: `labelled.csv` is not independent of `demo_feedback.csv`.
