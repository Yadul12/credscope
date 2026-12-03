"""QA Test Suite 4: Excel Workbook Structure, Required Formulas & Zero Formula Errors."""

from __future__ import annotations

import openpyxl

from src.config import EXCEL_WORKBOOK_PATH

REQUIRED_SHEETS = [
    "Raw_Loan_Data",
    "Cleaned_Loan_Data",
    "Loan_Applications",
    "Repayment_Analysis",
    "Delinquency_Analysis",
    "Portfolio_Summary",
    "Pivot_Analysis",
    "Credit_Risk_Dashboard",
    "Formula_Guide",
]

EXCEL_ERROR_TOKENS = {"#REF!", "#NAME?", "#VALUE!", "#DIV/0!", "#N/A", "#NUM!", "#NULL!"}


def test_excel_sheets_and_required_formulas():
    assert EXCEL_WORKBOOK_PATH.exists()
    wb_f = openpyxl.load_workbook(EXCEL_WORKBOOK_PATH, data_only=False)
    assert wb_f.sheetnames == REQUIRED_SHEETS

    # Collect formula corpus from analytical sheets + first 5 rows of large tables
    formulas = []
    for name in REQUIRED_SHEETS:
        ws = wb_f[name]
        max_r = min(ws.max_row, 60)
        for row in ws.iter_rows(min_row=1, max_row=max_r, values_only=True):
            for v in row:
                if isinstance(v, str) and v.startswith("="):
                    formulas.append(v.upper())

    corpus = "\n".join(formulas)
    for fn in [
        "XLOOKUP(",
        "INDEX(",
        "MATCH(",
        "SUMIFS(",
        "COUNTIFS(",
        "IF(",
        "IFS(",
        "IFERROR(",
        "SUMPRODUCT(",
        "RANK.EQ(",
        "EOMONTH(",
        "YEAR(",
        "MONTH(",
    ]:
        assert fn in corpus, f"Expected active Excel formula function {fn} not found in workbook!"

    # Conditional formatting present
    cf_total = sum(len(wb_f[name].conditional_formatting) for name in REQUIRED_SHEETS)
    assert cf_total >= 5, f"Expected >= 5 conditional formatting rules, found {cf_total}"


def test_excel_zero_formula_errors_in_cached_values():
    wb_v = openpyxl.load_workbook(EXCEL_WORKBOOK_PATH, data_only=True, read_only=True)
    try:
        errors = []
        for name in [
            "Repayment_Analysis",
            "Delinquency_Analysis",
            "Portfolio_Summary",
            "Pivot_Analysis",
            "Credit_Risk_Dashboard",
            "Formula_Guide",
        ]:
            ws = wb_v[name]
            for r_idx, row in enumerate(ws.iter_rows(values_only=True), 1):
                for c_idx, v in enumerate(row, 1):
                    if isinstance(v, str) and v in EXCEL_ERROR_TOKENS:
                        errors.append(f"{name}!R{r_idx}C{c_idx}={v}")
        assert not errors, f"Excel workbook contains formula errors: {errors[:10]}"
    finally:
        wb_v.close()
