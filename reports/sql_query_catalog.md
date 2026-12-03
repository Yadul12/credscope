# CredScope — Executed PostgreSQL Analytical Query Catalog (38 Queries)

> **Notice:** SYNTHETIC DATASET — All borrowers, applications, loans, repayment histories, and default outcomes are synthetically generated for analytical demonstration.

All **38 queries** in [`sql/05_analytical_queries.sql`](../sql/05_analytical_queries.sql) were executed live against PostgreSQL 16 with zero errors.

## Q01: Monthly Loan Approval Rate & Disbursement Pull-Through Trend
- **Business Question:** How have loan application volumes, approval rates, and disbursement conversion rates evolved month-over-month across the 18-month origination window?
- **SQL Approach:** Aggregates loan_applications joined with loans by application month using a CTE, conditional aggregation, and LAG() to measure MoM approval rate shifts.
- **Expected Interpretation:** Approval rates rise modestly during Q3-Q4 2024 (credit loosening period) before tightening in H1 2025, while offer pull-through stays near ~94-95%.
- **Execution:** `18` rows in `32.0 ms`

| application_month   |   total_applications |   approved_apps |   rejected_apps |   withdrawn_apps |   disbursed_loans |   approval_rate_pct |   mom_approval_delta_pp |   pull_through_pct |
|:--------------------|---------------------:|----------------:|----------------:|-----------------:|------------------:|--------------------:|------------------------:|-------------------:|
| 2024-01             |                  692 |             477 |             172 |               43 |               448 |               68.93 |                  nan    |              93.92 |
| 2024-02             |                  633 |             449 |             151 |               33 |               421 |               70.93 |                    2    |              93.76 |
| 2024-03             |                  771 |             546 |             195 |               30 |               523 |               70.82 |                   -0.11 |              95.79 |
| 2024-04             |                  757 |             533 |             182 |               42 |               500 |               70.41 |                   -0.41 |              93.81 |
| 2024-05             |                  829 |             560 |             222 |               47 |               531 |               67.55 |                   -2.86 |              94.82 |
| 2024-06             |                  783 |             553 |             191 |               39 |               517 |               70.63 |                    3.08 |              93.49 |
| 2024-07             |                  845 |             609 |             192 |               44 |               576 |               72.07 |                    1.44 |              94.58 |
| 2024-08             |                  967 |             687 |             230 |               50 |               650 |               71.04 |                   -1.03 |              94.61 |

*Showing first 8 of 18 rows.*

## Q02: Approval Rate & Underwriting Turnaround by Loan Product and Channel
- **Business Question:** Which product and acquisition channel combinations achieve the highest approval rates and fastest decision turnaround?
- **SQL Approach:** Joins applications with products and credit assessments, computing conditional approval rates, average requested ticket, turnaround days, and within-product RANK().
- **Expected Interpretation:** Secured products (Auto Finance, Home Improvement) exhibit higher approval rates than unsecured personal/SMB lines; digital channels dominate volume.
- **Execution:** `24` rows in `11.8 ms`

| product_name       | application_channel   |   applications |   approved |   approval_rate_pct |   avg_requested_amt |   avg_turnaround_days |   channel_rank_in_product |
|:-------------------|:----------------------|---------------:|-----------:|--------------------:|--------------------:|----------------------:|--------------------------:|
| Auto Finance       | Partner / Broker      |            340 |        269 |               79.12 |             29045.3 |                  2.46 |                         1 |
| Auto Finance       | Web Portal            |            780 |        598 |               76.67 |             28863.1 |                  2.48 |                         2 |
| Auto Finance       | Mobile App            |            972 |        737 |               75.82 |             27926.4 |                  2.51 |                         3 |
| Auto Finance       | Branch                |            416 |        313 |               75.24 |             27356.2 |                  2.55 |                         4 |
| Debt Consolidation | Branch                |            461 |        338 |               73.32 |             20552.7 |                  2.48 |                         1 |
| Debt Consolidation | Web Portal            |            933 |        676 |               72.45 |             20737.8 |                  2.49 |                         2 |
| Debt Consolidation | Partner / Broker      |            437 |        313 |               71.62 |             20825.2 |                  2.49 |                         3 |
| Debt Consolidation | Mobile App            |           1144 |        817 |               71.42 |             20242.3 |                  2.47 |                         4 |

*Showing first 8 of 24 rows.*

## Q03: Primary Rejection Drivers by Credit Tier
- **Business Question:** What are the leading underwriting rejection reasons within each credit tier, and what share of rejections does each represent?
- **SQL Approach:** Filters rejected applications and uses window SUM() OVER (PARTITION BY credit_tier) plus DENSE_RANK() to rank decline causes inside every score band.
- **Expected Interpretation:** Subprime rejections are dominated by Low Credit Score, whereas Near-Prime and Prime rejections are driven primarily by High Debt-to-Income and policy limits.
- **Execution:** `9` rows in `5.9 ms`

| credit_tier   | rejection_reason       |   rejected_count |   share_within_tier_pct |   avg_credit_score |   avg_dti_pct |   reason_rank |
|:--------------|:-----------------------|-----------------:|------------------------:|-------------------:|--------------:|--------------:|
| Near-Prime    | High Debt-to-Income    |              969 |                   84.33 |                613 |         65.2  |             1 |
| Near-Prime    | Adverse Credit History |              140 |                   12.18 |                598 |         38.55 |             2 |
| Near-Prime    | Unstable Employment    |               32 |                    2.79 |                602 |         38.89 |             3 |
| Near-Prime    | Insufficient Income    |                5 |                    0.44 |                608 |         41.77 |             4 |
| Near-Prime    | Policy Limit Exceeded  |                3 |                    0.26 |                586 |         45.42 |             5 |
| Prime         | High Debt-to-Income    |              225 |                  100    |                687 |         80.14 |             1 |
| Subprime      | Low Credit Score       |             2246 |                   99.91 |                521 |         54.17 |             1 |
| Subprime      | High Debt-to-Income    |                2 |                    0.09 |                557 |         67.09 |             2 |

*Showing first 8 of 9 rows.*

## Q04: Underwriting Scorecard Calibration — Risk Grade vs. Realized Default Rate
- **Business Question:** How accurately does the internal underwriting risk grade (A–F) rank-order approval rates and post-disbursement default risk?
- **SQL Approach:** Combines application outcomes with realized loan performance from vw_loan_portfolio_snapshot to compare underwriting PD predictions against observed default rates.
- **Expected Interpretation:** Approval rates should decline monotonically from Grade A to Grade F while realized default rates climb steeply, validating monotonic scorecard separation.
- **Execution:** `6` rows in `395.5 ms`

| internal_risk_grade   |   total_applications |   approval_rate_pct |   disbursed_loans |   avg_predicted_pd_pct |   realized_default_rate_pct |   avg_contract_apr |
|:----------------------|---------------------:|--------------------:|------------------:|-----------------------:|----------------------------:|-------------------:|
| A                     |                 4322 |               94.75 |              3886 |                   1.11 |                        3.73 |              10.65 |
| B                     |                 2238 |               94.19 |              2008 |                   3.84 |                        7.42 |              12.45 |
| C                     |                 1841 |               94.57 |              1649 |                   7.7  |                       14.56 |              13.76 |
| D                     |                 1571 |               88.35 |              1295 |                  13.84 |                       16.93 |              14.66 |
| E                     |                 1159 |               62.12 |               673 |                  22.62 |                       17.77 |              15.65 |
| F                     |                 3869 |               13.65 |               489 |                  48.16 |                        5.07 |              17.21 |

## Q05: First-Time vs. Repeat Applicant Approval & Default Comparison
- **Business Question:** Do repeat applicants exhibit different approval rates and default behaviour compared to first-time loan applications?
- **SQL Approach:** Uses ROW_NUMBER() partitioned by customer_id ordered by application_date to sequence each borrower's applications and join to disbursed loan outcomes.
- **Expected Interpretation:** Quantifies whether repeat borrowing signals relationship strength or credit-hungry distress across the application sequence.
- **Execution:** `3` rows in `382.0 ms`

| application_order_group   |   total_applications |   approval_rate_pct |   disbursed_loans |   avg_credit_score |   default_rate_pct |
|:--------------------------|---------------------:|--------------------:|------------------:|-------------------:|-------------------:|
| 1st Application           |                10000 |               70.38 |              6648 |              689.8 |               9.03 |
| 2nd Application           |                 3957 |               70.81 |              2652 |              689   |               7.88 |
| 3rd+ Application          |                 1043 |               70.95 |               700 |              691.4 |               4.6  |

