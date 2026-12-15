"""
Generates the QuickBite demo data. Owner: Member D.

Run from the repo root:   python sample_data/generate_data.py

Writes (into sample_data/):
    demo_feedback.csv         400 rows, the columns the importer reads (incl. trust_level and reporter)
    demo_feedback_truth.csv   the right answer for every row of demo_feedback.csv (a DEV set, fine to tune on)
    messy_import_test.csv     40 rows to upload LIVE on stage (bad rows, duplicates, messy but valid rows)

It never touches taxonomy.json or labelled.csv. The random seed is fixed: everybody gets the same files.
All data is SYNTHETIC (fictional company QuickBite).

The story inside the data (19 October to 2 December 2026):
    - Diwali (8 Nov):          late_delivery and coupon_offers rise
    - App update 5.1 (20 Nov): app_performance and payment_failure jump
    - Hotfix (1 Dec):          they calm down, praise appears
    - refund_delay lags behind the payment problems
    - Employee notes back up the official feedback: several DIFFERENT employees on the story themes
"""
import csv
import os
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _corpus import (FRAMES, INFORMAL_OPENERS, PRODUCT_AREA, SLOTS, TAIL_EN, TAIL_EN_POSITIVE, TAIL_HI)  # noqa: E402

OUT = Path(os.environ.get("SAMPLE_DATA_OUT", Path(__file__).parent))
RNG = random.Random(2026)
COLUMNS = ["text", "created_at", "source", "customer", "product_area", "source_record_id", "trust_level", "reporter"]

THEMES = ["payment_failure", "late_delivery", "app_performance", "refund_delay", "coupon_offers",
          "food_quality", "order_accuracy", "delivery_partner", "app_features", "customer_support"]

# W1 .. W7 (19 Oct to 2 Dec). Official rows per theme per week; "uncertain" = not about any theme.
WEEKS = [(date(2026, 10, 19), date(2026, 10, 25)), (date(2026, 10, 26), date(2026, 11, 1)),
         (date(2026, 11, 2), date(2026, 11, 8)), (date(2026, 11, 9), date(2026, 11, 15)),
         (date(2026, 11, 16), date(2026, 11, 22)), (date(2026, 11, 23), date(2026, 11, 29)),
         (date(2026, 11, 30), date(2026, 12, 2))]
OFFICIAL = {
    "payment_failure":  [4, 4, 5, 5, 11, 11, 5],
    "late_delivery":    [4, 5, 14, 13, 5, 4, 3],
    "app_performance":  [1, 1, 2, 2, 14, 18, 5],
    "refund_delay":     [2, 2, 3, 3, 4, 8, 7],
    "coupon_offers":    [3, 4, 8, 6, 3, 3, 2],
    "food_quality":     [4, 4, 4, 4, 4, 4, 3],
    "order_accuracy":   [3, 3, 4, 4, 3, 3, 2],
    "delivery_partner": [3, 3, 3, 3, 3, 3, 2],
    "app_features":     [2, 3, 2, 3, 3, 3, 2],
    "customer_support": [2, 2, 2, 3, 3, 3, 2],
    "uncertain":        [4, 4, 4, 3, 4, 4, 3],
}
INFORMAL = {
    "payment_failure":  [0, 0, 1, 1, 3, 3, 1],
    "late_delivery":    [0, 1, 3, 3, 1, 1, 0],
    "app_performance":  [0, 0, 0, 1, 4, 5, 1],
    "refund_delay":     [0, 0, 0, 1, 1, 2, 2],
    "coupon_offers":    [0, 1, 1, 1, 0, 0, 0],
    "food_quality":     [1, 0, 1, 0, 1, 0, 0],
    "order_accuracy":   [1, 1, 0, 0, 1, 0, 0],
    "delivery_partner": [1, 0, 0, 1, 0, 0, 0],
    "app_features":     [0, 1, 0, 0, 1, 0, 0],
    "customer_support": [0, 0, 1, 0, 0, 1, 0],
    "uncertain":        [1, 1, 1, 1, 1, 1, 0],
}
# Who reports what (so the "strong signal" badge appears on the story themes, and NOT on the others).
# 3 or more notes from 3 or more different people = strong signal. "anonymous" counts as one person.
REPORTERS = {
    "payment_failure":  ["Neha", "Rahul", "Priya", "anonymous", "Suresh", "Neha", "Vikram", "Rahul", "Kavita"],
    "late_delivery":    ["Priya", "Suresh", "Kavita", "Rohan", "anonymous", "Priya", "Amit", "Suresh", "Rahul"],
    "app_performance":  ["Neha", "Sneha", "Vikram", "Amit", "Rahul", "Deepa", "Neha", "Imran", "anonymous", "Sneha", "Vikram"],
    "refund_delay":     ["Anjali", "Rohan", "Priya", "Imran", "Anjali", "anonymous"],
    "coupon_offers":    ["Kavita", "Deepa", "Suresh"],
    "food_quality":     ["Rohan", "Rohan", "Anjali"],
    "order_accuracy":   ["anonymous", "anonymous", "Neha"],
    "delivery_partner": ["Amit", "Sneha"],
    "app_features":     ["Deepa", "Imran"],
    "customer_support": ["Vikram", "anonymous"],
    "uncertain":        ["Suresh", "Neha", "Priya", "Rahul", "Anjali", "Kavita"],
}
N_DUP_ID, N_DUP_NOID, N_DUP_INFORMAL, N_MESSY = 8, 6, 6, 40
UPDATE_DAY, HOTFIX_DAY, DIWALI = date(2026, 11, 20), date(2026, 12, 1), date(2026, 11, 8)

