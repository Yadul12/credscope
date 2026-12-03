-- =============================================================================
-- CredScope – Credit Risk & Loan Portfolio Intelligence
-- File: sql/01_schema.sql
-- Purpose: Normalized relational PostgreSQL schema (7 tables) with primary keys,
--          foreign keys, unique constraints, check constraints, and comments.
-- Notice:  ALL DATA IS 100% SYNTHETIC AND SIMULATED FOR ANALYTICAL DEMONSTRATION.
-- =============================================================================

DROP VIEW IF EXISTS vw_vintage_mob_performance CASCADE;
DROP VIEW IF EXISTS vw_customer_risk_profile CASCADE;
DROP VIEW IF EXISTS vw_product_risk_performance CASCADE;
DROP VIEW IF EXISTS vw_repayment_collection_monthly CASCADE;
DROP VIEW IF EXISTS vw_monthly_disbursements CASCADE;
DROP VIEW IF EXISTS vw_application_funnel CASCADE;
DROP VIEW IF EXISTS vw_loan_portfolio_snapshot CASCADE;

DROP TABLE IF EXISTS repayments CASCADE;
DROP TABLE IF EXISTS repayment_schedule CASCADE;
DROP TABLE IF EXISTS loans CASCADE;
DROP TABLE IF EXISTS credit_assessments CASCADE;
DROP TABLE IF EXISTS loan_applications CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS loan_products CASCADE;

-- -----------------------------------------------------------------------------
-- 1. loan_products
-- -----------------------------------------------------------------------------
CREATE TABLE loan_products (
    product_id           VARCHAR(16)    PRIMARY KEY,
    product_code         VARCHAR(10)    NOT NULL UNIQUE,
    product_name         VARCHAR(80)    NOT NULL UNIQUE,
    product_category     VARCHAR(50)    NOT NULL,
    is_secured           BOOLEAN        NOT NULL,
    min_amount           NUMERIC(14,2)  NOT NULL CHECK (min_amount > 0),
    max_amount           NUMERIC(14,2)  NOT NULL CHECK (max_amount >= min_amount),
    base_interest_rate   NUMERIC(5,2)   NOT NULL CHECK (base_interest_rate > 0 AND base_interest_rate <= 40),
    min_interest_rate    NUMERIC(5,2)   NOT NULL CHECK (min_interest_rate > 0),
    max_interest_rate    NUMERIC(5,2)   NOT NULL CHECK (max_interest_rate >= min_interest_rate),
    allowed_tenures      VARCHAR(40)    NOT NULL,
    origination_fee_pct  NUMERIC(5,2)   NOT NULL CHECK (origination_fee_pct >= 0 AND origination_fee_pct <= 10),
    target_loss_severity NUMERIC(5,4)   NOT NULL CHECK (target_loss_severity > 0 AND target_loss_severity <= 1),
    is_synthetic         BOOLEAN        NOT NULL DEFAULT TRUE
);

COMMENT ON TABLE loan_products IS 'Synthetic lending product catalog defining pricing bands, collateral flags, and tenure eligibility.';

-- -----------------------------------------------------------------------------
-- 2. customers
-- -----------------------------------------------------------------------------
CREATE TABLE customers (
    customer_id              VARCHAR(16)   PRIMARY KEY,
    first_name               VARCHAR(60)   NOT NULL,
    last_name                VARCHAR(60)   NOT NULL,
    age                      INTEGER       NOT NULL CHECK (age BETWEEN 18 AND 100),
    gender                   VARCHAR(40)   NOT NULL,
    region                   VARCHAR(30)   NOT NULL CHECK (region IN ('Northeast', 'Midwest', 'South', 'West')),
    state                    CHAR(2)       NOT NULL,
    annual_income            NUMERIC(14,2) NOT NULL CHECK (annual_income > 0),
    income_category          VARCHAR(40)   NOT NULL,
    employment_category      VARCHAR(50)   NOT NULL,
    employment_tenure_years  NUMERIC(4,1)  NOT NULL CHECK (employment_tenure_years >= 0),
    housing_status           VARCHAR(20)   NOT NULL CHECK (housing_status IN ('Own', 'Mortgage', 'Rent')),
    existing_monthly_debt    NUMERIC(14,2) NOT NULL CHECK (existing_monthly_debt >= 0),
    onboarding_date          DATE          NOT NULL,
    is_synthetic             BOOLEAN       NOT NULL DEFAULT TRUE
);

