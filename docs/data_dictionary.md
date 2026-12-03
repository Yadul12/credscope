# CredScope — Relational Data Dictionary

> **Synthetic Data Notice:** All 7 tables in CredScope contain **100% synthetic, simulated banking data** (`is_synthetic = TRUE`) generated with `RANDOM_SEED = 20251231` for credit risk and loan portfolio analytics demonstration.

---

## 1. `loan_products` (6 rows)
Master product catalog defining credit terms, risk-based pricing guardrails, collateral status, and target loss severity.

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `product_id` | `VARCHAR(16)` | `PRIMARY KEY` | Unique product identifier (`PROD-01`..`PROD-06`). |
| `product_code` | `VARCHAR(10)` | `NOT NULL UNIQUE` | Short banking code (`PERS`, `AUTO`, `HOME`, `SMBW`, `EDUC`, `DCON`). |
| `product_name` | `VARCHAR(80)` | `NOT NULL UNIQUE` | Display product name (`Personal Unsecured`, `Auto Finance`, etc.). |
| `product_category` | `VARCHAR(50)` | `NOT NULL` | Product grouping (`Consumer Unsecured`, `Consumer Secured`, `Property Linked`, `Small Business`). |
| `is_secured` | `BOOLEAN` | `NOT NULL` | Collateralized or property-linked indicator (`TRUE` for Auto & Home Improvement). |
| `min_amount` / `max_amount` | `NUMERIC(14,2)` | `CHECK (> 0, max >= min)` | Eligible loan principal bounds in USD. |
| `base_interest_rate` | `NUMERIC(5,2)` | `CHECK (0 < r <= 40)` | Reference product APR (%) prior to credit-tier and tenure adjustments. |
| `min_interest_rate` / `max_interest_rate` | `NUMERIC(5,2)` | `CHECK` | Contractual APR pricing corridor (%). |
| `allowed_tenures` | `VARCHAR(40)` | `NOT NULL` | Comma-delimited eligible monthly terms (`12,24,36,48` or `24,36,48,60`). |
| `origination_fee_pct` | `NUMERIC(5,2)` | `CHECK (0..10)` | Upfront origination fee rate (% of principal). |
| `target_loss_severity` | `NUMERIC(5,4)` | `CHECK (0..1]` | Simulated baseline LGD benchmark (lower for secured products). |
| `is_synthetic` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Explicit synthetic dataset lineage flag. |

---

## 2. `customers` (10,000 rows)
Cleaned borrower master table. Raw ingestion feed (`customers_raw.csv`, 10,078 rows) included injected duplicates (78), missing incomes (215), missing employment (140), sentinel outliers (26), and whitespace/casing anomalies (285) cleaned deterministically by `src/etl/clean_data.py`.

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `customer_id` | `VARCHAR(16)` | `PRIMARY KEY` | Unique borrower identifier (`CUST-00001`..`CUST-10000`). |
| `first_name` / `last_name` | `VARCHAR(60)` | `NOT NULL` | Synthetic borrower name. |
| `age` | `INTEGER` | `CHECK (18..100)` | Borrower age in years at onboarding. |
| `gender` | `VARCHAR(40)` | `NOT NULL` | Self-reported demographic category. |
| `region` | `VARCHAR(30)` | `CHECK` | US Census region (`Northeast`, `Midwest`, `South`, `West`). |
| `state` | `CHAR(2)` | `NOT NULL` | Two-letter US state code mapped cleanly to `region`. |
| `annual_income` | `NUMERIC(14,2)` | `CHECK (> 0)` | Annual gross income (USD); missing/corrupt raw values imputed by `(employment_category, region)` median. |
| `income_category` | `VARCHAR(40)` | `NOT NULL` | Derived bracket: `Low (<$35K)`, `Lower-Middle ($35K-$60K)`, `Middle ($60K-$100K)`, `Upper-Middle ($100K-$150K)`, `High ($150K+)`. |
| `employment_category` | `VARCHAR(50)` | `NOT NULL` | Standardized occupation tier (6 categories from `Salaried - Public Sector` to `Unemployed / Transitional`). |
| `employment_tenure_years` | `NUMERIC(4,1)` | `CHECK (>= 0)` | Years in current employment, bounded logically by `age - 20`. |
| `housing_status` | `VARCHAR(20)` | `CHECK` | `Own`, `Mortgage`, or `Rent`. |
| `existing_monthly_debt` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Pre-existing recurring monthly debt obligations (USD). |
| `onboarding_date` | `DATE` | `NOT NULL` | Date customer profile was established (`2022-01-01`–`2023-12-31`). |
| `is_synthetic` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Explicit synthetic dataset lineage flag. |

