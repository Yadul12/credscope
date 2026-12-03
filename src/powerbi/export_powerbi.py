"""Generate Power BI-ready dimensional star schema CSV exports for CredScope.

Exports 8 cleanly modeled star-schema tables to powerbi/data/:
  Dimensions:
    - Dim_Date.csv             (Complete calendar 2023-01-01 to 2030-12-31)
    - Dim_Customer.csv         (10,000 borrowers)
    - Dim_Loan_Product.csv     (6 loan products)
    - Dim_Credit_Profile.csv   (15,000 point-in-time credit assessment profiles)
  Facts:
    - Fact_Loans.csv           (10,000 disbursed loans with reconciled AS_OF_DATE snapshot balances & flags)
    - Fact_Repayments.csv      (124,002 repayment & recovery transactions)
    - Fact_Applications.csv    (15,000 loan applications for Loan Approval Rate & funnel)
    - Fact_Repayment_Schedule.csv (393,096 scheduled installments for exact Collection Efficiency)
"""

from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd

from src.config import AS_OF_DATE, POWERBI_DATA_DIR, SYNTHETIC_DATA_LABEL
from src.metrics.definitions import build_loan_portfolio_snapshot, load_processed_tables


def build_dim_date(start: str = "2023-01-01", end: str = "2030-12-31") -> pd.DataFrame:
    dates = pd.date_range(start=start, end=end, freq="D")
    df = pd.DataFrame({"date_key": dates.strftime("%Y%m%d").astype(int), "full_date": dates})
    df["year"] = df["full_date"].dt.year
    df["quarter_number"] = df["full_date"].dt.quarter
    df["quarter_label"] = df["year"].astype(str) + "-Q" + df["quarter_number"].astype(str)
    df["month_number"] = df["full_date"].dt.month
    df["month_name"] = df["full_date"].dt.strftime("%B")
    df["month_short"] = df["full_date"].dt.strftime("%b")
    df["year_month"] = df["full_date"].dt.strftime("%Y-%m")
    df["year_month_sort"] = df["year"] * 100 + df["month_number"]
    df["day_of_month"] = df["full_date"].dt.day
    df["is_month_end"] = df["full_date"].dt.is_month_end
    df["is_on_or_before_as_of"] = df["full_date"] <= pd.Timestamp(AS_OF_DATE)
    df["full_date"] = df["full_date"].dt.strftime("%Y-%m-%d")
    return df


