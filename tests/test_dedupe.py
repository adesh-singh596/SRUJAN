"""
D4 (part 2): dedupe tests. Owner: Member D.
Run (backend must be running):   pytest tests/test_dedupe.py -v

The rule from the brief:
    dedupe_key = hash of (source + source_record_id) if the ID is present,
                 otherwise hash of (lowercased trimmed text + created_at date + source).
Demo path step 5: re-uploading the same CSV must not change any count.
"""
from helpers import good_rows, list_all, make_csv, new_tag
from test_csv_import import assert_report_adds_up


def upload(api, rows):
    r = api.upload_csv(make_csv(rows))
    assert r.status_code == 200, r.text
    report = r.json()
    assert_report_adds_up(report, len(rows))
    return report


def count(api, tag):
    total, _ = list_all(api, source=f"qa_{tag}")
    return total


def test_reupload_of_the_same_file_adds_nothing(api):
    """The exact demo-path check (step 5)."""
    tag = new_tag()
    data = make_csv(good_rows(tag, n=5))
    first = api.upload_csv(data).json()
    assert first["saved"] == 5
    before = count(api, tag)

    second = api.upload_csv(data).json()
    assert second["saved"] == 0, second
    assert second["duplicates"] == 5, second
    assert second["failed"] == 0, second
    assert count(api, tag) == before == 5


def test_same_source_and_id_is_a_duplicate_even_if_the_text_was_edited(api):
    tag = new_tag()
    rows = good_rows(tag, n=1)
    assert upload(api, rows)["saved"] == 1
    edited = [dict(rows[0], text=rows[0]["text"] + " (edited later)")]
    report = upload(api, edited)
    assert (report["saved"], report["duplicates"]) == (0, 1)
    assert count(api, tag) == 1


def test_without_an_id_case_and_outer_spaces_are_ignored(api):
    tag = new_tag()
    base = {"text": f"Checkout is slow again {tag}", "created_at": "2026-03-01T10:00:00Z", "source": f"qa_{tag}"}
    assert upload(api, [base])["saved"] == 1
    variant = dict(base, text=f"   CHECKOUT IS SLOW AGAIN {tag.upper()}  ")
    report = upload(api, [variant])
    assert (report["saved"], report["duplicates"]) == (0, 1), report


def test_without_an_id_the_same_text_on_a_different_day_is_NOT_a_duplicate(api):
    tag = new_tag()
    day1 = {"text": f"Delivery was late {tag}", "created_at": "2026-03-01T10:00:00Z", "source": f"qa_{tag}"}
    day2 = dict(day1, created_at="2026-03-02T10:00:00Z")
    assert upload(api, [day1])["saved"] == 1
    assert upload(api, [day2])["saved"] == 1
    assert count(api, tag) == 2


def test_same_text_in_a_different_source_is_NOT_a_duplicate(api):
    tag = new_tag()
    text = f"App keeps crashing {tag}"
    a = {"text": text, "created_at": "2026-03-01T10:00:00Z", "source": f"qa_{tag}"}
    b = dict(a, source=f"qb_{tag}")
    assert upload(api, [a])["saved"] == 1
    assert upload(api, [b])["saved"] == 1


def test_same_id_in_a_different_source_is_NOT_a_duplicate(api):
    tag = new_tag()
    a = {"text": f"Refund not received {tag}", "created_at": "2026-03-01T10:00:00Z", "source": f"qa_{tag}", "source_record_id": f"{tag}-1"}
    b = dict(a, source=f"qb_{tag}")
    assert upload(api, [a])["saved"] == 1
    assert upload(api, [b])["saved"] == 1


def test_duplicates_inside_one_file_are_counted(api):
    tag = new_tag()
    row = good_rows(tag, n=1)[0]
    report = upload(api, [row, dict(row), dict(row)])
    assert (report["saved"], report["duplicates"], report["failed"]) == (1, 2, 0)
    assert count(api, tag) == 1


def test_a_partly_new_file_saves_only_the_new_rows(api):
    tag = new_tag()
    rows = good_rows(tag, n=4)
    assert upload(api, rows[:2])["saved"] == 2
    report = upload(api, rows)  # 2 already there + 2 new
    assert (report["saved"], report["duplicates"]) == (2, 2)
    assert count(api, tag) == 4


def test_a_failed_row_can_be_fixed_and_uploaded_again(api):
    """A row that failed validation must not block the corrected version from being saved later."""
    tag = new_tag()
    broken = {"text": "", "source": f"qa_{tag}", "source_record_id": f"{tag}-1", "created_at": "2026-03-01T10:00:00Z"}
    report = upload(api, [broken])
    assert report["failed"] == 1 and report["saved"] == 0
    fixed = dict(broken, text=f"Now it has text {tag}")
    report = upload(api, [fixed])
    assert report["saved"] == 1 and report["duplicates"] == 0


# ---------------------------------------------------------------- informal notes use a different rule (brief, "for v2")
#   informal: hash of (source + reporter + lowercased text + date)
#   "The same person repeating the same note on the same day is a duplicate; different people are not."
from helpers import error_shape_ok  # noqa: E402


def informal(api, text, reporter=None, anonymous=False, created_at="2026-03-05T10:00:00Z"):
    payload = {"text": text, "created_at": created_at, "anonymous": anonymous}
    if reporter:
        payload["reporter"] = reporter
    return api.post_json("/feedback/informal", payload)


def test_same_reporter_same_note_same_day_is_a_duplicate(api):
    text = f"Corridor chat: customers say refunds are slow {new_tag()}"
    first = informal(api, text, reporter="Neha")
    assert first.status_code in (200, 201), first.text
    again = informal(api, text.upper() + "  ", reporter="Neha", created_at="2026-03-05T18:00:00Z")
    assert again.status_code == 409, f"expected 409 duplicate, got {again.status_code}: {again.text}"
    assert error_shape_ok(again.json()), again.text


def test_different_reporters_with_the_same_note_are_both_kept(api):
    """This is what makes the 'strong signal' badge possible: several people saying the same thing."""
    text = f"Corridor chat: app keeps crashing after the update {new_tag()}"
    a = informal(api, text, reporter="Neha")
    b = informal(api, text, reporter="Rahul")
    assert a.status_code in (200, 201) and b.status_code in (200, 201), (a.text, b.text)
    assert a.json()["feedback_id"] != b.json()["feedback_id"]


def test_same_reporter_same_note_on_a_different_day_is_kept(api):
    text = f"Corridor chat: coupons are not applying {new_tag()}"
    a = informal(api, text, reporter="Neha", created_at="2026-03-05T10:00:00Z")
    b = informal(api, text, reporter="Neha", created_at="2026-03-06T10:00:00Z")
    assert a.status_code in (200, 201) and b.status_code in (200, 201), (a.text, b.text)
