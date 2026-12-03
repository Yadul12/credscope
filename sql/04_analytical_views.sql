-- =============================================================================
-- CredScope – Credit Risk & Loan Portfolio Intelligence
-- File: sql/04_analytical_views.sql
-- Purpose: Canonical analytical views enforcing identical metric definitions
--          across SQL, Python, Excel, Power BI, and Streamlit.
-- Valuation Cutoff (AS_OF_DATE): 2025-12-31
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. vw_loan_portfolio_snapshot
--    Authoritative loan-level credit & balance snapshot as of 2025-12-31.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_loan_portfolio_snapshot AS
WITH params AS (
    SELECT DATE '2025-12-31' AS as_of_date, 0.05::NUMERIC AS tol
),
rep_loan AS (
    SELECT
        r.loan_id,
        SUM(r.amount_paid)                                                             AS total_amount_paid,
        SUM(r.principal_paid)                                                          AS total_principal_paid,
        SUM(r.interest_paid)                                                           AS total_interest_paid,
        SUM(r.late_fee_paid)                                                           AS total_late_fees_paid,
        SUM(CASE WHEN r.payment_type <> 'Recovery'
                 THEN r.principal_paid + r.interest_paid ELSE 0 END)                   AS regular_total_collected,
        SUM(CASE WHEN r.payment_type = 'Recovery'
                 THEN r.amount_paid ELSE 0 END)                                        AS recovery_amount_paid,
        BOOL_OR(r.payment_type = 'Prepayment')                                         AS has_prepayment,
        COUNT(*)                                                                       AS payment_count,
        MAX(r.payment_date)                                                            AS last_payment_date,
        ROUND(AVG(r.days_late)::NUMERIC, 2)                                            AS avg_days_late
    FROM repayments r
    CROSS JOIN params p
    WHERE r.payment_date <= p.as_of_date
    GROUP BY r.loan_id
),
sched_paid AS (
    SELECT
        r.schedule_id,
        SUM(r.principal_paid + r.interest_paid) AS inst_regular_paid,
        MAX(r.days_late)                        AS inst_max_days_late
    FROM repayments r
    CROSS JOIN params p
    WHERE r.payment_date <= p.as_of_date
      AND r.payment_type <> 'Recovery'
      AND r.schedule_id IS NOT NULL
    GROUP BY r.schedule_id
),
sched_eval AS (
    SELECT
        s.schedule_id,
        s.loan_id,
        s.installment_number,
        s.due_date,
        s.scheduled_principal,
        s.scheduled_interest,
        s.total_due,
        COALESCE(sp.inst_regular_paid, 0)::NUMERIC(14,2) AS inst_regular_paid,
        COALESCE(sp.inst_max_days_late, 999)             AS inst_max_days_late,
        (COALESCE(sp.inst_regular_paid, 0) < (s.total_due - p.tol)) AS is_unpaid,
        (COALESCE(sp.inst_regular_paid, 0) >= (s.total_due - p.tol)
         AND COALESCE(sp.inst_max_days_late, 999) <= 0)             AS is_on_time
    FROM repayment_schedule s
    CROSS JOIN params p
    LEFT JOIN sched_paid sp ON sp.schedule_id = s.schedule_id
    WHERE s.due_date <= p.as_of_date
),
sched_loan AS (
    SELECT
        se.loan_id,
        COUNT(*)                                                                AS installments_due_count,
        SUM(se.scheduled_principal)                                             AS scheduled_principal_due,
        SUM(se.scheduled_interest)                                              AS scheduled_interest_due,
        SUM(se.total_due)                                                       AS scheduled_total_due,
        SUM(CASE WHEN se.is_on_time THEN 1 ELSE 0 END)                          AS on_time_installments,
        SUM(CASE WHEN se.is_unpaid THEN 1 ELSE 0 END)                           AS missed_installments_count,
        MIN(CASE WHEN se.is_unpaid THEN se.due_date END)                        AS oldest_unpaid_due_date,
        SUM(
            CASE
                WHEN COALESCE(rl.has_prepayment, FALSE) THEN se.total_due
                ELSE LEAST(se.total_due, se.inst_regular_paid)
            END
        )                                                                       AS effective_collected_due
    FROM sched_eval se
    LEFT JOIN rep_loan rl ON rl.loan_id = se.loan_id
    GROUP BY se.loan_id
),
base AS (
    SELECT
        l.loan_id,
        l.application_id,
        l.customer_id,
        l.product_id,
        lp.product_code,
        lp.product_name,
        lp.product_category,
        lp.is_secured,
        l.assessment_id,
        l.disbursement_date,
        l.maturity_date,
        DATE_TRUNC('month', l.disbursement_date)::DATE                          AS origination_month_date,
        TO_CHAR(l.disbursement_date, 'YYYY-MM')                                 AS origination_month,
        EXTRACT(YEAR FROM l.disbursement_date)::INT                             AS origination_year,
        ((EXTRACT(YEAR FROM p.as_of_date)::INT - EXTRACT(YEAR FROM l.disbursement_date)::INT) * 12
         + (EXTRACT(MONTH FROM p.as_of_date)::INT - EXTRACT(MONTH FROM l.disbursement_date)::INT)) AS months_on_book,
        l.principal_amount,
        l.interest_rate,
        l.tenure_months,
        l.monthly_installment,
        l.origination_fee,
        l.loan_status,
        c.age,
        c.gender,
        c.region,
        c.state,
        c.annual_income,
        c.income_category,
        c.employment_category,
        c.employment_tenure_years,
        c.housing_status,
        c.existing_monthly_debt,
        ca.credit_score,
        ca.credit_tier,
        ca.dti_ratio,
        ca.credit_utilization_pct,
        ca.open_credit_lines,
        ca.recent_inquiries_6m,
        ca.prior_delinquencies_24m,
        ca.internal_risk_grade,
        ca.underwriting_pd,
        COALESCE(rl.total_amount_paid, 0)::NUMERIC(14,2)                        AS total_amount_paid,
        COALESCE(rl.total_principal_paid, 0)::NUMERIC(14,2)                     AS total_principal_paid,
        COALESCE(rl.total_interest_paid, 0)::NUMERIC(14,2)                      AS total_interest_paid,
        COALESCE(rl.total_late_fees_paid, 0)::NUMERIC(14,2)                     AS total_late_fees_paid,
        COALESCE(rl.regular_total_collected, 0)::NUMERIC(14,2)                  AS regular_total_collected,
        COALESCE(rl.recovery_amount_paid, 0)::NUMERIC(14,2)                     AS recovery_amount_paid,
        COALESCE(rl.payment_count, 0)                                           AS payment_count,
        rl.last_payment_date,
        COALESCE(rl.avg_days_late, 0)::NUMERIC(8,2)                             AS avg_days_late,
        COALESCE(sl.installments_due_count, 0)                                  AS installments_due_count,
        COALESCE(sl.scheduled_principal_due, 0)::NUMERIC(14,2)                  AS scheduled_principal_due,
        COALESCE(sl.scheduled_interest_due, 0)::NUMERIC(14,2)                   AS scheduled_interest_due,
        COALESCE(sl.scheduled_total_due, 0)::NUMERIC(14,2)                      AS scheduled_total_due,
        COALESCE(sl.effective_collected_due, 0)::NUMERIC(14,2)                  AS effective_collected_due,
        COALESCE(sl.on_time_installments, 0)                                    AS on_time_installments,
        COALESCE(sl.missed_installments_count, 0)                               AS missed_installments_count,
        sl.oldest_unpaid_due_date,
        CASE
            WHEN GREATEST(0, ROUND(l.principal_amount - COALESCE(rl.total_principal_paid, 0), 2)) <= p.tol
            THEN 0.00::NUMERIC(14,2)
            ELSE GREATEST(0, ROUND(l.principal_amount - COALESCE(rl.total_principal_paid, 0), 2))::NUMERIC(14,2)
        END                                                                     AS outstanding_principal,
        p.as_of_date
    FROM loans l
    CROSS JOIN params p
    JOIN loan_products lp      ON lp.product_id = l.product_id
    JOIN customers c           ON c.customer_id = l.customer_id
    JOIN credit_assessments ca ON ca.assessment_id = l.assessment_id
    LEFT JOIN rep_loan rl      ON rl.loan_id = l.loan_id
    LEFT JOIN sched_loan sl    ON sl.loan_id = l.loan_id
),
enriched AS (
    SELECT
        b.*,
        CASE
            WHEN b.outstanding_principal <= 0 THEN 0
            WHEN b.oldest_unpaid_due_date IS NULL THEN 0
            ELSE GREATEST(0, (b.as_of_date - b.oldest_unpaid_due_date))
        END AS dpd
    FROM base b
)
SELECT
    e.*,
    CASE
        WHEN e.outstanding_principal <= 0 THEN 'Paid Off'
        WHEN e.dpd >= 90 THEN 'Defaulted'
        ELSE 'Active'
    END                                                                         AS derived_status,
    (e.dpd >= 90)                                                               AS is_default,
    (e.outstanding_principal > 0 AND e.dpd >= 30)                               AS is_par30,
    (e.outstanding_principal > 0 AND e.dpd >= 60)                               AS is_par60,
    (e.outstanding_principal > 0 AND e.dpd >= 90)                               AS is_par90,
    CASE
        WHEN e.outstanding_principal <= 0 THEN 'Paid Off'
        WHEN e.dpd = 0  THEN 'Current (0 DPD)'
        WHEN e.dpd < 30 THEN '1-29 DPD'
        WHEN e.dpd < 60 THEN '30-59 DPD'
        WHEN e.dpd < 90 THEN '60-89 DPD'
        ELSE '90+ DPD (Default)'
    END                                                                         AS delinquency_bucket,
    CASE
        WHEN e.dpd >= 90 THEN ROUND(e.outstanding_principal + e.recovery_amount_paid, 2)
        ELSE 0.00
    END                                                                         AS ead_amount,
    CASE
        WHEN e.outstanding_principal <= 0 THEN 0.00
        ELSE GREATEST(0, ROUND(e.scheduled_total_due - e.regular_total_collected, 2))
    END                                                                         AS overdue_amount
