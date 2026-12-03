"""Cached data loading and portfolio filtering for the CredScope Streamlit app.

Prefers live PostgreSQL 16 analytical views when available and falls back
seamlessly to verified local processed CSV snapshots with identical definitions.
"""

from __future__ import annotations

import json
import os
import numpy as np
import pandas as pd
import streamlit as st

from src.config import (
    AS_OF_DATE,
    DATA_APP_CACHE_DIR,
    DATA_PROCESSED_DIR,
    DEFAULT_DPD_THRESHOLD,
    DOCS_DIR,
    EXCEL_WORKBOOK_PATH,
    PG_DATABASE,
    PG_HOST,
    PG_PASSWORD,
    PG_PORT,
    PG_USER,
    REPORTS_DIR,
    ROUNDING_TOLERANCE,
)
from src.metrics.definitions import build_loan_portfolio_snapshot, load_processed_tables


def _try_load_from_postgres() -> dict | None:
    """Attempt to load live analytical views from PostgreSQL 16 when available."""
    if os.getenv("VERCEL") or os.getenv("CREDSCOPE_DISABLE_PG") == "1":
        return None
    try:
        from sqlalchemy import create_engine
        from src.db.manage_postgres import is_postgres_ready
    except ImportError:
        return None

    if not is_postgres_ready():
        return None

    try:
        engine = create_engine(
            f"postgresql+psycopg://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DATABASE}"
        )
        with engine.connect() as conn:
            snap = pd.read_sql("SELECT * FROM vw_loan_portfolio_snapshot;", conn)
            apps = pd.read_sql("SELECT * FROM vw_application_funnel;", conn)
            monthly_rep = pd.read_sql("SELECT * FROM vw_repayment_collection_monthly;", conn)
            vintage_mob = pd.read_sql("SELECT * FROM vw_vintage_mob_performance;", conn)
            repayments = pd.read_sql(
                "SELECT repayment_id, loan_id, schedule_id, payment_date, amount_paid, "
                "principal_paid, interest_paid, late_fee_paid, payment_type, payment_channel, days_late "
                "FROM repayments WHERE payment_date <= DATE '2025-12-31';",
                conn,
            )
            first_missed = pd.read_sql(
                """
                SELECT s.loan_id, MIN(s.installment_number) AS first_missed_mob
                FROM repayment_schedule s
                LEFT JOIN (
                    SELECT schedule_id, SUM(principal_paid + interest_paid) AS paid_amt
                    FROM repayments
                    WHERE payment_date <= DATE '2025-12-31' AND payment_type <> 'Recovery' AND schedule_id IS NOT NULL
                    GROUP BY schedule_id
                ) p ON p.schedule_id = s.schedule_id
                WHERE s.due_date <= DATE '2025-12-31'
                  AND COALESCE(p.paid_amt, 0) < (s.total_due - 0.05)
                GROUP BY s.loan_id;
                """,
                conn,
            )
        engine.dispose()
        for col in ("disbursement_date", "maturity_date", "origination_month_date", "last_payment_date"):
            if col in snap.columns:
                snap[col] = pd.to_datetime(snap[col])
        apps["application_date"] = pd.to_datetime(apps["application_date"])
        apps["decision_date"] = pd.to_datetime(apps["decision_date"])
        repayments["payment_date"] = pd.to_datetime(repayments["payment_date"])
        snap = snap.merge(first_missed, on="loan_id", how="left")
        return {
            "source_mode": "Live PostgreSQL 16",
            "snapshot": snap,
            "applications": apps,
            "monthly_repayments": monthly_rep,
            "vintage_mob": vintage_mob,
            "repayments": repayments,
        }
    except Exception:
        return None


def _try_load_from_parquet_cache() -> dict | None:
    """Load precomputed verified Parquet snapshots for sub-second cloud startup."""
    snap_p = DATA_APP_CACHE_DIR / "snapshot.parquet"
    apps_p = DATA_APP_CACHE_DIR / "applications.parquet"
    mo_p = DATA_APP_CACHE_DIR / "monthly_repayments.parquet"
    rep_p = DATA_APP_CACHE_DIR / "repayments_slim.parquet"
    if not (snap_p.exists() and apps_p.exists() and mo_p.exists() and rep_p.exists()):
        return None

    snap = pd.read_parquet(snap_p)
    apps = pd.read_parquet(apps_p)
    monthly_rep = pd.read_parquet(mo_p)
    repayments = pd.read_parquet(rep_p)
    for col in ("disbursement_date", "maturity_date", "origination_month_date", "last_payment_date"):
        if col in snap.columns:
            snap[col] = pd.to_datetime(snap[col])
    apps["application_date"] = pd.to_datetime(apps["application_date"])
    apps["decision_date"] = pd.to_datetime(apps["decision_date"])
    repayments["payment_date"] = pd.to_datetime(repayments["payment_date"])
    return {
        "source_mode": "Verified Parquet Snapshot",
        "snapshot": snap,
        "applications": apps,
        "monthly_repayments": monthly_rep,
        "vintage_mob": pd.DataFrame(),
        "repayments": repayments,
    }


