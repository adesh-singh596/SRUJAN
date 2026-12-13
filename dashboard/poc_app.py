"""Minimal SRUJAN POC dashboard in Streamlit.

Talks only to the backend HTTP API via dashboard/api_client.py.
"""

from collections import Counter

from html import escape

import altair as alt
import pandas as pd
import streamlit as st

import api_client
from components.customer_insights import render_customer_insights
from theme import (
    COLORS,
    apply_presenter_mode,
    apply_theme,
    badge_html,
    callout_html,
    callout_row,
    compact_header_html,
    footer_html,
    format_sentiment_cell,
    format_timestamp,
    format_trust_cell,
    header_html,
    html_block,
    humanize,
    records_column_config,
    sentiment_accent_color,
    sentiment_badge_html,
    sparkline_svg,
    split_bar_html,
    status_indicator_html,
    style_figure,
    style_records_dataframe,
    trust_badge_html,
)

SCREEN_LABELS = {
    "Overview": "📊 Overview",
    "Add feedback": "✍️ Add feedback",
    "Upload CSV": "📁 Upload CSV",
    "Themes and evidence": "🧩 Themes and evidence",
    "Records": "📋 Records",
    "Customer insights": "💡 Customer insights",
}

EXAMPLE_NOTES = [
    "Delivery was late again",
    "Love the new app design",
    "Payment failed twice",
]

SAMPLE_CSV_DATA = (
    "text,created_at,source,customer,product_area\n"
    '"Checkout page timed out twice on mobile.",2026-12-06T10:15:00Z,support_ticket,Acme Corp,checkout\n'
    '"New onboarding checklist saved our team hours.",2026-12-06T14:30:00Z,survey,Northwind,onboarding\n'
)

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
    """Render product name, API status, navigation, presenter mode, and demo reset controls."""
    st.sidebar.markdown('<div class="sidebar-brand">SRUJAN</div>', unsafe_allow_html=True)
    st.sidebar.markdown(status_indicator_html(api_ok), unsafe_allow_html=True)

    st.sidebar.markdown('<div class="sidebar-section-title">Navigation</div>', unsafe_allow_html=True)
    selected = st.sidebar.radio(
        "Navigation",
        SCREENS,
        key="nav_screen",
        format_func=lambda s: SCREEN_LABELS.get(s, s),
        label_visibility="collapsed",
    )

    st.sidebar.divider()
    st.sidebar.markdown('<div class="sidebar-section-title">Display</div>', unsafe_allow_html=True)
    presenter = st.sidebar.checkbox("Presenter mode (larger text)", key="presenter_mode")
    if presenter:
        apply_presenter_mode()

    st.sidebar.divider()
    st.sidebar.markdown('<div class="sidebar-section-title">Demo tools</div>', unsafe_allow_html=True)
    st.sidebar.markdown(
        '<div class="sidebar-demo-note">Reset or reload synthetic exhibition data.</div>',
        unsafe_allow_html=True,
    )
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

    sorted_themes = sorted(themes_data, key=lambda item: item["count"], reverse=True)
    top_theme = sorted_themes[0]
    strong_count = sum(
        1
        for item in themes_data
        if item.get("independent_reporters", 0) >= 3 and item.get("informal_count", 0) >= 3
    )
    informal_pct = round((informal_count / total_count) * 100) if total_count > 0 else 0

    k1, k2, k3 = st.columns(3)
    with k1:
        html_block(callout_html("Top theme", f"{humanize(top_theme['theme'])} ({top_theme['count']})"))
    with k2:
        html_block(callout_html("Strong-signal themes", f"{strong_count} of {theme_count}"))
    with k3:
        html_block(callout_html("Hallway / informal share", f"{informal_pct}% ({informal_count} notes)"))

    chart_col1, chart_col2 = st.columns(2)

    with chart_col1:
        st.markdown("**Records by theme**")
        theme_df = pd.DataFrame(
            [
                {
                    "theme_label": humanize(item["theme"]),
                    "count": item["count"],
                    "is_top": idx == 0,
                }
                for idx, item in enumerate(sorted_themes)
            ]
        )
        bar_chart = (
            alt.Chart(theme_df)
            .mark_bar(cornerRadiusTopRight=5, cornerRadiusBottomRight=5)
            .encode(
                y=alt.Y("theme_label:N", sort="-x", title=None),
                x=alt.X("count:Q", title="Records"),
                color=alt.condition(
                    alt.datum.is_top,
                    alt.value(COLORS["accent"]),
                    alt.value(COLORS["bar_muted"]),
                ),
                tooltip=[
                    alt.Tooltip("theme_label:N", title="Theme"),
                    alt.Tooltip("count:Q", title="Records"),
                ],
            )
            .properties(height=310)
        )
        st.altair_chart(style_figure(bar_chart), use_container_width=True)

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
            )
            trend_df["date_dt"] = pd.to_datetime(trend_df["date"])
            trend_df["ma7"] = trend_df["count"].rolling(window=7, min_periods=1).mean()

            date_axis = alt.Axis(
                format="%d %b",
                labelAngle=0,
                tickCount={"interval": "week", "step": 1},
            )
            area_layer = (
                alt.Chart(trend_df)
                .mark_area(color=COLORS["accent_soft"], line=False)
                .encode(
                    x=alt.X("date_dt:T", title=None, axis=date_axis),
                    y=alt.Y("count:Q", title="Records"),
                )
            )
            long_df = trend_df.melt(
                id_vars=["date_dt", "date"],
                value_vars=["count", "ma7"],
                var_name="series",
                value_name="value",
            )
            long_df["series"] = long_df["series"].map(
                {"count": "Daily records", "ma7": "7-day moving avg"}
            )
            line_layer = (
                alt.Chart(long_df)
                .mark_line(strokeWidth=2.4)
                .encode(
                    x=alt.X("date_dt:T", title=None, axis=date_axis),
                    y=alt.Y("value:Q", title="Records"),
                    color=alt.Color(
                        "series:N",
                        title=None,
                        scale=alt.Scale(
                            domain=["Daily records", "7-day moving avg"],
                            range=[COLORS["accent_bright"], COLORS["chart_ma"]],
                        ),
                    ),
                    strokeDash=alt.condition(
                        alt.datum.series == "7-day moving avg",
                        alt.value([5, 4]),
                        alt.value([0]),
                    ),
                    tooltip=[
                        alt.Tooltip("date:N", title="Date"),
                        alt.Tooltip("series:N", title="Series"),
                        alt.Tooltip("value:Q", title="Records", format=".1f"),
                    ],
                )
            )
            combined = (area_layer + line_layer).properties(height=310)
            st.altair_chart(style_figure(combined), use_container_width=True)
        else:
            st.info("No daily trend data available yet.")

    _render_sentiment_engine_info()


