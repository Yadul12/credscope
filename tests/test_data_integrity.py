"""QA Test Suite 1: Data Integrity, Relationships, Amortization & Raw Cleaning."""

from __future__ import annotations

import json
import numpy as np
import pandas as pd

from src.config import AS_OF_DATE, DATA_PROCESSED_DIR, DATA_RAW_DIR, REPORTS_DIR, ROUNDING_TOLERANCE
from src.metrics.definitions import build_loan_portfolio_snapshot, load_processed_tables


def test_processed_table_scales_and_primary_keys():
    tables = load_processed_tables(DATA_PROCESSED_DIR)
    assert len(tables["loan_products"]) == 6
    assert len(tables["customers"]) == 10_000
    assert len(tables["loan_applications"]) == 15_000
    assert len(tables["credit_assessments"]) == 15_000
    assert len(tables["loans"]) == 10_000
    assert len(tables["repayment_schedule"]) > 300_000
    assert len(tables["repayments"]) > 100_000

    # Primary key uniqueness
    assert tables["loan_products"]["product_id"].is_unique
    assert tables["customers"]["customer_id"].is_unique
    assert tables["loan_applications"]["application_id"].is_unique
    assert tables["credit_assessments"]["assessment_id"].is_unique
    assert tables["loans"]["loan_id"].is_unique
    assert tables["repayment_schedule"]["schedule_id"].is_unique
    assert tables["repayments"]["repayment_id"].is_unique


def test_referential_integrity_across_all_7_tables():
    t = load_processed_tables(DATA_PROCESSED_DIR)
    assert set(t["loan_applications"]["customer_id"]).issubset(set(t["customers"]["customer_id"]))
    assert set(t["loan_applications"]["product_id"]).issubset(set(t["loan_products"]["product_id"]))
    assert set(t["credit_assessments"]["application_id"]) == set(t["loan_applications"]["application_id"])
    assert set(t["loans"]["application_id"]).issubset(set(t["loan_applications"]["application_id"]))
    assert set(t["loans"]["assessment_id"]).issubset(set(t["credit_assessments"]["assessment_id"]))
    assert set(t["repayment_schedule"]["loan_id"]) == set(t["loans"]["loan_id"])
    assert set(t["repayments"]["loan_id"]).issubset(set(t["loans"]["loan_id"]))

    # Non-null schedule_ids in repayments must exist in repayment_schedule
    valid_sids = set(t["repayment_schedule"]["schedule_id"])
    non_null_sids = set(t["repayments"]["schedule_id"].dropna())
    assert non_null_sids.issubset(valid_sids)


def test_amortization_schedule_exact_principal_reconciliation():
    t = load_processed_tables(DATA_PROCESSED_DIR)
    sched = t["repayment_schedule"]
    loans = t["loans"]

    # 1. Sum of scheduled principal per loan equals loan principal_amount within $0.05
    sched_sum = sched.groupby("loan_id", as_index=False).agg(
        sum_p=("scheduled_principal", "sum"),
        inst_cnt=("installment_number", "count"),
        last_close=("closing_balance", "last"),
    )
    merged = loans[["loan_id", "principal_amount", "tenure_months"]].merge(sched_sum, on="loan_id")
    assert len(merged) == len(loans)
    assert (merged["inst_cnt"] == merged["tenure_months"]).all()
    assert (np.abs(merged["sum_p"] - merged["principal_amount"]) <= ROUNDING_TOLERANCE).all()
    assert (merged["last_close"] <= ROUNDING_TOLERANCE).all()

    # 2. Every schedule row obeys principal + interest == total_due
    diff = np.abs((sched["scheduled_principal"] + sched["scheduled_interest"]) - sched["total_due"])
    assert (diff <= 0.02).all()


def test_repayment_ledger_business_constraints():
    t = load_processed_tables(DATA_PROCESSED_DIR)
    loans = t["loans"][["loan_id", "disbursement_date", "principal_amount"]]
    rep = t["repayments"].merge(loans, on="loan_id", how="left")

    # Payment date never precedes disbursement_date and never exceeds AS_OF_DATE
    assert (rep["payment_date"] >= rep["disbursement_date"]).all()
    assert (rep["payment_date"] <= pd.Timestamp(AS_OF_DATE)).all()

    # Payment component identity: principal + interest + late_fee == amount_paid
    comp_diff = np.abs((rep["principal_paid"] + rep["interest_paid"] + rep["late_fee_paid"]) - rep["amount_paid"])
    assert (comp_diff <= 0.02).all()

    # Total principal repaid per loan never exceeds contractual original principal (+ rounding tolerance)
    p_paid = rep.groupby("loan_id")["principal_paid"].sum()
    merged = loans.set_index("loan_id").join(p_paid.rename("paid_p")).fillna(0.0)
    assert (merged["paid_p"] <= merged["principal_amount"] + ROUNDING_TOLERANCE).all()


def test_loan_status_matches_ledger_derived_status():
    t = load_processed_tables(DATA_PROCESSED_DIR)
    snap = build_loan_portfolio_snapshot(t)
    mismatches = int((snap["loan_status"] != snap["derived_status"]).sum())
    assert mismatches == 0, f"Found {mismatches} status mismatches between loans table and derived ledger."


def test_raw_cleaning_audit_documented():
    audit_path = REPORTS_DIR / "data_quality_audit.json"
    assert audit_path.exists()
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    assert audit["referential_integrity_passed"] is True
    assert audit["tables"]["customers"]["duplicates_removed"] > 0
    assert audit["tables"]["customers"]["missing_or_outlier_income_imputed"] > 0
    assert audit["tables"]["repayments"]["duplicates_removed"] > 0
