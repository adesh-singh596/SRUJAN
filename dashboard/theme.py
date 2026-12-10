"""Centralized dark-mode theme, CSS, badge helpers, and chart styling for SRUJAN."""

from datetime import datetime
from html import escape
from typing import Any

import pandas as pd
import streamlit as st

# ---------------------------------------------------------------------------
# Design tokens: edit these constants to restyle the entire dashboard at once.
# ---------------------------------------------------------------------------

FONT_STACK = (
    'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", '
    'Roboto, "Helvetica Neue", Arial, sans-serif'
)

COLORS = {
    # Surfaces & borders
    "bg_app": "#0B1020",
    "bg_sidebar": "#0E1528",
    "bg_card": "#141C30",
    "bg_card_hover": "#19233B",
    "bg_input": "#1B253B",
    "border": "#23304D",
    "border_subtle": "rgba(148, 163, 184, 0.16)",
    # Text
    "text_primary": "#E7ECF5",
    "text_secondary": "#B8C4D9",
    "text_muted": "#8B9BB5",
    # Primary accent (teal) + secondary accent (soft violet, used sparingly)
    "accent": "#19B9A8",
    "accent_bright": "#2DD4BF",
    "accent_hover": "#149D8E",
    "accent_soft": "rgba(25, 185, 168, 0.16)",
    "accent_text": "#042F2E",
    "violet": "#8B7CF6",
    "violet_soft": "rgba(139, 124, 246, 0.14)",
    "bar_muted": "#334155",
    # Trust badges (Official = green-ish, Employee-reported = amber)
    "official_bg": "rgba(34, 197, 94, 0.16)",
    "official_fg": "#4ADE80",
    "official_border": "rgba(74, 222, 128, 0.35)",
    "informal_bg": "rgba(245, 158, 11, 0.16)",
    "informal_fg": "#FBBF24",
    "informal_border": "rgba(251, 191, 36, 0.35)",
    "informal_chart": "#F59E0B",
    # Strong signal badge (eye-catching)
    "signal_bg": "rgba(20, 184, 166, 0.22)",
    "signal_fg": "#5EEAD4",
    "signal_border": "#2DD4BF",
    # Advisory & demo tags
    "advisory_bg": "rgba(148, 163, 184, 0.16)",
    "advisory_fg": "#E2E8F0",
    "advisory_border": "rgba(148, 163, 184, 0.35)",
    # Evidence tags (#12)
    "tag_bg": "rgba(30, 41, 59, 0.9)",
    "tag_fg": "#99F6E4",
    "tag_border": "rgba(45, 212, 191, 0.28)",
    # Sentiment subtle colours
    "sent_pos_bg": "rgba(34, 197, 94, 0.14)",
    "sent_pos_fg": "#4ADE80",
    "sent_neu_bg": "rgba(148, 163, 184, 0.14)",
    "sent_neu_fg": "#CBD5E1",
    "sent_neg_bg": "rgba(248, 113, 113, 0.14)",
    "sent_neg_fg": "#F87171",
    # Status indicators
    "ok_bg": "rgba(34, 197, 94, 0.14)",
    "ok_fg": "#4ADE80",
    "ok_border": "rgba(74, 222, 128, 0.35)",
    "error_bg": "rgba(248, 113, 113, 0.14)",
    "error_fg": "#F87171",
    "error_border": "rgba(248, 113, 113, 0.35)",
    # Charts
    "chart_grid": "rgba(148, 163, 184, 0.14)",
    "chart_ma": "#E2E8F0",
}

SPACING = {
    "page_top": "1.5rem",
    "page_bottom": "3rem",
    "card_pad": "1.1rem 1.35rem",
    "card_gap": "0.85rem",
    "section_gap": "1.25rem",
}

RADII = {
    "card": "20px",
    "container": "22px",
    "button": "12px",
    "input": "12px",
    "table": "20px",
    "pill": "999px",
}


def html_block(html: str) -> None:
    """Render an HTML snippet safely without Markdown treating indented lines as code."""
    cleaned = "\n".join(line.strip() for line in html.splitlines() if line.strip())
    st.markdown(cleaned, unsafe_allow_html=True)


def humanize(text: object) -> str:
    """Turn internal snake_case labels like 'payment_failure' into 'Payment failure'."""
    raw = str(text or "").strip()
    if not raw:
        return ""
    cleaned = raw.replace("_", " ").strip()
    return cleaned[0].upper() + cleaned[1:]


def format_timestamp(value: object) -> str:
    """Format an ISO timestamp as '06 Dec, 19:39' for table display only."""
    raw = str(value or "").strip()
    if not raw:
        return ""
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt.strftime("%d %b, %H:%M")
    except ValueError:
        return raw


def format_trust_cell(trust_level: object) -> str:
    """Prefix trust_level with an emoji for readable table display."""
    normalized = str(trust_level or "").strip().lower()
    if normalized in ("official", "verified"):
        return "🟢 Official"
    if normalized in ("employee_reported", "employee-reported", "informal"):
        return "🟠 Employee-reported"
    return humanize(trust_level)


