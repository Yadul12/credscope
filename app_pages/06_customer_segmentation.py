"""Page 6: Customer Risk Segmentation."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from src.app_utils.ui_components import (
    PALETTE,
    check_empty_filter,
    fmt_usd,
    render_page_toolbar,
    style_plotly,
)
from src.config import CREDIT_TIER_ORDER, EMPLOYMENT_CATEGORY_ORDER, INCOME_CATEGORY_ORDER

ctx = st.session_state["credscope_data"]
f_snap = ctx["f_snap"]
kpis = ctx["kpis"]

render_page_toolbar(
    "Credit tier, DTI stress, employment stability, income bracket & high-risk micro-segment monitoring",
    ctx["active_summary"],
)

if check_empty_filter(f_snap, "loans"):
    st.stop()

seg = f_snap.copy()
seg["dti_band"] = pd.cut(
    seg["dti_ratio"],
    bins=[-1, 24.99, 34.99, 44.99, 200],
    labels=["<25% (Low)", "25–34.9% (Moderate)", "35–44.9% (Elevated)", "45%+ (High Stress)"],
).astype(str)

sub_near = seg[seg["credit_tier"].isin(["Subprime", "Near-Prime"])]
high_dti = seg[seg["dti_ratio"] >= 45.0]

m1, m2, m3, m4 = st.columns(4)
m1.metric("Unique borrowers funded", f"{seg['customer_id'].nunique():,}", delta=f"{len(seg) / max(1, seg['customer_id'].nunique()):.2f} loans / borrower", delta_color="off", border=True, height="stretch")
m2.metric("Subprime + Near-Prime share", f"{len(sub_near) / len(seg) * 100:.1f}%", delta=f"Default rate: {sub_near['is_default'].mean() * 100 if len(sub_near) else 0:.1f}%", delta_color="off", border=True, height="stretch")
m3.metric("High-DTI (45%+) exposure", fmt_usd(high_dti["outstanding_principal"].sum()), delta=f"Default rate: {high_dti['is_default'].mean() * 100 if len(high_dti) else 0:.1f}%", delta_color="off", border=True, height="stretch")
m4.metric("Median borrower credit score", f"{seg['credit_score'].median():.0f}", delta=f"Median income: {fmt_usd(seg['annual_income'].median())}", delta_color="off", border=True, height="stretch")

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("Default rate heatmap: employment category × credit tier")
        piv_emp = seg.pivot_table(index="employment_category", columns="credit_tier", values="is_default", aggfunc="mean") * 100
        piv_emp = piv_emp.reindex(index=EMPLOYMENT_CATEGORY_ORDER, columns=CREDIT_TIER_ORDER)
        fig_emp = px.imshow(
            piv_emp.round(1),
            text_auto=".1f",
            aspect="auto",
            color_continuous_scale="YlOrRd",
            labels=dict(x="Credit Tier", y="Employment Category", color="Default %"),
        )
        st.plotly_chart(
            style_plotly(fig_emp, height=370, legend_top=False),
            width="stretch",
            alt="Heatmap of loan default rates across employment categories and credit tiers showing compounding risk in Subprime and Near-Prime Gig or Transitional workers",
        )

with c2:
    with st.container(border=True):
        st.subheader("Default rate heatmap: DTI band × credit tier")
        dti_order = ["<25% (Low)", "25–34.9% (Moderate)", "35–44.9% (Elevated)", "45%+ (High Stress)"]
        piv_dti = seg.pivot_table(index="dti_band", columns="credit_tier", values="is_default", aggfunc="mean") * 100
        piv_dti = piv_dti.reindex(index=dti_order, columns=CREDIT_TIER_ORDER)
        fig_dti = px.imshow(
            piv_dti.round(1),
            text_auto=".1f",
            aspect="auto",
            color_continuous_scale="YlOrRd",
            labels=dict(x="Credit Tier", y="DTI Band", color="Default %"),
        )
        st.plotly_chart(
            style_plotly(fig_dti, height=370, legend_top=False),
            width="stretch",
            alt="Heatmap of default rates across Debt-to-Income bands and credit tiers revealing sharp risk elevation above 45% DTI even within Prime tiers",
        )

c3, c4 = st.columns(2)
with c3:
    with st.container(border=True):
        st.subheader("Risk & exposure across income brackets")
        inc = (
            seg.groupby("income_category", as_index=False)
            .agg(
                loans=("loan_id", "count"),
                outstanding=("outstanding_principal", lambda s: s[seg.loc[s.index, "derived_status"] != "Paid Off"].sum()),
                default_rate=("is_default", lambda s: s.mean() * 100),
            )
        )
        inc["income_category"] = pd.Categorical(inc["income_category"], categories=INCOME_CATEGORY_ORDER, ordered=True)
        inc = inc.sort_values("income_category")
        fig_inc = px.bar(
            inc,
            x="income_category",
            y="default_rate",
            color="default_rate",
            color_continuous_scale="Reds",
            text=inc.apply(lambda r: f"{r['default_rate']:.1f}%<br>({r['loans']:,})", axis=1),
            labels={"income_category": "Annual income bracket", "default_rate": "Default rate (%)"},
        )
        fig_inc.update_traces(textposition="outside")
        fig_inc.update_layout(coloraxis_showscale=False)
        st.plotly_chart(
            style_plotly(fig_inc, height=360, legend_top=False),
            width="stretch",
            alt="Default rate declining steadily across higher annual borrower income brackets",
        )

with c4:
    with st.container(border=True):
        st.subheader("Credit score distribution: performing vs. defaulted")
        seg["Outcome"] = np.where(seg["is_default"], "Defaulted (90+ DPD)", "Performing / Non-Default")
        fig_hist = px.histogram(
            seg,
            x="credit_score",
            color="Outcome",
            nbins=32,
            barmode="overlay",
            opacity=0.65,
            color_discrete_map={"Performing / Non-Default": PALETTE["blue"], "Defaulted (90+ DPD)": PALETTE["red"]},
            labels={"credit_score": "Bureau credit score", "count": "Loan count"},
        )
        st.plotly_chart(
            style_plotly(fig_hist, height=360),
            width="stretch",
            alt="Overlapping credit score histograms comparing performing and defaulted borrowers, highlighting strong separation around score 660",
        )

# High-Risk Monitoring Micro-Segments Table (>= 1.5x portfolio default rate)
with st.container(border=True):
    port_def = max(0.0001, seg["is_default"].mean())
    watch = (
        seg.groupby(["credit_tier", "employment_category"], as_index=False)
        .agg(
            Loans=("loan_id", "count"),
            Open_Principal=("outstanding_principal", lambda s: s[seg.loc[s.index, "derived_status"] != "Paid Off"].sum()),
            Defaults=("is_default", "sum"),
            Default_Rate=("is_default", lambda s: s.mean() * 100),
            Avg_APR=("interest_rate", "mean"),
        )
    )
    watch["Risk_Multiple"] = watch["Default_Rate"] / (port_def * 100)
    watch = watch[(watch["Loans"] >= 15) & (watch["Risk_Multiple"] >= 1.35)].sort_values("Default_Rate", ascending=False)
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader("Elevated-risk monitoring segments (>1.35× slice average default rate)")
        st.download_button(
            "Download risk segments (CSV)",
            data=watch.to_csv(index=False).encode("utf-8"),
            file_name="credscope_high_risk_segments.csv",
            mime="text/csv",
            icon=":material/download:",
            key="dl_seg_csv",
        )
    st.dataframe(
        watch,
        hide_index=True,
        width="stretch",
        column_config={
            "Open_Principal": st.column_config.NumberColumn("Open Principal ($)", format="$%,.0f"),
            "Default_Rate": st.column_config.NumberColumn("Default Rate (%)", format="%.2f%%"),
            "Risk_Multiple": st.column_config.NumberColumn("Risk Multiple", format="%.2fx"),
            "Avg_APR": st.column_config.NumberColumn("Avg APR (%)", format="%.2f%%"),
        },
        alt="High-risk credit tier and employment micro-segments exceeding 1.35 times the filtered portfolio default rate",
    )