## Q06: Monthly Loan Disbursement Trends with Running Cumulative Principal & MoM Growth
- **Business Question:** How has monthly capital deployment scaled over the 18-month origination horizon, and what is the cumulative disbursed balance?
- **SQL Approach:** Uses vw_monthly_disbursements with LAG() for month-over-month disbursement growth and a cumulative window SUM() for running capital deployed.
- **Expected Interpretation:** Shows steady portfolio scaling with seasonal peaks in Q3-Q4 2024 and cumulative disbursements reaching ~$238.6M by June 2025.
- **Execution:** `18` rows in `121.1 ms`

| origination_month   |   loans_disbursed |   total_disbursed |   cumulative_disbursed |   mom_disbursed_growth_pct |   avg_loan_amount |   weighted_avg_interest_rate |   avg_credit_score |
|:--------------------|------------------:|------------------:|-----------------------:|---------------------------:|------------------:|-----------------------------:|-------------------:|
| 2024-01             |               372 |       8.6435e+06  |            8.6435e+06  |                     nan    |           23235.2 |                        12.53 |              690.6 |
| 2024-02             |               409 |       9.4431e+06  |            1.80866e+07 |                       9.25 |           23088.3 |                        12.45 |              690.8 |
| 2024-03             |               523 |       1.24197e+07 |            3.05063e+07 |                      31.52 |           23747   |                        12.77 |              689.5 |
| 2024-04             |               505 |       1.23138e+07 |            4.28201e+07 |                      -0.85 |           24383.8 |                        12.46 |              691.3 |
| 2024-05             |               521 |       1.21977e+07 |            5.50178e+07 |                      -0.94 |           23412.1 |                        12.59 |              691.9 |
| 2024-06             |               524 |       1.29488e+07 |            6.79666e+07 |                       6.16 |           24711.5 |                        12.69 |              691.3 |
| 2024-07             |               566 |       1.36079e+07 |            8.15745e+07 |                       5.09 |           24042.2 |                        12.43 |              688.2 |
| 2024-08             |               617 |       1.45851e+07 |            9.61596e+07 |                       7.18 |           23638.7 |                        12.75 |              685.5 |

*Showing first 8 of 18 rows.*

## Q07: Portfolio Exposure Concentration by Loan Product
- **Business Question:** Which loan products account for the largest shares of total disbursed capital and current outstanding principal exposure?
- **SQL Approach:** Aggregates product volumes from vw_product_risk_performance and computes portfolio-level percentage shares and exposure rank via window functions.
- **Expected Interpretation:** SMB Working Capital leads disbursed volume due to large ticket sizes, while Auto Finance and SMB Working Capital lead remaining outstanding principal.
- **Execution:** `6` rows in `378.8 ms`

| product_name        | product_category   | is_secured   |   total_loans |   total_disbursed |   share_of_disbursed_pct |   outstanding_principal |   share_of_outstanding_pct |   avg_loan_amount |   weighted_avg_interest_rate |   exposure_rank |
|:--------------------|:-------------------|:-------------|--------------:|------------------:|-------------------------:|------------------------:|---------------------------:|------------------:|-----------------------------:|----------------:|
| Auto Finance        | Consumer Secured   | True         |          1831 |       5.09179e+07 |                    21.34 |             3.14116e+07 |                      22.11 |           27808.8 |                         9.3  |               1 |
| SMB Working Capital | Small Business     | False        |          1229 |       5.54683e+07 |                    23.25 |             2.98673e+07 |                      21.02 |           45132.9 |                        15.62 |               2 |
| Debt Consolidation  | Consumer Unsecured | False        |          2016 |       4.20325e+07 |                    17.62 |             2.72892e+07 |                      19.21 |           20849.5 |                        13.54 |               3 |
| Home Improvement    | Property Linked    | True         |          1803 |       4.1048e+07  |                    17.21 |             2.58473e+07 |                      18.19 |           22766.5 |                        10.98 |               4 |
| Personal Unsecured  | Consumer Unsecured | False        |          2034 |       3.03013e+07 |                    12.7  |             1.53887e+07 |                      10.83 |           14897.4 |                        14.93 |               5 |
| Education Loan      | Consumer Unsecured | False        |          1087 |       1.88097e+07 |                     7.88 |             1.22753e+07 |                       8.64 |           17304.2 |                        10.65 |               6 |

## Q08: Outstanding Principal & Yield Profile by Region and Housing Status
- **Business Question:** How is remaining credit exposure distributed across geographic regions and borrower housing status?
- **SQL Approach:** Computes regional/housing exposure, share of open principal, WAIR, and default rate using multi-column grouping and window share calculations.
- **Expected Interpretation:** Renters typically carry higher default rates and APRs than homeowners/mortgage holders across every region, with the South holding the largest regional book.
- **Execution:** `12` rows in `383.2 ms`

| region    | housing_status   |   total_loans |   outstanding_principal |   portfolio_exposure_share_pct |   wair_pct |   default_rate_pct |
|:----------|:-----------------|--------------:|------------------------:|-------------------------------:|-----------:|-------------------:|
| Midwest   | Mortgage         |           993 |             1.3937e+07  |                           9.81 |      12.47 |              14.8  |
| Midwest   | Own              |           498 |             7.91303e+06 |                           5.57 |      12.37 |               8.63 |
| Midwest   | Rent             |           612 |             7.56083e+06 |                           5.32 |      13.36 |              19.44 |
| Northeast | Mortgage         |          1031 |             1.47227e+07 |                          10.36 |      12.43 |              12.22 |
| Northeast | Own              |           554 |             8.74477e+06 |                           6.15 |      12.35 |               8.48 |
| Northeast | Rent             |           631 |             8.2841e+06  |                           5.83 |      13.1  |              12.36 |
| South     | Mortgage         |          1558 |             2.21094e+07 |                          15.56 |      12.34 |              12.39 |
| South     | Own              |           817 |             1.29359e+07 |                           9.1  |      12.18 |               8.81 |

*Showing first 8 of 12 rows.*

## Q09: Top 20 Highest-Exposure Borrowers (Single-Name Concentration Risk)
- **Business Question:** Who are the top 20 borrowers by consolidated outstanding principal, and what portion of total open portfolio capital do they represent?
- **SQL Approach:** Uses vw_customer_risk_profile with a scalar subquery for total portfolio outstanding principal, DENSE_RANK(), and a running cumulative concentration total.
- **Expected Interpretation:** Evaluates single-name concentration risk; granular retail/SMB books should keep top-20 borrower exposure well under 2% of total open principal.
- **Execution:** `20` rows in `1122.9 ms`

|   exposure_rank | customer_id   | region    | employment_category   |   total_loans |   total_outstanding_principal |   pct_of_open_portfolio |   cumulative_pct_of_portfolio |   avg_credit_score |   max_dpd | has_any_default   |
|----------------:|:--------------|:----------|:----------------------|--------------:|------------------------------:|------------------------:|------------------------------:|-------------------:|----------:|:------------------|
|               1 | CUST-06175    | West      | Salaried - Corporate  |             3 |                        161522 |                  0.1137 |                        0.1137 |                759 |         0 | False             |
|               2 | CUST-03994    | Northeast | Small Business Owner  |             3 |                        161253 |                  0.1135 |                        0.2272 |                730 |       146 | True              |
|               3 | CUST-07967    | South     | Small Business Owner  |             4 |                        158000 |                  0.1112 |                        0.3384 |                713 |       260 | True              |
|               4 | CUST-08591    | Midwest   | Small Business Owner  |             4 |                        133096 |                  0.0937 |                        0.4321 |                648 |        49 | False             |
|               5 | CUST-08894    | Northeast | Small Business Owner  |             5 |                        129989 |                  0.0915 |                        0.5236 |                683 |       341 | True              |
|               6 | CUST-08125    | Northeast | Small Business Owner  |             2 |                        129338 |                  0.091  |                        0.6146 |                738 |        84 | False             |
|               7 | CUST-07773    | Midwest   | Salaried - Corporate  |             4 |                        124986 |                  0.088  |                        0.7026 |                660 |        88 | False             |
|               8 | CUST-08944    | Midwest   | Small Business Owner  |             3 |                        113814 |                  0.0801 |                        0.7827 |                743 |         0 | False             |

*Showing first 8 of 20 rows.*

## Q10: Loan Size Quartile Risk Analysis Within Each Product
- **Business Question:** Within each loan product, do larger loan tickets default at higher or lower rates than smaller tickets?
- **SQL Approach:** Applies NTILE(4) partitioned by product_name ordered by principal_amount to segment every product into four equal-count ticket-size quartiles.
- **Expected Interpretation:** Tests whether larger tickets carry adverse selection or reflect higher-income/stronger-credit borrowers depending on the product line.
- **Execution:** `24` rows in `375.5 ms`

