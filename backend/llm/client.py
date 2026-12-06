import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


class LLMUnavailable(Exception):
    """Raised when the LLM is disabled, unconfigured, unreachable, or returns invalid data."""


def _is_llm_enabled() -> bool:
    """Return True unless LLM_ENABLED is explicitly set to a falsey value."""
    raw = os.getenv("LLM_ENABLED", "true").strip().lower()
    return raw not in {"false", "0", "no", "off"}


def _get_timeout() -> float:
    """Read LLM_TIMEOUT from the environment, defaulting to 15 seconds."""
    raw = os.getenv("LLM_TIMEOUT", "15").strip()
    try:
        timeout = float(raw)
        return timeout if timeout > 0 else 15.0
    except ValueError:
        return 15.0


def generate(system: str, prompt: str, max_tokens: int = 900) -> str:
    """Send a prompt to Anthropic Messages API and return concatenated text blocks."""
    if not _is_llm_enabled():
        raise LLMUnavailable("LLM is disabled via LLM_ENABLED.")

    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if not api_key:
        raise LLMUnavailable("ANTHROPIC_API_KEY is not set.")

    model = os.getenv("LLM_MODEL", "claude-haiku-5-5").strip() or "claude-haiku-5-5"
    timeout = _get_timeout()

    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }
    body = json.dumps(payload).encode("utf-8")

    request = Request(
        ANTHROPIC_MESSAGES_URL,
        data=body,
        method="POST",
        headers={
            "content-type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        },
    )

    try:
        with urlopen(request, timeout=timeout) as response:
            raw_body = response.read().decode("utf-8")
    except HTTPError as exc:
        raise LLMUnavailable(f"LLM HTTP error: {exc.code} {exc.reason}") from exc
    except URLError as exc:
        raise LLMUnavailable(f"LLM network error: {exc.reason}") from exc
    except TimeoutError as exc:
        raise LLMUnavailable("LLM request timed out.") from exc

    try:
        data = json.loads(raw_body)
    except json.JSONDecodeError as exc:
        raise LLMUnavailable(f"LLM returned invalid JSON: {exc}") from exc

    content_blocks = data.get("content")
    if not isinstance(content_blocks, list):
        raise LLMUnavailable("LLM response missing 'content' list.")

    texts = [
        block.get("text", "")
        for block in content_blocks
        if isinstance(block, dict) and block.get("type") == "text"
    ]
    result = "".join(texts).strip()
    if not result:
        raise LLMUnavailable("LLM response contained no text blocks.")

    return result

