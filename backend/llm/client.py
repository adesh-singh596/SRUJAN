import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-3.5-flash-lite" # check AI Studio if you get a 404


class LLMUnavailable(Exception):
    """Raised when the LLM is disabled, unconfigured, unreachable, or returns invalid data."""


def _is_llm_enabled() -> bool:
    """Return True unless LLM_ENABLED is explicitly set to a falsey value."""
    raw = os.getenv("LLM_ENABLED", "true").strip().lower()
    return raw not in {"false", "0", "no", "off"}


def _get_timeout() -> float:
    """Read LLM_TIMEOUT from the environment, defaulting to 30 seconds."""
    raw = os.getenv("LLM_TIMEOUT", "30").strip()
    try:
        timeout = float(raw)
        return timeout if timeout > 0 else 30.0
    except ValueError:
        return 30.0


def generate(system: str, prompt: str, max_tokens: int = 2048) -> str:
    """Send a prompt to the Gemini API and return the concatenated reply text."""
    if not _is_llm_enabled():
        raise LLMUnavailable("LLM is disabled via LLM_ENABLED.")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise LLMUnavailable("GEMINI_API_KEY is not set.")

    model = os.getenv("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    timeout = _get_timeout()

    payload = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": 0.2,
            "responseMimeType": "application/json",  # ask for JSON-only output
        },
    }
    body = json.dumps(payload).encode("utf-8")

    request = Request(
        f"{GEMINI_BASE_URL}/{model}:generateContent",
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
    )

    try:
        with urlopen(request, timeout=timeout) as response:
            raw_body = response.read().decode("utf-8")
    except HTTPError as exc:
        # Google puts a helpful message in the error body; include a short piece of it.
        detail = exc.read().decode("utf-8", errors="ignore")[:300]
        raise LLMUnavailable(f"LLM HTTP error: {exc.code} {exc.reason} {detail}") from exc
    except URLError as exc:
        raise LLMUnavailable(f"LLM network error: {exc.reason}") from exc
    except TimeoutError as exc:
        raise LLMUnavailable("LLM request timed out.") from exc

    try:
        data = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise LLMUnavailable(f"LLM returned invalid JSON: {exc}") from exc

    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        # Usually means the request was blocked by a safety filter.
        raise LLMUnavailable("LLM response contained no candidates.")

    content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        raise LLMUnavailable("LLM response missing 'parts' list.")

    texts = [p.get("text", "") for p in parts if isinstance(p, dict)]
    result = "".join(texts).strip()
    if not result:
        raise LLMUnavailable("LLM response contained no text.")

    return result