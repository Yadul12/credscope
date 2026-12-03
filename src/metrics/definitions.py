"""Single-source-of-truth credit risk & loan portfolio metric calculations.

All definitions strictly mirror docs/metric_definitions.md, PostgreSQL analytical views
(sql/04_analytical_views.sql), Excel formulas, and Power BI DAX measures.
"""

from __future__ import annotations

import pandas as pd
import numpy as np

from src.config import (
    AS_OF_DATE,
    DATA_PROCESSED_DIR,
    DEFAULT_DPD_THRESHOLD,
    PAR30_DPD_THRESHOLD,
    PAR60_DPD_THRESHOLD,
    PAR90_DPD_THRESHOLD,
    ROUNDING_TOLERANCE,
    classify_delinquency_bucket,
)


def load_processed_tables(data_dir=DATA_PROCESSED_DIR) -> dict[str, pd.DataFrame]:
    """Load all 7 cleaned relational tables with proper date parsing."""
    products = pd.read_csv(data_dir / "loan_products.csv")
    customers = pd.read_csv(data_dir / "customers.csv", parse_dates=["onboarding_date"])
    applications = pd.read_csv(
        data_dir / "loan_applications.csv",
        parse_dates=["application_date", "decision_date"],
    )
    assessments = pd.read_csv(
        data_dir / "credit_assessments.csv",
        parse_dates=["assessment_date"],
    )
    loans = pd.read_csv(
        data_dir / "loans.csv",
        parse_dates=["disbursement_date", "maturity_date"],
    )
    schedule = pd.read_csv(
        data_dir / "repayment_schedule.csv",
        parse_dates=["due_date"],
    )
    repayments = pd.read_csv(
        data_dir / "repayments.csv",
        parse_dates=["payment_date"],
    )
    return {
        "loan_products": products,
        "customers": customers,
        "loan_applications": applications,
        "credit_assessments": assessments,
        "loans": loans,
        "repayment_schedule": schedule,
        "repayments": repayments,
    }


