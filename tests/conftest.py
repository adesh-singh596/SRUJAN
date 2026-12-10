"""
pytest setup. Owner: Member D.

How the tests find the API: they read the API_URL environment variable
(default http://127.0.0.1:8000). Start the backend first, then run:  pytest tests -v
If the API is not running, the API tests are SKIPPED (not failed) and say why.
"""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).parent))  # lets test files do: from helpers import ...
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # repo root, so tests can do: from intelligence.analyze import analyze
from helpers import API_URL, Api  # noqa: E402


@pytest.fixture(scope="session")
def taxonomy_ids():
    """Theme ids from sample_data/taxonomy.json."""
    import json
    from helpers import SAMPLE_DIR
    data = json.loads((SAMPLE_DIR / "taxonomy.json").read_text(encoding="utf-8"))
    return {t["id"] for t in data["themes"]}


@pytest.fixture(scope="session")
def api():
    """A client for the running API. Skips the test if nothing is listening."""
    try:
        requests.get(API_URL + "/feedback", params={"limit": 1}, timeout=5)
    except requests.exceptions.RequestException:
        pytest.skip(f"API is not reachable at {API_URL}. Start the backend first (see README.md).")
    return Api()
