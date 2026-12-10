"""
The "definition of done" demo path (scope doc, section 6), automated. Owner: Member D.
Run (backend must be running):   pytest tests/test_demo_path.py -v

WARNING: this calls POST /demo/reset, which wipes the database and reloads the demo data. Never run it
against a database you care about. Run it before every rehearsal and before the exhibition opens.

  Step 1  Upload a messy CSV and see the validation results      -> sample_data/messy_import_test.csv
  Step 2  Add an informal note and see category, sentiment, theme within seconds
  Step 3  Open the dashboard and apply filters
  Step 4  Click a theme and see supporting records, official and informal side by side
  Step 5  Re-upload the same CSV and confirm the counts do not change

The expected numbers are NOT typed in by hand. They are predicted from the CSV files themselves
(helpers.expected_load), so if the team edits demo_feedback.csv the tests still tell the truth.
"""
import pytest

from helpers import SAMPLE_DIR, assert_record, expected_load, timed

DEMO_FILE = SAMPLE_DIR / "demo_feedback.csv"
UPLOAD_FILE = SAMPLE_DIR / "messy_import_test.csv"
DEMO = expected_load(DEMO_FILE)
UPLOAD = expected_load(UPLOAD_FILE)

# The story the demo tells (docs/DEMO_SCRIPT.md). If the demo data changes, change these two lines.
STORY_THEME = "app_performance"      # crashes and freezes jump after the release around 20 November
RELEASE_DATE = "2026-11-20"


@pytest.fixture(scope="module")
def demo_state(api):
    """Reset, then do step 1 once. Later tests read what happened."""
    reset, reset_seconds = timed(api.post, "/demo/reset")
    assert reset.status_code == 200, reset.text
    total_after_reset = api.get("/feedback", limit=1).json()["total"]
    first = api.upload_csv(UPLOAD_FILE.read_bytes(), "messy_import_test.csv")
    assert first.status_code == 200, first.text
    total_after_upload = api.get("/feedback", limit=1).json()["total"]
    return {"reset": reset.json(), "reset_seconds": reset_seconds, "total_after_reset": total_after_reset,
            "first_upload": first.json(), "total_after_upload": total_after_upload}


# ------------------------------------------------------------------ before the demo
def test_reset_loads_the_demo_data_and_is_fast_enough_to_press_on_stage(demo_state):
    loaded = demo_state["reset"]["loaded"]
    assert loaded == DEMO["saved"], (
        f"/demo/reset loaded {loaded} rows, but demo_feedback.csv should give {DEMO['saved']} "
        f"({DEMO['total']} rows - {DEMO['duplicates']} duplicates - {DEMO['failed']} failed)")
    assert demo_state["total_after_reset"] == loaded, "database total must equal what the reset says it loaded"
    assert demo_state["reset_seconds"] < 15, f"reset took {demo_state['reset_seconds']:.1f}s"


# ------------------------------------------------------------------ step 1
def test_step1_messy_upload_shows_clear_validation_results(demo_state):
    report = demo_state["first_upload"]
    assert report["total"] == UPLOAD["total"]
    assert report["total"] == report["saved"] + report["duplicates"] + report["failed"]
    assert report["failed"] == UPLOAD["failed"], report
    assert report["duplicates"] == UPLOAD["duplicates"], report
    assert report["saved"] == UPLOAD["saved"], report
    assert sorted(e["row"] for e in report["errors"]) == UPLOAD["failed_rows"], report["errors"]
    assert all(e["reason"].strip() for e in report["errors"]), "every failed row needs a reason"
    assert demo_state["total_after_upload"] == demo_state["total_after_reset"] + report["saved"]


# ------------------------------------------------------------------ step 2
# The note we tell visitors to type. If this ever comes back wrong, fix it before the exhibition.
STAR_NOTE = "Heard from three customers in Baner that the app keeps crashing since the update."


def test_step2_the_star_note_is_labelled_correctly_and_counted(api, demo_state):
    before = next(t for t in api.get("/themes").json() if t["theme"] == STORY_THEME)
    r, seconds = timed(api.post_json, "/feedback/informal", {"text": STAR_NOTE, "reporter": "QA Tester", "anonymous": False})
    assert r.status_code in (200, 201), r.text
    rec = r.json()
    assert_record(rec)
    assert seconds < 3.0, f"analysis took {seconds:.1f}s, visitors should not wait"
    assert rec["trust_level"] == "employee_reported"
    assert rec["reporter_id"] == "QA Tester"
    assert rec["theme"] == STORY_THEME, f"theme was '{rec['theme']}'"
    assert rec["category"] in ("bug", "complaint"), rec["category"]
    assert rec["sentiment"] == "negative", rec["sentiment"]

    after = next(t for t in api.get("/themes").json() if t["theme"] == STORY_THEME)
    assert after["count"] == before["count"] + 1
    assert after["informal_count"] == before["informal_count"] + 1