COMMENT ON TABLE customers IS 'Synthetic borrower master table (~10,000 borrowers) cleaned of raw duplicates, sentinel outliers, and casing defects.';

-- -----------------------------------------------------------------------------
-- 3. loan_applications
-- -----------------------------------------------------------------------------
CREATE TABLE loan_applications (
    application_id           VARCHAR(16)   PRIMARY KEY,
    customer_id              VARCHAR(16)   NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    product_id               VARCHAR(16)   NOT NULL REFERENCES loan_products(product_id) ON DELETE RESTRICT,
    application_date         DATE          NOT NULL,
    requested_amount         NUMERIC(14,2) NOT NULL CHECK (requested_amount > 0),
    requested_tenure_months  INTEGER       NOT NULL CHECK (requested_tenure_months IN (12, 24, 36, 48, 60)),
    application_channel      VARCHAR(40)   NOT NULL,
    loan_purpose             VARCHAR(80)   NOT NULL,
    application_status       VARCHAR(20)   NOT NULL CHECK (application_status IN ('Approved', 'Rejected', 'Withdrawn')),
    rejection_reason         VARCHAR(80),
    decision_date            DATE          NOT NULL,
    is_synthetic             BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_app_decision_after_submit CHECK (decision_date >= application_date),
    CONSTRAINT chk_rejection_reason_consistency CHECK (
        (application_status = 'Rejected' AND rejection_reason IS NOT NULL)
        OR (application_status <> 'Rejected' AND rejection_reason IS NULL)
    )
);

COMMENT ON TABLE loan_applications IS 'Synthetic loan application funnel (~15,000 applications) tracking channel, requested terms, and underwriting outcomes.';

-- -----------------------------------------------------------------------------
-- 4. credit_assessments
-- -----------------------------------------------------------------------------
CREATE TABLE credit_assessments (
    assessment_id            VARCHAR(16)   PRIMARY KEY,
    application_id           VARCHAR(16)   NOT NULL UNIQUE REFERENCES loan_applications(application_id) ON DELETE RESTRICT,
    customer_id              VARCHAR(16)   NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    assessment_date          DATE          NOT NULL,
    credit_score             INTEGER       NOT NULL CHECK (credit_score BETWEEN 300 AND 850),
    credit_tier              VARCHAR(20)   NOT NULL CHECK (credit_tier IN ('Subprime', 'Near-Prime', 'Prime', 'Super-Prime')),
    dti_ratio                NUMERIC(6,2)  NOT NULL CHECK (dti_ratio >= 0 AND dti_ratio <= 150),
    credit_utilization_pct   NUMERIC(6,2)  NOT NULL CHECK (credit_utilization_pct >= 0 AND credit_utilization_pct <= 100),
    open_credit_lines        INTEGER       NOT NULL CHECK (open_credit_lines >= 0),
    recent_inquiries_6m      INTEGER       NOT NULL CHECK (recent_inquiries_6m >= 0),
    prior_delinquencies_24m  INTEGER       NOT NULL CHECK (prior_delinquencies_24m >= 0),
    internal_risk_grade      CHAR(1)       NOT NULL CHECK (internal_risk_grade IN ('A', 'B', 'C', 'D', 'E', 'F')),
    underwriting_pd          NUMERIC(6,4)  NOT NULL CHECK (underwriting_pd > 0 AND underwriting_pd <= 1),
    recommended_decision     VARCHAR(20)   NOT NULL CHECK (recommended_decision IN ('Approve', 'Manual Review', 'Decline')),
    is_synthetic             BOOLEAN       NOT NULL DEFAULT TRUE
);

COMMENT ON TABLE credit_assessments IS 'Point-in-time synthetic bureau & underwriting credit evaluation linked 1:1 with each loan application.';