| product_name       |   size_quartile |   loans |   min_ticket |   max_ticket |   avg_credit_score |   outstanding_principal |   default_rate_pct |
|:-------------------|----------------:|--------:|-------------:|-------------:|-------------------:|------------------------:|-------------------:|
| Auto Finance       |               1 |     458 |         8000 |        19100 |              677.9 |             4.32878e+06 |               8.52 |
| Auto Finance       |               2 |     458 |        19100 |        26200 |              680.9 |             6.23139e+06 |              10.92 |
| Auto Finance       |               3 |     458 |        26200 |        35100 |              692   |             8.64338e+06 |               9.39 |
| Auto Finance       |               4 |     457 |        35100 |        60000 |              703.7 |             1.2208e+07  |               5.69 |
| Debt Consolidation |               1 |     504 |         5000 |        13900 |              673.8 |             3.55144e+06 |              15.67 |
| Debt Consolidation |               2 |     504 |        13900 |        19400 |              681.4 |             5.50304e+06 |              16.27 |
| Debt Consolidation |               3 |     504 |        19400 |        26500 |              689.1 |             7.45252e+06 |              15.87 |
| Debt Consolidation |               4 |     504 |        26500 |        45000 |              706.5 |             1.07822e+07 |              11.71 |

*Showing first 8 of 24 rows.*

## Q11: Executive Portfolio Repayment & Collection Efficiency Scorecard
- **Business Question:** How much principal, interest, fees, and recoveries have been collected to date, and what is the overall repayment collection efficiency?
- **SQL Approach:** Aggregates portfolio-wide scheduled obligations, effective regular collections, total repayments, on-time rate, and overdue installment rate from vw_loan_portfolio_snapshot.
- **Expected Interpretation:** Provides the single audited portfolio collection baseline (~90.2% collection efficiency, ~75.7% on-time installment rate, ~$121.9M total cash collected).
- **Execution:** `1` rows in `417.3 ms`

|   total_disbursed_loans |   total_disbursed_principal |   total_outstanding_principal |   total_repayments_collected |   total_principal_collected |   total_interest_collected |   total_late_fees_collected |   total_recoveries_collected |   total_scheduled_due_to_date |   effective_regular_collected |   collection_efficiency_pct |   on_time_installment_rate_pct |   overdue_installment_rate_pct |
|------------------------:|----------------------------:|------------------------------:|-----------------------------:|----------------------------:|---------------------------:|----------------------------:|-----------------------------:|------------------------------:|------------------------------:|----------------------------:|-------------------------------:|-------------------------------:|
|                   10000 |                 2.38578e+08 |                   1.42079e+08 |                   1.2191e+08 |                 9.64984e+07 |                 2.5072e+07 |                      339450 |                  7.83673e+06 |                    1.1677e+08 |                   1.05351e+08 |                       90.22 |                          75.66 |                          11.88 |

## Q12: 24-Month Repayment Collection Trend, Running Cash Collected & MoM Velocity
- **Business Question:** How have monthly scheduled collections, actual cash receipts, and next-month collection trajectories evolved over the 24-month observation window?
- **SQL Approach:** Queries vw_repayment_collection_monthly using running cumulative SUM(), LAG() for MoM cash growth, and LEAD() to inspect forward collection efficiency shifts.
- **Expected Interpretation:** Cash collections scale rapidly through mid-2025 as originations ramp; collection ratio dips modestly as Q3-Q4 2024 cohorts enter peak delinquency seasoning.
- **Execution:** `23` rows in `94.9 ms`

| calendar_month   |   installments_due |   total_scheduled_due |   total_cash_collected |   regular_installment_collected |   prepayments_collected |   recoveries_collected |   cash_collection_ratio_pct |   running_total_collected |   mom_cash_growth_pct |   next_month_collection_ratio_pct |
|:-----------------|-------------------:|----------------------:|-----------------------:|--------------------------------:|------------------------:|-----------------------:|----------------------------:|--------------------------:|----------------------:|----------------------------------:|
| 2024-02          |                372 |      297763           |       269670           |                269270           |                     0   |                    0   |                       90.43 |          269670           |                nan    |                             95.93 |
| 2024-03          |                781 |      627073           |       603461           |                601561           |                     0   |                    0   |                       95.93 |          873130           |                123.78 |                             97.77 |
| 2024-04          |               1304 |           1.07324e+06 |            1.052e+06   |                     1.04927e+06 |                     0   |                    0   |                       97.77 |               1.92513e+06 |                 74.33 |                             96.08 |
| 2024-05          |               1809 |           1.51886e+06 |            1.48626e+06 |                     1.45925e+06 |                 22942.1 |                    0   |                       96.08 |               3.41139e+06 |                 41.28 |                             96.4  |
| 2024-06          |               2330 |           1.97376e+06 |            1.97364e+06 |                     1.90261e+06 |                 65702.6 |                    0   |                       96.4  |               5.38503e+06 |                 32.79 |                             97.92 |
| 2024-07          |               2854 |           2.44243e+06 |            2.44702e+06 |                     2.39151e+06 |                 48532.4 |                    0   |                       97.92 |               7.83205e+06 |                 23.98 |                             96.27 |
| 2024-08          |               3420 |           2.92385e+06 |            3.00436e+06 |                     2.81469e+06 |                156280   |                25288.6 |                       96.27 |               1.08364e+07 |                 22.78 |                             94.08 |
| 2024-09          |               4037 |           3.4309e+06  |            3.47341e+06 |                     3.22778e+06 |                193042   |                43166.5 |                       94.08 |               1.43098e+07 |                 15.61 |                             94.27 |

*Showing first 8 of 23 rows.*

## Q13: Repayment Collection Efficiency & On-Time Payment Rate by Loan Product
- **Business Question:** Which loan products demonstrate the strongest and weakest installment collection discipline?
- **SQL Approach:** Computes cohort-matched collection efficiency, on-time payment percentage, overdue installment percentage, and average days late per product.
- **Expected Interpretation:** Secured Auto Finance and Home Improvement achieve the highest collection efficiency (~93%+), while SMB Working Capital and Personal Unsecured lag.
- **Execution:** `6` rows in `385.8 ms`

| product_name        |   total_loans |   total_installments_due |   scheduled_due_usd |   regular_collected_usd |   collection_efficiency_pct |   on_time_rate_pct |   overdue_installment_pct |   mean_days_late |
|:--------------------|--------------:|-------------------------:|--------------------:|------------------------:|----------------------------:|-------------------:|--------------------------:|-----------------:|
| Auto Finance        |          1831 |                    25927 |         2.11436e+07 |             1.98499e+07 |                       93.88 |              78.7  |                      8.96 |             4.72 |
| Home Improvement    |          1803 |                    25409 |         1.74657e+07 |             1.63521e+07 |                       93.62 |              78.39 |                      9.16 |             5.82 |
| Education Loan      |          1087 |                    15461 |         7.92865e+06 |             7.28225e+06 |                       91.85 |              75.7  |                     11.56 |             4.5  |
| Personal Unsecured  |          2034 |                    27396 |         1.86962e+07 |             1.70851e+07 |                       91.38 |              75.58 |                     11.68 |             4.26 |
| Debt Consolidation  |          2016 |                    28600 |         1.8902e+07  |             1.68366e+07 |                       89.07 |              73.5  |                     13.99 |             6.13 |
| SMB Working Capital |          1229 |                    16557 |         3.26341e+07 |             2.79452e+07 |                       85.63 |              70.51 |                     17.62 |             6.95 |

## Q14: Payment Transaction Breakdown by Payment Type & Payment Channel
- **Business Question:** How do repayment cash flows split across Scheduled, Late, Partial, Prepayment, and Recovery transactions and across digital vs. collections channels?
- **SQL Approach:** Groups raw cleaned repayments by payment_type and payment_channel with window percentage-of-total calculations.
- **Expected Interpretation:** Auto-Debit ACH accounts for the largest share of on-time scheduled collections, whereas manual channels show higher late/partial frequency.
- **Execution:** `14` rows in `33.4 ms`

| payment_type   | payment_channel    |   txn_count |   total_amount_paid |   share_of_total_cash_pct |   principal_paid |    interest_paid |   late_fee_paid |   avg_days_late |
|:---------------|:-------------------|------------:|--------------------:|--------------------------:|-----------------:|-----------------:|----------------:|----------------:|
| Scheduled      | Auto-Debit ACH     |       50438 |         4.26393e+07 |                     34.98 |      3.26714e+07 |      9.96792e+06 |               0 |            0    |
| Scheduled      | Online Portal      |       24692 |         2.0764e+07  |                     17.03 |      1.57041e+07 |      5.05986e+06 |               0 |            0    |
| Scheduled      | Mobile App         |       20135 |         1.65619e+07 |                     13.59 |      1.25352e+07 |      4.02672e+06 |               0 |            0    |
| Prepayment     | Bank Transfer      |         528 |         1.10203e+07 |                      9.04 |      1.09181e+07 | 102129           |               0 |            0    |
| Scheduled      | Bank Transfer      |        9634 |         8.36366e+06 |                      6.86 |      6.28871e+06 |      2.07495e+06 |               0 |            0    |
| Recovery       | Collections Agency |         575 |         7.83673e+06 |                      6.43 |      7.83673e+06 |      0           |               0 |          204.77 |
| Late           | Auto-Debit ACH     |        7550 |         6.40825e+06 |                      5.26 |      4.67504e+06 |      1.58551e+06 |          147700 |           12.39 |
| Late           | Online Portal      |        4317 |         3.64427e+06 |                      2.99 |      2.62168e+06 | 938124           |           84475 |           12.43 |