def _render_sentiment_engine_info() -> None:
    """Render a compact, read-only summary of SRUJAN's sentiment classification pipeline."""
    with st.expander("How SRUJAN analyses sentiment", expanded=False):
        c1, c2, c3 = st.columns(3)
        with c1:
            html_block(callout_html("Primary ML classifier", "Logistic Regression"))
        with c2:
            html_block(callout_html("Text feature extraction", "TF-IDF (unigrams and bigrams)"))
        with c3:
            html_block(callout_html("Fallback classifier", "VADER"))

        c4, c5 = st.columns(2)
        with c4:
            html_block(callout_html("Confidence threshold", "0.55"))
        with c5:
            html_block(callout_html("Processing", "Offline sentiment classification"))

        html_block(
            '<p class="srujan-muted-note">'
            "The ML model handles sufficiently confident predictions, while uncertain "
            "or lower-confidence predictions are handled by the VADER fallback. "
            "Existing language and sarcasm guard rules are also retained."
            "</p>"
        )


def render_add_feedback() -> None:
    """Screen 2: Informal feedback capture form."""
    html_block(
        '<h1 class="srujan-title" style="margin-bottom: 0.25rem;">Add feedback</h1>'
        '<p class="srujan-subtitle" style="margin-bottom: 1rem;">'
        "Notes added here are labelled Employee-reported and are never mixed in as verified."
        "</p>"
    )

    # Clear the text box before rendering the widget when a previous submit succeeded.
    if st.session_state.pop("clear_informal_form", False):
        st.session_state["informal_text"] = ""

    st.caption("Try an example:")
    ex_cols = st.columns([1.3, 1.3, 1.2, 2.2])
    for idx, example_text in enumerate(EXAMPLE_NOTES):
        if ex_cols[idx].button(example_text, key=f"example_note_{idx}", type="secondary"):
            st.session_state["informal_text"] = example_text

    ok_cust, customers_data = api_client.get_customers()
    customer_names = (
        [c["customer"] for c in customers_data if c.get("customer")]
        if ok_cust and isinstance(customers_data, list)
        else []
    )
    customer_options = ["(None)", *customer_names, "Add new customer..."]

    with st.container(border=True):
        text = st.text_area(
            "Feedback note",
            key="informal_text",
            placeholder="What did the customer say?",
            height=130,
        )
        col1, col2 = st.columns(2)
        with col1:
            selected_customer_opt = st.selectbox("Customer (optional)", customer_options)
            if selected_customer_opt == "Add new customer...":
                customer = st.text_input("New customer name", placeholder="e.g. Acme Corp")
            elif selected_customer_opt == "(None)":
                customer = ""
            else:
                customer = selected_customer_opt
        with col2:
            product_area = st.text_input("Product area (optional)")

        col3, col4 = st.columns(2)
        with col4:
            anonymous = st.checkbox("Submit anonymously")
        with col3:
            reporter = st.text_input("Your name (optional)", disabled=anonymous)
            if anonymous:
                st.caption("Anonymous mode: your name will not be attached.")

        submitted = st.button("Submit feedback", type="primary", use_container_width=True)

    if submitted:
        if not text.strip():
            st.caption("Please enter a feedback note before submitting.")
        else:
            with st.spinner("Analysing your note..."):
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
        category_raw = str(saved.get("category", ""))
        sentiment_raw = str(saved.get("sentiment", ""))
        theme_raw = str(saved.get("theme", ""))
        accent = sentiment_accent_color(sentiment_raw)
        sentiment_pill = sentiment_badge_html(sentiment_raw)
        category_pill = badge_html(humanize(category_raw), "advisory")
        theme_pill = badge_html(humanize(theme_raw), "accent")
        low_conf_note = (
            '<div class="srujan-muted-note">Low confidence, marked uncertain.</div>'
            if confidence_pct < 40 or category_raw.strip().lower() == "uncertain"
            else ""
        )
        html_block(
            f"""
            <div class="srujan-callout" style="border-left-color: {escape(accent)}; padding: 1.05rem 1.25rem;">
                <div class="srujan-card-header">
                    {trust_badge_html("employee_reported")}
                    <span class="srujan-card-title">Saved feedback #{escape(str(saved.get("feedback_id")))}</span>
                </div>
                <div class="srujan-card-header">
                    {category_pill}
                    {sentiment_pill}
                    {theme_pill}
                </div>
                <div class="srujan-confidence-wrap">
                    <div class="srujan-confidence-label">
                        <span>Confidence</span>
                        <span>{confidence_pct}%</span>
                    </div>
                    <div class="srujan-confidence-track">
                        <div class="srujan-confidence-fill" style="width: {confidence_pct}%;"></div>
                    </div>
                </div>
                {low_conf_note}
            </div>
            """
        )
        if st.button("View in Records", type="secondary"):
            st.session_state["nav_screen"] = "Records"
            st.rerun()


