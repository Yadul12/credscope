"""Generate crisp publication-grade ER Diagram and System Architecture PNGs."""

from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

from src.config import DIAGRAMS_DIR


def draw_box(ax, x, y, w, h, title, lines, header_color="#0F2942", body_color="#F8FAFC", edge_color="#1E3A5F"):
    # Body
    body = FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.004,rounding_size=0.014",
        facecolor=body_color, edgecolor=edge_color, linewidth=1.5, zorder=2
    )
    ax.add_patch(body)
    # Header bar
    hdr_h = min(0.052, h * 0.26)
    hdr = FancyBboxPatch(
        (x, y + h - hdr_h), w, hdr_h, boxstyle="round,pad=0.004,rounding_size=0.012",
        facecolor=header_color, edgecolor=edge_color, linewidth=1.3, zorder=3
    )
    ax.add_patch(hdr)
    ax.text(x + w / 2, y + h - hdr_h / 2, title, ha="center", va="center",
            color="white", fontsize=9.2, fontweight="bold", zorder=4)
    # Body text
    if lines:
        text_y = y + h - hdr_h - 0.018
        step = (h - hdr_h - 0.024) / max(len(lines), 1)
        for ln in lines:
            ax.text(x + 0.012, text_y, ln, ha="left", va="top", color="#1E293B",
                    fontsize=7.8, family="monospace", zorder=4)
            text_y -= step


def draw_arrow(ax, x1, y1, x2, y2, label="", color="#334155"):
    ax.annotate(
        "",
        xy=(x2, y2),
        xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color=color, lw=1.6, shrinkA=4, shrinkB=4),
        zorder=1,
    )
    if label:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.012, label, ha="center", va="center", fontsize=7.5,
                color="#0F2942", fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.18", fc="#EEF4FA", ec="none", alpha=0.92), zorder=5)


def generate_er_diagram() -> None:
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(15, 9), dpi=180)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    ax.text(0.5, 0.965, "CredScope — Normalized PostgreSQL Relational Schema (ER Diagram)",
            ha="center", va="center", fontsize=15, fontweight="bold", color="#0F2942")
    ax.text(0.5, 0.935, "7 Normalized Tables · Strict PK/FK & CHECK Constraints · Synthetic Lending Dataset (AS_OF_DATE: 2025-12-31)",
            ha="center", va="center", fontsize=9.5, color="#475569")

    # Left column: dimensions / masters
    draw_box(ax, 0.03, 0.56, 0.25, 0.30, "customers (10,000)", [
        "PK customer_id",
        "   first_name, last_name",
        "   age, gender, region, state",
        "   annual_income, income_category",
        "   employment_category, tenure",
        "   housing_status, existing_debt",
        "   onboarding_date, is_synthetic",
    ], header_color="#1D4ED8")

    draw_box(ax, 0.03, 0.14, 0.25, 0.28, "loan_products (6)", [
        "PK product_id",
        "UK product_code, product_name",
        "   product_category, is_secured",
        "   min_amount, max_amount",
        "   base/min/max_interest_rate",
        "   allowed_tenures, orig_fee_pct",
        "   target_loss_severity",
    ], header_color="#0F766E")

    # Middle column: underwriting & origination
    draw_box(ax, 0.36, 0.58, 0.26, 0.29, "loan_applications (15,000)", [
        "PK application_id",
        "FK customer_id -> customers",
        "FK product_id  -> loan_products",
        "   application_date, decision_date",
        "   requested_amount, tenure",
        "   application_channel, purpose",
        "   application_status, rej_reason",
    ], header_color="#0F2942")

    draw_box(ax, 0.36, 0.14, 0.26, 0.31, "credit_assessments (15,000)", [
        "PK assessment_id",
        "UK/FK application_id (1:1)",
        "FK customer_id -> customers",
        "   credit_score (300-850)",
        "   credit_tier, dti_ratio",
        "   utilization, inquiries, delinq",
        "   internal_risk_grade, pd_score",
    ], header_color="#7C3AED")

    # Right column: funded loans, schedules & repayments
    draw_box(ax, 0.70, 0.62, 0.27, 0.27, "loans (10,000)", [
        "PK loan_id",
        "UK/FK application_id, assessment_id",
        "FK customer_id, product_id",
        "   disbursement_date, maturity_date",
        "   principal_amount, interest_rate",
        "   tenure_months, monthly_pmt",
        "   origination_fee, loan_status",
    ], header_color="#B91C1C")

    draw_box(ax, 0.70, 0.32, 0.27, 0.22, "repayment_schedule (393,096)", [
        "PK schedule_id",
        "FK loan_id -> loans",
        "UK (loan_id, installment_number)",
        "   due_date, opening/closing_bal",
        "   sched_principal, sched_interest",
        "   total_due (exact amortization)",
    ], header_color="#0369A1")

    draw_box(ax, 0.70, 0.05, 0.27, 0.21, "repayments (124,002)", [
        "PK repayment_id",
        "FK loan_id -> loans",
        "FK schedule_id (NULL on Recovery)",
        "   payment_date, amount_paid",
        "   principal, interest, late_fee",
        "   payment_type, channel, days_late",
    ], header_color="#D97706")

    # Relationship arrows
    draw_arrow(ax, 0.28, 0.72, 0.36, 0.72, "1 : N")
    draw_arrow(ax, 0.28, 0.34, 0.36, 0.64, "1 : N")
    draw_arrow(ax, 0.49, 0.58, 0.49, 0.45, "1 : 1")
    draw_arrow(ax, 0.28, 0.60, 0.36, 0.35, "1 : N")
    draw_arrow(ax, 0.62, 0.75, 0.70, 0.75, "1 : 0..1")
    draw_arrow(ax, 0.62, 0.38, 0.70, 0.68, "1 : 0..1")
    draw_arrow(ax, 0.835, 0.62, 0.835, 0.54, "1 : N")
    draw_arrow(ax, 0.835, 0.32, 0.835, 0.26, "1 : 0..N")

    plt.tight_layout()
    fig.savefig(DIAGRAMS_DIR / "er_diagram.png", bbox_inches="tight", dpi=180)
    plt.close(fig)


