-- =============================================================================
-- CredScope – Credit Risk & Loan Portfolio Intelligence
-- File: sql/02_indexes.sql
-- Purpose: Performance indexes for relational joins, time-series aggregations,
--          delinquency aging, vintage analysis, and segmentation queries.
-- =============================================================================

-- customers indexes
CREATE INDEX idx_customers_region ON customers (region);
CREATE INDEX idx_customers_income_category ON customers (income_category);
CREATE INDEX idx_customers_employment_category ON customers (employment_category);

-- loan_applications indexes
CREATE INDEX idx_apps_customer_id ON loan_applications (customer_id);
CREATE INDEX idx_apps_product_id ON loan_applications (product_id);
CREATE INDEX idx_apps_date_status ON loan_applications (application_date, application_status);
CREATE INDEX idx_apps_channel ON loan_applications (application_channel);

-- credit_assessments indexes
CREATE INDEX idx_assess_customer_id ON credit_assessments (customer_id);
CREATE INDEX idx_assess_credit_tier_score ON credit_assessments (credit_tier, credit_score);
CREATE INDEX idx_assess_risk_grade ON credit_assessments (internal_risk_grade);
CREATE INDEX idx_assess_dti ON credit_assessments (dti_ratio);

-- loans indexes
CREATE INDEX idx_loans_customer_id ON loans (customer_id);
CREATE INDEX idx_loans_product_id ON loans (product_id);
CREATE INDEX idx_loans_disbursement_date ON loans (disbursement_date);
CREATE INDEX idx_loans_status_tenure ON loans (loan_status, tenure_months);
CREATE INDEX idx_loans_product_disb ON loans (product_id, disbursement_date);

-- repayment_schedule indexes
CREATE INDEX idx_sched_loan_due ON repayment_schedule (loan_id, due_date);
CREATE INDEX idx_sched_due_date ON repayment_schedule (due_date);

-- repayments indexes
CREATE INDEX idx_repay_loan_date ON repayments (loan_id, payment_date);
CREATE INDEX idx_repay_schedule_id ON repayments (schedule_id);
CREATE INDEX idx_repay_payment_date ON repayments (payment_date);
CREATE INDEX idx_repay_payment_type ON repayments (payment_type);
CREATE INDEX idx_repay_loan_type ON repayments (loan_id, payment_type);
