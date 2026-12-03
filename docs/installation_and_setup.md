# CredScope — Installation, Database & Execution Guide

This guide walks through reproducing the entire **CredScope – Credit Risk & Loan Portfolio Intelligence** platform from scratch on Windows, macOS, or Linux.

---

## 1. Prerequisites

- **Python 3.11+** (verified on Python 3.14)
- **PostgreSQL 16** (either Docker via `docker-compose.yml`, an installed PostgreSQL server, or local portable PostgreSQL binaries in `.pgbin/`)
- *(Optional for Excel COM PivotTable/Slicer regeneration)* Microsoft Excel on Windows (`pywin32`)
- *(Optional for opening Power BI datasets)* Microsoft Power BI Desktop

---

## 2. Python Virtual Environment Setup

```powershell
# Clone or enter the repository
cd credscope

# Create and activate an isolated virtual environment
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Install all pinned project dependencies
pip install -r requirements.txt
```

---

## 3. Generate & Clean Synthetic Data

```powershell
# Step 1: Generate 7 raw synthetic tables with documented raw quality defects
python -m src.data_generation.generate_data

# Step 2: Run deterministic ETL cleaning, deduplication, imputation & audit
python -m src.etl.clean_data
```

Outputs:
- `data/raw/*.csv` + `data/raw/generation_metadata.json`
- `data/processed/*.csv` + `reports/data_quality_audit.json`

---

## 4. PostgreSQL Database Setup & 38 Analytical Queries

### Option A: Docker Compose (Recommended for any OS)
```powershell
docker compose up -d
```

### Option B: Existing Local PostgreSQL or Portable Local Instance
Set connection environment variables (defaults shown):
```powershell
$env:CREDSCOPE_PG_HOST = "127.0.0.1"
$env:CREDSCOPE_PG_PORT = "55432"
$env:CREDSCOPE_PG_DB   = "credscope"
$env:CREDSCOPE_PG_USER = "postgres"
$env:CREDSCOPE_PG_PASSWORD = "credscope_dev"
```

### Load Schema, Data, Indexes, Views & Execute All 38 Queries
```powershell
# Bulk-load schema, 7 cleaned CSVs via COPY, 22 indexes, and 7 analytical views
python -m src.db.load_postgres

# Execute all 38 SQL queries live and generate reports/sql_query_results.json + sql_query_catalog.md
python -m src.db.run_sql_queries
```

*(Alternatively, load via `psql`: `psql -h 127.0.0.1 -p 55432 -U postgres -d credscope -f sql/01_schema.sql -f sql/03_load_data.sql -f sql/02_indexes.sql -f sql/04_analytical_views.sql`)*

---

## 5. Run the Analytical Notebook, Excel Workbook & Power BI Exports

```powershell
# Build and execute the full Jupyter analytical notebook
python -m src.notebooks.build_notebook
jupyter nbconvert --to notebook --execute --inplace notebooks/01_credscope_credit_risk_analytics.ipynb

# Export Power BI star-schema CSVs (powerbi/data/)
python -m src.powerbi.export_powerbi

# Build formatted 9-sheet Excel workbook + PivotTables, PivotCharts, Slicers & zero-error audit
python -m src.excel.build_excel_workbook
```

---

## 6. Launch the 8-Page Streamlit Platform

```powershell
streamlit run streamlit_app.py
```

The application automatically connects to PostgreSQL 16 when reachable (displayed in the sidebar) and falls back seamlessly to the verified local processed snapshot using identical metric definitions if PostgreSQL is offline.

---

## 7. Run the Automated QA Test Suite

```powershell
pytest -v
```