def format_sentiment_cell(sentiment: object) -> str:
    """Prefix sentiment with an emoji for readable table display."""
    normalized = str(sentiment or "").strip().lower()
    mapping = {
        "positive": "🟢 positive",
        "neutral": "⚪ neutral",
        "negative": "🔴 negative",
        "uncertain": "❔ uncertain",
    }
    return mapping.get(normalized, normalized or "❔ uncertain")


def records_column_config() -> dict[str, Any]:
    """Return consistent Streamlit column_config for feedback record tables."""
    return {
        "text": st.column_config.TextColumn("Feedback", width="large"),
        "feedback_id": st.column_config.NumberColumn("ID", width="small", format="%d"),
        "created_at": st.column_config.TextColumn("Created", width="small"),
        "source": st.column_config.TextColumn("Source", width="small"),
        "trust_level": st.column_config.TextColumn("Trust", width="medium"),
        "Trust": st.column_config.TextColumn("Trust", width="medium"),
        "theme": st.column_config.TextColumn("Theme", width="medium"),
        "category": st.column_config.TextColumn("Category", width="small"),
        "sentiment": st.column_config.TextColumn("Sentiment", width="small"),
        "confidence": st.column_config.NumberColumn("Confidence", width="small", format="%.2f"),
        "reporter_id": st.column_config.TextColumn("Reporter", width="small"),
        "product_area": st.column_config.TextColumn("Product area", width="small"),
        "customer": st.column_config.TextColumn("Customer", width="small"),
    }


