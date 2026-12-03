-- =============================================================================
-- CredScope – Credit Risk & Loan Portfolio Intelligence
-- File: sql/05_analytical_queries.sql
-- Purpose: 38 production-grade PostgreSQL analytical queries covering approval
--          funnels, disbursements, outstanding principal, repayments, PAR,
--          delinquency buckets, vintage/cohort analysis, ageing, segmentation,
--          risk concentration, and interest income economics.
-- Notice:  ALL DATA IS 100% SYNTHETIC AND SIMULATED FOR ANALYTICAL DEMONSTRATION.
-- =============================================================================

-- >>> QUERY_ID: Q01
-- >>> TITLE: Monthly Loan Approval Rate & Disbursement Pull-Through Trend
-- >>> BUSINESS_QUESTION: How have loan application volumes, approval rates, and disbursement conversion rates evolved month-over-month across the 18-month origination window?
-- >>> EXPLANATION: Aggregates loan_applications joined with loans by application month using a CTE, conditional aggregation, and LAG() to measure MoM approval rate shifts.
-- >>> EXPECTED_INTERPRETATION: Approval rates rise modestly during Q3-Q4 2024 (credit loosening period) before tightening in H1 2025, while offer pull-through stays near ~94-95%.
WITH monthly_funnel AS (
    SELECT
        application_month,
        COUNT(*)                                                                  AS total_applications,
        COUNT(*) FILTER (WHERE application_status = 'Approved')                   AS approved_apps,
        COUNT(*) FILTER (WHERE application_status = 'Rejected')                   AS rejected_apps,
        COUNT(*) FILTER (WHERE application_status = 'Withdrawn')                  AS withdrawn_apps,
        COUNT(*) FILTER (WHERE is_disbursed)                                      AS disbursed_loans,
        ROUND(COUNT(*) FILTER (WHERE application_status = 'Approved')::NUMERIC
              / NULLIF(COUNT(*), 0) * 100, 2)                                     AS approval_rate_pct,
        ROUND(COUNT(*) FILTER (WHERE is_disbursed)::NUMERIC
              / NULLIF(COUNT(*) FILTER (WHERE application_status = 'Approved'), 0) * 100, 2) AS pull_through_pct
    FROM vw_application_funnel
    GROUP BY application_month
)
SELECT
    application_month,
    total_applications,
    approved_apps,
    rejected_apps,
    withdrawn_apps,
    disbursed_loans,
    approval_rate_pct,
    ROUND(approval_rate_pct - LAG(approval_rate_pct) OVER (ORDER BY application_month), 2) AS mom_approval_delta_pp,
    pull_through_pct
FROM monthly_funnel
ORDER BY application_month;

-- >>> QUERY_ID: Q02
-- >>> TITLE: Approval Rate & Underwriting Turnaround by Loan Product and Channel
-- >>> BUSINESS_QUESTION: Which product and acquisition channel combinations achieve the highest approval rates and fastest decision turnaround?
-- >>> EXPLANATION: Joins applications with products and credit assessments, computing conditional approval rates, average requested ticket, turnaround days, and within-product RANK().
-- >>> EXPECTED_INTERPRETATION: Secured products (Auto Finance, Home Improvement) exhibit higher approval rates than unsecured personal/SMB lines; digital channels dominate volume.
WITH prod_chan AS (
    SELECT
        product_name,
        application_channel,
        COUNT(*)                                                        AS applications,
        COUNT(*) FILTER (WHERE application_status = 'Approved')         AS approved,
        ROUND(COUNT(*) FILTER (WHERE application_status = 'Approved')::NUMERIC
              / NULLIF(COUNT(*), 0) * 100, 2)                           AS approval_rate_pct,
        ROUND(AVG(requested_amount), 2)                                 AS avg_requested_amt,
        ROUND(AVG(decision_turnaround_days), 2)                         AS avg_turnaround_days
    FROM vw_application_funnel
    GROUP BY product_name, application_channel
)
SELECT
    product_name,
    application_channel,
    applications,
    approved,
    approval_rate_pct,
    avg_requested_amt,
    avg_turnaround_days,
    RANK() OVER (PARTITION BY product_name ORDER BY approval_rate_pct DESC) AS channel_rank_in_product
FROM prod_chan
ORDER BY product_name, channel_rank_in_product;

-- >>> QUERY_ID: Q03
-- >>> TITLE: Primary Rejection Drivers by Credit Tier
-- >>> BUSINESS_QUESTION: What are the leading underwriting rejection reasons within each credit tier, and what share of rejections does each represent?
-- >>> EXPLANATION: Filters rejected applications and uses window SUM() OVER (PARTITION BY credit_tier) plus DENSE_RANK() to rank decline causes inside every score band.
-- >>> EXPECTED_INTERPRETATION: Subprime rejections are dominated by Low Credit Score, whereas Near-Prime and Prime rejections are driven primarily by High Debt-to-Income and policy limits.
WITH rej_counts AS (
    SELECT
        credit_tier,
        rejection_reason,
        COUNT(*) AS rejected_count,
        ROUND(AVG(dti_ratio), 2) AS avg_dti_pct,
        ROUND(AVG(credit_score), 0) AS avg_credit_score
    FROM vw_application_funnel
    WHERE application_status = 'Rejected'
    GROUP BY credit_tier, rejection_reason
)
SELECT
    credit_tier,
    rejection_reason,
    rejected_count,
    ROUND(rejected_count::NUMERIC / NULLIF(SUM(rejected_count) OVER (PARTITION BY credit_tier), 0) * 100, 2) AS share_within_tier_pct,
    avg_credit_score,
    avg_dti_pct,
    DENSE_RANK() OVER (PARTITION BY credit_tier ORDER BY rejected_count DESC) AS reason_rank
FROM rej_counts
ORDER BY credit_tier, reason_rank;

-- >>> QUERY_ID: Q04
-- >>> TITLE: Underwriting Scorecard Calibration — Risk Grade vs. Realized Default Rate
-- >>> BUSINESS_QUESTION: How accurately does the internal underwriting risk grade (A–F) rank-order approval rates and post-disbursement default risk?
-- >>> EXPLANATION: Combines application outcomes with realized loan performance from vw_loan_portfolio_snapshot to compare underwriting PD predictions against observed default rates.
-- >>> EXPECTED_INTERPRETATION: Approval rates should decline monotonically from Grade A to Grade F while realized default rates climb steeply, validating monotonic scorecard separation.
SELECT
    af.internal_risk_grade,
    COUNT(af.application_id)                                                    AS total_applications,
    ROUND(COUNT(*) FILTER (WHERE af.application_status = 'Approved')::NUMERIC
          / NULLIF(COUNT(*), 0) * 100, 2)                                       AS approval_rate_pct,
    COUNT(s.loan_id)                                                            AS disbursed_loans,
    ROUND(AVG(af.underwriting_pd) * 100, 2)                                     AS avg_predicted_pd_pct,
    ROUND(AVG(CASE WHEN s.is_default THEN 1.0 ELSE 0.0 END) * 100, 2)           AS realized_default_rate_pct,
    ROUND(AVG(s.interest_rate), 2)                                              AS avg_contract_apr
FROM vw_application_funnel af
LEFT JOIN vw_loan_portfolio_snapshot s ON s.application_id = af.application_id
GROUP BY af.internal_risk_grade
ORDER BY af.internal_risk_grade;