CUSTOMERS = [f"C-{1001 + i}" for i in range(150)]
CUSTOMER_WEIGHTS = [6 if i < 30 else 1 for i in range(150)]  # some customers write several times

# Hero customers: a real history in ONE language, for the customer insight demo (GET /customers/{id}/insights).
# (date, source, source_record_id, text, theme, category, sentiment)
HEROES = {
    "C-1007": ("hi_en", [   # payment fails after the update -> refund is slow -> support does not help -> fixed
        ("2026-11-21", "app_review", "AR-8001", "UPI se pay kiya, paise kat gaye par order place nahi hua. Ye naye update ke baad se ho raha hai.", "payment_failure", "bug", "negative"),
        ("2026-11-22", "support_ticket", "T-8001", "Kal ke failed payment ka refund abhi tak nahi aaya, ₹486 kate the.", "refund_delay", "complaint", "negative"),
        ("2026-11-24", "support_ticket", "T-8002", "Teen din se chat pe sirf 'please wait' bol rahe ho, koi agent problem sun hi nahi raha.", "customer_support", "complaint", "negative"),
        ("2026-11-26", "social_post", "SP-8001", "@QuickBite phir se payment fail ho gaya, aur pichla refund bhi pending hai.", "payment_failure", "complaint", "negative"),
        ("2026-11-28", "support_ticket", "T-8003", "Refund finally aa gaya, par chhe din lag gaye.", "refund_delay", "complaint", "negative"),
        ("2026-12-02", "app_review", "AR-8002", "Naye update ke baad payment smooth ho gaya, UPI turant chal raha hai. Thanks.", "payment_failure", "praise", "positive"),
    ]),
    "C-1015": ("mr", [      # Diwali: late every time, then one good order
        ("2026-11-06", "survey", "SV-8001", "दिवाळीच्या आधी ऑर्डर दीड तास उशिरा आली.", "late_delivery", "complaint", "negative"),
        ("2026-11-08", "app_review", "AR-8003", "आज पण ऑर्डर उशिरा आली आणि त्यामुळे जेवण पूर्ण थंड झालं होतं.", "late_delivery", "complaint", "negative"),
        ("2026-11-10", "support_ticket", "T-8004", "रायडरचं लोकेशन अर्धा तास एकाच जागी अडकलं होतं, ऑर्डर कधी येणार कळलंच नाही.", "late_delivery", "complaint", "negative"),
        ("2026-11-14", "survey", "SV-8002", "उशीर होणार असेल तर ऑर्डर करतानाच सांगा.", "late_delivery", "suggestion", "neutral"),
        ("2026-11-25", "app_review", "AR-8004", "आज ऑर्डर वेळेवर आली, जेवण गरम होतं. छान!", "late_delivery", "praise", "positive"),
    ]),
    "C-1004": ("en", [      # happy power user who keeps asking for features
        ("2026-10-24", "app_review", "AR-8005", "Love the reorder button, it saves me every weekday lunch.", "app_features", "praise", "positive"),
        ("2026-10-30", "survey", "SV-8003", "Please add a dark mode, I mostly order late at night.", "app_features", "feature_request", "neutral"),
        ("2026-11-09", "survey", "SV-8004", "It would be great to schedule my lunch order a day in advance.", "app_features", "feature_request", "neutral"),
        ("2026-11-18", "app_review", "AR-8006", "Can the veg-only filter stay switched on? I have to set it every single time.", "app_features", "feature_request", "neutral"),
        ("2026-11-27", "social_post", "SP-8002", "Still waiting for dark mode, otherwise QuickBite is my go-to app.", "app_features", "feature_request", "neutral"),
    ]),
    "C-1023": ("en", [      # one problem after another, then leaves
        ("2026-10-27", "support_ticket", "T-8005", "My order came 40 minutes late tonight.", "late_delivery", "complaint", "negative"),
        ("2026-11-12", "support_ticket", "T-8006", "Wrong item again, I ordered paneer tikka and got chicken.", "order_accuracy", "complaint", "negative"),
        ("2026-11-21", "app_review", "AR-8007", "The app crashed twice at checkout today after the update.", "app_performance", "bug", "negative"),
        ("2026-11-25", "support_ticket", "T-8007", "The coupon showed as applied but the discount never came off the bill.", "coupon_offers", "complaint", "negative"),
        ("2026-11-29", "app_review", "AR-8008", "That is the fourth problem this month. I am uninstalling and moving to another app.", "uncertain", "complaint", "negative"),
    ]),
}
# Every other customer writes in one language, so one customer never switches between four.
_LANG_RNG = random.Random(11)
CUSTOMER_LANG = {c: _LANG_RNG.choices(["en", "hi_en", "hi", "mr"], weights=[60, 25, 10, 5])[0] for c in CUSTOMERS}


