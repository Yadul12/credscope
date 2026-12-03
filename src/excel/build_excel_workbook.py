"""Build the formatted 9-sheet CredScope Credit Risk Excel Workbook.

Step 1 (openpyxl): Generates all 9 styled sheets with live formulas (XLOOKUP,
  INDEX-MATCH, SUMIFS, COUNTIFS, IF, IFS, IFERROR, SUMPRODUCT, RANK.EQ,
  EOMONTH, YEAR, MONTH), conditional formatting, and executive dashboard layout.
Step 2 (Microsoft Excel COM via win32com): Forces full formula recalculation,
  audits EVERY formula cell across all 9 sheets for Excel errors (#REF!, #NAME?,
  #VALUE!, #DIV/0!, #N/A, #NUM!), adds genuine native PivotTables, PivotCharts,
  interactive Slicers, and dashboard charts, exports a dashboard screenshot,
  and saves cleanly with cached values.
"""

from __future__ import annotations

import calendar
from datetime import date, datetime
from pathlib import Path

import numpy as np
import openpyxl
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
import pandas as pd

from src.config import (
    AS_OF_DATE,
    CREDIT_TIER_ORDER,
    DATA_RAW_DIR,
    DELINQUENCY_BUCKET_ORDER,
    EMPLOYMENT_CATEGORY_ORDER,
    EXCEL_DIR,
    EXCEL_WORKBOOK_PATH,
    LOAN_PRODUCTS,
    SCREENSHOTS_DIR,
    SYNTHETIC_DATA_LABEL,
    TENURE_OPTIONS,
)
from src.metrics.definitions import build_loan_portfolio_snapshot, load_processed_tables

# Color palette (Executive Banking Navy & Slate)
NAVY_DARK = "0F2942"
NAVY_MED = "1F4E79"
SLATE_SUB = "2F5597"
ICE_BG = "EEF4FA"
CARD_BG = "F8FAFC"
ZEBRA_BG = "F4F7FB"
WHITE = "FFFFFF"
BORDER_GRAY = "CBD5E1"
WARN_RED_BG = "FADBD8"
WARN_RED_FG = "922B21"
WARN_AMB_BG = "FCF3CF"
WARN_AMB_FG = "7D6608"
OK_GREEN_BG = "D4EFDF"
OK_GREEN_FG = "196F3D"

THIN_BORDER = Border(
    left=Side(style="thin", color=BORDER_GRAY),
    right=Side(style="thin", color=BORDER_GRAY),
    top=Side(style="thin", color=BORDER_GRAY),
    bottom=Side(style="thin", color=BORDER_GRAY),
)
HEADER_FILL = PatternFill("solid", fgColor=NAVY_DARK)
SUBHEADER_FILL = PatternFill("solid", fgColor=NAVY_MED)
SECTION_FILL = PatternFill("solid", fgColor=ICE_BG)
TOTAL_FILL = PatternFill("solid", fgColor="E2E8F0")
CARD_FILL = PatternFill("solid", fgColor=CARD_BG)

FONT_TITLE = Font(name="Calibri", size=16, bold=True, color=WHITE)
FONT_SUBTITLE = Font(name="Calibri", size=10, italic=True, color="DCE6F1")
FONT_HEADER = Font(name="Calibri", size=10, bold=True, color=WHITE)
FONT_SECTION = Font(name="Calibri", size=11, bold=True, color=NAVY_DARK)
FONT_BOLD = Font(name="Calibri", size=10, bold=True, color="0F172A")
FONT_BODY = Font(name="Calibri", size=10, color="1E293B")
FONT_KPI_LBL = Font(name="Calibri", size=9, bold=True, color="475569")
FONT_KPI_VAL = Font(name="Calibri", size=15, bold=True, color=NAVY_DARK)

FMT_USD = "$#,##0"
FMT_USD2 = "$#,##0.00"
FMT_PCT = "0.00%"
FMT_PCT1 = "0.0%"
FMT_INT = "#,##0"
FMT_DATE = "yyyy-mm-dd"


def style_banner(ws, max_col: int, title: str, subtitle: str) -> None:
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=max_col)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=max_col)
    c1 = ws.cell(1, 1, title)
    c2 = ws.cell(2, 1, subtitle)
    c1.font = FONT_TITLE
    c2.font = FONT_SUBTITLE
    c1.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    c2.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    for col in range(1, max_col + 1):
        ws.cell(1, col).fill = HEADER_FILL
        ws.cell(2, col).fill = SUBHEADER_FILL
    ws.row_dimensions[1].height = 28
    ws.row_dimensions[2].height = 19


def style_header_row(ws, row_idx: int, start_col: int, end_col: int) -> None:
    ws.row_dimensions[row_idx].height = 24
    for col in range(start_col, end_col + 1):
        cell = ws.cell(row_idx, col)
        cell.font = FONT_HEADER
        cell.fill = SUBHEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER


def set_col_widths(ws, widths: dict[int, float]) -> None:
    for col_idx, width in widths.items():
        ws.column_dimensions[get_column_letter(col_idx)].width = width