*Showing first 8 of 14 rows.*

## Q15: Monthly Payment Delay Severity & Late-Fee Trend
- **Business Question:** Is borrower payment tardiness (share of late/partial payments and average days late) worsening over time?
- **SQL Approach:** Aggregates installment repayments by payment month, separating on-time vs. late/partial transactions and computing a 3-month rolling average of late payment share.
- **Expected Interpretation:** Tracks early-warning payment friction across the 24-month timeline to detect deterioration prior to 90+ DPD default migration.
- **Execution:** `23` rows in `43.3 ms`

| payment_month   |   installment_payments |   late_or_partial_count |   late_or_partial_pct |   rolling_3m_late_pct |   avg_days_late |   late_fees_usd |
|:----------------|-----------------------:|------------------------:|----------------------:|----------------------:|----------------:|----------------:|
| 2024-02         |                    336 |                      26 |                  7.74 |                  7.74 |            0.71 |             400 |
| 2024-03         |                    759 |                      95 |                 12.52 |                 10.13 |            1.64 |            1900 |
| 2024-04         |                   1263 |                     151 |                 11.96 |                 10.74 |            1.41 |            2725 |
| 2024-05         |                   1759 |                     230 |                 13.08 |                 12.52 |            1.53 |            4075 |
| 2024-06         |                   2255 |                     287 |                 12.73 |                 12.59 |            1.53 |            5325 |
| 2024-07         |                   2788 |                     348 |                 12.48 |                 12.76 |            1.62 |            6975 |
| 2024-08         |                   3284 |                     428 |                 13.03 |                 12.75 |            1.58 |            8100 |
| 2024-09         |                   3815 |                     478 |                 12.53 |                 12.68 |            1.57 |            9425 |

*Showing first 8 of 23 rows.*

## Q16: Voluntary Prepayment Profile by Credit Tier & Product
- **Business Question:** Which borrower segments voluntarily prepay loans ahead of maturity, potentially compressing portfolio interest yield (prepayment risk)?
- **SQL Approach:** Uses an EXISTS subquery on repayments (payment_type = 'Prepayment') joined to vw_loan_portfolio_snapshot to measure prepayment incidence by credit tier.
- **Expected Interpretation:** Super-Prime and Prime borrowers exhibit substantially higher voluntary prepayment rates, creating adverse retention dynamics for interest yield.
- **Execution:** `4` rows in `128.2 ms`

| credit_tier   |   total_loans |   prepaid_loans |   prepayment_rate_pct |   avg_apr |   avg_loan_size |
|:--------------|--------------:|----------------:|----------------------:|----------:|----------------:|
| Super-Prime   |          2299 |             248 |                 10.79 |     10.15 |         27566   |
| Prime         |          4306 |             242 |                  5.62 |     11.99 |         24403.5 |
| Near-Prime    |          2991 |              35 |                  1.17 |     14.96 |         21089.5 |
| Subprime      |           404 |               3 |                  0.74 |     18.08 |         17433.7 |

## Q17: Portfolio Delinquency Bucket Distribution (DPD Roll-Up as of 2025-12-31)
- **Business Question:** How are all 10,000 disbursed loans and open principal balances distributed across Paid Off, Current, 1–29, 30–59, 60–89, and 90+ DPD buckets?
- **SQL Approach:** Aggregates mutually exclusive delinquency buckets from vw_loan_portfolio_snapshot with ordered CASE sorting and open-balance share via window function.
- **Expected Interpretation:** Provides the complete credit-quality waterfall for risk committee reporting and allowance/provisioning estimation.
- **Execution:** `6` rows in `364.2 ms`

| delinquency_bucket   |   loan_count |   share_of_loans_pct |   original_disbursed_principal |   outstanding_principal |   share_of_open_principal_pct |   avg_dpd |   avg_credit_score |
|:---------------------|-------------:|---------------------:|-------------------------------:|------------------------:|------------------------------:|----------:|-------------------:|
| Paid Off             |          824 |                 8.24 |                    2.02999e+07 |             0           |                          0    |       0   |                724 |
| Current (0 DPD)      |         6955 |                69.55 |                    1.6687e+08  |             1.09017e+08 |                         76.73 |       0   |                700 |
| 1-29 DPD             |          387 |                 3.87 |                    8.6826e+06  |             5.95057e+06 |                          4.19 |      15.3 |                643 |
| 30-59 DPD            |          359 |                 3.59 |                    8.6193e+06  |             6.05318e+06 |                          4.26 |      44   |                648 |
| 60-89 DPD            |          212 |                 2.12 |                    4.4793e+06  |             3.33021e+06 |                          2.34 |      74.2 |                642 |
| 90+ DPD (Default)    |         1263 |                12.63 |                    2.96271e+07 |             1.77284e+07 |                         12.48 |     287.6 |                646 |

## Q18: Portfolio at Risk (PAR 30, PAR 60, PAR 90) & Default Rate by Loan Product
- **Business Question:** Which loan products carry the highest Portfolio at Risk (PAR 30/60/90) ratios and defaulted dollar exposure?
- **SQL Approach:** Pulls cumulative PAR 30/60/90 metrics from vw_product_risk_performance and ranks products by PAR 30 exposure ratio.
- **Expected Interpretation:** SMB Working Capital and Debt Consolidation/Personal Unsecured show the highest PAR 30 and PAR 90 burdens, while Auto Finance and Home Improvement remain most resilient.
- **Execution:** `6` rows in `401.6 ms`

| product_name        | is_secured   |   total_loans |   outstanding_principal |   defaulted_loans |   default_rate_pct |   par30_pct |   par60_pct |   par90_pct |   par30_risk_rank |
|:--------------------|:-------------|--------------:|------------------------:|------------------:|-------------------:|------------:|------------:|------------:|------------------:|
| SMB Working Capital | False        |          1229 |             2.98673e+07 |               236 |              19.2  |       31.76 |       24.13 |       21.59 |                 1 |
| Personal Unsecured  | False        |          2034 |             1.53887e+07 |               262 |              12.88 |       23.31 |       19.44 |       15.89 |                 2 |
| Debt Consolidation  | False        |          2016 |             2.72892e+07 |               300 |              14.88 |       22.6  |       18.06 |       14.87 |                 3 |
| Education Loan      | False        |          1087 |             1.22753e+07 |               135 |              12.42 |       16.06 |       12.71 |       10.52 |                 4 |
| Auto Finance        | True         |          1831 |             3.14116e+07 |               158 |               8.63 |       10.48 |        7.39 |        5.98 |                 5 |
| Home Improvement    | True         |          1803 |             2.58473e+07 |               172 |               9.54 |       10.1  |        7.94 |        6.22 |                 6 |

## Q19: Default Rate & PAR 30/60/90 Across Credit Tiers and 50-Point Score Bands
- **Business Question:** How steeply do default rates and PAR 30/60/90 escalate across granular credit score intervals?
- **SQL Approach:** Bins credit_score into 50-point bands via CASE WHEN alongside credit_tier, calculating count default rate and open-balance PAR ratios.
- **Expected Interpretation:** Confirms sharp nonlinear risk inflection below score 650, with Subprime (<580) experiencing ~10x higher default incidence than Super-Prime (740+).
- **Execution:** `8` rows in `392.9 ms`

| score_band                    |   total_loans |   outstanding_principal |   defaulted_loans |   default_rate_pct |   par30_pct |   par90_pct |   avg_apr |
|:------------------------------|--------------:|------------------------:|------------------:|-------------------:|------------:|------------:|----------:|
| 1. <550 (Deep Subprime)       |           117 |             1.26119e+06 |                47 |              40.17 |       61.25 |       38.1  |     18.27 |
| 2. 550-579 (Subprime)         |           287 |             3.30488e+06 |               111 |              38.68 |       54.54 |       37.07 |     18.01 |
| 3. 580-619 (Lower Near-Prime) |          1056 |             1.36208e+07 |               259 |              24.53 |       33.01 |       24.02 |     14.86 |
| 4. 620-659 (Upper Near-Prime) |          1935 |             2.72229e+07 |               412 |              21.29 |       32.89 |       19.63 |     15.01 |
| 5. 660-699 (Lower Prime)      |          2332 |             3.33409e+07 |               205 |               8.79 |       14.51 |        9.78 |     11.96 |
| 6. 700-739 (Upper Prime)      |          1974 |             2.93776e+07 |               145 |               7.35 |       12.32 |        8.16 |     12.03 |
| 7. 740-779 (Super-Prime)      |          1291 |             1.89552e+07 |                50 |               3.87 |        7.9  |        5.39 |     10.23 |
| 8. 780+ (Exceptional)         |          1008 |             1.49959e+07 |                34 |               3.37 |        7.56 |        4.85 |     10.05 |