def customers_for(lang):
    """Customers (and weights) who write in this language, without the hero customers."""
    pool = [(c, w) for c, w in zip(CUSTOMERS, CUSTOMER_WEIGHTS) if c not in HEROES and CUSTOMER_LANG[c] == lang]
    return [c for c, _ in pool], [w for _, w in pool]
EMOJI = {"negative": ["😡", "😤", "🙄"], "positive": ["😍", "👍", "🙏"], "neutral": []}


def day_weight(theme, d):
    """How likely a day is, so the story shows up on the trend chart."""
    if theme in ("app_performance", "payment_failure"):
        if UPDATE_DAY <= d < HOTFIX_DAY:
            return 7
        return 1
    if theme == "late_delivery":
        return 5 if DIWALI - timedelta(days=3) <= d <= DIWALI + timedelta(days=4) else 1
    if theme == "coupon_offers":
        return 5 if DIWALI - timedelta(days=5) <= d <= DIWALI else 1
    if theme == "refund_delay":
        return 3 if d >= date(2026, 11, 23) else 1
    return 1


def pick_day(theme, week):
    days = [week[0] + timedelta(days=i) for i in range((week[1] - week[0]).days + 1)]
    return RNG.choices(days, weights=[day_weight(theme, d) for d in days])[0]


def fill(template):
    """Fill the {slots}."""
    values = {k: RNG.choice(v) for k, v in SLOTS.items()}
    return template.format(**values)


