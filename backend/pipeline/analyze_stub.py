from pathlib import Path
import sys

# TEMPORARY STUB: Used only until Member B creates intelligence/analyze.py.
# TODO: Remove this temporary stub once Member B's intelligence/analyze.py is available.
STUB_ANALYSIS_VERSION = "stub-0"


def _stub_analyze(text: str) -> dict:
    """TEMPORARY fallback analysis returning 'uncertain' labels."""
    # TODO: Remove this temporary stub once Member B's analyze() is available.
    return {
        "category": "uncertain",
        "sentiment": "uncertain",
        "confidence": 0.0,
        "theme": "uncertain",
    }


def run_analysis(text: str) -> tuple[dict, str]:
    """Call analyze() from intelligence/analyze.py, or fall back to the temporary stub.

    Returns (analysis_result_dict, analysis_version).
    """
    # Make sure the project root is on sys.path so intelligence/ can be imported
    # even when uvicorn is started from inside backend/.
    project_root = str(Path(__file__).resolve().parent.parent.parent)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)

    try:
        from intelligence.analyze import analyze  # type: ignore
    except ImportError:
        return _stub_analyze(text), STUB_ANALYSIS_VERSION

    result = analyze(text)
    version = str(result.get("analysis_version", "v1"))
    return result, version

