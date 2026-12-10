"""
D4 (part 3): checks on the sample data files themselves. Owner: Member D.
Run (no API needed):   pytest tests/test_sample_data.py -v

If someone edits sample_data/*.csv or taxonomy.json and breaks the format, these tests say what and where.
"""
import csv
import json
import re
from collections import Counter

import pytest
from dateutil import parser as date_parser

from helpers import CATEGORIES, SAMPLE_DIR, SENTIMENTS, TRUST_LEVELS, expected_load

ALLOWED_COLUMNS = {"text", "created_at", "source", "customer", "product_area", "source_record_id", "trust_level", "reporter"}
DEVANAGARI = re.compile("[ऀ-ॿ]")


def read_csv(name):
    path = SAMPLE_DIR / name
    raw = path.read_bytes()
    raw.decode("utf-8")                                      # must be UTF-8 (a BOM is fine, the importer strips it)
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


@pytest.fixture(scope="module")
def demo():
    return read_csv("demo_feedback.csv")


@pytest.fixture(scope="module")
def taxonomy():
    return json.loads((SAMPLE_DIR / "taxonomy.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- demo_feedback.csv
def test_demo_columns_are_known(demo):
    columns, _ = demo
    assert "text" in columns, "the required column 'text' is missing"
    assert set(columns) <= ALLOWED_COLUMNS, f"unknown columns {set(columns) - ALLOWED_COLUMNS} would be ignored by the importer"
    assert len(columns) == len(set(columns)), "duplicate column names"


def test_demo_has_about_400_rows(demo):
    assert 380 <= len(demo[1]) <= 450, f"{len(demo[1])} rows"


def test_demo_has_no_empty_text_and_every_date_parses(demo):
    """The demo file is the CLEAN-ish file behind 'Reset demo data'. The messy one is messy_import_test.csv."""
    bad = []
    for n, row in enumerate(demo[1], start=2):
        if not row["text"].strip():
            bad.append((n, "empty text"))
        if row.get("created_at", "").strip():
            try:
                date_parser.parse(row["created_at"])
            except (ValueError, OverflowError):
                bad.append((n, f"bad date {row['created_at']!r}"))
    assert not bad, bad[:10]


def test_demo_dates_are_iso_so_day_and_month_cannot_be_swapped(demo):
    odd = [r["created_at"] for r in demo[1] if r.get("created_at") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["created_at"])]
    assert not odd, f"non-ISO dates (day/month could be misread): {odd[:5]}"


def test_demo_has_at_least_five_sources(demo):
    sources = Counter(r["source"] for r in demo[1])
    assert len(sources) >= 5, sources


def test_demo_trust_levels_are_valid_and_match_the_source(demo):
    """Rule 2: informal notes are employee_reported, everything else official. Nothing in between."""
    for n, row in enumerate(demo[1], start=2):
        level = row.get("trust_level") or "official"
        assert level in TRUST_LEVELS, f"row {n}: trust_level {level!r}"
        assert (row["source"] == "informal") == (level == "employee_reported"), f"row {n}: source {row['source']!r} vs trust_level {level!r}"


def test_informal_rows_name_a_reporter(demo):
    """The 'strong signal' badge needs reporters. Rows without one cannot be counted as independent people."""
    missing = [n for n, r in enumerate(demo[1], start=2) if r["source"] == "informal" and not (r.get("reporter") or "").strip()]
    assert not missing, f"informal rows without reporter: {missing[:10]}"
    names = {r["reporter"] for r in demo[1] if r["source"] == "informal"}
    assert len(names - {"anonymous"}) >= 3, "need at least 3 different named reporters for a strong-signal demo"
    assert "anonymous" in names, "include some anonymous notes to show they count as one person at most"


def test_demo_contains_some_duplicates_and_it_is_not_too_many(demo):
    result = expected_load(SAMPLE_DIR / "demo_feedback.csv")
    assert result["failed"] == 0, f"demo file has failing rows: {result['failed_rows'][:10]}"
    assert 1 <= result["duplicates"] <= 0.10 * result["total"], result      # brief: about 5% duplicates


def test_same_id_in_one_source_never_has_two_different_texts(demo):
    """If it does, the dedupe rule would silently throw away a real, different piece of feedback."""
    seen = {}
    for n, r in enumerate(demo[1], start=2):
        rid = (r.get("source_record_id") or "").strip()
        if rid:
            key = (r["source"], rid)
            assert seen.setdefault(key, r["text"].strip().lower()) == r["text"].strip().lower(), f"row {n}: id {key} reused for different text"


def test_demo_has_hinglish_and_devanagari(demo):
    texts = [r["text"] for r in demo[1]]
    assert sum(bool(DEVANAGARI.search(t)) for t in texts) >= 20, "too little Hindi/Marathi (Devanagari) text"
    hinglish = re.compile(r"\b(hai|nahi|nahin|bahut|karo|kar|aaya|aaye|abhi|mera|mere|der|ho gaya|please dekho)\b", re.I)
    assert sum(bool(hinglish.search(t)) for t in texts) >= 20, "too little Hinglish (Hindi in English letters)"


def test_demo_tells_a_story_over_time(demo):
    """Counts must change from week to week, otherwise the trend chart is a flat line."""
    weeks = Counter(date_parser.parse(r["created_at"]).strftime("%G-W%V") for r in demo[1] if r.get("created_at"))
    assert len(weeks) >= 6, weeks
    assert max(weeks.values()) >= 1.5 * min(weeks.values()), weeks


# ---------------------------------------------------------------- taxonomy.json
def test_taxonomy_has_the_required_shape(taxonomy):
    assert taxonomy["fallback"] == "uncertain"
    assert 8 <= len(taxonomy["themes"]) <= 12, "the plan asks for 8 to 10 themes"
    ids = [t["id"] for t in taxonomy["themes"]]
    assert len(ids) == len(set(ids)), "duplicate theme ids"
    for t in taxonomy["themes"]:
        assert re.fullmatch(r"[a-z][a-z0-9_]*", t["id"]), f"theme id {t['id']!r} should be lowercase_with_underscores"
        assert t.get("label") and t["keywords"], t["id"]


def test_taxonomy_keywords_are_clean(taxonomy):
    owner = {}
    for t in taxonomy["themes"]:
        for k in t["keywords"]:
            assert k == k.strip() and k, f"{t['id']}: keyword {k!r} has outer spaces or is empty"
            assert k == k.lower(), f"{t['id']}: keyword {k!r} has capitals, it can never match lowercased text"
            assert owner.setdefault(k, t["id"]) == t["id"], f"keyword {k!r} is in both {owner[k]} and {t['id']}"


def test_taxonomy_covers_hindi_or_marathi_words(taxonomy):
    keywords = [k for t in taxonomy["themes"] for k in t["keywords"]]
    assert sum(bool(DEVANAGARI.search(k)) for k in keywords) >= 5, "add some Devanagari keywords"


# ---------------------------------------------------------------- labelled.csv (the answer key for accuracy)
@pytest.fixture(scope="module")
def labelled():
    return read_csv("labelled.csv")


def test_labelled_has_100_rows_with_valid_labels(labelled, taxonomy):
    columns, rows = labelled
    assert {"text", "true_category", "true_sentiment", "true_theme"} <= set(columns), columns
    assert len(rows) >= 100, len(rows)
    ids = {t["id"] for t in taxonomy["themes"]} | {"uncertain"}
    for n, r in enumerate(rows, start=2):
        assert r["text"].strip(), f"row {n}: empty text"
        assert r["true_category"] in CATEGORIES, f"row {n}: {r['true_category']!r}"
        assert r["true_sentiment"] in SENTIMENTS, f"row {n}: {r['true_sentiment']!r}"
        assert r["true_theme"] in ids, f"row {n}: theme {r['true_theme']!r} is not in taxonomy.json"


def test_labelled_has_no_repeated_texts_and_every_theme_is_covered(labelled, taxonomy):
    rows = labelled[1]
    texts = [r["text"].strip().lower() for r in rows]
    assert len(texts) == len(set(texts)), "the same text appears twice in labelled.csv"
    themes = Counter(r["true_theme"] for r in rows)
    for t in taxonomy["themes"]:
        assert themes[t["id"]] >= 5, f"only {themes[t['id']]} labelled examples for {t['id']}"


@pytest.mark.xfail(strict=False, reason=(
    "KNOWN ISSUE (see docs/OPEN_QUESTIONS_FOR_LEAD.md): every labelled.csv text is also a row of demo_feedback.csv, "
    "so accuracy measured on it is 'in-sample' and looks better than it is. Fix: write about 50 NEW labelled rows."))
def test_labelled_set_is_held_out_from_the_demo_data(labelled, demo):
    in_demo = {r["text"].strip().lower() for r in demo[1]}
    overlap = [r["text"] for r in labelled[1] if r["text"].strip().lower() in in_demo]
    assert not overlap, f"{len(overlap)} of {len(labelled[1])} labelled texts are also in demo_feedback.csv"


# ---------------------------------------------------------------- messy_import_test.csv (the live-upload file)
def test_messy_file_really_is_messy_in_the_ways_the_demo_claims():
    columns, rows = read_csv("messy_import_test.csv")
    assert "text" in columns
    result = expected_load(SAMPLE_DIR / "messy_import_test.csv")
    assert result["failed"] >= 2, "the messy file should have bad rows to show off the error report"
    assert result["duplicates"] >= 1, "the messy file should contain a duplicate"
    assert result["saved"] >= 3, "the messy file should also have good rows"
    assert any(not r["text"].strip() for r in rows), "no row with empty text"
    assert any(r["text"] != r["text"].strip() for r in rows), "no row with stray spaces around the text"


def test_uploading_messy_file_right_after_a_reset_has_no_surprise_duplicates():
    """Rows that clash with demo_feedback.csv would make the live numbers differ from the plan."""
    demo_ids = {(r["source"], r["source_record_id"]) for r in read_csv("demo_feedback.csv")[1] if r.get("source_record_id")}
    clash = [r["source_record_id"] for r in read_csv("messy_import_test.csv")[1]
             if (r.get("source"), r.get("source_record_id")) in demo_ids]
    assert not clash, f"ids already in the demo data: {clash}"