@st.cache_data(ttl="30m", show_spinner="Loading portfolio snapshot...")
def load_app_datasets() -> dict:
    """Load canonical loan snapshot, application funnel, repayments, and vintage data."""
    pg_data = _try_load_from_postgres()
    if pg_data is not None:
        return pg_data

    cache_data = _try_load_from_parquet_cache()
    if cache_data is not None:
        return cache_data

    source_mode = "Verified Local Snapshot"

    # Fallback: verified local processed tables using exact same metric definitions
    tables = load_processed_tables(DATA_PROCESSED_DIR)
    snap = build_loan_portfolio_snapshot(tables)
    as_of_ts = pd.Timestamp(AS_OF_DATE)

    sched = tables["repayment_schedule"]
    repay = tables["repayments"]
    reg_rep = repay[(repay["payment_date"] <= as_of_ts) & (repay["payment_type"] != "Recovery")]
    prepay_loans = set(repay[(repay["payment_date"] <= as_of_ts) & (repay["payment_type"] == "Prepayment")]["loan_id"])
    sched_due = sched[sched["due_date"] <= as_of_ts].copy()
    paid_by_sid = (
        reg_rep.dropna(subset=["schedule_id"])
        .groupby("schedule_id", as_index=False)
        .apply(lambda g: (g["principal_paid"] + g["interest_paid"]).sum(), include_groups=False)
        .rename(columns={None: "paid"})
    )
    sched_due_m = sched_due.merge(paid_by_sid, on="schedule_id", how="left")
    sched_due_m["paid"] = sched_due_m["paid"].fillna(0.0)
    sched_due_m["eff_coll"] = np.where(
        sched_due_m["loan_id"].isin(prepay_loans),
        sched_due_m["total_due"],
        np.minimum(sched_due_m["total_due"], sched_due_m["paid"]),
    )
    snap["effective_collected_due"] = snap["loan_id"].map(sched_due_m.groupby("loan_id")["eff_coll"].sum()).fillna(0.0).round(2)

    first_missed = (
        sched_due_m[sched_due_m["paid"] < (sched_due_m["total_due"] - ROUNDING_TOLERANCE)]
        .groupby("loan_id", as_index=False)["installment_number"]
        .min()
        .rename(columns={"installment_number": "first_missed_mob"})
    )
    snap = snap.merge(first_missed, on="loan_id", how="left")

    apps = (
        tables["loan_applications"]
        .merge(tables["loan_products"][["product_id", "product_name", "product_category"]], on="product_id", how="left")
        .merge(tables["customers"][["customer_id", "region", "income_category", "employment_category"]], on="customer_id", how="left")
        .merge(
            tables["credit_assessments"][["application_id", "credit_score", "credit_tier", "dti_ratio", "internal_risk_grade", "underwriting_pd"]],
            on="application_id",
            how="left",
        )
        .merge(tables["loans"][["application_id", "loan_id", "principal_amount", "disbursement_date"]], on="application_id", how="left")
    )
    apps["application_month"] = apps["application_date"].dt.to_period("M").astype(str)
    apps["decision_turnaround_days"] = (apps["decision_date"] - apps["application_date"]).dt.days
    apps["is_disbursed"] = apps["loan_id"].notna()
    apps = apps.rename(columns={"principal_amount": "disbursed_amount"})

    # Monthly repayments summary
    s_m = (
        sched_due.assign(calendar_month=lambda d: d["due_date"].dt.to_period("M").astype(str))
        .groupby("calendar_month", as_index=False)
        .agg(installments_due=("schedule_id", "count"), total_scheduled_due=("total_due", "sum"))
    )
    r_asof = repay[repay["payment_date"] <= as_of_ts].copy()
    r_m = (
        r_asof.assign(calendar_month=lambda d: d["payment_date"].dt.to_period("M").astype(str))
        .groupby("calendar_month", as_index=False)
        .agg(
            total_transactions=("repayment_id", "count"),
            total_cash_collected=("amount_paid", "sum"),
            principal_collected=("principal_paid", "sum"),
            interest_collected=("interest_paid", "sum"),
            late_fees_collected=("late_fee_paid", "sum"),
            regular_installment_collected=(
                "amount_paid",
                lambda s: (r_asof.loc[s.index, "principal_paid"] + r_asof.loc[s.index, "interest_paid"])[
                    r_asof.loc[s.index, "payment_type"].isin(["Scheduled", "Late", "Partial"])
                ].sum(),
            ),
            prepayments_collected=("amount_paid", lambda s: s[r_asof.loc[s.index, "payment_type"] == "Prepayment"].sum()),
            recoveries_collected=("amount_paid", lambda s: s[r_asof.loc[s.index, "payment_type"] == "Recovery"].sum()),
            avg_days_late=("days_late", "mean"),
        )
    )
    monthly_rep = s_m.merge(r_m, on="calendar_month", how="left").fillna(0.0).sort_values("calendar_month")
    monthly_rep["cash_collection_ratio_pct"] = (
        monthly_rep["regular_installment_collected"] / monthly_rep["total_scheduled_due"].replace(0, np.nan) * 100
    ).fillna(0.0).round(2)

    return {
        "source_mode": source_mode,
        "snapshot": snap,
        "applications": apps,
        "monthly_repayments": monthly_rep,
        "vintage_mob": pd.DataFrame(),
        "repayments": r_asof,
    }