def build_loan_portfolio_snapshot(
    tables: dict[str, pd.DataFrame],
    as_of_date=AS_OF_DATE,
) -> pd.DataFrame:
    """Compute authoritative loan-level snapshot matching PostgreSQL vw_loan_portfolio_snapshot."""
    as_of_ts = pd.Timestamp(as_of_date)
    loans = tables["loans"].copy()
    customers = tables["customers"]
    products = tables["loan_products"]
    assessments = tables["credit_assessments"]
    schedule = tables["repayment_schedule"]
    repayments = tables["repayments"]

    # Filter ledger strictly to <= AS_OF_DATE
    rep_asof = repayments[repayments["payment_date"] <= as_of_ts].copy()
    sched_due = schedule[schedule["due_date"] <= as_of_ts].copy()

    # Aggregate repayments by loan_id
    rep_loan_agg = (
        rep_asof.groupby("loan_id", as_index=False)
        .agg(
            total_amount_paid=("amount_paid", "sum"),
            total_principal_paid=("principal_paid", "sum"),
            total_interest_paid=("interest_paid", "sum"),
            total_late_fees_paid=("late_fee_paid", "sum"),
            payment_count=("repayment_id", "count"),
            last_payment_date=("payment_date", "max"),
            avg_days_late=("days_late", "mean"),
        )
    )

    # Regular scheduled collections (excluding post-default Recovery & penalty fees)
    reg_rep = rep_asof[rep_asof["payment_type"] != "Recovery"]
    reg_loan_agg = (
        reg_rep.groupby("loan_id", as_index=False)
        .agg(regular_collected=("principal_paid", "sum"), regular_interest=("interest_paid", "sum"))
    )
    reg_loan_agg["regular_total_collected"] = (
        reg_loan_agg["regular_collected"] + reg_loan_agg["regular_interest"]
    ).round(2)

    # Post-default recoveries by loan_id
    rec_rep = rep_asof[rep_asof["payment_type"] == "Recovery"]
    rec_loan_agg = (
        rec_rep.groupby("loan_id", as_index=False)
        .agg(recovery_amount_paid=("amount_paid", "sum"))
    )

    # Installment-level payment reconciliation for DPD & scheduled due totals
    sched_paid = (
        reg_rep.dropna(subset=["schedule_id"])
        .groupby("schedule_id", as_index=False)
        .agg(
            inst_paid_total=("principal_paid", "sum"),
            inst_int_paid=("interest_paid", "sum"),
            inst_max_days_late=("days_late", "max"),
        )
    )
    sched_paid["inst_regular_paid"] = (sched_paid["inst_paid_total"] + sched_paid["inst_int_paid"]).round(2)

    sched_eval = sched_due.merge(
        sched_paid[["schedule_id", "inst_regular_paid", "inst_max_days_late"]],
        on="schedule_id",
        how="left",
    )
    sched_eval["inst_regular_paid"] = sched_eval["inst_regular_paid"].fillna(0.0)
    sched_eval["is_unpaid"] = sched_eval["inst_regular_paid"] < (sched_eval["total_due"] - ROUNDING_TOLERANCE)
    sched_eval["is_on_time"] = (~sched_eval["is_unpaid"]) & (sched_eval["inst_max_days_late"].fillna(999) <= 0)

    # Scheduled totals due as of AS_OF_DATE
    sched_loan_agg = (
        sched_eval.groupby("loan_id", as_index=False)
        .agg(
            installments_due_count=("schedule_id", "count"),
            scheduled_principal_due=("scheduled_principal", "sum"),
            scheduled_interest_due=("scheduled_interest", "sum"),
            scheduled_total_due=("total_due", "sum"),
            on_time_installments=("is_on_time", "sum"),
        )
    )

    # Oldest unpaid due date per loan
    unpaid_only = sched_eval[sched_eval["is_unpaid"]]
    oldest_unpaid = (
        unpaid_only.groupby("loan_id", as_index=False)
        .agg(
            oldest_unpaid_due_date=("due_date", "min"),
            missed_installments_count=("schedule_id", "count"),
        )
    )

    # Merge everything onto loans
    snap = (
        loans.merge(products[["product_id", "product_code", "product_name", "product_category", "is_secured"]], on="product_id", how="left")
        .merge(
            customers[
                [
                    "customer_id",
                    "age",
                    "gender",
                    "region",
                    "state",
                    "annual_income",
                    "income_category",
                    "employment_category",
                    "employment_tenure_years",
                    "housing_status",
                    "existing_monthly_debt",
                ]
            ],
            on="customer_id",
            how="left",
        )
        .merge(
            assessments[
                [
                    "assessment_id",
                    "credit_score",
                    "credit_tier",
                    "dti_ratio",
                    "credit_utilization_pct",
                    "open_credit_lines",
                    "recent_inquiries_6m",
                    "prior_delinquencies_24m",
                    "internal_risk_grade",
                    "underwriting_pd",
                ]
            ],
            on="assessment_id",
            how="left",
        )
        .merge(rep_loan_agg, on="loan_id", how="left")
        .merge(reg_loan_agg[["loan_id", "regular_total_collected"]], on="loan_id", how="left")
        .merge(rec_loan_agg, on="loan_id", how="left")
        .merge(sched_loan_agg, on="loan_id", how="left")
        .merge(oldest_unpaid, on="loan_id", how="left")
    )

    zero_cols = [
        "total_amount_paid",
        "total_principal_paid",
        "total_interest_paid",
        "total_late_fees_paid",
        "payment_count",
        "regular_total_collected",
        "recovery_amount_paid",
        "installments_due_count",
        "scheduled_principal_due",
        "scheduled_interest_due",
        "scheduled_total_due",
        "on_time_installments",
        "missed_installments_count",
    ]
    for col in zero_cols:
        snap[col] = snap[col].fillna(0.0)

    # Authoritative outstanding principal (rounded to 2 decimals, clamped at 0)
    snap["outstanding_principal"] = np.maximum(
        0.0, np.round(snap["principal_amount"] - snap["total_principal_paid"], 2)
    )
    snap.loc[snap["outstanding_principal"] <= ROUNDING_TOLERANCE, "outstanding_principal"] = 0.0

    # Days Past Due (0 for Paid Off or fully current loans)
    raw_dpd = (as_of_ts - snap["oldest_unpaid_due_date"]).dt.days.fillna(0).astype(int)
    snap["dpd"] = np.where(snap["outstanding_principal"] <= 0.0, 0, np.maximum(0, raw_dpd))

    # Reconciled status & flags
    snap["derived_status"] = np.where(
        snap["outstanding_principal"] <= 0.0,
        "Paid Off",
        np.where(snap["dpd"] >= DEFAULT_DPD_THRESHOLD, "Defaulted", "Active"),
    )
    snap["is_default"] = snap["dpd"] >= DEFAULT_DPD_THRESHOLD
    snap["is_par30"] = (snap["derived_status"] != "Paid Off") & (snap["dpd"] >= PAR30_DPD_THRESHOLD)
    snap["is_par60"] = (snap["derived_status"] != "Paid Off") & (snap["dpd"] >= PAR60_DPD_THRESHOLD)
    snap["is_par90"] = (snap["derived_status"] != "Paid Off") & (snap["dpd"] >= PAR90_DPD_THRESHOLD)
    snap["delinquency_bucket"] = [
        classify_delinquency_bucket(int(d), s) for d, s in zip(snap["dpd"], snap["derived_status"])
    ]

    # Exposure at Default (EAD) for defaulted loans = outstanding_principal + recovery_amount_paid
    snap["ead_amount"] = np.where(
        snap["is_default"],
        np.round(snap["outstanding_principal"] + snap["recovery_amount_paid"], 2),
        0.0,
    )

    # Origination cohort & loan ageing (Months on Book as of AS_OF_DATE)
    snap["origination_month"] = snap["disbursement_date"].dt.to_period("M").astype(str)
    snap["origination_quarter"] = snap["disbursement_date"].dt.to_period("Q").astype(str)
    snap["months_on_book"] = (
        (as_of_ts.year - snap["disbursement_date"].dt.year) * 12
        + (as_of_ts.month - snap["disbursement_date"].dt.month)
    )
    snap["overdue_amount"] = np.maximum(
        0.0,
        np.where(
            snap["derived_status"] == "Paid Off",
            0.0,
            np.round(snap["scheduled_total_due"] - snap["regular_total_collected"], 2),
        ),
    )

    return snap