-- >>> QUERY_ID: Q05
-- >>> TITLE: First-Time vs. Repeat Applicant Approval & Default Comparison
-- >>> BUSINESS_QUESTION: Do repeat applicants exhibit different approval rates and default behaviour compared to first-time loan applications?
-- >>> EXPLANATION: Uses ROW_NUMBER() partitioned by customer_id ordered by application_date to sequence each borrower's applications and join to disbursed loan outcomes.
-- >>> EXPECTED_INTERPRETATION: Quantifies whether repeat borrowing signals relationship strength or credit-hungry distress across the application sequence.
WITH sequenced_apps AS (
    SELECT
        la.application_id,
        la.customer_id,
        la.application_status,
        ROW_NUMBER() OVER (PARTITION BY la.customer_id ORDER BY la.application_date, la.application_id) AS app_sequence
    FROM loan_applications la
)
SELECT
    CASE
        WHEN sa.app_sequence = 1 THEN '1st Application'
        WHEN sa.app_sequence = 2 THEN '2nd Application'
        ELSE '3rd+ Application'
    END                                                                         AS application_order_group,
    COUNT(*)                                                                    AS total_applications,
    ROUND(COUNT(*) FILTER (WHERE sa.application_status = 'Approved')::NUMERIC
          / NULLIF(COUNT(*), 0) * 100, 2)                                       AS approval_rate_pct,
    COUNT(s.loan_id)                                                            AS disbursed_loans,
    ROUND(AVG(s.credit_score), 1)                                               AS avg_credit_score,
    ROUND(AVG(CASE WHEN s.is_default THEN 1.0 ELSE 0.0 END) * 100, 2)           AS default_rate_pct
FROM sequenced_apps sa
LEFT JOIN vw_loan_portfolio_snapshot s ON s.application_id = sa.application_id
GROUP BY 1
ORDER BY 1;

-- >>> QUERY_ID: Q06
-- >>> TITLE: Monthly Loan Disbursement Trends with Running Cumulative Principal & MoM Growth
-- >>> BUSINESS_QUESTION: How has monthly capital deployment scaled over the 18-month origination horizon, and what is the cumulative disbursed balance?
-- >>> EXPLANATION: Uses vw_monthly_disbursements with LAG() for month-over-month disbursement growth and a cumulative window SUM() for running capital deployed.
-- >>> EXPECTED_INTERPRETATION: Shows steady portfolio scaling with seasonal peaks in Q3-Q4 2024 and cumulative disbursements reaching ~$238.6M by June 2025.
SELECT
    origination_month,
    loans_disbursed,
    total_disbursed,
    SUM(total_disbursed) OVER (ORDER BY origination_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_disbursed,
    ROUND(
        (total_disbursed - LAG(total_disbursed) OVER (ORDER BY origination_month))
        / NULLIF(LAG(total_disbursed) OVER (ORDER BY origination_month), 0) * 100, 2
    ) AS mom_disbursed_growth_pct,
    avg_loan_amount,
    weighted_avg_interest_rate,
    avg_credit_score
FROM vw_monthly_disbursements
ORDER BY origination_month;

-- >>> QUERY_ID: Q07
-- >>> TITLE: Portfolio Exposure Concentration by Loan Product
-- >>> BUSINESS_QUESTION: Which loan products account for the largest shares of total disbursed capital and current outstanding principal exposure?
-- >>> EXPLANATION: Aggregates product volumes from vw_product_risk_performance and computes portfolio-level percentage shares and exposure rank via window functions.
-- >>> EXPECTED_INTERPRETATION: SMB Working Capital leads disbursed volume due to large ticket sizes, while Auto Finance and SMB Working Capital lead remaining outstanding principal.
SELECT
    product_name,
    product_category,
    is_secured,
    total_loans,
    total_disbursed,
    ROUND(total_disbursed / SUM(total_disbursed) OVER () * 100, 2)                     AS share_of_disbursed_pct,
    outstanding_principal,
    ROUND(outstanding_principal / SUM(outstanding_principal) OVER () * 100, 2)         AS share_of_outstanding_pct,
    avg_loan_amount,
    weighted_avg_interest_rate,
    RANK() OVER (ORDER BY outstanding_principal DESC)                                  AS exposure_rank
FROM vw_product_risk_performance
ORDER BY exposure_rank;

-- >>> QUERY_ID: Q08
-- >>> TITLE: Outstanding Principal & Yield Profile by Region and Housing Status
-- >>> BUSINESS_QUESTION: How is remaining credit exposure distributed across geographic regions and borrower housing status?
-- >>> EXPLANATION: Computes regional/housing exposure, share of open principal, WAIR, and default rate using multi-column grouping and window share calculations.
-- >>> EXPECTED_INTERPRETATION: Renters typically carry higher default rates and APRs than homeowners/mortgage holders across every region, with the South holding the largest regional book.
SELECT
    region,
    housing_status,
    COUNT(*)                                                                           AS total_loans,
    SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END)  AS outstanding_principal,
    ROUND(
        SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END)) OVER (), 0) * 100, 2
    )                                                                                  AS portfolio_exposure_share_pct,
    ROUND(SUM(principal_amount * interest_rate) / NULLIF(SUM(principal_amount), 0), 2) AS wair_pct,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                    AS default_rate_pct
FROM vw_loan_portfolio_snapshot
GROUP BY region, housing_status
ORDER BY region, outstanding_principal DESC;

-- >>> QUERY_ID: Q09
-- >>> TITLE: Top 20 Highest-Exposure Borrowers (Single-Name Concentration Risk)
-- >>> BUSINESS_QUESTION: Who are the top 20 borrowers by consolidated outstanding principal, and what portion of total open portfolio capital do they represent?
-- >>> EXPLANATION: Uses vw_customer_risk_profile with a scalar subquery for total portfolio outstanding principal, DENSE_RANK(), and a running cumulative concentration total.
-- >>> EXPECTED_INTERPRETATION: Evaluates single-name concentration risk; granular retail/SMB books should keep top-20 borrower exposure well under 2% of total open principal.
WITH ranked_borrowers AS (
    SELECT
        customer_id,
        region,
        employment_category,
        income_category,
        total_loans,
        total_borrowed,
        total_outstanding_principal,
        avg_credit_score,
        max_dpd,
        has_any_default,
        DENSE_RANK() OVER (ORDER BY total_outstanding_principal DESC) AS exposure_rank
    FROM vw_customer_risk_profile
    WHERE total_outstanding_principal > 0
)
SELECT
    exposure_rank,
    customer_id,
    region,
    employment_category,
    total_loans,
    total_outstanding_principal,
    ROUND(
        total_outstanding_principal
        / NULLIF((SELECT SUM(outstanding_principal) FROM vw_loan_portfolio_snapshot WHERE derived_status <> 'Paid Off'), 0) * 100, 4
    ) AS pct_of_open_portfolio,
    ROUND(
        SUM(total_outstanding_principal) OVER (ORDER BY exposure_rank, customer_id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
        / NULLIF((SELECT SUM(outstanding_principal) FROM vw_loan_portfolio_snapshot WHERE derived_status <> 'Paid Off'), 0) * 100, 4
    ) AS cumulative_pct_of_portfolio,
    avg_credit_score,
    max_dpd,
    has_any_default
FROM ranked_borrowers
WHERE exposure_rank <= 20
ORDER BY exposure_rank, customer_id;

-- >>> QUERY_ID: Q10
-- >>> TITLE: Loan Size Quartile Risk Analysis Within Each Product
-- >>> BUSINESS_QUESTION: Within each loan product, do larger loan tickets default at higher or lower rates than smaller tickets?
-- >>> EXPLANATION: Applies NTILE(4) partitioned by product_name ordered by principal_amount to segment every product into four equal-count ticket-size quartiles.
-- >>> EXPECTED_INTERPRETATION: Tests whether larger tickets carry adverse selection or reflect higher-income/stronger-credit borrowers depending on the product line.
WITH quartiled AS (
    SELECT
        product_name,
        principal_amount,
        outstanding_principal,
        credit_score,
        is_default,
        NTILE(4) OVER (PARTITION BY product_name ORDER BY principal_amount) AS size_quartile
    FROM vw_loan_portfolio_snapshot
)
SELECT
    product_name,
    size_quartile,
    COUNT(*)                                                        AS loans,
    MIN(principal_amount)                                           AS min_ticket,
    MAX(principal_amount)                                           AS max_ticket,
    ROUND(AVG(credit_score), 1)                                     AS avg_credit_score,
    SUM(outstanding_principal)                                      AS outstanding_principal,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2) AS default_rate_pct
FROM quartiled
GROUP BY product_name, size_quartile
ORDER BY product_name, size_quartile;

