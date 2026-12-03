"""Page 4: Repayment Performance."""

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

ctx = st.session_state["credscope_data"]
f_snap = ctx["f_snap"]
f_rep = ctx["f_rep"]
kpis = ctx["kpis"]
monthly_rep_full = ctx["datasets"]["monthly_repayments"]

render_page_toolbar(
    "24-month cash collection velocity, collection efficiency, payment channels & lateness trends",
    ctx["active_summary"],
)

if check_empty_filter(f_snap, "loans"):
    st.stop()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total repayments collected", fmt_usd(kpis["total_repayments"]), delta=f"Interest: {fmt_usd(kpis['interest_income'])}", delta_color="off", border=True, height="stretch")
m2.metric("Collection efficiency", f"{kpis['collection_efficiency']:.2f}%", delta="Cohort-matched regular cash / due", delta_color="off", border=True, height="stretch")
m3.metric("On-time payment rate", f"{kpis['on_time_rate']:.2f}%", delta=f"Overdue installments: {kpis['overdue_rate']:.2f}%", delta_color="off", border=True, height="stretch")
late_fees = float(f_snap["total_late_fees_paid"].sum())
m4.metric("Late fees & recoveries", fmt_usd(late_fees + kpis["recoveries"]), delta=f"Fees: {fmt_usd(late_fees)} | Recov: {fmt_usd(kpis['recoveries'])}", delta_color="off", border=True, height="stretch")

