import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
RETRY_CODES = {429, 500, 502, 503, 504}   # busy or temporary errors worth retrying
RETRY_DELAYS = (1.0, 3.0)                 # wait before retry 1 and retry 2


class LLMUnavailable(Exception):
    """Raised when the LLM is disabled, unconfigured, unreachable, or returns invalid data."""

    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code   # HTTP status when there is one


def _is_llm_enabled() -> bool:
    raw = os.getenv("LLM_ENABLED", "true").strip().lower()
    return raw not in {"false", "0", "no", "off"}


def _get_timeout() -> float:
    raw = os.getenv("LLM_TIMEOUT", "30").strip()
    try:
        timeout = float(raw)
        return timeout if timeout > 0 else 30.0
    except ValueError:
        return 30.0


def _call_model(model: str, body: bytes, api_key: str, timeout: float) -> str:
    """One HTTP call to one model. Returns the raw response body."""
    request = Request(
        f"{GEMINI_BASE_URL}/{model}:generateContent",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8")
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="ignore")[:300]
        raise LLMUnavailable(
            f"LLM HTTP error: {exc.code} {exc.reason} {detail}", code=exc.code
        ) from exc
    except URLError as exc:
        raise LLMUnavailable(f"LLM network error: {exc.reason}") from exc
    except TimeoutError as exc:
        raise LLMUnavailable("LLM request timed out.") from exc


def generate(system: str, prompt: str, max_tokens: int = 2048) -> str:
    """Send a prompt to Gemini and return the reply text. Retries busy errors."""
    if not _is_llm_enabled():
        raise LLMUnavailable("LLM is disabled via LLM_ENABLED.")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise LLMUnavailable("GEMINI_API_KEY is not set.")

    primary = os.getenv("LLM_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    fallback = os.getenv("LLM_FALLBACK_MODEL", "").strip()
    models = [primary] + ([fallback] if fallback and fallback != primary else [])
    timeout = _get_timeout()

    body = json.dumps({
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": 0.2,
            "responseMimeType": "application/json",
        },
    }).encode("utf-8")

    raw_body = None
    last_error: LLMUnavailable | None = None
    for model in models:
        for attempt in range(len(RETRY_DELAYS) + 1):
            try:
                raw_body = _call_model(model, body, api_key, timeout)
                break
            except LLMUnavailable as exc:
                last_error = exc
                busy = exc.code in RETRY_CODES
                if busy and attempt < len(RETRY_DELAYS):
                    time.sleep(RETRY_DELAYS[attempt])   # wait, then retry same model
                    continue
                break                                    # give up on this model
        if raw_body is not None:
            break
    if raw_body is None:
        raise last_error or LLMUnavailable("LLM call failed.")

    try:
        data = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise LLMUnavailable(f"LLM returned invalid JSON: {exc}") from exc

    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        raise LLMUnavailable("LLM response contained no candidates.")

    content = candidates[0].get("content") if isinstance(candidates[0], dict) else None
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list):
        raise LLMUnavailable("LLM response missing 'parts' list.")

    result = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
    if not result:
        raise LLMUnavailable("LLM response contained no text.")
    return result