"""Page 3: Loan Disbursement Analysis."""

from __future__ import annotations

import numpy as np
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
kpis = ctx["kpis"]

render_page_toolbar(
    "Capital deployment velocity, ticket size distribution, pricing spread & concentration",
    ctx["active_summary"],
)

if check_empty_filter(f_snap, "loans"):
    st.stop()

orig_fees = float(f_snap["origination_fee"].sum())
med_ticket = float(f_snap["principal_amount"].median())

m1, m2, m3, m4 = st.columns(4)
m1.metric("Total capital disbursed", fmt_usd(kpis["total_disbursed"]), delta=f"{kpis['n_loans']:,} funded loans", delta_color="off", border=True, height="stretch")
m2.metric("Average / median ticket", fmt_usd(kpis["avg_loan_amount"], compact=False), delta=f"Median: {fmt_usd(med_ticket, compact=False)}", delta_color="off", border=True, height="stretch")
m3.metric("Weighted avg APR (WAIR)", f"{kpis['wair']:.2f}%", delta=f"Simple avg: {kpis['avg_apr']:.2f}%", delta_color="off", border=True, height="stretch")
m4.metric("Origination fee revenue", fmt_usd(orig_fees), delta=f"{orig_fees / max(1, kpis['total_disbursed']) * 100:.2f}% effective fee rate", delta_color="off", border=True, height="stretch")

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("Monthly & cumulative capital deployed ($M)")
        mo = (
            f_snap.groupby("origination_month", as_index=False)
            .agg(disbursed=("principal_amount", "sum"), loans=("loan_id", "count"))
            .sort_values("origination_month")
        )
        mo["cum_disbursed"] = mo["disbursed"].cumsum()
        fig_cum = go.Figure()
        fig_cum.add_trace(go.Bar(x=mo["origination_month"], y=mo["disbursed"] / 1e6, name="Monthly Disbursed ($M)", marker_color=PALETTE["blue"]))
        fig_cum.add_trace(
            go.Scatter(
                x=mo["origination_month"],
                y=mo["cum_disbursed"] / 1e6,
                name="Cumulative Disbursed ($M)",
                mode="lines+markers",
                line=dict(color=PALETTE["teal"], width=2.5),
                yaxis="y2",
            )
        )
        fig_cum.update_layout(
            yaxis=dict(title="Monthly Disbursed ($M)"),
            yaxis2=dict(title="Cumulative ($M)", overlaying="y", side="right", showgrid=False),
        )
        st.plotly_chart(
            style_plotly(fig_cum, height=370),
            width="stretch",
            alt="Monthly loan disbursement volume alongside cumulative capital deployed across the 18-month origination period",
        )

with c2:
    with st.container(border=True):
        st.subheader("Loan principal distribution by product ($K)")
        fig_box = px.box(
            f_snap,
            y="product_name",
            x=f_snap["principal_amount"] / 1000,
            color="product_name",
            labels={"x": "Principal amount ($ Thousands)", "product_name": ""},
        )
        fig_box.update_layout(showlegend=False)
        st.plotly_chart(
            style_plotly(fig_box, height=370, legend_top=False),
            width="stretch",
            alt="Distribution of disbursed loan ticket sizes across all six products, showing SMB Working Capital's wide high-value range",
        )

c3, c4 = st.columns(2)
with c3:
    with st.container(border=True):
        st.subheader("Disbursement mix by tenure & product")
        ten_p = (
            f_snap.groupby(["tenure_months", "product_name"], as_index=False)
            .agg(disbursed=("principal_amount", "sum"))
        )
        ten_p["tenure_label"] = ten_p["tenure_months"].astype(str) + " mo"
        fig_tp = px.bar(
            ten_p,
            x="tenure_label",
            y=ten_p["disbursed"] / 1e6,
            color="product_name",
            labels={"tenure_label": "Contractual tenure", "y": "Disbursed principal ($M)", "product_name": "Product"},
        )
        st.plotly_chart(
            style_plotly(fig_tp, height=360),
            width="stretch",
            alt="Stacked bar breakdown of total disbursed capital across contractual loan tenures and loan products",
        )

with c4:
    with st.container(border=True):
        st.subheader("Regional exposure & average pricing")
        reg = (
            f_snap.groupby(["region", "housing_status"], as_index=False)
            .agg(
                disbursed=("principal_amount", "sum"),
                outstanding=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "derived_status"] != "Paid Off"].sum()),
                loans=("loan_id", "count"),
            )
        )
        fig_reg = px.bar(
            reg,
            x="region",
            y=reg["outstanding"] / 1e6,
            color="housing_status",
            barmode="group",
            labels={"region": "Region", "y": "Outstanding principal ($M)", "housing_status": "Housing"},
        )
        st.plotly_chart(
            style_plotly(fig_reg, height=360),
            width="stretch",
            alt="Outstanding principal exposure across geographic regions grouped by borrower housing status",
        )

with st.container(border=True):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader("Top 15 largest individual loan exposures")
        top_loans = f_snap.nlargest(15, "outstanding_principal")[
            ["loan_id", "customer_id", "product_name", "disbursement_date", "tenure_months",
             "principal_amount", "outstanding_principal", "interest_rate", "credit_score", "delinquency_bucket"]
        ].copy()
        top_loans["disbursement_date"] = top_loans["disbursement_date"].dt.strftime("%Y-%m-%d")
        st.download_button(
            "Download top exposures (CSV)",
            data=top_loans.to_csv(index=False).encode("utf-8"),
            file_name="credscope_top_exposures.csv",
            mime="text/csv",
            icon=":material/download:",
            key="dl_disb_csv",
        )
    st.dataframe(
        top_loans,
        hide_index=True,
        width="stretch",
        column_config={
            "principal_amount": st.column_config.NumberColumn("Disbursed ($)", format="$%,.0f"),
            "outstanding_principal": st.column_config.NumberColumn("Outstanding ($)", format="$%,.0f"),
            "interest_rate": st.column_config.NumberColumn("APR (%)", format="%.2f%%"),
        },
        alt="Top 15 individual loans ranked by current outstanding principal exposure",
    )
