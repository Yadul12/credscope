# CredScope — Power BI Desktop Implementation & Setup Guide

Follow these steps to assemble the interactive **CredScope** Power BI report from the pre-exported star-schema tables (`powerbi/data/`) and production DAX library (`powerbi/dax/CredScope_Measures.dax`).

---

## Step 1: Import Star-Schema Tables

1. Open **Power BI Desktop** $\rightarrow$ **Home** $\rightarrow$ **Get Data** $\rightarrow$ **Text/CSV** (or **Folder** pointed at `powerbi/data/`).
2. Import all 8 CSV files:
   - `Dim_Date.csv`
   - `Dim_Customer.csv`
   - `Dim_Loan_Product.csv`
   - `Dim_Credit_Profile.csv`
   - `Fact_Loans.csv`
   - `Fact_Repayments.csv`
   - `Fact_Applications.csv`
   - `Fact_Repayment_Schedule.csv`
3. In **Power Query Editor**, verify column data types:
   - Monetary amounts (`principal_amount`, `outstanding_principal`, `amount_paid`, `ead_amount`, etc.) $\rightarrow$ **Fixed Decimal Number (Currency)**
   - Dates (`full_date`, `disbursement_date`, `payment_date`, `application_date`, `due_date`) $\rightarrow$ **Date**
   - Integer keys & flags (`date_key`, `dpd`, `is_default`, `is_par30`, `is_par60`, `is_par90`) $\rightarrow$ **Whole Number**
4. Click **Close & Apply**.

---

## Step 2: Configure Relationships & Date Table

1. Right-click `Dim_Date` $\rightarrow$ **Mark as date table** $\rightarrow$ select `full_date`.
2. In **Model View**, configure the exact relationships documented in [`powerbi_data_model.md`](powerbi_data_model.md):
   - `Dim_Date[date_key]` (1) $\rightarrow$ `Fact_Loans[disbursement_date_key]` (\*, Active)
   - `Dim_Date[date_key]` (1) $\rightarrow$ `Fact_Repayments[payment_date_key]` (\*, Inactive)
   - `Dim_Date[date_key]` (1) $\rightarrow$ `Fact_Applications[application_date_key]` (\*, Inactive)
   - `Dim_Customer[customer_id]` (1) $\rightarrow$ `Fact_Loans[customer_id]`, `Fact_Applications[customer_id]` (\*, Active)
   - `Dim_Loan_Product[product_id]` (1) $\rightarrow$ `Fact_Loans[product_id]`, `Fact_Applications[product_id]` (\*, Active)
   - `Dim_Credit_Profile[assessment_id]` (1) $\rightarrow$ `Fact_Loans[assessment_id]`, `Fact_Applications[assessment_id]` (\*, Active)
   - `Fact_Loans[loan_id]` (1) $\rightarrow$ `Fact_Repayments[loan_id]` (\*, Active)
3. Set **Sort By Column** for `credit_tier` (`credit_tier_sort`), `delinquency_bucket` (`delinquency_bucket_sort`), and `year_month` (`year_month_sort`).

---

## Step 3: Load DAX Measures

1. Create a dedicated measure table: **Home** $\rightarrow$ **Enter Data** $\rightarrow$ name it `_Measures` (delete the empty dummy column after adding your first measure).
2. Copy the DAX formulas from [`../dax/CredScope_Measures.dax`](../dax/CredScope_Measures.dax) into `_Measures`, grouping them into display folders:
   - `01. Volume & Exposure` (`Total Loan Disbursement`, `Outstanding Principal`, `Average Loan Amount`, `Average Interest Rate`, `Weighted Average Interest Rate (WAIR)`)
   - `02. Application Funnel` (`Loan Approval Rate`, `Disbursement Pull-Through Rate`, `Total Applications`)
   - `03. Repayments & Collections` (`Total Repayments`, `Collection Efficiency`, `On-Time Installment Rate`, `Total Interest Income Collected`)
   - `04. Credit Risk & PAR` (`Default Rate`, `PAR 30`, `PAR 60`, `PAR 90`, `Recovery Rate`, `Delinquency Distribution (% of Open Principal)`)

---

## Step 4: Recommended 5-Page Power BI Report Blueprint

| Page | Core Visuals | Global Slicers |
| :--- | :--- | :--- |
| **1. Executive Portfolio Overview** | 6 KPI Cards (Disbursed, Outstanding, Collection Efficiency, Approval Rate, Default Rate, PAR 30), Monthly Disbursement Combo Chart, Product Exposure vs. Default Rate Scatter, Delinquency Bucket Stacked Bar | Product, Credit Tier, Income Category, Employment, Tenure, Date |
| **2. Application & Underwriting Funnel** | Funnel Chart (Submitted $\rightarrow$ Approved $\rightarrow$ Disbursed), Approval Rate by Credit Tier & Channel, Stacked Bar of Top Rejection Reasons | Product, Credit Tier, Channel |
| **3. Repayment & Collection Health** | 24-Month Scheduled Due vs. Total Repayments Area/Line Chart, Payment Type Donut, Product Collection Efficiency Matrix | Product, Payment Type, Date |
| **4. Delinquency & PAR Monitor** | PAR 30/60/90 Trend Cards, Credit Tier × DTI Band Default Rate Heatmap Matrix, Tenure vs. PAR 30 Line Chart, Secured vs. Unsecured Recovery Rate Bar | Product, Credit Tier, Tenure |
| **5. Customer Segmentation & Watchlist** | Employment × Credit Tier Risk Matrix, Regional Exposure vs. Default Share Map, Top 60–89 DPD Pre-Default Account Table | Region, Employment, Income |

---

## Step 5: Baseline Verification Checkpoints

After importing into Power BI Desktop (with no filters applied), verify your top-level KPI cards match these exact audited figures (as of `2025-12-31`):
- **Total Loan Disbursement:** `$238,577,700`
- **Outstanding Principal:** `$142,079,343`
- **Total Repayments:** `$121,909,807`
- **Collection Efficiency:** `90.22%`
- **Loan Approval Rate:** `70.53%`
- **Default Rate (Count):** `12.63%`
- **PAR 30 / PAR 60 / PAR 90:** `19.08%` / `14.82%` / `12.48%`
- **Recovery Rate:** `30.65%`
- **Average Loan Amount:** `$23,858`
- **Weighted Average Interest Rate (WAIR):** `12.63%`
