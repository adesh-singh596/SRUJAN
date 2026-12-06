"""Minimal SRUJAN POC dashboard in Streamlit.

Talks only to the backend HTTP API via dashboard/api_client.py.
"""

from collections import Counter

import pandas as pd
import streamlit as st

import api_client
from components.customer_insights import render_customer_insights
from theme import apply_page_style, badge_html, status_indicator_html

SCREENS = [
    "Overview",
    "Add feedback",
    "Upload CSV",
    "Themes and evidence",
    "Records",
    "Customer insights",
]

SOURCE_OPTIONS = [
    "All",
    "csv_upload",
    "informal",
    "support_ticket",
    "app_review",
    "survey",
    "social_post",
]

CATEGORY_OPTIONS = [
    "All",
    "bug",
    "feature_request",
    "complaint",
    "suggestion",
    "praise",
    "question",
    "uncertain",
]

SENTIMENT_OPTIONS = [
    "All",
    "positive",
    "neutral",
    "negative",
    "uncertain",
]

TRUST_OPTIONS = [
    "All",
    "official",
    "employee_reported",
]

PAGE_SIZE = 50


def _friendly_trust(trust_level: str) -> str:
    """Convert internal trust_level into a readable label."""
    if trust_level == "official":
        return "Official"
    if trust_level == "employee_reported":
        return "Employee-reported"
    return trust_level


def render_sidebar(api_ok: bool) -> str:
    """Render navigation, API status, and demo reset controls in the sidebar."""
    st.sidebar.markdown(status_indicator_html(api_ok), unsafe_allow_html=True)

    selected = st.sidebar.radio("Navigation", SCREENS)

    st.sidebar.divider()
    st.sidebar.subheader("Demo tools")
    confirm_reset = st.sidebar.checkbox("Replace all data with the demo dataset")
    if st.sidebar.button("Reset demo data", disabled=not confirm_reset):
        ok, result = api_client.reset_demo()
        if ok:
            loaded = result.get("loaded", 0)
            st.sidebar.success(f"Demo data loaded: {loaded} records.")
        else:
            st.sidebar.error(str(result))

    return selected


def render_overview() -> None:
    """Screen 1: High-level counts, theme bar chart, and daily trend chart."""
    st.subheader("Overview")

    ok_all, all_data = api_client.get_feedback(limit=1)
    ok_off, off_data = api_client.get_feedback(trust_level="official", limit=1)
    ok_inf, inf_data = api_client.get_feedback(trust_level="employee_reported", limit=1)
    ok_themes, themes_data = api_client.get_themes(include_uncertain=False)

    for ok, err in (
        (ok_all, all_data),
        (ok_off, off_data),
        (ok_inf, inf_data),
        (ok_themes, themes_data),
    ):
        if not ok:
            st.error(str(err))
            return

    total_count = all_data.get("total", 0)
    official_count = off_data.get("total", 0)
    informal_count = inf_data.get("total", 0)
    theme_count = len(themes_data)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total records", total_count)
    c2.metric("Official", official_count)
    c3.metric("Employee-reported", informal_count)
    c4.metric("Themes", theme_count)

    if not themes_data:
        st.info("No non-uncertain themes found yet. Add or import feedback to see charts.")
        return

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("**Records by theme**")
        theme_df = pd.DataFrame(
            [{"theme": item["theme"], "count": item["count"]} for item in themes_data]
        ).set_index("theme")
        st.bar_chart(theme_df)

    with chart_col2:
        st.markdown("**Records per day**")
        daily_totals: Counter[str] = Counter()
        for item in themes_data:
            for point in item.get("trend", []):
                daily_totals[point["date"]] += point["count"]

        if daily_totals:
            trend_df = pd.DataFrame(
                [
                    {"date": day, "count": daily_totals[day]}
                    for day in sorted(daily_totals.keys())
                ]
            ).set_index("date")
            st.line_chart(trend_df)
        else:
            st.info("No daily trend data available yet.")