## Q20: Loan Tenure vs. Delinquency & Default Rate (Portfolio & Product-Controlled)
- **Business Question:** Does longer loan tenure correlate with elevated delinquency and default rates, both across the whole portfolio and within individual loan products?
- **SQL Approach:** Calculates tenure-level default rate, PAR 30, and PAR 90 across all loans and compares each product-tenure cell against the product baseline using a window average.
- **Expected Interpretation:** PAR 30 climbs steadily from 12m to 60m; controlling for product mix reveals an even stronger monotonic relationship since 12m loans concentrate in higher-risk Personal/SMB products.
- **Execution:** `24` rows in `350.4 ms`

| product_name       |   tenure_months |   loans |   outstanding_principal |   default_rate_pct |   par30_pct |   delta_vs_product_mean_pp |
|:-------------------|----------------:|--------:|------------------------:|-------------------:|------------:|---------------------------:|
| Auto Finance       |              24 |     269 |             3.01707e+06 |               6.32 |        6.88 |                      -2.17 |
| Auto Finance       |              36 |     598 |             9.4026e+06  |               8.03 |       11.67 |                      -0.46 |
| Auto Finance       |              48 |     522 |             1.00556e+07 |               8.05 |       11.06 |                      -0.44 |
| Auto Finance       |              60 |     442 |             8.93635e+06 |              11.54 |        9.78 |                       3.06 |
| Debt Consolidation |              24 |     321 |             2.93912e+06 |              12.15 |       23.71 |                      -2.56 |
| Debt Consolidation |              36 |     606 |             7.51812e+06 |              12.71 |       19.22 |                      -2    |
| Debt Consolidation |              48 |     580 |             8.76283e+06 |              15.69 |       22.03 |                       0.99 |
| Debt Consolidation |              60 |     509 |             8.06913e+06 |              18.27 |       25.95 |                       3.57 |

*Showing first 8 of 24 rows.*

## Q21: Early Payment Default (EPD — First Missed Payment in MOB 1–3) by Origination Quarter
- **Business Question:** Which origination quarters and products experienced elevated Early Payment Default (defaulting loans whose first missed installment occurred within the first 3 months)?
- **SQL Approach:** Identifies each defaulted loan's first unpaid installment_number via CTE joins between repayment_schedule and repayments, flagging MOB 1-3 onset as Early Payment Default.
- **Expected Interpretation:** Elevated EPD in Q3-Q4 2024 signals underwriting/verification weakness or first-payment stress rather than gradual macroeconomic erosion.
- **Execution:** `6` rows in `471.9 ms`

| origination_quarter   |   total_loans |   total_defaults |   epd_mob1_3_defaults |   epd_rate_pct |   epd_share_of_defaults_pct |
|:----------------------|--------------:|-----------------:|----------------------:|---------------:|----------------------------:|
| 2024-Q1               |          1304 |              158 |                    28 |           2.15 |                       17.72 |
| 2024-Q2               |          1550 |              205 |                    29 |           1.87 |                       14.15 |
| 2024-Q3               |          1851 |              370 |                    82 |           4.43 |                       22.16 |
| 2024-Q4               |          1955 |              345 |                   101 |           5.17 |                       29.28 |
| 2025-Q1               |          1602 |              116 |                    37 |           2.31 |                       31.9  |
| 2025-Q2               |          1738 |               69 |                    46 |           2.65 |                       66.67 |

## Q22: Post-Default Recovery Rate & Net Exposure at Risk (Secured vs. Unsecured)
- **Business Question:** How effectively do post-default collections recover Exposure at Default (EAD) across secured vs. unsecured products?
- **SQL Approach:** Aggregates EAD, collections recoveries, net remaining unpaid default principal, and recovery rate across each loan product and collateral class.
- **Expected Interpretation:** Secured Auto Finance and Home Improvement deliver significantly higher recovery rates (~42–55%) than unsecured Personal, Debt Consolidation, and SMB loans (~16–24%).
- **Execution:** `6` rows in `346.5 ms`

| collateral_class          | product_name        |   defaulted_loans |   total_ead |   total_recoveries |   net_unrecovered_ead |   recovery_rate_pct |   implied_unrecovered_severity_pct |
|:--------------------------|:--------------------|------------------:|------------:|-------------------:|----------------------:|--------------------:|-----------------------------------:|
| Secured / Property-Linked | Home Improvement    |               172 | 3.13798e+06 |        1.53051e+06 |           1.60747e+06 |               48.77 |                              51.23 |
| Secured / Property-Linked | Auto Finance        |               158 | 3.61005e+06 |        1.73174e+06 |           1.87831e+06 |               47.97 |                              52.03 |
| Unsecured                 | Education Loan      |               135 | 1.77957e+06 |   488625           |           1.29094e+06 |               27.46 |                              72.54 |
| Unsecured                 | SMB Working Capital |               236 | 8.74441e+06 |        2.29653e+06 |           6.44788e+06 |               26.26 |                              73.74 |
| Unsecured                 | Debt Consolidation  |               300 | 5.26927e+06 |        1.21047e+06 |           4.0588e+06  |               22.97 |                              77.03 |
| Unsecured                 | Personal Unsecured  |               262 | 3.02384e+06 |   578862           |           2.44498e+06 |               19.14 |                              80.86 |

## Q23: Debt-to-Income (DTI) Stress Matrix Stratified by Credit Tier
- **Business Question:** Does high borrower Debt-to-Income (>40%) amplify default risk even within Prime and Near-Prime credit tiers?
- **SQL Approach:** Cross-tabulates credit_tier with DTI bands using CASE WHEN, computing loan counts, open exposure, default rate, and PAR 30.
- **Expected Interpretation:** Reveals compounding risk: Prime borrowers with DTI > 45% exhibit default rates approaching Near-Prime averages, supporting strict DTI caps.
- **Execution:** `16` rows in `356.7 ms`

| credit_tier   | dti_band                   |   total_loans |   outstanding_principal |   default_rate_pct |   par30_pct |
|:--------------|:---------------------------|--------------:|------------------------:|-------------------:|------------:|
| Subprime      | 1. Low DTI (<25%)          |            11 |         84263.6         |              27.27 |       32.86 |
| Subprime      | 2. Moderate DTI (25-34.9%) |            76 |        728674           |              25    |       40.37 |
| Subprime      | 3. Elevated DTI (35-44.9%) |           215 |             2.45454e+06 |              42.79 |       56.73 |
| Subprime      | 4. High Stress DTI (45%+)  |           102 |             1.29859e+06 |              43.14 |       66.27 |
| Near-Prime    | 1. Low DTI (<25%)          |           192 |             1.94363e+06 |              19.27 |       25.72 |
| Near-Prime    | 2. Moderate DTI (25-34.9%) |           763 |             9.63101e+06 |              14.81 |       23.54 |
| Near-Prime    | 3. Elevated DTI (35-44.9%) |          1188 |             1.65156e+07 |              23.15 |       29.6  |
| Near-Prime    | 4. High Stress DTI (45%+)  |           848 |             1.27534e+07 |              29.01 |       45.43 |

*Showing first 8 of 16 rows.*

## Q24: Monthly Origination Vintage Matrix (Cumulative Default Rate at MOB 3, 6, 9, 12, 18)
- **Business Question:** How do monthly origination vintages compare at equal Months-on-Book (MOB) milestones without right-censoring distortion?
- **SQL Approach:** Pivots vw_vintage_mob_performance using conditional MAX(CASE WHEN mob = ...) across standardized MOB checkpoints (3, 6, 9, 12, 15, 18).
- **Expected Interpretation:** Allows apples-to-apples cohort comparison; Q3-Q4 2024 cohorts display higher MOB-6 and MOB-12 cumulative default curves than H1 2024 and H1 2025 cohorts.
- **Execution:** `18` rows in `588.1 ms`

