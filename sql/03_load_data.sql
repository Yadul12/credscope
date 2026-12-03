-- =============================================================================
-- CredScope – Credit Risk & Loan Portfolio Intelligence
-- File: sql/03_load_data.sql
-- Purpose: Bulk-load cleaned synthetic CSV files into PostgreSQL using psql \copy.
-- Usage:   Run from project root:
--            psql -h 127.0.0.1 -p 55432 -U postgres -d credscope -f sql/03_load_data.sql
-- =============================================================================

TRUNCATE TABLE
    repayments,
    repayment_schedule,
    loans,
    credit_assessments,
    loan_applications,
    customers,
    loan_products
CASCADE;

\copy loan_products       FROM 'data/processed/loan_products.csv'      WITH (FORMAT csv, HEADER true, NULL '');
\copy customers           FROM 'data/processed/customers.csv'          WITH (FORMAT csv, HEADER true, NULL '');
\copy loan_applications   FROM 'data/processed/loan_applications.csv'  WITH (FORMAT csv, HEADER true, NULL '');
\copy credit_assessments  FROM 'data/processed/credit_assessments.csv' WITH (FORMAT csv, HEADER true, NULL '');
\copy loans               FROM 'data/processed/loans.csv'              WITH (FORMAT csv, HEADER true, NULL '');
\copy repayment_schedule  FROM 'data/processed/repayment_schedule.csv' WITH (FORMAT csv, HEADER true, NULL '');
\copy repayments          FROM 'data/processed/repayments.csv'         WITH (FORMAT csv, HEADER true, NULL '');

ANALYZE loan_products;
ANALYZE customers;
ANALYZE loan_applications;
ANALYZE credit_assessments;
ANALYZE loans;
ANALYZE repayment_schedule;
ANALYZE repayments;

SELECT 'loan_products'      AS table_name, COUNT(*) AS row_count FROM loan_products
UNION ALL SELECT 'customers',          COUNT(*) FROM customers
UNION ALL SELECT 'loan_applications',  COUNT(*) FROM loan_applications
UNION ALL SELECT 'credit_assessments', COUNT(*) FROM credit_assessments
UNION ALL SELECT 'loans',              COUNT(*) FROM loans
UNION ALL SELECT 'repayment_schedule', COUNT(*) FROM repayment_schedule
UNION ALL SELECT 'repayments',         COUNT(*) FROM repayments;
