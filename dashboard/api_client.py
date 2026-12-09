"""HTTP client for the SRUJAN backend API.

This is the only file in dashboard/ that makes network requests.
Every function returns (ok, data_or_error_message) and never raises.
"""

import os
from typing import Any
from urllib.parse import quote

import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT_SECONDS = 10


def _extract_error_message(response: requests.Response) -> str:
    """Turn an HTTP error response into a plain-English message."""
    try:
        payload = response.json()
    except ValueError:
        text = response.text.strip()
        return text or f"Request failed with status {response.status_code}"

    if isinstance(payload, dict):
        message = str(payload.get("error") or payload.get("detail") or "Request failed")
        details = payload.get("details")
        if isinstance(details, list) and details:
            first = details[0]
            if isinstance(first, dict) and first.get("message"):
                return f"{message}: {first['message']}"
            return f"{message}: {first}"
        return message

    return f"Request failed with status {response.status_code}"


def _request(
    method: str,
    path: str,
    timeout: int = REQUEST_TIMEOUT_SECONDS,
    **kwargs: Any,
) -> tuple[bool, Any]:
    """Send one HTTP request with timeout and friendly error handling."""
    url = f"{API_URL}{path}"
    try:
        response = requests.request(
            method=method,
            url=url,
            timeout=timeout,
            **kwargs,
        )
    except requests.ConnectionError:
        return False, f"Could not connect to the API at {API_URL}."
    except requests.Timeout:
        return False, f"The API at {API_URL} timed out after {timeout}s."
    except requests.RequestException as exc:
        return False, f"Network error while calling the API: {exc}"

    if response.status_code >= 400:
        return False, _extract_error_message(response)

    try:
        return True, response.json()
    except ValueError:
        return False, "The API returned a non-JSON response."


def check_health() -> tuple[bool, Any]:
    """Check whether the backend API is reachable."""
    return _request("GET", "/")


def reset_demo() -> tuple[bool, Any]:
    """Reset the database to the demo dataset."""
    return _request("POST", "/demo/reset")


def get_feedback(
    source: str = "",
    category: str = "",
    sentiment: str = "",
    theme: str = "",
    trust_level: str = "",
    date_from: str = "",
    date_to: str = "",
    limit: int = 50,
    offset: int = 0,
) -> tuple[bool, Any]:
    """Fetch filtered feedback records with pagination."""
    params: dict[str, Any] = {"limit": limit, "offset": offset}
    for key, value in (
        ("source", source),
        ("category", category),
        ("sentiment", sentiment),
        ("theme", theme),
        ("trust_level", trust_level),
        ("date_from", date_from),
        ("date_to", date_to),
    ):
        if value:
            params[key] = value
    return _request("GET", "/feedback", params=params)


def submit_informal(
    text: str,
    product_area: str = "",
    customer: str = "",
    reporter: str = "",
    anonymous: bool = False,
) -> tuple[bool, Any]:
    """Submit one informal feedback note."""
    payload: dict[str, Any] = {
        "text": text,
        "anonymous": anonymous,
    }
    if product_area.strip():
        payload["product_area"] = product_area.strip()
    if customer.strip():
        payload["customer"] = customer.strip()
    if reporter.strip() and not anonymous:
        payload["reporter"] = reporter.strip()

    url = f"{API_URL}/feedback/informal"
    try:
        response = requests.post(
            url,
            json=payload,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.ConnectionError:
        return False, f"Could not connect to the API at {API_URL}."
    except requests.Timeout:
        return False, f"The API at {API_URL} timed out after {REQUEST_TIMEOUT_SECONDS}s."
    except requests.RequestException as exc:
        return False, f"Network error while calling the API: {exc}"

    if response.status_code == 409:
        return False, "This note was already submitted"
    if response.status_code >= 400:
        return False, _extract_error_message(response)

    try:
        return True, response.json()
    except ValueError:
        return False, "The API returned a non-JSON response."


def import_csv(file_name: str, file_bytes: bytes) -> tuple[bool, Any]:
    """Upload a CSV file for batch import."""
    files = {"file": (file_name, file_bytes, "text/csv")}
    return _request("POST", "/import/csv", files=files)


def get_themes(include_uncertain: bool = False) -> tuple[bool, Any]:
    """Fetch aggregated theme counts, reporter counts, and daily trends."""
    params = {"include_uncertain": "true" if include_uncertain else "false"}
    return _request("GET", "/themes", params=params)


def get_theme_records(
    theme: str,
    limit: int = 50,
    offset: int = 0,
) -> tuple[bool, Any]:
    """Fetch evidence records linked to one theme."""
    params = {"limit": limit, "offset": offset}
    return _request("GET", f"/themes/{theme}/records", params=params)


def get_customers() -> tuple[bool, Any]:
    """Fetch distinct normalized customers and their record counts."""
    return _request("GET", "/customers")


def get_customer_insight(customer: str) -> tuple[bool, Any]:
    """Fetch AI/rules-based insights for one customer (40s timeout for LLM calls)."""
    encoded_customer = quote(customer, safe="")
    return _request("GET", f"/customers/{encoded_customer}/insights", timeout=40)


def ask_customer(
    customer: str,
    question: str,
    history: list[dict[str, str]],
    insight: dict[str, Any] | None = None,
    scope: str = "open",
) -> tuple[bool, Any]:
    """Send a follow-up question about one customer (40s timeout for LLM calls)."""
    encoded_customer = quote(customer, safe="")
    payload: dict[str, Any] = {
        "question": question,
        "history": history,
        "scope": scope,
    }
    if insight is not None:
        payload["insight"] = insight
    return _request("POST", f"/customers/{encoded_customer}/chat", json=payload, timeout=40)


def get_records_by_ids(ids: list[int]) -> tuple[bool, Any]:
    """Fetch feedback records matching the given feedback_id list via GET /feedback."""
    target_ids = set(ids)
    if not target_ids:
        return True, []

    matched: list[dict[str, Any]] = []
    offset = 0
    page_limit = 200

    while True:
        ok, data = get_feedback(limit=page_limit, offset=offset)
        if not ok:
            return False, data

        items = data.get("items", [])
        total = data.get("total", 0)
        for item in items:
            if item.get("feedback_id") in target_ids:
                matched.append(item)

        offset += len(items)
        if not items or offset >= total or len(matched) >= len(target_ids):
            break

    return True, matched

