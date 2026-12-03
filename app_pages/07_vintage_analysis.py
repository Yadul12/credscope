"""Page 7: Vintage Analysis."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.app_utils.data_loader import compute_filtered_vintage_matrix
from src.app_utils.ui_components import (
    PALETTE,
    check_empty_filter,
    fmt_usd,
    render_page_toolbar,
    style_plotly,
)

ctx = st.session_state["credscope_data"]
f_snap = ctx["f_snap"]

render_page_toolbar(
    "Standardized Months-on-Book (MOB) vintage curves, underwriting regime shifts & loan ageing",
    ctx["active_summary"],
)

if check_empty_filter(f_snap, "loans"):
    st.stop()

q_df, m_df = compute_filtered_vintage_matrix(f_snap)

# Regime comparison metrics (H1 2024 vs H2 2024 vs H1 2025)
reg_snap = f_snap.copy()
reg_snap["regime"] = np.where(
    reg_snap["disbursement_date"] < "2024-07-01",
    "H1 2024 (Baseline)",
    np.where(reg_snap["disbursement_date"] < "2025-01-01", "H2 2024 (Expansion)", "H1 2025 (Tightened)"),
)
reg_mob6 = {}
if len(m_df) > 0:
    m_tmp = m_df.copy()
    m_tmp["regime"] = np.where(
        m_tmp["Origination Cohort"] < "2024-07",
        "H1 2024 (Baseline)",
        np.where(m_tmp["Origination Cohort"] < "2025-01", "H2 2024 (Expansion)", "H1 2025 (Tightened)"),
    )
    for rg, grp in m_tmp.groupby("regime"):
        valid = grp.dropna(subset=["MOB 06"])
        if len(valid) > 0:
            reg_mob6[rg] = float(np.average(valid["MOB 06"], weights=valid["Loans"]))

cols = st.columns(3)
for idx_r, rg_name in enumerate(["H1 2024 (Baseline)", "H2 2024 (Expansion)", "H1 2025 (Tightened)"]):
    sub = reg_snap[reg_snap["regime"] == rg_name]
    mob6_v = reg_mob6.get(rg_name)
    cols[idx_r].metric(
        f"{rg_name} · MOB 6 default",
        f"{mob6_v:.2f}%" if mob6_v is not None else "N/A",
        delta=f"{len(sub):,} loans | Avg score: {sub['credit_score'].mean():.0f}" if len(sub) else "No loans in slice",
        delta_color="off",
        border=True,
        height="stretch",
        help="Standardized 6-month cumulative default rate comparing cohorts at equal seasoning.",
    )

c1, c2 = st.columns(2)
with c1:
    with st.container(border=True):
        st.subheader("Quarterly vintage cumulative default curves (by MOB)")
        if len(q_df) > 0:
            fig_vq = px.line(
                q_df,
                x="mob",
                y="cum_default_rate_pct",
                color="origination_quarter",
                markers=True,
                labels={"mob": "Months on Book (MOB)", "cum_default_rate_pct": "Cumulative 90+ DPD Default (%)", "origination_quarter": "Cohort"},
            )
            fig_vq.update_traces(line=dict(width=2.5))
            st.plotly_chart(
                style_plotly(fig_vq, height=390),
                width="stretch",
                alt="Quarterly origination vintage curves plotting cumulative 90+ DPD default rate against Months on Book, highlighting elevated H2 2024 risk",
            )
        else:
            st.info("Insufficient vintage observations in this filter slice.")

with c2:
    with st.container(border=True):
        st.subheader("Monthly vintage heatmap at MOB 3, 6, 9, 12, 15, 18")
        if len(m_df) > 0:
            heat_cols = [c for c in ["MOB 03", "MOB 06", "MOB 09", "MOB 12", "MOB 15", "MOB 18"] if c in m_df.columns]
            heat_mat = m_df.set_index("Origination Cohort")[heat_cols]
            fig_hm = px.imshow(
                heat_mat,
                text_auto=".1f",
                aspect="auto",
                color_continuous_scale="YlOrRd",
                labels=dict(x="Seasoning Milestone", y="Origination Month", color="Cum. Default %"),
            )
            st.plotly_chart(
                style_plotly(fig_hm, height=390, legend_top=False),
                width="stretch",
                alt="Monthly origination cohort heatmap showing cumulative default percentages across standardized 3 to 18 month seasoning milestones",
            )

# Loan Ageing Profile & Amortization Pace
with st.container(border=True):
    st.subheader("Loan ageing profile (Months-on-Book seasoning bands)")
    age_df = f_snap.copy()
    age_df["Ageing Band"] = pd.cut(
        age_df["months_on_book"],
        bins=[-1, 9, 12, 18, 36],
        labels=["6–9 MOB (Early)", "10–12 MOB (Mid)", "13–18 MOB (Mature)", "19–24 MOB (Seasoned)"],
    ).astype(str)
    age_agg = (
        age_df.groupby("Ageing Band", as_index=False)
        .agg(
            Loans=("loan_id", "count"),
            Disbursed=("principal_amount", "sum"),
            Outstanding=("outstanding_principal", "sum"),
            Paid_Off_Rate=("derived_status", lambda s: (s == "Paid Off").mean() * 100),
            Default_Rate=("is_default", lambda s: s.mean() * 100),
        )
    )
    age_agg["Principal_Paid_Down_Pct"] = (1.0 - age_agg["Outstanding"] / age_agg["Disbursed"].replace(0, 1)) * 100

    fig_age = go.Figure()
    fig_age.add_trace(go.Bar(x=age_agg["Ageing Band"], y=age_agg["Principal_Paid_Down_Pct"], name="Principal Paid Down (%)", marker_color=PALETTE["teal"], text=age_agg["Principal_Paid_Down_Pct"].map(lambda v: f"{v:.1f}%"), textposition="outside"))
    fig_age.add_trace(go.Bar(x=age_agg["Ageing Band"], y=age_agg["Default_Rate"], name="Cumulative Default Rate (%)", marker_color=PALETTE["red"], text=age_agg["Default_Rate"].map(lambda v: f"{v:.1f}%"), textposition="outside"))
    fig_age.update_layout(barmode="group", yaxis_title="Percentage (%)")
    st.plotly_chart(
        style_plotly(fig_age, height=340),
        width="stretch",
        alt="Principal paydown percentage and cumulative default rate across loan ageing bands from 6 to 24 months on book",
    )

with st.container(border=True):
    with st.container(horizontal=True, vertical_alignment="center"):
        st.subheader("Vintage checkpoint table")
        st.download_button(
            "Download vintage matrix (CSV)",
            data=m_df.to_csv(index=False).encode("utf-8"),
            file_name="credscope_vintage_matrix.csv",
            mime="text/csv",
            icon=":material/download:",
            key="dl_vintage_csv",
        )
    st.dataframe(
        m_df,
        hide_index=True,
        width="stretch",
        alt="Monthly origination vintage table reporting cohort loan count, maximum observed MOB, and cumulative default rates at MOB 3 through 18",
    )