def generate_architecture_diagram() -> None:
    DIAGRAMS_DIR.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(15, 7.8), dpi=180)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    ax.text(0.5, 0.955, "CredScope — Credit Risk & Loan Portfolio Intelligence Architecture",
            ha="center", va="center", fontsize=15, fontweight="bold", color="#0F2942")
    ax.text(0.5, 0.92, "Single-Source-of-Truth Metric Governance Across PostgreSQL, Python, Excel, Power BI & Streamlit",
            ha="center", va="center", fontsize=9.5, color="#475569")

    # Stage 1: Synthetic Generation & ETL
    draw_box(ax, 0.03, 0.56, 0.21, 0.28, "1. Data Generation & ETL", [
        "src/data_generation/",
        "• 10K Borrowers, 15K Apps",
        "• 10K Loans, 393K Sched",
        "• Controlled Raw Defects",
        "src/etl/clean_data.py",
        "• Dedup, Impute, Audit",
    ], header_color="#0F766E")

    # Stage 2: PostgreSQL Warehouse
    draw_box(ax, 0.29, 0.56, 0.24, 0.28, "2. PostgreSQL 16 Warehouse", [
        "sql/01_schema.sql (7 Tables)",
        "sql/02_indexes.sql (22 Idx)",
        "sql/04_analytical_views.sql",
        "• vw_loan_portfolio_snapshot",
        "• vw_vintage_mob_performance",
        "sql/05_analytical_queries.sql",
        "• 38 Live-Executed Queries",
    ], header_color="#0F2942")

    # Stage 3: Analytics & BI Outputs (right half, 2x2 grid + Executive Report)
    draw_box(ax, 0.59, 0.65, 0.18, 0.20, "Jupyter Notebook", [
        "01_credscope_credit_risk",
        "• Cleaning & Outliers",
        "• Hypothesis Tests",
        "• Vintage & Opt. ML",
    ], header_color="#1D4ED8")

    draw_box(ax, 0.80, 0.65, 0.17, 0.20, "Excel Workbook", [
        "9 Formatted Sheets",
        "• XLOOKUP / SUMIFS",
        "• PivotTables & Slicers",
        "• Zero-Error Audited",
    ], header_color="#15803D")

    draw_box(ax, 0.59, 0.37, 0.18, 0.21, "Power BI Model", [
        "Star Schema (8 CSVs)",
        "• Fact_Loans/Repay",
        "• Dim_Customer/Date",
        "• 30+ DAX Measures",
    ], header_color="#D97706")

    draw_box(ax, 0.80, 0.37, 0.17, 0.21, "Streamlit + Plotly", [
        "8 Analytical Pages",
        "• 6 Global Filters",
        "• Live PG16 + Fallback",
        "• Downloads & Drawer",
    ], header_color="#7C3AED")

    # Bottom Governance & QA layer
    draw_box(ax, 0.03, 0.10, 0.49, 0.28, "Canonical Metric Governance & Executive BI Report", [
        "docs/metric_definitions.md · src/metrics/definitions.py",
        "• Exact PAR 30 / 60 / 90, Basel Stage 3 (90+ DPD) Default, EAD & Recovery",
        "• Gross Contractual Outstanding Principal & Cohort-Matched Collection Eff.",
        "reports/CredScope_Executive_BI_Report.md",
        "• 14 SQL-Backed Executive Findings · Zero Invented Savings · Causal Caveats",
    ], header_color="#334155")

    draw_box(ax, 0.59, 0.10, 0.38, 0.20, "Automated Quality Assurance (pytest)", [
        "• Referential & Amortization Integrity Tests",
        "• 4-Way Parity: SQL == Python == Excel == Power BI",
        "• All 38 SQL Queries + Streamlit AppTest (8 Pages)",
    ], header_color="#B91C1C")

    # Flow Arrows (clean non-overlapping routing)
    draw_arrow(ax, 0.245, 0.70, 0.285, 0.70, "COPY")
    draw_arrow(ax, 0.535, 0.75, 0.585, 0.75, "SQL")
    draw_arrow(ax, 0.535, 0.63, 0.585, 0.49, "Views")
    draw_arrow(ax, 0.775, 0.75, 0.795, 0.75, "")
    draw_arrow(ax, 0.775, 0.48, 0.795, 0.48, "")
    draw_arrow(ax, 0.41, 0.555, 0.41, 0.388, "38 Queries")
    draw_arrow(ax, 0.525, 0.20, 0.585, 0.20, "Reconcile")
    draw_arrow(ax, 0.78, 0.365, 0.78, 0.308, "Validate")

    plt.tight_layout()
    fig.savefig(DIAGRAMS_DIR / "architecture_diagram.png", bbox_inches="tight", dpi=180)
    plt.close(fig)


if __name__ == "__main__":
    generate_er_diagram()
    generate_architecture_diagram()
    print("Diagrams generated in docs/diagrams/.")
