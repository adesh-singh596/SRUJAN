"""
D5: contract tests. Owner: Member D.
Run (backend must be running):   pytest tests/test_api_contract.py -v

Each test calls ONE endpoint from Contract 3 and checks the shape of the answer: the right keys, the right
types, the allowed values. They do not judge how good the analysis is (that is Member B's accuracy script).

Assumptions the tests make where the brief is silent (change them here if the lead decides otherwise):
  - date filters use YYYY-MM-DD:  ?date_from=2026-03-05
  - POST /feedback/informal answers 200 or 201
  - the upload form field is called "file"
"""
import pytest

from helpers import assert_record, error_shape_ok, good_rows, list_all, make_csv, new_tag, parse_iso, timed


# ---------------------------------------------------------------- POST /import/csv
def test_import_csv_report_shape(api):
    tag = new_tag()
    r = api.upload_csv(make_csv(good_rows(tag, n=2)))
    assert r.status_code == 200, r.text
    body = r.json()
    assert set(body) >= {"total", "saved", "duplicates", "failed", "errors"}
    assert all(isinstance(body[k], int) for k in ("total", "saved", "duplicates", "failed"))
    assert isinstance(body["errors"], list)


def test_import_csv_error_item_shape(api):
    tag = new_tag()
    rows = good_rows(tag, n=1) + [{"text": "", "source": f"qa_{tag}", "source_record_id": f"{tag}-x"}]
    body = api.upload_csv(make_csv(rows)).json()
    assert body["errors"], "a blank-text row must produce an entry in errors"
    for e in body["errors"]:
        assert isinstance(e["row"], int) and isinstance(e["reason"], str)


# ---------------------------------------------------------------- POST /feedback/informal
def informal(api, **overrides):
    payload = {"text": "Heard from a customer in Baner that checkout is very slow since the update.", "anonymous": False}
    payload.update(overrides)
    return api.post_json("/feedback/informal", payload)


def test_informal_returns_one_full_record(api):
    r = informal(api, text=f"Customer said the app keeps crashing, test {new_tag()}", product_area="App Performance", customer="Baner store")
    assert r.status_code in (200, 201), r.text
    rec = r.json()
    assert_record(rec)
    assert rec["trust_level"] == "employee_reported", "Rule 2: informal feedback is never mixed in as verified"
    assert rec["product_area"] == "App Performance"
    assert rec["customer"] == "Baner store"


def test_informal_anonymous_toggle_hides_the_reporter(api):
    rec = informal(api, text=f"Anonymous note about late delivery {new_tag()}", anonymous=True).json()
    assert rec["reporter_id"] == "anonymous"


def test_informal_accepts_an_explicit_date(api):
    rec = informal(api, text=f"Note from a visit last week {new_tag()}", created_at="2026-03-02T09:30:00Z").json()
    assert parse_iso(rec["created_at"]).strftime("%Y-%m-%d") == "2026-03-02"


def test_informal_note_without_a_date_gets_a_timestamp(api):
    rec = informal(api, text=f"Note without a date {new_tag()}").json()
    parse_iso(rec["created_at"])


@pytest.mark.parametrize("payload", [
    {"anonymous": False},                       # text missing
    {"text": "", "anonymous": False},           # text empty
    {"text": "    ", "anonymous": False},       # text only spaces
])
def test_informal_rejects_empty_text_with_the_standard_error(api, payload):
    r = api.post_json("/feedback/informal", payload)
    assert 400 <= r.status_code < 500, f"expected 4xx, got {r.status_code}: {r.text}"
    assert error_shape_ok(r.json()), r.text


def test_informal_note_shows_up_in_the_feedback_list(api):
    tag = new_tag()
    rec = informal(api, text=f"Please add a dark mode, a visitor asked {tag}").json()
    _, items = list_all(api, trust_level="employee_reported")
    assert rec["feedback_id"] in {i["feedback_id"] for i in items}


