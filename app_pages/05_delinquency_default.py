"""Page 5: Delinquency & Default Analysis."""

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
from src.config import DELINQUENCY_BUCKET_ORDER

ctx = st.session_state["credscope_data"]
f_snap = ctx["f_snap"]
kpis = ctx["kpis"]

render_page_toolbar(
    "DPD aging buckets, PAR 30/60/90 exposure, tenure correlation, recoveries & pre-default watchlist",
    ctx["active_summary"],
)

if check_empty_filter(f_snap, "loans"):
    st.stop()

m1, m2, m3, m4 = st.columns(4)
m1.metric("PAR 30", f"{kpis['par30_rate']:.2f}%", delta=fmt_usd(kpis["par30_bal"]), delta_color="off", border=True, height="stretch")
m2.metric("PAR 60", f"{kpis['par60_rate']:.2f}%", delta=fmt_usd(kpis["par60_bal"]), delta_color="off", border=True, height="stretch")
m3.metric("PAR 90 (NPL ratio)", f"{kpis['par90_rate']:.2f}%", delta=fmt_usd(kpis["par90_bal"]), delta_color="off", border=True, height="stretch")
m4.metric("Recovery rate on EAD", f"{kpis['recovery_rate']:.2f}%", delta=f"Net unrecovered: {fmt_usd(kpis['ead'] - kpis['recoveries'])}", delta_color="off", border=True, height="stretch")

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("PAR 30 / PAR 60 / PAR 90 by loan product")
        pp = (
            f_snap.groupby("product_name", as_index=False)
            .agg(
                open_p=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "derived_status"] != "Paid Off"].sum()),
                par30_p=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "is_par30"]].sum()),
                par60_p=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "is_par60"]].sum()),
                par90_p=("outstanding_principal", lambda s: s[f_snap.loc[s.index, "is_par90"]].sum()),
            )
        )
        for col, num in [("PAR 30", "par30_p"), ("PAR 60", "par60_p"), ("PAR 90", "par90_p")]:
            pp[col] = np.where(pp["open_p"] > 0, pp[num] / pp["open_p"] * 100, 0.0)
        pp = pp.sort_values("PAR 30", ascending=False)
        fig_par = go.Figure()
        fig_par.add_trace(go.Bar(x=pp["product_name"], y=pp["PAR 30"], name="PAR 30 (%)", marker_color=PALETTE["amber"]))
        fig_par.add_trace(go.Bar(x=pp["product_name"], y=pp["PAR 60"], name="PAR 60 (%)", marker_color="#EA580C"))
        fig_par.add_trace(go.Bar(x=pp["product_name"], y=pp["PAR 90"], name="PAR 90 (%)", marker_color=PALETTE["red"]))
        fig_par.update_layout(barmode="group", yaxis_title="Portfolio at Risk (%)")
        st.plotly_chart(
            style_plotly(fig_par, height=370),
            width="stretch",
            alt="Cumulative PAR 30, PAR 60, and PAR 90 ratios across loan products showing highest risk in SMB Working Capital and unsecured lines",
        )

with c2:
    with st.container(border=True):
        st.subheader("Loan tenure vs. delinquency & default (product-controlled)")
        view_mode = st.segmented_control(
            "Tenure breakdown view",
            ["Portfolio overall", "By loan product"],
            default="Portfolio overall",
            key="delinq_tenure_mode",
            label_visibility="collapsed",
        )
        if view_mode == "Portfolio overall":
            ten = (
                f_snap.groupby("tenure_months", as_index=False)
                .agg(
                    loans=("loan_id", "count"),
                    default_rate=("is_default", lambda s: s.mean() * 100),
                    dpd30_loan_rate=("is_par30", lambda s: s.mean() * 100),
                )
                .sort_values("tenure_months")
            )
            fig_t = go.Figure()
            fig_t.add_trace(go.Scatter(x=ten["tenure_months"], y=ten["default_rate"], mode="lines+markers+text", name="Default Rate (%)", line=dict(color=PALETTE["red"], width=2.5), text=ten["default_rate"].map(lambda v: f"{v:.1f}%"), textposition="bottom center"))
            fig_t.add_trace(go.Scatter(x=ten["tenure_months"], y=ten["dpd30_loan_rate"], mode="lines+markers+text", name="30+ DPD Loan Rate (%)", line=dict(color=PALETTE["amber"], width=2.5), text=ten["dpd30_loan_rate"].map(lambda v: f"{v:.1f}%"), textposition="top center"))
            fig_t.update_layout(xaxis=dict(title="Contractual Tenure (Months)", tickvals=[12, 24, 36, 48, 60]), yaxis=dict(title="Share of Funded Loans (%)", range=[5, 28]))
            st.plotly_chart(
                style_plotly(fig_t, height=325),
                width="stretch",
                alt="Portfolio-wide 30+ DPD loan rate and default rate by contractual loan tenure showing rising risk on longer 48 and 60 month loans",
            )
        else:
            tp = (
                f_snap.groupby(["product_name", "tenure_months"], as_index=False)
                .agg(default_rate=("is_default", lambda s: s.mean() * 100))
            )
            fig_tp = px.line(
                tp,
                x="tenure_months",
                y="default_rate",
                color="product_name",
                markers=True,
                labels={"tenure_months": "Tenure (months)", "default_rate": "Default rate (%)", "product_name": "Product"},
            )
            fig_tp.update_xaxes(tickvals=[12, 24, 36, 48, 60])
            st.plotly_chart(
                style_plotly(fig_tp, height=325),
                width="stretch",
                alt="Within-product default rates across contractual loan tenures confirming monotonic risk increase inside every product line",
            )