class FramePicker:
    """Picks frames so that every frame is used about equally often (no frame dominates)."""

    def __init__(self):
        self.used = {}

    def pick(self, theme, week_index, want_informal=False):
        frames = FRAMES[theme]
        weights = []
        for i, (text, cat, sent, lang) in enumerate(frames):
            w = 1.0
            if cat == "praise":
                w = 0.6 if theme == "uncertain" else 0.5
                if week_index == 6 and theme in ("app_performance", "payment_failure", "late_delivery"):
                    w = 5            # after the hotfix, praise appears
            elif cat in ("question", "suggestion", "feature_request") and theme != "app_features":
                w = 0.45
            elif cat in ("bug", "complaint") and theme != "app_features":
                w = 1.4
            if want_informal and cat == "praise" and theme != "uncertain":
                w = 0
            w = w / (1 + self.used.get((theme, i), 0)) ** 2
            weights.append(w)
        i = RNG.choices(range(len(frames)), weights=weights)[0]
        self.used[(theme, i)] = self.used.get((theme, i), 0) + 1
        return frames[i]


def add_tail(text, tail):
    """Join a closing phrase to a sentence the way a person would (with a full stop in between)."""
    if not tail:
        return text
    if text and text[-1] not in ".!?":
        text += "."
    return text + tail


def decorate(text, sent, lang, source):
    """Add the little extras real people write, depending on language and where the feedback came from."""
    if lang in ("en", "hi_en"):
        tail = RNG.choice(TAIL_HI if lang == "hi_en" else (TAIL_EN_POSITIVE if sent == "positive" else TAIL_EN))
        text = add_tail(text, tail)
    if source == "social_post":
        if RNG.random() < 0.5:
            text = "@QuickBite " + text
        if RNG.random() < 0.3:
            text += " #QuickBite"
        if EMOJI[sent] and RNG.random() < 0.35:
            text += " " + RNG.choice(EMOJI[sent])
    elif source == "app_review" and RNG.random() < 0.35:
        stars = {"negative": RNG.choice([1, 2]), "neutral": 3, "positive": 5}[sent]
        text = f"{stars} star{'s' if stars > 1 else ''}: " + text
    elif source == "support_ticket" and RNG.random() < 0.3:
        text = f"Order #QB{RNG.randint(41000, 49999)}: " + text
    return text


def pick_source(category, sentiment):
    if category in ("question",):
        names, weights = ["support_ticket", "social_post", "survey", "app_review"], [5, 3, 1, 1]
    elif category in ("feature_request", "suggestion"):
        names, weights = ["app_review", "survey", "support_ticket", "social_post"], [4, 4, 1, 1]
    elif category == "praise":
        names, weights = ["app_review", "survey", "social_post", "support_ticket"], [4, 3, 3, 0.3]
    else:
        names, weights = ["support_ticket", "app_review", "survey", "social_post"], [5, 3, 2, 2]
    return RNG.choices(names, weights=weights)[0]


def lower_first(text):
    if text[:1].isupper() and not text[:2].isupper() and not text.startswith("I "):
        return text[0].lower() + text[1:]
    return text


def build_base_rows():
    """Every row, in memory. A row is a dict; the labels are kept next to it (not written to demo_feedback.csv)."""
    picker, used_texts, rows = FramePicker(), set(), []
    reporter_counter = {t: 0 for t in REPORTERS}

    def next_frame(theme, week_index, informal):
        text, cat, sent, lang = picker.pick(theme, week_index, want_informal=informal)
        return fill(text), cat, sent, lang

    for theme in OFFICIAL:
        for w, n in enumerate(OFFICIAL[theme]):
            for _ in range(n):
                for _try in range(80):
                    core, cat, sent, lang = next_frame(theme, w, False)
                    source = pick_source(cat, sent)
                    text = decorate(core, sent, lang, source)
                    if text.lower() not in used_texts and text.strip().lower() not in used_texts:
                        break
                else:
                    raise RuntimeError(f"ran out of unique sentences for {theme}")
                used_texts.add(text.lower())
                rows.append(dict(text=text, date=pick_day(theme, WEEKS[w]), source=source, theme=theme, category=cat,
                                 sentiment=sent, language=lang, trust="official", reporter=""))
    for theme in INFORMAL:
        plan = REPORTERS[theme]
        entries = [(w, None) for w, n in enumerate(INFORMAL[theme]) for _ in range(n)]
        for w, _ in entries:
            for _try in range(80):
                core, cat, sent, lang = next_frame(theme, w, True)
                opener = RNG.choice(INFORMAL_OPENERS).format(area=RNG.choice(SLOTS["area"]))
                text = opener + lower_first(core)
                if lang == "en" and sent != "positive":
                    text = add_tail(text, RNG.choice(TAIL_EN))
                if text.lower() not in used_texts:
                    break
            else:
                raise RuntimeError(f"ran out of unique informal notes for {theme}")
            used_texts.add(text.lower())
            reporter = plan[reporter_counter[theme] % len(plan)]
            reporter_counter[theme] += 1
            rows.append(dict(text=text, date=pick_day(theme, WEEKS[w]), source="informal", theme=theme, category=cat,
                             sentiment=sent, language=lang, trust="employee_reported", reporter=reporter))
    return rows


