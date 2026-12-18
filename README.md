# CredScope — Credit Risk & Loan Portfolio Intelligence Platform

[![Live Static Workbench (GitHub Pages)](https://img.shields.io/badge/Static_Workbench-GitHub_Pages-10B981?style=flat-square&logo=github)](https://yadul12.github.io/credscope/)
[![Live App on Vercel](https://img.shields.io/badge/Live_Demo-Vercel_Production-000000?style=flat-square&logo=vercel)](https://credscope-inky.vercel.app)
[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-1D4ED8?style=flat-square)](https://www.python.org/)
[![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-0F2942?style=flat-square)](https://www.postgresql.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.68%2B-FF4B4B?style=flat-square)](https://streamlit.io/)
[![Excel Audited](https://img.shields.io/badge/Excel-9_Sheets_%C2%B7_0_Errors-15803D?style=flat-square)](excel/CredScope_Credit_Risk_Workbook.xlsx)
[![Power BI DAX](https://img.shields.io/badge/Power_BI-Star_Schema_%2B_DAX-D97706?style=flat-square)](powerbi/dax/CredScope_Measures.dax)

> **Permanent Static Workbench (GitHub Pages):** https://yadul12.github.io/credscope/ *(Pre-computed static HTML/Chart.js/JSON snapshot built via `build_static_site.py` & GitHub Actions — zero backend required)*  
> **Live Production Platform:** https://credscope-inky.vercel.app *(8-page interactive Streamlit + Plotly analytics application deployed on Vercel Fluid Compute via FastAPI ASGI)*

> **Synthetic Data Disclosure:** All 10,000 borrowers, 15,000 loan applications, 10,000 disbursed loans, 393,096 amortization schedule rows, 124,002 repayment/recovery transactions, and credit risk outcomes in CredScope are **100% synthetically generated and simulated** (`RANDOM_SEED = 20251231`) for banking analytics demonstration purposes.

**CredScope** is a production-grade, end-to-end credit risk and loan portfolio analytics platform demonstrating how a modern retail and SMB lending institution monitors application funnels, capital disbursements, repayment collections, delinquency aging, Portfolio at Risk (PAR 30/60/90), origination vintages, and customer risk concentration across **PostgreSQL, Python/Jupyter, Advanced Excel, Power BI, and Streamlit**.

---

## Executive Portfolio Snapshot (`AS_OF_DATE = 2025-12-31`)

Every number below is enforced identically across PostgreSQL views, Python analytics, the formatted Excel workbook, Power BI DAX measures, and the Streamlit application (verified via automated `pytest` 4-way reconciliation):

| Portfolio KPI | Audited Value | Canonical Definition |
| :--- | ---: | :--- |
| **Applications / Approval Rate** | `15,000` / **`70.53%`** | `10,580` Approved (`94.52%` pull-through to `10,000` funded loans) |
| **Total Loan Disbursement** | **`$238,577,700.00`** | Sum of original contractual principal across 10,000 loans (`2024-01` to `2025-06`) |
| **Outstanding Principal** | **`$142,079,343.37`** | Gross contractual unpaid principal on open facilities (pre-write-off) |
| **Total Repayments Collected** | **`$121,909,806.79`** | `$96.50M` principal + `$25.07M` interest + `$339.5K` late fees (24-month ledger) |
| **Collection Efficiency** | **`90.22%`** | Cohort-matched regular collections / contractual scheduled due (`$116.77M`) |
| **Default Rate (Loan Count)** | **`12.63%`** | `1,263` loans at `>= 90 DPD` (Basel III / IFRS 9 Stage 3 standard) |
| **PAR 30 / PAR 60 / PAR 90** | **`19.08%` / `14.82%` / `12.48%`** | `$27.11M` / `$21.06M` / `$17.73M` cumulative open principal at risk |
| **Post-Default Recovery Rate** | **`30.65%`** | `$7.84M` collections recoveries / `$25.57M` Exposure at Default (EAD) |
| **Weighted Average APR (WAIR)** | **`12.63%`** | Principal-weighted contractual APR (average loan ticket: `$23,858`) |

---

## Platform Architecture

![CredScope Architecture](docs/diagrams/architecture_diagram.png)

---

## Relational Database Schema (ER Diagram)

![CredScope ER Diagram](docs/diagrams/er_diagram.png)

Full table and column specifications are documented in [`docs/data_dictionary.md`](docs/data_dictionary.md) and [`docs/er_diagram.md`](docs/er_diagram.md).

---

## Key Visuals & Dashboards

### Formatted 9-Sheet Excel Credit Risk Dashboard (Recalculated & Zero-Error Audited)
![Excel Credit Risk Dashboard](docs/screenshots/excel_credit_risk_dashboard.png)

### Interactive 8-Page Streamlit & Plotly Platform
| Executive Portfolio Overview | Delinquency & Default Analysis | Vintage MOB Analysis |
| :---: | :---: | :---: |
| ![Streamlit Executive Overview](docs/screenshots/streamlit_executive_overview.png) | ![Streamlit Delinquency & Default](docs/screenshots/streamlit_delinquency_default.png) | ![Streamlit Vintage Analysis](docs/screenshots/streamlit_vintage_analysis.png) |

---

## Core Platform Components

1. **Synthetic Data Generation & ETL Cleaning (`src/data_generation/`, `src/etl/`)**
   - Generates 7 relational tables with exact amortization math and controlled raw quality defects (`data/raw/`): 468 duplicates, 26 invalid sentinel outliers, 16 corrupt credit scores, and >900 missing/inconsistent categorical entries.
   - Deterministic ETL cleaner (`src/etl/clean_data.py`) cleans raw feeds into `data/processed/` and emits `reports/data_quality_audit.json`.

2. **PostgreSQL 16 Warehouse & 38 Analytical Queries (`sql/`, `src/db/`)**
   - Normalized 3NF schema (`sql/01_schema.sql`), 22 performance indexes (`sql/02_indexes.sql`), `COPY` loader (`sql/03_load_data.sql` & `src/db/load_postgres.py`), and 7 canonical views (`sql/04_analytical_views.sql`).
   - **38 live-executed SQL queries** (`sql/05_analytical_queries.sql`) utilizing CTEs, window functions, `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `LAG`, `LEAD`, `NTILE`, `FILTER (WHERE ...)`, `CASE WHEN`, running totals, and subqueries. Executed results documented in [`reports/sql_query_catalog.md`](reports/sql_query_catalog.md).

3. **Python Analytical Notebook (`notebooks/01_credscope_credit_risk_analytics.ipynb`)**
   - Fully executed narrative notebook covering raw vs. clean validation, missing values, duplicates, IQR/Z-score outliers, credit score & ticket distributions, repayment trends, delinquency & Simpson's Paradox in loan tenure, vintage MOB heatmaps, Spearman correlation & Chi-square / Mann-Whitney U hypothesis tests, risk segmentation, and an optional secondary out-of-time ML benchmark (strict chronological split before preprocessing).

4. **Advanced 9-Sheet Excel Workbook (`excel/CredScope_Credit_Risk_Workbook.xlsx`)**
   - Sheets: `Raw_Loan_Data`, `Cleaned_Loan_Data`, `Loan_Applications`, `Repayment_Analysis`, `Delinquency_Analysis`, `Portfolio_Summary`, `Pivot_Analysis`, `Credit_Risk_Dashboard`, and `Formula_Guide`.
   - Active formulas verified via Microsoft Excel COM with **0 formula errors**: `XLOOKUP`, `INDEX-MATCH`, `SUMIFS`, `COUNTIFS`, `IF`, `IFS`, `IFERROR`, `SUMPRODUCT`, `RANK.EQ`, `EOMONTH`, `YEAR`, `MONTH`, conditional formatting, 2 native PivotTables, 2 PivotCharts, 3 interactive Slicers, and 4 dashboard charts.

5. **Power BI Star Schema & DAX Library (`powerbi/`)**
   - 8 star-schema CSV tables (`Fact_Loans`, `Fact_Repayments`, `Fact_Applications`, `Fact_Repayment_Schedule`, `Dim_Customer`, `Dim_Date`, `Dim_Loan_Product`, `Dim_Credit_Profile`) in `powerbi/data/`.
   - 30+ documented DAX measures in [`powerbi/dax/CredScope_Measures.dax`](powerbi/dax/CredScope_Measures.dax) plus architecture & setup guides (`powerbi/docs/`).

6. **8-Page Streamlit + Plotly Application (`streamlit_app.py`, `app_pages/`)**
   - Pages: Executive Portfolio Overview, Loan Application Analysis, Loan Disbursement Analysis, Repayment Performance, Delinquency & Default Analysis, Customer Risk Segmentation, Vintage Analysis, and Business Insights.
   - 6 interactive sidebar filters, Metric Definitions drawer, live PostgreSQL 16 integration with automatic local snapshot fallback, and CSV/Markdown/Excel downloads.

7. **Executive Business Intelligence Report (`reports/CredScope_Executive_BI_Report.md`)**
   - **14 SQL-backed findings** with observed trends, audited figures, financial interpretations, business implications, concrete actions, monitoring KPIs, and rigorous correlation-vs-causation caveats (with zero invented savings projections).

---

## Repository Structure

```text
credscope/
├── app.py                              # FastAPI + Streamlit 1.68 ASGI entrypoint for Vercel production
├── streamlit_app.py                    # 8-page Streamlit application entrypoint
├── app_pages/                          # 8 modular multipage Streamlit views
├── .streamlit/config.toml              # Dual light/dark executive banking theme
├── pyproject.toml                      # Lean runtime dependencies & Vercel entrypoint config
├── vercel.json                         # Vercel Fluid Compute & function bundle config
├── data/app_cache/                     # Compressed 2.95 MB verified Parquet snapshots for sub-second cloud loads
├── sql/                                # PostgreSQL DDL, indexes, COPY loader, 7 views, 38 queries
├── src/
│   ├── config.py                       # Central domain constants & calendar cutoffs
│   ├── data_generation/                # Synthetic banking data & raw defect generator
│   ├── etl/                            # Deterministic cleaning & data quality audit
│   ├── metrics/                        # Canonical Python metric engine (single source of truth)
│   ├── db/                             # PostgreSQL manager, bulk COPY loader & SQL runner
│   ├── notebooks/                      # Programmatic notebook builder
│   ├── excel/                          # 9-sheet Excel builder + Excel COM auditor & Pivot/Slicers
│   ├── powerbi/                        # Kimball star-schema CSV exporter
│   ├── app_utils/                      # Cached PostgreSQL/CSV loader & Plotly styling
│   └── utils/                          # ER & Architecture diagram renderer
├── notebooks/
│   └── 01_credscope_credit_risk_analytics.ipynb
├── excel/
│   └── CredScope_Credit_Risk_Workbook.xlsx
├── powerbi/
│   ├── data/                           # 8 Power BI-ready star-schema CSV exports
│   ├── dax/CredScope_Measures.dax      # Complete production DAX measure library
│   └── docs/                           # Dimensional model & Power BI Desktop setup guide
├── reports/
│   ├── CredScope_Executive_BI_Report.md
│   ├── sql_query_catalog.md
│   ├── sql_query_results.json
│   └── data_quality_audit.json
├── docs/                               # Data dictionary, metric definitions, diagrams, screenshots
├── tests/                              # Automated pytest QA suite (integrity, 4-way parity, SQL, Excel, AppTest)
├── docker-compose.yml                  # One-command PostgreSQL 16 deployment
├── pytest.ini
└── requirements.txt
```

---

## Quickstart

See the full guide in [`docs/installation_and_setup.md`](docs/installation_and_setup.md).

```powershell
# 1. Create virtual environment & install dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Generate & clean synthetic datasets
python -m src.data_generation.generate_data
python -m src.etl.clean_data

# 3. Start PostgreSQL (Docker or local) & load schema + views + 38 SQL queries
docker compose up -d
python -m src.db.load_postgres
python -m src.db.run_sql_queries

# 4. Run automated quality assurance tests
pytest -v

# 5. Launch the 8-page Streamlit application
streamlit run streamlit_app.py
```