c3, c4 = st.columns(2)
with c3:
    with st.container(border=True):
        st.subheader("Collateral protection: EAD vs. recovery rate by product")
        rec = (
            f_snap.groupby(["product_name", "is_secured"], as_index=False)
            .agg(ead=("ead_amount", "sum"), recoveries=("recovery_amount_paid", "sum"))
        )
        rec["recovery_rate"] = np.where(rec["ead"] > 0, rec["recoveries"] / rec["ead"] * 100, 0.0)
        rec["Collateral"] = np.where(rec["is_secured"], "Secured / Property-Linked", "Unsecured")
        rec = rec.sort_values("recovery_rate", ascending=True)
        fig_rec = px.bar(
            rec,
            x="recovery_rate",
            y="product_name",
            color="Collateral",
            orientation="h",
            text=rec["recovery_rate"].map(lambda v: f"{v:.1f}%"),
            color_discrete_map={"Secured / Property-Linked": PALETTE["green"], "Unsecured": PALETTE["slate"]},
            labels={"recovery_rate": "Recovery rate (% of EAD)", "product_name": ""},
        )
        fig_rec.update_traces(textposition="outside")
        fig_rec.update_xaxes(range=[0, 58])
        st.plotly_chart(
            style_plotly(fig_rec, height=350),
            width="stretch",
            alt="Post-default recovery rates by loan product showing significantly stronger recoveries on collateralized Auto Finance and Home Improvement loans",
        )

with c4:
    with st.container(border=True):
        st.subheader("Time-to-default hazard distribution (first missed MOB)")
        def_mob = f_snap[f_snap["is_default"] & f_snap["first_missed_mob"].notna()].copy()
        if len(def_mob) > 0:
            hz = (
                def_mob.groupby("first_missed_mob", as_index=False)
                .agg(defaults=("loan_id", "count"))
                .sort_values("first_missed_mob")
            )
            hz["cum_share"] = hz["defaults"].cumsum() / hz["defaults"].sum() * 100
            fig_hz = go.Figure()
            fig_hz.add_trace(go.Bar(x=hz["first_missed_mob"], y=hz["defaults"], name="Defaults Initiating", marker_color=PALETTE["red"], opacity=0.82))
            fig_hz.add_trace(go.Scatter(x=hz["first_missed_mob"], y=hz["cum_share"], name="Cumulative Share (%)", mode="lines+markers", line=dict(color=PALETTE["navy"], width=2.5), yaxis="y2"))
            fig_hz.update_layout(
                xaxis_title="First Missed Installment (Months on Book)",
                yaxis=dict(title="Defaulted Loans"),
                yaxis2=dict(title="Cumulative % of Defaults", overlaying="y", side="right", showgrid=False, range=[0, 105]),
            )
            st.plotly_chart(
                style_plotly(fig_hz, height=350),
                width="stretch",
                alt="Distribution of first missed installment month among defaulted loans showing peak default initiation between MOB 2 and MOB 10",
            )
        else:
            st.info("No defaulted loans in this filter slice.")

# Actionable Collections Intervention Watchlist (60-89 DPD Pre-Default Accounts)
with st.container(border=True):
    pre_def = (
        f_snap[f_snap["delinquency_bucket"] == "60-89 DPD"]
        .sort_values(["outstanding_principal", "dpd"], ascending=[False, False])
        .head(30)
        [["loan_id", "customer_id", "product_name", "credit_tier", "credit_score", "dti_ratio",
          "employment_category", "dpd", "missed_installments_count", "outstanding_principal", "overdue_amount"]]
        .copy()
    )
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader("Collections intervention watchlist (top 30 active loans in 60–89 DPD)")
        st.download_button(
            "Download 60–89 DPD watchlist (CSV)",
            data=pre_def.to_csv(index=False).encode("utf-8"),
            file_name="credscope_pre_default_watchlist_60_89_dpd.csv",
            mime="text/csv",
            icon=":material/download:",
            key="dl_watchlist_csv",
        )
    st.dataframe(
        pre_def,
        hide_index=True,
        width="stretch",
        column_config={
            "outstanding_principal": st.column_config.NumberColumn("Outstanding ($)", format="$%,.2f"),
            "overdue_amount": st.column_config.NumberColumn("Overdue Due ($)", format="$%,.2f"),
            "dti_ratio": st.column_config.NumberColumn("DTI (%)", format="%.1f%%"),
            "dpd": st.column_config.NumberColumn("DPD", format="%d days"),
        },
        alt="Top 30 highest-exposure active loans currently at 60 to 89 days past due prioritized for pre-default collections outreach",
    )