def render_upload_csv() -> None:
    """Screen 3: Batch CSV upload and import report."""
    st.subheader("Upload CSV")
    st.caption(
        "Expected columns: text (required). Optional: created_at, source, "
        "customer, product_area, source_record_id, trust_level, reporter."
    )
    st.download_button(
        "Download sample CSV",
        data=SAMPLE_CSV_DATA,
        file_name="srujan_sample_feedback.csv",
        mime="text/csv",
    )

    uploaded = st.file_uploader("Choose a CSV file", type=["csv"])
    if uploaded is not None and st.button("Import"):
        ok, result = api_client.import_csv(uploaded.name, uploaded.getvalue())
        if not ok:
            st.error(str(result))
            return

        total_rows = int(result.get("total", 0))
        saved_rows = int(result.get("saved", 0))
        dup_rows = int(result.get("duplicates", 0))
        failed_rows = int(result.get("failed", 0))
        callout_row(
            [
                ("Total", str(total_rows)),
                ("Saved", str(saved_rows), COLORS["official_fg"]),
                ("Duplicates", str(dup_rows), COLORS["informal_fg"]),
                (
                    "Failed",
                    str(failed_rows),
                    COLORS["sent_neg_fg"] if failed_rows > 0 else None,
                ),
            ]
        )

        errors = result.get("errors", [])
        if errors:
            st.markdown("**Failed rows**")
            st.dataframe(
                pd.DataFrame(errors)[["row", "reason"]],
                hide_index=True,
                use_container_width=True,
            )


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

    sorted_themes = sorted(themes_data, key=lambda item: item["count"], reverse=True)
    top_theme = sorted_themes[0]
    strong_count = sum(
        1
        for item in themes_data
        if item.get("independent_reporters", 0) >= 3 and item.get("informal_count", 0) >= 3
    )
    total_theme_records = sum(int(item.get("count", 0)) for item in themes_data)
    total_informal = sum(int(item.get("informal_count", 0)) for item in themes_data)
    informal_pct = round((total_informal / total_theme_records) * 100) if total_theme_records > 0 else 0
    callout_row(
        [
            ("Strong-signal themes", f"{strong_count} of {len(themes_data)}"),
            ("Top theme", f"{humanize(top_theme['theme'])} ({top_theme['count']})"),
            ("Informal share", f"{informal_pct}% ({total_informal} notes)"),
        ]
    )

    for item in themes_data:
        is_strong = (
            item.get("independent_reporters", 0) >= 3
            and item.get("informal_count", 0) >= 3
        )
        badge = badge_html("⚡ Strong signal", "signal") if is_strong else ""
        spark_html = sparkline_svg(item.get("trend", []))
        split_html = split_bar_html(item["official_count"], item["informal_count"])
        html_block(
            f"""
            <div class="srujan-card">
                <div class="srujan-theme-row">
                    <div class="srujan-theme-meta">
                        <div class="srujan-card-header">
                            <span class="srujan-card-title">{escape(humanize(item["theme"]))}</span>
                            {badge}
                        </div>
                        <div>
                            <strong>Total:</strong> {item["count"]} &nbsp;|&nbsp;
                            {trust_badge_html("official")} {item["official_count"]} &nbsp;|&nbsp;
                            {trust_badge_html("employee_reported")} {item["informal_count"]} &nbsp;|&nbsp;
                            <strong>Independent reporters:</strong> {item["independent_reporters"]}
                        </div>
                        {split_html}
                    </div>
                    <div class="srujan-theme-spark">{spark_html}</div>
                </div>
            </div>
            """
        )

    st.markdown("**Official vs Employee-reported by theme**")
    trust_rows = []
    for item in themes_data:
        label = humanize(item["theme"])
        trust_rows.append({"theme": label, "Trust": "Official", "count": item["official_count"]})
        trust_rows.append(
            {"theme": label, "Trust": "Employee-reported", "count": item["informal_count"]}
        )
    trust_df = pd.DataFrame(trust_rows)
    trust_chart = (
        alt.Chart(trust_df)
        .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
        .encode(
            y=alt.Y("theme:N", sort="-x", title=None),
            x=alt.X("count:Q", title="Records"),
            color=alt.Color(
                "Trust:N",
                title=None,
                scale=alt.Scale(
                    domain=["Official", "Employee-reported"],
                    range=[COLORS["accent"], COLORS["informal_chart"]],
                ),
            ),
            tooltip=[
                alt.Tooltip("theme:N", title="Theme"),
                alt.Tooltip("Trust:N", title="Trust"),
                alt.Tooltip("count:Q", title="Records"),
            ],
        )
        .properties(height=max(220, len(themes_data) * 32))
    )
    st.altair_chart(style_figure(trust_chart), use_container_width=True)

    theme_names = [item["theme"] for item in themes_data]
    selected_theme = st.selectbox(
        "Select a theme to inspect",
        theme_names,
        format_func=humanize,
    )

    selected_item = next(item for item in themes_data if item["theme"] == selected_theme)
    trend = selected_item.get("trend", [])
    if trend:
        st.markdown(f"**Daily trend for {humanize(selected_theme)}**")
        trend_df = pd.DataFrame(trend)
        trend_df["date_dt"] = pd.to_datetime(trend_df["date"])
        date_axis = alt.Axis(
            format="%d %b",
            labelAngle=0,
            tickCount={"interval": "week", "step": 1},
        )
        trend_chart = (
            alt.Chart(trend_df)
            .mark_line(color=COLORS["accent_bright"], point=True, strokeWidth=2.5)
            .encode(
                x=alt.X("date_dt:T", title=None, axis=date_axis),
                y=alt.Y("count:Q", title="Records"),
                tooltip=[
                    alt.Tooltip("date:N", title="Date"),
                    alt.Tooltip("count:Q", title="Records"),
                ],
            )
            .properties(height=280)
        )
        st.altair_chart(style_figure(trend_chart), use_container_width=True)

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
            "text": r.get("text"),
            "created_at": format_timestamp(r.get("created_at")),
            "Trust": format_trust_cell(r.get("trust_level")),
            "sentiment": format_sentiment_cell(r.get("sentiment")),
            "category": humanize(r.get("category")),
            "source": humanize(r.get("source")),
            "reporter_id": r.get("reporter_id"),
        }
        for r in items
    ]
    st.dataframe(
        style_records_dataframe(pd.DataFrame(rows)),
        column_config=records_column_config(),
        hide_index=True,
        use_container_width=True,
    )
    total_count = int(selected_item.get("count", len(items)))
    if total_count > len(items):
        st.caption(f"Showing {len(items)} of {total_count} records")