FROM enriched e;

-- -----------------------------------------------------------------------------
-- 2. vw_application_funnel
--    Application underwriting & disbursement conversion view.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_application_funnel AS
SELECT
    la.application_id,
    la.customer_id,
    la.product_id,
    lp.product_name,
    lp.product_category,
    la.application_date,
    TO_CHAR(la.application_date, 'YYYY-MM')                                     AS application_month,
    la.decision_date,
    (la.decision_date - la.application_date)                                    AS decision_turnaround_days,
    la.requested_amount,
    la.requested_tenure_months,
    la.application_channel,
    la.loan_purpose,
    la.application_status,
    la.rejection_reason,
    c.region,
    c.income_category,
    c.employment_category,
    ca.credit_score,
    ca.credit_tier,
    ca.dti_ratio,
    ca.internal_risk_grade,
    ca.underwriting_pd,
    (l.loan_id IS NOT NULL)                                                     AS is_disbursed,
    l.loan_id,
    l.principal_amount                                                          AS disbursed_amount,
    l.disbursement_date
FROM loan_applications la
JOIN loan_products lp      ON lp.product_id = la.product_id
JOIN customers c           ON c.customer_id = la.customer_id
JOIN credit_assessments ca ON ca.application_id = la.application_id
LEFT JOIN loans l          ON l.application_id = la.application_id;