| origination_month   |   cohort_loans |   cohort_disbursed_usd |   max_observed_mob |   mob_03_default_pct |   mob_06_default_pct |   mob_09_default_pct |   mob_12_default_pct |   mob_15_default_pct |   mob_18_default_pct |
|:--------------------|---------------:|-----------------------:|-------------------:|---------------------:|---------------------:|---------------------:|---------------------:|---------------------:|---------------------:|
| 2024-01             |            372 |            8.6435e+06  |                 23 |                 0.54 |                 2.42 |                 5.11 |                 7.26 |                 8.87 |                11.29 |
| 2024-02             |            409 |            9.4431e+06  |                 22 |                 0.98 |                 2.69 |                 5.38 |                 6.36 |                 6.6  |                 8.07 |
| 2024-03             |            523 |            1.24197e+07 |                 21 |                 0.19 |                 3.25 |                 6.69 |                10.52 |                12.24 |                12.81 |
| 2024-04             |            505 |            1.23138e+07 |                 20 |                 0.2  |                 3.17 |                 6.14 |                 8.91 |                10.89 |                11.88 |
| 2024-05             |            521 |            1.21977e+07 |                 19 |                 0.38 |                 2.69 |                 6.72 |                 8.83 |                10.36 |                12.09 |
| 2024-06             |            524 |            1.29488e+07 |                 18 |                 0.57 |                 3.24 |                 6.87 |                10.88 |                12.98 |                14.31 |
| 2024-07             |            566 |            1.36079e+07 |                 17 |                 1.41 |                 7.42 |                11.84 |                15.9  |                18.55 |               nan    |
| 2024-08             |            617 |            1.45851e+07 |                 16 |                 1.13 |                 6.16 |                11.35 |                17.02 |                19.94 |               nan    |

*Showing first 8 of 18 rows.*

## Q25: Underwriting Regime Comparison — H1 2024 vs. H2 2024 vs. H1 2025 Cohorts
- **Business Question:** How did credit quality, pricing, and standardized MOB-6 default rates shift across the three half-year origination regimes?
- **SQL Approach:** Joins snapshot loan attributes with MOB-6 vintage outcomes to compare credit score intake, DTI, and equal-seasoning (MOB 6) default rates across H1 2024, H2 2024, and H1 2025.
- **Expected Interpretation:** Isolates true origination quality deterioration during H2 2024 (higher MOB-6 default rate despite identical 6-month seasoning) and confirms recovery in H1 2025.
- **Execution:** `3` rows in `939.5 ms`

| origination_regime                |   loans_disbursed |   total_disbursed |   avg_credit_score |   avg_dti_pct |   avg_apr |   standardized_mob6_default_pct |   cumulative_asof_default_pct |   current_par30_pct |
|:----------------------------------|------------------:|------------------:|-------------------:|--------------:|----------:|--------------------------------:|------------------------------:|--------------------:|
| 1. H1 2024 (Baseline)             |              2854 |       6.79666e+07 |              690.9 |         38.3  |     12.65 |                            2.94 |                         12.72 |               21.26 |
| 2. H2 2024 (Expansion / Loosened) |              3806 |       9.10947e+07 |              687.5 |         38.84 |     12.77 |                            6.57 |                         18.79 |               27.17 |
| 3. H1 2025 (Tightened)            |              3340 |       7.95164e+07 |              691.3 |         38.7  |     12.67 |                            3.71 |                          5.54 |               10.34 |

## Q26: Loan Ageing Analysis Across Months-on-Book (MOB) Seasoning Bands
- **Business Question:** How do outstanding principal paydown, delinquency buckets, and cumulative default rates evolve as loans season from 6 months to 24 months on book?
- **SQL Approach:** Groups disbursed loans into four MOB ageing bands as of 2025-12-31, tracking principal paydown percentage, paid-off rate, and default incidence.
- **Expected Interpretation:** Seasoned loans (13–24 MOB) show substantially higher principal amortization and payoff shares alongside matured cumulative default rates.
- **Execution:** `4` rows in `373.5 ms`

| ageing_band                    |   total_loans |   original_principal |   outstanding_principal |   principal_paydown_pct |   paid_off_rate_pct |   cumulative_default_rate_pct |   par30_pct |
|:-------------------------------|--------------:|---------------------:|------------------------:|------------------------:|--------------------:|------------------------------:|------------:|
| 1. 6-9 MOB (Early Seasoning)   |          2302 |          5.50661e+07 |             4.15128e+07 |                   24.61 |                5.39 |                          4.17 |        9.36 |
| 2. 10-12 MOB (Mid Seasoning)   |          1659 |          4.02105e+07 |             2.59016e+07 |                   35.59 |                8.5  |                         11.93 |       18.17 |
| 3. 13-18 MOB (Mature)          |          3709 |          8.82833e+07 |             5.03082e+07 |                   43.02 |                8.68 |                         18.36 |       26.44 |
| 4. 19-24 MOB (Highly Seasoned) |          2330 |          5.50178e+07 |             2.43568e+07 |                   55.73 |               10.17 |                         12.36 |       21.43 |

## Q27: Time-to-Default Hazard Curve (Installment Number of First Missed Payment)
- **Business Question:** At which installment number (Months on Book) do defaulted loans first stop paying, and by what MOB have 75% of all defaults initiated?
- **SQL Approach:** Uses a CTE to find the first unpaid installment_number per defaulted loan, then applies window cumulative sums to build the empirical default-onset hazard curve.
- **Expected Interpretation:** Majority of defaults initiate between MOB 2 and MOB 10, identifying the critical window for proactive payment reminders and early-stage collections outreach.
- **Execution:** `19` rows in `425.6 ms`

|   onset_mob |   defaulted_loans |   share_of_defaults_pct |   cumulative_defaults |   cumulative_share_pct |
|------------:|------------------:|------------------------:|----------------------:|-----------------------:|
|           1 |                89 |                    7.05 |                    89 |                   7.05 |
|           2 |                89 |                    7.05 |                   178 |                  14.09 |
|           3 |               145 |                   11.48 |                   323 |                  25.57 |
|           4 |               135 |                   10.69 |                   458 |                  36.26 |
|           5 |               123 |                    9.74 |                   581 |                  46    |
|           6 |               122 |                    9.66 |                   703 |                  55.66 |
|           7 |               112 |                    8.87 |                   815 |                  64.53 |
|           8 |               123 |                    9.74 |                   938 |                  74.27 |

*Showing first 8 of 19 rows.*

## Q28: Monthly Cohort Amortization Pace & Collection Retention
- **Business Question:** How rapidly is each monthly origination cohort amortizing principal and maintaining collection efficiency?
- **SQL Approach:** Aggregates principal paydown %, collection efficiency, and MoM paydown difference using LAG() across all 18 origination months.
- **Expected Interpretation:** Older cohorts (Jan-Jun 2024) have repaid ~55-65% of original principal, whereas recent cohorts (Apr-Jun 2025) remain >80% outstanding.
- **Execution:** `18` rows in `370.1 ms`

| origination_month   |   cohort_loans |   disbursed_usd |   outstanding_usd |   principal_paid_down_pct |   mom_paydown_delta_pp |   collection_efficiency_pct |   default_rate_pct |
|:--------------------|---------------:|----------------:|------------------:|--------------------------:|-----------------------:|----------------------------:|-------------------:|
| 2024-01             |            372 |     8.6435e+06  |       3.56041e+06 |                     58.81 |                 nan    |                       91.72 |              11.29 |
| 2024-02             |            409 |     9.4431e+06  |       4.0731e+06  |                     56.87 |                  -1.94 |                       92.39 |               9.54 |
| 2024-03             |            523 |     1.24197e+07 |       5.58146e+06 |                     55.06 |                  -1.81 |                       89.06 |              14.72 |
| 2024-04             |            505 |     1.23138e+07 |       5.45702e+06 |                     55.68 |                   0.62 |                       92.06 |              13.07 |
| 2024-05             |            521 |     1.21977e+07 |       5.68484e+06 |                     53.39 |                  -2.29 |                       92.92 |              12.28 |
| 2024-06             |            524 |     1.29488e+07 |       6.46612e+06 |                     50.06 |                  -3.33 |                       90.65 |              14.31 |
| 2024-07             |            566 |     1.36079e+07 |       7.25446e+06 |                     46.69 |                  -3.37 |                       85.45 |              19.43 |
| 2024-08             |            617 |     1.45851e+07 |       8.24147e+06 |                     43.49 |                  -3.2  |                       85.25 |              20.1  |

*Showing first 8 of 18 rows.*

## Q29: Origination Quarter Net Economics — Interest & Fee Income vs. Defaulted EAD
- **Business Question:** For each origination quarter, how does cumulative realized interest and fee revenue compare against unrecovered defaulted principal?
- **SQL Approach:** Computes realized revenue (interest + origination fees + late fees) alongside defaulted EAD, recoveries, and net revenue-to-unrecovered-EAD coverage ratio.
- **Expected Interpretation:** Quantifies cohort profitability resilience and highlights quarters where elevated credit losses compress net lending margin.
- **Execution:** `6` rows in `358.0 ms`