def apply_theme() -> None:
    """Inject the complete dark-mode CSS theme once at the top of the app."""
    html_block(
        f"""
        <style>
        html, body, .stApp {{
            background-color: {COLORS["bg_app"]};
            color: {COLORS["text_primary"]};
            font-family: {FONT_STACK};
            font-size: 15px;
            line-height: 1.55;
        }}
        [data-testid="stHeader"] {{
            background-color: transparent;
        }}
        .block-container {{
            padding-top: {SPACING["page_top"]};
            padding-bottom: {SPACING["page_bottom"]};
            max-width: 1240px;
        }}
        h1 {{
            font-size: 1.9rem !important;
            font-weight: 700 !important;
            color: {COLORS["text_primary"]};
            letter-spacing: -0.02em;
        }}
        h2, h3, [data-testid="stSubheader"] {{
            font-size: 1.38rem !important;
            font-weight: 600 !important;
            color: {COLORS["text_primary"]};
            letter-spacing: -0.01em;
        }}
        h4 {{
            font-size: 1.05rem !important;
            font-weight: 600 !important;
            color: {COLORS["text_primary"]};
            margin-top: 0.9rem;
            margin-bottom: 0.4rem;
        }}
        p, li {{
            font-size: 0.95rem;
            color: {COLORS["text_secondary"]};
        }}
        [data-testid="stCaptionContainer"] p {{
            font-size: 0.8rem !important;
            color: {COLORS["text_muted"]} !important;
        }}

        /* Page headers & footer */
        .srujan-header {{
            margin-bottom: {SPACING["section_gap"]};
            padding-bottom: 0.85rem;
            border-bottom: 1px solid {COLORS["border_subtle"]};
        }}
        .srujan-compact-header {{
            display: flex;
            align-items: baseline;
            gap: 0.65rem;
            margin-bottom: 1rem;
            padding-bottom: 0.55rem;
            border-bottom: 1px solid {COLORS["border_subtle"]};
        }}
        .srujan-compact-brand {{
            font-size: 0.95rem;
            font-weight: 700;
            color: {COLORS["accent_bright"]};
            letter-spacing: 0.03em;
            text-transform: uppercase;
        }}
        .srujan-compact-sep {{
            color: {COLORS["text_muted"]};
        }}
        .srujan-compact-page {{
            font-size: 1.35rem;
            font-weight: 700;
            color: {COLORS["text_primary"]};
        }}
        .srujan-title-row {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.75rem;
        }}
        .srujan-title {{
            font-size: 2.1rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            color: {COLORS["text_primary"]};
            margin: 0;
            line-height: 1.2;
        }}
        .srujan-subtitle {{
            color: {COLORS["text_muted"]};
            font-size: 1.02rem;
            margin-top: 0.35rem;
            margin-bottom: 0;
        }}
        .srujan-demo-tag {{
            display: inline-flex;
            align-items: center;
            padding: 0.16rem 0.6rem;
            border-radius: {RADII["pill"]};
            font-size: 0.74rem;
            font-weight: 600;
            background-color: {COLORS["advisory_bg"]};
            color: {COLORS["text_muted"]};
            border: 1px solid {COLORS["border_subtle"]};
        }}
        .srujan-footer {{
            margin-top: 2.5rem;
            padding-top: 0.85rem;
            border-top: 1px solid {COLORS["border_subtle"]};
            color: {COLORS["text_muted"]};
            font-size: 0.8rem;
            text-align: center;
        }}

        /* Overview callout strip & import report cards */
        .srujan-callout {{
            background: linear-gradient(155deg, {COLORS["bg_card"]} 0%, #18223A 100%);
            border: 1px solid {COLORS["border_subtle"]};
            border-left: 3px solid {COLORS["accent"]};
            border-radius: {RADII["card"]};
            padding: 0.95rem 1.2rem;
            margin-top: 0.4rem;
            margin-bottom: 1rem;
            box-shadow: 0 8px 24px rgba(4, 9, 20, 0.24);
        }}
        .srujan-callout-label {{
            font-size: 0.76rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {COLORS["text_muted"]};
            margin-bottom: 0.2rem;
        }}
        .srujan-callout-value {{
            font-size: 1.02rem;
            font-weight: 600;
            color: {COLORS["text_primary"]};
        }}
        .import-grid {{
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.85rem;
            margin: 0.9rem 0 1.1rem 0;
        }}
        .import-card {{
            background-color: {COLORS["bg_card"]};
            border: 1px solid {COLORS["border_subtle"]};
            border-radius: {RADII["card"]};
            padding: 0.9rem 1.05rem;
        }}
        .import-card-label {{
            font-size: 0.78rem;
            color: {COLORS["text_muted"]};
            margin-bottom: 0.25rem;
        }}
        .import-card-value {{
            font-size: 1.55rem;
            font-weight: 700;
            line-height: 1.15;
        }}
        .import-total {{ border-top: 3px solid {COLORS["text_muted"]}; }}
        .import-total .import-card-value {{ color: {COLORS["text_primary"]}; }}
        .import-saved {{ border-top: 3px solid {COLORS["official_fg"]}; }}
        .import-saved .import-card-value {{ color: {COLORS["official_fg"]}; }}
        .import-dup {{ border-top: 3px solid {COLORS["informal_fg"]}; }}
        .import-dup .import-card-value {{ color: {COLORS["informal_fg"]}; }}
        .import-fail {{ border-top: 3px solid {COLORS["sent_neg_fg"]}; }}
        .import-fail .import-card-value {{ color: {COLORS["sent_neg_fg"]}; }}

        /* Sidebar */
        [data-testid="stSidebar"] {{
            background-color: {COLORS["bg_sidebar"]};
            border-right: 1px solid {COLORS["border_subtle"]};
        }}
        [data-testid="stSidebar"] .block-container {{
            padding-top: 1.4rem;
            padding-left: 1.15rem;
            padding-right: 1.15rem;
        }}
        [data-testid="stSidebar"] h2,
        [data-testid="stSidebar"] h3,
        [data-testid="stSidebar"] label {{
            color: {COLORS["text_secondary"]};
        }}
        .sidebar-brand {{
            font-size: 1.25rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            color: {COLORS["text_primary"]};
            margin: 0 0 0.45rem 0;
        }}
        .sidebar-section-title {{
            font-size: 0.74rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            color: {COLORS["text_muted"]};
            margin: 0.75rem 0 0.35rem 0;
        }}
        .sidebar-demo-note {{
            font-size: 0.8rem;
            color: {COLORS["text_muted"]};
            margin-bottom: 0.4rem;
        }}
        [data-testid="stSidebar"] .stButton > button {{
            background-color: {COLORS["bg_input"]};
            color: {COLORS["text_secondary"]};
            border: 1px solid {COLORS["border_subtle"]};
            font-size: 0.85rem;
            padding: 0.38rem 0.85rem;
        }}
        [data-testid="stSidebar"] .stButton > button:hover {{
            background-color: {COLORS["bg_card_hover"]};
            color: {COLORS["text_primary"]};
            border-color: {COLORS["text_muted"]};
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] {{
            gap: 0.3rem;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label {{
            padding: 0.48rem 0.72rem;
            border-radius: {RADII["input"]};
            border: 1px solid transparent;
            transition: background-color 0.15s ease, border-color 0.15s ease;
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
            background-color: {COLORS["bg_input"]};
            color: {COLORS["text_primary"]};
        }}
        [data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {{
            background: linear-gradient(90deg, {COLORS["accent_soft"]} 0%, {COLORS["violet_soft"]} 100%);
            border-color: rgba(25, 185, 168, 0.35);
            color: {COLORS["text_primary"]} !important;
            font-weight: 600;
        }}

        /* Form & filter inputs (navy surface, subtle border, teal focus) */
        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] textarea,
        [data-testid="stDateInput"] input,
        [data-testid="stNumberInput"] input {{
            background-color: {COLORS["bg_input"]} !important;
            color: {COLORS["text_primary"]} !important;
            border: 1px solid {COLORS["border_subtle"]} !important;
            border-radius: {RADII["input"]} !important;
            font-size: 0.93rem !important;
        }}
        [data-testid="stTextInput"] input::placeholder,
        [data-testid="stTextArea"] textarea::placeholder {{
            color: {COLORS["text_muted"]} !important;
            opacity: 0.9 !important;
        }}
        [data-testid="stTextInput"] input:focus,
        [data-testid="stTextArea"] textarea:focus,
        [data-testid="stDateInput"] input:focus,
        [data-testid="stNumberInput"] input:focus {{
            border-color: {COLORS["accent"]} !important;
            box-shadow: 0 0 0 1px {COLORS["accent"]} !important;
            outline: none !important;
        }}
        [data-testid="stSelectbox"] [data-baseweb="select"] > div {{
            background-color: {COLORS["bg_input"]} !important;
            color: {COLORS["text_primary"]} !important;
            border: 1px solid {COLORS["border_subtle"]} !important;
            border-radius: {RADII["input"]} !important;
            min-height: 2.5rem;
        }}
        [data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within {{
            border-color: {COLORS["accent"]} !important;
            box-shadow: 0 0 0 1px {COLORS["accent"]} !important;
        }}
        [data-testid="stSelectbox"] [data-baseweb="select"] span,
        [data-testid="stSelectbox"] [data-baseweb="select"] svg {{
            color: {COLORS["text_primary"]} !important;
            fill: {COLORS["text_secondary"]} !important;
        }}
        [data-baseweb="popover"] ul,
        [role="listbox"] {{
            background-color: {COLORS["bg_card"]} !important;
            border: 1px solid {COLORS["border_subtle"]} !important;
            color: {COLORS["text_primary"]} !important;
        }}
        [role="option"]:hover,
        [role="option"][aria-selected="true"] {{
            background-color: {COLORS["bg_card_hover"]} !important;
            color: {COLORS["text_primary"]} !important;
        }}
        [data-testid="stFileUploader"] section,
        [data-testid="stFileUploaderDropzone"] {{
            background-color: {COLORS["bg_card"]} !important;
            border: 1px dashed rgba(25, 185, 168, 0.45) !important;
            border-radius: {RADII["card"]} !important;
            color: {COLORS["text_primary"]} !important;
        }}
        [data-testid="stFileUploader"] section button {{
            background-color: {COLORS["bg_input"]} !important;
            color: {COLORS["text_primary"]} !important;
            border: 1px solid {COLORS["border_subtle"]} !important;
            border-radius: {RADII["button"]} !important;
        }}
        [data-testid="stFileUploader"] section button:hover {{
            border-color: {COLORS["accent"]} !important;
        }}
        [data-testid="stChatInput"] > div {{
            background-color: {COLORS["bg_input"]} !important;
            border: 1px solid {COLORS["border_subtle"]} !important;
            border-radius: {RADII["input"]} !important;
        }}
        [data-testid="stChatInput"] > div:focus-within {{
            border-color: {COLORS["accent"]} !important;
            box-shadow: 0 0 0 1px {COLORS["accent"]} !important;
        }}
        [data-testid="stChatInput"] textarea {{
            color: {COLORS["text_primary"]} !important;
        }}
        [data-testid="stVerticalBlockBorderWrapper"] {{
            background-color: {COLORS["bg_card"]};
            border-color: {COLORS["border_subtle"]} !important;
            border-radius: {RADII["card"]} !important;
        }}

        /* API status pill */
        .status-pill {{
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            padding: 0.28rem 0.72rem;
            border-radius: {RADII["pill"]};
            font-size: 0.8rem;
            font-weight: 600;
            margin-bottom: 0.85rem;
        }}
        .status-pill-ok {{
            background-color: {COLORS["ok_bg"]};
            color: {COLORS["ok_fg"]};
            border: 1px solid {COLORS["ok_border"]};
        }}
        .status-pill-error {{
            background-color: {COLORS["error_bg"]};
            color: {COLORS["error_fg"]};
            border: 1px solid {COLORS["error_border"]};
        }}
        .status-dot {{
            width: 8px;
            height: 8px;
            border-radius: 50%;
            display: inline-block;
        }}
        .dot-ok {{ background-color: {COLORS["ok_fg"]}; }}
        .dot-error {{ background-color: {COLORS["error_fg"]}; }}

        /* Metric cards */
        [data-testid="stMetric"] {{
            background: linear-gradient(150deg, {COLORS["bg_card"]} 0%, #18233C 100%);
            border: 1px solid {COLORS["border_subtle"]};
            border-radius: {RADII["card"]};
            padding: 1.15rem 1.35rem;
            box-shadow: 0 8px 24px rgba(4, 9, 20, 0.28);
            transition: transform 0.16s ease, border-color 0.16s ease;
        }}
        [data-testid="stMetric"]:hover {{
            transform: translateY(-1px);
            border-color: rgba(25, 185, 168, 0.32);
        }}
        [data-testid="stMetricLabel"] {{
            color: {COLORS["text_muted"]};
            font-size: 0.84rem;
            font-weight: 500;
        }}
        [data-testid="stMetricValue"] {{
            color: {COLORS["accent_bright"]};
            font-size: 1.85rem;
            font-weight: 700;
            letter-spacing: -0.02em;
        }}

        /* Buttons */
        .stButton > button,
        .stFormSubmitButton > button,
        .stDownloadButton > button {{
            background-color: {COLORS["accent"]};
            color: {COLORS["accent_text"]};
            border: 1px solid transparent;
            border-radius: {RADII["button"]};
            font-weight: 600;
            padding: 0.48rem 1.1rem;
            transition: background-color 0.15s ease, transform 0.12s ease;
        }}
        .stButton > button[kind="secondary"] {{
            background-color: transparent;
            color: {COLORS["text_secondary"]};
            border: 1px solid {COLORS["border_subtle"]};
            border-radius: {RADII["pill"]};
            font-size: 0.83rem;
            font-weight: 500;
            padding: 0.28rem 0.85rem;
        }}
        .stButton > button[kind="secondary"]:hover {{
            background-color: {COLORS["bg_input"]};
            color: {COLORS["text_primary"]};
            border-color: {COLORS["accent"]};
        }}
        .stButton > button:hover,
        .stFormSubmitButton > button:hover,
        .stDownloadButton > button:hover {{
            background-color: {COLORS["accent_hover"]};
            color: #FFFFFF;
            border-color: {COLORS["accent_bright"]};
            transform: translateY(-1px);
        }}
        .stButton > button:disabled,
        .stFormSubmitButton > button:disabled {{
            background-color: {COLORS["bg_input"]};
            color: {COLORS["text_muted"]};
            border-color: {COLORS["border_subtle"]};
            transform: none;
        }}

        /* Cards & theme rows */
        .srujan-card {{
            background: linear-gradient(155deg, {COLORS["bg_card"]} 0%, #172138 100%);
            border: 1px solid {COLORS["border_subtle"]};
            border-radius: {RADII["card"]};
            padding: {SPACING["card_pad"]};
            margin-top: {SPACING["card_gap"]};
            margin-bottom: {SPACING["card_gap"]};
            color: {COLORS["text_secondary"]};
            line-height: 1.55;
            box-shadow: 0 8px 24px rgba(4, 9, 20, 0.24);
            transition: border-color 0.15s ease;
        }}
        .srujan-card:hover {{
            border-color: rgba(25, 185, 168, 0.28);
        }}
        .srujan-card strong {{
            color: {COLORS["text_primary"]};
        }}
        .srujan-card-header {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.5rem;
            margin-bottom: 0.5rem;
        }}
        .srujan-card-title {{
            font-size: 1.05rem;
            font-weight: 600;
            color: {COLORS["text_primary"]};
        }}
        .srujan-theme-row {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 1rem;
            flex-wrap: wrap;
        }}
        .srujan-theme-meta {{
            flex: 1 1 320px;
        }}
        .srujan-theme-spark {{
            flex: 0 0 auto;
            display: flex;
            align-items: center;
        }}
        .srujan-split-wrap {{
            margin-top: 0.55rem;
            max-width: 340px;
        }}
        .srujan-split-bar {{
            display: flex;
            height: 7px;
            border-radius: {RADII["pill"]};
            overflow: hidden;
            background-color: {COLORS["bg_input"]};
        }}
        .srujan-split-official {{
            background-color: {COLORS["accent"]};
        }}
        .srujan-split-informal {{
            background-color: {COLORS["informal_chart"]};
        }}
        .srujan-confidence-wrap {{
            margin-top: 0.7rem;
        }}
        .srujan-confidence-label {{
            display: flex;
            justify-content: space-between;
            font-size: 0.82rem;
            color: {COLORS["text_muted"]};
            margin-bottom: 0.25rem;
        }}
        .srujan-confidence-track {{
            height: 8px;
            border-radius: {RADII["pill"]};
            background-color: {COLORS["bg_input"]};
            overflow: hidden;
        }}
        .srujan-confidence-fill {{
            height: 100%;
            border-radius: {RADII["pill"]};
            background-color: {COLORS["accent_bright"]};
        }}
        .srujan-muted-note {{
            margin-top: 0.5rem;
            font-size: 0.84rem;
            color: {COLORS["text_muted"]};
        }}

        /* Pill badges */
        .srujan-badge {{
            display: inline-flex;
            align-items: center;
            gap: 0.3rem;
            padding: 0.18rem 0.62rem;
            border-radius: {RADII["pill"]};
            font-size: 0.78rem;
            font-weight: 600;
            line-height: 1.3;
            vertical-align: middle;
        }}
        .badge-official {{
            background-color: {COLORS["official_bg"]};
            color: {COLORS["official_fg"]};
            border: 1px solid {COLORS["official_border"]};
        }}
        .badge-informal {{
            background-color: {COLORS["informal_bg"]};
            color: {COLORS["informal_fg"]};
            border: 1px solid {COLORS["informal_border"]};
        }}
        .badge-signal {{
            background-color: {COLORS["signal_bg"]};
            color: {COLORS["signal_fg"]};
            border: 1px solid {COLORS["signal_border"]};
            box-shadow: 0 0 12px rgba(45, 212, 191, 0.24);
            letter-spacing: 0.02em;
        }}
        .badge-advisory {{
            background-color: {COLORS["advisory_bg"]};
            color: {COLORS["advisory_fg"]};
            border: 1px solid {COLORS["advisory_border"]};
        }}
        .badge-accent {{
            background-color: {COLORS["accent_soft"]};
            color: {COLORS["accent_bright"]};
            border: 1px solid rgba(45, 212, 191, 0.35);
        }}
        .badge-sentiment-positive {{
            background-color: {COLORS["sent_pos_bg"]};
            color: {COLORS["sent_pos_fg"]};
        }}
        .badge-sentiment-neutral {{
            background-color: {COLORS["sent_neu_bg"]};
            color: {COLORS["sent_neu_fg"]};
        }}
        .badge-sentiment-negative {{
            background-color: {COLORS["sent_neg_bg"]};
            color: {COLORS["sent_neg_fg"]};
        }}

        /* Inline evidence ID pills (#12) */
        .srujan-evidence-tag {{
            display: inline-block;
            background-color: {COLORS["tag_bg"]};
            color: {COLORS["tag_fg"]};
            border: 1px solid {COLORS["tag_border"]};
            border-radius: {RADII["pill"]};
            padding: 0.08rem 0.5rem;
            font-size: 0.75rem;
            font-weight: 600;
            margin-left: 0.3rem;
            vertical-align: middle;
        }}
        .srujan-chat-footer {{
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.35rem;
            margin-top: 0.45rem;
        }}
        .srujan-chat-footer .srujan-evidence-tag {{
            margin-left: 0;
        }}
        .srujan-chat-meta {{
            font-size: 0.76rem;
            color: {COLORS["text_muted"]};
            margin-left: 0.15rem;
        }}
        .srujan-chat-badge-general {{
            display: inline-flex;
            align-items: center;
            padding: 0.12rem 0.55rem;
            border-radius: {RADII["pill"]};
            font-size: 0.74rem;
            font-weight: 600;
            background-color: {COLORS["advisory_bg"]};
            color: {COLORS["text_muted"]};
            border: 1px solid {COLORS["border_subtle"]};
        }}

        /* Tables, charts, expanders, alerts, and hidden chart toolbar */
        [data-testid="stVegaLiteChart"] {{
            background-color: {COLORS["bg_card"]};
            border: 1px solid {COLORS["border_subtle"]};
            border-radius: {RADII["container"]};
            padding: 0.75rem 0.9rem;
            box-shadow: 0 8px 24px rgba(4, 9, 20, 0.22);
        }}
        [data-testid="stDataFrame"] {{
            background-color: {COLORS["bg_card"]};
            border: 1px solid {COLORS["border_subtle"]};
            border-radius: {RADII["table"]};
            overflow-x: auto;
            box-shadow: 0 8px 24px rgba(4, 9, 20, 0.22);
        }}
        [data-testid="stExpander"] {{
            border: none;
            background-color: transparent;
        }}
        [data-testid="stExpander"] details {{
            background-color: {COLORS["bg_card"]};
            border: 1px solid {COLORS["border_subtle"]};
            border-radius: {RADII["container"]};
            padding: 0.35rem 0.8rem;
            box-shadow: 0 6px 20px rgba(4, 9, 20, 0.20);
        }}
        [data-testid="stExpander"] summary {{
            color: {COLORS["text_primary"]};
            font-weight: 600;
        }}
        [data-testid="stAlert"] {{
            border-radius: {RADII["card"]};
            border: 1px solid {COLORS["border_subtle"]};
        }}
        .vega-embed summary,
        .vega-embed .vega-actions {{
            display: none !important;
        }}

        /* Responsive adjustments for laptop & tablet widths */
        @media (max-width: 900px) {{
            .import-grid {{
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }}
            .block-container {{
                padding-left: 1.25rem;
                padding-right: 1.25rem;
            }}
        }}
        @media (max-width: 768px) {{
            [data-testid="stHorizontalBlock"] {{
                flex-wrap: wrap !important;
                gap: 0.65rem !important;
            }}
            [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {{
                flex: 1 1 220px !important;
                min-width: 200px !important;
            }}
        }}
        </style>
        """
    )


