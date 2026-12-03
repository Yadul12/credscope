# CredScope — End-to-End Platform Architecture

CredScope enforces a **Single Source of Truth** metric governance model where canonical definitions (`docs/metric_definitions.md`) are identically reconciled across PostgreSQL views, Python analytics, Excel formulas, Power BI DAX measures, and the live Streamlit application.

```mermaid
flowchart LR
    subgraph GEN["1. Synthetic Data & ETL Layer"]
        A["Synthetic Lending Generator<br/>(src/data_generation/generate_data.py)<br/>10K Borrowers · 15K Apps · 10K Loans"]
        B["Raw Ingestion CSVs<br/>(data/raw/)<br/>With Controlled Defects"]
        C["Deterministic ETL Cleaner<br/>(src/etl/clean_data.py)<br/>Dedup · Impute · Standardize"]
        D["Cleaned Relational CSVs<br/>(data/processed/)<br/>+ Data Quality Audit JSON"]
        A --> B --> C --> D
    end

    subgraph DB["2. PostgreSQL 16 Analytical Warehouse"]
        E["3NF Relational Schema<br/>(sql/01_schema.sql + 02_indexes.sql)<br/>7 Tables · Constraints · 22 Indexes"]
        F["7 Canonical Analytical Views<br/>(sql/04_analytical_views.sql)<br/>Snapshot · Funnel · Vintage · PAR"]
        G["38 Production SQL Queries<br/>(sql/05_analytical_queries.sql)<br/>CTEs · Windows · Cohorts"]
        D --> E --> F --> G
    end

    subgraph BI["3. Multi-Channel BI & Decision Surfaces"]
        H["Jupyter Analytical Notebook<br/>(EDA · Stats · Vintage · Optional ML)"]
        I["Formatted 9-Sheet Excel Workbook<br/>(XLOOKUP · SUMIFS · PivotTables · Slicers)"]
        J["Power BI Star Schema & DAX<br/>(8 CSVs · 30+ DAX Measures)"]
        K["8-Page Streamlit + Plotly App<br/>(Live Filters · Watchlist · Downloads)"]
        L["Executive BI Report<br/>(14 SQL-Backed Findings)"]
    end

    subgraph QA["4. Automated Quality Assurance"]
        M["pytest Validation Suite<br/>(SQL vs Python vs Excel vs Power BI<br/>Reconciliation + Streamlit AppTest)"]
    end

    F --> K
    G --> L
    D --> H
    D --> I
    D --> J
    F --> M
    I --> M
    J --> M
    K --> M
```

*Rendered PNG version available at [`diagrams/architecture_diagram.png`](diagrams/architecture_diagram.png).*