def apply_global_filters(
    snap: pd.DataFrame,
    apps: pd.DataFrame,
    repayments: pd.DataFrame,
    filters: dict,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Apply active sidebar filters consistently across loans, applications, and repayments."""
    f_snap = snap.copy()
    f_apps = apps.copy()

    if filters["products"]:
        f_snap = f_snap[f_snap["product_name"].isin(filters["products"])]
        f_apps = f_apps[f_apps["product_name"].isin(filters["products"])]

    lo_sc, hi_sc = filters["score_range"]
    f_snap = f_snap[(f_snap["credit_score"] >= lo_sc) & (f_snap["credit_score"] <= hi_sc)]
    f_apps = f_apps[(f_apps["credit_score"] >= lo_sc) & (f_apps["credit_score"] <= hi_sc)]

    if filters["incomes"]:
        f_snap = f_snap[f_snap["income_category"].isin(filters["incomes"])]
        f_apps = f_apps[f_apps["income_category"].isin(filters["incomes"])]

    if filters["employments"]:
        f_snap = f_snap[f_snap["employment_category"].isin(filters["employments"])]
        f_apps = f_apps[f_apps["employment_category"].isin(filters["employments"])]

    if filters["tenures"]:
        f_snap = f_snap[f_snap["tenure_months"].isin(filters["tenures"])]
        f_apps = f_apps[f_apps["requested_tenure_months"].isin(filters["tenures"])]

    pr = filters["period_range"]
    if isinstance(pr, (tuple, list)) and len(pr) == 2:
        p_start, p_end = pr[0], pr[1]
    else:
        p_start = p_end = str(pr)
    f_snap = f_snap[(f_snap["origination_month"] >= p_start) & (f_snap["origination_month"] <= p_end)]
    f_apps = f_apps[(f_apps["application_month"] >= p_start) & (f_apps["application_month"] <= p_end)]

    loan_ids = set(f_snap["loan_id"])
    f_rep = repayments[repayments["loan_id"].isin(loan_ids)].copy()
    return f_snap, f_apps, f_rep


def summarize_filtered_kpis(f_snap: pd.DataFrame, f_apps: pd.DataFrame) -> dict:
    """Compute exact canonical KPIs on any filtered portfolio slice."""
    n_loans = len(f_snap)
    n_apps = len(f_apps)
    n_approved = int((f_apps["application_status"] == "Approved").sum()) if n_apps else 0

    total_disb = float(f_snap["principal_amount"].sum()) if n_loans else 0.0
    open_df = f_snap[f_snap["derived_status"] != "Paid Off"]
    open_p = float(open_df["outstanding_principal"].sum()) if len(open_df) else 0.0
    total_rep = float(f_snap["total_amount_paid"].sum()) if n_loans else 0.0
    total_int = float(f_snap["total_interest_paid"].sum()) if n_loans else 0.0
    sched_due = float(f_snap["scheduled_total_due"].sum()) if n_loans else 0.0
    eff_coll = float(f_snap["effective_collected_due"].sum()) if n_loans else 0.0
    inst_due = float(f_snap["installments_due_count"].sum()) if n_loans else 0.0
    on_time = float(f_snap["on_time_installments"].sum()) if n_loans else 0.0
    missed = float(f_snap["missed_installments_count"].sum()) if n_loans else 0.0

    def_cnt = int(f_snap["is_default"].sum()) if n_loans else 0
    par30_bal = float(f_snap.loc[f_snap["is_par30"], "outstanding_principal"].sum()) if n_loans else 0.0
    par60_bal = float(f_snap.loc[f_snap["is_par60"], "outstanding_principal"].sum()) if n_loans else 0.0
    par90_bal = float(f_snap.loc[f_snap["is_par90"], "outstanding_principal"].sum()) if n_loans else 0.0

    ead = float(f_snap["ead_amount"].sum()) if n_loans else 0.0
    recov = float(f_snap["recovery_amount_paid"].sum()) if n_loans else 0.0
    wair = float((f_snap["principal_amount"] * f_snap["interest_rate"]).sum()) / total_disb if total_disb > 0 else 0.0

    return {
        "n_apps": n_apps,
        "n_approved": n_approved,
        "approval_rate": (n_approved / n_apps * 100) if n_apps > 0 else 0.0,
        "pull_through": (n_loans / n_approved * 100) if n_approved > 0 else 0.0,
        "n_loans": n_loans,
        "active_loans": int((f_snap["derived_status"] == "Active").sum()) if n_loans else 0,
        "paid_off_loans": int((f_snap["derived_status"] == "Paid Off").sum()) if n_loans else 0,
        "defaulted_loans": def_cnt,
        "total_disbursed": total_disb,
        "outstanding_principal": open_p,
        "total_repayments": total_rep,
        "interest_income": total_int,
        "collection_efficiency": (eff_coll / sched_due * 100) if sched_due > 0 else 0.0,
        "on_time_rate": (on_time / inst_due * 100) if inst_due > 0 else 0.0,
        "overdue_rate": (missed / inst_due * 100) if inst_due > 0 else 0.0,
        "default_rate": (def_cnt / n_loans * 100) if n_loans > 0 else 0.0,
        "par30_rate": (par30_bal / open_p * 100) if open_p > 0 else 0.0,
        "par60_rate": (par60_bal / open_p * 100) if open_p > 0 else 0.0,
        "par90_rate": (par90_bal / open_p * 100) if open_p > 0 else 0.0,
        "par30_bal": par30_bal,
        "par60_bal": par60_bal,
        "par90_bal": par90_bal,
        "ead": ead,
        "recoveries": recov,
        "recovery_rate": (recov / ead * 100) if ead > 0 else 0.0,
        "avg_loan_amount": (total_disb / n_loans) if n_loans > 0 else 0.0,
        "avg_apr": float(f_snap["interest_rate"].mean()) if n_loans else 0.0,
        "wair": wair,
    }


def compute_filtered_vintage_matrix(f_snap: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute standardized Months-on-Book (MOB) cumulative default matrix for any filtered slice."""
    if len(f_snap) == 0:
        return pd.DataFrame(), pd.DataFrame()
    v = f_snap[["loan_id", "origination_month", "months_on_book", "is_default", "first_missed_mob"]].copy()
    v["origination_quarter"] = pd.to_datetime(v["origination_month"] + "-01").dt.to_period("Q").astype(str)
    v["default_trigger_mob"] = np.where(
        v["is_default"] & v["first_missed_mob"].notna(),
        np.minimum(v["months_on_book"], v["first_missed_mob"] + 2),
        np.nan,
    )

    # Quarterly curves (only up to minimum full-quarter MOB to prevent right-censoring distortion)
    q_rows = []
    for qtr, grp in v.groupby("origination_quarter"):
        max_m = int(grp["months_on_book"].min())
        for m in range(1, max_m + 1):
            q_rows.append({
                "origination_quarter": qtr,
                "mob": m,
                "cohort_loans": len(grp),
                "cum_default_rate_pct": round(float(((grp["is_default"]) & (grp["default_trigger_mob"] <= m)).mean() * 100), 2),
            })
    q_df = pd.DataFrame(q_rows)

    # Monthly heatmap at MOB checkpoints
    m_rows = []
    for mo, grp in v.groupby("origination_month"):
        max_m = int(grp["months_on_book"].max())
        row = {"Origination Cohort": mo, "Loans": len(grp), "Max MOB": max_m}
        for ck in (3, 6, 9, 12, 15, 18):
            row[f"MOB {ck:02d}"] = (
                round(float(((grp["is_default"]) & (grp["default_trigger_mob"] <= ck)).mean() * 100), 2)
                if max_m >= ck
                else np.nan
            )
        m_rows.append(row)
    m_df = pd.DataFrame(m_rows).sort_values("Origination Cohort")
    return q_df, m_df


@st.cache_data(ttl="60m")
def load_metric_definitions_markdown() -> str:
    path = DOCS_DIR / "metric_definitions.md"
    return path.read_text(encoding="utf-8") if path.exists() else "Metric definitions not found."


@st.cache_data(ttl="60m")
def load_sql_results() -> dict:
    path = REPORTS_DIR / "sql_query_results.json"
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"results": []}


@st.cache_data(ttl="60m")
def load_executive_report_markdown() -> str:
    path = REPORTS_DIR / "CredScope_Executive_BI_Report.md"
    return path.read_text(encoding="utf-8") if path.exists() else ""


def get_excel_workbook_bytes() -> bytes | None:
    if EXCEL_WORKBOOK_PATH.exists():
        return EXCEL_WORKBOOK_PATH.read_bytes()
    return None