apply_page_style = apply_theme


def apply_presenter_mode() -> None:
    """Inject extra CSS for live exhibition presenter mode (~15% larger text and padding)."""
    html_block(
        """
        <style>
        html, body, .stApp {
            font-size: 115%;
        }
        .srujan-card {
            padding: 1.35rem 1.6rem;
        }
        [data-testid="stMetric"] {
            padding: 1.2rem 1.35rem;
        }
        .srujan-badge, .srujan-evidence-tag {
            font-size: 0.88rem;
        }
        </style>
        """
    )


def header_html(title: str, tagline: str, tag: str = "") -> str:
    """Return HTML for the Overview hero header, tagline, and optional demo tag."""
    tag_html = f'<span class="srujan-demo-tag">{escape(tag)}</span>' if tag else ""
    return (
        '<div class="srujan-header">'
        '<div class="srujan-title-row">'
        f'<h1 class="srujan-title">{escape(title)}</h1>'
        f"{tag_html}"
        "</div>"
        f'<p class="srujan-subtitle">{escape(tagline)}</p>'
        "</div>"
    )


def compact_header_html(title: str, page_title: str) -> str:
    """Return HTML for the slim one-line header used on inner pages."""
    return (
        '<div class="srujan-compact-header">'
        f'<span class="srujan-compact-brand">{escape(title)}</span>'
        '<span class="srujan-compact-sep">/</span>'
        f'<span class="srujan-compact-page">{escape(page_title)}</span>'
        "</div>"
    )