def render_records() -> None:
    """Screen 5: Filterable, paginated feedback records table."""
    st.subheader("Records")

    ok_themes, themes_data = api_client.get_themes(include_uncertain=True)
    theme_options = ["All"]
    if ok_themes and isinstance(themes_data, list):
        theme_options.extend([item["theme"] for item in themes_data])

    col1, col2, col3, col4, col5 = st.columns(5)
    format_filter = lambda v: "All" if v == "All" else humanize(v)
    source = col1.selectbox("Source", SOURCE_OPTIONS, format_func=format_filter)
    category = col2.selectbox("Category", CATEGORY_OPTIONS, format_func=format_filter)
    sentiment = col3.selectbox("Sentiment", SENTIMENT_OPTIONS, format_func=format_filter)
    trust_level = col4.selectbox("Trust level", TRUST_OPTIONS, format_func=format_filter)
    theme = col5.selectbox("Theme", theme_options, format_func=format_filter)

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

    off_count = sum(1 for r in items if r.get("trust_level") == "official")
    inf_count = sum(1 for r in items if r.get("trust_level") == "employee_reported")
    neg_count = sum(1 for r in items if r.get("sentiment") == "negative")
    neg_pct = round((neg_count / len(items)) * 100) if items else 0
    callout_row(
        [
            ("Matching records", str(total)),
            ("Official vs Employee-reported", f"{off_count} vs {inf_count}"),
            ("Negative sentiment (page)", f"{neg_pct}% ({neg_count})"),
        ]
    )

    if items:
        display_rows = [
            {
                "text": r.get("text"),
                "feedback_id": r.get("feedback_id"),
                "created_at": format_timestamp(r.get("created_at")),
                "trust_level": format_trust_cell(r.get("trust_level")),
                "sentiment": format_sentiment_cell(r.get("sentiment")),
                "theme": humanize(r.get("theme")),
                "category": humanize(r.get("category")),
                "source": humanize(r.get("source")),
                "confidence": r.get("confidence"),
                "reporter_id": r.get("reporter_id"),
                "product_area": r.get("product_area"),
                "customer": r.get("customer"),
            }
            for r in items
        ]
        st.dataframe(
            style_records_dataframe(pd.DataFrame(display_rows)),
            column_config=records_column_config(),
            hide_index=True,
            use_container_width=True,
        )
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
    apply_theme()

    api_ok, health_info = api_client.check_health()
    screen = render_sidebar(api_ok)

    if screen == "Overview":
        html_block(
            header_html(
                "SRUJAN",
                "Feedback from every source, including hallway conversations, in one place.",
                tag="Synthetic demo data",
            )
        )
    elif screen != "Add feedback":
        html_block(compact_header_html("SRUJAN", screen))

    if not api_ok:
        st.error(
            f"The backend API is not reachable ({health_info}). "
            "Start it from the project root with:\n\n"
            "`uvicorn backend.main:app --reload`"
        )
        html_block(
            footer_html(
                "Synthetic demo data. Suggested actions are advisory and need human review."
            )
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

    html_block(
        footer_html(
            "Synthetic demo data. Suggested actions are advisory and need human review."
        )
    )


if __name__ == "__main__":
    main()

