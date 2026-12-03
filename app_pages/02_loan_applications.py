"""Page 2: Loan Application Analysis."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.app_utils.ui_components import (
    PALETTE,
    check_empty_filter,
    fmt_usd,
    render_page_toolbar,
    style_plotly,
)
from src.config import CREDIT_TIER_ORDER

ctx = st.session_state["credscope_data"]
f_apps = ctx["f_apps"]
kpis = ctx["kpis"]

render_page_toolbar(
    "Underwriting funnel, approval conversion, turnaround efficiency & rejection diagnostics",
    ctx["active_summary"],
)

if check_empty_filter(f_apps, "applications"):
    st.stop()

n_apps = len(f_apps)
n_app = int((f_apps["application_status"] == "Approved").sum())
n_rej = int((f_apps["application_status"] == "Rejected").sum())
n_wdr = int((f_apps["application_status"] == "Withdrawn").sum())
n_disb = int(f_apps["is_disbursed"].sum())
avg_turn = float(f_apps["decision_turnaround_days"].mean())

m1, m2, m3, m4 = st.columns(4)
m1.metric("Submitted applications", f"{n_apps:,}", delta=f"Avg request: {fmt_usd(f_apps['requested_amount'].mean())}", delta_color="off", border=True, height="stretch")
m2.metric("Approval rate", f"{n_app / n_apps * 100:.2f}%", delta=f"{n_app:,} approved", delta_color="off", border=True, height="stretch")
m3.metric("Disbursement pull-through", f"{n_disb / max(1, n_app) * 100:.2f}%", delta=f"{n_disb:,} loans funded", delta_color="off", border=True, height="stretch")
m4.metric("Rejection / withdrawal", f"{n_rej / n_apps * 100:.1f}% / {n_wdr / n_apps * 100:.1f}%", delta=f"Avg turnaround: {avg_turn:.1f} days", delta_color="off", border=True, height="stretch")

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("Underwriting conversion funnel")
        fig_fun = go.Figure(
            go.Funnel(
                y=["Submitted Applications", "Completed Underwriting (Non-Withdrawn)", "Approved Offers", "Disbursed Loans"],
                x=[n_apps, n_apps - n_wdr, n_app, n_disb],
                textinfo="value+percent initial",
                marker=dict(color=[PALETTE["navy"], PALETTE["blue"], PALETTE["teal"], PALETTE["green"]]),
            )
        )
        st.plotly_chart(
            style_plotly(fig_fun, height=360, legend_top=False),
            width="stretch",
            alt="Application conversion funnel from submitted applications through underwriting approval to funded loans",
        )

with c2:
    with st.container(border=True):
        st.subheader("Monthly application volume & approval rate")
        mo = (
            f_apps.groupby("application_month", as_index=False)
            .agg(
                total=("application_id", "count"),
                approved=("application_status", lambda s: (s == "Approved").sum()),
            )
            .sort_values("application_month")
        )
        mo["approval_rate"] = mo["approved"] / mo["total"] * 100
        fig_mo = go.Figure()
        fig_mo.add_trace(go.Bar(x=mo["application_month"], y=mo["total"], name="Applications", marker_color=PALETTE["sky"], opacity=0.8))
        fig_mo.add_trace(
            go.Scatter(
                x=mo["application_month"],
                y=mo["approval_rate"],
                name="Approval Rate (%)",
                mode="lines+markers",
                line=dict(color=PALETTE["navy"], width=2.5),
                yaxis="y2",
            )
        )
        fig_mo.update_layout(
            yaxis=dict(title="Application Count"),
            yaxis2=dict(title="Approval Rate (%)", overlaying="y", side="right", showgrid=False, range=[40, 95]),
        )
        st.plotly_chart(
            style_plotly(fig_mo, height=360),
            width="stretch",
            alt="Monthly application volume and approval rate trend showing looser Q3-Q4 2024 intake followed by H1 2025 tightening",
        )

c3, c4 = st.columns(2)
with c3:
    with st.container(border=True):
        st.subheader("Approval rate by credit tier & product")
        ct = (
            f_apps.groupby(["credit_tier", "product_name"], as_index=False)
            .agg(approval_rate=("application_status", lambda s: (s == "Approved").mean() * 100), apps=("application_id", "count"))
        )
        ct["credit_tier"] = pd.Categorical(ct["credit_tier"], categories=CREDIT_TIER_ORDER, ordered=True)
        ct = ct.sort_values("credit_tier")
        fig_ct = px.bar(
            ct,
            x="credit_tier",
            y="approval_rate",
            color="product_name",
            barmode="group",
            labels={"credit_tier": "Credit tier", "approval_rate": "Approval rate (%)", "product_name": "Product"},
        )
        st.plotly_chart(
            style_plotly(fig_ct, height=370),
            width="stretch",
            alt="Loan approval rate stratified by credit tier and loan product, increasing sharply from Subprime to Super-Prime",
        )

with c4:
    with st.container(border=True):
        st.subheader("Primary underwriting rejection reasons")
        rej_df = f_apps[f_apps["application_status"] == "Rejected"]
        if len(rej_df) > 0:
            rr = (
                rej_df.groupby("rejection_reason", as_index=False)
                .agg(count=("application_id", "count"), avg_score=("credit_score", "mean"), avg_dti=("dti_ratio", "mean"))
                .sort_values("count", ascending=True)
            )
            rr["share_pct"] = rr["count"] / rr["count"].sum() * 100
            fig_rej = px.bar(
                rr,
                x="count",
                y="rejection_reason",
                orientation="h",
                text=rr.apply(lambda r: f"{r['count']:,} ({r['share_pct']:.1f}%)", axis=1),
                color_discrete_sequence=[PALETTE["red"]],
                labels={"count": "Rejected applications", "rejection_reason": ""},
            )
            fig_rej.update_traces(textposition="outside")
            st.plotly_chart(
                style_plotly(fig_rej, height=370, legend_top=False),
                width="stretch",
                alt="Count and percentage share of rejected applications by primary underwriting decline reason",
            )
        else:
            st.info("No rejected applications in this filter slice.")

with st.container(border=True):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader("Channel performance breakdown")
        chan_df = (
            f_apps.groupby("application_channel", as_index=False)
            .agg(
                Applications=("application_id", "count"),
                Approved=("application_status", lambda s: (s == "Approved").sum()),
                Disbursed=("is_disbursed", "sum"),
                Avg_Requested=("requested_amount", "mean"),
                Avg_Credit_Score=("credit_score", "mean"),
                Avg_Turnaround_Days=("decision_turnaround_days", "mean"),
            )
        )
        chan_df["Approval_Rate"] = chan_df["Approved"] / chan_df["Applications"] * 100
        chan_df["Pull_Through"] = chan_df["Disbursed"] / chan_df["Approved"].replace(0, 1) * 100
        st.download_button(
            "Download channel funnel (CSV)",
            data=chan_df.to_csv(index=False).encode("utf-8"),
            file_name="credscope_application_channels.csv",
            mime="text/csv",
            icon=":material/download:",
            key="dl_apps_csv",
        )
    st.dataframe(
        chan_df,
        hide_index=True,
        width="stretch",
        column_config={
            "application_channel": "Channel",
            "Applications": st.column_config.NumberColumn("Applications", format="%d"),
            "Approved": st.column_config.NumberColumn("Approved", format="%d"),
            "Disbursed": st.column_config.NumberColumn("Disbursed", format="%d"),
            "Approval_Rate": st.column_config.NumberColumn("Approval Rate (%)", format="%.2f%%"),
            "Pull_Through": st.column_config.NumberColumn("Pull-Through (%)", format="%.2f%%"),
            "Avg_Requested": st.column_config.NumberColumn("Avg Request ($)", format="$%,.0f"),
            "Avg_Credit_Score": st.column_config.NumberColumn("Avg Score", format="%.0f"),
            "Avg_Turnaround_Days": st.column_config.NumberColumn("Avg Days", format="%.2f"),
        },
        alt="Application volume, approval rate, pull-through rate, and turnaround time by acquisition channel",
    )
