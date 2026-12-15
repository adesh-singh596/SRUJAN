"""
Shared helpers for the QA tests. Owner: Member D.

The API tests are BLACK-BOX: they only talk to the running API (Contract 3 in the project brief).
They never import backend/ or intelligence/ code, so they keep working however Member A names things.
"""
import csv
import hashlib
import io
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

import requests

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000").rstrip("/")
REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = REPO_ROOT / "sample_data"

CSV_COLUMNS = ["text", "created_at", "source", "customer", "product_area", "source_record_id"]
# The team's CSV also accepts two extra optional columns (see backend/pipeline/process.py):
CSV_COLUMNS_V2 = CSV_COLUMNS + ["trust_level", "reporter"]
CATEGORIES = {"bug", "feature_request", "complaint", "suggestion", "praise", "question", "uncertain"}
SENTIMENTS = {"positive", "neutral", "negative", "uncertain"}
TRUST_LEVELS = {"official", "employee_reported"}


class Api:
    """Tiny client. Every call has a timeout so a hung server fails the test instead of freezing it."""

    def __init__(self, base=API_URL):
        self.base = base

    def get(self, path, **params):
        return requests.get(self.base + path, params=params, timeout=15)

    def post_json(self, path, payload):
        return requests.post(self.base + path, json=payload, timeout=15)

    def post(self, path):
        return requests.post(self.base + path, timeout=60)

    def upload_csv(self, data: bytes, filename="qa.csv"):
        return requests.post(self.base + "/import/csv", files={"file": (filename, data, "text/csv")}, timeout=60)


def new_tag():
    """A short unique string so every test works with its own data and never clashes with other tests."""
    return uuid.uuid4().hex[:10]


def make_csv(rows, columns=CSV_COLUMNS) -> bytes:
    """rows: list of dicts. Missing keys become empty cells. Returns UTF-8 CSV bytes (no BOM)."""
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({c: r.get(c, "") for c in columns})
    return buf.getvalue().encode("utf-8")


def good_rows(tag, n=3, source=None, date="2026-03-01T10:00:00Z"):
    """n valid, unique rows. They all share one unique source so tests can count them with ?source=..."""
    source = source or f"qa_{tag}"
    return [
        {"text": f"Checkout is very slow today, test {tag} number {i}", "created_at": date,
         "source": source, "source_record_id": f"{tag}-{i}"}
        for i in range(n)
    ]


def dedupe_key(source, source_record_id, text, created_at_date, reporter=""):
    """
    Reference copy of the brief's DEDUPE RULE (v2). Used only to predict counts, never to test the backend's hash.
      informal notes : source + reporter + lowercased text + date   (same person, same note, same day)
      other sources  : source + source_record_id if there is one, else lowercased text + date + source
    """
    source = (source or "").strip()
    text = (text or "").strip().lower()
    if source == "informal":
        basis = f"{source}|{(reporter or '').strip()}|{text}|{created_at_date}"
    elif (source_record_id or "").strip():
        basis = f"{source}|{source_record_id.strip()}"
    else:
        basis = f"{text}|{created_at_date}|{source}"
    return hashlib.sha256(basis.encode()).hexdigest()


def expected_load(csv_path):
    """
    Read a CSV the way the importer is SUPPOSED to and predict the result, without calling the API.
    Returns a dict: total, saved, duplicates, failed, informal_saved, failed_rows (spreadsheet row numbers).
    A row fails when: text is empty, trust_level is not official/employee_reported, or created_at is not a date.
    """
    from dateutil import parser as date_parser   # already installed: pandas needs it
    seen, out = set(), dict(total=0, saved=0, duplicates=0, failed=0, informal_saved=0, failed_rows=[])
    today = datetime.now().date().isoformat()
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for row_number, row in enumerate(csv.DictReader(f), start=2):   # header is row 1
            out["total"] += 1
            text = (row.get("text") or "").strip()
            trust = (row.get("trust_level") or "").strip() or "official"
            raw_date = (row.get("created_at") or "").strip()
            try:
                day = date_parser.parse(raw_date).date().isoformat() if raw_date else today
            except (ValueError, OverflowError):
                day = None
            if not text or trust not in TRUST_LEVELS or day is None:
                out["failed"] += 1
                out["failed_rows"].append(row_number)
                continue
            source = (row.get("source") or "").strip() or "csv_upload"
            key = dedupe_key(source, row.get("source_record_id"), text, day, row.get("reporter"))
            if key in seen:
                out["duplicates"] += 1
                continue
            seen.add(key)
            out["saved"] += 1
            if trust == "employee_reported":
                out["informal_saved"] += 1
    return out


def error_shape_ok(body):
    """Contract 3: errors always look like {"error": "message", "details": []}."""
    return isinstance(body, dict) and isinstance(body.get("error"), str) and isinstance(body.get("details"), list)


def assert_record(rec):
    """Checks one feedback record against Contract 1 (the table) as returned by the API."""
    assert isinstance(rec, dict), f"record is not an object: {rec!r}"
    required = ["feedback_id", "source", "trust_level", "created_at", "text", "category",
                "sentiment", "confidence", "theme", "analysis_version"]
    nullable = ["source_record_id", "reporter_id", "product_area", "customer"]
    missing = [k for k in required + nullable if k not in rec]
    assert not missing, f"record is missing fields {missing}: {rec}"
    assert isinstance(rec["feedback_id"], int)
    assert isinstance(rec["source"], str) and rec["source"]
    assert rec["trust_level"] in TRUST_LEVELS, rec["trust_level"]
    assert isinstance(rec["text"], str) and rec["text"].strip()
    assert rec["category"] in CATEGORIES, rec["category"]
    assert rec["sentiment"] in SENTIMENTS, rec["sentiment"]
    assert isinstance(rec["confidence"], (int, float)) and 0 <= rec["confidence"] <= 1, rec["confidence"]
    assert isinstance(rec["theme"], str) and rec["theme"], "theme must be a non-empty string ('uncertain' if unsure)"
    assert isinstance(rec["analysis_version"], str) and rec["analysis_version"]
    parse_iso(rec["created_at"])
    for k in nullable:
        assert rec[k] is None or isinstance(rec[k], str), f"{k} must be string or null"


def parse_iso(value):
    assert isinstance(value, str), f"created_at must be a string, got {value!r}"
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def list_all(api, **filters):
    """Fetch every page of GET /feedback for the given filters."""
    items, offset = [], 0
    while True:
        r = api.get("/feedback", limit=100, offset=offset, **filters)
        assert r.status_code == 200, r.text
        body = r.json()
        items.extend(body["items"])
        offset += 100
        if offset >= body["total"] or not body["items"]:
            return body["total"], items


def timed(fn, *args, **kwargs):
    start = time.perf_counter()
    result = fn(*args, **kwargs)
    return result, time.perf_counter() - start
