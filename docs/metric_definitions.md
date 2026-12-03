# CredScope — Canonical Metric Definitions & Governance

> **Synthetic Data Notice:** All data in CredScope is **synthetically generated** and all borrower outcomes, delinquencies, defaults, and recoveries are simulated for banking analytics demonstration.

This specification is the **single source of truth** enforced identically across PostgreSQL analytical views (`sql/04_analytical_views.sql`), Python analytics (`src/metrics/definitions.py`), the Jupyter Notebook, the Excel workbook (`excel/CredScope_Credit_Risk_Workbook.xlsx`), Power BI DAX measures (`powerbi/dax/CredScope_Measures.dax`), and the Streamlit application.

---

## Valuation & Calendar Conventions

| Parameter | Value | Definition |
| :--- | :--- | :--- |
| **Portfolio Valuation Date (`AS_OF_DATE`)** | `2025-12-31` | Point-in-time snapshot date for outstanding principal, Days Past Due (DPD), delinquency buckets, PAR 30/60/90, and cumulative collections. |
| **Origination Window** | `2024-01-01` to `2025-06-30` | 18 monthly origination cohorts (`2024-01` through `2025-06`). |
| **Repayment History Horizon** | `2024-01` to `2025-12` | 24 calendar months of portfolio repayment ledger history (6 to 24 Months on Book across cohorts; 12–24 months for all 2024 cohorts). |
| **Currency** | USD (`$`) | All monetary values stored at 2 decimal precision (`NUMERIC(14,2)`). |
| **Amortization Basis** | Standard level-payment monthly compounding | Monthly rate $r = \text{APR} / 1200$; scheduled installment $\text{PMT} = P \cdot \frac{r(1+r)^n}{(1+r)^n - 1}$. Final installment adjusts for rounding so $\sum \text{scheduled\_principal} = \text{principal\_amount}$. |

---

## Core Credit Risk & Portfolio KPIs

### 1. Loan Approval Rate
- **Formula:** $\text{Approved Applications} / \text{Total Submitted Applications}$
- **Numerator:** `COUNT(loan_applications.application_id WHERE application_status = 'Approved')`
- **Denominator:** `COUNT(loan_applications.application_id)` (includes `Approved`, `Rejected`, and `Withdrawn` applications)
- **Date Logic:** Filtered by `loan_applications.application_date`
- **Related Funnel Metric — Disbursement Pull-Through Rate:** `COUNT(loans) / COUNT(Approved Applications)`. Some approved borrowers decline the offer prior to funding, so Disbursed Loans $\le$ Approved Applications.

### 2. Total Loan Disbursement
- **Formula:** $\sum \text{loans.principal\_amount}$
- **Numerator:** Sum of contractual original principal across all disbursed loans (`loans` table).
- **Date Logic:** Filtered by `loans.disbursement_date`.

### 3. Outstanding Principal (Current Gross Exposure)
- **Formula (Loan-Level as of `AS_OF_DATE`):**
  $$\text{Outstanding Principal}_i = \max\left(0,\; \text{principal\_amount}_i - \sum_{\text{payment\_date} \le \text{AS\_OF\_DATE}} \text{repayments.principal\_paid}_i\right)$$
- **Portfolio Total:** Sum of `outstanding_principal` across all open loans (`loan_status IN ('Active', 'Defaulted')`; `Paid Off` loans carry `0.00`).
- **Key Accounting Assumption:** **Gross Contractual Basis (Pre-Write-Off).** Defaulted loans (`DPD >= 90`) remain on the portfolio ledger as Non-Performing Loans (NPLs) until workout/recovery, rather than being written down to zero, so that `PAR 90` and `Outstanding Principal` accurately reflect true unpaid principal exposure. Post-default principal recoveries directly reduce `outstanding_principal`.

### 4. Days Past Due (DPD)
- **Formula (Loan-Level as of `AS_OF_DATE`):**
  - Identify all scheduled installments with `due_date <= AS_OF_DATE` where cumulative regular cash applied to that installment is less than `scheduled_total_due - $0.05`.
  - If no such unpaid/underpaid past-due installment exists (or the loan is `Paid Off`), `DPD = 0`.
  - Otherwise, $\text{DPD} = (\text{AS\_OF\_DATE} - \min(\text{due\_date of oldest unpaid past-due installment}))$ in calendar days.
- **Assumption:** Uses the **oldest unpaid installment** convention (standard retail banking delinquency aging), ensuring partial payments on recent installments do not artificially cure older arrears.

### 5. Default Definition & Default Rates
A disbursed loan is classified as **Defaulted** (`is_default = TRUE`, `loan_status = 'Defaulted'`) when its `DPD >= 90` calendar days as of `AS_OF_DATE` (aligned with Basel III / IFRS 9 Stage 3 90-days-past-due rebuttable presumption).

Because banks track default on both a **loan-count** and **exposure-weighted** basis, CredScope reports three clearly labeled variants:
1. **Loan Default Rate (Count Basis — Primary Default Rate):**
   - **Numerator:** `COUNT(loans WHERE is_default = TRUE)`
   - **Denominator:** `COUNT(all disbursed loans)`
   - **Date Logic:** Evaluated as of `AS_OF_DATE`, sliced by `disbursement_date` or segment.