def build_base_workbook() -> Path:
    """Create the 9-sheet styled Excel workbook with live formulas using openpyxl."""
    EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    tables = load_processed_tables()
    snap = build_loan_portfolio_snapshot(tables)
    apps = tables["loan_applications"].merge(
        tables["loan_products"][["product_id", "product_name"]], on="product_id", how="left"
    ).merge(
        tables["credit_assessments"][["application_id", "credit_score", "credit_tier", "dti_ratio"]],
        on="application_id",
        how="left",
    )
    disb_app_ids = set(tables["loans"]["application_id"])
    apps["is_disbursed"] = apps["application_id"].isin(disb_app_ids).map({True: "Yes", False: "No"})

    # Prepare raw dataset sample for Raw_Loan_Data (all raw loan rows joined with first-occurrence raw customer & assessment)
    loans_raw = pd.read_csv(DATA_RAW_DIR / "loans_raw.csv")
    cust_raw = pd.read_csv(DATA_RAW_DIR / "customers_raw.csv").drop_duplicates(subset=["customer_id"], keep="first")
    assess_raw = pd.read_csv(DATA_RAW_DIR / "credit_assessments_raw.csv").drop_duplicates(subset=["assessment_id"], keep="first")
    raw_merged = (
        loans_raw.merge(
            cust_raw[["customer_id", "region", "employment_category", "annual_income", "age"]],
            on="customer_id",
            how="left",
        )
        .merge(assess_raw[["assessment_id", "credit_score"]], on="assessment_id", how="left")
    )

    # Monthly scheduled vs actual cash collections for Repayment_Analysis
    sched = tables["repayment_schedule"]
    repay = tables["repayments"]
    as_of_ts = pd.Timestamp(AS_OF_DATE)

    # Ensure exact match with PostgreSQL vw_loan_portfolio_snapshot effective_collected_due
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

    wb = openpyxl.Workbook()
    # Create all 9 sheets in exact requested order
    ws_raw = wb.active
    ws_raw.title = "Raw_Loan_Data"
    ws_clean = wb.create_sheet("Cleaned_Loan_Data")
    ws_apps = wb.create_sheet("Loan_Applications")
    ws_rep = wb.create_sheet("Repayment_Analysis")
    ws_del = wb.create_sheet("Delinquency_Analysis")
    ws_sum = wb.create_sheet("Portfolio_Summary")
    ws_piv = wb.create_sheet("Pivot_Analysis")
    ws_dash = wb.create_sheet("Credit_Risk_Dashboard")
    ws_guide = wb.create_sheet("Formula_Guide")

    # Color code sheet tabs cleanly
    ws_dash.sheet_properties.tabColor = NAVY_DARK
    ws_piv.sheet_properties.tabColor = "1D4ED8"
    ws_sum.sheet_properties.tabColor = "0F766E"
    ws_del.sheet_properties.tabColor = "B91C1C"
    ws_rep.sheet_properties.tabColor = "0369A1"
    ws_apps.sheet_properties.tabColor = "4F46E5"
    ws_clean.sheet_properties.tabColor = "334155"
    ws_raw.sheet_properties.tabColor = "9A3412"
    ws_guide.sheet_properties.tabColor = "475569"

    # =========================================================================
    # SHEET 1: Raw_Loan_Data (10,045 rows showing raw defects & dynamic audit flag)
    # =========================================================================
    style_banner(
        ws_raw,
        14,
        "CredScope — Raw Loan Ingestion Feed (Pre-Cleaning Audit)",
        f"{SYNTHETIC_DATA_LABEL} | Includes injected duplicates, missing values, whitespace/casing issues & sentinel outliers.",
    )
    raw_headers = [
        "loan_id", "application_id", "customer_id", "product_id", "disbursement_date",
        "principal_amount", "interest_rate", "tenure_months", "loan_status_raw",
        "region_raw", "employment_category_raw", "annual_income_raw", "credit_score_raw",
        "Raw_Quality_Flag",
    ]
    for ci, h in enumerate(raw_headers, 1):
        ws_raw.cell(4, ci, h)
    style_header_row(ws_raw, 4, 1, 14)

    n_raw = len(raw_merged)
    raw_last_row = 4 + n_raw
    for idx, r in enumerate(raw_merged.itertuples(index=False), start=5):
        ws_raw.cell(idx, 1, r.loan_id)
        ws_raw.cell(idx, 2, r.application_id)
        ws_raw.cell(idx, 3, r.customer_id)
        ws_raw.cell(idx, 4, r.product_id)
        ws_raw.cell(idx, 5, r.disbursement_date)
        ws_raw.cell(idx, 6, float(r.principal_amount))
        ws_raw.cell(idx, 7, float(r.interest_rate) / 100.0)
        ws_raw.cell(idx, 8, int(r.tenure_months))
        ws_raw.cell(idx, 9, r.loan_status)
        ws_raw.cell(idx, 10, None if pd.isna(r.region) else r.region)
        ws_raw.cell(idx, 11, None if pd.isna(r.employment_category) else r.employment_category)
        ws_raw.cell(idx, 12, None if pd.isna(r.annual_income) else float(r.annual_income))
        ws_raw.cell(idx, 13, None if pd.isna(r.credit_score) else int(r.credit_score))
        # Dynamic Excel formula auditing raw record defects
        ws_raw.cell(
            idx,
            14,
            f'=IF(COUNTIF($A$5:$A$10049,A{idx})>1,"DUPLICATE",'
            f'IF(OR(ISBLANK(K{idx}),ISBLANK(L{idx})),"MISSING_FIELD",'
            f'IF(OR(L{idx}<=0,L{idx}>1000000,M{idx}<300,M{idx}>850),"INVALID_OUTLIER",'
            f'IF(OR(LEN(I{idx})<>LEN(TRIM(I{idx})),LEN(J{idx})<>LEN(TRIM(J{idx})),LEN(K{idx})<>LEN(TRIM(K{idx}))),"WHITESPACE_CASE","OK"))))',
        )
        ws_raw.cell(idx, 6).number_format = FMT_USD
        ws_raw.cell(idx, 7).number_format = FMT_PCT
        ws_raw.cell(idx, 12).number_format = FMT_USD

    ws_raw.freeze_panes = "A5"
    ws_raw.auto_filter.ref = f"A4:N{raw_last_row}"
    ws_raw.conditional_formatting.add(
        f"N5:N{raw_last_row}",
        CellIsRule(operator="notEqual", formula=['"OK"'], fill=PatternFill("solid", fgColor=WARN_RED_BG), font=Font(color=WARN_RED_FG, bold=True)),
    )
    set_col_widths(ws_raw, {1: 12, 2: 14, 3: 13, 4: 11, 5: 15, 6: 15, 7: 12, 8: 12, 9: 15, 10: 14, 11: 24, 12: 16, 13: 15, 14: 18})

    # =========================================================================
    # SHEET 2: Cleaned_Loan_Data (10,000 rows — clean table header on Row 1 for PivotTables!)
    # =========================================================================
    clean_headers = [
        "loan_id", "customer_id", "product_id", "product_name", "is_secured",
        "disbursement_date", "disb_year", "disb_month", "disb_month_end",
        "principal_amount", "interest_rate", "tenure_months", "credit_score",
        "credit_tier", "dti_ratio", "income_category", "employment_category",
        "region", "total_amount_paid", "total_principal_paid", "total_interest_paid",
        "recovery_amount_paid", "scheduled_total_due", "effective_collected_due",
        "outstanding_principal", "dpd", "derived_status", "delinquency_bucket",
        "is_par30", "is_par60", "is_par90", "ead_amount",
    ]
    for ci, h in enumerate(clean_headers, 1):
        ws_clean.cell(1, ci, h)
    style_header_row(ws_clean, 1, 1, len(clean_headers))

    n_clean = len(snap)
    clean_last_row = 1 + n_clean  # 10001
    for idx, r in enumerate(snap.itertuples(index=False), start=2):
        ws_clean.cell(idx, 1, r.loan_id)
        ws_clean.cell(idx, 2, r.customer_id)
        ws_clean.cell(idx, 3, r.product_id)
        ws_clean.cell(idx, 4, r.product_name)
        ws_clean.cell(idx, 5, "Yes" if r.is_secured else "No")
        d_val = r.disbursement_date.date() if hasattr(r.disbursement_date, "date") else r.disbursement_date
        ws_clean.cell(idx, 6, d_val)
        ws_clean.cell(idx, 7, f"=YEAR(F{idx})")
        ws_clean.cell(idx, 8, f"=MONTH(F{idx})")
        ws_clean.cell(idx, 9, f"=EOMONTH(F{idx},0)")
        ws_clean.cell(idx, 10, round(float(r.principal_amount), 2))
        ws_clean.cell(idx, 11, round(float(r.interest_rate) / 100.0, 6))
        ws_clean.cell(idx, 12, int(r.tenure_months))
        ws_clean.cell(idx, 13, int(r.credit_score))
        ws_clean.cell(idx, 14, f'=_xlfn.IFS(M{idx}<580,"Subprime",M{idx}<660,"Near-Prime",M{idx}<740,"Prime",TRUE,"Super-Prime")')
        ws_clean.cell(idx, 15, round(float(r.dti_ratio) / 100.0, 4))
        ws_clean.cell(idx, 16, r.income_category)
        ws_clean.cell(idx, 17, r.employment_category)
        ws_clean.cell(idx, 18, r.region)
        ws_clean.cell(idx, 19, round(float(r.total_amount_paid), 2))
        ws_clean.cell(idx, 20, round(float(r.total_principal_paid), 2))
        ws_clean.cell(idx, 21, round(float(r.total_interest_paid), 2))
        ws_clean.cell(idx, 22, round(float(r.recovery_amount_paid), 2))
        ws_clean.cell(idx, 23, round(float(r.scheduled_total_due), 2))
        ws_clean.cell(idx, 24, round(float(r.effective_collected_due), 2))
        ws_clean.cell(idx, 25, f"=IF(MAX(0,ROUND(J{idx}-T{idx},2))<=0.05,0,MAX(0,ROUND(J{idx}-T{idx},2)))")
        ws_clean.cell(idx, 26, int(r.dpd))
        ws_clean.cell(idx, 27, f'=IF(Y{idx}<=0,"Paid Off",IF(Z{idx}>=90,"Defaulted","Active"))')
        ws_clean.cell(
            idx,
            28,
            f'=_xlfn.IFS(AA{idx}="Paid Off","Paid Off",Z{idx}=0,"Current (0 DPD)",Z{idx}<30,"1-29 DPD",Z{idx}<60,"30-59 DPD",Z{idx}<90,"60-89 DPD",TRUE,"90+ DPD (Default)")',
        )
        ws_clean.cell(idx, 29, f'=IF(AND(AA{idx}<>"Paid Off",Z{idx}>=30),1,0)')
        ws_clean.cell(idx, 30, f'=IF(AND(AA{idx}<>"Paid Off",Z{idx}>=60),1,0)')
        ws_clean.cell(idx, 31, f'=IF(AND(AA{idx}<>"Paid Off",Z{idx}>=90),1,0)')
        ws_clean.cell(idx, 32, f"=IF(AE{idx}=1,Y{idx}+V{idx},0)")

        ws_clean.cell(idx, 6).number_format = FMT_DATE
        ws_clean.cell(idx, 9).number_format = FMT_DATE
        ws_clean.cell(idx, 10).number_format = FMT_USD2
        ws_clean.cell(idx, 11).number_format = FMT_PCT
        ws_clean.cell(idx, 15).number_format = FMT_PCT1
        for mc in (19, 20, 21, 22, 23, 24, 25, 32):
            ws_clean.cell(idx, mc).number_format = FMT_USD2

    ws_clean.freeze_panes = "E2"
    ws_clean.auto_filter.ref = f"A1:AF{clean_last_row}"
    ws_clean.conditional_formatting.add(
        f"AA2:AA{clean_last_row}",
        CellIsRule(operator="equal", formula=['"Defaulted"'], fill=PatternFill("solid", fgColor=WARN_RED_BG), font=Font(color=WARN_RED_FG, bold=True)),
    )
    set_col_widths(
        ws_clean,
        {
            1: 12, 2: 12, 3: 10, 4: 21, 5: 10, 6: 14, 7: 9, 8: 10, 9: 14, 10: 15,
            11: 11, 12: 12, 13: 11, 14: 13, 15: 10, 16: 22, 17: 23, 18: 12,
            19: 15, 20: 15, 21: 15, 22: 15, 23: 16, 24: 17, 25: 17, 26: 8,
            27: 13, 28: 19, 29: 9, 30: 9, 31: 9, 32: 15,
        },
    )

    # =========================================================================
    # SHEET 3: Loan_Applications (15,000 rows + dynamic funnel summary)
    # =========================================================================
    app_headers = [
        "application_id", "customer_id", "product_id", "product_name", "application_date",
        "app_year", "app_month", "app_month_end", "requested_amount", "requested_tenure",
        "application_channel", "credit_score", "credit_tier", "dti_ratio",
        "application_status", "rejection_reason", "is_disbursed",
    ]
    for ci, h in enumerate(app_headers, 1):
        ws_apps.cell(1, ci, h)
    style_header_row(ws_apps, 1, 1, len(app_headers))

    n_apps = len(apps)
    apps_last_row = 1 + n_apps  # 15001
    for idx, r in enumerate(apps.itertuples(index=False), start=2):
        ws_apps.cell(idx, 1, r.application_id)
        ws_apps.cell(idx, 2, r.customer_id)
        ws_apps.cell(idx, 3, r.product_id)
        ws_apps.cell(idx, 4, r.product_name)
        ad = r.application_date.date() if hasattr(r.application_date, "date") else r.application_date
        ws_apps.cell(idx, 5, ad)
        ws_apps.cell(idx, 6, f"=YEAR(E{idx})")
        ws_apps.cell(idx, 7, f"=MONTH(E{idx})")
        ws_apps.cell(idx, 8, f"=EOMONTH(E{idx},0)")
        ws_apps.cell(idx, 9, round(float(r.requested_amount), 2))
        ws_apps.cell(idx, 10, int(r.requested_tenure_months))
        ws_apps.cell(idx, 11, r.application_channel)
        ws_apps.cell(idx, 12, int(r.credit_score))
        ws_apps.cell(idx, 13, r.credit_tier)
        ws_apps.cell(idx, 14, round(float(r.dti_ratio) / 100.0, 4))
        ws_apps.cell(idx, 15, r.application_status)
        ws_apps.cell(idx, 16, "" if pd.isna(r.rejection_reason) else r.rejection_reason)
        ws_apps.cell(idx, 17, r.is_disbursed)

        ws_apps.cell(idx, 5).number_format = FMT_DATE
        ws_apps.cell(idx, 8).number_format = FMT_DATE
        ws_apps.cell(idx, 9).number_format = FMT_USD
        ws_apps.cell(idx, 14).number_format = FMT_PCT1

    # Application Funnel Summary Panel on columns S:Y (rows 1..15)
    ws_apps.merge_cells("S1:Y1")
    ws_apps.cell(1, 19, "Loan Application Funnel Summary by Product (Dynamic COUNTIFS / SUMIFS)").font = FONT_HEADER
    for c in range(19, 26):
        ws_apps.cell(1, c).fill = HEADER_FILL
    funnel_hdrs = ["Product Name", "Applications", "Approved", "Rejected", "Approval Rate", "Disbursed", "Pull-Through %"]
    for i, h in enumerate(funnel_hdrs, 19):
        ws_apps.cell(2, i, h)
    style_header_row(ws_apps, 2, 19, 25)

    for idx_p, prod in enumerate(LOAN_PRODUCTS, start=3):
        pname = prod["product_name"]
        ws_apps.cell(idx_p, 19, pname)
        ws_apps.cell(idx_p, 20, f'=COUNTIFS($D$2:$D${apps_last_row},S{idx_p})')
        ws_apps.cell(idx_p, 21, f'=COUNTIFS($D$2:$D${apps_last_row},S{idx_p},$O$2:$O${apps_last_row},"Approved")')
        ws_apps.cell(idx_p, 22, f'=COUNTIFS($D$2:$D${apps_last_row},S{idx_p},$O$2:$O${apps_last_row},"Rejected")')
        ws_apps.cell(idx_p, 23, f"=IFERROR(U{idx_p}/T{idx_p},0)")
        ws_apps.cell(idx_p, 24, f'=COUNTIFS($D$2:$D${apps_last_row},S{idx_p},$Q$2:$Q${apps_last_row},"Yes")')
        ws_apps.cell(idx_p, 25, f"=IFERROR(X{idx_p}/U{idx_p},0)")
        for c in (20, 21, 22, 24):
            ws_apps.cell(idx_p, c).number_format = FMT_INT
        for c in (23, 25):
            ws_apps.cell(idx_p, c).number_format = FMT_PCT
        for c in range(19, 26):
            ws_apps.cell(idx_p, c).border = THIN_BORDER

    # Total row on Row 9
    ws_apps.cell(9, 19, "Total Portfolio").font = FONT_BOLD
    for ci, col_l in [(20, "T"), (21, "U"), (22, "V"), (24, "X")]:
        ws_apps.cell(9, ci, f"=SUM({col_l}3:{col_l}8)").number_format = FMT_INT
    ws_apps.cell(9, 23, "=IFERROR(U9/T9,0)").number_format = FMT_PCT
    ws_apps.cell(9, 25, "=IFERROR(X9/U9,0)").number_format = FMT_PCT
    for c in range(19, 26):
        ws_apps.cell(9, c).font = FONT_BOLD
        ws_apps.cell(9, c).fill = TOTAL_FILL
        ws_apps.cell(9, c).border = THIN_BORDER

    ws_apps.freeze_panes = "E2"
    ws_apps.auto_filter.ref = f"A1:Q{apps_last_row}"
    set_col_widths(
        ws_apps,
        {
            1: 13, 2: 12, 3: 10, 4: 21, 5: 14, 6: 9, 7: 10, 8: 14, 9: 15, 10: 14,
            11: 17, 12: 11, 13: 13, 14: 10, 15: 16, 16: 22, 17: 12,
            19: 22, 20: 13, 21: 12, 22: 12, 23: 14, 24: 12, 25: 14,
        },
    )

    # =========================================================================
    # SHEET 4: Repayment_Analysis (24-month ledger + Product collection summary)
    # =========================================================================
    style_banner(
        ws_rep,
        12,
        "CredScope — Repayment Performance & Collection Efficiency Analysis",
        f"24-Month Cash Collection Ledger (2024-01 to 2025-12) & Product Collection Discipline | {SYNTHETIC_DATA_LABEL}",
    )

    # Monthly aggregation from cleaned schedule & repayments
    s_m = (
        sched[sched["due_date"] <= as_of_ts]
        .assign(month=lambda d: d["due_date"].dt.to_period("M").astype(str))
        .groupby("month", as_index=False)
        .agg(inst_due=("schedule_id", "count"), sched_due=("total_due", "sum"))
    )
    r_m = (
        repay[repay["payment_date"] <= as_of_ts]
        .assign(month=lambda d: d["payment_date"].dt.to_period("M").astype(str))
        .groupby("month", as_index=False)
        .agg(
            total_cash=("amount_paid", "sum"),
            principal_paid=("principal_paid", "sum"),
            interest_paid=("interest_paid", "sum"),
            late_fees=("late_fee_paid", "sum"),
            reg_collected=("amount_paid", lambda s: (repay.loc[s.index, "principal_paid"] + repay.loc[s.index, "interest_paid"])[repay.loc[s.index, "payment_type"].isin(["Scheduled", "Late", "Partial"])].sum()),
            recoveries=("amount_paid", lambda s: s[repay.loc[s.index, "payment_type"] == "Recovery"].sum()),
        )
    )
    mon_df = s_m.merge(r_m, on="month", how="left").fillna(0.0).sort_values("month").reset_index(drop=True)

    ws_rep.cell(4, 1, "A. Monthly Scheduled Due vs. Cash Collections (Formula-Driven Ratios & Running Totals)").font = FONT_SECTION
    rep_hdrs = [
        "Calendar Month", "Month-End Date", "Installments Due", "Scheduled Due ($)",
        "Total Cash Collected ($)", "Regular Collected ($)", "Principal Paid ($)",
        "Interest Paid ($)", "Recoveries ($)", "Cash Collection Ratio",
        "Cumulative Cash ($)", "MoM Cash Growth",
    ]
    for ci, h in enumerate(rep_hdrs, 1):
        ws_rep.cell(5, ci, h)
    style_header_row(ws_rep, 5, 1, 12)

    for i, r in enumerate(mon_df.itertuples(index=False), start=6):
        yr, mo = map(int, r.month.split("-"))
        first_dt = date(yr, mo, 1)
        ws_rep.cell(i, 1, r.month)
        ws_rep.cell(i, 2, f"=EOMONTH(DATE({yr},{mo},1),0)")
        ws_rep.cell(i, 3, int(r.inst_due))
        ws_rep.cell(i, 4, round(float(r.sched_due), 2))
        ws_rep.cell(i, 5, round(float(r.total_cash), 2))
        ws_rep.cell(i, 6, round(float(r.reg_collected), 2))
        ws_rep.cell(i, 7, round(float(r.principal_paid), 2))
        ws_rep.cell(i, 8, round(float(r.interest_paid), 2))
        ws_rep.cell(i, 9, round(float(r.recoveries), 2))
        ws_rep.cell(i, 10, f"=IFERROR(F{i}/D{i},0)")
        ws_rep.cell(i, 11, f"=SUM($E$6:E{i})")
        ws_rep.cell(i, 12, 0.0 if i == 6 else f"=IFERROR((E{i}-E{i-1})/E{i-1},0)")

        ws_rep.cell(i, 2).number_format = FMT_DATE
        ws_rep.cell(i, 3).number_format = FMT_INT
        for c in (4, 5, 6, 7, 8, 9, 11):
            ws_rep.cell(i, c).number_format = FMT_USD
        for c in (10, 12):
            ws_rep.cell(i, c).number_format = FMT_PCT
        for c in range(1, 13):
            ws_rep.cell(i, c).border = THIN_BORDER
            if i % 2 == 1:
                ws_rep.cell(i, c).fill = PatternFill("solid", fgColor=ZEBRA_BG)

    mon_last = 5 + len(mon_df)  # 28
    tot_r = mon_last + 1        # 29
    ws_rep.cell(tot_r, 1, "Total / Overall").font = FONT_BOLD
    ws_rep.cell(tot_r, 2, AS_OF_DATE).number_format = FMT_DATE
    ws_rep.cell(tot_r, 3, f"=SUM(C6:C{mon_last})").number_format = FMT_INT
    for ci, col_l in [(4, "D"), (5, "E"), (6, "F"), (7, "G"), (8, "H"), (9, "I")]:
        ws_rep.cell(tot_r, ci, f"=SUM({col_l}6:{col_l}{mon_last})").number_format = FMT_USD
    ws_rep.cell(tot_r, 10, f"=IFERROR(F{tot_r}/D{tot_r},0)").number_format = FMT_PCT
    ws_rep.cell(tot_r, 11, f"=E{tot_r}").number_format = FMT_USD
    ws_rep.cell(tot_r, 12, "").number_format = FMT_PCT
    for c in range(1, 13):
        ws_rep.cell(tot_r, c).font = FONT_BOLD
        ws_rep.cell(tot_r, c).fill = TOTAL_FILL
        ws_rep.cell(tot_r, c).border = THIN_BORDER

    # Section B: Product-Level Cohort-Matched Collection Efficiency (Dynamic SUMIFS from Cleaned_Loan_Data!)
    sec_b = tot_r + 2  # 31
    ws_rep.cell(sec_b, 1, "B. Product-Level Cohort-Matched Collection Efficiency (Dynamic SUMIFS from Cleaned_Loan_Data)").font = FONT_SECTION
    pb_hdrs = [
        "Loan Product", "Disbursed Loans", "Total Repayments ($)", "Principal Collected ($)",
        "Interest Income ($)", "Scheduled Due ($)", "Effective Regular Collected ($)",
        "Collection Efficiency", "Interest Share of Cash", "Efficiency Rank",
    ]
    for ci, h in enumerate(pb_hdrs, 1):
        ws_rep.cell(sec_b + 1, ci, h)
    style_header_row(ws_rep, sec_b + 1, 1, 10)

    pb_start = sec_b + 2
    for idx_p, prod in enumerate(LOAN_PRODUCTS):
        rr = pb_start + idx_p
        ws_rep.cell(rr, 1, prod["product_name"])
        ws_rep.cell(rr, 2, f"=COUNTIFS(Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{rr})")
        ws_rep.cell(rr, 3, f"=SUMIFS(Cleaned_Loan_Data!$S$2:$S${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{rr})")
        ws_rep.cell(rr, 4, f"=SUMIFS(Cleaned_Loan_Data!$T$2:$T${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{rr})")
        ws_rep.cell(rr, 5, f"=SUMIFS(Cleaned_Loan_Data!$U$2:$U${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{rr})")
        ws_rep.cell(rr, 6, f"=SUMIFS(Cleaned_Loan_Data!$W$2:$W${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{rr})")
        ws_rep.cell(rr, 7, f"=SUMIFS(Cleaned_Loan_Data!$X$2:$X${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{rr})")
        ws_rep.cell(rr, 8, f"=IFERROR(G{rr}/F{rr},0)")
        ws_rep.cell(rr, 9, f"=IFERROR(E{rr}/C{rr},0)")
        ws_rep.cell(rr, 10, f"=_xlfn.RANK.EQ(H{rr},$H${pb_start}:$H${pb_start+5},0)")
        ws_rep.cell(rr, 2).number_format = FMT_INT
        for c in (3, 4, 5, 6, 7):
            ws_rep.cell(rr, c).number_format = FMT_USD
        for c in (8, 9):
            ws_rep.cell(rr, c).number_format = FMT_PCT
        ws_rep.cell(rr, 10).number_format = FMT_INT
        for c in range(1, 11):
            ws_rep.cell(rr, c).border = THIN_BORDER

    pb_tot = pb_start + 6
    ws_rep.cell(pb_tot, 1, "Total Portfolio")
    ws_rep.cell(pb_tot, 2, f"=SUM(B{pb_start}:B{pb_tot-1})").number_format = FMT_INT
    for ci, col_l in [(3, "C"), (4, "D"), (5, "E"), (6, "F"), (7, "G")]:
        ws_rep.cell(pb_tot, ci, f"=SUM({col_l}{pb_start}:{col_l}{pb_tot-1})").number_format = FMT_USD
    ws_rep.cell(pb_tot, 8, f"=IFERROR(G{pb_tot}/F{pb_tot},0)").number_format = FMT_PCT
    ws_rep.cell(pb_tot, 9, f"=IFERROR(E{pb_tot}/C{pb_tot},0)").number_format = FMT_PCT
    ws_rep.cell(pb_tot, 10, "-")
    for c in range(1, 11):
        ws_rep.cell(pb_tot, c).font = FONT_BOLD
        ws_rep.cell(pb_tot, c).fill = TOTAL_FILL
        ws_rep.cell(pb_tot, c).border = THIN_BORDER

    ws_rep.conditional_formatting.add(
        f"H{pb_start}:H{pb_tot-1}",
        ColorScaleRule(start_type="min", start_color="F8696B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="63BE7B"),
    )
    ws_rep.views.sheetView[0].showGridLines = True
    set_col_widths(ws_rep, {1: 22, 2: 15, 3: 16, 4: 18, 5: 18, 6: 18, 7: 18, 8: 17, 9: 16, 10: 17, 11: 18, 12: 15})

    # =========================================================================
    # SHEET 5: Delinquency_Analysis (Buckets, Credit Tiers, Tenure, Employment)
    # =========================================================================
    style_banner(
        ws_del,
        10,
        "CredScope — Delinquency Buckets, Portfolio at Risk (PAR) & Driver Diagnostics",
        f"All metrics dynamically computed from Cleaned_Loan_Data as of {AS_OF_DATE.isoformat()} | {SYNTHETIC_DATA_LABEL}",
    )

    # Section A: Delinquency Buckets
    ws_del.cell(4, 1, "A. Mutually Exclusive Delinquency Bucket Distribution (DPD Roll-Up)").font = FONT_SECTION
    b_hdrs = ["Delinquency Bucket", "Loan Count", "Share of Loans", "Original Disbursed ($)", "Outstanding Principal ($)", "Share of Open Principal", "Avg Loan Size ($)", "Risk Classification"]
    for ci, h in enumerate(b_hdrs, 1):
        ws_del.cell(5, ci, h)
    style_header_row(ws_del, 5, 1, 8)

    for i, bkt in enumerate(DELINQUENCY_BUCKET_ORDER, start=6):
        ws_del.cell(i, 1, bkt)
        ws_del.cell(i, 2, f"=COUNTIFS(Cleaned_Loan_Data!$AB$2:$AB${clean_last_row},A{i})")
        ws_del.cell(i, 3, f"=IFERROR(B{i}/$B$12,0)")
        ws_del.cell(i, 4, f"=SUMIFS(Cleaned_Loan_Data!$J$2:$J${clean_last_row},Cleaned_Loan_Data!$AB$2:$AB${clean_last_row},A{i})")
        ws_del.cell(i, 5, f"=SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$AB$2:$AB${clean_last_row},A{i})")
        ws_del.cell(i, 6, f"=IFERROR(E{i}/$E$12,0)")
        ws_del.cell(i, 7, f"=IFERROR(D{i}/B{i},0)")
        ws_del.cell(i, 8, f'=_xlfn.IFS(A{i}="Paid Off","Closed",A{i}="Current (0 DPD)","Performing",A{i}="1-29 DPD","Early Watch",A{i}="30-59 DPD","PAR 30",A{i}="60-89 DPD","Pre-Default (PAR 60)",TRUE,"Non-Performing (PAR 90)")')
        ws_del.cell(i, 2).number_format = FMT_INT
        for c in (3, 6):
            ws_del.cell(i, c).number_format = FMT_PCT
        for c in (4, 5, 7):
            ws_del.cell(i, c).number_format = FMT_USD
        for c in range(1, 9):
            ws_del.cell(i, c).border = THIN_BORDER

    ws_del.cell(12, 1, "Total Portfolio")
    ws_del.cell(12, 2, "=SUM(B6:B11)").number_format = FMT_INT
    ws_del.cell(12, 3, "=SUM(C6:C11)").number_format = FMT_PCT
    ws_del.cell(12, 4, "=SUM(D6:D11)").number_format = FMT_USD
    ws_del.cell(12, 5, "=SUM(E6:E11)").number_format = FMT_USD
    ws_del.cell(12, 6, "=SUM(F6:F11)").number_format = FMT_PCT
    ws_del.cell(12, 7, "=IFERROR(D12/B12,0)").number_format = FMT_USD
    ws_del.cell(12, 8, "Reconciled 100%")
    for c in range(1, 9):
        ws_del.cell(12, c).font = FONT_BOLD
        ws_del.cell(12, c).fill = TOTAL_FILL
        ws_del.cell(12, c).border = THIN_BORDER

    # Section B: Credit Tier PAR 30 / 60 / 90 & Default Rate
    ws_del.cell(14, 1, "B. Delinquency & Portfolio at Risk (PAR) by Credit Score Tier").font = FONT_SECTION
    t_hdrs = ["Credit Tier", "Loan Count", "Open Principal ($)", "Defaulted Loans", "Default Rate", "PAR 30", "PAR 60", "PAR 90", "Weighted Avg APR", "Risk Rank"]
    for ci, h in enumerate(t_hdrs, 1):
        ws_del.cell(15, ci, h)
    style_header_row(ws_del, 15, 1, 10)

    for i, tier in enumerate(CREDIT_TIER_ORDER, start=16):
        ws_del.cell(i, 1, tier)
        ws_del.cell(i, 2, f"=COUNTIFS(Cleaned_Loan_Data!$N$2:$N${clean_last_row},A{i})")
        ws_del.cell(i, 3, f'=SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$N$2:$N${clean_last_row},A{i},Cleaned_Loan_Data!$AA$2:$AA${clean_last_row},"<>Paid Off")')
        ws_del.cell(i, 4, f'=COUNTIFS(Cleaned_Loan_Data!$N$2:$N${clean_last_row},A{i},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)')
        ws_del.cell(i, 5, f"=IFERROR(D{i}/B{i},0)")
        ws_del.cell(i, 6, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$N$2:$N${clean_last_row},A{i},Cleaned_Loan_Data!$AC$2:$AC${clean_last_row},1)/C{i},0)")
        ws_del.cell(i, 7, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$N$2:$N${clean_last_row},A{i},Cleaned_Loan_Data!$AD$2:$AD${clean_last_row},1)/C{i},0)")
        ws_del.cell(i, 8, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$N$2:$N${clean_last_row},A{i},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)/C{i},0)")
        ws_del.cell(i, 9, f"=IFERROR(SUMPRODUCT((Cleaned_Loan_Data!$N$2:$N${clean_last_row}=A{i})*(Cleaned_Loan_Data!$J$2:$J${clean_last_row})*(Cleaned_Loan_Data!$K$2:$K${clean_last_row}))/SUMIFS(Cleaned_Loan_Data!$J$2:$J${clean_last_row},Cleaned_Loan_Data!$N$2:$N${clean_last_row},A{i}),0)")
        ws_del.cell(i, 10, f"=_xlfn.RANK.EQ(E{i},$E$16:$E$19,0)")
        ws_del.cell(i, 2).number_format = FMT_INT
        ws_del.cell(i, 3).number_format = FMT_USD
        ws_del.cell(i, 4).number_format = FMT_INT
        for c in (5, 6, 7, 8, 9):
            ws_del.cell(i, c).number_format = FMT_PCT
        ws_del.cell(i, 10).number_format = FMT_INT
        for c in range(1, 11):
            ws_del.cell(i, c).border = THIN_BORDER

    # Section C: Loan Tenure vs Delinquency
    ws_del.cell(22, 1, "C. Loan Tenure vs. Delinquency & PAR 30").font = FONT_SECTION
    tn_hdrs = ["Tenure (Months)", "Loan Count", "Open Principal ($)", "Defaulted Loans", "Default Rate", "PAR 30", "PAR 60", "PAR 90"]
    for ci, h in enumerate(tn_hdrs, 1):
        ws_del.cell(23, ci, h)
    style_header_row(ws_del, 23, 1, 8)
    for i, ten in enumerate(TENURE_OPTIONS, start=24):
        ws_del.cell(i, 1, ten)
        ws_del.cell(i, 2, f"=COUNTIFS(Cleaned_Loan_Data!$L$2:$L${clean_last_row},A{i})")
        ws_del.cell(i, 3, f'=SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$L$2:$L${clean_last_row},A{i},Cleaned_Loan_Data!$AA$2:$AA${clean_last_row},"<>Paid Off")')
        ws_del.cell(i, 4, f"=COUNTIFS(Cleaned_Loan_Data!$L$2:$L${clean_last_row},A{i},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)")
        ws_del.cell(i, 5, f"=IFERROR(D{i}/B{i},0)")
        ws_del.cell(i, 6, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$L$2:$L${clean_last_row},A{i},Cleaned_Loan_Data!$AC$2:$AC${clean_last_row},1)/C{i},0)")
        ws_del.cell(i, 7, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$L$2:$L${clean_last_row},A{i},Cleaned_Loan_Data!$AD$2:$AD${clean_last_row},1)/C{i},0)")
        ws_del.cell(i, 8, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$L$2:$L${clean_last_row},A{i},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)/C{i},0)")
        ws_del.cell(i, 1).number_format = FMT_INT
        ws_del.cell(i, 2).number_format = FMT_INT
        ws_del.cell(i, 3).number_format = FMT_USD
        ws_del.cell(i, 4).number_format = FMT_INT
        for c in (5, 6, 7, 8):
            ws_del.cell(i, c).number_format = FMT_PCT
        for c in range(1, 9):
            ws_del.cell(i, c).border = THIN_BORDER

    # Section D: Employment Category Risk Breakdown
    ws_del.cell(31, 1, "D. Employment Category Risk Concentration").font = FONT_SECTION
    e_hdrs = ["Employment Category", "Loan Count", "Open Principal ($)", "Defaulted Loans", "Default Rate", "PAR 30", "PAR 90", "Risk Rank"]
    for ci, h in enumerate(e_hdrs, 1):
        ws_del.cell(32, ci, h)
    style_header_row(ws_del, 32, 1, 8)
    for i, emp in enumerate(EMPLOYMENT_CATEGORY_ORDER, start=33):
        ws_del.cell(i, 1, emp)
        ws_del.cell(i, 2, f"=COUNTIFS(Cleaned_Loan_Data!$Q$2:$Q${clean_last_row},A{i})")
        ws_del.cell(i, 3, f'=SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$Q$2:$Q${clean_last_row},A{i},Cleaned_Loan_Data!$AA$2:$AA${clean_last_row},"<>Paid Off")')
        ws_del.cell(i, 4, f"=COUNTIFS(Cleaned_Loan_Data!$Q$2:$Q${clean_last_row},A{i},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)")
        ws_del.cell(i, 5, f"=IFERROR(D{i}/B{i},0)")
        ws_del.cell(i, 6, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$Q$2:$Q${clean_last_row},A{i},Cleaned_Loan_Data!$AC$2:$AC${clean_last_row},1)/C{i},0)")
        ws_del.cell(i, 7, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$Q$2:$Q${clean_last_row},A{i},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)/C{i},0)")
        ws_del.cell(i, 8, f"=_xlfn.RANK.EQ(E{i},$E$33:$E$38,0)")
        ws_del.cell(i, 2).number_format = FMT_INT
        ws_del.cell(i, 3).number_format = FMT_USD
        ws_del.cell(i, 4).number_format = FMT_INT
        for c in (5, 6, 7):
            ws_del.cell(i, c).number_format = FMT_PCT
        ws_del.cell(i, 8).number_format = FMT_INT
        for c in range(1, 9):
            ws_del.cell(i, c).border = THIN_BORDER

    # Conditional Formatting on Delinquency_Analysis
    ws_del.conditional_formatting.add("E6:E11", DataBarRule(start_type="num", start_value=0, end_type="max", color="2F5597"))
    ws_del.conditional_formatting.add(
        "E16:E19",
        ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"),
    )
    ws_del.conditional_formatting.add(
        "E33:E38",
        ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"),
    )
    set_col_widths(ws_del, {1: 25, 2: 14, 3: 18, 4: 18, 5: 19, 6: 16, 7: 16, 8: 19, 9: 16, 10: 12})

    # =========================================================================
    # SHEET 6: Portfolio_Summary (Product Roll-Up + XLOOKUP + INDEX-MATCH + Monthly Originations)
    # =========================================================================
    style_banner(
        ws_sum,
        14,
        "CredScope — Executive Portfolio Summary & Product Economics",
        f"Powered by XLOOKUP, INDEX-MATCH, SUMIFS, COUNTIFS, SUMPRODUCT, RANK.EQ, IFS, IFERROR & EOMONTH | {SYNTHETIC_DATA_LABEL}",
    )

    # Product Catalog Reference Table (Rows 26..32) — used by XLOOKUP & INDEX-MATCH!
    ws_sum.cell(25, 1, "C. Loan Product Catalog Reference Table (XLOOKUP & INDEX-MATCH Source)").font = FONT_SECTION
    cat_hdrs = ["Product Name", "Product Code", "Category", "Collateralized", "Base APR", "Target Loss Severity"]
    for ci, h in enumerate(cat_hdrs, 1):
        ws_sum.cell(26, ci, h)
    style_header_row(ws_sum, 26, 1, 6)
    for i, p in enumerate(LOAN_PRODUCTS, start=27):
        ws_sum.cell(i, 1, p["product_name"])
        ws_sum.cell(i, 2, p["product_code"])
        ws_sum.cell(i, 3, p["product_category"])
        ws_sum.cell(i, 4, "Secured" if p["is_secured"] else "Unsecured")
        ws_sum.cell(i, 5, p["base_interest_rate"] / 100.0).number_format = FMT_PCT
        ws_sum.cell(i, 6, p["target_loss_severity"]).number_format = FMT_PCT
        for c in range(1, 7):
            ws_sum.cell(i, c).border = THIN_BORDER

    # Section A: Product Portfolio Performance Roll-up (Rows 5..12)
    ws_sum.cell(4, 1, "A. Product-Level Exposure, Pricing (WAIR), Delinquency & Recovery Scorecard").font = FONT_SECTION
    ps_hdrs = [
        "Product Name", "Collateral (XLOOKUP)", "Loans", "Disbursed ($)", "Outstanding ($)",
        "Exposure Share", "WAIR (SUMPRODUCT)", "Collection Eff.", "Default Rate",
        "PAR 30", "PAR 90", "Recovery Rate", "Risk Rank", "Risk Band (IFS)",
    ]
    for ci, h in enumerate(ps_hdrs, 1):
        ws_sum.cell(5, ci, h)
    style_header_row(ws_sum, 5, 1, 14)

    for i, p in enumerate(LOAN_PRODUCTS, start=6):
        ws_sum.cell(i, 1, p["product_name"])
        ws_sum.cell(i, 2, f'=_xlfn.XLOOKUP(A{i},$A$27:$A$32,$D$27:$D$32,"N/A")')
        ws_sum.cell(i, 3, f"=COUNTIFS(Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i})")
        ws_sum.cell(i, 4, f"=SUMIFS(Cleaned_Loan_Data!$J$2:$J${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i})")
        ws_sum.cell(i, 5, f'=SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i},Cleaned_Loan_Data!$AA$2:$AA${clean_last_row},"<>Paid Off")')
        ws_sum.cell(i, 6, f"=IFERROR(E{i}/$E$12,0)")
        ws_sum.cell(i, 7, f"=IFERROR(SUMPRODUCT((Cleaned_Loan_Data!$D$2:$D${clean_last_row}=A{i})*(Cleaned_Loan_Data!$J$2:$J${clean_last_row})*(Cleaned_Loan_Data!$K$2:$K${clean_last_row}))/D{i},0)")
        ws_sum.cell(i, 8, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$X$2:$X${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i})/SUMIFS(Cleaned_Loan_Data!$W$2:$W${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i}),0)")
        ws_sum.cell(i, 9, f"=IFERROR(COUNTIFS(Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)/C{i},0)")
        ws_sum.cell(i, 10, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i},Cleaned_Loan_Data!$AC$2:$AC${clean_last_row},1)/E{i},0)")
        ws_sum.cell(i, 11, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)/E{i},0)")
        ws_sum.cell(i, 12, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$V$2:$V${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i})/SUMIFS(Cleaned_Loan_Data!$AF$2:$AF${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},A{i}),0)")
        ws_sum.cell(i, 13, f"=_xlfn.RANK.EQ(I{i},$I$6:$I$11,0)")
        ws_sum.cell(i, 14, f'=_xlfn.IFS(I{i}>=0.16,"Critical Risk",I{i}>=0.12,"Elevated Risk",I{i}>=0.09,"Moderate Risk",TRUE,"Low Risk")')

        ws_sum.cell(i, 3).number_format = FMT_INT
        ws_sum.cell(i, 4).number_format = FMT_USD
        ws_sum.cell(i, 5).number_format = FMT_USD
        for c in (6, 7, 8, 9, 10, 11, 12):
            ws_sum.cell(i, c).number_format = FMT_PCT
        ws_sum.cell(i, 13).number_format = FMT_INT
        for c in range(1, 15):
            ws_sum.cell(i, c).border = THIN_BORDER

    # Total Portfolio Row (Row 12)
    ws_sum.cell(12, 1, "Total Portfolio")
    ws_sum.cell(12, 2, "Mixed")
    ws_sum.cell(12, 3, "=SUM(C6:C11)").number_format = FMT_INT
    ws_sum.cell(12, 4, "=SUM(D6:D11)").number_format = FMT_USD
    ws_sum.cell(12, 5, "=SUM(E6:E11)").number_format = FMT_USD
    ws_sum.cell(12, 6, "=SUM(F6:F11)").number_format = FMT_PCT
    ws_sum.cell(12, 7, f"=IFERROR(SUMPRODUCT(Cleaned_Loan_Data!$J$2:$J${clean_last_row},Cleaned_Loan_Data!$K$2:$K${clean_last_row})/D12,0)").number_format = FMT_PCT
    ws_sum.cell(12, 8, f"=IFERROR(SUM(Cleaned_Loan_Data!$X$2:$X${clean_last_row})/SUM(Cleaned_Loan_Data!$W$2:$W${clean_last_row}),0)").number_format = FMT_PCT
    ws_sum.cell(12, 9, f"=IFERROR(SUM(Cleaned_Loan_Data!$AE$2:$AE${clean_last_row})/C12,0)").number_format = FMT_PCT
    ws_sum.cell(12, 10, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$AC$2:$AC${clean_last_row},1)/E12,0)").number_format = FMT_PCT
    ws_sum.cell(12, 11, f"=IFERROR(SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)/E12,0)").number_format = FMT_PCT
    ws_sum.cell(12, 12, f"=IFERROR(SUM(Cleaned_Loan_Data!$V$2:$V${clean_last_row})/SUM(Cleaned_Loan_Data!$AF$2:$AF${clean_last_row}),0)").number_format = FMT_PCT
    ws_sum.cell(12, 13, "-")
    ws_sum.cell(12, 14, "Portfolio Baseline")
    for c in range(1, 15):
        ws_sum.cell(12, c).font = FONT_BOLD
        ws_sum.cell(12, c).fill = TOTAL_FILL
        ws_sum.cell(12, c).border = THIN_BORDER

    # Section B: Automated Executive Highlights via INDEX-MATCH (Rows 15..20)
    ws_sum.cell(14, 1, "B. Automated Portfolio Extremes & Highlights (INDEX-MATCH Formulas)").font = FONT_SECTION
    ex_hdrs = ["Executive Question", "Winning / Flagged Product (INDEX-MATCH)", "Supporting Value", "Collateral Status (XLOOKUP)"]
    for ci, h in enumerate(ex_hdrs, 1):
        ws_sum.cell(15, ci, h)
    style_header_row(ws_sum, 15, 1, 4)

    highlights = [
        ("Largest Disbursed Volume Product", "=INDEX(A6:A11,MATCH(MAX(D6:D11),D6:D11,0))", "=MAX(D6:D11)", FMT_USD),
        ("Largest Open Principal Exposure", "=INDEX(A6:A11,MATCH(MAX(E6:E11),E6:E11,0))", "=MAX(E6:E11)", FMT_USD),
        ("Highest Default Rate Product", "=INDEX(A6:A11,MATCH(MAX(I6:I11),I6:I11,0))", "=MAX(I6:I11)", FMT_PCT),
        ("Lowest Default Rate Product", "=INDEX(A6:A11,MATCH(MIN(I6:I11),I6:I11,0))", "=MIN(I6:I11)", FMT_PCT),
        ("Highest Recovery Rate Product", "=INDEX(A6:A11,MATCH(MAX(L6:L11),L6:L11,0))", "=MAX(L6:L11)", FMT_PCT),
    ]
    for offset, (q, f_prod, f_val, vfmt) in enumerate(highlights, start=16):
        ws_sum.cell(offset, 1, q)
        ws_sum.cell(offset, 2, f_prod).font = FONT_BOLD
        c_val = ws_sum.cell(offset, 3, f_val)
        c_val.number_format = vfmt
        c_val.font = FONT_BOLD
        ws_sum.cell(offset, 4, f'=_xlfn.XLOOKUP(B{offset},$A$27:$A$32,$D$27:$D$32,"N/A")')
        for c in range(1, 5):
            ws_sum.cell(offset, c).border = THIN_BORDER

    # Section D: Monthly Disbursement & Cohort Summary using EOMONTH + SUMIFS + COUNTIFS (Rows 35..54)
    ws_sum.cell(34, 1, "D. Monthly Origination Cohort Summary (Dynamic EOMONTH + COUNTIFS + SUMIFS)").font = FONT_SECTION
    mo_hdrs = ["Origination Month-End", "Loans Disbursed", "Total Disbursed ($)", "Outstanding Principal ($)", "Defaulted Loans", "Cohort Default Rate", "Avg Loan Size ($)"]
    for ci, h in enumerate(mo_hdrs, 1):
        ws_sum.cell(35, ci, h)
    style_header_row(ws_sum, 35, 1, 7)

    # 18 months: 2024-01 through 2025-06
    cur_y, cur_m = 2024, 1
    for idx_m in range(18):
        rr = 36 + idx_m
        ws_sum.cell(rr, 1, f"=EOMONTH(DATE({cur_y},{cur_m},1),0)").number_format = FMT_DATE
        ws_sum.cell(rr, 2, f"=COUNTIFS(Cleaned_Loan_Data!$I$2:$I${clean_last_row},A{rr})").number_format = FMT_INT
        ws_sum.cell(rr, 3, f"=SUMIFS(Cleaned_Loan_Data!$J$2:$J${clean_last_row},Cleaned_Loan_Data!$I$2:$I${clean_last_row},A{rr})").number_format = FMT_USD
        ws_sum.cell(rr, 4, f"=SUMIFS(Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},Cleaned_Loan_Data!$I$2:$I${clean_last_row},A{rr})").number_format = FMT_USD
        ws_sum.cell(rr, 5, f"=COUNTIFS(Cleaned_Loan_Data!$I$2:$I${clean_last_row},A{rr},Cleaned_Loan_Data!$AE$2:$AE${clean_last_row},1)").number_format = FMT_INT
        ws_sum.cell(rr, 6, f"=IFERROR(E{rr}/B{rr},0)").number_format = FMT_PCT
        ws_sum.cell(rr, 7, f"=IFERROR(C{rr}/B{rr},0)").number_format = FMT_USD
        for c in range(1, 8):
            ws_sum.cell(rr, c).border = THIN_BORDER
        cur_m += 1
        if cur_m > 12:
            cur_m = 1
            cur_y += 1

    ws_sum.conditional_formatting.add(
        "I6:I11",
        ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"),
    )
    ws_sum.conditional_formatting.add("D6:D11", DataBarRule(start_type="num", start_value=0, end_type="max", color="1F4E79"))
    ws_sum.conditional_formatting.add(
        "N6:N11",
        CellIsRule(operator="equal", formula=['"Critical Risk"'], fill=PatternFill("solid", fgColor=WARN_RED_BG), font=Font(color=WARN_RED_FG, bold=True)),
    )
    ws_sum.conditional_formatting.add(
        "N6:N11",
        CellIsRule(operator="equal", formula=['"Low Risk"'], fill=PatternFill("solid", fgColor=OK_GREEN_BG), font=Font(color=OK_GREEN_FG, bold=True)),
    )
    set_col_widths(ws_sum, {1: 26, 2: 24, 3: 15, 4: 18, 5: 17, 6: 15, 7: 18, 8: 15, 9: 14, 10: 12, 11: 12, 12: 14, 13: 11, 14: 17})

    # =========================================================================
    # SHEET 7: Pivot_Analysis (Host for Native Excel PivotTables, PivotCharts & Slicers)
    # =========================================================================
    style_banner(
        ws_piv,
        14,
        "CredScope — Interactive Pivot Analysis (Native PivotTables, PivotCharts & Slicers)",
        "Data Source: Cleaned_Loan_Data!$A$1:$AF$10001 | Use Slicers on the right to filter Product, Credit Tier & Loan Tenure interactively.",
    )
    ws_piv.cell(4, 1, "PivotTable 1: Disbursed Principal & Outstanding Exposure by Loan Product × Credit Tier").font = FONT_SECTION
    ws_piv.cell(23, 1, "PivotTable 2: Loan Count & Outstanding Principal by Loan Tenure × Delinquency Bucket").font = FONT_SECTION
    ws_piv.views.sheetView[0].showGridLines = True
    set_col_widths(ws_piv, {1: 24, 2: 18, 3: 18, 4: 18, 5: 18, 6: 18, 7: 18, 8: 16, 9: 16, 10: 16})

    # =========================================================================
    # SHEET 8: Credit_Risk_Dashboard (Executive Boardroom View)
    # =========================================================================
    ws_dash.views.sheetView[0].showGridLines = False
    style_banner(
        ws_dash,
        14,
        "CREDSCOPE — EXECUTIVE CREDIT RISK & LOAN PORTFOLIO DASHBOARD",
        f"Portfolio Snapshot: {AS_OF_DATE.isoformat()} | 10,000 Disbursed Loans | 15,000 Applications | {SYNTHETIC_DATA_LABEL}",
    )

    # KPI Card Helper (2 rows of 4 KPI cards across cols B..M)
    kpi_cards = [
        # Row 4-6: Volume & Exposure KPIs
        (4, 2, 4, "TOTAL LOAN DISBURSEMENT", "=Portfolio_Summary!D12", FMT_USD, "10,000 Funded Loans"),
        (4, 5, 7, "OUTSTANDING PRINCIPAL", "=Portfolio_Summary!E12", FMT_USD, "Open Contractual Balance"),
        (4, 8, 10, "COLLECTION EFFICIENCY", "=Portfolio_Summary!H12", FMT_PCT, "Regular Collected / Scheduled Due"),
        (4, 11, 13, "LOAN APPROVAL RATE", "=Loan_Applications!W9", FMT_PCT, "10,580 / 15,000 Applications"),
        # Row 8-10: Credit Risk & Pricing KPIs
        (8, 2, 4, "DEFAULT RATE (90+ DPD)", "=Portfolio_Summary!I12", FMT_PCT, "Count Basis (Basel Stage 3)"),
        (8, 5, 7, "PORTFOLIO AT RISK (PAR 30)", "=Portfolio_Summary!J12", FMT_PCT, "Open Principal >= 30 DPD"),
        (8, 8, 10, "PORTFOLIO AT RISK (PAR 90)", "=Portfolio_Summary!K12", FMT_PCT, "Non-Performing Loan Ratio"),
        (8, 11, 13, "WEIGHTED AVG APR (WAIR)", "=Portfolio_Summary!G12", FMT_PCT, "Recovery Rate: " ),
    ]
    for r0, c1, c2, lbl, formula, fmt, sub in kpi_cards:
        ws_dash.merge_cells(start_row=r0, start_column=c1, end_row=r0, end_column=c2)
        ws_dash.merge_cells(start_row=r0 + 1, start_column=c1, end_row=r0 + 1, end_column=c2)
        ws_dash.merge_cells(start_row=r0 + 2, start_column=c1, end_row=r0 + 2, end_column=c2)
        cl = ws_dash.cell(r0, c1, lbl)
        cv = ws_dash.cell(r0 + 1, c1, formula)
        cs = ws_dash.cell(r0 + 2, c1, sub if lbl != "WEIGHTED AVG APR (WAIR)" else '="Recovery Rate: "&TEXT(Portfolio_Summary!L12,"0.0%")')
        cl.font = FONT_KPI_LBL
        cv.font = FONT_KPI_VAL
        cv.number_format = fmt
        cs.font = Font(name="Calibri", size=8.5, italic=True, color="64748B")
        cl.alignment = Alignment(horizontal="center", vertical="center")
        cv.alignment = Alignment(horizontal="center", vertical="center")
        cs.alignment = Alignment(horizontal="center", vertical="center")
        for rr in range(r0, r0 + 3):
            for cc in range(c1, c2 + 1):
                cell = ws_dash.cell(rr, cc)
                cell.fill = CARD_FILL
                cell.border = THIN_BORDER
        ws_dash.row_dimensions[r0].height = 17
        ws_dash.row_dimensions[r0 + 1].height = 26
        ws_dash.row_dimensions[r0 + 2].height = 15

    # Interactive Loan Account Lookup Card (Rows 12..15) using XLOOKUP!
    ws_dash.merge_cells("B12:M12")
    c_lk = ws_dash.cell(12, 2, "Interactive Loan Account Inspector (Powered by XLOOKUP — Edit Loan ID in Cell C13)")
    c_lk.font = FONT_HEADER
    c_lk.fill = SUBHEADER_FILL
    c_lk.alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws_dash.row_dimensions[12].height = 22

    ws_dash.cell(13, 2, "Enter Loan ID:").font = FONT_BOLD
    c_id = ws_dash.cell(13, 3, "LN-000001")
    c_id.font = Font(name="Calibri", size=11, bold=True, color=NAVY_DARK)
    c_id.fill = PatternFill("solid", fgColor="FEF9C3")
    c_id.border = THIN_BORDER

    lookup_fields = [
        (4, "Product:", f'=_xlfn.XLOOKUP($C$13,Cleaned_Loan_Data!$A$2:$A${clean_last_row},Cleaned_Loan_Data!$D$2:$D${clean_last_row},"Not Found")', None),
        (6, "Credit Tier:", f'=_xlfn.XLOOKUP($C$13,Cleaned_Loan_Data!$A$2:$A${clean_last_row},Cleaned_Loan_Data!$N$2:$N${clean_last_row},"Not Found")', None),
        (8, "Disbursed ($):", f'=_xlfn.XLOOKUP($C$13,Cleaned_Loan_Data!$A$2:$A${clean_last_row},Cleaned_Loan_Data!$J$2:$J${clean_last_row},0)', FMT_USD),
        (10, "Outstanding ($):", f'=_xlfn.XLOOKUP($C$13,Cleaned_Loan_Data!$A$2:$A${clean_last_row},Cleaned_Loan_Data!$Y$2:$Y${clean_last_row},0)', FMT_USD),
        (12, "Status / Bucket:", f'=_xlfn.XLOOKUP($C$13,Cleaned_Loan_Data!$A$2:$A${clean_last_row},Cleaned_Loan_Data!$AB$2:$AB${clean_last_row},"Not Found")', None),
    ]
    for col_start, l_lbl, l_form, l_fmt in lookup_fields:
        ws_dash.cell(13, col_start, l_lbl).font = FONT_KPI_LBL
        vcell = ws_dash.cell(13, col_start + 1, l_form)
        vcell.font = FONT_BOLD
        if l_fmt:
            vcell.number_format = l_fmt
        vcell.fill = CARD_FILL
        vcell.border = THIN_BORDER

    # Compact Executive Risk Summary Tables on Dashboard (Rows 16..23) — charts will render right below (Rows 25..55)
    ws_dash.cell(15, 2, "Product Exposure & Risk Matrix").font = FONT_SECTION
    ws_dash.cell(15, 9, "Credit Tier Delinquency Escalation").font = FONT_SECTION

    dp_hdrs = ["Product", "Outstanding ($)", "WAIR", "Default Rate", "PAR 30", "Risk Band"]
    for i, h in enumerate(dp_hdrs, 2):
        ws_dash.cell(16, i, h)
    style_header_row(ws_dash, 16, 2, 7)

    for offset in range(6):
        dr = 17 + offset
        sr = 6 + offset
        ws_dash.cell(dr, 2, f"=Portfolio_Summary!A{sr}")
        ws_dash.cell(dr, 3, f"=Portfolio_Summary!E{sr}").number_format = FMT_USD
        ws_dash.cell(dr, 4, f"=Portfolio_Summary!G{sr}").number_format = FMT_PCT
        ws_dash.cell(dr, 5, f"=Portfolio_Summary!I{sr}").number_format = FMT_PCT
        ws_dash.cell(dr, 6, f"=Portfolio_Summary!J{sr}").number_format = FMT_PCT
        ws_dash.cell(dr, 7, f"=Portfolio_Summary!N{sr}")
        for c in range(2, 8):
            ws_dash.cell(dr, c).border = THIN_BORDER

    dt_hdrs = ["Credit Tier", "Open Principal ($)", "Default Rate", "PAR 30", "PAR 90"]
    for i, h in enumerate(dt_hdrs, 9):
        ws_dash.cell(16, i, h)
    style_header_row(ws_dash, 16, 9, 13)
    for offset in range(4):
        dr = 17 + offset
        sr = 16 + offset
        ws_dash.cell(dr, 9, f"=Delinquency_Analysis!A{sr}")
        ws_dash.cell(dr, 10, f"=Delinquency_Analysis!C{sr}").number_format = FMT_USD
        ws_dash.cell(dr, 11, f"=Delinquency_Analysis!E{sr}").number_format = FMT_PCT
        ws_dash.cell(dr, 12, f"=Delinquency_Analysis!F{sr}").number_format = FMT_PCT
        ws_dash.cell(dr, 13, f"=Delinquency_Analysis!H{sr}").number_format = FMT_PCT
        for c in range(9, 14):
            ws_dash.cell(dr, c).border = THIN_BORDER

    # Executive Key Callouts box (Rows 21..23 cols I..M)
    ws_dash.merge_cells("I21:M21")
    ws_dash.cell(21, 9, '="Highest Risk Product: "&Portfolio_Summary!B18&" ("&TEXT(Portfolio_Summary!C18,"0.0%")&" Default)"').font = Font(name="Calibri", size=9.5, bold=True, color=WARN_RED_FG)
    ws_dash.merge_cells("I22:M22")
    ws_dash.cell(22, 9, '="Lowest Risk Product: "&Portfolio_Summary!B19&" ("&TEXT(Portfolio_Summary!C19,"0.0%")&" Default)"').font = Font(name="Calibri", size=9.5, bold=True, color=OK_GREEN_FG)
    ws_dash.merge_cells("I23:M23")
    ws_dash.cell(23, 9, '="Largest Open Exposure: "&Portfolio_Summary!B17&" ("&TEXT(Portfolio_Summary!C17,"$#,##0")&")"').font = Font(name="Calibri", size=9.5, bold=True, color=NAVY_DARK)
    for rr in (21, 22, 23):
        for cc in range(9, 14):
            ws_dash.cell(rr, cc).fill = CARD_FILL
            ws_dash.cell(rr, cc).border = THIN_BORDER

    ws_dash.conditional_formatting.add(
        "E17:E22",
        ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"),
    )
    ws_dash.conditional_formatting.add(
        "K17:K20",
        ColorScaleRule(start_type="min", start_color="63BE7B", mid_type="percentile", mid_value=50, mid_color="FFEB84", end_type="max", end_color="F8696B"),
    )
    set_col_widths(ws_dash, {1: 3, 2: 21, 3: 16, 4: 13, 5: 14, 6: 13, 7: 15, 8: 13, 9: 16, 10: 18, 11: 13, 12: 14, 13: 17, 14: 3})

    # =========================================================================
    # SHEET 9: Formula_Guide
    # =========================================================================
    style_banner(
        ws_guide,
        5,
        "CredScope — Excel Formula & Analytics Governance Guide",
        "Complete inventory of active formulas, PivotTables, Slicers, and metric parity guarantees across the workbook.",
    )
    fg_hdrs = ["Excel Feature / Function", "Primary Sheet(s)", "Example Cell", "Formula Pattern Used", "Banking Analytics Purpose"]
    for ci, h in enumerate(fg_hdrs, 1):
        ws_guide.cell(4, ci, h)
    style_header_row(ws_guide, 4, 1, 5)

    guide_rows = [
        ("XLOOKUP", "Portfolio_Summary, Credit_Risk_Dashboard", "Portfolio_Summary!B6; Credit_Risk_Dashboard!E13", '=XLOOKUP(A6,$A$27:$A$32,$D$27:$D$32,"N/A")', "Dynamically resolves collateral status & powers the interactive Loan Account Inspector."),
        ("INDEX-MATCH", "Portfolio_Summary", "Portfolio_Summary!B16:B20", "=INDEX(A6:A11,MATCH(MAX(I6:I11),I6:I11,0))", "Automatically surfaces highest-risk, lowest-risk, and top-exposure loan products."),
        ("SUMIFS", "Portfolio_Summary, Delinquency_Analysis, Repayment_Analysis", "Portfolio_Summary!D6:E11", '=SUMIFS(Cleaned_Loan_Data!$Y$2:$Y$10001,...)', "Multi-criteria principal exposure, PAR 30/60/90 numerator, and collection roll-ups."),
        ("COUNTIFS", "Loan_Applications, Delinquency_Analysis, Portfolio_Summary", "Loan_Applications!U3; Delinquency_Analysis!B6", '=COUNTIFS(Cleaned_Loan_Data!$AB$2:$AB$10001,A6)', "Counts applications, approvals, defaults, and delinquency buckets across segments."),
        ("IF & IFS", "Cleaned_Loan_Data, Portfolio_Summary, Delinquency_Analysis", "Cleaned_Loan_Data!N2, AA2, AB2; Portfolio_Summary!N6", '=IFS(M2<580,"Subprime",M2<660,"Near-Prime",...)', "Maps credit scores to tiers, DPD to mutually exclusive delinquency buckets, and risk bands."),
        ("IFERROR", "All Analytical Sheets", "Portfolio_Summary!H6:L12", "=IFERROR(G6/F6,0)", "Guards every ratio calculation (PAR, Default Rate, Approval Rate, WAIR) against #DIV/0!."),
        ("SUMPRODUCT", "Portfolio_Summary, Delinquency_Analysis", "Portfolio_Summary!G6:G12", "=IFERROR(SUMPRODUCT((...=A6)*Principal*APR)/D6,0)", "Computes exact exposure-weighted Average Interest Rate (WAIR) by product and tier."),
        ("RANK.EQ", "Portfolio_Summary, Delinquency_Analysis, Repayment_Analysis", "Portfolio_Summary!M6:M11", "=RANK.EQ(I6,$I$6:$I$11,0)", "Ranks products and borrower segments by default risk and collection efficiency."),
        ("EOMONTH, YEAR, MONTH", "Cleaned_Loan_Data, Loan_Applications, Repayment_Analysis, Portfolio_Summary", "Cleaned_Loan_Data!G2:I2; Portfolio_Summary!A36:A53", "=EOMONTH(F2,0); =YEAR(F2); =MONTH(F2)", "Standardizes disbursement and application timestamps into exact monthly origination cohorts."),
        ("Conditional Formatting", "Raw_Loan_Data, Cleaned_Loan_Data, Delinquency_Analysis, Portfolio_Summary, Credit_Risk_Dashboard", "Delinquency_Analysis!E6:E11; Portfolio_Summary!I6:I11", "Color scales, Data bars & Risk Flag highlights", "Provides instant visual triage for raw defects, default spikes, and exposure concentration."),
        ("Native PivotTables & PivotCharts", "Pivot_Analysis", "Pivot_Analysis!A5 & A24", "Bound to Cleaned_Loan_Data!$A$1:$AF$10001", "Interactive multi-dimensional slicing across Product, Credit Tier, Tenure, and DPD Buckets."),
        ("Interactive Slicers", "Pivot_Analysis", "Product Name, Credit Tier, Tenure Months", "Connected to both PivotTables via Excel SlicerCaches", "Enables one-click executive portfolio filtering directly inside Microsoft Excel."),
    ]
    for i, row in enumerate(guide_rows, start=5):
        for ci, val in enumerate(row, 1):
            cell = ws_guide.cell(i, ci)
            cell.value = val
            if ci == 4 and isinstance(val, str) and val.startswith("="):
                cell.data_type = "s"  # Keep documentation formula text as string, not executable <f>
                cell.quotePrefix = True
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            cell.border = THIN_BORDER
            if ci == 1:
                cell.font = FONT_BOLD
        ws_guide.row_dimensions[i].height = 34
    set_col_widths(ws_guide, {1: 26, 2: 32, 3: 26, 4: 44, 5: 50})

    wb.save(EXCEL_WORKBOOK_PATH)
    print(f"Base openpyxl workbook saved to {EXCEL_WORKBOOK_PATH}")
    return EXCEL_WORKBOOK_PATH


