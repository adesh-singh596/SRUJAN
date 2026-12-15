"""
D4 (part 1): CSV validation tests for POST /import/csv. Owner: Member D.
Run (backend must be running):   pytest tests/test_csv_import.py -v

Rule 3 of the brief: failed rows are REPORTED, never silently dropped.
So in every test the report must add up:  total == saved + duplicates + failed.

Assumption: the upload form field is called "file" (Contract 3 says "POST /import/csv (file)").
"""
import pytest

from helpers import assert_record, error_shape_ok, good_rows, list_all, make_csv, new_tag


def assert_report_adds_up(report, expected_total):
    for key in ("total", "saved", "duplicates", "failed", "errors"):
        assert key in report, f"report is missing '{key}': {report}"
    assert report["total"] == expected_total, report
    assert report["total"] == report["saved"] + report["duplicates"] + report["failed"], f"numbers do not add up: {report}"
    assert isinstance(report["errors"], list)
    assert len(report["errors"]) >= report["failed"], "every failed row needs an entry in errors"
    for e in report["errors"]:
        assert isinstance(e.get("row"), int), e
        assert isinstance(e.get("reason"), str) and e["reason"].strip(), e


def test_valid_file_is_saved_and_report_adds_up(api):
    tag = new_tag()
    r = api.upload_csv(make_csv(good_rows(tag, n=3)))
    assert r.status_code == 200, r.text
    report = r.json()
    assert_report_adds_up(report, 3)
    assert (report["saved"], report["duplicates"], report["failed"]) == (3, 0, 0)


def test_saved_rows_are_analysed_and_official(api):
    """Each saved row must come back with category, sentiment, theme and analysis_version, and trust_level official."""
    tag = new_tag()
    api.upload_csv(make_csv(good_rows(tag, n=2)))
    total, items = list_all(api, source=f"qa_{tag}")
    assert total == 2 and len(items) == 2
    for rec in items:
        assert_record(rec)
        assert rec["trust_level"] == "official"


def test_only_text_column_is_enough(api):
    tag = new_tag()
    data = make_csv([{"text": f"Delivery was late, test {tag} {i}"} for i in range(2)], columns=["text"])
    r = api.upload_csv(data)
    assert r.status_code == 200, r.text
    assert_report_adds_up(r.json(), 2)
    assert r.json()["saved"] == 2


def test_missing_text_column_is_rejected_with_an_error(api):
    data = make_csv([{"comment": "no text column here"}], columns=["comment"])
    r = api.upload_csv(data)
    assert 400 <= r.status_code < 500, f"expected a 4xx error, got {r.status_code}: {r.text}"
    assert error_shape_ok(r.json()), r.text


def test_empty_file_is_rejected_with_an_error(api):
    r = api.upload_csv(b"")
    assert 400 <= r.status_code < 500, f"expected a 4xx error, got {r.status_code}: {r.text}"
    assert error_shape_ok(r.json()), r.text


def test_header_only_file_is_handled_cleanly(api):
    """Either a friendly 4xx error, or a report with total 0. Never a crash (5xx)."""
    r = api.upload_csv(b"text,created_at,source\n")
    assert r.status_code < 500, r.text
    if r.status_code == 200:
        assert_report_adds_up(r.json(), 0)
    else:
        assert error_shape_ok(r.json())


def test_blank_and_whitespace_text_rows_are_reported_not_dropped(api):
    tag = new_tag()
    rows = good_rows(tag, n=2)
    rows.append({"text": "", "source": f"qa_{tag}", "source_record_id": f"{tag}-blank"})
    rows.append({"text": "   ", "source": f"qa_{tag}", "source_record_id": f"{tag}-space"})
    r = api.upload_csv(make_csv(rows))
    assert r.status_code == 200, r.text
    report = r.json()
    assert_report_adds_up(report, 4)
    assert report["saved"] == 2 and report["failed"] == 2
    failed_rows = {e["row"] for e in report["errors"]}
    assert len(failed_rows) == 2, f"each failed row must be listed once: {report['errors']}"


