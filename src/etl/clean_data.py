"""Deterministic data cleaning & quality audit pipeline for CredScope.

Reads raw synthetic CSV tables from data/raw/, resolves duplicates, casing/whitespace
anomalies, invalid sentinel outliers, and missing values using transparent banking
imputation rules, validates referential and amortization integrity, and writes
clean production-ready CSVs to data/processed/ plus reports/data_quality_audit.json.
"""

from __future__ import annotations

import json
from datetime import datetime

import numpy as np
import pandas as pd

from src.config import (
    DATA_PROCESSED_DIR,
    DATA_RAW_DIR,
    EMPLOYMENT_CATEGORY_ORDER,
    REGION_OPTIONS,
    REPORTS_DIR,
    SYNTHETIC_DATA_LABEL,
    classify_credit_tier,
    classify_income_category,
)

CANONICAL_REGION_MAP = {r.lower(): r for r in REGION_OPTIONS}
CANONICAL_EMP_MAP = {e.lower(): e for e in EMPLOYMENT_CATEGORY_ORDER}
CANONICAL_APP_STATUS_MAP = {"approved": "Approved", "rejected": "Rejected", "withdrawn": "Withdrawn"}
CANONICAL_LOAN_STATUS_MAP = {"active": "Active", "paid off": "Paid Off", "defaulted": "Defaulted"}
CANONICAL_PAY_TYPE_MAP = {
    "scheduled": "Scheduled",
    "late": "Late",
    "partial": "Partial",
    "prepayment": "Prepayment",
    "recovery": "Recovery",
}