-- >>> QUERY_ID: Q11
-- >>> TITLE: Executive Portfolio Repayment & Collection Efficiency Scorecard
-- >>> BUSINESS_QUESTION: How much principal, interest, fees, and recoveries have been collected to date, and what is the overall repayment collection efficiency?
-- >>> EXPLANATION: Aggregates portfolio-wide scheduled obligations, effective regular collections, total repayments, on-time rate, and overdue installment rate from vw_loan_portfolio_snapshot.
-- >>> EXPECTED_INTERPRETATION: Provides the single audited portfolio collection baseline (~90.2% collection efficiency, ~75.7% on-time installment rate, ~$121.9M total cash collected).
SELECT
    COUNT(*)                                                                            AS total_disbursed_loans,
    SUM(principal_amount)                                                               AS total_disbursed_principal,
    SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END)   AS total_outstanding_principal,
    SUM(total_amount_paid)                                                              AS total_repayments_collected,
    SUM(total_principal_paid)                                                           AS total_principal_collected,
    SUM(total_interest_paid)                                                            AS total_interest_collected,
    SUM(total_late_fees_paid)                                                           AS total_late_fees_collected,
    SUM(recovery_amount_paid)                                                           AS total_recoveries_collected,
    SUM(scheduled_total_due)                                                            AS total_scheduled_due_to_date,
    SUM(effective_collected_due)                                                        AS effective_regular_collected,
    ROUND(SUM(effective_collected_due) / NULLIF(SUM(scheduled_total_due), 0) * 100, 2)  AS collection_efficiency_pct,
    ROUND(SUM(on_time_installments)::NUMERIC / NULLIF(SUM(installments_due_count), 0) * 100, 2) AS on_time_installment_rate_pct,
    ROUND(SUM(missed_installments_count)::NUMERIC / NULLIF(SUM(installments_due_count), 0) * 100, 2) AS overdue_installment_rate_pct
FROM vw_loan_portfolio_snapshot;