def test_failed_rows_are_not_stored(api):
    tag = new_tag()
    rows = good_rows(tag, n=1) + [{"text": "", "source": f"qa_{tag}", "source_record_id": f"{tag}-blank"}]
    api.upload_csv(make_csv(rows))
    total, _ = list_all(api, source=f"qa_{tag}")
    assert total == 1


@pytest.mark.parametrize("bad_date", ["last Tuesday", "N/A", "31/02/2026"])
def test_unparseable_date_is_never_silently_dropped(api, bad_date):
    """
    The team lead decides what happens to a bad date: reject the row (recommended, reason mentions the date)
    or save it with a fallback date. Either way the row must show up in the report numbers.
    """
    tag = new_tag()
    rows = good_rows(tag, n=1)
    rows.append({"text": f"Order came late, test {tag}", "created_at": bad_date, "source": f"qa_{tag}", "source_record_id": f"{tag}-bad"})
    r = api.upload_csv(make_csv(rows))
    assert r.status_code == 200, r.text
    report = r.json()
    assert_report_adds_up(report, 2)
    if report["failed"]:
        assert any("date" in e["reason"].lower() or "created_at" in e["reason"].lower() for e in report["errors"]), report["errors"]


@pytest.mark.parametrize("date", ["17/11/2026", "17-11-2026", "17.11.2026", "2026-11-17"])
def test_documented_date_formats_are_accepted_day_first(api, date):
    """Contract v2: ISO (YYYY-MM-DD) and day-first D/M/YYYY with / - . separators."""
    tag = new_tag()
    r = api.upload_csv(make_csv(good_rows(tag, n=1, date=date)))
    assert r.status_code == 200, r.text
    assert r.json()["saved"] == 1, f"date format '{date}' should be understood: {r.json()}"
    _, items = list_all(api, source=f"qa_{tag}")
    assert items[0]["created_at"].startswith("2026-11-17"), items[0]["created_at"]


def test_ambiguous_slash_date_is_read_day_first(api):
    """03/04/2026 means 3 April in India (the old parser said 4 March)."""
    tag = new_tag()
    api.upload_csv(make_csv(good_rows(tag, n=1, date="03/04/2026")))
    _, items = list_all(api, source=f"qa_{tag}")
    assert items[0]["created_at"].startswith("2026-04-03"), items[0]["created_at"]


@pytest.mark.parametrize("date", ["17 Nov 2026", "Nov 17, 2026", "2026/11/17"])
def test_other_date_formats_fail_the_row_with_the_documented_reason(api, date):
    """Contract v2: anything else fails the row (never silently guessed) with a clear reason."""
    tag = new_tag()
    r = api.upload_csv(make_csv(good_rows(tag, n=1, date=date)))
    report = r.json()
    assert (report["saved"], report["failed"]) == (0, 1), report
    assert "date not recognised" in report["errors"][0]["reason"], report["errors"]


@pytest.mark.xfail(strict=False, reason=(
    "FINDING for A (see docs/OPEN_QUESTIONS_FOR_LEAD.md item 9): a day-first date followed by a time, as spreadsheet "
    "exports write it ('17-11-2026 14:30'), is rejected, but the same date without the time is accepted."))
def test_day_first_date_with_a_time_is_accepted(api):
    tag = new_tag()
    r = api.upload_csv(make_csv(good_rows(tag, n=1, date="17-11-2026 14:30")))
    assert r.json()["saved"] == 1, r.json()


@pytest.mark.parametrize("iso, expected_day", [("2026-03-10T10:00:00Z", "2026-03-10"), ("2026-11-08T18:30:00Z", "2026-11-08"),
                                               ("2026-12-01", "2026-12-01"), ("2026-10-11 09:15:00", "2026-10-11")])