def test_informal_note_is_analysed_within_three_seconds(api):
    """Scope doc section 8: the visitor types a note and sees it analysed within 2 to 3 seconds."""
    r, seconds = timed(informal, api, text=f"Checkout takes forever to load since the update {new_tag()}")
    assert r.status_code in (200, 201)
    assert seconds < 3.0, f"took {seconds:.1f}s"


# ---------------------------------------------------------------- GET /feedback
def seed(api, n=5, **overrides):
    tag = new_tag()
    rows = [dict(r, **overrides) for r in good_rows(tag, n=n)]
    assert api.upload_csv(make_csv(rows)).json()["saved"] == n
    return tag


def test_feedback_list_shape(api):
    seed(api, 2)
    r = api.get("/feedback", limit=2)
    assert r.status_code == 200, r.text
    body = r.json()
    assert isinstance(body["total"], int) and isinstance(body["items"], list)
    assert len(body["items"]) <= 2
    for rec in body["items"]:
        assert_record(rec)


def test_feedback_pagination(api):
    tag = seed(api, 5)
    src = f"qa_{tag}"
    p1 = api.get("/feedback", source=src, limit=2, offset=0).json()
    p2 = api.get("/feedback", source=src, limit=2, offset=2).json()
    p3 = api.get("/feedback", source=src, limit=2, offset=4).json()
    assert p1["total"] == p2["total"] == p3["total"] == 5, "total is the full match count, not the page size"
    assert (len(p1["items"]), len(p2["items"]), len(p3["items"])) == (2, 2, 1)
    ids = [i["feedback_id"] for p in (p1, p2, p3) for i in p["items"]]
    assert len(set(ids)) == 5, "pages must not overlap"


def test_feedback_filter_by_source_and_trust_level(api):
    tag = seed(api, 3)
    src = f"qa_{tag}"
    assert api.get("/feedback", source=src, trust_level="official").json()["total"] == 3
    assert api.get("/feedback", source=src, trust_level="employee_reported").json()["total"] == 0


@pytest.mark.parametrize("field", ["category", "sentiment", "theme"])
def test_feedback_filter_by_analysis_label(api, field):
    """Pick the label of one saved record, filter by it, and check that every result really has it."""
    tag = seed(api, 3)
    _, items = list_all(api, source=f"qa_{tag}")
    value = items[0][field]
    body = api.get("/feedback", **{field: value, "limit": 50}).json()
    assert body["total"] >= 1 and body["items"]
    assert all(i[field] == value for i in body["items"]), f"filter {field}={value} returned other values"


def test_feedback_filter_by_date_range(api):
    tag = new_tag()
    rows = good_rows(tag, n=1, date="2026-03-01T10:00:00Z") + [
        dict(good_rows(tag + "b", n=1, source=f"qa_{tag}", date="2026-03-10T10:00:00Z")[0])]
    assert api.upload_csv(make_csv(rows)).json()["saved"] == 2
    src = f"qa_{tag}"
    only_late = api.get("/feedback", source=src, date_from="2026-03-05").json()
    only_early = api.get("/feedback", source=src, date_to="2026-03-05").json()
    assert only_late["total"] == 1 and only_early["total"] == 1
    assert parse_iso(only_late["items"][0]["created_at"]).day == 10
    assert parse_iso(only_early["items"][0]["created_at"]).day == 1


def test_feedback_filter_with_no_match_returns_an_empty_list_not_an_error(api):
    r = api.get("/feedback", source=f"does_not_exist_{new_tag()}")
    assert r.status_code == 200
    assert r.json() == {"total": 0, "items": []}