def compute_portfolio_kpis(
    snapshot: pd.DataFrame,
    applications: pd.DataFrame | None = None,
    schedule: pd.DataFrame | None = None,
    repayments: pd.DataFrame | None = None,
    as_of_date=AS_OF_DATE,
) -> dict[str, float | int]:
    """Compute canonical top-level portfolio KPIs matching SQL & Power BI DAX."""
    n_loans = int(len(snapshot))
    total_disbursed = float(snapshot["principal_amount"].sum())
    open_mask = snapshot["derived_status"] != "Paid Off"
    total_outstanding = float(snapshot.loc[open_mask, "outstanding_principal"].sum())
    total_repayments = float(snapshot["total_amount_paid"].sum())
    total_principal_paid = float(snapshot["total_principal_paid"].sum())
    total_interest_paid = float(snapshot["total_interest_paid"].sum())
    total_late_fees = float(snapshot["total_late_fees_paid"].sum())
    total_recoveries = float(snapshot["recovery_amount_paid"].sum())

    # Collection efficiency (regular cash collected on installments due <= AS_OF_DATE / total scheduled due)
    # Note: cap loan-level prepayments at scheduled_total_due so voluntary early payoffs do not inflate efficiency > 100%
    sched_due_total = float(snapshot["scheduled_total_due"].sum())
    if schedule is not None and repayments is not None:
        as_of_ts = pd.Timestamp(as_of_date)
        valid_ids = set(snapshot["loan_id"])
        s_due = schedule[(schedule["loan_id"].isin(valid_ids)) & (schedule["due_date"] <= as_of_ts)]
        sched_due_total = float(s_due["total_due"].sum())
        due_sids = set(s_due["schedule_id"])
        r_reg = repayments[
            (repayments["loan_id"].isin(valid_ids))
            & (repayments["payment_date"] <= as_of_ts)
            & (repayments["payment_type"].isin(["Scheduled", "Late", "Partial"]))
            & (repayments["schedule_id"].isin(due_sids))
        ]
        # Plus installments covered via Prepayment (their scheduled due up to AS_OF_DATE is settled)
        prepay_loans = set(
            repayments[
                (repayments["loan_id"].isin(valid_ids))
                & (repayments["payment_date"] <= as_of_ts)
                & (repayments["payment_type"] == "Prepayment")
            ]["loan_id"]
        )
        # Paid regular on due schedules
        paid_by_sid = (
            r_reg.groupby("schedule_id", as_index=False)
            .apply(lambda g: (g["principal_paid"] + g["interest_paid"]).sum(), include_groups=False)
            .rename(columns={None: "paid"})
        ) if len(r_reg) else pd.DataFrame(columns=["schedule_id", "paid"])
        s_merged = s_due[["schedule_id", "loan_id", "total_due"]].merge(paid_by_sid, on="schedule_id", how="left")
        s_merged["paid"] = s_merged["paid"].fillna(0.0)
        s_merged["eff_collected"] = np.where(
            s_merged["loan_id"].isin(prepay_loans),
            s_merged["total_due"],
            np.minimum(s_merged["total_due"], s_merged["paid"]),
        )
        regular_collected_due = float(s_merged["eff_collected"].sum())
    else:
        regular_collected_due = float(
            np.minimum(snapshot["scheduled_total_due"], snapshot["regular_total_collected"]).sum()
        )

    collection_efficiency = (regular_collected_due / sched_due_total) if sched_due_total > 0 else 0.0

    # Default & PAR ratios
    defaulted = snapshot[snapshot["is_default"]]
    default_count = int(len(defaulted))
    default_rate_count = (default_count / n_loans) if n_loans > 0 else 0.0
    default_rate_disbursed = (
        float(defaulted["principal_amount"].sum()) / total_disbursed if total_disbursed > 0 else 0.0
    )

    par30_bal = float(snapshot.loc[snapshot["is_par30"], "outstanding_principal"].sum())
    par60_bal = float(snapshot.loc[snapshot["is_par60"], "outstanding_principal"].sum())
    par90_bal = float(snapshot.loc[snapshot["is_par90"], "outstanding_principal"].sum())

    par30_rate = (par30_bal / total_outstanding) if total_outstanding > 0 else 0.0
    par60_rate = (par60_bal / total_outstanding) if total_outstanding > 0 else 0.0
    par90_rate = (par90_bal / total_outstanding) if total_outstanding > 0 else 0.0

    ead_total = float(defaulted["ead_amount"].sum())
    recovery_rate = (total_recoveries / ead_total) if ead_total > 0 else 0.0

    avg_loan_amount = float(snapshot["principal_amount"].mean()) if n_loans > 0 else 0.0
    avg_interest_rate = float(snapshot["interest_rate"].mean()) if n_loans > 0 else 0.0
    wair = (
        float((snapshot["principal_amount"] * snapshot["interest_rate"]).sum()) / total_disbursed
        if total_disbursed > 0
        else 0.0
    )

    total_inst_due = float(snapshot["installments_due_count"].sum())
    on_time_inst = float(snapshot["on_time_installments"].sum())
    on_time_rate = (on_time_inst / total_inst_due) if total_inst_due > 0 else 0.0
    overdue_inst_rate = (
        float(snapshot["missed_installments_count"].sum()) / total_inst_due if total_inst_due > 0 else 0.0
    )

    kpis: dict[str, float | int] = {
        "total_loans": n_loans,
        "active_loans": int((snapshot["derived_status"] == "Active").sum()),
        "paid_off_loans": int((snapshot["derived_status"] == "Paid Off").sum()),
        "defaulted_loans": default_count,
        "total_disbursed": round(total_disbursed, 2),
        "outstanding_principal": round(total_outstanding, 2),
        "total_repayments": round(total_repayments, 2),
        "total_principal_paid": round(total_principal_paid, 2),
        "total_interest_paid": round(total_interest_paid, 2),
        "total_late_fees": round(total_late_fees, 2),
        "total_recoveries": round(total_recoveries, 2),
        "scheduled_due_total": round(sched_due_total, 2),
        "regular_collected_due": round(regular_collected_due, 2),
        "collection_efficiency": round(collection_efficiency, 6),
        "on_time_payment_rate": round(on_time_rate, 6),
        "overdue_installment_rate": round(overdue_inst_rate, 6),
        "default_rate_count": round(default_rate_count, 6),
        "default_rate_disbursed": round(default_rate_disbursed, 6),
        "par30_balance": round(par30_bal, 2),
        "par60_balance": round(par60_bal, 2),
        "par90_balance": round(par90_bal, 2),
        "par30_rate": round(par30_rate, 6),
        "par60_rate": round(par60_rate, 6),
        "par90_rate": round(par90_rate, 6),
        "ead_total": round(ead_total, 2),
        "recovery_rate": round(recovery_rate, 6),
        "avg_loan_amount": round(avg_loan_amount, 2),
        "avg_interest_rate": round(avg_interest_rate, 4),
        "weighted_avg_interest_rate": round(wair, 4),
    }

    if applications is not None and len(applications) > 0:
        n_apps = int(len(applications))
        n_approved = int((applications["application_status"] == "Approved").sum())
        kpis["total_applications"] = n_apps
        kpis["approved_applications"] = n_approved
        kpis["rejected_applications"] = int((applications["application_status"] == "Rejected").sum())
        kpis["withdrawn_applications"] = int((applications["application_status"] == "Withdrawn").sum())
        kpis["loan_approval_rate"] = round(n_approved / n_apps, 6)
        kpis["disbursement_pull_through_rate"] = round(n_loans / n_approved, 6) if n_approved > 0 else 0.0

    return kpis