# Monthly cash collection breakdown from filtered repayment transactions
if len(f_rep) > 0:
    rep_mo = (
        f_rep.assign(payment_month=lambda d: d["payment_date"].dt.to_period("M").astype(str))
        .groupby("payment_month", as_index=False)
        .agg(
            total_cash=("amount_paid", "sum"),
            principal=("principal_paid", "sum"),
            interest=("interest_paid", "sum"),
            late_fees=("late_fee_paid", "sum"),
            txns=("repayment_id", "count"),
            late_or_partial=("payment_type", lambda s: s.isin(["Late", "Partial"]).sum()),
            avg_days_late=("days_late", "mean"),
        )
        .sort_values("payment_month")
    )
    rep_mo["late_share_pct"] = rep_mo["late_or_partial"] / rep_mo["txns"] * 100

    c1, c2 = st.columns(2)
    with c1:
        with st.container(border=True):
            st.subheader("Monthly cash collections: principal vs. interest ($M)")
            fig_cash = go.Figure()
            fig_cash.add_trace(go.Bar(x=rep_mo["payment_month"], y=rep_mo["principal"] / 1e6, name="Principal Collected ($M)", marker_color=PALETTE["blue"]))
            fig_cash.add_trace(go.Bar(x=rep_mo["payment_month"], y=rep_mo["interest"] / 1e6, name="Interest Collected ($M)", marker_color=PALETTE["teal"]))
            fig_cash.update_layout(barmode="stack", yaxis_title="Cash Collected ($M)")
            st.plotly_chart(
                style_plotly(fig_cash, height=370),
                width="stretch",
                alt="Monthly principal and interest cash collections over the 24-month observation period",
            )

    with c2:
        with st.container(border=True):
            st.subheader("Late/partial payment incidence & average days late")
            fig_late = go.Figure()
            fig_late.add_trace(
                go.Bar(
                    x=rep_mo["payment_month"],
                    y=rep_mo["late_share_pct"],
                    name="Late / Partial Txn Share (%)",
                    marker_color=PALETTE["amber"],
                    opacity=0.8,
                )
            )
            fig_late.add_trace(
                go.Scatter(
                    x=rep_mo["payment_month"],
                    y=rep_mo["avg_days_late"],
                    name="Avg Days Late (All Txns)",
                    mode="lines+markers",
                    line=dict(color=PALETTE["red"], width=2.5),
                    yaxis="y2",
                )
            )
            fig_late.update_layout(
                yaxis=dict(title="Late / Partial Share (%)"),
                yaxis2=dict(title="Average Days Late", overlaying="y", side="right", showgrid=False),
            )
            st.plotly_chart(
                style_plotly(fig_late, height=370),
                width="stretch",
                alt="Monthly late or partial payment share and average payment delay across the 24-month repayment history",
            )

    c3, c4 = st.columns(2)
    with c3:
        with st.container(border=True):
            st.subheader("Cash flow composition by payment type")
            pt = (
                f_rep.groupby("payment_type", as_index=False)
                .agg(amount=("amount_paid", "sum"), txns=("repayment_id", "count"))
                .sort_values("amount", ascending=False)
            )
            fig_pt = px.pie(
                pt,
                names="payment_type",
                values="amount",
                hole=0.45,
                color_discrete_sequence=[PALETTE["blue"], PALETTE["amber"], PALETTE["teal"], PALETTE["purple"], PALETTE["red"]],
            )
            fig_pt.update_traces(textposition="inside", textinfo="percent+label")
            st.plotly_chart(
                style_plotly(fig_pt, height=350, legend_top=False),
                width="stretch",
                alt="Proportional breakdown of total repayment dollars across Scheduled, Late, Prepayment, Recovery, and Partial transactions",
            )

    with c4:
        with st.container(border=True):
            st.subheader("Collection efficiency & on-time rate by product")
            pe = (
                f_snap.groupby("product_name", as_index=False)
                .agg(
                    coll_eff=("effective_collected_due", lambda s: s.sum() / max(1.0, f_snap.loc[s.index, "scheduled_total_due"].sum()) * 100),
                    on_time=("on_time_installments", lambda s: s.sum() / max(1.0, f_snap.loc[s.index, "installments_due_count"].sum()) * 100),
                )
                .sort_values("coll_eff", ascending=False)
            )
            fig_pe = go.Figure()
            fig_pe.add_trace(go.Bar(x=pe["product_name"], y=pe["coll_eff"], name="Collection Efficiency (%)", marker_color=PALETTE["teal"], text=pe["coll_eff"].map(lambda v: f"{v:.1f}%"), textposition="outside"))
            fig_pe.add_trace(go.Bar(x=pe["product_name"], y=pe["on_time"], name="On-Time Installment Rate (%)", marker_color=PALETTE["sky"], text=pe["on_time"].map(lambda v: f"{v:.1f}%"), textposition="outside"))
            fig_pe.update_layout(barmode="group", yaxis=dict(title="Rate (%)", range=[55, 105]))
            st.plotly_chart(
                style_plotly(fig_pe, height=350),
                width="stretch",
                alt="Collection efficiency and on-time installment payment rates across all six loan products",
            )

    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment="center"):
            st.subheader("Payment channel summary")
            ch = (
                f_rep.groupby(["payment_channel", "payment_type"], as_index=False)
                .agg(Transactions=("repayment_id", "count"), Total_Cash=("amount_paid", "sum"), Avg_Days_Late=("days_late", "mean"))
                .sort_values("Total_Cash", ascending=False)
            )
            st.download_button(
                "Download repayment channel report (CSV)",
                data=ch.to_csv(index=False).encode("utf-8"),
                file_name="credscope_repayment_channels.csv",
                mime="text/csv",
                icon=":material/download:",
                key="dl_rep_csv",
            )
        st.dataframe(
            ch,
            hide_index=True,
            width="stretch",
            column_config={
                "payment_channel": "Payment Channel",
                "payment_type": "Payment Type",
                "Transactions": st.column_config.NumberColumn("Transactions", format="%d"),
                "Total_Cash": st.column_config.NumberColumn("Cash Collected ($)", format="$%,.2f"),
                "Avg_Days_Late": st.column_config.NumberColumn("Avg Days Late", format="%.2f"),
            },
            alt="Repayment transaction counts, total cash collected, and average delay across payment channels and types",
        )