---

## 3. `loan_applications` (15,000 rows)
Application intake and underwriting funnel table (`2024-01-01` to `2025-06-24`).

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `application_id` | `VARCHAR(16)` | `PRIMARY KEY` | Unique application ID (`APP-000001`..`APP-015000`). |
| `customer_id` | `VARCHAR(16)` | `FK -> customers` | Applying borrower (borrowers may apply 1–3+ times). |
| `product_id` | `VARCHAR(16)` | `FK -> loan_products` | Requested loan product. |
| `application_date` | `DATE` | `NOT NULL` | Date application was submitted. |
| `requested_amount` | `NUMERIC(14,2)` | `CHECK (> 0)` | Requested principal within product min/max bounds. |
| `requested_tenure_months` | `INTEGER` | `CHECK (12,24,36,48,60)` | Requested repayment term in months. |
| `application_channel` | `VARCHAR(40)` | `NOT NULL` | Origination channel (`Mobile App`, `Web Portal`, `Branch`, `Partner / Broker`). |
| `loan_purpose` | `VARCHAR(80)` | `NOT NULL` | Product-specific stated use of funds. |
| `application_status` | `VARCHAR(20)` | `CHECK` | Final decision: `Approved` (10,580), `Rejected` (3,643), or `Withdrawn` (777). |
| `rejection_reason` | `VARCHAR(80)` | `CHECK` (non-null iff Rejected) | Primary underwriting decline cause (`Low Credit Score`, `High Debt-to-Income`, `Adverse Credit History`, etc.). |
| `decision_date` | `DATE` | `CHECK (>= application_date)` | Underwriting decision timestamp. |
| `is_synthetic` | `BOOLEAN` | `NOT NULL DEFAULT TRUE` | Explicit synthetic dataset lineage flag. |

---

## 4. `credit_assessments` (15,000 rows)
Point-in-time credit bureau pull and internal scorecard evaluation linked 1:1 with `loan_applications`.

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `assessment_id` | `VARCHAR(16)` | `PRIMARY KEY` | Unique assessment ID (`ASM-000001`..`ASM-015000`). |
| `application_id` | `VARCHAR(16)` | `UNIQUE FK -> loan_applications` | Associated loan application (1:1). |
| `customer_id` | `VARCHAR(16)` | `FK -> customers` | Evaluated borrower. |
| `assessment_date` | `DATE` | `NOT NULL` | Bureau inquiry date (`application_date` + 0–2 days). |
| `credit_score` | `INTEGER` | `CHECK (300..850)` | Point-in-time FICO-like bureau credit score. |
| `credit_tier` | `VARCHAR(20)` | `CHECK` | `Subprime` (<580), `Near-Prime` (580–659), `Prime` (660–739), `Super-Prime` (740+). |
| `dti_ratio` | `NUMERIC(6,2)` | `CHECK (0..150)` | Post-loan Debt-to-Income ratio (%) = `(existing_monthly_debt + est_pmt) / monthly_income * 100`. |
| `credit_utilization_pct` | `NUMERIC(6,2)` | `CHECK (0..100)` | Revolving bureau utilization (%). |
| `open_credit_lines` | `INTEGER` | `CHECK (>= 0)` | Number of active bureau tradelines. |
| `recent_inquiries_6m` | `INTEGER` | `CHECK (>= 0)` | Hard credit pulls in the prior 6 months. |
| `prior_delinquencies_24m` | `INTEGER` | `CHECK (>= 0)` | Count of historical bureau delinquencies over the prior 24 months. |
| `internal_risk_grade` | `CHAR(1)` | `CHECK ('A'..'F')` | Internal underwriting risk grade derived from `underwriting_pd`. |
| `underwriting_pd` | `NUMERIC(6,4)` | `CHECK (0..1]` | Point-in-time origination scorecard PD estimate. |
| `recommended_decision` | `VARCHAR(20)` | `CHECK` | Scorecard output: `Approve`, `Manual Review`, or `Decline`. |

---