2. **Disbursed Principal Default Rate (Originated Exposure Basis):**
   - **Numerator:** `SUM(loans.principal_amount WHERE is_default = TRUE)`
   - **Denominator:** `SUM(loans.principal_amount)`
3. **Portfolio NPL Rate (PAR 90 — Current Outstanding Exposure Basis):**
   - See PAR 90 below.

### 6. Portfolio at Risk — PAR 30, PAR 60, PAR 90
Standard cumulative banking / microfinance Portfolio at Risk metrics measuring the **entire remaining outstanding principal** of delinquent loans (not merely the overdue installment amount):

- **PAR 30:**
  - **Numerator:** `SUM(outstanding_principal WHERE dpd >= 30 AND loan_status != 'Paid Off')`
  - **Denominator:** `SUM(outstanding_principal WHERE loan_status != 'Paid Off')` (Total Open Outstanding Principal)
- **PAR 60:**
  - **Numerator:** `SUM(outstanding_principal WHERE dpd >= 60 AND loan_status != 'Paid Off')`
  - **Denominator:** Total Open Outstanding Principal
- **PAR 90 (NPL Ratio):**
  - **Numerator:** `SUM(outstanding_principal WHERE dpd >= 90 AND loan_status != 'Paid Off')`
  - **Denominator:** Total Open Outstanding Principal
- **Invariant:** Because buckets are cumulative, $\text{PAR 30} \ge \text{PAR 60} \ge \text{PAR 90} \ge 0$ ALWAYS holds.
- **Point-in-Time Date Logic:** Evaluated strictly at `AS_OF_DATE` (`2025-12-31`).

### 7. Mutually Exclusive Delinquency Buckets
Every disbursed loan belongs to exactly one bucket as of `AS_OF_DATE`:
- `Paid Off`: `loan_status = 'Paid Off'` (`outstanding_principal = 0`)
- `Current (0 DPD)`: Open loan with `dpd = 0`
- `1-29 DPD`: Open loan with `1 <= dpd <= 29`
- `30-59 DPD`: Open loan with `30 <= dpd <= 59`
- `60-89 DPD`: Open loan with `60 <= dpd <= 89`
- `90+ DPD (Default)`: Open loan with `dpd >= 90` (`loan_status = 'Defaulted'`)

### 8. Total Repayments Collected
- **Formula:** $\sum_{\text{payment\_date} \le \text{AS\_OF\_DATE}} \text{repayments.amount\_paid}$
- Includes `principal_paid + interest_paid + late_fee_paid` across all `Scheduled`, `Late`, `Partial`, `Prepayment`, and `Recovery` transactions.
- **Regular Scheduled Collections** (used for Collection Efficiency) exclude post-default `Recovery` and penalty `late_fee_paid` so fee spikes do not artificially inflate collection efficiency above 100%.

### 9. Repayment Collection Rate (Collection Efficiency)
- **Formula:**
  $$\text{Collection Efficiency} = \frac{\sum (\text{repayments.principal\_paid} + \text{repayments.interest\_paid}) \text{ for regular payments on installments due} \le \text{AS\_OF\_DATE}}{\sum \text{repayment\_schedule.total\_due} \text{ WHERE } \text{due\_date} \le \text{AS\_OF\_DATE}}$$
- **Date Logic:** Matched by installment `due_date <= AS_OF_DATE` (cohort-matched collection efficiency) or monthly cash collected vs. monthly scheduled due for monthly trend views. Both are clearly labeled in SQL and BI views.
- **On-Time Payment Rate:** `COUNT(installments due <= AS_OF_DATE paid in full on or before due_date) / COUNT(all installments due <= AS_OF_DATE)`.

### 10. Recovery Rate (Defaulted Loans)
- **Exposure at Default (EAD):** Unpaid contractual principal remaining on a defaulted loan at the point it entered default (90+ DPD), before post-default recovery cash flows:
  $$\text{EAD}_i = \text{outstanding\_principal}_i + \sum \text{recovery\_amount\_paid}_i$$
- **Recovery Rate Formula:**
  $$\text{Recovery Rate} = \frac{\sum \text{repayments.amount\_paid WHERE payment\_type = 'Recovery'}}{\sum \text{EAD}_i \text{ across defaulted loans}}$$
- **Interpretation:** Measures cents recovered per dollar of principal at default. Secured products (Auto Finance, Home Improvement) exhibit higher simulated recovery rates than unsecured products.

### 11. Average Loan Amount & Average Interest Rate
- **Average Loan Amount:** `AVG(loans.principal_amount)` (simple mean across disbursed loans).
- **Average Interest Rate (Simple):** `AVG(loans.interest_rate)` (annual percentage rate, APR).
- **Weighted Average Interest Rate (WAIR):** `SUM(loans.principal_amount * loans.interest_rate) / SUM(loans.principal_amount)` (exposure-weighted APR, standard for asset-liability management).

### 12. Vintage Default Rate & Months on Book (MOB)
- **Origination Vintage:** `YYYY-MM` of `loans.disbursement_date`.
- **Months on Book (MOB):** Installment number `1..24` corresponding to months elapsed since disbursement.
- **Vintage Cumulative 90+ DPD Rate at MOB $m$:** Percentage of loans (or originated principal) in vintage $v$ that have reached 90+ DPD by MOB $m$, evaluated only for vintages that have seasoned at least $m$ full months as of `AS_OF_DATE` (preventing right-censoring bias!).