-- >>> QUERY_ID: Q12
-- >>> TITLE: 24-Month Repayment Collection Trend, Running Cash Collected & MoM Velocity
-- >>> BUSINESS_QUESTION: How have monthly scheduled collections, actual cash receipts, and next-month collection trajectories evolved over the 24-month observation window?
-- >>> EXPLANATION: Queries vw_repayment_collection_monthly using running cumulative SUM(), LAG() for MoM cash growth, and LEAD() to inspect forward collection efficiency shifts.
-- >>> EXPECTED_INTERPRETATION: Cash collections scale rapidly through mid-2025 as originations ramp; collection ratio dips modestly as Q3-Q4 2024 cohorts enter peak delinquency seasoning.
SELECT
    calendar_month,
    installments_due,
    total_scheduled_due,
    total_cash_collected,
    regular_installment_collected,
    prepayments_collected,
    recoveries_collected,
    cash_collection_ratio_pct,
    SUM(total_cash_collected) OVER (ORDER BY calendar_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS running_total_collected,
    ROUND(
        (total_cash_collected - LAG(total_cash_collected) OVER (ORDER BY calendar_month))
        / NULLIF(LAG(total_cash_collected) OVER (ORDER BY calendar_month), 0) * 100, 2
    ) AS mom_cash_growth_pct,
    LEAD(cash_collection_ratio_pct) OVER (ORDER BY calendar_month) AS next_month_collection_ratio_pct
FROM vw_repayment_collection_monthly
ORDER BY calendar_month;

-- >>> QUERY_ID: Q13
-- >>> TITLE: Repayment Collection Efficiency & On-Time Payment Rate by Loan Product
-- >>> BUSINESS_QUESTION: Which loan products demonstrate the strongest and weakest installment collection discipline?
-- >>> EXPLANATION: Computes cohort-matched collection efficiency, on-time payment percentage, overdue installment percentage, and average days late per product.
-- >>> EXPECTED_INTERPRETATION: Secured Auto Finance and Home Improvement achieve the highest collection efficiency (~93%+), while SMB Working Capital and Personal Unsecured lag.
SELECT
    product_name,
    COUNT(*)                                                                           AS total_loans,
    SUM(installments_due_count)                                                        AS total_installments_due,
    SUM(scheduled_total_due)                                                           AS scheduled_due_usd,
    SUM(effective_collected_due)                                                       AS regular_collected_usd,
    ROUND(SUM(effective_collected_due) / NULLIF(SUM(scheduled_total_due), 0) * 100, 2) AS collection_efficiency_pct,
    ROUND(SUM(on_time_installments)::NUMERIC / NULLIF(SUM(installments_due_count), 0) * 100, 2) AS on_time_rate_pct,
    ROUND(SUM(missed_installments_count)::NUMERIC / NULLIF(SUM(installments_due_count), 0) * 100, 2) AS overdue_installment_pct,
    ROUND(AVG(avg_days_late), 2)                                                       AS mean_days_late
FROM vw_loan_portfolio_snapshot
GROUP BY product_name
ORDER BY collection_efficiency_pct DESC;

-- >>> QUERY_ID: Q14
-- >>> TITLE: Payment Transaction Breakdown by Payment Type & Payment Channel
-- >>> BUSINESS_QUESTION: How do repayment cash flows split across Scheduled, Late, Partial, Prepayment, and Recovery transactions and across digital vs. collections channels?
-- >>> EXPLANATION: Groups raw cleaned repayments by payment_type and payment_channel with window percentage-of-total calculations.
-- >>> EXPECTED_INTERPRETATION: Auto-Debit ACH accounts for the largest share of on-time scheduled collections, whereas manual channels show higher late/partial frequency.
SELECT
    payment_type,
    payment_channel,
    COUNT(*)                                                                   AS txn_count,
    SUM(amount_paid)                                                           AS total_amount_paid,
    ROUND(SUM(amount_paid) / SUM(SUM(amount_paid)) OVER () * 100, 2)           AS share_of_total_cash_pct,
    SUM(principal_paid)                                                        AS principal_paid,
    SUM(interest_paid)                                                         AS interest_paid,
    SUM(late_fee_paid)                                                         AS late_fee_paid,
    ROUND(AVG(days_late)::NUMERIC, 2)                                          AS avg_days_late
FROM repayments
WHERE payment_date <= DATE '2025-12-31'
GROUP BY payment_type, payment_channel
ORDER BY total_amount_paid DESC;

-- >>> QUERY_ID: Q15
-- >>> TITLE: Monthly Payment Delay Severity & Late-Fee Trend
-- >>> BUSINESS_QUESTION: Is borrower payment tardiness (share of late/partial payments and average days late) worsening over time?
-- >>> EXPLANATION: Aggregates installment repayments by payment month, separating on-time vs. late/partial transactions and computing a 3-month rolling average of late payment share.
-- >>> EXPECTED_INTERPRETATION: Tracks early-warning payment friction across the 24-month timeline to detect deterioration prior to 90+ DPD default migration.
WITH monthly_lateness AS (
    SELECT
        TO_CHAR(payment_date, 'YYYY-MM')                                        AS payment_month,
        COUNT(*)                                                                AS installment_payments,
        COUNT(*) FILTER (WHERE payment_type IN ('Late', 'Partial'))             AS late_or_partial_count,
        ROUND(COUNT(*) FILTER (WHERE payment_type IN ('Late', 'Partial'))::NUMERIC
              / NULLIF(COUNT(*), 0) * 100, 2)                                   AS late_or_partial_pct,
        ROUND(AVG(days_late)::NUMERIC, 2)                                       AS avg_days_late,
        SUM(late_fee_paid)                                                      AS late_fees_usd
    FROM repayments
    WHERE payment_date <= DATE '2025-12-31'
      AND payment_type IN ('Scheduled', 'Late', 'Partial')
    GROUP BY 1
)
SELECT
    payment_month,
    installment_payments,
    late_or_partial_count,
    late_or_partial_pct,
    ROUND(AVG(late_or_partial_pct) OVER (ORDER BY payment_month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS rolling_3m_late_pct,
    avg_days_late,
    late_fees_usd
FROM monthly_lateness
ORDER BY payment_month;

-- >>> QUERY_ID: Q16
-- >>> TITLE: Voluntary Prepayment Profile by Credit Tier & Product
-- >>> BUSINESS_QUESTION: Which borrower segments voluntarily prepay loans ahead of maturity, potentially compressing portfolio interest yield (prepayment risk)?
-- >>> EXPLANATION: Uses an EXISTS subquery on repayments (payment_type = 'Prepayment') joined to vw_loan_portfolio_snapshot to measure prepayment incidence by credit tier.
-- >>> EXPECTED_INTERPRETATION: Super-Prime and Prime borrowers exhibit substantially higher voluntary prepayment rates, creating adverse retention dynamics for interest yield.
SELECT
    s.credit_tier,
    COUNT(*)                                                                    AS total_loans,
    COUNT(*) FILTER (
        WHERE EXISTS (
            SELECT 1 FROM repayments r
            WHERE r.loan_id = s.loan_id AND r.payment_type = 'Prepayment'
        )
    )                                                                           AS prepaid_loans,
    ROUND(
        COUNT(*) FILTER (
            WHERE EXISTS (
                SELECT 1 FROM repayments r
                WHERE r.loan_id = s.loan_id AND r.payment_type = 'Prepayment'
            )
        )::NUMERIC / NULLIF(COUNT(*), 0) * 100, 2
    )                                                                           AS prepayment_rate_pct,
    ROUND(AVG(s.interest_rate), 2)                                              AS avg_apr,
    ROUND(AVG(s.principal_amount), 2)                                           AS avg_loan_size
FROM vw_loan_portfolio_snapshot s
GROUP BY s.credit_tier
ORDER BY prepayment_rate_pct DESC;

-- >>> QUERY_ID: Q17
-- >>> TITLE: Portfolio Delinquency Bucket Distribution (DPD Roll-Up as of 2025-12-31)
-- >>> BUSINESS_QUESTION: How are all 10,000 disbursed loans and open principal balances distributed across Paid Off, Current, 1–29, 30–59, 60–89, and 90+ DPD buckets?
-- >>> EXPLANATION: Aggregates mutually exclusive delinquency buckets from vw_loan_portfolio_snapshot with ordered CASE sorting and open-balance share via window function.
-- >>> EXPECTED_INTERPRETATION: Provides the complete credit-quality waterfall for risk committee reporting and allowance/provisioning estimation.
WITH bucket_summary AS (
    SELECT
        delinquency_bucket,
        CASE delinquency_bucket
            WHEN 'Paid Off'          THEN 1
            WHEN 'Current (0 DPD)'   THEN 2
            WHEN '1-29 DPD'          THEN 3
            WHEN '30-59 DPD'         THEN 4
            WHEN '60-89 DPD'         THEN 5
            WHEN '90+ DPD (Default)' THEN 6
        END AS bucket_order,
        COUNT(*)                                         AS loan_count,
        SUM(principal_amount)                            AS original_disbursed_principal,
        SUM(outstanding_principal)                       AS outstanding_principal,
        ROUND(AVG(dpd)::NUMERIC, 1)                      AS avg_dpd,
        ROUND(AVG(credit_score)::NUMERIC, 0)             AS avg_credit_score
    FROM vw_loan_portfolio_snapshot
    GROUP BY delinquency_bucket
)
SELECT
    delinquency_bucket,
    loan_count,
    ROUND(loan_count::NUMERIC / SUM(loan_count) OVER () * 100, 2)                   AS share_of_loans_pct,
    original_disbursed_principal,
    outstanding_principal,
    ROUND(outstanding_principal / NULLIF(SUM(outstanding_principal) OVER (), 0) * 100, 2) AS share_of_open_principal_pct,
    avg_dpd,
    avg_credit_score
FROM bucket_summary
ORDER BY bucket_order;

-- >>> QUERY_ID: Q18
-- >>> TITLE: Portfolio at Risk (PAR 30, PAR 60, PAR 90) & Default Rate by Loan Product
-- >>> BUSINESS_QUESTION: Which loan products carry the highest Portfolio at Risk (PAR 30/60/90) ratios and defaulted dollar exposure?
-- >>> EXPLANATION: Pulls cumulative PAR 30/60/90 metrics from vw_product_risk_performance and ranks products by PAR 30 exposure ratio.
-- >>> EXPECTED_INTERPRETATION: SMB Working Capital and Debt Consolidation/Personal Unsecured show the highest PAR 30 and PAR 90 burdens, while Auto Finance and Home Improvement remain most resilient.
SELECT
    product_name,
    is_secured,
    total_loans,
    outstanding_principal,
    defaulted_loans,
    default_rate_pct,
    par30_pct,
    par60_pct,
    par90_pct,
    RANK() OVER (ORDER BY par30_pct DESC) AS par30_risk_rank
FROM vw_product_risk_performance
ORDER BY par30_risk_rank;

-- >>> QUERY_ID: Q19
-- >>> TITLE: Default Rate & PAR 30/60/90 Across Credit Tiers and 50-Point Score Bands
-- >>> BUSINESS_QUESTION: How steeply do default rates and PAR 30/60/90 escalate across granular credit score intervals?
-- >>> EXPLANATION: Bins credit_score into 50-point bands via CASE WHEN alongside credit_tier, calculating count default rate and open-balance PAR ratios.
-- >>> EXPECTED_INTERPRETATION: Confirms sharp nonlinear risk inflection below score 650, with Subprime (<580) experiencing ~10x higher default incidence than Super-Prime (740+).
SELECT
    CASE
        WHEN credit_score < 550 THEN '1. <550 (Deep Subprime)'
        WHEN credit_score < 580 THEN '2. 550-579 (Subprime)'
        WHEN credit_score < 620 THEN '3. 580-619 (Lower Near-Prime)'
        WHEN credit_score < 660 THEN '4. 620-659 (Upper Near-Prime)'
        WHEN credit_score < 700 THEN '5. 660-699 (Lower Prime)'
        WHEN credit_score < 740 THEN '6. 700-739 (Upper Prime)'
        WHEN credit_score < 780 THEN '7. 740-779 (Super-Prime)'
        ELSE '8. 780+ (Exceptional)'
    END                                                                                AS score_band,
    COUNT(*)                                                                           AS total_loans,
    SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END)  AS outstanding_principal,
    SUM(CASE WHEN is_default THEN 1 ELSE 0 END)                                        AS defaulted_loans,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                    AS default_rate_pct,
    ROUND(
        SUM(CASE WHEN is_par30 THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                                  AS par30_pct,
    ROUND(
        SUM(CASE WHEN is_par90 THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                                  AS par90_pct,
    ROUND(AVG(interest_rate), 2)                                                       AS avg_apr
FROM vw_loan_portfolio_snapshot
GROUP BY 1
ORDER BY 1;

-- >>> QUERY_ID: Q20
-- >>> TITLE: Loan Tenure vs. Delinquency & Default Rate (Portfolio & Product-Controlled)
-- >>> BUSINESS_QUESTION: Does longer loan tenure correlate with elevated delinquency and default rates, both across the whole portfolio and within individual loan products?
-- >>> EXPLANATION: Calculates tenure-level default rate, PAR 30, and PAR 90 across all loans and compares each product-tenure cell against the product baseline using a window average.
-- >>> EXPECTED_INTERPRETATION: PAR 30 climbs steadily from 12m to 60m; controlling for product mix reveals an even stronger monotonic relationship since 12m loans concentrate in higher-risk Personal/SMB products.
WITH prod_tenure AS (
    SELECT
        product_name,
        tenure_months,
        COUNT(*)                                                                          AS loans,
        SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END) AS outstanding_principal,
        ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                   AS default_rate_pct,
        ROUND(
            SUM(CASE WHEN is_par30 THEN outstanding_principal ELSE 0 END)
            / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
        )                                                                                 AS par30_pct
    FROM vw_loan_portfolio_snapshot
    GROUP BY product_name, tenure_months
)
SELECT
    product_name,
    tenure_months,
    loans,
    outstanding_principal,
    default_rate_pct,
    par30_pct,
    ROUND(default_rate_pct - AVG(default_rate_pct) OVER (PARTITION BY product_name), 2)   AS delta_vs_product_mean_pp
FROM prod_tenure
ORDER BY product_name, tenure_months;

-- >>> QUERY_ID: Q21
-- >>> TITLE: Early Payment Default (EPD — First Missed Payment in MOB 1–3) by Origination Quarter
-- >>> BUSINESS_QUESTION: Which origination quarters and products experienced elevated Early Payment Default (defaulting loans whose first missed installment occurred within the first 3 months)?
-- >>> EXPLANATION: Identifies each defaulted loan's first unpaid installment_number via CTE joins between repayment_schedule and repayments, flagging MOB 1-3 onset as Early Payment Default.
-- >>> EXPECTED_INTERPRETATION: Elevated EPD in Q3-Q4 2024 signals underwriting/verification weakness or first-payment stress rather than gradual macroeconomic erosion.
WITH first_missed AS (
    SELECT
        s.loan_id,
        MIN(s.installment_number) AS first_missed_mob
    FROM repayment_schedule s
    LEFT JOIN (
        SELECT schedule_id, SUM(principal_paid + interest_paid) AS paid_amt
        FROM repayments
        WHERE payment_date <= DATE '2025-12-31' AND payment_type <> 'Recovery' AND schedule_id IS NOT NULL
        GROUP BY schedule_id
    ) p ON p.schedule_id = s.schedule_id
    WHERE s.due_date <= DATE '2025-12-31'
      AND COALESCE(p.paid_amt, 0) < (s.total_due - 0.05)
    GROUP BY s.loan_id
)
SELECT
    TO_CHAR(snap.disbursement_date, 'YYYY-"Q"Q')                                        AS origination_quarter,
    COUNT(*)                                                                            AS total_loans,
    COUNT(*) FILTER (WHERE snap.is_default)                                             AS total_defaults,
    COUNT(*) FILTER (WHERE snap.is_default AND fm.first_missed_mob <= 3)                AS epd_mob1_3_defaults,
    ROUND(COUNT(*) FILTER (WHERE snap.is_default AND fm.first_missed_mob <= 3)::NUMERIC
          / NULLIF(COUNT(*), 0) * 100, 2)                                               AS epd_rate_pct,
    ROUND(COUNT(*) FILTER (WHERE snap.is_default AND fm.first_missed_mob <= 3)::NUMERIC
          / NULLIF(COUNT(*) FILTER (WHERE snap.is_default), 0) * 100, 2)                AS epd_share_of_defaults_pct
FROM vw_loan_portfolio_snapshot snap
LEFT JOIN first_missed fm ON fm.loan_id = snap.loan_id
GROUP BY 1
ORDER BY 1;

-- >>> QUERY_ID: Q22
-- >>> TITLE: Post-Default Recovery Rate & Net Exposure at Risk (Secured vs. Unsecured)
-- >>> BUSINESS_QUESTION: How effectively do post-default collections recover Exposure at Default (EAD) across secured vs. unsecured products?
-- >>> EXPLANATION: Aggregates EAD, collections recoveries, net remaining unpaid default principal, and recovery rate across each loan product and collateral class.
-- >>> EXPECTED_INTERPRETATION: Secured Auto Finance and Home Improvement deliver significantly higher recovery rates (~42–55%) than unsecured Personal, Debt Consolidation, and SMB loans (~16–24%).
SELECT
    CASE WHEN is_secured THEN 'Secured / Property-Linked' ELSE 'Unsecured' END AS collateral_class,
    product_name,
    defaulted_loans,
    total_ead,
    total_recoveries,
    ROUND(total_ead - total_recoveries, 2)                                     AS net_unrecovered_ead,
    recovery_rate_pct,
    ROUND(100.0 - COALESCE(recovery_rate_pct, 0), 2)                           AS implied_unrecovered_severity_pct
FROM vw_product_risk_performance
ORDER BY is_secured DESC, recovery_rate_pct DESC;

-- >>> QUERY_ID: Q23
-- >>> TITLE: Debt-to-Income (DTI) Stress Matrix Stratified by Credit Tier
-- >>> BUSINESS_QUESTION: Does high borrower Debt-to-Income (>40%) amplify default risk even within Prime and Near-Prime credit tiers?
-- >>> EXPLANATION: Cross-tabulates credit_tier with DTI bands using CASE WHEN, computing loan counts, open exposure, default rate, and PAR 30.
-- >>> EXPECTED_INTERPRETATION: Reveals compounding risk: Prime borrowers with DTI > 45% exhibit default rates approaching Near-Prime averages, supporting strict DTI caps.
SELECT
    credit_tier,
    CASE
        WHEN dti_ratio < 25 THEN '1. Low DTI (<25%)'
        WHEN dti_ratio < 35 THEN '2. Moderate DTI (25-34.9%)'
        WHEN dti_ratio < 45 THEN '3. Elevated DTI (35-44.9%)'
        ELSE '4. High Stress DTI (45%+)'
    END                                                                                AS dti_band,
    COUNT(*)                                                                           AS total_loans,
    SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END)  AS outstanding_principal,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                    AS default_rate_pct,
    ROUND(
        SUM(CASE WHEN is_par30 THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                                  AS par30_pct
FROM vw_loan_portfolio_snapshot
GROUP BY credit_tier, 2
ORDER BY
    CASE credit_tier WHEN 'Subprime' THEN 1 WHEN 'Near-Prime' THEN 2 WHEN 'Prime' THEN 3 ELSE 4 END,
    2;

-- >>> QUERY_ID: Q24
-- >>> TITLE: Monthly Origination Vintage Matrix (Cumulative Default Rate at MOB 3, 6, 9, 12, 18)
-- >>> BUSINESS_QUESTION: How do monthly origination vintages compare at equal Months-on-Book (MOB) milestones without right-censoring distortion?
-- >>> EXPLANATION: Pivots vw_vintage_mob_performance using conditional MAX(CASE WHEN mob = ...) across standardized MOB checkpoints (3, 6, 9, 12, 15, 18).
-- >>> EXPECTED_INTERPRETATION: Allows apples-to-apples cohort comparison; Q3-Q4 2024 cohorts display higher MOB-6 and MOB-12 cumulative default curves than H1 2024 and H1 2025 cohorts.
SELECT
    origination_month,
    MAX(cohort_loans)                                                     AS cohort_loans,
    MAX(cohort_disbursed_principal)                                       AS cohort_disbursed_usd,
    MAX(mob)                                                              AS max_observed_mob,
    MAX(CASE WHEN mob = 3  THEN cum_default_rate_pct END)                 AS mob_03_default_pct,
    MAX(CASE WHEN mob = 6  THEN cum_default_rate_pct END)                 AS mob_06_default_pct,
    MAX(CASE WHEN mob = 9  THEN cum_default_rate_pct END)                 AS mob_09_default_pct,
    MAX(CASE WHEN mob = 12 THEN cum_default_rate_pct END)                 AS mob_12_default_pct,
    MAX(CASE WHEN mob = 15 THEN cum_default_rate_pct END)                 AS mob_15_default_pct,
    MAX(CASE WHEN mob = 18 THEN cum_default_rate_pct END)                 AS mob_18_default_pct
FROM vw_vintage_mob_performance
GROUP BY origination_month
ORDER BY origination_month;

-- >>> QUERY_ID: Q25
-- >>> TITLE: Underwriting Regime Comparison — H1 2024 vs. H2 2024 vs. H1 2025 Cohorts
-- >>> BUSINESS_QUESTION: How did credit quality, pricing, and standardized MOB-6 default rates shift across the three half-year origination regimes?
-- >>> EXPLANATION: Joins snapshot loan attributes with MOB-6 vintage outcomes to compare credit score intake, DTI, and equal-seasoning (MOB 6) default rates across H1 2024, H2 2024, and H1 2025.
-- >>> EXPECTED_INTERPRETATION: Isolates true origination quality deterioration during H2 2024 (higher MOB-6 default rate despite identical 6-month seasoning) and confirms recovery in H1 2025.
WITH regime_loans AS (
    SELECT
        CASE
            WHEN disbursement_date < DATE '2024-07-01' THEN '1. H1 2024 (Baseline)'
            WHEN disbursement_date < DATE '2025-01-01' THEN '2. H2 2024 (Expansion / Loosened)'
            ELSE '3. H1 2025 (Tightened)'
        END AS origination_regime,
        origination_month,
        principal_amount,
        credit_score,
        dti_ratio,
        interest_rate,
        is_default,
        is_par30,
        outstanding_principal,
        derived_status
    FROM vw_loan_portfolio_snapshot
),
mob6_regime AS (
    SELECT
        CASE
            WHEN origination_month_date < DATE '2024-07-01' THEN '1. H1 2024 (Baseline)'
            WHEN origination_month_date < DATE '2025-01-01' THEN '2. H2 2024 (Expansion / Loosened)'
            ELSE '3. H1 2025 (Tightened)'
        END AS origination_regime,
        ROUND(SUM(cum_defaulted_loans)::NUMERIC / NULLIF(SUM(cohort_loans), 0) * 100, 2) AS standardized_mob6_default_pct
    FROM vw_vintage_mob_performance
    WHERE mob = 6
    GROUP BY 1
)
SELECT
    rl.origination_regime,
    COUNT(*)                                                                           AS loans_disbursed,
    SUM(rl.principal_amount)                                                           AS total_disbursed,
    ROUND(AVG(rl.credit_score), 1)                                                     AS avg_credit_score,
    ROUND(AVG(rl.dti_ratio), 2)                                                        AS avg_dti_pct,
    ROUND(AVG(rl.interest_rate), 2)                                                    AS avg_apr,
    m6.standardized_mob6_default_pct,
    ROUND(AVG(CASE WHEN rl.is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                 AS cumulative_asof_default_pct,
    ROUND(
        SUM(CASE WHEN rl.is_par30 THEN rl.outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN rl.derived_status <> 'Paid Off' THEN rl.outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                                  AS current_par30_pct
FROM regime_loans rl
LEFT JOIN mob6_regime m6 ON m6.origination_regime = rl.origination_regime
GROUP BY rl.origination_regime, m6.standardized_mob6_default_pct
ORDER BY rl.origination_regime;

-- >>> QUERY_ID: Q26
-- >>> TITLE: Loan Ageing Analysis Across Months-on-Book (MOB) Seasoning Bands
-- >>> BUSINESS_QUESTION: How do outstanding principal paydown, delinquency buckets, and cumulative default rates evolve as loans season from 6 months to 24 months on book?
-- >>> EXPLANATION: Groups disbursed loans into four MOB ageing bands as of 2025-12-31, tracking principal paydown percentage, paid-off rate, and default incidence.
-- >>> EXPECTED_INTERPRETATION: Seasoned loans (13–24 MOB) show substantially higher principal amortization and payoff shares alongside matured cumulative default rates.
SELECT
    CASE
        WHEN months_on_book <= 9  THEN '1. 6-9 MOB (Early Seasoning)'
        WHEN months_on_book <= 12 THEN '2. 10-12 MOB (Mid Seasoning)'
        WHEN months_on_book <= 18 THEN '3. 13-18 MOB (Mature)'
        ELSE '4. 19-24 MOB (Highly Seasoned)'
    END                                                                                AS ageing_band,
    COUNT(*)                                                                           AS total_loans,
    SUM(principal_amount)                                                              AS original_principal,
    SUM(outstanding_principal)                                                         AS outstanding_principal,
    ROUND((1.0 - SUM(outstanding_principal) / NULLIF(SUM(principal_amount), 0)) * 100, 2) AS principal_paydown_pct,
    ROUND(AVG(CASE WHEN derived_status = 'Paid Off' THEN 1.0 ELSE 0.0 END) * 100, 2)   AS paid_off_rate_pct,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                    AS cumulative_default_rate_pct,
    ROUND(
        SUM(CASE WHEN is_par30 THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                                  AS par30_pct
FROM vw_loan_portfolio_snapshot
GROUP BY 1
ORDER BY 1;

-- >>> QUERY_ID: Q27
-- >>> TITLE: Time-to-Default Hazard Curve (Installment Number of First Missed Payment)
-- >>> BUSINESS_QUESTION: At which installment number (Months on Book) do defaulted loans first stop paying, and by what MOB have 75% of all defaults initiated?
-- >>> EXPLANATION: Uses a CTE to find the first unpaid installment_number per defaulted loan, then applies window cumulative sums to build the empirical default-onset hazard curve.
-- >>> EXPECTED_INTERPRETATION: Majority of defaults initiate between MOB 2 and MOB 10, identifying the critical window for proactive payment reminders and early-stage collections outreach.
WITH first_missed_default AS (
    SELECT
        snap.loan_id,
        MIN(s.installment_number) AS onset_mob
    FROM vw_loan_portfolio_snapshot snap
    JOIN repayment_schedule s ON s.loan_id = snap.loan_id AND s.due_date <= DATE '2025-12-31'
    LEFT JOIN (
        SELECT schedule_id, SUM(principal_paid + interest_paid) AS paid_amt
        FROM repayments
        WHERE payment_date <= DATE '2025-12-31' AND payment_type <> 'Recovery' AND schedule_id IS NOT NULL
        GROUP BY schedule_id
    ) p ON p.schedule_id = s.schedule_id
    WHERE snap.is_default
      AND COALESCE(p.paid_amt, 0) < (s.total_due - 0.05)
    GROUP BY snap.loan_id
),
mob_counts AS (
    SELECT onset_mob, COUNT(*) AS defaulted_loans
    FROM first_missed_default
    GROUP BY onset_mob
)
SELECT
    onset_mob,
    defaulted_loans,
    ROUND(defaulted_loans::NUMERIC / SUM(defaulted_loans) OVER () * 100, 2) AS share_of_defaults_pct,
    SUM(defaulted_loans) OVER (ORDER BY onset_mob ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_defaults,
    ROUND(
        SUM(defaulted_loans) OVER (ORDER BY onset_mob ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)::NUMERIC
        / SUM(defaulted_loans) OVER () * 100, 2
    ) AS cumulative_share_pct
FROM mob_counts
ORDER BY onset_mob;

-- >>> QUERY_ID: Q28
-- >>> TITLE: Monthly Cohort Amortization Pace & Collection Retention
-- >>> BUSINESS_QUESTION: How rapidly is each monthly origination cohort amortizing principal and maintaining collection efficiency?
-- >>> EXPLANATION: Aggregates principal paydown %, collection efficiency, and MoM paydown difference using LAG() across all 18 origination months.
-- >>> EXPECTED_INTERPRETATION: Older cohorts (Jan-Jun 2024) have repaid ~55-65% of original principal, whereas recent cohorts (Apr-Jun 2025) remain >80% outstanding.
WITH cohort_amort AS (
    SELECT
        origination_month,
        COUNT(*)                                                                           AS cohort_loans,
        SUM(principal_amount)                                                              AS disbursed_usd,
        SUM(outstanding_principal)                                                         AS outstanding_usd,
        ROUND((1.0 - SUM(outstanding_principal) / NULLIF(SUM(principal_amount), 0)) * 100, 2) AS principal_paid_down_pct,
        ROUND(SUM(effective_collected_due) / NULLIF(SUM(scheduled_total_due), 0) * 100, 2) AS collection_efficiency_pct,
        ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                    AS default_rate_pct
    FROM vw_loan_portfolio_snapshot
    GROUP BY origination_month
)
SELECT
    origination_month,
    cohort_loans,
    disbursed_usd,
    outstanding_usd,
    principal_paid_down_pct,
    ROUND(principal_paid_down_pct - LAG(principal_paid_down_pct) OVER (ORDER BY origination_month), 2) AS mom_paydown_delta_pp,
    collection_efficiency_pct,
    default_rate_pct
FROM cohort_amort
ORDER BY origination_month;

-- >>> QUERY_ID: Q29
-- >>> TITLE: Origination Quarter Net Economics — Interest & Fee Income vs. Defaulted EAD
-- >>> BUSINESS_QUESTION: For each origination quarter, how does cumulative realized interest and fee revenue compare against unrecovered defaulted principal?
-- >>> EXPLANATION: Computes realized revenue (interest + origination fees + late fees) alongside defaulted EAD, recoveries, and net revenue-to-unrecovered-EAD coverage ratio.
-- >>> EXPECTED_INTERPRETATION: Quantifies cohort profitability resilience and highlights quarters where elevated credit losses compress net lending margin.
SELECT
    TO_CHAR(disbursement_date, 'YYYY-"Q"Q')                                AS origination_quarter,
    COUNT(*)                                                               AS loans,
    SUM(principal_amount)                                                  AS total_disbursed,
    SUM(total_interest_paid + origination_fee + total_late_fees_paid)      AS gross_revenue_collected,
    SUM(ead_amount)                                                        AS total_defaulted_ead,
    SUM(recovery_amount_paid)                                              AS total_recoveries,
    ROUND(SUM(ead_amount - recovery_amount_paid), 2)                       AS net_unrecovered_ead,
    ROUND(
        SUM(total_interest_paid + origination_fee + total_late_fees_paid)
        / NULLIF(SUM(ead_amount - recovery_amount_paid), 0), 2
    )                                                                      AS revenue_to_net_loss_exposure_x
FROM vw_loan_portfolio_snapshot
GROUP BY 1
ORDER BY 1;

-- >>> QUERY_ID: Q30
-- >>> TITLE: Borrower Risk Segmentation by Employment Category & Income Bracket
-- >>> BUSINESS_QUESTION: Which employment categories and income brackets drive elevated default rates and PAR 30 exposure?
-- >>> EXPLANATION: Groups disbursed loans by employment_category and income_category, ranking risk across segments using DENSE_RANK().
-- >>> EXPECTED_INTERPRETATION: Unemployed/Transitional, Gig/Contract, and lower-income borrowers carry substantially higher default rates than Salaried Public Sector and Corporate segments.
WITH emp_seg AS (
    SELECT
        employment_category,
        COUNT(*)                                                                          AS total_loans,
        SUM(principal_amount)                                                             AS total_disbursed,
        SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END) AS outstanding_principal,
        ROUND(AVG(credit_score), 1)                                                       AS avg_credit_score,
        ROUND(AVG(annual_income), 0)                                                      AS avg_annual_income,
        ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                   AS default_rate_pct,
        ROUND(
            SUM(CASE WHEN is_par30 THEN outstanding_principal ELSE 0 END)
            / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
        )                                                                                 AS par30_pct
    FROM vw_loan_portfolio_snapshot
    GROUP BY employment_category
)
SELECT
    employment_category,
    total_loans,
    total_disbursed,
    outstanding_principal,
    avg_credit_score,
    avg_annual_income,
    default_rate_pct,
    par30_pct,
    DENSE_RANK() OVER (ORDER BY default_rate_pct DESC) AS risk_rank
FROM emp_seg
ORDER BY risk_rank;

-- >>> QUERY_ID: Q31
-- >>> TITLE: High-Risk Micro-Segments Exceeding 1.5x Portfolio Average Default Rate
-- >>> BUSINESS_QUESTION: Which Credit Tier × Employment Category micro-segments exceed 1.5x the overall portfolio default rate and warrant tightened monitoring?
-- >>> EXPLANATION: Uses a scalar subquery inside HAVING to isolate material segments (>= 30 loans) whose default rate exceeds 1.5x the portfolio-wide average default rate.
-- >>> EXPECTED_INTERPRETATION: Pinpoints exact borrower cohorts (e.g., Subprime/Near-Prime Gig, Small Business, and Transitional segments) requiring enhanced underwriting controls.
SELECT
    credit_tier,
    employment_category,
    COUNT(*)                                                                           AS loan_count,
    SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END)  AS outstanding_principal,
    SUM(CASE WHEN is_default THEN 1 ELSE 0 END)                                        AS defaulted_loans,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                    AS segment_default_rate_pct,
    ROUND(
        (AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END)
         / NULLIF((SELECT AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) FROM vw_loan_portfolio_snapshot), 0)), 2
    )                                                                                  AS relative_risk_multiple_x
FROM vw_loan_portfolio_snapshot
GROUP BY credit_tier, employment_category
HAVING COUNT(*) >= 30
   AND AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END)
       > 1.5 * (SELECT AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) FROM vw_loan_portfolio_snapshot)
ORDER BY segment_default_rate_pct DESC;

-- >>> QUERY_ID: Q32
-- >>> TITLE: Geographic Risk Concentration — Exposure Share vs. Defaulted Exposure Share
-- >>> BUSINESS_QUESTION: Is credit risk disproportionately concentrated in specific US regions or states relative to their share of portfolio exposure?
-- >>> EXPLANATION: Computes state-level open principal share, defaulted principal share, and a Risk Concentration Ratio (Default Share / Exposure Share) using window sums.
-- >>> EXPECTED_INTERPRETATION: Identifies states where defaulted exposure share materially outpaces portfolio footprint (ratio > 1.15x) for localized economic monitoring.
WITH state_risk AS (
    SELECT
        region,
        state,
        COUNT(*)                                                                          AS total_loans,
        SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END) AS open_principal,
        SUM(CASE WHEN is_par90 THEN outstanding_principal ELSE 0 END)                     AS defaulted_principal,
        ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                   AS default_rate_pct
    FROM vw_loan_portfolio_snapshot
    GROUP BY region, state
)
SELECT
    region,
    state,
    total_loans,
    open_principal,
    ROUND(open_principal / NULLIF(SUM(open_principal) OVER (), 0) * 100, 2)               AS exposure_share_pct,
    defaulted_principal,
    ROUND(defaulted_principal / NULLIF(SUM(defaulted_principal) OVER (), 0) * 100, 2)     AS default_exposure_share_pct,
    ROUND(
        (defaulted_principal / NULLIF(SUM(defaulted_principal) OVER (), 0))
        / NULLIF((open_principal / NULLIF(SUM(open_principal) OVER (), 0)), 0), 2
    )                                                                                     AS risk_concentration_index,
    default_rate_pct
FROM state_risk
ORDER BY risk_concentration_index DESC;

-- >>> QUERY_ID: Q33
-- >>> TITLE: Borrower Income Category & Age Band Default Stratification
-- >>> BUSINESS_QUESTION: How do default rates, average loan sizes, and PAR 30 vary across income categories and borrower age cohorts?
-- >>> EXPLANATION: Uses CASE WHEN age bracketing alongside canonical income_category to inspect affordability and lifecycle repayment stability.
-- >>> EXPECTED_INTERPRETATION: Lower-income brackets (<$35K, $35K-$60K) and younger borrowers (<30) exhibit higher delinquency due to thinner cash-flow buffers and lower credit scores.
SELECT
    income_category,
    CASE
        WHEN age < 30 THEN '1. 21-29'
        WHEN age < 40 THEN '2. 30-39'
        WHEN age < 50 THEN '3. 40-49'
        WHEN age < 60 THEN '4. 50-59'
        ELSE '5. 60+'
    END                                                                                AS age_band,
    COUNT(*)                                                                           AS total_loans,
    ROUND(AVG(principal_amount), 2)                                                    AS avg_loan_amount,
    ROUND(AVG(credit_score), 1)                                                        AS avg_credit_score,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                    AS default_rate_pct,
    ROUND(
        SUM(CASE WHEN is_par30 THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                                  AS par30_pct
FROM vw_loan_portfolio_snapshot
GROUP BY income_category, 2
ORDER BY
    CASE income_category
        WHEN 'Low (<$35K)' THEN 1
        WHEN 'Lower-Middle ($35K-$60K)' THEN 2
        WHEN 'Middle ($60K-$100K)' THEN 3
        WHEN 'Upper-Middle ($100K-$150K)' THEN 4
        ELSE 5
    END,
    2;

-- >>> QUERY_ID: Q34
-- >>> TITLE: Single-Loan vs. Multi-Loan Borrower Stacking & Contagion Analysis
-- >>> BUSINESS_QUESTION: Do borrowers holding multiple active or historical loans with CredScope exhibit higher combined exposure and default contagion than single-loan borrowers?
-- >>> EXPLANATION: Segments vw_customer_risk_profile by total_loans (1 vs. 2 vs. 3+) for borrowers with at least one disbursed loan.
-- >>> EXPECTED_INTERPRETATION: Quantifies loan-stacking exposure and evaluates whether multi-loan borrowers carry elevated probability of at least one defaulted facility.
SELECT
    CASE
        WHEN total_loans = 1 THEN '1 Loan'
        WHEN total_loans = 2 THEN '2 Loans'
        ELSE '3+ Loans'
    END                                                                         AS borrower_facility_count,
    COUNT(*)                                                                    AS unique_borrowers,
    SUM(total_loans)                                                            AS total_loans_held,
    SUM(total_outstanding_principal)                                            AS combined_outstanding_principal,
    ROUND(AVG(total_outstanding_principal), 2)                                  AS avg_exposure_per_borrower,
    ROUND(AVG(avg_credit_score), 1)                                             AS avg_credit_score,
    ROUND(AVG(CASE WHEN has_any_default THEN 1.0 ELSE 0.0 END) * 100, 2)        AS borrower_ever_default_pct
FROM vw_customer_risk_profile
WHERE total_loans >= 1
GROUP BY 1
ORDER BY 1;

-- >>> QUERY_ID: Q35
-- >>> TITLE: Monthly Interest Income, Origination Fees & Late Fees with Running Revenue
-- >>> BUSINESS_QUESTION: How have total lending revenues (interest collected, origination fees, and late fees) accumulated month-by-month over the 24-month period?
-- >>> EXPLANATION: Combines monthly origination fees from loans with monthly interest and late fees from repayments via FULL OUTER JOIN in a CTE, plus a cumulative running total window.
-- >>> EXPECTED_INTERPRETATION: Interest income becomes the dominant recurring revenue engine as the loan book matures, reaching >$25M cumulative interest collected through Dec 2025.
WITH orig_rev AS (
    SELECT
        TO_CHAR(disbursement_date, 'YYYY-MM') AS rev_month,
        SUM(origination_fee)                  AS origination_fees
    FROM loans
    GROUP BY 1
),
rep_rev AS (
    SELECT
        TO_CHAR(payment_date, 'YYYY-MM') AS rev_month,
        SUM(interest_paid)               AS interest_income,
        SUM(late_fee_paid)               AS late_fee_income
    FROM repayments
    WHERE payment_date <= DATE '2025-12-31'
    GROUP BY 1
),
combined AS (
    SELECT
        COALESCE(o.rev_month, r.rev_month)       AS rev_month,
        COALESCE(o.origination_fees, 0)::NUMERIC(14,2) AS origination_fees,
        COALESCE(r.interest_income, 0)::NUMERIC(14,2)  AS interest_income,
        COALESCE(r.late_fee_income, 0)::NUMERIC(14,2)  AS late_fee_income
    FROM orig_rev o
    FULL OUTER JOIN rep_rev r ON r.rev_month = o.rev_month
)
SELECT
    rev_month,
    origination_fees,
    interest_income,
    late_fee_income,
    (origination_fees + interest_income + late_fee_income) AS total_monthly_revenue,
    SUM(origination_fees + interest_income + late_fee_income)
        OVER (ORDER BY rev_month ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_total_revenue
FROM combined
ORDER BY rev_month;

-- >>> QUERY_ID: Q36
-- >>> TITLE: Risk-Adjusted Yield Proxy by Loan Product
-- >>> BUSINESS_QUESTION: Which loan products deliver the healthiest balance between contractual interest yield (WAIR), realized interest income, and net unrecovered credit exposure?
-- >>> EXPLANATION: Joins product-level revenue metrics with net unrecovered EAD (EAD minus Recoveries) and ranks products by realized net revenue spread per $100 disbursed.
-- >>> EXPECTED_INTERPRETATION: Highlights the classic lending trade-off: SMB Working Capital earns the highest gross APR (~15.8%), but collateralized Auto Finance and Home Improvement deliver far lower loss drag.
WITH prod_econ AS (
    SELECT
        product_name,
        total_loans,
        total_disbursed,
        outstanding_principal,
        weighted_avg_interest_rate,
        interest_income_collected,
        late_fee_income,
        total_ead,
        total_recoveries,
        ROUND(total_ead - total_recoveries, 2) AS net_unrecovered_ead,
        par90_pct,
        recovery_rate_pct
    FROM vw_product_risk_performance
)
SELECT
    product_name,
    total_disbursed,
    weighted_avg_interest_rate,
    interest_income_collected,
    net_unrecovered_ead,
    ROUND((interest_income_collected - net_unrecovered_ead) / NULLIF(total_disbursed, 0) * 100, 2) AS realized_net_spread_on_disbursed_pct,
    par90_pct,
    recovery_rate_pct,
    RANK() OVER (ORDER BY (interest_income_collected - net_unrecovered_ead) / NULLIF(total_disbursed, 0) DESC) AS risk_adjusted_rank
FROM prod_econ
ORDER BY risk_adjusted_rank;

-- >>> QUERY_ID: Q37
-- >>> TITLE: Risk-Based Pricing Effectiveness — APR Spread vs. Realized Default Step-Up
-- >>> BUSINESS_QUESTION: Does risk-based interest rate pricing adequately compensate for the steep step-up in realized default rates across credit tiers?
-- >>> EXPLANATION: Uses LAG() over ordered credit tiers (Super-Prime down to Subprime) to compare marginal APR pricing step-up (pp) against marginal realized default rate step-up (pp).
-- >>> EXPECTED_INTERPRETATION: Shows whether incremental APR charged on Subprime and Near-Prime borrowers sufficiently offsets the steep jump in realized default rates.
WITH tier_pricing AS (
    SELECT
        credit_tier,
        CASE credit_tier
            WHEN 'Super-Prime' THEN 1
            WHEN 'Prime'       THEN 2
            WHEN 'Near-Prime'  THEN 3
            WHEN 'Subprime'    THEN 4
        END AS tier_order,
        COUNT(*)                                                                           AS total_loans,
        ROUND(AVG(interest_rate), 2)                                                       AS avg_apr,
        ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)                    AS default_rate_pct,
        ROUND(
            SUM(CASE WHEN is_par90 THEN outstanding_principal ELSE 0 END)
            / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
        )                                                                                  AS par90_pct
    FROM vw_loan_portfolio_snapshot
    GROUP BY credit_tier
)
SELECT
    credit_tier,
    total_loans,
    avg_apr,
    ROUND(avg_apr - LAG(avg_apr) OVER (ORDER BY tier_order), 2)                   AS apr_step_up_pp,
    default_rate_pct,
    ROUND(default_rate_pct - LAG(default_rate_pct) OVER (ORDER BY tier_order), 2) AS default_step_up_pp,
    par90_pct
FROM tier_pricing
ORDER BY tier_order;

-- >>> QUERY_ID: Q38
-- >>> TITLE: Collections Intervention Watchlist — Top 25 Pre-Default Loans (60–89 DPD)
-- >>> BUSINESS_QUESTION: Which 25 highest-exposure active loans currently sitting in the 60–89 DPD bucket are at imminent risk of rolling into 90+ DPD default next month?
-- >>> EXPLANATION: Filters open loans in the critical 60-89 DPD late-delinquency bucket and uses ROW_NUMBER() and cumulative principal at stake to prioritize immediate collections outreach.
-- >>> EXPECTED_INTERPRETATION: Operationalizes credit analytics into an actionable collections queue, targeting the highest-dollar accounts before IFRS 9 Stage 3 / 90+ DPD default migration.
WITH pre_default AS (
    SELECT
        loan_id,
        customer_id,
        product_name,
        credit_tier,
        credit_score,
        dti_ratio,
        employment_category,
        disbursement_date,
        dpd,
        missed_installments_count,
        outstanding_principal,
        overdue_amount,
        ROW_NUMBER() OVER (ORDER BY outstanding_principal DESC, dpd DESC) AS priority_rank
    FROM vw_loan_portfolio_snapshot
    WHERE delinquency_bucket = '60-89 DPD'
)
SELECT
    priority_rank,
    loan_id,
    customer_id,
    product_name,
    credit_tier,
    credit_score,
    dti_ratio,
    employment_category,
    dpd,
    missed_installments_count,
    outstanding_principal,
    overdue_amount,
    SUM(outstanding_principal) OVER (ORDER BY priority_rank ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_principal_at_risk
FROM pre_default
WHERE priority_rank <= 25
ORDER BY priority_rank;