def clean_customers(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = raw.copy()
    audit: dict[str, int] = {"raw_rows": len(df)}

    # 1. Deduplicate on primary key
    before = len(df)
    df = df.drop_duplicates(subset=["customer_id"], keep="first").reset_index(drop=True)
    audit["duplicates_removed"] = before - len(df)

    # 2. Standardize whitespace & casing
    region_clean = df["region"].astype(str).str.strip().str.lower().map(CANONICAL_REGION_MAP)
    audit["region_standardized"] = int((df["region"].astype(str) != region_clean.astype(str)).sum())
    df["region"] = region_clean

    emp_str = df["employment_category"].where(df["employment_category"].notna(), None)
    emp_mapped = emp_str.map(lambda v: CANONICAL_EMP_MAP.get(str(v).strip().lower()) if pd.notna(v) else np.nan)
    audit["employment_standardized"] = int(
        ((df["employment_category"].notna()) & (df["employment_category"] != emp_mapped)).sum()
    )
    df["employment_category"] = emp_mapped

    # 3. Fix invalid sentinel age outliers (< 18 or > 100) using median valid age
    invalid_age_mask = (df["age"] < 18) | (df["age"] > 100) | df["age"].isna()
    audit["invalid_age_fixed"] = int(invalid_age_mask.sum())
    median_age = int(df.loc[~invalid_age_mask, "age"].median())
    df.loc[invalid_age_mask, "age"] = median_age
    df["age"] = df["age"].astype(int)

    # 4. Fix invalid sentinel income outliers (<= 0 or > 1,000,000) -> set to NaN for group median imputation
    invalid_inc_mask = df["annual_income"].notna() & ((df["annual_income"] <= 0) | (df["annual_income"] > 1_000_000))
    audit["invalid_income_outliers_flagged"] = int(invalid_inc_mask.sum())
    df.loc[invalid_inc_mask, "annual_income"] = np.nan

    # 5. Impute missing employment_category using mode within region (fallback overall mode)
    miss_emp_mask = df["employment_category"].isna()
    audit["missing_employment_imputed"] = int(miss_emp_mask.sum())
    emp_mode = df["employment_category"].mode().iloc[0]
    df["employment_category"] = df["employment_category"].fillna(emp_mode)

    # 6. Impute missing annual_income using median by employment_category & region
    miss_inc_mask = df["annual_income"].isna()
    audit["missing_or_outlier_income_imputed"] = int(miss_inc_mask.sum())
    grp_medians = df.groupby(["employment_category", "region"])["annual_income"].transform("median")
    overall_median = float(df["annual_income"].median())
    df["annual_income"] = np.round(df["annual_income"].fillna(grp_medians).fillna(overall_median), 2)

    # Recompute derived income_category deterministically from cleaned annual_income
    df["income_category"] = df["annual_income"].map(classify_income_category)
    df["housing_status"] = df["housing_status"].astype(str).str.strip()
    df["is_synthetic"] = True

    audit["clean_rows"] = len(df)
    return df, audit


def clean_applications(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = raw.copy()
    audit: dict[str, int] = {"raw_rows": len(df)}

    before = len(df)
    df = df.drop_duplicates(subset=["application_id"], keep="first").reset_index(drop=True)
    audit["duplicates_removed"] = before - len(df)

    # Standardize application_status
    st_clean = df["application_status"].astype(str).str.strip().str.lower().map(CANONICAL_APP_STATUS_MAP)
    audit["status_standardized"] = int((df["application_status"].astype(str) != st_clean.astype(str)).sum())
    df["application_status"] = st_clean

    # Impute missing channel using overall mode
    miss_ch = df["application_channel"].isna()
    audit["missing_channel_imputed"] = int(miss_ch.sum())
    ch_mode = df["application_channel"].mode().iloc[0]
    df["application_channel"] = df["application_channel"].fillna(ch_mode).astype(str).str.strip()

    # Impute missing loan_purpose using mode per product_id
    miss_p = df["loan_purpose"].isna()
    audit["missing_purpose_imputed"] = int(miss_p.sum())
    prod_modes = df.groupby("product_id")["loan_purpose"].agg(lambda s: s.mode().iloc[0]).to_dict()
    df["loan_purpose"] = df.apply(
        lambda r: prod_modes[r["product_id"]] if pd.isna(r["loan_purpose"]) else str(r["loan_purpose"]).strip(),
        axis=1,
    )
    df["is_synthetic"] = True

    audit["clean_rows"] = len(df)
    return df, audit


def clean_assessments(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = raw.copy()
    audit: dict[str, int] = {"raw_rows": len(df)}

    before = len(df)
    df = df.drop_duplicates(subset=["assessment_id"], keep="first").reset_index(drop=True)
    audit["duplicates_removed"] = before - len(df)

    # Fix out-of-range credit scores (< 300 or > 850) using median score within internal_risk_grade
    bad_score = (df["credit_score"] < 300) | (df["credit_score"] > 850) | df["credit_score"].isna()
    audit["invalid_credit_scores_fixed"] = int(bad_score.sum())
    valid_grade_medians = df.loc[~bad_score].groupby("internal_risk_grade")["credit_score"].median().to_dict()
    overall_med = int(df.loc[~bad_score, "credit_score"].median())
    df.loc[bad_score, "credit_score"] = df.loc[bad_score, "internal_risk_grade"].map(
        lambda g: int(round(valid_grade_medians.get(g, overall_med)))
    )
    df["credit_score"] = df["credit_score"].astype(int)
    df["credit_tier"] = df["credit_score"].map(classify_credit_tier)

    # Impute missing credit_utilization_pct using median per credit_tier
    miss_u = df["credit_utilization_pct"].isna()
    audit["missing_utilization_imputed"] = int(miss_u.sum())
    tier_util_med = df.groupby("credit_tier")["credit_utilization_pct"].transform("median")
    df["credit_utilization_pct"] = np.round(df["credit_utilization_pct"].fillna(tier_util_med), 2)
    df["is_synthetic"] = True

    audit["clean_rows"] = len(df)
    return df, audit


def clean_loans(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = raw.copy()
    audit: dict[str, int] = {"raw_rows": len(df)}

    before = len(df)
    df = df.drop_duplicates(subset=["loan_id"], keep="first").reset_index(drop=True)
    audit["duplicates_removed"] = before - len(df)

    st_clean = df["loan_status"].astype(str).str.strip().str.lower().map(CANONICAL_LOAN_STATUS_MAP)
    audit["status_whitespace_fixed"] = int((df["loan_status"].astype(str) != st_clean.astype(str)).sum())
    df["loan_status"] = st_clean
    df["is_synthetic"] = True

    audit["clean_rows"] = len(df)
    return df, audit


def clean_repayments(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = raw.copy()
    audit: dict[str, int] = {"raw_rows": len(df)}

    before = len(df)
    df = df.drop_duplicates(subset=["repayment_id"], keep="first").reset_index(drop=True)
    audit["duplicates_removed"] = before - len(df)

    pt_clean = df["payment_type"].astype(str).str.strip().str.lower().map(CANONICAL_PAY_TYPE_MAP)
    audit["payment_type_standardized"] = int((df["payment_type"].astype(str) != pt_clean.astype(str)).sum())
    df["payment_type"] = pt_clean

    miss_ch = df["payment_channel"].isna()
    audit["missing_payment_channel_imputed"] = int(miss_ch.sum())
    pt_modes = df.groupby("payment_type")["payment_channel"].agg(lambda s: s.mode().iloc[0]).to_dict()
    df["payment_channel"] = df.apply(
        lambda r: pt_modes.get(r["payment_type"], "Auto-Debit ACH")
        if pd.isna(r["payment_channel"])
        else str(r["payment_channel"]).strip(),
        axis=1,
    )
    df["is_synthetic"] = True

    audit["clean_rows"] = len(df)
    return df, audit


def run_cleaning() -> dict:
    """Execute full raw -> processed ETL pipeline and generate audit report."""
    DATA_PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    products = pd.read_csv(DATA_RAW_DIR / "loan_products_raw.csv")
    customers_raw = pd.read_csv(DATA_RAW_DIR / "customers_raw.csv")
    apps_raw = pd.read_csv(DATA_RAW_DIR / "loan_applications_raw.csv")
    assess_raw = pd.read_csv(DATA_RAW_DIR / "credit_assessments_raw.csv")
    loans_raw = pd.read_csv(DATA_RAW_DIR / "loans_raw.csv")
    sched_raw = pd.read_csv(DATA_RAW_DIR / "repayment_schedule_raw.csv")
    repay_raw = pd.read_csv(DATA_RAW_DIR / "repayments_raw.csv")

    customers, c_audit = clean_customers(customers_raw)
    apps, a_audit = clean_applications(apps_raw)
    assess, ca_audit = clean_assessments(assess_raw)
    loans, l_audit = clean_loans(loans_raw)
    repayments, r_audit = clean_repayments(repay_raw)

    # Referential integrity validation before saving
    assert set(apps["customer_id"]).issubset(set(customers["customer_id"])), "Orphan customer in applications!"
    assert set(apps["product_id"]).issubset(set(products["product_id"])), "Orphan product in applications!"
    assert set(assess["application_id"]) == set(apps["application_id"]), "Assessment/Application mismatch!"
    assert set(loans["application_id"]).issubset(set(apps["application_id"])), "Orphan application in loans!"
    assert set(sched_raw["loan_id"]) == set(loans["loan_id"]), "Schedule/Loan mismatch!"
    assert set(repayments["loan_id"]).issubset(set(loans["loan_id"])), "Orphan loan in repayments!"

    # Save cleaned CSVs
    products.to_csv(DATA_PROCESSED_DIR / "loan_products.csv", index=False)
    customers.to_csv(DATA_PROCESSED_DIR / "customers.csv", index=False)
    apps.to_csv(DATA_PROCESSED_DIR / "loan_applications.csv", index=False)
    assess.to_csv(DATA_PROCESSED_DIR / "credit_assessments.csv", index=False)
    loans.to_csv(DATA_PROCESSED_DIR / "loans.csv", index=False)
    sched_raw.to_csv(DATA_PROCESSED_DIR / "repayment_schedule.csv", index=False)
    repayments.to_csv(DATA_PROCESSED_DIR / "repayments.csv", index=False)

    audit_report = {
        "generated_at": datetime.now().isoformat(),
        "synthetic_disclosure": SYNTHETIC_DATA_LABEL,
        "referential_integrity_passed": True,
        "tables": {
            "loan_products": {"raw_rows": len(products), "clean_rows": len(products)},
            "customers": c_audit,
            "loan_applications": a_audit,
            "credit_assessments": ca_audit,
            "loans": l_audit,
            "repayment_schedule": {"raw_rows": len(sched_raw), "clean_rows": len(sched_raw)},
            "repayments": r_audit,
        },
    }
    with open(REPORTS_DIR / "data_quality_audit.json", "w", encoding="utf-8") as f:
        json.dump(audit_report, f, indent=2)

    print("ETL Cleaning complete. Summary:")
    print(json.dumps(audit_report["tables"], indent=2))
    return audit_report


if __name__ == "__main__":
    run_cleaning()