def export_powerbi_star_schema() -> dict[str, int]:
    POWERBI_DATA_DIR.mkdir(parents=True, exist_ok=True)
    tables = load_processed_tables()
    snap = build_loan_portfolio_snapshot(tables)

    # Ensure exact cohort-matched effective_collected_due on Fact_Loans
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
    eff_by_loan = sched_due_m.groupby("loan_id")["eff_coll"].sum().to_dict()
    snap["effective_collected_due"] = snap["loan_id"].map(eff_by_loan).fillna(0.0).round(2)

    # 1. Dim_Date
    dim_date = build_dim_date()
    dim_date.to_csv(POWERBI_DATA_DIR / "Dim_Date.csv", index=False)

    # 2. Dim_Customer
    dim_customer = tables["customers"].copy()
    dim_customer["onboarding_date"] = dim_customer["onboarding_date"].dt.strftime("%Y-%m-%d")
    dim_customer["age_band"] = pd.cut(
        dim_customer["age"],
        bins=[0, 29, 39, 49, 59, 120],
        labels=["21-29", "30-39", "40-49", "50-59", "60+"],
    ).astype(str)
    dim_customer.to_csv(POWERBI_DATA_DIR / "Dim_Customer.csv", index=False)

    # 3. Dim_Loan_Product
    dim_product = tables["loan_products"].copy()
    dim_product["collateral_class"] = np.where(dim_product["is_secured"], "Secured / Property-Linked", "Unsecured")
    dim_product.to_csv(POWERBI_DATA_DIR / "Dim_Loan_Product.csv", index=False)

    # 4. Dim_Credit_Profile (1 row per assessment_id, joined by Fact_Loans & Fact_Applications)
    dim_credit = tables["credit_assessments"].copy()
    dim_credit["assessment_date"] = dim_credit["assessment_date"].dt.strftime("%Y-%m-%d")
    dim_credit["credit_tier_sort"] = dim_credit["credit_tier"].map(
        {"Subprime": 1, "Near-Prime": 2, "Prime": 3, "Super-Prime": 4}
    )
    dim_credit["dti_band"] = pd.cut(
        dim_credit["dti_ratio"],
        bins=[-1, 24.99, 34.99, 44.99, 200],
        labels=["Low (<25%)", "Moderate (25-34.9%)", "Elevated (35-44.9%)", "High Stress (45%+)"],
    ).astype(str)
    dim_credit.to_csv(POWERBI_DATA_DIR / "Dim_Credit_Profile.csv", index=False)

    # 5. Fact_Loans (Disbursed loan portfolio snapshot as of 2025-12-31)
    fact_loans = pd.DataFrame(
        {
            "loan_id": snap["loan_id"],
            "application_id": snap["application_id"],
            "customer_id": snap["customer_id"],
            "product_id": snap["product_id"],
            "assessment_id": snap["assessment_id"],
            "disbursement_date": snap["disbursement_date"].dt.strftime("%Y-%m-%d"),
            "disbursement_date_key": snap["disbursement_date"].dt.strftime("%Y%m%d").astype(int),
            "maturity_date": snap["maturity_date"].dt.strftime("%Y-%m-%d"),
            "origination_month": snap["origination_month"],
            "months_on_book": snap["months_on_book"],
            "principal_amount": snap["principal_amount"].round(2),
            "interest_rate": snap["interest_rate"].round(4),
            "tenure_months": snap["tenure_months"],
            "monthly_installment": snap["monthly_installment"].round(2),
            "origination_fee": snap["origination_fee"].round(2),
            "loan_status": snap["derived_status"],
            "outstanding_principal": snap["outstanding_principal"].round(2),
            "total_amount_paid": snap["total_amount_paid"].round(2),
            "total_principal_paid": snap["total_principal_paid"].round(2),
            "total_interest_paid": snap["total_interest_paid"].round(2),
            "total_late_fees_paid": snap["total_late_fees_paid"].round(2),
            "recovery_amount_paid": snap["recovery_amount_paid"].round(2),
            "scheduled_total_due_asof": snap["scheduled_total_due"].round(2),
            "effective_collected_due_asof": snap["effective_collected_due"].round(2),
            "installments_due_count": snap["installments_due_count"].astype(int),
            "on_time_installments": snap["on_time_installments"].astype(int),
            "missed_installments_count": snap["missed_installments_count"].astype(int),
            "dpd": snap["dpd"].astype(int),
            "delinquency_bucket": snap["delinquency_bucket"],
            "delinquency_bucket_sort": snap["delinquency_bucket"].map(
                {
                    "Paid Off": 1,
                    "Current (0 DPD)": 2,
                    "1-29 DPD": 3,
                    "30-59 DPD": 4,
                    "60-89 DPD": 5,
                    "90+ DPD (Default)": 6,
                }
            ),
            "is_default": snap["is_default"].astype(int),
            "is_par30": snap["is_par30"].astype(int),
            "is_par60": snap["is_par60"].astype(int),
            "is_par90": snap["is_par90"].astype(int),
            "ead_amount": snap["ead_amount"].round(2),
            "overdue_amount": snap["overdue_amount"].round(2),
            "as_of_date": AS_OF_DATE.isoformat(),
            "is_synthetic": True,
        }
    )
    fact_loans.to_csv(POWERBI_DATA_DIR / "Fact_Loans.csv", index=False)

    # 6. Fact_Repayments
    fact_repayments = repay.merge(
        tables["loans"][["loan_id", "customer_id", "product_id", "assessment_id"]],
        on="loan_id",
        how="left",
    ).copy()
    fact_repayments["payment_date_key"] = fact_repayments["payment_date"].dt.strftime("%Y%m%d").astype(int)
    fact_repayments["payment_date"] = fact_repayments["payment_date"].dt.strftime("%Y-%m-%d")
    fact_repayments.to_csv(POWERBI_DATA_DIR / "Fact_Repayments.csv", index=False)

    # 7. Fact_Applications
    fact_apps = tables["loan_applications"].merge(
        tables["credit_assessments"][["application_id", "assessment_id"]],
        on="application_id",
        how="left",
    ).copy()
    disb_set = set(tables["loans"]["application_id"])
    fact_apps["is_approved"] = (fact_apps["application_status"] == "Approved").astype(int)
    fact_apps["is_disbursed"] = fact_apps["application_id"].isin(disb_set).astype(int)
    fact_apps["application_date_key"] = fact_apps["application_date"].dt.strftime("%Y%m%d").astype(int)
    fact_apps["application_date"] = fact_apps["application_date"].dt.strftime("%Y-%m-%d")
    fact_apps["decision_date"] = fact_apps["decision_date"].dt.strftime("%Y-%m-%d")
    fact_apps.to_csv(POWERBI_DATA_DIR / "Fact_Applications.csv", index=False)

    # 8. Fact_Repayment_Schedule
    fact_sched = sched.merge(
        tables["loans"][["loan_id", "product_id", "customer_id"]],
        on="loan_id",
        how="left",
    ).copy()
    fact_sched["due_date_key"] = fact_sched["due_date"].dt.strftime("%Y%m%d").astype(int)
    fact_sched["is_due_as_of"] = (fact_sched["due_date"] <= as_of_ts).astype(int)
    fact_sched["due_date"] = fact_sched["due_date"].dt.strftime("%Y-%m-%d")
    fact_sched.to_csv(POWERBI_DATA_DIR / "Fact_Repayment_Schedule.csv", index=False)

    counts = {
        "Dim_Date": len(dim_date),
        "Dim_Customer": len(dim_customer),
        "Dim_Loan_Product": len(dim_product),
        "Dim_Credit_Profile": len(dim_credit),
        "Fact_Loans": len(fact_loans),
        "Fact_Repayments": len(fact_repayments),
        "Fact_Applications": len(fact_apps),
        "Fact_Repayment_Schedule": len(fact_sched),
    }
    with open(POWERBI_DATA_DIR / "export_manifest.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "synthetic_disclosure": SYNTHETIC_DATA_LABEL,
                "as_of_date": AS_OF_DATE.isoformat(),
                "tables": counts,
            },
            f,
            indent=2,
        )

    print("Power BI Star-Schema CSV export complete:")
    print(json.dumps(counts, indent=2))
    return counts


if __name__ == "__main__":
    export_powerbi_star_schema()