def add_ids_customers_areas(rows):
    rows.sort(key=lambda r: (r["date"], r["source"], r["text"]))
    counters = {"support_ticket": 1001, "app_review": 1001, "survey": 1001, "social_post": 1001}
    prefix = {"support_ticket": "T-", "app_review": "AR-", "survey": "SV-", "social_post": "SP-"}
    for r in rows:
        if r["source"] == "informal":
            r["id"], r["customer"] = "", ""
            r["area"] = PRODUCT_AREA[r["theme"]] if RNG.random() < 0.65 else ""
            continue
        counters[r["source"]] += RNG.randint(1, 3)
        r["id"] = "" if RNG.random() < 0.08 else f"{prefix[r['source']]}{counters[r['source']]}"
        names, weights = customers_for(r["language"])
        r["customer"] = "" if RNG.random() < 0.22 else RNG.choices(names, weights=weights)[0]
        r["area"] = PRODUCT_AREA[r["theme"]] if RNG.random() < 0.85 else ""


def make_messy(text, kind):
    """Valid but untidy text, the kind that comes out of real exports."""
    if kind == "spaces":
        return "  " + text + "   "
    if kind == "caps":
        return text.upper()
    if kind == "lower":
        return text.lower().rstrip(".!?")
    if kind == "double":
        words = text.split(" ")
        i = RNG.randrange(len(words))
        words[i] = words[i] + " "
        return " ".join(words)
    if kind == "typo":
        words = text.split(" ")
        long = [i for i, w in enumerate(words) if len(w) >= 5 and w.isalpha() and w.isascii()]
        if long:
            i = RNG.choice(long)
            w = words[i]
            j = RNG.randrange(1, len(w) - 2)
            words[i] = w[:j] + w[j + 1] + w[j] + w[j + 2:]
        return " ".join(words)
    return text + "!!!"


def apply_messy(rows, count):
    kinds_en = ["spaces", "caps", "lower", "double", "typo", "bang"]
    candidates = list(range(len(rows)))
    RNG.shuffle(candidates)
    done = 0
    for i in candidates:
        r = rows[i]
        kind = RNG.choice(kinds_en if r["language"] in ("en", "hi_en") else ["spaces", "double"])
        r["text"] = make_messy(r["text"], kind)
        if RNG.random() < 0.3:
            r["customer"], r["area"] = "", ""
        done += 1
        if done == count:
            return


def make_duplicates(rows):
    """Copies that the importer must recognise as duplicates (a re-export, a double click)."""
    rows = [r for r in rows if not r.get("hero")]
    with_id = [r for r in rows if r["id"]]
    no_id = [r for r in rows if not r["id"] and r["source"] != "informal"]
    informal = [r for r in rows if r["source"] == "informal"]
    dups = []
    for r in RNG.sample(with_id, N_DUP_ID):
        d = dict(r)
        d["text"] = d["text"].strip() + " "          # same id, text slightly different: still a duplicate
        dups.append(d)
    for r in RNG.sample(no_id, N_DUP_NOID):
        d = dict(r)
        d["text"] = RNG.choice([d["text"], d["text"].upper(), "  " + d["text"]])   # same text, any case or spacing
        dups.append(d)
    for r in RNG.sample(informal, N_DUP_INFORMAL):
        dups.append(dict(r))                         # same person, same note, same day
    RNG.shuffle(dups)
    return dups