def footer_html(text: str) -> str:
    """Return HTML for the subtle one-line page footer."""
    return f'<div class="srujan-footer">{escape(text)}</div>'


def callout_html(label: str, value: str, accent: str | None = None) -> str:
    """Return HTML for a compact callout card with an optional left-border accent colour."""
    style_attr = f' style="border-left-color: {escape(accent)};"' if accent else ""
    return (
        f'<div class="srujan-callout"{style_attr}>'
        f'<div class="srujan-callout-label">{escape(str(label))}</div>'
        f'<div class="srujan-callout-value">{escape(str(value))}</div>'
        "</div>"
    )


def callout(label: str, value: str, accent: str | None = None) -> None:
    """Render one callout card via html_block."""
    html_block(callout_html(label, value, accent=accent))


def callout_row(items: list[tuple[Any, ...]]) -> None:
    """Lay out a list of (label, value[, accent]) callout cards in equal columns."""
    if not items:
        return
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        label = str(item[0])
        value = str(item[1])
        accent = str(item[2]) if len(item) > 2 and item[2] else None
        with col:
            callout(label, value, accent=accent)


def sentiment_accent_color(sentiment: str) -> str:
    """Return the left-border accent colour for a sentiment value."""
    normalized = str(sentiment or "").strip().lower()
    if normalized == "positive":
        return COLORS["sent_pos_fg"]
    if normalized == "negative":
        return COLORS["sent_neg_fg"]
    return COLORS["text_muted"]


