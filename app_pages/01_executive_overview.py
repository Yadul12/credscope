"""Page 1: Executive Portfolio Overview."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.app_utils.ui_components import (
    BUCKET_COLORS,
    PALETTE,
    check_empty_filter,
    fmt_usd,
    render_page_toolbar,
    style_plotly,
)
from src.config import CREDIT_TIER_ORDER, DELINQUENCY_BUCKET_ORDER

ctx = st.session_state["credscope_data"]
f_snap = ctx["f_snap"]
f_apps = ctx["f_apps"]
kpis = ctx["kpis"]

render_page_toolbar(
    "Credit risk & portfolio quality executive summary as of 2025-12-31 (synthetic dataset)",
    ctx["active_summary"],
)

if check_empty_filter(f_snap, "loans"):
    st.stop()

# Row 1: Primary Portfolio Volume & Quality KPIs (4 equal cards)
row1 = st.columns(4)
with row1[0]:
    st.metric(
        "Total loan disbursement",
        fmt_usd(kpis["total_disbursed"]),
        delta=f"{kpis['n_loans']:,} loans funded",
        delta_color="off",
        border=True,
        height="stretch",
        help="Sum of contractual principal across all disbursed loans matching current filters.",
    )
with row1[1]:
    paid_down_pct = (1 - kpis["outstanding_principal"] / kpis["total_disbursed"]) * 100 if kpis["total_disbursed"] > 0 else 0
    st.metric(
        "Outstanding principal",
        fmt_usd(kpis["outstanding_principal"]),
        delta=f"{paid_down_pct:.1f}% amortized/repaid",
        delta_color="off",
        border=True,
        height="stretch",
        help="Gross unpaid contractual principal on all open loans (Active + Defaulted) as of 2025-12-31.",
    )
with row1[2]:
    st.metric(
        "Collection efficiency",
        f"{kpis['collection_efficiency']:.2f}%",
        delta=f"{kpis['on_time_rate']:.1f}% on-time installments",
        delta_color="off",
        border=True,
        height="stretch",
        help="Cohort-matched regular collections divided by contractual scheduled due through 2025-12-31.",
    )
with row1[3]:
    st.metric(
        "Loan approval rate",
        f"{kpis['approval_rate']:.2f}%",
        delta=f"{kpis['n_approved']:,} / {kpis['n_apps']:,} apps",
        delta_color="off",
        border=True,
        height="stretch",
        help="Approved applications divided by total submitted applications (Approved + Rejected + Withdrawn).",
    )

# Row 2: Credit Risk & Yield KPIs
row2 = st.columns(4)
with row2[0]:
    st.metric(
        "Default rate (90+ DPD)",
        f"{kpis['default_rate']:.2f}%",
        delta=f"{kpis['defaulted_loans']:,} defaulted loans",
        delta_color="off",
        border=True,
        height="stretch",
        help="Percentage of disbursed loans at >= 90 Days Past Due as of 2025-12-31 (Basel III / IFRS 9 Stage 3).",
    )
with row2[1]:
    st.metric(
        "PAR 30 / PAR 90",
        f"{kpis['par30_rate']:.2f}% / {kpis['par90_rate']:.2f}%",
        delta=f"{fmt_usd(kpis['par30_bal'])} at risk (>=30 DPD)",
        delta_color="off",
        border=True,
        height="stretch",
        help="Cumulative Portfolio at Risk: entire open principal of loans >= 30 and >= 90 DPD over open principal.",
    )
with row2[2]:
    st.metric(
        "Weighted avg APR (WAIR)",
        f"{kpis['wair']:.2f}%",
        delta=f"Avg ticket: {fmt_usd(kpis['avg_loan_amount'], compact=False)}",
        delta_color="off",
        border=True,
        height="stretch",
        help="Principal-weighted contractual annual interest rate across filtered disbursed loans.",
    )
with row2[3]:
    st.metric(
        "Post-default recovery rate",
        f"{kpis['recovery_rate']:.2f}%",
        delta=f"{fmt_usd(kpis['recoveries'])} recovered on {fmt_usd(kpis['ead'])} EAD",
        delta_color="off",
        border=True,
        height="stretch",
        help="Total collections agency recoveries divided by Exposure at Default (EAD).",
    )

# Charts Row 1: Exposure vs Risk by Product + Delinquency Waterfall
c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("Portfolio exposure vs. default rate by product")
        prod_agg = (
            f_snap.groupby("product_name", as_index=False)
            .agg(
                loans=("loan_id", "count"),
                disbursed=("principal_amount", "sum"),
                outstanding=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "derived_status"] != "Paid Off"].sum()),
                default_rate=("is_default", lambda s: s.mean() * 100),
                wair=("interest_rate", lambda s: np.average(s, weights=f_snap.loc[s.index, "principal_amount"])),
            )
            .sort_values("outstanding", ascending=False)
        )
        fig_prod = go.Figure()
        fig_prod.add_trace(
            go.Bar(
                x=prod_agg["product_name"],
                y=prod_agg["outstanding"] / 1e6,
                name="Outstanding Principal ($M)",
                marker_color=PALETTE["blue"],
                text=prod_agg["outstanding"].map(lambda v: f"${v/1e6:.1f}M"),
                textposition="outside",
                yaxis="y",
            )
        )
        fig_prod.add_trace(
            go.Scatter(
                x=prod_agg["product_name"],
                y=prod_agg["default_rate"],
                name="Default Rate (%)",
                mode="lines+markers+text",
                marker=dict(color=PALETTE["red"], size=9),
                line=dict(color=PALETTE["red"], width=2.5),
                text=prod_agg["default_rate"].map(lambda v: f"{v:.1f}%"),
                textposition="top center",
                yaxis="y2",
            )
        )
        fig_prod.update_layout(
            yaxis=dict(title="Outstanding Principal ($M)"),
            yaxis2=dict(title="Default Rate (%)", overlaying="y", side="right", showgrid=False, rangemode="tozero"),
        )
        st.plotly_chart(
            style_plotly(fig_prod, height=370),
            width="stretch",
            alt="Outstanding principal and default rate across loan products, highlighting SMB Working Capital risk concentration and Auto Finance resilience",
        )

with c2:
    with st.container(border=True):
        st.subheader("Delinquency bucket waterfall (open principal)")
        bkt = (
            f_snap.groupby("delinquency_bucket", as_index=False)
            .agg(loans=("loan_id", "count"), outstanding=("outstanding_principal", "sum"))
        )
        bkt["delinquency_bucket"] = pd.Categorical(bkt["delinquency_bucket"], categories=DELINQUENCY_BUCKET_ORDER, ordered=True)
        bkt = bkt.sort_values("delinquency_bucket")
        fig_bkt = px.bar(
            bkt,
            x="delinquency_bucket",
            y=bkt["outstanding"] / 1e6,
            color="delinquency_bucket",
            color_discrete_map=BUCKET_COLORS,
            text=bkt.apply(lambda r: f"${r['outstanding']/1e6:.1f}M<br>({r['loans']:,})", axis=1),
            labels={"delinquency_bucket": "Delinquency bucket", "y": "Outstanding principal ($M)"},
        )
        fig_bkt.update_traces(textposition="outside", showlegend=False)
        st.plotly_chart(
            style_plotly(fig_bkt, height=370, legend_top=False),
            width="stretch",
            alt="Outstanding principal and loan counts across mutually exclusive delinquency buckets from Paid Off to 90+ DPD Default",
        )

# Charts Row 2: Monthly Disbursement vs Default Trend + Credit Tier Risk Escalation
c3, c4 = st.columns(2)
with c3:
    with st.container(border=True):
        st.subheader("Monthly origination volume & realized default rate")
        mo = (
            f_snap.groupby("origination_month", as_index=False)
            .agg(
                disbursed=("principal_amount", "sum"),
                loans=("loan_id", "count"),
                default_rate=("is_default", lambda s: s.mean() * 100),
            )
            .sort_values("origination_month")
        )
        fig_mo = go.Figure()
        fig_mo.add_trace(
            go.Bar(
                x=mo["origination_month"],
                y=mo["disbursed"] / 1e6,
                name="Disbursed ($M)",
                marker_color=PALETTE["teal"],
                opacity=0.85,
            )
        )
        fig_mo.add_trace(
            go.Scatter(
                x=mo["origination_month"],
                y=mo["default_rate"],
                name="Cohort Default Rate (%)",
                mode="lines+markers",
                line=dict(color=PALETTE["amber"], width=2.5),
                yaxis="y2",
            )
        )
        fig_mo.update_layout(
            yaxis=dict(title="Disbursed ($M)"),
            yaxis2=dict(title="As-of Default Rate (%)", overlaying="y", side="right", showgrid=False, rangemode="tozero"),
        )
        st.plotly_chart(
            style_plotly(fig_mo, height=360),
            width="stretch",
            alt="Monthly loan disbursement volume and cohort default rates from January 2024 through June 2025",
        )

with c4:
    with st.container(border=True):
        st.subheader("Default rate & PAR 30 escalation by credit tier")
        tier = (
            f_snap.groupby("credit_tier", as_index=False)
            .agg(
                loans=("loan_id", "count"),
                open_p=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "derived_status"] != "Paid Off"].sum()),
                par30_p=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "is_par30"]].sum()),
                default_rate=("is_default", lambda s: s.mean() * 100),
            )
        )
        tier["par30_rate"] = np.where(tier["open_p"] > 0, tier["par30_p"] / tier["open_p"] * 100, 0.0)
        tier["credit_tier"] = pd.Categorical(tier["credit_tier"], categories=CREDIT_TIER_ORDER, ordered=True)
        tier = tier.sort_values("credit_tier")

        fig_tier = go.Figure()
        fig_tier.add_trace(
            go.Bar(
                x=tier["credit_tier"],
                y=tier["default_rate"],
                name="Default Rate (%)",
                marker_color=PALETTE["red"],
                text=tier["default_rate"].map(lambda v: f"{v:.1f}%"),
                textposition="outside",
            )
        )
        fig_tier.add_trace(
            go.Bar(
                x=tier["credit_tier"],
                y=tier["par30_rate"],
                name="PAR 30 (%)",
                marker_color=PALETTE["amber"],
                text=tier["par30_rate"].map(lambda v: f"{v:.1f}%"),
                textposition="outside",
            )
        )
        fig_tier.update_layout(barmode="group", yaxis_title="Percentage (%)")
        st.plotly_chart(
            style_plotly(fig_tier, height=360),
            width="stretch",
            alt="Default rate and PAR 30 across credit score tiers showing steep risk escalation below Prime",
        )

# Product Portfolio Scorecard Table + CSV Download
with st.container(border=True):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader("Product portfolio scorecard")
        csv_bytes = prod_agg.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download product summary (CSV)",
            data=csv_bytes,
            file_name="credscope_product_portfolio_summary.csv",
            mime="text/csv",
            icon=":material/download:",
            key="dl_exec_prod_csv",
        )
    prod_full = (
        f_snap.groupby(["product_name", "is_secured"], as_index=False)
        .agg(
            Loans=("loan_id", "count"),
            Disbursed=("principal_amount", "sum"),
            Outstanding=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "derived_status"] != "Paid Off"].sum()),
            WAIR=("interest_rate", lambda s: np.average(s, weights=f_snap.loc[s.index, "principal_amount"])),
            Coll_Eff=("effective_collected_due", lambda s: s.sum() / max(1.0, f_snap.loc[s.index, "scheduled_total_due"].sum()) * 100),
            Default_Rate=("is_default", lambda s: s.mean() * 100),
            PAR30=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "is_par30"]].sum() / max(1.0, s[f_snap.loc[s.index, "derived_status"] != "Paid Off"].sum()) * 100),
            Recovery_Rate=("recovery_amount_paid", lambda s: s.sum() / max(1.0, f_snap.loc[s.index, "ead_amount"].sum()) * 100),
        )
        .sort_values("Outstanding", ascending=False)
    )
    prod_full["Collateral"] = np.where(prod_full["is_secured"], "Secured", "Unsecured")
    st.dataframe(
        prod_full[["product_name", "Collateral", "Loans", "Disbursed", "Outstanding", "WAIR", "Coll_Eff", "Default_Rate", "PAR30", "Recovery_Rate"]],
        hide_index=True,
        width="stretch",
        column_config={
            "product_name": st.column_config.TextColumn("Loan Product"),
            "Loans": st.column_config.NumberColumn("Loans", format="%d"),
            "Disbursed": st.column_config.NumberColumn("Disbursed ($)", format="$%,.0f"),
            "Outstanding": st.column_config.NumberColumn("Outstanding ($)", format="$%,.0f"),
            "WAIR": st.column_config.NumberColumn("WAIR (%)", format="%.2f%%"),
            "Coll_Eff": st.column_config.NumberColumn("Collection Eff. (%)", format="%.2f%%"),
            "Default_Rate": st.column_config.NumberColumn("Default Rate (%)", format="%.2f%%"),
            "PAR30": st.column_config.NumberColumn("PAR 30 (%)", format="%.2f%%"),
            "Recovery_Rate": st.column_config.NumberColumn("Recovery Rate (%)", format="%.2f%%"),
        },
        alt="Summary scorecard of loan count, exposure, weighted APR, collection efficiency, default rate, PAR 30, and recovery rate by product",
    )