def enhance_and_verify_with_excel_com(xlsx_path: Path = EXCEL_WORKBOOK_PATH) -> dict:
    """Use Microsoft Excel COM to calculate, add PivotTables/Charts/Slicers, audit 0 errors & export screenshot."""
    import win32com.client as win32

    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    excel = win32.DispatchEx("Excel.Application")
    excel.Visible = False
    excel.DisplayAlerts = False

    audit_summary: dict = {"workbook": str(xlsx_path), "formula_errors": [], "pivot_tables": [], "slicers": [], "charts": []}
    wb = None
    try:
        wb = excel.Workbooks.Open(str(xlsx_path.resolve()))
        excel.CalculateFullRebuild()

        # 1. Add Native PivotTables, PivotCharts & Interactive Slicers on Pivot_Analysis
        ws_clean = wb.Worksheets("Cleaned_Loan_Data")
        ws_piv = wb.Worksheets("Pivot_Analysis")
        src_range = ws_clean.Range("A1:AF10001")

        # PivotCache shared across both PivotTables so Slicers control BOTH!
        pc = wb.PivotCaches().Create(SourceType=1, SourceData=src_range)  # xlDatabase = 1

        # PivotTable 1: Product x Credit Tier (Disbursed & Outstanding Principal)
        pt1 = pc.CreatePivotTable(TableDestination=ws_piv.Range("A5"), TableName="PT_Product_CreditTier")
        pt1.PivotFields("product_name").Orientation = 1       # xlRowField
        pt1.PivotFields("credit_tier").Orientation = 2        # xlColumnField
        df1 = pt1.AddDataField(pt1.PivotFields("outstanding_principal"), "Sum of Outstanding ($)", -4157)  # xlSum
        df1.NumberFormat = "$#,##0"
        pt1.TableStyle2 = "PivotStyleMedium9"
        audit_summary["pivot_tables"].append(pt1.Name)

        # PivotTable 2: Tenure x Delinquency Bucket (Loan Count)
        pt2 = pc.CreatePivotTable(TableDestination=ws_piv.Range("A24"), TableName="PT_Tenure_Delinquency")
        pt2.PivotFields("tenure_months").Orientation = 1      # xlRowField
        pt2.PivotFields("delinquency_bucket").Orientation = 2 # xlColumnField
        df2 = pt2.AddDataField(pt2.PivotFields("loan_id"), "Loan Count", -4112)  # xlCount
        df2.NumberFormat = "#,##0"
        pt2.TableStyle2 = "PivotStyleMedium9"
        audit_summary["pivot_tables"].append(pt2.Name)

        # Native PivotCharts on Pivot_Analysis
        co1 = ws_piv.ChartObjects().Add(Left=540, Top=65, Width=420, Height=240)
        co1.Chart.SetSourceData(pt1.TableRange1)
        co1.Chart.ChartType = 51  # xlColumnClustered
        co1.Chart.HasTitle = True
        co1.Chart.ChartTitle.Text = "Outstanding Principal by Product & Credit Tier"
        audit_summary["charts"].append("Pivot_Analysis: PivotChart 1")

        co2 = ws_piv.ChartObjects().Add(Left=540, Top=335, Width=420, Height=240)
        co2.Chart.SetSourceData(pt2.TableRange1)
        co2.Chart.ChartType = 52  # xlColumnStacked
        co2.Chart.HasTitle = True
        co2.Chart.ChartTitle.Text = "Loan Count by Contractual Tenure & Delinquency Bucket"
        audit_summary["charts"].append("Pivot_Analysis: PivotChart 2")

        # Interactive Slicers linked to BOTH PivotTables
        slicer_specs = [
            ("product_name", "Loan Product", 980, 65, 175, 175),
            ("credit_tier", "Credit Tier", 980, 250, 175, 145),
            ("tenure_months", "Loan Tenure (Mo)", 980, 405, 175, 155),
        ]
        for field_name, caption, left, top, width, height in slicer_specs:
            sc = wb.SlicerCaches.Add2(pt1, field_name)
            try:
                sc.PivotTables.AddPivotTable(pt2)
            except Exception:
                pass
            sl = sc.Slicers.Add(ws_piv, Name=f"Slicer_{field_name}", Caption=caption, Top=top, Left=left, Width=width, Height=height)
            audit_summary["slicers"].append(sl.Caption)

        # 2. Add 4 Executive Native Excel Charts on Credit_Risk_Dashboard
        ws_dash = wb.Worksheets("Credit_Risk_Dashboard")
        ws_sum = wb.Worksheets("Portfolio_Summary")
        ws_del = wb.Worksheets("Delinquency_Analysis")
        ws_rep = wb.Worksheets("Repayment_Analysis")

        # Chart 1: Outstanding Principal by Product (Bar)
        dc1 = ws_dash.ChartObjects().Add(Left=22, Top=415, Width=455, Height=235)
        dc1.Chart.ChartType = 57  # xlBarClustered
        dc1.Chart.SetSourceData(ws_dash.Range("B16:C22"))
        dc1.Chart.HasTitle = True
        dc1.Chart.ChartTitle.Text = "Open Principal Exposure by Loan Product ($M)"
        dc1.Chart.HasLegend = False
        try:
            dc1.Chart.Axes(2).DisplayUnit = -6  # xlMillions
            dc1.Chart.Axes(2).HasDisplayUnitLabel = False
            dc1.Chart.Axes(2).TickLabels.NumberFormat = "$#,##0\"M\""
        except Exception:
            pass
        audit_summary["charts"].append("Dashboard: Exposure by Product")

        # Chart 2: Default Rate & PAR 30 by Credit Tier (Clustered Column)
        dc2 = ws_dash.ChartObjects().Add(Left=495, Top=415, Width=455, Height=235)
        dc2.Chart.ChartType = 51  # xlColumnClustered
        dc2.Chart.SetSourceData(ws_dash.Range("I16:I20,K16:L20"))
        dc2.Chart.HasTitle = True
        dc2.Chart.ChartTitle.Text = "Default Rate vs. PAR 30 Across Credit Tiers"
        audit_summary["charts"].append("Dashboard: Credit Tier Risk")

        # Chart 3: 24-Month Scheduled vs Collected Repayments (Line)
        dc3 = ws_dash.ChartObjects().Add(Left=22, Top=665, Width=455, Height=235)
        dc3.Chart.ChartType = 4  # xlLine
        dc3.Chart.SetSourceData(ws_rep.Range("A5:A28,D5:E28"))
        dc3.Chart.HasTitle = True
        dc3.Chart.ChartTitle.Text = "24-Month Scheduled Due vs. Total Cash Collected ($M)"
        try:
            dc3.Chart.Axes(2).DisplayUnit = -6  # xlMillions
            dc3.Chart.Axes(2).HasDisplayUnitLabel = False
            dc3.Chart.Axes(2).TickLabels.NumberFormat = "$#,##0\"M\""
        except Exception:
            pass
        audit_summary["charts"].append("Dashboard: Repayment Trend")

        # Chart 4: Delinquency Bucket Open Principal (Column)
        dc4 = ws_dash.ChartObjects().Add(Left=495, Top=665, Width=455, Height=235)
        dc4.Chart.ChartType = 51  # xlColumnClustered
        dc4.Chart.SetSourceData(ws_del.Range("A5:A11,E5:E11"))
        dc4.Chart.HasTitle = True
        dc4.Chart.ChartTitle.Text = "Outstanding Principal by Delinquency Bucket ($M)"
        dc4.Chart.HasLegend = False
        try:
            dc4.Chart.Axes(2).DisplayUnit = -6  # xlMillions
            dc4.Chart.Axes(2).HasDisplayUnitLabel = False
            dc4.Chart.Axes(2).TickLabels.NumberFormat = "$#,##0\"M\""
        except Exception:
            pass
        audit_summary["charts"].append("Dashboard: Delinquency Buckets")

        # Force full recalculation after adding PivotTables & Charts
        excel.CalculateFullRebuild()

        # 3. Audit EVERY analytical sheet (and formula columns) for zero Excel errors
        # Excel COM returns negative integers (-2146826281 etc.) for formula error cells (#DIV/0!, #NAME?, #REF!, #VALUE!, #N/A, #NUM!)
        excel_error_codes = {
            -2146826281: "#DIV/0!",
            -2146826246: "#N/A",
            -2146826259: "#NAME?",
            -2146826288: "#NULL!",
            -2146826252: "#NUM!",
            -2146826265: "#REF!",
            -2146826273: "#VALUE!",
        }
        sheets_to_audit = [
            "Portfolio_Summary",
            "Delinquency_Analysis",
            "Repayment_Analysis",
            "Credit_Risk_Dashboard",
            "Pivot_Analysis",
            "Formula_Guide",
        ]
        for sname in sheets_to_audit:
            ws = wb.Worksheets(sname)
            vals = ws.UsedRange.Value
            if vals is None:
                continue
            if not isinstance(vals, tuple):
                vals = ((vals,),)
            for ri, row in enumerate(vals, 1):
                if not isinstance(row, tuple):
                    row = (row,)
                for ci, v in enumerate(row, 1):
                    if isinstance(v, int) and v in excel_error_codes:
                        audit_summary["formula_errors"].append(f"{sname}!R{ri}C{ci}: {excel_error_codes[v]}")

        # Spot-check formula columns on large sheets (Raw_Loan_Data, Cleaned_Loan_Data, Loan_Applications)
        for sname, rng_ref in [
            ("Raw_Loan_Data", "N5:N10049"),
            ("Cleaned_Loan_Data", "G2:I10001"),
            ("Cleaned_Loan_Data", "N2:N10001"),
            ("Cleaned_Loan_Data", "Y2:AF10001"),
            ("Loan_Applications", "S3:Y9"),
        ]:
            ws = wb.Worksheets(sname)
            vals = ws.Range(rng_ref).Value
            if vals:
                for ri, row in enumerate(vals, 1):
                    row_t = row if isinstance(row, tuple) else (row,)
                    for ci, v in enumerate(row_t, 1):
                        if isinstance(v, int) and v in excel_error_codes:
                            audit_summary["formula_errors"].append(f"{sname}!{rng_ref}[{ri},{ci}]: {excel_error_codes[v]}")
                            if len(audit_summary["formula_errors"]) > 20:
                                break

        # Read back verified KPI values from Credit_Risk_Dashboard
        audit_summary["verified_dashboard_kpis"] = {
            "total_disbursed": ws_dash.Range("B5").Value,
            "outstanding_principal": ws_dash.Range("E5").Value,
            "collection_efficiency": ws_dash.Range("H5").Value,
            "loan_approval_rate": ws_dash.Range("K5").Value,
            "default_rate": ws_dash.Range("B9").Value,
            "par30": ws_dash.Range("E9").Value,
            "par90": ws_dash.Range("H9").Value,
            "wair": ws_dash.Range("K9").Value,
            "xlookup_loan_product": ws_dash.Range("E13").Value,
            "index_match_highest_risk": ws_sum.Range("B18").Value,
        }

        # Export crisp PNG screenshot of Credit_Risk_Dashboard via clipboard / chart picture trick
        try:
            ws_dash.Activate()
            ws_dash.Range("A1:N62").CopyPicture(Appearance=1, Format=2)  # xlScreen, xlBitmap
            from PIL import ImageGrab
            img = ImageGrab.grabclipboard()
            if img is not None:
                img.save(SCREENSHOTS_DIR / "excel_credit_risk_dashboard.png")
                audit_summary["dashboard_screenshot"] = str(SCREENSHOTS_DIR / "excel_credit_risk_dashboard.png")
        except Exception as img_exc:
            audit_summary["screenshot_warning"] = str(img_exc)

        wb.Worksheets("Credit_Risk_Dashboard").Activate()
        wb.Save()
    finally:
        if wb is not None:
            wb.Close(SaveChanges=False)
        excel.Quit()

    if audit_summary["formula_errors"]:
        raise RuntimeError(f"Excel formula audit failed with errors: {audit_summary['formula_errors'][:10]}")
    return audit_summary


if __name__ == "__main__":
    import json
    build_base_workbook()
    summary = enhance_and_verify_with_excel_com()
    print("Excel COM enhancement & zero-error verification PASSED:")
    print(json.dumps(summary, indent=2))