| origination_quarter   |   loans |   total_disbursed |   gross_revenue_collected |   total_defaulted_ead |   total_recoveries |   net_unrecovered_ead |   revenue_to_net_loss_exposure_x |
|:----------------------|--------:|------------------:|--------------------------:|----------------------:|-------------------:|----------------------:|---------------------------------:|
| 2024-Q1               |    1304 |       3.05063e+07 |               5.21926e+06 |           3.11551e+06 |   964098           |           2.15142e+06 |                             2.43 |
| 2024-Q2               |    1550 |       3.74603e+07 |               5.82273e+06 |           3.9378e+06  |        1.3436e+06  |           2.5942e+06  |                             2.24 |
| 2024-Q3               |    1851 |       4.45138e+07 |               5.94779e+06 |           7.68099e+06 |        2.49636e+06 |           5.18463e+06 |                             1.15 |
| 2024-Q4               |    1955 |       4.65809e+07 |               5.59436e+06 |           6.6043e+06  |        1.88515e+06 |           4.71915e+06 |                             1.19 |
| 2025-Q1               |    1602 |       3.79639e+07 |               3.93757e+06 |           2.57843e+06 |   777187           |           1.80125e+06 |                             2.19 |
| 2025-Q2               |    1738 |       4.15525e+07 |               3.46498e+06 |           1.64809e+06 |   370335           |           1.27775e+06 |                             2.71 |

## Q30: Borrower Risk Segmentation by Employment Category & Income Bracket
- **Business Question:** Which employment categories and income brackets drive elevated default rates and PAR 30 exposure?
- **SQL Approach:** Groups disbursed loans by employment_category and income_category, ranking risk across segments using DENSE_RANK().
- **Expected Interpretation:** Unemployed/Transitional, Gig/Contract, and lower-income borrowers carry substantially higher default rates than Salaried Public Sector and Corporate segments.
- **Execution:** `6` rows in `364.0 ms`

| employment_category       |   total_loans |   total_disbursed |   outstanding_principal |   avg_credit_score |   avg_annual_income |   default_rate_pct |   par30_pct |   risk_rank |
|:--------------------------|--------------:|------------------:|------------------------:|-------------------:|--------------------:|-------------------:|------------:|------------:|
| Unemployed / Transitional |            76 |  937500           |        698464           |              615.5 |               32818 |              42.11 |       75.57 |           1 |
| Gig / Contract            |           842 |       1.51841e+07 |             9.67952e+06 |              640.4 |               56460 |              28.15 |       37.85 |           2 |
| Self-Employed             |          1440 |       3.3928e+07  |             2.02512e+07 |              674.7 |               88677 |              17.36 |       27.25 |           3 |
| Small Business Owner      |          1315 |       4.49581e+07 |             2.53503e+07 |              699.1 |              133657 |              13.99 |       24.32 |           4 |
| Salaried - Corporate      |          4800 |       1.11646e+08 |             6.69049e+07 |              697.1 |               96493 |               9.4  |       13.53 |           5 |
| Salaried - Public Sector  |          1527 |       3.19235e+07 |             1.91949e+07 |              703.4 |               77374 |               7.14 |       11.39 |           6 |

## Q31: High-Risk Micro-Segments Exceeding 1.5x Portfolio Average Default Rate
- **Business Question:** Which Credit Tier × Employment Category micro-segments exceed 1.5x the overall portfolio default rate and warrant tightened monitoring?
- **SQL Approach:** Uses a scalar subquery inside HAVING to isolate material segments (>= 30 loans) whose default rate exceeds 1.5x the portfolio-wide average default rate.
- **Expected Interpretation:** Pinpoints exact borrower cohorts (e.g., Subprime/Near-Prime Gig, Small Business, and Transitional segments) requiring enhanced underwriting controls.
- **Execution:** `8` rows in `1059.8 ms`

| credit_tier   | employment_category       |   loan_count |   outstanding_principal |   defaulted_loans |   segment_default_rate_pct |   relative_risk_multiple_x |
|:--------------|:--------------------------|-------------:|------------------------:|------------------:|---------------------------:|---------------------------:|
| Subprime      | Small Business Owner      |           36 |        709965           |                19 |                      52.78 |                       4.18 |
| Subprime      | Gig / Contract            |          113 |             1.15152e+06 |                56 |                      49.56 |                       3.92 |
| Near-Prime    | Unemployed / Transitional |           48 |        464788           |                19 |                      39.58 |                       3.13 |
| Near-Prime    | Gig / Contract            |          450 |             5.16539e+06 |               143 |                      31.78 |                       2.52 |
| Subprime      | Self-Employed             |           85 |        967124           |                27 |                      31.76 |                       2.52 |
| Subprime      | Salaried - Corporate      |          129 |             1.33669e+06 |                39 |                      30.23 |                       2.39 |
| Near-Prime    | Self-Employed             |          510 |             6.97737e+06 |               130 |                      25.49 |                       2.02 |
| Near-Prime    | Small Business Owner      |          342 |             6.16685e+06 |                85 |                      24.85 |                       1.97 |

## Q32: Geographic Risk Concentration — Exposure Share vs. Defaulted Exposure Share
- **Business Question:** Is credit risk disproportionately concentrated in specific US regions or states relative to their share of portfolio exposure?
- **SQL Approach:** Computes state-level open principal share, defaulted principal share, and a Risk Concentration Ratio (Default Share / Exposure Share) using window sums.
- **Expected Interpretation:** Identifies states where defaulted exposure share materially outpaces portfolio footprint (ratio > 1.15x) for localized economic monitoring.
- **Execution:** `20` rows in `346.4 ms`

| region   | state   |   total_loans |   open_principal |   exposure_share_pct |   defaulted_principal |   default_exposure_share_pct |   risk_concentration_index |   default_rate_pct |
|:---------|:--------|--------------:|-----------------:|---------------------:|----------------------:|-----------------------------:|---------------------------:|-------------------:|
| Midwest  | MI      |           410 |      5.57161e+06 |                 3.92 |      902225           |                         5.09 |                       1.3  |              17.56 |
| Midwest  | IL      |           419 |      5.81099e+06 |                 4.09 |      850008           |                         4.79 |                       1.17 |              12.89 |
| Midwest  | WI      |           441 |      6.41102e+06 |                 4.51 |      918274           |                         5.18 |                       1.15 |              13.83 |
| South    | GA      |           663 |      9.66033e+06 |                 6.8  |           1.3259e+06  |                         7.48 |                       1.1  |              11.92 |
| West     | AZ      |           435 |      5.87383e+06 |                 4.13 |      795433           |                         4.49 |                       1.09 |              13.33 |
| Midwest  | OH      |           419 |      5.76703e+06 |                 4.06 |      764735           |                         4.31 |                       1.06 |              14.56 |
| South    | VA      |           713 |      1.02787e+07 |                 7.23 |           1.32761e+06 |                         7.49 |                       1.04 |              12.48 |
| Midwest  | MN      |           414 |      5.85024e+06 |                 4.12 |      754034           |                         4.25 |                       1.03 |              14.73 |

*Showing first 8 of 20 rows.*

## Q33: Borrower Income Category & Age Band Default Stratification
- **Business Question:** How do default rates, average loan sizes, and PAR 30 vary across income categories and borrower age cohorts?
- **SQL Approach:** Uses CASE WHEN age bracketing alongside canonical income_category to inspect affordability and lifecycle repayment stability.
- **Expected Interpretation:** Lower-income brackets (<$35K, $35K-$60K) and younger borrowers (<30) exhibit higher delinquency due to thinner cash-flow buffers and lower credit scores.
- **Execution:** `25` rows in `352.1 ms`

| income_category          | age_band   |   total_loans |   avg_loan_amount |   avg_credit_score |   default_rate_pct |   par30_pct |
|:-------------------------|:-----------|--------------:|------------------:|-------------------:|-------------------:|------------:|
| Low (<$35K)              | 1. 21-29   |            77 |           13518.2 |              620.2 |              33.77 |       52.01 |
| Low (<$35K)              | 2. 30-39   |           119 |           12153.8 |              635.8 |              29.41 |       43.29 |
| Low (<$35K)              | 3. 40-49   |           142 |           15561.3 |              652.2 |              20.42 |       35.98 |
| Low (<$35K)              | 4. 50-59   |            63 |           13307.9 |              673.8 |              26.98 |       38.7  |
| Low (<$35K)              | 5. 60+     |            25 |           15280   |              639.7 |              20    |       38.28 |
| Lower-Middle ($35K-$60K) | 1. 21-29   |           426 |           17841.5 |              652.5 |              20.42 |       30.12 |
| Lower-Middle ($35K-$60K) | 2. 30-39   |           651 |           18309.1 |              666.9 |              19.05 |       28.95 |
| Lower-Middle ($35K-$60K) | 3. 40-49   |           682 |           18066.7 |              669.7 |              17.16 |       26.82 |

*Showing first 8 of 25 rows.*

