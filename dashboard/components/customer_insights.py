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


SUGGESTED_QUESTIONS = (
    "What are this customer's main complaints?",
    "What do they like?",
    "What should I raise in my next call?",
    "Draft a follow-up message to this customer",
    "What tools could help us fix their main issue?",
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
            f'<h4 style="margin-top: 0.75rem;">{escape(title)} '
            f"{badge_html('Advisory, needs human review', kind='advisory')}</h4>"
        )
    else:
        html_block(f'<h4 style="margin-top: 0.75rem;">{escape(title)}</h4>')

    if not points:
        st.caption("None identified.")
        return

    items_html = "".join(
        f'<div class="srujan-card" style="margin: 0.45rem 0; padding: 0.75rem 1rem;">'
        f'<span>• {escape(str(item.get("point", "")))}</span> '
        f'{evidence_tags_html(item.get("evidence", []))}'
        f"</div>"
        for item in points
    )
    html_block(items_html)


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
    insufficient_msg = ""
    if not insight:
        st.caption("Click 'Generate insight' to analyse this customer's feedback.")
    else:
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
            insufficient_msg = insight.get("message", "Not enough records to generate insights yet.")
            st.info(insufficient_msg)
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
                html_block(
                    '<div class="srujan-callout">'
                    '<div class="srujan-callout-label">Summary</div>'
                    f'<div class="srujan-callout-value" style="font-weight: 400; font-size: 0.98rem;">'
                    f'{escape(str(insight["summary"]))}'
                    "</div></div>"
                )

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

    st.divider()
    _render_customer_chat(selected_customer, insufficient_msg)


def _render_customer_chat(customer: str, insufficient_msg: str = "") -> None:
    """Render the per-customer follow-up chat panel."""
    chat_store = st.session_state.setdefault("customer_chats", {})
    messages: list[dict[str, Any]] = chat_store.setdefault(customer, [])
    insufficient_store = st.session_state.setdefault("customer_chat_insufficient", {})

    header_col, clear_col = st.columns([5, 1])
    with header_col:
        st.markdown("#### Ask about this customer")
    with clear_col:
        if st.button("Clear chat", key=f"clear_chat_{customer}", type="secondary"):
            chat_store[customer] = []
            insufficient_store.pop(customer, None)
            st.rerun()

    html_block(
        '<p class="srujan-muted-note" style="margin-top: 0;">'
        + escape("Answers use only this customer's feedback. Employee-reported notes are unverified.")
        + "</p>"
    )

    allow_general = st.checkbox(
        "Allow general answers (not from this customer's feedback)",
        value=True,
        key=f"chat_allow_general_{customer}",
    )
    scope = "open" if allow_general else "records_only"

    for msg in messages:
        role = msg.get("role", "assistant")
        with st.chat_message(role):
            if role == "assistant" and msg.get("mode") == "fallback":
                st.warning("AI unavailable right now.")
                note = str(msg.get("note") or "").strip()
                if note:
                    html_block(
                        '<p class="srujan-muted-note" style="margin-top: -0.35rem; margin-bottom: 0.5rem;">'
                        + escape(note)
                        + "</p>"
                    )

            st.write(msg.get("content", ""))

            if role == "assistant":
                answer_type = msg.get("answer_type") or "records"
                mode = msg.get("mode", "")
                source_label = "AI" if mode == "llm" else ("Rules-based" if mode == "fallback" else "")
                meta_parts: list[str] = []

                if answer_type == "general":
                    tags_html = ""
                    meta_parts.append(
                        '<span class="srujan-chat-badge-general">'
                        + escape("General knowledge, not from this customer's feedback")
                        + "</span>"
                    )
                else:
                    tags_html = evidence_tags_html(msg.get("evidence", []))
                    type_label = (
                        "Records + general knowledge"
                        if answer_type == "mixed"
                        else "From records"
                    )
                    meta_parts.append(
                        f'<span class="srujan-chat-meta">{escape(type_label)}</span>'
                    )

                if source_label:
                    meta_parts.append(
                        f'<span class="srujan-chat-meta">· {escape(source_label)}</span>'
                        if meta_parts
                        else f'<span class="srujan-chat-meta">{escape(source_label)}</span>'
                    )

                footer_parts = ([tags_html] if tags_html else []) + meta_parts
                if footer_parts:
                    html_block(f'<div class="srujan-chat-footer">{"".join(footer_parts)}</div>')

    active_insufficient = insufficient_store.get(customer) or insufficient_msg
    is_insufficient = bool(active_insufficient)
    if is_insufficient:
        st.info(active_insufficient)

    chip_cols = st.columns(len(SUGGESTED_QUESTIONS))
    for idx, chip_text in enumerate(SUGGESTED_QUESTIONS):
        with chip_cols[idx]:
            if st.button(
                chip_text,
                key=f"chat_chip_{customer}_{idx}",
                type="secondary",
                disabled=is_insufficient,
                use_container_width=True,
            ):
                st.session_state["pending_chat_question"] = {
                    "customer": customer,
                    "question": chip_text,
                }
                st.rerun()

    typed_question = st.chat_input(
        "Ask a follow-up question about this customer...",
        key=f"chat_input_{customer}",
        disabled=is_insufficient,
    )

    pending = st.session_state.get("pending_chat_question")
    queued_question = ""
    if isinstance(pending, dict) and pending.get("customer") == customer:
        queued_question = str(pending.get("question", ""))
        st.session_state.pop("pending_chat_question", None)

    question = (queued_question or typed_question or "").strip()
    if not question:
        return

    history_payload = [
        {"role": m["role"], "content": m["content"]}
        for m in messages[-6:]
        if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)
    ]

    current_insight = st.session_state.get("customer_insights", {}).get(customer)

    with st.spinner("Thinking..."):
        ok, resp = api_client.ask_customer(
            customer,
            question,
            history_payload,
            insight=current_insight,
            scope=scope,
        )

    if not ok:
        st.error(str(resp))
        return

    resp_status = resp.get("status")
    if resp_status == "invalid":
        st.warning(resp.get("message") or resp.get("answer") or "Please enter a valid question.")
        return

    messages.append({"role": "user", "content": question})

    if resp_status == "insufficient_data":
        insufficient_store[customer] = (
            resp.get("message")
            or resp.get("answer")
            or "Not enough feedback records to answer questions for this customer."
        )

    messages.append(
        {
            "role": "assistant",
            "content": resp.get("answer", ""),
            "evidence": resp.get("evidence", []),
            "mode": resp.get("mode", ""),
            "answer_type": resp.get("answer_type", "records"),
            "note": resp.get("note", ""),
            "status": resp_status,
        }
    )
    st.rerun()