def add_heroes(rows):
    """Put each hero row after the last row of the same day, so the file stays in date order."""
    for customer, (lang, history) in HEROES.items():
        for day, source, rid, text, theme, cat, sent in history:
            r = dict(text=text, date=date.fromisoformat(day), source=source, theme=theme, category=cat, sentiment=sent,
                     language=lang, trust="official", reporter="", id=rid, customer=customer,
                     area=PRODUCT_AREA.get(theme, ""), hero=True)
            pos = max((i + 1 for i, x in enumerate(rows) if x["date"] <= r["date"]), default=0)
            rows.insert(pos, r)


def to_csv_row(r):
    return [r["text"], r["date"].isoformat(), r["source"], r["customer"], r["area"], r["id"], r["trust"], r["reporter"]]


def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8-sig", newline="") as f:   # BOM so Excel on Windows shows Devanagari correctly
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def build_upload_file(used_texts):
    """40 rows for the live upload: 33 new, 2 duplicates inside the file, 5 that must fail."""
    picker, rows, ids = FramePicker(), [], {}
    prefix = {"support_ticket": "T-", "app_review": "AR-", "survey": "SV-", "social_post": "SP-"}
    n = 9000
    while len(rows) < 33:
        theme = RNG.choice(THEMES)
        text, cat, sent, lang = picker.pick(theme, 6)
        core = fill(text)
        source = pick_source(cat, sent)
        text = decorate(core, sent, lang, source)
        if text.strip().lower() in used_texts:
            continue
        used_texts.add(text.lower())
        n += 1
        d = date(2026, 11, 30) + timedelta(days=RNG.randint(0, 2))
        rows.append([text, d.isoformat(), source, RNG.choice(customers_for(lang)[0]), PRODUCT_AREA[theme], f"{prefix[source]}{n}"])
    for i in RNG.sample(range(len(rows)), 8):                      # untidy but valid
        rows[i][0] = make_messy(rows[i][0], RNG.choice(["spaces", "caps", "lower", "double", "typo"]))
    dup_rows = [list(rows[i]) for i in RNG.sample(range(len(rows)), 2)]   # same id again: duplicates inside the file
    bad = [
        ["", "2026-12-01", "support_ticket", "C-1020", "payments", "T-9101"],
        ["   ", "2026-12-01", "app_review", "", "app", "AR-9102"],
        ["", "2026-12-02", "survey", "C-1031", "", "SV-9103"],
        ["Delivery partner was very rude to me today", "not-a-date", "support_ticket", "C-1044", "delivery", "T-9104"],
        ["Refund still not received, please help", "yesterday", "app_review", "C-1052", "refunds", "AR-9105"],
    ]
    rest = rows + dup_rows
    RNG.shuffle(rest)
    out = rest[:]
    for b in bad:                                                   # spread the bad rows through the file
        out.insert(RNG.randint(2, len(out)), b)
    return out


def main():
    rows = build_base_rows()
    add_ids_customers_areas(rows)
    apply_messy(rows, N_MESSY)
    add_heroes(rows)
    final = rows + make_duplicates(rows)
    used_texts = {r["text"].strip().lower() for r in final}
    write_csv(OUT / "demo_feedback.csv", COLUMNS, [to_csv_row(r) for r in final])
    write_csv(OUT / "demo_feedback_truth.csv", ["row", "true_category", "true_sentiment", "true_theme", "language"],
              [[i + 2, r["category"], r["sentiment"], r["theme"], r["language"]] for i, r in enumerate(final)])
    upload = build_upload_file(used_texts)
    write_csv(OUT / "messy_import_test.csv", COLUMNS[:6], upload)
    print(f"demo_feedback.csv: {len(final)} rows; messy_import_test.csv: {len(upload)} rows")


if __name__ == "__main__":
    main()
