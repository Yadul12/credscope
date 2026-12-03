"""Page 8: Business Insights & Executive Downloads."""

from __future__ import annotations

import os
import pandas as pd
import streamlit as st

from src.app_utils.data_loader import (
    get_excel_workbook_bytes,
    load_executive_report_markdown,
    load_metric_definitions_markdown,
    load_sql_results,
)
from src.app_utils.ui_components import render_page_toolbar
from src.config import GITHUB_EXCEL_RAW_URL

ctx = st.session_state["credscope_data"]
render_page_toolbar(
    "Executive credit risk findings, SQL audit evidence, governance & downloadable deliverables",
    ctx["active_summary"],
)

# Download Center for Executives
with st.container(border=True):
    st.subheader("Deliverables & report download center")
    dl_cols = st.columns(3)
    report_md = load_executive_report_markdown()
    metric_md = load_metric_definitions_markdown()
    excel_bytes = get_excel_workbook_bytes()

    is_vercel = bool(os.getenv("VERCEL"))
    with dl_cols[0]:
        if is_vercel:
            st.link_button(
                "Executive BI report (Markdown)",
                url="/api/downloads/executive-report.md",
                icon=":material/download:",
                width="stretch",
            )
        else:
            st.download_button(
                "Executive BI report (Markdown)",
                data=report_md.encode("utf-8"),
                file_name="CredScope_Executive_BI_Report.md",
                mime="text/markdown",
                icon=":material/download:",
                width="stretch",
                key="dl_exec_report_md",
                disabled=not bool(report_md),
            )
    with dl_cols[1]:
        if excel_bytes is not None and not is_vercel:
            st.download_button(
                "Formatted Excel workbook (.xlsx)",
                data=excel_bytes,
                file_name="CredScope_Credit_Risk_Workbook.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                icon=":material/download:",
                width="stretch",
                key="dl_excel_xlsx",
            )
        else:
            st.link_button(
                "Formatted Excel workbook (.xlsx)",
                url=GITHUB_EXCEL_RAW_URL,
                icon=":material/download:",
                width="stretch",
            )
    with dl_cols[2]:
        if is_vercel:
            st.link_button(
                "Canonical metric definitions (MD)",
                url="/api/downloads/metric-definitions.md",
                icon=":material/download:",
                width="stretch",
            )
        else:
            st.download_button(
                "Canonical metric definitions (MD)",
                data=metric_md.encode("utf-8"),
                file_name="CredScope_Metric_Definitions.md",
                mime="text/markdown",
                icon=":material/download:",
                width="stretch",
                key="dl_metric_defs_md",
            )

# Interactive View Switcher (segmented control prevents heavy hidden tab rendering!)
section = st.segmented_control(
    "Insights section",
    ["Executive BI report (14 findings)", "SQL query evidence browser (38 queries)", "Canonical metric definitions"],
    default="Executive BI report (14 findings)",
    key="insights_section_ctrl",
    label_visibility="collapsed",
)

if section == "Executive BI report (14 findings)":
    with st.container(border=True):
        if report_md:
            st.markdown(report_md)
        else:
            st.info("Executive report file is being generated.")

elif section == "SQL query evidence browser (38 queries)":
    sql_payload = load_sql_results()
    results = sql_payload.get("results", [])
    if results:
        options = [f"{r['query_id']} — {r['title']}" for r in results]
        selected_label = st.selectbox("Select an executed PostgreSQL analytical query", options=options, key="sql_browser_sel")
        chosen = results[options.index(selected_label)]
        with st.container(border=True):
            st.markdown(f"### {chosen['query_id']}: {chosen['title']}")
            st.markdown(f"**Business question:** {chosen['business_question']}")
            st.markdown(f"**SQL approach:** {chosen['explanation']}")
            st.markdown(f"**Expected interpretation:** {chosen['expected_interpretation']}")
            st.caption(f"Live PostgreSQL execution: {chosen['row_count']} rows returned in {chosen['execution_ms']} ms")
            df_q = pd.DataFrame(chosen["rows"])
            st.dataframe(
                df_q,
                hide_index=True,
                width="stretch",
                alt=f"Executed PostgreSQL query output for {chosen['query_id']}: {chosen['title']}",
            )
            st.download_button(
                f"Download {chosen['query_id']} results (CSV)",
                data=df_q.to_csv(index=False).encode("utf-8"),
                file_name=f"credscope_{chosen['query_id'].lower()}_results.csv",
                mime="text/csv",
                icon=":material/download:",
                key="dl_selected_sql_csv",
            )
    else:
        st.warning("No executed SQL query results found.")

else:
    with st.container(border=True):
        st.markdown(metric_md)