## 5. `loans` (10,000 rows)
Funded loan contracts disbursed between `2024-01-03` and `2025-06-30`.

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `loan_id` | `VARCHAR(16)` | `PRIMARY KEY` | Unique loan account number (`LN-000001`..`LN-010000`). |
| `application_id` | `VARCHAR(16)` | `UNIQUE FK -> loan_applications` | Originating approved application. |
| `customer_id` | `VARCHAR(16)` | `FK -> customers` | Obligor. |
| `product_id` | `VARCHAR(16)` | `FK -> loan_products` | Funded product. |
| `assessment_id` | `VARCHAR(16)` | `UNIQUE FK -> credit_assessments` | Origination underwriting assessment. |
| `disbursement_date` | `DATE` | `NOT NULL` | Funding date (determines origination vintage). |
| `maturity_date` | `DATE` | `CHECK (> disbursement_date)` | Scheduled final payment date (`disbursement_date` + `tenure_months`). |
| `principal_amount` | `NUMERIC(14,2)` | `CHECK (> 0)` | Contractual original principal funded (USD). |
| `interest_rate` | `NUMERIC(5,2)` | `CHECK (0..40]` | Risk-based annual percentage rate (APR %). |
| `tenure_months` | `INTEGER` | `CHECK (12,24,36,48,60)` | Contractual repayment term in months. |
| `monthly_installment` | `NUMERIC(14,2)` | `CHECK (> 0)` | Standard level monthly amortization payment (PMT). |
| `origination_fee` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Fee assessed at funding (`principal_amount * origination_fee_pct`). |
| `loan_status` | `VARCHAR(20)` | `CHECK` | Ledger-reconciled status as of `2025-12-31`: `Active` (7,913), `Defaulted` (1,263), or `Paid Off` (824). |

---

## 6. `repayment_schedule` (393,096 rows)
Contractual monthly amortization schedule for every disbursed loan (`SUM(scheduled_principal) == loans.principal_amount` to the exact cent).

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `schedule_id` | `VARCHAR(16)` | `PRIMARY KEY` | Unique schedule line ID (`SCH-0000001`..`SCH-0393096`). |
| `loan_id` | `VARCHAR(16)` | `FK -> loans` | Parent loan account. |
| `installment_number` | `INTEGER` | `UNIQUE (loan_id, installment_number)` | Sequential Month-on-Book installment index (`1..tenure_months`). |
| `due_date` | `DATE` | `NOT NULL` | Contractual installment due date. |
| `opening_balance` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Scheduled principal balance at start of period. |
| `scheduled_principal` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Contractual principal portion due. |
| `scheduled_interest` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Contractual monthly interest due (`opening_balance * APR / 1200`). |
| `total_due` | `NUMERIC(14,2)` | `CHECK (principal + interest = total_due)` | Contractual total payment due. |
| `closing_balance` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Scheduled principal balance after period (`0.00` on final installment). |

---

## 7. `repayments` (124,002 rows)
Actual cash receipt ledger covering 24 calendar months through `2025-12-31`, including on-time payments, late payments, partial distress payments, voluntary prepayments, and post-default recoveries.

| Column | PostgreSQL Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `repayment_id` | `VARCHAR(16)` | `PRIMARY KEY` | Unique transaction ID (`PAY-0000001`..`PAY-0124002`). |
| `loan_id` | `VARCHAR(16)` | `FK -> loans` | Credited loan account. |
| `schedule_id` | `VARCHAR(16)` | `NULLABLE FK -> repayment_schedule` | Matched schedule installment (`NULL` for post-default `Recovery` settlements). |
| `payment_date` | `DATE` | `NOT NULL` | Actual settlement date (`<= 2025-12-31`). |
| `amount_paid` | `NUMERIC(14,2)` | `CHECK (principal + interest + late_fee = amount_paid)` | Gross cash received (USD). |
| `principal_paid` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Cash applied toward reducing contractual principal. |
| `interest_paid` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Cash applied toward contractual interest. |
| `late_fee_paid` | `NUMERIC(14,2)` | `CHECK (>= 0)` | Penalty late fee (`$25.00` when `days_late > 5` on regular installments). |
| `payment_type` | `VARCHAR(20)` | `CHECK` | `Scheduled`, `Late`, `Partial`, `Prepayment`, or `Recovery`. |
| `payment_channel` | `VARCHAR(40)` | `NOT NULL` | `Auto-Debit ACH`, `Online Portal`, `Mobile App`, `Bank Transfer`, or `Collections Agency`. |
| `days_late` | `INTEGER` | `CHECK (>= 0)` | Calendar days past `due_date` (`0` for on-time/prepayment). |