def import_metrics_html(total: int, saved: int, duplicates: int, failed: int) -> str:
    """Return HTML for four colour-coded CSV import report cards."""
    return (
        '<div class="import-grid">'
        f'<div class="import-card import-total"><div class="import-card-label">Total</div><div class="import-card-value">{int(total)}</div></div>'
        f'<div class="import-card import-saved"><div class="import-card-label">Saved</div><div class="import-card-value">{int(saved)}</div></div>'
        f'<div class="import-card import-dup"><div class="import-card-label">Duplicates</div><div class="import-card-value">{int(duplicates)}</div></div>'
        f'<div class="import-card import-fail"><div class="import-card-label">Failed</div><div class="import-card-value">{int(failed)}</div></div>'
        "</div>"
    )


def sparkline_svg(trend: list[dict[str, Any]], width: int = 120, height: int = 34) -> str:
    """Build a small offline inline SVG sparkline from a theme's daily trend list."""
    if not trend:
        return ""
    counts = [int(point.get("count", 0)) for point in trend]
    if len(counts) == 1:
        counts = [counts[0], counts[0]]

    max_val = max(counts) if max(counts) > 0 else 1
    pad = 3
    usable_w = width - 2 * pad
    usable_h = height - 2 * pad
    step_x = usable_w / max(1, len(counts) - 1)

    points = []
    for idx, val in enumerate(counts):
        x = round(pad + idx * step_x, 1)
        y = round(pad + usable_h - (val / max_val) * usable_h, 1)
        points.append(f"{x},{y}")

    polyline_pts = " ".join(points)
    area_pts = f"{pad},{height - pad} {polyline_pts} {width - pad},{height - pad}"
    return (
        f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        'xmlns="http://www.w3.org/2000/svg" aria-label="Daily trend sparkline">'
        f'<polygon points="{area_pts}" fill="{COLORS["accent_soft"]}" />'
        f'<polyline fill="none" stroke="{COLORS["accent_bright"]}" stroke-width="2" '
        f'stroke-linecap="round" stroke-linejoin="round" points="{polyline_pts}" />'
        "</svg>"
    )


