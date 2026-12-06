"""Colors, badge CSS, and page styling for the SRUJAN POC dashboard."""

from html import escape

import streamlit as st

COLORS = {
    "primary": "#1D4ED8",
    "official_bg": "#DBEAFE",
    "official_fg": "#1E40AF",
    "informal_bg": "#FEF3C7",
    "informal_fg": "#92400E",
    "signal_bg": "#DCFCE7",
    "signal_fg": "#166534",
    "advisory_bg": "#EDE9FE",
    "advisory_fg": "#5B21B6",
    "tag_bg": "#E2E8F0",
    "tag_fg": "#334155",
    "card_bg": "#F8FAFC",
    "card_border": "#E2E8F0",
    "muted": "#475569",
    "ok": "#16A34A",
    "error": "#DC2626",
}


def apply_page_style() -> None:
    """Inject clean CSS for cards, badges, and API status dots."""
    st.markdown(
        f"""
        <style>
        .srujan-subtitle {{
            color: {COLORS["muted"]};
            font-size: 1.05rem;
            margin-top: -0.5rem;
            margin-bottom: 1.25rem;
        }}
        .srujan-card {{
            background-color: {COLORS["card_bg"]};
            border: 1px solid {COLORS["card_border"]};
            border-radius: 10px;
            padding: 1rem 1.25rem;
            margin-top: 0.75rem;
            margin-bottom: 0.75rem;
        }}
        .srujan-badge {{
            display: inline-block;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            margin-right: 0.4rem;
        }}
        .badge-official {{
            background-color: {COLORS["official_bg"]};
            color: {COLORS["official_fg"]};
        }}
        .badge-informal {{
            background-color: {COLORS["informal_bg"]};
            color: {COLORS["informal_fg"]};
        }}
        .badge-signal {{
            background-color: {COLORS["signal_bg"]};
            color: {COLORS["signal_fg"]};
        }}
        .badge-advisory {{
            background-color: {COLORS["advisory_bg"]};
            color: {COLORS["advisory_fg"]};
        }}
        .srujan-evidence-tag {{
            display: inline-block;
            background-color: {COLORS["tag_bg"]};
            color: {COLORS["tag_fg"]};
            border-radius: 6px;
            padding: 0.1rem 0.45rem;
            font-size: 0.78rem;
            font-weight: 600;
            margin-left: 0.3rem;
        }}
        .status-row {{
            display: flex;
            align-items: center;
            gap: 0.5rem;
            font-weight: 600;
            margin-bottom: 0.75rem;
        }}
        .status-dot {{
            width: 10px;
            height: 10px;
            border-radius: 50%;
            display: inline-block;
        }}
        .dot-ok {{
            background-color: {COLORS["ok"]};
        }}
        .dot-error {{
            background-color: {COLORS["error"]};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def status_indicator_html(connected: bool) -> str:
    """Return HTML for the sidebar API connection dot and label."""
    if connected:
        return (
            '<div class="status-row">'
            '<span class="status-dot dot-ok"></span>'
            "<span>API connected</span>"
            "</div>"
        )
    return (
        '<div class="status-row">'
        '<span class="status-dot dot-error"></span>'
        "<span>API not reachable</span>"
        "</div>"
    )


def badge_html(label: str, kind: str = "official") -> str:
    """Return HTML for a pill badge ('official', 'informal', 'signal', or 'advisory')."""
    css_class = {
        "official": "badge-official",
        "informal": "badge-informal",
        "signal": "badge-signal",
        "advisory": "badge-advisory",
    }.get(kind, "badge-official")
    return f'<span class="srujan-badge {css_class}">{escape(label)}</span>'


def evidence_tags_html(evidence_ids: list[int]) -> str:
    """Return HTML for inline evidence ID tags like #12."""
    return "".join(
        f'<span class="srujan-evidence-tag">#{escape(str(eid))}</span>'
        for eid in evidence_ids
    )

