# CredScope — Entity-Relationship (ER) Diagram

The normalized 3NF relational PostgreSQL schema (`sql/01_schema.sql`) enforces strict referential integrity across all 7 lending tables with zero circular dependencies.

```mermaid
erDiagram
    loan_products {
        varchar product_id PK
        varchar product_code UK
        varchar product_name UK
        varchar product_category
        boolean is_secured
        numeric min_amount
        numeric max_amount
        numeric base_interest_rate
        numeric origination_fee_pct
        numeric target_loss_severity
    }

    customers {
        varchar customer_id PK
        varchar first_name
        varchar last_name
        integer age
        varchar region
        char state
        numeric annual_income
        varchar income_category
        varchar employment_category
        varchar housing_status
        numeric existing_monthly_debt
        date onboarding_date
    }

    loan_applications {
        varchar application_id PK
        varchar customer_id FK
        varchar product_id FK
        date application_date
        numeric requested_amount
        integer requested_tenure_months
        varchar application_channel
        varchar application_status
        varchar rejection_reason
        date decision_date
    }

    credit_assessments {
        varchar assessment_id PK
        varchar application_id FK, UK
        varchar customer_id FK
        date assessment_date
        integer credit_score
        varchar credit_tier
        numeric dti_ratio
        numeric credit_utilization_pct
        integer prior_delinquencies_24m
        char internal_risk_grade
        numeric underwriting_pd
    }

    loans {
        varchar loan_id PK
        varchar application_id FK, UK
        varchar customer_id FK
        varchar product_id FK
        varchar assessment_id FK, UK
        date disbursement_date
        date maturity_date
        numeric principal_amount
        numeric interest_rate
        integer tenure_months
        numeric monthly_installment
        numeric origination_fee
        varchar loan_status
    }

    repayment_schedule {
        varchar schedule_id PK
        varchar loan_id FK
        integer installment_number
        date due_date
        numeric opening_balance
        numeric scheduled_principal
        numeric scheduled_interest
        numeric total_due
        numeric closing_balance
    }

    repayments {
        varchar repayment_id PK
        varchar loan_id FK
        varchar schedule_id FK
        date payment_date
        numeric amount_paid
        numeric principal_paid
        numeric interest_paid
        numeric late_fee_paid
        varchar payment_type
        varchar payment_channel
        integer days_late
    }

    customers ||--o{ loan_applications : "submits"
    loan_products ||--o{ loan_applications : "requested_for"
    loan_applications ||--|| credit_assessments : "evaluated_by"
    customers ||--o{ credit_assessments : "scored_in"
    loan_applications ||--o| loans : "funded_as"
    customers ||--o{ loans : "holds"
    loan_products ||--o{ loans : "governed_by"
    credit_assessments ||--o| loans : "underwrites"
    loans ||--|{ repayment_schedule : "amortized_into"
    loans ||--o{ repayments : "receives"
    repayment_schedule ||--o{ repayments : "settled_by"
```

*Rendered PNG version available at [`diagrams/er_diagram.png`](diagrams/er_diagram.png).*
