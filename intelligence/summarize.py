"""Pure, offline theme summarization built strictly from linked feedback records."""

from collections import Counter
import csv
from pathlib import Path
import re
import sys
from typing import Any

_MAX_QUOTE_CHARS = 100
_MAX_SUMMARY_CHARS = 900
_CITED_ID_PATTERN = re.compile(r"#[A-Za-z0-9_-]+")

_ADVISORY_ACTIONS: dict[str, str] = {
    "bug": "investigate and try to reproduce the reported issue",
    "complaint": "review the affected process and consider following up with customers",
    "feature_request": "review for the product roadmap",
    "suggestion": "review the suggestions with the product team",
    "question": "check whether documentation or in-app help needs improving",
    "praise": "note what works well and share it with the team",
}
_DEFAULT_ACTION = "review these records manually before deciding"


def _is_official(record: dict[str, Any]) -> bool:
    """Return True only when trust_level is explicitly 'official'."""
    trust = record.get("trust_level")
    return isinstance(trust, str) and trust.strip().lower() == "official"


def _count_sources_and_reporters(
    records: list[dict[str, Any]],
) -> tuple[int, int, int, int]:
    """Return (official_count, employee_count, independent_reporters, anonymous_count)."""
    official_count = 0
    employee_count = 0
    reporters: set[str] = set()
    anonymous_count = 0

    for record in records:
        if _is_official(record):
            official_count += 1
            continue

        employee_count += 1
        raw_reporter = record.get("reporter_id")
        if raw_reporter is None:
            continue
        reporter = str(raw_reporter).strip()
        if not reporter:
            continue
        if reporter.lower() == "anonymous":
            anonymous_count += 1
        else:
            reporters.add(reporter)

    return official_count, employee_count, len(reporters), anonymous_count


def _most_common_label(
    records: list[dict[str, Any]], field: str
) -> tuple[str, int, bool]:
    """Return (top_label, count, is_tied) for a label field, ignoring 'uncertain' if possible."""
    all_counts: Counter[str] = Counter()
    certain_counts: Counter[str] = Counter()

    for record in records:
        raw = record.get(field)
        label = raw.strip() if isinstance(raw, str) and raw.strip() else "uncertain"
        all_counts[label] += 1
        if label != "uncertain":
            certain_counts[label] += 1

    pool = certain_counts if certain_counts else all_counts
    max_count = max(pool.values())
    top_candidates = sorted(lbl for lbl, cnt in pool.items() if cnt == max_count)
    return top_candidates[0], max_count, len(top_candidates) > 1


def _describe_evidence_strength(total: int, independent_reporters: int) -> str:
    """Return a cautious evidence-strength phrase based on record and reporter counts."""
    if total < 3:
        strength = "limited evidence"
    elif total < 5:
        # Never describe fewer than 5 records as widespread.
        strength = "moderate evidence"
    else:
        strength = "broader evidence"

    if independent_reporters >= 3:
        return f"{strength}; strong signal from independent reporters"
    return strength


def _record_citation(record: dict[str, Any], position: int) -> str:
    """Return '#id' when feedback_id is present, otherwise 'row N'."""
    raw_id = record.get("feedback_id")
    if raw_id is not None:
        cleaned = str(raw_id).strip()
        if cleaned:
            return f"#{cleaned}"
    return f"row {position}"


def _safe_confidence(record: dict[str, Any]) -> float:
    """Extract numeric confidence safely, defaulting to 0.0."""
    raw = record.get("confidence")
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    if isinstance(raw, str):
        try:
            return float(raw)
        except ValueError:
            return 0.0
    return 0.0


def _truncate_verbatim(text: str, max_len: int = _MAX_QUOTE_CHARS) -> tuple[str, bool]:
    """Return (verbatim_slice, was_cut) cut at a word boundary within max_len chars."""
    if len(text) <= max_len:
        return text, False

    candidate = text[:max_len]
    if not text[max_len].isspace():
        last_space = candidate.rfind(" ")
        if last_space > 0:
            candidate = candidate[:last_space]
    return candidate, True


