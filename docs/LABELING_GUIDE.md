# Labelling guide

Used for `sample_data/labelled_holdout.csv` (the honest answer key for `python intelligence/evaluate.py --holdout`) and `sample_data/demo_feedback_truth.csv`. `sample_data/labelled.csv` is the lead's file and is B's training set for the sentiment model.
Anyone who adds or checks a label follows these rules, so the accuracy number means something.

**A human must read all rows of `labelled_holdout.csv` before anyone trusts an accuracy number** (about 30 minutes per 170 rows).
Fix any label you disagree with, then set `reviewed` to `yes`. A row the writer has checked twice against this codebook, but no second person has read yet, says `self-checked`. Every row also says who wrote it (`written_by`), so accuracy can be reported per writer. Better still: have a second teammate label 50 rows without looking, then compare.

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

## Theme (which recurring issue is it about?): the codebook

One theme per row: the **main problem the writer is reporting**. Use the `id` from `sample_data/taxonomy.json`.
Praise about a theme keeps that theme ("Delivery was super fast" is `late_delivery`, `praise`, `positive`).

| Theme | Definition | Use when | Do NOT use when (use this instead) | Example |
|---|---|---|---|---|
| `payment_failure` | Paying did not work | Payment failed, money taken but no order, UPI/card/wallet error, charged twice | Money taken and the complaint is that it has **not come back** (`refund_delay`); a discount was missing (`coupon_offers`) | "Paise kat gaye par order place nahi hua" |
| `late_delivery` | The order arrived late or the timing was wrong | Late, delayed, wrong ETA, tracking stuck, order "on the way" for too long | Late **and** cold: still `late_delivery` (the delay caused the cold food). Food was bad on an on-time order (`food_quality`). Rider rude (`delivery_partner`) | "Delivery got delayed by almost an hour" |
| `app_performance` | The app itself is slow or broken | Crash, freeze, hang, slow screens, blank screen, login loop | Asking for a new option (`app_features`); payment step fails with a payment error (`payment_failure`) | "App crashes as soon as I open it" |
| `refund_delay` | Money that should come back has not | Refund pending, late, credited to the wrong place, refund status unclear | The payment itself failed today (`payment_failure`); the complaint is only that support did not answer (`customer_support`) | "Refund abhi tak nahi aaya" |
| `coupon_offers` | Discounts did not work as promised | Coupon invalid, offer not applied, cashback missing, festival discount wrong | A price is simply high with no offer involved (`uncertain`) | "Coupon code laga raha hu par invalid bol raha hai" |
| `food_quality` | The food itself was bad | Cold, stale, bad taste, small portion, leaked packaging, hygiene | Cold **because** it came late (`late_delivery`); wrong dish (`order_accuracy`) | "Khana bilkul thanda tha aur taste bhi ajeeb tha" (on-time order) |
| `order_accuracy` | Wrong or incomplete order | Wrong item, item missing, extra or missing add-ons, someone else's order | The item was right but tasted bad (`food_quality`) | "Galat item aa gaya order mein" |
| `delivery_partner` | The rider's behaviour or handling | Rude, asked for extra money, did not come to the door, careless handling, praise for a rider | The only problem is lateness (`late_delivery`) | "Rider ne bina bataye order kisi aur ko de diya" |
| `app_features` | Asking for or judging an app option | Any request for a new feature or option, even about payments, refunds, riders or support; missing filter, design, settings, language option | Something existing is broken or slow (`app_performance`) | "Please add a dark mode to the app" |
| `customer_support` | Help from QuickBite did not help | No reply, ticket closed unsolved, long wait, rude or unhelpful agent, praise for an agent | The writer only reports the original problem and never mentions contacting support (use that problem's theme) | "Ticket raise kiya tha, ab tak koi jawab nahi" |
| `uncertain` | No theme above fits | General praise, greetings, city or availability questions, account questions, a churn threat with no reason given | Any row where one of the themes above clearly fits | "Is QuickBite available in Nashik?" |

**A request for a new feature is always `app_features`**, whatever area it is about ("add Google Pay", "show refund status in the app", "let me rate the rider", "add live chat"). The area themes are for problems and praise in that area. Decided while reviewing the holdout, 15 Dec 2026.

**Two themes in one row:** pick the one the writer is unhappy about. If both are complaints, pick the cause (late → cold food is `late_delivery`). If you still cannot choose, pick one and write the other in a note, so the row can be split later.

## Language

Label by meaning, not by language. Hinglish (Hindi in English letters), Marathi in English letters and Marathi in Devanagari
all get the same labels as English. If you cannot understand a row, do not guess: ask a teammate or drop the row.

## Keeping the test honest

1. `labelled_holdout.csv` is the **answer key**. Nobody tunes keywords or rules on it and nobody trains on it. Tune and train on other text (`labelled.csv` for training, `demo_feedback_truth.csv` as extra development data).
2. No text may appear in two of these files (`labelled.csv`, `labelled_holdout.csv`, `demo_feedback.csv`). `tests/test_sample_data.py` checks it. See `docs/OPEN_QUESTIONS_FOR_LEAD.md`.
3. Report accuracy per class and per language (the `language` column), and show the weak spots in the pitch. Never one big number.
4. Hinglish, Marathi and sarcasm are known weak spots. "uncertain" is a good answer there; a confident wrong answer is not.