def render_add_feedback() -> None:
    """Screen 2: Informal feedback capture form."""
    st.subheader("Add feedback")

    # Clear the text box before rendering the widget when a previous submit succeeded.
    if st.session_state.pop("clear_informal_form", False):
        st.session_state["informal_text"] = ""

    with st.form("informal_feedback_form"):
        text = st.text_area(
            "Feedback note",
            key="informal_text",
            placeholder="What did the customer say?",
            height=130,
        )
        col1, col2 = st.columns(2)
        with col1:
            product_area = st.text_input("Product area (optional)")
            reporter = st.text_input("Your name (optional)")
        with col2:
            customer = st.text_input("Customer (optional)")
            anonymous = st.checkbox("Submit anonymously")

        submitted = st.form_submit_button("Submit feedback")

    if submitted:
        ok, result = api_client.submit_informal(
            text=text,
            product_area=product_area,
            customer=customer,
            reporter=reporter,
            anonymous=anonymous,
        )
        if ok:
            st.session_state["last_informal_result"] = result
            st.session_state["clear_informal_form"] = True
            st.rerun()
        else:
            st.error(str(result))

    saved = st.session_state.get("last_informal_result")
    if saved:
        confidence_pct = round(float(saved.get("confidence", 0.0)) * 100)
        st.markdown(
            f"""
            <div class="srujan-card">
                {badge_html("Employee-reported", "informal")}
                <p><strong>Saved feedback #{saved.get("feedback_id")}</strong></p>
                <p>
                    <strong>Category:</strong> {saved.get("category")} &nbsp;|&nbsp;
                    <strong>Sentiment:</strong> {saved.get("sentiment")} &nbsp;|&nbsp;
                    <strong>Confidence:</strong> {confidence_pct}% &nbsp;|&nbsp;
                    <strong>Theme:</strong> {saved.get("theme")}
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_upload_csv() -> None:
    """Screen 3: Batch CSV upload and import report."""
    st.subheader("Upload CSV")
    st.caption(
        "Expected columns: text (required). Optional: created_at, source, "
        "customer, product_area, source_record_id, trust_level, reporter."
    )

    uploaded = st.file_uploader("Choose a CSV file", type=["csv"])
    if uploaded is not None and st.button("Import"):
        ok, result = api_client.import_csv(uploaded.name, uploaded.getvalue())
        if not ok:
            st.error(str(result))
            return

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total", result.get("total", 0))
        c2.metric("Saved", result.get("saved", 0))
        c3.metric("Duplicates", result.get("duplicates", 0))
        c4.metric("Failed", result.get("failed", 0))

        errors = result.get("errors", [])
        if errors:
            st.markdown("**Row errors**")
            st.dataframe(pd.DataFrame(errors)[["row", "reason"]], use_container_width=True)


def render_themes_and_evidence() -> None:
    """Screen 4: Theme summary, strong-signal badges, trend chart, and linked evidence."""
    st.subheader("Themes and evidence")

    include_uncertain = st.checkbox("Include uncertain", value=False)
    ok, themes_data = api_client.get_themes(include_uncertain=include_uncertain)
    if not ok:
        st.error(str(themes_data))
        return

    if not themes_data:
        st.info("No themes found yet.")
        return

    for item in themes_data:
        is_strong = (
            item.get("independent_reporters", 0) >= 3
            and item.get("informal_count", 0) >= 3
        )
        badge = badge_html("Strong signal", "signal") if is_strong else ""
        st.markdown(
            f"""
            <div class="srujan-card">
                <strong>{item["theme"]}</strong> {badge}<br/>
                Total: {item["count"]} &nbsp;|&nbsp;
                Official: {item["official_count"]} &nbsp;|&nbsp;
                Employee-reported: {item["informal_count"]} &nbsp;|&nbsp;
                Independent reporters: {item["independent_reporters"]}
            </div>
            """,
            unsafe_allow_html=True,
        )

    theme_names = [item["theme"] for item in themes_data]
    selected_theme = st.selectbox("Select a theme to inspect", theme_names)

    selected_item = next(item for item in themes_data if item["theme"] == selected_theme)
    trend = selected_item.get("trend", [])
    if trend:
        st.markdown(f"**Daily trend for {selected_theme}**")
        trend_df = pd.DataFrame(trend).set_index("date")
        st.line_chart(trend_df)

    st.markdown("**Every theme links back to the original feedback.**")
    ok_rec, rec_data = api_client.get_theme_records(selected_theme, limit=200, offset=0)
    if not ok_rec:
        st.error(str(rec_data))
        return

    items = rec_data.get("items", [])
    if not items:
        st.info("No records found for this theme.")
        return

    rows = [
        {
            "created_at": r.get("created_at"),
            "source": r.get("source"),
            "Trust": _friendly_trust(str(r.get("trust_level", ""))),
            "reporter_id": r.get("reporter_id"),
            "category": r.get("category"),
            "sentiment": r.get("sentiment"),
            "text": r.get("text"),
        }
        for r in items
    ]
    st.dataframe(pd.DataFrame(rows), use_container_width=True)


def render_records() -> None:
    """Screen 5: Filterable, paginated feedback records table."""
    st.subheader("Records")

    ok_themes, themes_data = api_client.get_themes(include_uncertain=True)
    theme_options = ["All"]
    if ok_themes and isinstance(themes_data, list):
        theme_options.extend([item["theme"] for item in themes_data])

    col1, col2, col3, col4, col5 = st.columns(5)
    source = col1.selectbox("Source", SOURCE_OPTIONS)
    category = col2.selectbox("Category", CATEGORY_OPTIONS)
    sentiment = col3.selectbox("Sentiment", SENTIMENT_OPTIONS)
    trust_level = col4.selectbox("Trust level", TRUST_OPTIONS)
    theme = col5.selectbox("Theme", theme_options)

    use_dates = st.checkbox("Filter by date range", value=False)
    date_from = ""
    date_to = ""
    if use_dates:
        dcol1, dcol2 = st.columns(2)
        start_date = dcol1.date_input("From date")
        end_date = dcol2.date_input("To date")
        date_from = start_date.isoformat()
        date_to = end_date.isoformat()

    filter_key = (source, category, sentiment, trust_level, theme, date_from, date_to)
    if st.session_state.get("records_filter_key") != filter_key:
        st.session_state["records_filter_key"] = filter_key
        st.session_state["records_page"] = 0

    page = st.session_state.get("records_page", 0)
    offset = page * PAGE_SIZE

    ok, data = api_client.get_feedback(
        source="" if source == "All" else source,
        category="" if category == "All" else category,
        sentiment="" if sentiment == "All" else sentiment,
        theme="" if theme == "All" else theme,
        trust_level="" if trust_level == "All" else trust_level,
        date_from=date_from,
        date_to=date_to,
        limit=PAGE_SIZE,
        offset=offset,
    )
    if not ok:
        st.error(str(data))
        return

    total = data.get("total", 0)
    items = data.get("items", [])
    st.markdown(f"**Total matching records:** {total}")

    if items:
        display_rows = [
            {
                "feedback_id": r.get("feedback_id"),
                "created_at": r.get("created_at"),
                "source": r.get("source"),
                "trust_level": _friendly_trust(str(r.get("trust_level", ""))),
                "reporter_id": r.get("reporter_id"),
                "theme": r.get("theme"),
                "category": r.get("category"),
                "sentiment": r.get("sentiment"),
                "confidence": r.get("confidence"),
                "product_area": r.get("product_area"),
                "customer": r.get("customer"),
                "text": r.get("text"),
            }
            for r in items
        ]
        st.dataframe(pd.DataFrame(display_rows), use_container_width=True)
    else:
        st.info("No records match the selected filters.")

    prev_col, info_col, next_col = st.columns([1, 2, 1])
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    with prev_col:
        if st.button("Previous", disabled=page <= 0):
            st.session_state["records_page"] = page - 1
            st.rerun()
    with info_col:
        st.caption(f"Page {page + 1} of {total_pages}")
    with next_col:
        if st.button("Next", disabled=(offset + PAGE_SIZE) >= total):
            st.session_state["records_page"] = page + 1
            st.rerun()


def main() -> None:
    """Configure page, verify API connectivity, and render the active screen."""
    st.set_page_config(page_title="SRUJAN", layout="wide")
    apply_page_style()

    st.title("SRUJAN")
    st.markdown(
        '<p class="srujan-subtitle">'
        "Feedback from every source, including hallway conversations, in one place."
        "</p>",
        unsafe_allow_html=True,
    )

    api_ok, health_info = api_client.check_health()
    screen = render_sidebar(api_ok)

    if not api_ok:
        st.error(
            f"The backend API is not reachable ({health_info}). "
            "Start it from the project root with:\n\n"
            "`uvicorn backend.main:app --reload`"
        )
        st.stop()

    if screen == "Overview":
        render_overview()
    elif screen == "Add feedback":
        render_add_feedback()
    elif screen == "Upload CSV":
        render_upload_csv()
    elif screen == "Themes and evidence":
        render_themes_and_evidence()
    elif screen == "Records":
        render_records()
    elif screen == "Customer insights":
        render_customer_insights()


if __name__ == "__main__":
    main()

