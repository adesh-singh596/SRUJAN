"""Customer Insights screen for the SRUJAN Streamlit dashboard."""

from html import escape
from typing import Any

import pandas as pd
import streamlit as st

import api_client
from theme import (
    badge_html,
    callout_row,
    evidence_tags_html,
    format_sentiment_cell,
    format_timestamp,
    format_trust_cell,
    html_block,
    humanize,
    records_column_config,
    style_records_dataframe,
    trust_badge_html,
)


def _friendly_trust(trust_level: str) -> str:
    """Convert internal trust_level into 'Official' or 'Employee-reported'."""
    if trust_level == "official":
        return "Official"
    if trust_level == "employee_reported":
        return "Employee-reported"
    return trust_level


def _render_point_section(title: str, points: list[dict[str, Any]], advisory: bool = False) -> None:
    """Render one insight section with bullet points and inline evidence ID tags."""
    if advisory:
        html_block(
            f"<h4>{escape(title)} {badge_html('Advisory, needs human review', kind='advisory')}</h4>"
        )
    else:
        st.markdown(f"#### {escape(title)}")

    if not points:
        st.caption("None identified.")
        return

    for item in points:
        text = escape(str(item.get("point", "")))
        tags = evidence_tags_html(item.get("evidence", []))
        html_block(f"<p style='margin: 0.25rem 0;'>• {text} {tags}</p>")


def _render_supporting_records(record_ids: list[int]) -> None:
    """Render the Supporting records expander fetching rows by ID via the API."""
    with st.expander("Supporting records"):
        if not record_ids:
            st.info("No supporting records for this customer.")
            return

        ok, records = api_client.get_records_by_ids(record_ids)
        if not ok:
            st.error(str(records))
            return

        if not records:
            st.info("No matching records returned by the API.")
            return

        rows = [
            {
                "text": r.get("text"),
                "feedback_id": r.get("feedback_id"),
                "created_at": format_timestamp(r.get("created_at")),
                "trust_level": format_trust_cell(r.get("trust_level")),
                "sentiment": format_sentiment_cell(r.get("sentiment")),
                "theme": humanize(r.get("theme")),
                "category": humanize(r.get("category")),
                "source": humanize(r.get("source")),
            }
            for r in records
        ]
        st.dataframe(
            style_records_dataframe(pd.DataFrame(rows)),
            column_config=records_column_config(),
            hide_index=True,
            use_container_width=True,
        )


def render_customer_insights() -> None:
    """Render the Customer Insights screen."""
    st.subheader("Customer insights")
    st.write("Per-customer insight from the feedback we hold, with every point linked to its source records.")

    # Always refresh customer list so newly captured notes appear immediately.
    ok_cust, customers = api_client.get_customers()
    if not ok_cust:
        st.error(str(customers))
        return

    if not customers:
        st.info("No customer-linked feedback records found yet.")
        return

    options = [c["customer"] for c in customers]
    counts_by_name = {c["customer"]: c["record_count"] for c in customers}

    selected_customer = st.selectbox(
        "Select a customer",
        options=options,
        format_func=lambda name: f"{name} ({counts_by_name[name]} records)",
    )
    selected_count = counts_by_name[selected_customer]

    cache = st.session_state.setdefault("customer_insights", {})

    if st.button("Generate insight", type="primary"):
        with st.spinner(f"Analysing {selected_count} records..."):
            ok_ins, insight = api_client.get_customer_insight(selected_customer)
        if not ok_ins:
            st.error(str(insight))
            return
        cache[selected_customer] = insight

    insight = cache.get(selected_customer)
    if not insight:
        st.caption("Click 'Generate insight' to analyse this customer's feedback.")
        return

    status = insight.get("status")
    mode = insight.get("mode")

    evidence_points = (
        len(insight.get("stated_preferences", []))
        + len(insight.get("recurring_issues", []))
        + len(insight.get("suggested_actions", []))
    )
    answer_source = "Rules-based" if mode == "fallback" else "AI"
    callout_row(
        [
            ("Records analysed", str(insight.get("record_count", 0))),
            ("Evidence-linked points", str(evidence_points)),
            ("Answer source", answer_source),
        ]
    )

    html_block(
        f'<div class="srujan-card-header" style="margin-top: 0.25rem;">'
        f'{trust_badge_html("official")} {escape(str(insight.get("official_count", 0)))}'
        f'{trust_badge_html("employee_reported")} {escape(str(insight.get("employee_reported_count", 0)))}'
        f"</div>"
    )

    if status == "insufficient_data":
        st.info(insight.get("message", "Not enough records to generate insights yet."))
    elif status == "ok":
        if mode == "fallback":
            note = insight.get("note", "")
            warning_text = "AI unavailable, showing a rules-based summary"
            if note:
                warning_text = f"{warning_text}\n\n{note}"
            st.warning(warning_text)

        if insight.get("label"):
            st.info(insight["label"])

        if insight.get("summary"):
            st.markdown(insight["summary"])

        _render_point_section("Stated preferences", insight.get("stated_preferences", []))
        _render_point_section("Recurring issues", insight.get("recurring_issues", []))
        _render_point_section(
            "Suggested next steps",
            insight.get("suggested_actions", []),
            advisory=True,
        )

        rejected = insight.get("rejected_points", 0)
        if rejected > 0:
            st.caption(f"{rejected} unsupported points were removed automatically.")

    _render_supporting_records(insight.get("record_ids", []))