def split_bar_html(official: int, informal: int) -> str:
    """Return HTML for a slim horizontal bar showing Official vs Employee-reported split."""
    total = max(1, official + informal)
    official_pct = round((official / total) * 100, 1)
    informal_pct = round(100.0 - official_pct, 1)
    return (
        '<div class="srujan-split-wrap">'
        '<div class="srujan-split-bar">'
        f'<div class="srujan-split-official" style="width: {official_pct}%;"></div>'
        f'<div class="srujan-split-informal" style="width: {informal_pct}%;"></div>'
        "</div>"
        "</div>"
    )


def status_indicator_html(connected: bool) -> str:
    """Return HTML for the sidebar API connection pill."""
    if connected:
        return (
            '<div class="status-pill status-pill-ok">'
            '<span class="status-dot dot-ok"></span>'
            "<span>API connected</span>"
            "</div>"
        )
    return (
        '<div class="status-pill status-pill-error">'
        '<span class="status-dot dot-error"></span>'
        "<span>API not reachable</span>"
        "</div>"
    )


def badge_html(label: str, kind: str = "official") -> str:
    """Return HTML for a pill badge ('official', 'informal', 'signal', 'advisory', or 'accent')."""
    css_class = {
        "official": "badge-official",
        "informal": "badge-informal",
        "signal": "badge-signal",
        "advisory": "badge-advisory",
        "accent": "badge-accent",
    }.get(kind, "badge-official")
    return f'<span class="srujan-badge {css_class}">{escape(label)}</span>'