@pytest.mark.parametrize("text, expected_theme", [
    ("App bahut hang karta hai checkout par please dekho", "app_performance"),
    ("Refund abhi tak nahi aaya, 10 din ho gaye.", "refund_delay"),
    ("Payment fail ho gaya UPI se, paise kat gaye.", "payment_failure"),
    ("जेवण थंड आले", "food_quality"),
])
def test_step2_hinglish_and_marathi_notes_are_right_or_honestly_uncertain(api, demo_state, text, expected_theme):
    """Rule: never overstate. A confident WRONG label is a failure; 'uncertain' is acceptable."""
    rec = api.post_json("/feedback/informal", {"text": text, "anonymous": True}).json()
    assert rec["theme"] in (expected_theme, "uncertain"), f"confidently wrong theme '{rec['theme']}' for: {text}"
    assert rec["sentiment"] in ("negative", "uncertain"), f"sentiment '{rec['sentiment']}' for: {text}"


# ------------------------------------------------------------------ step 3
def test_step3_filters_split_the_data_cleanly(api, demo_state):
    everything = api.get("/feedback", limit=1).json()["total"]
    official = api.get("/feedback", trust_level="official", limit=1).json()["total"]
    informal = api.get("/feedback", trust_level="employee_reported", limit=1).json()["total"]
    assert official + informal == everything


def test_step3_the_informal_notes_in_the_demo_file_are_marked_employee_reported(api, demo_state):
    """Rule 2: informal feedback is always employee_reported, never mixed in as verified."""
    informal = api.get("/feedback", trust_level="employee_reported", limit=1).json()["total"]
    assert informal >= DEMO["informal_saved"], (
        f"only {informal} employee_reported records after reset, expected at least {DEMO['informal_saved']}.")
    # and the other way round: nothing from source 'informal' may be sitting in the official list
    leaked = api.get("/feedback", source="informal", trust_level="official", limit=1).json()["total"]
    assert leaked == 0, f"{leaked} informal notes are labelled official"


def test_step3_every_theme_filter_returns_only_that_theme(api, demo_state):
    for t in api.get("/themes", include_uncertain="true").json():
        body = api.get("/feedback", theme=t["theme"], limit=100).json()
        assert body["total"] == t["count"], f"{t['theme']}: /themes says {t['count']}, /feedback says {body['total']}"
        assert all(i["theme"] == t["theme"] for i in body["items"])


# ------------------------------------------------------------------ step 4
def test_step4_theme_evidence_shows_official_and_informal_side_by_side(api, demo_state):
    t = next(t for t in api.get("/themes").json() if t["theme"] == STORY_THEME)
    body = api.get(f"/themes/{STORY_THEME}/records", limit=200).json()
    assert len(body["items"]) == t["count"], "the evidence list must hold exactly the records that were counted"
    levels = {r["trust_level"] for r in body["items"]}
    assert levels == {"official", "employee_reported"}, f"evidence list only has {levels}"
    assert t["official_count"] > 0 and t["informal_count"] > 0


def test_step4_the_story_spike_is_visible_in_the_trend(api, demo_state):
    t = next(t for t in api.get("/themes").json() if t["theme"] == STORY_THEME)
    pre = sum(p["count"] for p in t["trend"] if p["date"][:10] < RELEASE_DATE)
    post = sum(p["count"] for p in t["trend"] if p["date"][:10] >= RELEASE_DATE)
    assert post >= 2 * max(pre, 1), f"no visible spike: before the release {pre}, after {post}"


def test_step4_strong_signal_needs_three_independent_reporters(api, demo_state):
    """README rule: a theme is a 'strong signal' with 3+ informal notes from 3+ different reporters."""
    themes = {t["theme"]: t for t in api.get("/themes").json()}
    t = themes[STORY_THEME]
    assert t["informal_count"] >= 3 and t["independent_reporters"] >= 3, t


def test_step4_anonymous_reporters_count_as_at_most_one_person(api, demo_state):
    """Ten anonymous notes are not ten independent people."""
    tag = "anon-check"
    before = {t["theme"]: t["independent_reporters"] for t in api.get("/themes").json()}
    for i in range(3):
        r = api.post_json("/feedback/informal", {"text": f"Customers say the refund has not arrived, {tag} {i}", "anonymous": True})
        assert r.status_code in (200, 201), r.text
    after = {t["theme"]: t["independent_reporters"] for t in api.get("/themes").json()}
    assert after["refund_delay"] <= before.get("refund_delay", 0) + 1, "anonymous notes must count as one reporter, not three"


# ------------------------------------------------------------------ step 5
def test_step5_reuploading_the_same_csv_changes_nothing(api, demo_state):
    before = api.get("/feedback", limit=1).json()["total"]
    themes_before = {t["theme"]: t["count"] for t in api.get("/themes").json()}
    report = api.upload_csv(UPLOAD_FILE.read_bytes(), "messy_import_test.csv").json()
    assert report["saved"] == 0, f"re-upload saved {report['saved']} new rows"
    assert report["duplicates"] == UPLOAD["saved"] + UPLOAD["duplicates"], report
    assert report["failed"] == UPLOAD["failed"], "bad rows must be reported again, not silently dropped"
    assert api.get("/feedback", limit=1).json()["total"] == before
    assert {t["theme"]: t["count"] for t in api.get("/themes").json()} == themes_before