-- -----------------------------------------------------------------------------
-- 3. vw_monthly_disbursements
--    Monthly origination volume, ticket size, and risk mix.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_monthly_disbursements AS
SELECT
    origination_month,
    origination_month_date,
    COUNT(*)                                                                    AS loans_disbursed,
    SUM(principal_amount)                                                       AS total_disbursed,
    ROUND(AVG(principal_amount), 2)                                             AS avg_loan_amount,
    ROUND(AVG(interest_rate), 2)                                                AS avg_interest_rate,
    ROUND(SUM(principal_amount * interest_rate) / NULLIF(SUM(principal_amount), 0), 2) AS weighted_avg_interest_rate,
    ROUND(AVG(credit_score), 1)                                                 AS avg_credit_score,
    ROUND(AVG(dti_ratio), 2)                                                    AS avg_dti_ratio,
    SUM(origination_fee)                                                        AS total_origination_fees,
    SUM(CASE WHEN is_default THEN 1 ELSE 0 END)                                 AS defaulted_loans,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)             AS default_rate_pct
FROM vw_loan_portfolio_snapshot
GROUP BY origination_month, origination_month_date
ORDER BY origination_month;

-- -----------------------------------------------------------------------------
-- 4. vw_repayment_collection_monthly
--    Monthly scheduled due vs. actual cash collections across the 24-month ledger.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_repayment_collection_monthly AS
WITH sched_m AS (
    SELECT
        TO_CHAR(due_date, 'YYYY-MM')          AS calendar_month,
        DATE_TRUNC('month', due_date)::DATE   AS month_start,
        COUNT(*)                              AS installments_due,
        SUM(scheduled_principal)              AS scheduled_principal_due,
        SUM(scheduled_interest)               AS scheduled_interest_due,
        SUM(total_due)                        AS total_scheduled_due
    FROM repayment_schedule
    WHERE due_date <= DATE '2025-12-31'
    GROUP BY 1, 2
),
rep_m AS (
    SELECT
        TO_CHAR(payment_date, 'YYYY-MM')                                                AS calendar_month,
        COUNT(*)                                                                        AS total_transactions,
        SUM(amount_paid)                                                                AS total_cash_collected,
        SUM(principal_paid)                                                             AS principal_collected,
        SUM(interest_paid)                                                              AS interest_collected,
        SUM(late_fee_paid)                                                              AS late_fees_collected,
        SUM(CASE WHEN payment_type IN ('Scheduled', 'Late', 'Partial')
                 THEN principal_paid + interest_paid ELSE 0 END)                        AS regular_installment_collected,
        SUM(CASE WHEN payment_type = 'Prepayment' THEN amount_paid ELSE 0 END)          AS prepayments_collected,
        SUM(CASE WHEN payment_type = 'Recovery' THEN amount_paid ELSE 0 END)            AS recoveries_collected,
        ROUND(AVG(CASE WHEN payment_type IN ('Scheduled', 'Late', 'Partial')
                       THEN days_late END)::NUMERIC, 2)                                 AS avg_days_late
    FROM repayments
    WHERE payment_date <= DATE '2025-12-31'
    GROUP BY 1
)
SELECT
    sm.calendar_month,
    sm.month_start,
    sm.installments_due,
    sm.scheduled_principal_due,
    sm.scheduled_interest_due,
    sm.total_scheduled_due,
    COALESCE(rm.total_transactions, 0)                                                  AS total_transactions,
    COALESCE(rm.total_cash_collected, 0)::NUMERIC(14,2)                                 AS total_cash_collected,
    COALESCE(rm.principal_collected, 0)::NUMERIC(14,2)                                  AS principal_collected,
    COALESCE(rm.interest_collected, 0)::NUMERIC(14,2)                                   AS interest_collected,
    COALESCE(rm.late_fees_collected, 0)::NUMERIC(14,2)                                  AS late_fees_collected,
    COALESCE(rm.regular_installment_collected, 0)::NUMERIC(14,2)                        AS regular_installment_collected,
    COALESCE(rm.prepayments_collected, 0)::NUMERIC(14,2)                                AS prepayments_collected,
    COALESCE(rm.recoveries_collected, 0)::NUMERIC(14,2)                                 AS recoveries_collected,
    COALESCE(rm.avg_days_late, 0)::NUMERIC(8,2)                                         AS avg_days_late,
    ROUND(
        (COALESCE(rm.regular_installment_collected, 0) / NULLIF(sm.total_scheduled_due, 0)) * 100,
        2
    )                                                                                   AS cash_collection_ratio_pct