# ---------------------------------------------------------------- GET /themes
def test_themes_shape(api):
    seed(api, 2)
    r = api.get("/themes")
    assert r.status_code == 200, r.text
    themes = r.json()
    assert isinstance(themes, list) and themes
    for t in themes:
        assert isinstance(t["theme"], str) and t["theme"]
        for k in ("count", "official_count", "informal_count", "independent_reporters"):
            assert isinstance(t[k], int) and t[k] >= 0, (k, t)
        assert t["official_count"] + t["informal_count"] == t["count"], f"official + informal must equal count: {t}"
        assert isinstance(t["trend"], list)
        for point in t["trend"]:
            assert isinstance(point["date"], str) and isinstance(point["count"], int)
        assert "summary" in t and (t["summary"] is None or isinstance(t["summary"], str))


def test_themes_only_use_known_theme_names(api, taxonomy_ids):
    names = {t["theme"] for t in api.get("/themes").json()}
    unknown = names - taxonomy_ids - {"uncertain"}
    assert not unknown, f"themes not in sample_data/taxonomy.json: {unknown}"


# ---------------------------------------------------------------- GET /themes/{theme}/records
def test_theme_records_shape_and_count_match(api):
    seed(api, 2)
    themes = [t for t in api.get("/themes").json() if t["count"] > 0 and t["theme"] != "uncertain"]
    assert themes, "no theme with records"
    t = next((t for t in themes if t["count"] <= 200), themes[0])
    r = api.get(f"/themes/{t['theme']}/records", limit=200)   # the endpoint pages (default 50, max 200)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["theme"] == t["theme"]
    assert len(body["items"]) == min(t["count"], 200), "the evidence list must contain exactly the records that were counted"
    for rec in body["items"][:5]:
        assert_record(rec)
        assert rec["theme"] == t["theme"]


def test_theme_records_paging_does_not_lose_or_repeat_records(api):
    """Default page is 50. Walking the pages must give every record once (the dashboard relies on this)."""
    seed(api, 2)
    t = max(api.get("/themes").json(), key=lambda t: t["count"])
    seen, offset = [], 0
    while True:
        body = api.get(f"/themes/{t['theme']}/records", limit=25, offset=offset).json()
        if not body["items"]:
            break
        seen += [i["feedback_id"] for i in body["items"]]
        offset += 25
        if offset > 1000:
            break
    assert len(seen) == len(set(seen)) == t["count"], f"{len(seen)} ids over pages, {len(set(seen))} unique, theme count {t['count']}"


def test_theme_records_for_an_unknown_theme(api):
    r = api.get(f"/themes/no_such_theme_{new_tag()}/records")
    assert r.status_code < 500
    if r.status_code >= 400:
        assert error_shape_ok(r.json())
    else:
        assert r.json()["items"] == []


# ---------------------------------------------------------------- POST /demo/reset
def test_demo_reset_shape(api):
    r = api.post("/demo/reset")
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ok"
    assert isinstance(body["loaded"], int) and body["loaded"] > 0


# ---------------------------------------------------------------- errors always look the same
@pytest.mark.parametrize("make_request", [
    lambda api: api.get("/feedback", limit="not-a-number"),
    lambda api: api.get("/feedback", limit=-5),
    lambda api: api.get("/this/route/does/not/exist"),
    lambda api: api.post_json("/feedback/informal", {"text": ""}),
])
def test_errors_use_the_standard_shape(api, make_request):
    """Contract 3: errors always look like {"error": "message", "details": []} (FastAPI's default is {"detail": ...})."""
    r = make_request(api)
    assert 400 <= r.status_code < 500, f"expected 4xx, got {r.status_code}: {r.text}"
    assert error_shape_ok(r.json()), f"wrong error shape: {r.text}"



def test_informal_stores_the_reporter_name(api):
    rec = informal(api, text=f"Heard in the corridor: food arrived cold {new_tag()}", reporter="Rahul").json()
    assert rec["reporter_id"] == "Rahul"


def test_informal_anonymous_wins_over_a_reporter_name(api):
    """If the box 'keep me anonymous' is ticked the name must not be stored (privacy)."""
    rec = informal(api, text=f"Heard in the corridor: rider was rude {new_tag()}", reporter="Rahul", anonymous=True).json()
    assert rec["reporter_id"] == "anonymous"