def test_iso_dates_are_never_day_month_swapped(api, iso, expected_day):
    """
    Trap: parsing with dayfirst=True turns the ISO date 2026-03-10 into 3 October. The demo data is full of
    ISO dates with a day below 13 (Diwali is 2026-11-08), so a swap would put rows in the wrong month.
    """
    tag = new_tag()
    r = api.upload_csv(make_csv(good_rows(tag, n=1, date=iso)))
    assert r.json()["saved"] == 1, r.text
    _, items = list_all(api, source=f"qa_{tag}")
    assert items[0]["created_at"].startswith(expected_day), f"{iso} was stored as {items[0]['created_at']}"


def test_missing_optional_values_are_fine(api):
    tag = new_tag()
    rows = [{"text": f"Support never replied, test {tag}", "source": f"qa_{tag}", "source_record_id": f"{tag}-1"}]  # no date, customer, area
    r = api.upload_csv(make_csv(rows))
    assert r.json()["saved"] == 1, r.text
    _, items = list_all(api, source=f"qa_{tag}")
    assert_record(items[0])  # created_at must still be a real timestamp (the importer's fallback)


def test_text_is_cleaned_of_outer_whitespace(api):
    tag = new_tag()
    rows = [{"text": f"   Payment failed, test {tag}   ", "source": f"qa_{tag}", "source_record_id": f"{tag}-1"}]
    api.upload_csv(make_csv(rows))
    _, items = list_all(api, source=f"qa_{tag}")
    assert items[0]["text"] == items[0]["text"].strip()
    assert tag in items[0]["text"]


def test_hinglish_and_marathi_text_survives_the_round_trip(api):
    """Devanagari must not turn into question marks or mojibake anywhere in the pipeline."""
    tag = new_tag()
    marathi = f"पेमेंट झालं पण ऑर्डर कन्फर्म झाली नाही {tag}"
    hinglish = f"Refund abhi tak nahi aaya {tag}"
    rows = [
        {"text": marathi, "source": f"qa_{tag}", "source_record_id": f"{tag}-m"},
        {"text": hinglish, "source": f"qa_{tag}", "source_record_id": f"{tag}-h"},
    ]
    assert api.upload_csv(make_csv(rows)).json()["saved"] == 2
    _, items = list_all(api, source=f"qa_{tag}")
    stored = {i["text"] for i in items}
    assert marathi in stored and hinglish in stored


# ---------------------------------------------------------------- the two extra optional columns the team added
# backend/pipeline/process.py also reads "trust_level" (official | employee_reported) and "reporter".
from helpers import CSV_COLUMNS_V2  # noqa: E402


def upload_v2(api, rows):
    r = api.upload_csv(make_csv(rows, columns=CSV_COLUMNS_V2))
    assert r.status_code == 200, r.text
    return r.json()


def test_trust_level_column_is_respected_and_reporter_is_stored(api):
    tag = new_tag()
    rows = good_rows(tag, n=2)
    rows[0].update(trust_level="employee_reported", reporter="Neha")
    report = upload_v2(api, rows)
    assert_report_adds_up(report, 2)
    assert report["saved"] == 2, report
    _, items = list_all(api, source=f"qa_{tag}")
    by_id = {i["source_record_id"]: i for i in items}
    assert by_id[f"{tag}-0"]["trust_level"] == "employee_reported"
    assert by_id[f"{tag}-0"]["reporter_id"] == "Neha"
    assert by_id[f"{tag}-1"]["trust_level"] == "official", "blank trust_level must default to official"


def test_an_invalid_trust_level_fails_the_row_instead_of_guessing(api):
    tag = new_tag()
    rows = good_rows(tag, n=2)
    rows[0]["trust_level"] = "verified"          # not allowed: only official | employee_reported
    report = upload_v2(api, rows)
    assert_report_adds_up(report, 2)
    assert report["failed"] == 1 and report["saved"] == 1, report
    assert any("trust" in e["reason"].lower() for e in report["errors"]), report["errors"]