FROM sched_m sm
LEFT JOIN rep_m rm ON rm.calendar_month = sm.calendar_month
ORDER BY sm.calendar_month;

-- -----------------------------------------------------------------------------
-- 5. vw_product_risk_performance
--    Product-level exposure, yield, collection, PAR 30/60/90, and recovery KPIs.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_product_risk_performance AS
SELECT
    product_id,
    product_code,
    product_name,
    product_category,
    is_secured,
    COUNT(*)                                                                    AS total_loans,
    SUM(principal_amount)                                                       AS total_disbursed,
    SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END) AS outstanding_principal,
    ROUND(AVG(principal_amount), 2)                                             AS avg_loan_amount,
    ROUND(AVG(interest_rate), 2)                                                AS avg_interest_rate,
    ROUND(SUM(principal_amount * interest_rate) / NULLIF(SUM(principal_amount), 0), 2) AS weighted_avg_interest_rate,
    SUM(total_interest_paid)                                                    AS interest_income_collected,
    SUM(total_late_fees_paid)                                                   AS late_fee_income,
    ROUND(SUM(effective_collected_due) / NULLIF(SUM(scheduled_total_due), 0) * 100, 2) AS collection_efficiency_pct,
    SUM(CASE WHEN is_default THEN 1 ELSE 0 END)                                 AS defaulted_loans,
    ROUND(AVG(CASE WHEN is_default THEN 1.0 ELSE 0.0 END) * 100, 2)             AS default_rate_pct,
    ROUND(
        SUM(CASE WHEN is_par30 THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                           AS par30_pct,
    ROUND(
        SUM(CASE WHEN is_par60 THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                           AS par60_pct,
    ROUND(
        SUM(CASE WHEN is_par90 THEN outstanding_principal ELSE 0 END)
        / NULLIF(SUM(CASE WHEN derived_status <> 'Paid Off' THEN outstanding_principal ELSE 0 END), 0) * 100, 2
    )                                                                           AS par90_pct,
    SUM(ead_amount)                                                             AS total_ead,
    SUM(recovery_amount_paid)                                                   AS total_recoveries,
    ROUND(SUM(recovery_amount_paid) / NULLIF(SUM(ead_amount), 0) * 100, 2)      AS recovery_rate_pct
FROM vw_loan_portfolio_snapshot
GROUP BY product_id, product_code, product_name, product_category, is_secured;

-- -----------------------------------------------------------------------------
-- 6. vw_customer_risk_profile
--    Borrower-level consolidated exposure and default summary.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_customer_risk_profile AS
SELECT
    c.customer_id,
    c.age,
    c.region,
    c.state,
    c.annual_income,
    c.income_category,
    c.employment_category,
    c.housing_status,
    COUNT(DISTINCT la.application_id)                                           AS total_applications,
    COUNT(DISTINCT l.loan_id)                                                   AS total_loans,
    COALESCE(SUM(s.principal_amount), 0)::NUMERIC(14,2)                         AS total_borrowed,
    COALESCE(SUM(s.outstanding_principal), 0)::NUMERIC(14,2)                    AS total_outstanding_principal,
    ROUND(AVG(ca.credit_score), 0)                                              AS avg_credit_score,
    MAX(COALESCE(s.dpd, 0))                                                     AS max_dpd,
    BOOL_OR(COALESCE(s.is_default, FALSE))                                      AS has_any_default
FROM customers c
LEFT JOIN loan_applications la            ON la.customer_id = c.customer_id
LEFT JOIN credit_assessments ca           ON ca.application_id = la.application_id
LEFT JOIN loans l                         ON l.application_id = la.application_id
LEFT JOIN vw_loan_portfolio_snapshot s    ON s.loan_id = l.loan_id
GROUP BY c.customer_id, c.age, c.region, c.state, c.annual_income,
         c.income_category, c.employment_category, c.housing_status;

-- -----------------------------------------------------------------------------
-- 7. vw_vintage_mob_performance
--    Cohort vintage performance tracking cumulative default timing by MOB.
--    For each defaulted loan, default_mob is the installment_number where
--    default (90+ DPD) is triggered (first unpaid installment + 3 months).
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_vintage_mob_performance AS
WITH first_unpaid_mob AS (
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
),
loan_vintage AS (
    SELECT
        snap.loan_id,
        snap.origination_month,
        snap.origination_month_date,
        snap.principal_amount,
        snap.months_on_book AS max_observed_mob,
        snap.is_default,
        CASE
            WHEN snap.is_default AND fum.first_missed_mob IS NOT NULL
            THEN LEAST(snap.months_on_book, fum.first_missed_mob + 2)
            ELSE NULL
        END AS default_trigger_mob
    FROM vw_loan_portfolio_snapshot snap
    LEFT JOIN first_unpaid_mob fum ON fum.loan_id = snap.loan_id
),
mob_grid AS (
    SELECT generate_series(1, 24) AS mob
)
SELECT
    lv.origination_month,
    lv.origination_month_date,
    mg.mob,
    COUNT(*)                                                                    AS cohort_loans,
    SUM(lv.principal_amount)                                                    AS cohort_disbursed_principal,
    SUM(CASE WHEN lv.is_default AND lv.default_trigger_mob <= mg.mob THEN 1 ELSE 0 END) AS cum_defaulted_loans,
    SUM(CASE WHEN lv.is_default AND lv.default_trigger_mob <= mg.mob THEN lv.principal_amount ELSE 0 END) AS cum_defaulted_principal,
    ROUND(
        SUM(CASE WHEN lv.is_default AND lv.default_trigger_mob <= mg.mob THEN 1.0 ELSE 0.0 END)
        / NULLIF(COUNT(*), 0) * 100, 2
    )                                                                           AS cum_default_rate_pct,
    ROUND(
        SUM(CASE WHEN lv.is_default AND lv.default_trigger_mob <= mg.mob THEN lv.principal_amount ELSE 0 END)
        / NULLIF(SUM(lv.principal_amount), 0) * 100, 2
    )                                                                           AS cum_principal_default_rate_pct
FROM loan_vintage lv
JOIN mob_grid mg ON mg.mob <= lv.max_observed_mob
GROUP BY lv.origination_month, lv.origination_month_date, mg.mob
ORDER BY lv.origination_month, mg.mob;