def _select_representative_records(
    records: list[dict[str, Any]], top_category: str, max_items: int = 3
) -> list[tuple[int, dict[str, Any]]]:
    """Pick 2 or 3 records (1 if only 1 exists), preferring official + employee_reported."""
    indexed = list(enumerate(records, start=1))

    def rank_key(item: tuple[int, dict[str, Any]]) -> tuple[int, float, int, int]:
        pos, rec = item
        raw_cat = rec.get("category")
        cat_match = 1 if (isinstance(raw_cat, str) and raw_cat.strip() == top_category) else 0
        conf = _safe_confidence(rec)
        raw_text = rec.get("text")
        has_text = 1 if (isinstance(raw_text, str) and raw_text.strip()) else 0
        return (cat_match, conf, has_text, -pos)

    official = sorted(
        (item for item in indexed if _is_official(item[1])),
        key=rank_key,
        reverse=True,
    )
    employee = sorted(
        (item for item in indexed if not _is_official(item[1])),
        key=rank_key,
        reverse=True,
    )

    chosen: list[tuple[int, dict[str, Any]]] = []
    chosen_positions: set[int] = set()

    if official and employee:
        chosen.append(official[0])
        chosen_positions.add(official[0][0])
        chosen.append(employee[0])
        chosen_positions.add(employee[0][0])

    remaining = sorted(
        (item for item in indexed if item[0] not in chosen_positions),
        key=rank_key,
        reverse=True,
    )
    for item in remaining:
        if len(chosen) >= min(max_items, len(records)):
            break
        chosen.append(item)

    return chosen


def _format_representative_lines(
    chosen: list[tuple[int, dict[str, Any]]]
) -> tuple[str, list[str]]:
    """Format the citation header and per-record quote lines using verbatim text only."""
    citations = [_record_citation(rec, pos) for pos, rec in chosen]
    header = f"Representative records (see {', '.join(citations)}):"

    lines: list[str] = []
    for pos, rec in chosen:
        cite = _record_citation(rec, pos)
        raw_text = rec.get("text")
        if isinstance(raw_text, str) and raw_text.strip():
            snippet, was_cut = _truncate_verbatim(raw_text)
            quote = f'"{snippet}"...' if was_cut else f'"{snippet}"'
            lines.append(f"- {quote} ({cite})")
        else:
            lines.append(f"- ({cite}, no text)")
    return header, lines


def get_cited_ids(summary: str) -> set[str]:
    """Return the set of '#id' citations found in a summary string."""
    if not isinstance(summary, str) or not summary:
        return set()
    return set(_CITED_ID_PATTERN.findall(summary))


def summarize_theme(records: list[dict[str, Any]] | None) -> str:
    """Build a short, strictly grounded plain-text summary for one theme's records."""
    if not records:
        return "No records for this theme."

    valid_records = [r if isinstance(r, dict) else {} for r in records]
    total = len(valid_records)
    official_count, employee_count, indep_reporters, anon_count = (
        _count_sources_and_reporters(valid_records)
    )

    top_cat, cat_count, cat_tied = _most_common_label(valid_records, "category")
    top_sent, sent_count, sent_tied = _most_common_label(valid_records, "sentiment")

    record_noun = "record" if total == 1 else "records"
    reporter_noun = "reporter" if indep_reporters == 1 else "reporters"
    reporter_line = f"{indep_reporters} independent employee {reporter_noun}"
    if anon_count > 0:
        anon_noun = "report" if anon_count == 1 else "reports"
        reporter_line += f", plus {anon_count} anonymous {anon_noun}"

    cat_text = f"{top_cat} ({cat_count}, tied)" if cat_tied else f"{top_cat} ({cat_count})"
    sent_text = f"{top_sent} ({sent_count}, tied)" if sent_tied else f"{top_sent} ({sent_count})"
    strength_text = _describe_evidence_strength(total, indep_reporters)

    action = _ADVISORY_ACTIONS.get(top_cat, _DEFAULT_ACTION)
    action_line = f"Suggested action (advisory, needs human review): {action}"

    base_lines = [
        f"{total} {record_noun} ({official_count} official, {employee_count} employee_reported (unverified); {reporter_line}).",
        f"Most common category: {cat_text}; most common sentiment: {sent_text}.",
        f"Evidence strength: {strength_text}.",
    ]

    # Pick 2 or 3 representative records while keeping the whole summary within ~900 chars.
    chosen = _select_representative_records(valid_records, top_cat, max_items=3)
    rep_header, rep_lines = _format_representative_lines(chosen)
    full_text = "\n".join(base_lines + [rep_header, *rep_lines, action_line])

    if len(full_text) > _MAX_SUMMARY_CHARS and len(chosen) > 2:
        chosen = chosen[:2]
        rep_header, rep_lines = _format_representative_lines(chosen)
        full_text = "\n".join(base_lines + [rep_header, *rep_lines, action_line])

    return full_text


def _all_cited_ids_exist(summary: str, records: list[dict[str, Any]] | None) -> bool:
    """Return True if every '#id' cited in summary exists in the input records."""
    valid_ids = {
        f"#{str(rec['feedback_id']).strip()}"
        for rec in (records or [])
        if isinstance(rec, dict)
        and rec.get("feedback_id") is not None
        and str(rec.get("feedback_id")).strip() != ""
    }
    return get_cited_ids(summary).issubset(valid_ids)


