"""CredScope – Credit Risk & Loan Portfolio Intelligence (Streamlit Entrypoint).

Run with:
    streamlit run streamlit_app.py

ALL DATA AND OUTCOMES ARE 100% SYNTHETIC AND SIMULATED FOR ANALYTICAL DEMONSTRATION.
"""

from __future__ import annotations

import streamlit as st

from src.app_utils.data_loader import (
    apply_global_filters,
    load_app_datasets,
    summarize_filtered_kpis,
)
from src.config import (
    AS_OF_DATE,
    EMPLOYMENT_CATEGORY_ORDER,
    INCOME_CATEGORY_ORDER,
    LOAN_PRODUCTS,
    TENURE_OPTIONS,
)

st.set_page_config(
    layout="wide",
    page_icon=":material/account_balance:",
    initial_sidebar_state="expanded",
)

# Load cached portfolio datasets (Live PostgreSQL 16 with verified local fallback)
datasets = load_app_datasets()
snap_full = datasets["snapshot"]
apps_full = datasets["applications"]
rep_full = datasets["repayments"]
all_months = sorted(snap_full["origination_month"].unique().tolist())
all_products = [p["product_name"] for p in LOAN_PRODUCTS]

# Callback to reset all global sidebar filters cleanly
def reset_global_filters() -> None:
    st.session_state.flt_products = []
    st.session_state.flt_score = (300, 850)
    st.session_state.flt_income = []
    st.session_state.flt_employment = []
    st.session_state.flt_tenure = []
    st.session_state.flt_period = (all_months[0], all_months[-1])


# Define 8-page multipage navigation
page = st.navigation(
    {
        "Portfolio Overview": [
            st.Page(
                "app_pages/01_executive_overview.py",
                title="Executive Portfolio Overview",
                icon=":material/dashboard:",
                url_path="executive_overview",
                help="High-level portfolio KPIs, exposure vs. credit risk balance, and delinquency waterfall.",
            ),
            st.Page(
                "app_pages/02_loan_applications.py",
                title="Loan Application Analysis",
                icon=":material/assignment:",
                url_path="loan_applications",
                help="Underwriting funnel, approval rates by product and channel, and primary rejection drivers.",
            ),
            st.Page(
                "app_pages/03_loan_disbursements.py",
                title="Loan Disbursement Analysis",
                icon=":material/payments:",
                url_path="loan_disbursements",
                help="Monthly capital deployment trends, ticket size distributions, and product/regional concentration.",
            ),
        ],
        "Performance & Credit Risk": [
            st.Page(
                "app_pages/04_repayment_performance.py",
                title="Repayment Performance",
                icon=":material/receipt_long:",
                url_path="repayment_performance",
                help="24-month cash collections, collection efficiency, payment channels, and prepayment dynamics.",
            ),
            st.Page(
                "app_pages/05_delinquency_default.py",
                title="Delinquency & Default Analysis",
                icon=":material/warning:",
                url_path="delinquency_default",
                help="DPD buckets, PAR 30/60/90 ratios, tenure correlation, recovery rates, and 60-89 DPD watchlist.",
            ),
            st.Page(
                "app_pages/06_customer_segmentation.py",
                title="Customer Risk Segmentation",
                icon=":material/groups:",
                url_path="customer_segmentation",
                help="Multi-dimensional credit tier, DTI, employment, and income risk matrices and hotspot detection.",
            ),
            st.Page(
                "app_pages/07_vintage_analysis.py",
                title="Vintage Analysis",
                icon=":material/timeline:",
                url_path="vintage_analysis",
                help="Standardized Months-on-Book (MOB) cumulative default curves, cohort heatmaps, and ageing analysis.",
            ),
        ],
        "Decision Support": [
            st.Page(
                "app_pages/08_business_insights.py",
                title="Business Insights",
                icon=":material/lightbulb:",
                url_path="business_insights",
                help="Executive BI report with 14 SQL-backed findings, metric governance, and downloadable deliverables.",
            ),
        ],
    },
    position="sidebar",
)

# Sidebar Global Controls & Portfolio Status
with st.sidebar:
    st.markdown("### CredScope Analytics")
    st.caption(f"As of **{AS_OF_DATE.isoformat()}** · {datasets['source_mode']}")
    st.divider()

    st.markdown("**Portfolio filters**")
    sel_products = st.multiselect(
        "Loan product",
        options=all_products,
        placeholder="All 6 products",
        key="flt_products",
    )
    sel_score = st.slider(
        "Credit score range",
        min_value=300,
        max_value=850,
        value=(300, 850),
        step=10,
        key="flt_score",
    )
    sel_income = st.multiselect(
        "Income category",
        options=INCOME_CATEGORY_ORDER,
        placeholder="All income brackets",
        key="flt_income",
    )
    sel_employment = st.multiselect(
        "Employment category",
        options=EMPLOYMENT_CATEGORY_ORDER,
        placeholder="All employment groups",
        key="flt_employment",
    )
    sel_tenure = st.pills(
        "Loan tenure (months)",
        options=TENURE_OPTIONS,
        selection_mode="multi",
        key="flt_tenure",
    )
    sel_period = st.select_slider(
        "Disbursement period",
        options=all_months,
        value=(all_months[0], all_months[-1]),
        key="flt_period",
    )

    st.button(
        "Reset filters",
        icon=":material/restart_alt:",
        on_click=reset_global_filters,
        width="stretch",
        key="btn_reset_filters",
    )
    st.divider()
    st.caption(
        "Synthetic Data Disclosure: All borrower records, loans, repayments, and credit "
        "outcomes in CredScope are 100% synthetically simulated for demonstration."
    )

# Apply filters once per rerun and store in session_state for child pages
active_filters = {
    "products": sel_products,
    "score_range": sel_score,
    "incomes": sel_income,
    "employments": sel_employment,
    "tenures": sel_tenure,
    "period_range": sel_period,
}
f_snap, f_apps, f_rep = apply_global_filters(snap_full, apps_full, rep_full, active_filters)
f_kpis = summarize_filtered_kpis(f_snap, f_apps)

# Concise human-readable active filter summary
summary_parts = []
if sel_products:
    summary_parts.append(f"Products: {', '.join(sel_products[:2])}{'…' if len(sel_products) > 2 else ''}")
if sel_score != (300, 850):
    summary_parts.append(f"Score: {sel_score[0]}–{sel_score[1]}")
if sel_income:
    summary_parts.append(f"Income: {len(sel_income)} selected")
if sel_employment:
    summary_parts.append(f"Employment: {len(sel_employment)} selected")
if sel_tenure:
    summary_parts.append(f"Tenure: {', '.join(str(t) + 'm' for t in sorted(sel_tenure))}")
if sel_period != (all_months[0], all_months[-1]):
    summary_parts.append(f"Origination: {sel_period[0]} to {sel_period[1]}")
active_summary = (
    " · ".join(summary_parts) if summary_parts else f"Full synthetic portfolio ({f_kpis['n_loans']:,} loans)"
)

st.session_state["credscope_data"] = {
    "datasets": datasets,
    "f_snap": f_snap,
    "f_apps": f_apps,
    "f_rep": f_rep,
    "kpis": f_kpis,
    "filters": active_filters,
    "active_summary": active_summary,
}

# Shared page header
st.title(page.title, icon=page.icon, anchor=False)
page.run()
