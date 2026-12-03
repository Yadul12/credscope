# CredScope — Power BI Dimensional Star-Schema Architecture

> **Synthetic Data Notice:** All tables exported to `powerbi/data/` contain 100% synthetic, simulated banking records evaluated as of `AS_OF_DATE = 2025-12-31`.

## 1. Star-Schema Design Overview

CredScope follows Kimball star-schema modeling principles, separating descriptive dimensions from transactional and snapshot fact tables so Power BI Desktop can slice every credit risk KPI seamlessly across product, borrower demographics, credit profile, and calendar time.

```mermaid
erDiagram
    Dim_Date ||--o{ Fact_Loans : "disbursement_date_key (Active)"
    Dim_Date ||--o{ Fact_Repayments : "payment_date_key (Inactive / USERELATIONSHIP)"
    Dim_Date ||--o{ Fact_Applications : "application_date_key (Inactive / USERELATIONSHIP)"
    Dim_Date ||--o{ Fact_Repayment_Schedule : "due_date_key (Inactive / USERELATIONSHIP)"

    Dim_Customer ||--o{ Fact_Loans : "customer_id (1:*)"
    Dim_Customer ||--o{ Fact_Repayments : "customer_id (1:*)"
    Dim_Customer ||--o{ Fact_Applications : "customer_id (1:*)"

    Dim_Loan_Product ||--o{ Fact_Loans : "product_id (1:*)"
    Dim_Loan_Product ||--o{ Fact_Repayments : "product_id (1:*)"
    Dim_Loan_Product ||--o{ Fact_Applications : "product_id (1:*)"

    Dim_Credit_Profile ||--o{ Fact_Loans : "assessment_id (1:1 / 1:*)"
    Dim_Credit_Profile ||--o{ Fact_Applications : "assessment_id (1:1)"
    Fact_Loans ||--o{ Fact_Repayments : "loan_id (1:*)"
    Fact_Loans ||--o{ Fact_Repayment_Schedule : "loan_id (1:*)"
```

---

## 2. Table Inventory & Grain Specification

| Table | Role | Row Count | Primary / Natural Key | Grain & Purpose |
| :--- | :--- | ---: | :--- | :--- |
| `Dim_Date` | Dimension | 2,922 | `date_key` (`YYYYMMDD`) | Complete daily calendar (2023–2030) marked as Power BI Date Table on `full_date`. |
| `Dim_Customer` | Dimension | 10,000 | `customer_id` | Borrower demographics, income bracket, employment category, region, state, housing, age band. |
| `Dim_Loan_Product` | Dimension | 6 | `product_id` | Product catalog, secured/unsecured flag, base APR, collateral class. |
| `Dim_Credit_Profile` | Dimension | 15,000 | `assessment_id` | Point-in-time underwriting credit score, credit tier (with sort order), DTI band, risk grade, bureau utilization. |
| `Fact_Loans` | Fact (Snapshot) | 10,000 | `loan_id` | Disbursed loan ledger & reconciled point-in-time snapshot as of `2025-12-31` (principal, outstanding balance, DPD, delinquency bucket, PAR flags, EAD, recoveries). |
| `Fact_Repayments` | Fact (Transaction) | 124,002 | `repayment_id` | Every cash receipt (Scheduled, Late, Partial, Prepayment, Recovery) with payment channel & days late. |
| `Fact_Applications` | Fact (Transaction) | 15,000 | `application_id` | Application funnel records supporting Loan Approval Rate, rejection diagnostics, and disbursement pull-through. |
| `Fact_Repayment_Schedule` | Fact (Schedule) | 393,096 | `schedule_id` | Monthly contractual amortization schedule supporting monthly scheduled-due trend visuals. |

---

## 3. Relationship Configuration Rules (Important!)

1. **Single-Direction Filtering (`1 -> *`)** from all Dimension tables to Fact tables — avoid bi-directional filters except where explicitly documented, preventing ambiguous filter propagation across `Fact_Loans`, `Fact_Applications`, and `Fact_Repayments`.
2. **Role-Playing Date Relationships:**
   - **Active Relationship:** `Dim_Date[date_key]` $\rightarrow$ `Fact_Loans[disbursement_date_key]`
   - **Inactive Relationships (invoked via `USERELATIONSHIP` in DAX):**
     - `Dim_Date[date_key]` $\rightarrow$ `Fact_Repayments[payment_date_key]`
     - `Dim_Date[date_key]` $\rightarrow$ `Fact_Applications[application_date_key]`
     - `Dim_Date[date_key]` $\rightarrow$ `Fact_Repayment_Schedule[due_date_key]`
3. **Custom Sort Columns (Sort By Column in Model View):**
   - Sort `Dim_Credit_Profile[credit_tier]` by `credit_tier_sort` (`Subprime` -> `Super-Prime`)
   - Sort `Fact_Loans[delinquency_bucket]` by `delinquency_bucket_sort` (`Paid Off` -> `90+ DPD (Default)`)
   - Sort `Dim_Date[year_month]` by `year_month_sort`
   - Sort `Dim_Date[month_name]` by `month_number`
4. **Canonical Metric Parity:** Every DAX measure in `powerbi/dax/CredScope_Measures.dax` matches `docs/metric_definitions.md`, PostgreSQL `vw_loan_portfolio_snapshot`, Python `src/metrics/definitions.py`, and Excel `Portfolio_Summary` to two decimal places.
