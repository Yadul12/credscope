"""QA Test Suite 2: Cross-Platform Metric Consistency (SQL == Python == Power BI == Excel)."""

from __future__ import annotations

import json
import openpyxl
import pandas as pd
import pytest

from src.config import EXCEL_WORKBOOK_PATH, POWERBI_DATA_DIR, REPORTS_DIR
from src.db.manage_postgres import ensure_portable_postgres_running, get_connection, is_postgres_ready
from src.metrics.definitions import (
    build_loan_portfolio_snapshot,
    compute_portfolio_kpis,
    load_processed_tables,
)


@pytest.fixture(scope="module")
def python_kpis() -> dict:
    t = load_processed_tables()
    snap = build_loan_portfolio_snapshot(t)
    return compute_portfolio_kpis(snap, t["loan_applications"], t["repayment_schedule"], t["repayments"])


def test_par_monotonicity_and_bounds(python_kpis):
    assert 0.0 < python_kpis["par90_rate"] <= python_kpis["par60_rate"] <= python_kpis["par30_rate"] < 1.0
    assert 0.0 < python_kpis["collection_efficiency"] <= 1.0
    assert 0.0 < python_kpis["loan_approval_rate"] < 1.0
    assert 0.0 < python_kpis["recovery_rate"] < 1.0
    assert abs(python_kpis["par90_balance"] + python_kpis["total_recoveries"] - python_kpis["ead_total"]) <= 1.0


def test_postgresql_views_match_python_exactly(python_kpis):
    if not is_postgres_ready():
        ensure_portable_postgres_running()
    assert is_postgres_ready(), "PostgreSQL server must be running for live parity test."
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT
                    COUNT(*),
                    SUM(principal_amount),
                    SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END),
                    SUM(total_amount_paid),
                    SUM(effective_collected_due) / NULLIF(SUM(scheduled_total_due), 0),
                    AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END),
                    SUM(CASE WHEN is_par30 THEN outstanding_principal ELSE 0 END)
                        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0),
                    SUM(CASE WHEN is_par60 THEN outstanding_principal ELSE 0 END)
                        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0),
                    SUM(CASE WHEN is_par90 THEN outstanding_principal ELSE 0 END)
                        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0),
                    SUM(recovery_amount_paid) / NULLIF(SUM(ead_amount), 0)
                FROM vw_loan_portfolio_snapshot;
                """
            )
            row = cur.fetchone()

    assert int(row[0]) == python_kpis["total_loans"]
    assert abs(float(row[1]) - python_kpis["total_disbursed"]) <= 0.05
    assert abs(float(row[2]) - python_kpis["outstanding_principal"]) <= 0.05
    assert abs(float(row[3]) - python_kpis["total_repayments"]) <= 0.05
    assert abs(float(row[4]) - python_kpis["collection_efficiency"]) <= 0.0002
    assert abs(float(row[5]) - python_kpis["default_rate_count"]) <= 0.0001
    assert abs(float(row[6]) - python_kpis["par30_rate"]) <= 0.0002
    assert abs(float(row[7]) - python_kpis["par60_rate"]) <= 0.0002
    assert abs(float(row[8]) - python_kpis["par90_rate"]) <= 0.0002
    assert abs(float(row[9]) - python_kpis["recovery_rate"]) <= 0.0002


def test_powerbi_star_schema_exports_match_python(python_kpis):
    fact_loans = pd.read_csv(POWERBI_DATA_DIR / "Fact_Loans.csv")
    fact_apps = pd.read_csv(POWERBI_DATA_DIR / "Fact_Applications.csv")
    fact_rep = pd.read_csv(POWERBI_DATA_DIR / "Fact_Repayments.csv")

    assert len(fact_loans) == python_kpis["total_loans"]
    assert abs(fact_loans["principal_amount"].sum() - python_kpis["total_disbursed"]) <= 0.05
    open_p = fact_loans.loc[fact_loans["loan_status"] != "Paid Off", "outstanding_principal"].sum()
    assert abs(open_p - python_kpis["outstanding_principal"]) <= 0.05
    assert abs(fact_rep["amount_paid"].sum() - python_kpis["total_repayments"]) <= 0.05
    coll_eff = fact_loans["effective_collected_due_asof"].sum() / fact_loans["scheduled_total_due_asof"].sum()
    assert abs(coll_eff - python_kpis["collection_efficiency"]) <= 0.0002
    app_rate = fact_apps["is_approved"].mean()
    assert abs(app_rate - python_kpis["loan_approval_rate"]) <= 0.0001
    par30 = fact_loans.loc[fact_loans["is_par30"] == 1, "outstanding_principal"].sum() / open_p
    assert abs(par30 - python_kpis["par30_rate"]) <= 0.0002


def test_excel_cached_dashboard_kpis_match_python(python_kpis):
    assert EXCEL_WORKBOOK_PATH.exists()
    wb = openpyxl.load_workbook(EXCEL_WORKBOOK_PATH, data_only=True, read_only=True)
    try:
        ws_dash = wb["Credit_Risk_Dashboard"]
        assert abs(float(ws_dash["B5"].value) - python_kpis["total_disbursed"]) <= 1.0
        assert abs(float(ws_dash["E5"].value) - python_kpis["outstanding_principal"]) <= 1.0
        assert abs(float(ws_dash["H5"].value) - python_kpis["collection_efficiency"]) <= 0.0005
        assert abs(float(ws_dash["K5"].value) - python_kpis["loan_approval_rate"]) <= 0.0005
        assert abs(float(ws_dash["B9"].value) - python_kpis["default_rate_count"]) <= 0.0005
        assert abs(float(ws_dash["E9"].value) - python_kpis["par30_rate"]) <= 0.0005
        assert abs(float(ws_dash["H9"].value) - python_kpis["par90_rate"]) <= 0.0005
        assert abs(float(ws_dash["K9"].value) - (python_kpis["weighted_avg_interest_rate"] / 100.0)) <= 0.0005
    finally:
        wb.close()