def trust_badge_html(trust_level: str) -> str:
    """Return a consistent green/amber pill badge for a trust level."""
    normalized = str(trust_level).strip().lower()
    if normalized in ("official", "verified"):
        return badge_html("Official", "official")
    if normalized in ("employee_reported", "employee-reported", "informal"):
        return badge_html("Employee-reported", "informal")
    return badge_html(humanize(trust_level), "advisory")


def sentiment_badge_html(sentiment: str) -> str:
    """Return a subtle colour-coded pill badge for sentiment."""
    normalized = str(sentiment).strip().lower()
    css_class = {
        "positive": "badge-sentiment-positive",
        "neutral": "badge-sentiment-neutral",
        "negative": "badge-sentiment-negative",
    }.get(normalized, "badge-sentiment-neutral")
    return f'<span class="srujan-badge {css_class}">{escape(format_sentiment_cell(sentiment))}</span>'


def evidence_tags_html(evidence_ids: list[int]) -> str:
    """Return HTML for inline evidence ID pill tags like #12."""
    return "".join(
        f'<span class="srujan-evidence-tag">#{escape(str(eid))}</span>'
        for eid in evidence_ids
    )


def _sentiment_cell_style(value: object) -> str:
    """Return subtle text colour CSS for a sentiment table cell."""
    normalized = str(value).strip().lower()
    if "positive" in normalized:
        return f"color: {COLORS['sent_pos_fg']}; font-weight: 600;"
    if "negative" in normalized:
        return f"color: {COLORS['sent_neg_fg']}; font-weight: 600;"
    if "neutral" in normalized or "uncertain" in normalized:
        return f"color: {COLORS['text_muted']};"
    return ""


def _trust_cell_style(value: object) -> str:
    """Return subtle text colour CSS for a trust-level table cell."""
    normalized = str(value).strip().lower()
    if "official" in normalized:
        return f"color: {COLORS['official_fg']}; font-weight: 600;"
    if "employee-reported" in normalized or "employee_reported" in normalized:
        return f"color: {COLORS['informal_fg']}; font-weight: 600;"
    return ""


def style_records_dataframe(df: pd.DataFrame) -> Any:
    """Apply subtle sentiment and trust colours to a records DataFrame."""
    if df.empty:
        return df

    styler = df.style
    if "sentiment" in df.columns:
        styler = styler.map(_sentiment_cell_style, subset=["sentiment"])
    for trust_col in ("Trust", "trust_level"):
        if trust_col in df.columns:
            styler = styler.map(_trust_cell_style, subset=[trust_col])
    return styler


def style_figure(fig: Any) -> Any:
    """Apply consistent dark-mode palette, transparent background, fonts, and grid to Altair charts."""
    presenter = bool(st.session_state.get("presenter_mode", False))
    axis_font_size = 14 if presenter else 12
    return (
        fig.configure(
            background="transparent",
            padding={"left": 8, "right": 12, "top": 12, "bottom": 8},
            font=FONT_STACK,
        )
        .configure_view(strokeOpacity=0)
        .configure_axis(
            labelColor=COLORS["text_muted"],
            titleColor=COLORS["text_secondary"],
            gridColor=COLORS["chart_grid"],
            domainColor=COLORS["border_subtle"],
            tickColor=COLORS["border_subtle"],
            labelFontSize=axis_font_size,
            titleFontSize=axis_font_size,
            labelAngle=0,
        )
        .configure_legend(
            labelColor=COLORS["text_secondary"],
            titleColor=COLORS["text_primary"],
            labelFontSize=axis_font_size,
            orient="top",
        )
    )