-- -----------------------------------------------------------------------------
-- 5. loans
-- -----------------------------------------------------------------------------
CREATE TABLE loans (
    loan_id             VARCHAR(16)   PRIMARY KEY,
    application_id      VARCHAR(16)   NOT NULL UNIQUE REFERENCES loan_applications(application_id) ON DELETE RESTRICT,
    customer_id         VARCHAR(16)   NOT NULL REFERENCES customers(customer_id) ON DELETE RESTRICT,
    product_id          VARCHAR(16)   NOT NULL REFERENCES loan_products(product_id) ON DELETE RESTRICT,
    assessment_id       VARCHAR(16)   NOT NULL UNIQUE REFERENCES credit_assessments(assessment_id) ON DELETE RESTRICT,
    disbursement_date   DATE          NOT NULL,
    maturity_date       DATE          NOT NULL,
    principal_amount    NUMERIC(14,2) NOT NULL CHECK (principal_amount > 0),
    interest_rate       NUMERIC(5,2)  NOT NULL CHECK (interest_rate > 0 AND interest_rate <= 40),
    tenure_months       INTEGER       NOT NULL CHECK (tenure_months IN (12, 24, 36, 48, 60)),
    monthly_installment NUMERIC(14,2) NOT NULL CHECK (monthly_installment > 0),
    origination_fee     NUMERIC(14,2) NOT NULL CHECK (origination_fee >= 0),
    loan_status         VARCHAR(20)   NOT NULL CHECK (loan_status IN ('Active', 'Paid Off', 'Defaulted')),
    is_synthetic        BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_maturity_after_disbursement CHECK (maturity_date > disbursement_date)
);

COMMENT ON TABLE loans IS 'Synthetic disbursed loan book (~10,000 loans) containing contractual terms and snapshot status as of 2025-12-31.';

-- -----------------------------------------------------------------------------
-- 6. repayment_schedule
-- -----------------------------------------------------------------------------
CREATE TABLE repayment_schedule (
    schedule_id         VARCHAR(16)   PRIMARY KEY,
    loan_id             VARCHAR(16)   NOT NULL REFERENCES loans(loan_id) ON DELETE RESTRICT,
    installment_number  INTEGER       NOT NULL CHECK (installment_number >= 1),
    due_date            DATE          NOT NULL,
    opening_balance     NUMERIC(14,2) NOT NULL CHECK (opening_balance >= 0),
    scheduled_principal NUMERIC(14,2) NOT NULL CHECK (scheduled_principal >= 0),
    scheduled_interest  NUMERIC(14,2) NOT NULL CHECK (scheduled_interest >= 0),
    total_due           NUMERIC(14,2) NOT NULL CHECK (total_due > 0),
    closing_balance     NUMERIC(14,2) NOT NULL CHECK (closing_balance >= 0),
    CONSTRAINT uq_loan_installment UNIQUE (loan_id, installment_number),
    CONSTRAINT chk_schedule_total_math CHECK (ABS((scheduled_principal + scheduled_interest) - total_due) <= 0.02)
);

COMMENT ON TABLE repayment_schedule IS 'Contractual monthly amortization schedule for every disbursed loan.';

-- -----------------------------------------------------------------------------
-- 7. repayments
-- -----------------------------------------------------------------------------
CREATE TABLE repayments (
    repayment_id     VARCHAR(16)   PRIMARY KEY,
    loan_id          VARCHAR(16)   NOT NULL REFERENCES loans(loan_id) ON DELETE RESTRICT,
    schedule_id      VARCHAR(16)   REFERENCES repayment_schedule(schedule_id) ON DELETE RESTRICT,
    payment_date     DATE          NOT NULL,
    amount_paid      NUMERIC(14,2) NOT NULL CHECK (amount_paid > 0),
    principal_paid   NUMERIC(14,2) NOT NULL CHECK (principal_paid >= 0),
    interest_paid    NUMERIC(14,2) NOT NULL CHECK (interest_paid >= 0),
    late_fee_paid    NUMERIC(14,2) NOT NULL DEFAULT 0 CHECK (late_fee_paid >= 0),
    payment_type     VARCHAR(20)   NOT NULL CHECK (payment_type IN ('Scheduled', 'Late', 'Partial', 'Prepayment', 'Recovery')),
    payment_channel  VARCHAR(40)   NOT NULL,
    days_late        INTEGER       NOT NULL DEFAULT 0 CHECK (days_late >= 0),
    is_synthetic     BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_repayment_components CHECK (ABS((principal_paid + interest_paid + late_fee_paid) - amount_paid) <= 0.02)
);

COMMENT ON TABLE repayments IS 'Synthetic historical payment, prepayment, and post-default collections recovery ledger through 2025-12-31.';
