# Labelling guide

Used for `sample_data/labelled.csv` (the answer key for the accuracy report in `intelligence/evaluate.py`).
Anyone who adds or checks a label follows these rules, so the accuracy number means something.

**A human must read all 100 rows of `labelled.csv` before anyone trusts an accuracy number** (about 15 minutes).
Fix any label you disagree with. Better still: have a second teammate label 20 rows without looking, then compare.

## Category (what kind of message is it?)

| Value | Use when | Example |
|---|---|---|
| `bug` | Something in the app or service is broken or behaving wrongly | "App crashes when I open the cart" |
| `complaint` | The person is unhappy with the service or experience, nothing "broken" in the software | "Order came 45 minutes late" |
| `feature_request` | Asks for something new that does not exist ("please add...") | "Please add dark mode" |
| `suggestion` | Proposes an improvement to something that exists | "Show a realistic delivery time at rush hour" |
| `praise` | Compliment or thanks | "Refund came the same day, thanks" |
| `question` | Asks something (even if annoyed) | "Why was I charged twice?" |
| `uncertain` | Too short or vague to tell | "Okay I guess." |

Tie-breaks: a question that reports a problem is `question`. "Please fix X" is `bug` if X is broken software, otherwise `complaint`.

## Sentiment (how does the writer feel?). Separate from category.

- `negative`: unhappy, frustrated, reports a problem.
- `positive`: happy, thankful.
- `neutral`: factual, or a polite request or question with no feeling. Most `feature_request`, `suggestion` and plain `question` rows are neutral.
- `uncertain`: **mixed** feelings ("food was hot but the portion was tiny") or too vague to say. Sarcasm is NOT uncertain: label the real feeling (negative).

## Theme (which recurring issue is it about?)

- Use the taxonomy `id` from `sample_data/taxonomy.json`. One theme per row: the **main problem the writer is reporting**.
- If two themes appear, pick the one the complaint is about, not the one that is praised.
- `uncertain` when no taxonomy theme fits (generic praise, "add dark mode", "do you deliver to X?").
- Praise about a theme keeps that theme ("Delivery was super fast" is `late_delivery`, `praise`, `positive`).

## Language

Label by meaning, not by language. Hinglish (Hindi in English letters), Marathi in English letters and Marathi in Devanagari
all get the same labels as English. If you cannot understand a row, do not guess: ask a teammate or drop the row.

## Keeping the test honest

1. `labelled.csv` is the **answer key**. Nobody tunes keywords or rules on it. Tune on other text (for example the rows of `demo_feedback.csv` that are not in `labelled.csv`).
2. No text may appear in both files. **Today this rule is broken:** all 100 `labelled.csv` texts are also in `demo_feedback.csv`. `tests/test_sample_data.py` has an expected-failure test for it. See `docs/OPEN_QUESTIONS_FOR_LEAD.md`.
3. Report accuracy per class and per language (the `language` column), and show the weak spots in the pitch. Never one big number.
4. Hinglish, Marathi and sarcasm are known weak spots. "uncertain" is a good answer there; a confident wrong answer is not.