def _run_self_test() -> None:
    """Run and print self-test cases verifying grounding and citation integrity."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    sample_six: list[dict[str, Any]] = [
        {
            "feedback_id": 12,
            "text": "App hangs on the checkout screen whenever I apply a UPI coupon code",
            "source": "app_review",
            "trust_level": "official",
            "reporter_id": None,
            "category": "bug",
            "sentiment": "negative",
            "confidence": 0.91,
            "theme": "app_performance",
        },
        {
            "feedback_id": 19,
            "text": "Customer told support the app froze right after tapping Pay Now at checkout",
            "source": "informal_note",
            "trust_level": "employee_reported",
            "reporter_id": "emp_riya",
            "category": "bug",
            "sentiment": "negative",
            "confidence": 0.85,
            "theme": "app_performance",
        },
        {
            "feedback_id": 24,
            "text": "Restaurant partner mentioned riders cannot mark orders ready when the screen locks up",
            "source": "informal_note",
            "trust_level": "employee_reported",
            "reporter_id": "emp_arjun",
            "category": "bug",
            "sentiment": "negative",
            "confidence": 0.80,
            "theme": "app_performance",
        },
        {
            "feedback_id": 31,
            "text": "Delivery partner said the app keeps logging him out between two back-to-back trips in peak evening hours",
            "source": "informal_note",
            "trust_level": "employee_reported",
            "reporter_id": "emp_neha",
            "category": "bug",
            "sentiment": "negative",
            "confidence": 0.78,
            "theme": "app_performance",
        },
        {
            "feedback_id": 38,
            "text": "App is slow to load restaurant menus after the update",
            "source": "survey",
            "trust_level": "official",
            "reporter_id": None,
            "category": "complaint",
            "sentiment": "negative",
            "confidence": 0.77,
            "theme": "app_performance",
        },
        {
            "feedback_id": 45,
            "text": "Phone caller reported the order status page went blank",
            "source": "informal_note",
            "trust_level": "employee_reported",
            "reporter_id": "anonymous",
            "category": "bug",
            "sentiment": "neutral",
            "confidence": 0.72,
            "theme": "app_performance",
        },
    ]

    cases: list[tuple[str, list[dict[str, Any]] | None]] = [
        ("Case (a): 6 mixed records (3 employee reporters + 1 anonymous)", sample_six),
        (
            "Case (b): Same 6 records + 1 record with missing keys and None text",
            sample_six
            + [
                {
                    "trust_level": "official",
                    "text": None,
                    "category": "bug",
                    "confidence": 0.99,
                }
            ],
        ),
        ("Case (c): 2 records (limited evidence)", sample_six[:2]),
        ("Case (d): 1 record (limited evidence)", sample_six[:1]),
        ("Case (e1): empty list", []),
        ("Case (e2): None", None),
    ]

    for label, records in cases:
        print("=" * 72)
        print(label)
        print("-" * 72)
        summary = summarize_theme(records)
        print(summary)
        print(f"all cited IDs exist: {_all_cited_ids_exist(summary, records)}")
        print()

    # Case (f): Optional read-only check on sample_data/demo_feedback.csv.
    print("=" * 72)
    print("Case (f): sample_data/demo_feedback.csv (first 8 rows)")
    print("-" * 72)
    csv_path = Path(__file__).resolve().parent.parent / "sample_data" / "demo_feedback.csv"
    needed_cols = {"text", "trust_level"}
    if not csv_path.exists():
        print(f"Skipped: {csv_path} not found.")
        return

    with csv_path.open(mode="r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames or not needed_cols.issubset(set(reader.fieldnames)):
            print("Skipped: demo_feedback.csv is missing required columns.")
            return

        demo_records: list[dict[str, Any]] = []
        for idx, row in enumerate(reader, start=1):
            demo_records.append(
                {
                    "feedback_id": idx,
                    "text": row.get("text"),
                    "source": row.get("source"),
                    "trust_level": row.get("trust_level"),
                    "reporter_id": row.get("reporter"),
                    "created_at": row.get("created_at"),
                    "product_area": row.get("product_area"),
                    "customer": row.get("customer"),
                }
            )
            if len(demo_records) >= 8:
                break

    summary_f = summarize_theme(demo_records)
    print(summary_f)
    print(f"all cited IDs exist: {_all_cited_ids_exist(summary_f, demo_records)}")


if __name__ == "__main__":
    _run_self_test()