## Q34: Single-Loan vs. Multi-Loan Borrower Stacking & Contagion Analysis
- **Business Question:** Do borrowers holding multiple active or historical loans with CredScope exhibit higher combined exposure and default contagion than single-loan borrowers?
- **SQL Approach:** Segments vw_customer_risk_profile by total_loans (1 vs. 2 vs. 3+) for borrowers with at least one disbursed loan.
- **Expected Interpretation:** Quantifies loan-stacking exposure and evaluates whether multi-loan borrowers carry elevated probability of at least one defaulted facility.
- **Execution:** `3` rows in `390.6 ms`

| borrower_facility_count   |   unique_borrowers |   total_loans_held |   combined_outstanding_principal |   avg_exposure_per_borrower |   avg_credit_score |   borrower_ever_default_pct |
|:--------------------------|-------------------:|-------------------:|---------------------------------:|----------------------------:|-------------------:|----------------------------:|
| 1 Loan                    |               4968 |               4968 |                      6.94039e+07 |                     13970.2 |              680.4 |                       14.43 |
| 2 Loans                   |               1852 |               3704 |                      5.37534e+07 |                     29024.5 |              697.6 |                       20.9  |
| 3+ Loans                  |                421 |               1328 |                      1.8922e+07  |                     44945.4 |              702.6 |                       25.18 |

## Q35: Monthly Interest Income, Origination Fees & Late Fees with Running Revenue
- **Business Question:** How have total lending revenues (interest collected, origination fees, and late fees) accumulated month-by-month over the 24-month period?
- **SQL Approach:** Combines monthly origination fees from loans with monthly interest and late fees from repayments via FULL OUTER JOIN in a CTE, plus a cumulative running total window.
- **Expected Interpretation:** Interest income becomes the dominant recurring revenue engine as the loan book matures, reaching >$25M cumulative interest collected through Dec 2025.
- **Execution:** `24` rows in `44.2 ms`

| rev_month   |   origination_fees |   interest_income |   late_fee_income |   total_monthly_revenue |   cumulative_total_revenue |
|:------------|-------------------:|------------------:|------------------:|------------------------:|---------------------------:|
| 2024-01     |             161306 |               0   |                 0 |        161306           |           161306           |
| 2024-02     |             174068 |           80927.4 |               400 |        255396           |           416701           |
| 2024-03     |             239224 |          179431   |              1900 |        420554           |           837256           |
| 2024-04     |             233932 |          307062   |              2725 |        543720           |                1.38098e+06 |
| 2024-05     |             233170 |          418423   |              4075 |        655669           |                2.03664e+06 |
| 2024-06     |             253958 |          529166   |              5325 |        788449           |                2.82509e+06 |
| 2024-07     |             254344 |          657142   |              6975 |        918460           |                3.74355e+06 |
| 2024-08     |             281968 |          760882   |              8100 |             1.05095e+06 |                4.7945e+06  |

*Showing first 8 of 24 rows.*

## Q36: Risk-Adjusted Yield Proxy by Loan Product
- **Business Question:** Which loan products deliver the healthiest balance between contractual interest yield (WAIR), realized interest income, and net unrecovered credit exposure?
- **SQL Approach:** Joins product-level revenue metrics with net unrecovered EAD (EAD minus Recoveries) and ranks products by realized net revenue spread per $100 disbursed.
- **Expected Interpretation:** Highlights the classic lending trade-off: SMB Working Capital earns the highest gross APR (~15.8%), but collateralized Auto Finance and Home Improvement deliver far lower loss drag.
- **Execution:** `6` rows in `365.2 ms`

| product_name        |   total_disbursed |   weighted_avg_interest_rate |   interest_income_collected |   net_unrecovered_ead |   realized_net_spread_on_disbursed_pct |   par90_pct |   recovery_rate_pct |   risk_adjusted_rank |
|:--------------------|------------------:|-----------------------------:|----------------------------:|----------------------:|---------------------------------------:|------------:|--------------------:|---------------------:|
| Home Improvement    |       4.1048e+07  |                        10.98 |                 4.07877e+06 |           1.60747e+06 |                                   6.02 |        6.22 |               48.77 |                    1 |
| Auto Finance        |       5.09179e+07 |                         9.3  |                 4.26365e+06 |           1.87831e+06 |                                   4.68 |        5.98 |               47.97 |                    2 |
| Personal Unsecured  |       3.03013e+07 |                        14.93 |                 3.52457e+06 |           2.44498e+06 |                                   3.56 |       15.89 |               19.14 |                    3 |
| Education Loan      |       1.88097e+07 |                        10.65 |                 1.7897e+06  |           1.29094e+06 |                                   2.65 |       10.52 |               27.46 |                    4 |
| Debt Consolidation  |       4.20325e+07 |                        13.54 |                 4.9229e+06  |           4.0588e+06  |                                   2.06 |       14.87 |               22.97 |                    5 |
| SMB Working Capital |       5.54683e+07 |                        15.62 |                 6.49242e+06 |           6.44788e+06 |                                   0.08 |       21.59 |               26.26 |                    6 |

## Q37: Risk-Based Pricing Effectiveness — APR Spread vs. Realized Default Step-Up
- **Business Question:** Does risk-based interest rate pricing adequately compensate for the steep step-up in realized default rates across credit tiers?
- **SQL Approach:** Uses LAG() over ordered credit tiers (Super-Prime down to Subprime) to compare marginal APR pricing step-up (pp) against marginal realized default rate step-up (pp).
- **Expected Interpretation:** Shows whether incremental APR charged on Subprime and Near-Prime borrowers sufficiently offsets the steep jump in realized default rates.
- **Execution:** `4` rows in `350.5 ms`

| credit_tier   |   total_loans |   avg_apr |   apr_step_up_pp |   default_rate_pct |   default_step_up_pp |   par90_pct |
|:--------------|--------------:|----------:|-----------------:|-------------------:|---------------------:|------------:|
| Super-Prime   |          2299 |     10.15 |           nan    |               3.65 |               nan    |        5.15 |
| Prime         |          4306 |     11.99 |             1.84 |               8.13 |                 4.48 |        9.02 |
| Near-Prime    |          2991 |     14.96 |             2.97 |              22.43 |                14.3  |       21.09 |
| Subprime      |           404 |     18.08 |             3.12 |              39.11 |                16.68 |       37.36 |

## Q38: Collections Intervention Watchlist — Top 25 Pre-Default Loans (60–89 DPD)
- **Business Question:** Which 25 highest-exposure active loans currently sitting in the 60–89 DPD bucket are at imminent risk of rolling into 90+ DPD default next month?
- **SQL Approach:** Filters open loans in the critical 60-89 DPD late-delinquency bucket and uses ROW_NUMBER() and cumulative principal at stake to prioritize immediate collections outreach.
- **Expected Interpretation:** Operationalizes credit analytics into an actionable collections queue, targeting the highest-dollar accounts before IFRS 9 Stage 3 / 90+ DPD default migration.
- **Execution:** `25` rows in `348.3 ms`

|   priority_rank | loan_id   | customer_id   | product_name        | credit_tier   |   credit_score |   dti_ratio | employment_category   |   dpd |   missed_installments_count |   outstanding_principal |   overdue_amount |   cumulative_principal_at_risk |
|----------------:|:----------|:--------------|:--------------------|:--------------|---------------:|------------:|:----------------------|------:|----------------------------:|------------------------:|-----------------:|-------------------------------:|
|               1 | LN-006191 | CUST-08125    | SMB Working Capital | Prime         |            735 |       57.85 | Small Business Owner  |    84 |                           3 |                 72447.3 |          6493.28 |                        72447.3 |
|               2 | LN-006196 | CUST-07773    | SMB Working Capital | Near-Prime    |            652 |       25.84 | Salaried - Corporate  |    88 |                           3 |                 48879.7 |          5069.85 |                       121327   |
|               3 | LN-007702 | CUST-08382    | SMB Working Capital | Prime         |            710 |       53.92 | Small Business Owner  |    64 |                           3 |                 46575.6 |          5832.45 |                       167903   |
|               4 | LN-007496 | CUST-00641    | Auto Finance        | Prime         |            668 |       50.6  | Small Business Owner  |    76 |                           3 |                 45565.8 |          3372.24 |                       213468   |
|               5 | LN-004485 | CUST-08444    | SMB Working Capital | Prime         |            692 |       65.77 | Salaried - Corporate  |    71 |                           3 |                 41113   |          4336.86 |                       254581   |
|               6 | LN-003579 | CUST-03858    | SMB Working Capital | Super-Prime   |            749 |       49.48 | Small Business Owner  |    81 |                           3 |                 41101.2 |          6146.97 |                       295683   |
|               7 | LN-008848 | CUST-02571    | SMB Working Capital | Prime         |            698 |       46.86 | Self-Employed         |    60 |                           2 |                 38280   |          2461.26 |                       333963   |
|               8 | LN-009535 | CUST-02513    | SMB Working Capital | Super-Prime   |            749 |       51.4  | Gig / Contract        |    87 |                           3 |                 37612.3 |          3222.15 |                       371575   |

*Showing first 8 of 25 rows.*
