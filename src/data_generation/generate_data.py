"""Synthetic lending data generator for CredScope.

Generates realistic synthetic banking data across 7 relational tables:
  1. loan_products
  2. customers (~10,000 borrowers)
  3. loan_applications (~15,000 applications)
  4. credit_assessments (~15,000 point-in-time credit evaluations)
  5. loans (~10,000 approved and disbursed loans)
  6. repayment_schedule (monthly amortized schedules)
  7. repayments (24-month historical payment & recovery ledger)

Also injects controlled, documented raw data quality issues into data/raw/
so that src/etl/clean_data.py demonstrates rigorous production-grade cleaning.

ALL DATA AND OUTCOMES ARE 100% SYNTHETIC AND SIMULATED.
"""

from __future__ import annotations

import calendar
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import (
    AS_OF_DATE,
    DATA_RAW_DIR,
    DEFAULT_DPD_THRESHOLD,
    EMPLOYMENT_CATEGORY_ORDER,
    LOAN_PRODUCTS,
    ORIGINATION_END_DATE,
    ORIGINATION_START_DATE,
    RANDOM_SEED,
    REGION_OPTIONS,
    ROUNDING_TOLERANCE,
    SYNTHETIC_DATA_LABEL,
    TARGET_APPLICATIONS,
    TARGET_CUSTOMERS,
    classify_credit_tier,
    classify_income_category,
)

FIRST_NAMES = [
    "James", "Mary", "Robert", "Patricia", "John", "Jennifer", "Michael", "Linda",
    "David", "Elizabeth", "William", "Barbara", "Richard", "Susan", "Joseph", "Jessica",
    "Thomas", "Sarah", "Christopher", "Karen", "Charles", "Lisa", "Daniel", "Nancy",
    "Matthew", "Betty", "Anthony", "Sandra", "Mark", "Margaret", "Priya", "Aarav",
    "Sofia", "Mateo", "Wei", "Mei", "Omar", "Amina", "Liam", "Olivia", "Noah", "Emma",
    "Ethan", "Ava", "Lucas", "Mia", "Mason", "Amelia", "Logan", "Harper",
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis",
    "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson",
    "Thomas", "Taylor", "Moore", "Jackson", "Martin", "Lee", "Perez", "Thompson",
    "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson", "Patel",
    "Sharma", "Chen", "Kim", "Nguyen", "Singh", "Alvarez", "Brooks", "Carter", "Diaz",
]

REGION_STATES = {
    "Northeast": ["NY", "MA", "PA", "NJ", "CT"],
    "Midwest": ["IL", "OH", "MI", "MN", "WI"],
    "South": ["TX", "FL", "GA", "NC", "VA"],
    "West": ["CA", "WA", "CO", "AZ", "OR"],
}

LOAN_PURPOSES = {
    "PROD-01": ["Emergency Expense", "Medical Bill", "Major Purchase", "Relocation", "Travel & Family"],
    "PROD-02": ["New Vehicle Purchase", "Used Vehicle Purchase", "Auto Refinance"],
    "PROD-03": ["Kitchen Remodel", "Roof & Structural", "Solar & Energy Upgrade", "Home Addition"],
    "PROD-04": ["Inventory Expansion", "Equipment Purchase", "Working Capital Bridge", "Payroll Smoothing"],
    "PROD-05": ["Graduate Degree", "Professional Certification", "Technical Bootcamp", "Undergraduate Tuition"],
    "PROD-06": ["Credit Card Consolidation", "Multi-Loan Consolidation", "High-APR Refinance"],
}


def add_months(d: date, months: int) -> date:
    """Add exact calendar months, clamping day to month-end when needed."""
    total_months = (d.year * 12 + (d.month - 1)) + months
    year = total_months // 12
    month = (total_months % 12) + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def sigmoid(x: np.ndarray | float) -> np.ndarray | float:
    return 1.0 / (1.0 + np.exp(-np.clip(x, -20.0, 20.0)))


def generate_customers(rng: np.random.Generator) -> tuple[pd.DataFrame, np.ndarray]:
    """Generate 10,000 realistic synthetic borrowers with correlated attributes."""
    n = TARGET_CUSTOMERS
    customer_ids = [f"CUST-{i:05d}" for i in range(1, n + 1)]

    emp_probs = [0.13, 0.40, 0.16, 0.12, 0.13, 0.06]
    employment = rng.choice(EMPLOYMENT_CATEGORY_ORDER, size=n, p=emp_probs)

    # Income distributions conditioned on employment category (log-normal USD)
    emp_income_params = {
        "Salaried - Public Sector": (11.18, 0.34),
        "Salaried - Corporate": (11.35, 0.46),
        "Self-Employed": (11.15, 0.58),
        "Small Business Owner": (11.55, 0.62),
        "Gig / Contract": (10.72, 0.45),
        "Unemployed / Transitional": (10.12, 0.42),
    }
    annual_income = np.zeros(n)
    for emp, (mu, sigma) in emp_income_params.items():
        mask = employment == emp
        vals = np.exp(rng.normal(mu, sigma, size=mask.sum()))
        annual_income[mask] = np.clip(np.round(vals, -2), 14_000, 420_000)

    # Age & employment tenure
    age = np.clip(np.round(rng.normal(39, 11.5, size=n)), 21, 74).astype(int)
    max_tenure = np.maximum(0, age - 20)
    raw_tenure = rng.gamma(shape=2.1, scale=3.2, size=n)
    # Transitional & gig workers have shorter current tenure
    raw_tenure = np.where(employment == "Unemployed / Transitional", rng.uniform(0, 1.5, n), raw_tenure)
    raw_tenure = np.where(employment == "Gig / Contract", raw_tenure * 0.55, raw_tenure)
    employment_tenure = np.round(np.minimum(raw_tenure, max_tenure), 1)

    # Region and State
    region_probs = [0.22, 0.21, 0.34, 0.23]
    regions = rng.choice(REGION_OPTIONS, size=n, p=region_probs)
    states = [rng.choice(REGION_STATES[r]) for r in regions]

    # Housing status correlated with age & income
    housing = np.empty(n, dtype=object)
    home_score = (age - 35) * 0.04 + (np.log(annual_income) - 11.1) * 0.9 + rng.normal(0, 0.8, n)
    housing[home_score < -0.15] = "Rent"
    housing[(home_score >= -0.15) & (home_score < 1.15)] = "Mortgage"
    housing[home_score >= 1.15] = "Own"

    # Latent borrower baseline credit score (300-850) correlated with income, stability, age
    emp_score_shift = {
        "Salaried - Public Sector": 35,
        "Salaried - Corporate": 22,
        "Self-Employed": -8,
        "Small Business Owner": 5,
        "Gig / Contract": -38,
        "Unemployed / Transitional": -75,
    }
    emp_shift_arr = np.array([emp_score_shift[e] for e in employment], dtype=float)
    base_credit_score = (
        645.0
        + emp_shift_arr
        + (np.log(annual_income) - 11.1) * 42.0
        + (age - 38) * 1.1
        + np.where(housing == "Own", 22.0, np.where(housing == "Mortgage", 10.0, -14.0))
        + rng.normal(0, 68.0, size=n)
    )
    base_credit_score = np.clip(np.round(base_credit_score), 340, 845).astype(int)

    # Existing monthly debt (realistic DTI baseline 10%-45%)
    base_dti = np.clip(
        0.24
        - (base_credit_score - 660) * 0.00045
        + np.where(housing == "Mortgage", 0.08, 0.0)
        + rng.normal(0, 0.075, size=n),
        0.04,
        0.58,
    )
    existing_monthly_debt = np.round((annual_income / 12.0) * base_dti, 2)

    # Names, gender, onboarding dates (2022-01-01 to 2023-12-31 for existing or up to 2025-05)
    first_names = rng.choice(FIRST_NAMES, size=n)
    last_names = rng.choice(LAST_NAMES, size=n)
    genders = rng.choice(["Female", "Male", "Non-Binary / Prefer not to say"], size=n, p=[0.48, 0.49, 0.03])

    onboard_start = date(2022, 1, 1)
    onboard_offsets = rng.integers(0, 730, size=n)
    onboarding_dates = [onboard_start + timedelta(days=int(x)) for x in onboard_offsets]

    customers_df = pd.DataFrame(
        {
            "customer_id": customer_ids,
            "first_name": first_names,
            "last_name": last_names,
            "age": age,
            "gender": genders,
            "region": regions,
            "state": states,
            "annual_income": annual_income,
            "income_category": [classify_income_category(x) for x in annual_income],
            "employment_category": employment,
            "employment_tenure_years": employment_tenure,
            "housing_status": housing,
            "existing_monthly_debt": existing_monthly_debt,
            "onboarding_date": onboarding_dates,
            "is_synthetic": True,
        }
    )
    return customers_df, base_credit_score


def generate_applications_and_assessments(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    base_credit_scores: np.ndarray,
    products_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Generate 15,000 loan applications and matching credit assessments."""
    n_cust = len(customers_df)
    n_apps = TARGET_APPLICATIONS

    # Every customer submits at least 1 application + 5,000 additional applications
    extra_idx = rng.integers(0, n_cust, size=n_apps - n_cust)
    cust_indices = np.concatenate([np.arange(n_cust), extra_idx])
    rng.shuffle(cust_indices)

    # Spread application dates across 2024-01-01 to 2025-06-24 with realistic seasonality & growth
    total_days = (date(2025, 6, 24) - ORIGINATION_START_DATE).days
    day_grid = np.arange(total_days + 1)
    # Mild upward volume trend + Q3/Q4 seasonal bump
    dates_grid = [ORIGINATION_START_DATE + timedelta(days=int(d)) for d in day_grid]
    month_weights = np.array(
        [
            (1.0 + 0.25 * (d / total_days))
            * (1.16 if dt.month in (8, 9, 10, 11) else (0.90 if dt.month in (1, 2) else 1.0))
            for d, dt in zip(day_grid, dates_grid)
        ]
    )
    month_weights /= month_weights.sum()
    app_day_offsets = rng.choice(day_grid, size=n_apps, p=month_weights)
    app_dates = [ORIGINATION_START_DATE + timedelta(days=int(d)) for d in app_day_offsets]

    # Sort chronologically so APP IDs follow application timeline
    order = np.argsort(app_day_offsets)
    cust_indices = cust_indices[order]
    app_dates = [app_dates[i] for i in order]

    # Product lookup
    prod_map = products_df.set_index("product_id").to_dict("index")
    prod_ids_all = list(prod_map.keys())

    emp_arr = customers_df["employment_category"].values[cust_indices]
    inc_arr = customers_df["annual_income"].values[cust_indices]
    housing_arr = customers_df["housing_status"].values[cust_indices]
    exist_debt_arr = customers_df["existing_monthly_debt"].values[cust_indices]
    cust_id_arr = customers_df["customer_id"].values[cust_indices]
    age_arr = customers_df["age"].values[cust_indices]

    # Choose loan product conditioned on borrower profile
    chosen_products = np.empty(n_apps, dtype=object)
    for i in range(n_apps):
        emp = emp_arr[i]
        h = housing_arr[i]
        a = age_arr[i]
        # Base weights: PERS, AUTO, HOME, SMBW, EDUC, DCON
        w = np.array([0.24, 0.20, 0.14, 0.10, 0.10, 0.22], dtype=float)
        if emp == "Small Business Owner":
            w = np.array([0.12, 0.12, 0.10, 0.46, 0.04, 0.16])
        elif emp == "Self-Employed":
            w = np.array([0.20, 0.16, 0.12, 0.26, 0.06, 0.20])
        elif emp == "Unemployed / Transitional":
            w = np.array([0.40, 0.08, 0.04, 0.04, 0.14, 0.30])
        elif h in ("Own", "Mortgage"):
            w[2] += 0.10
        if a < 30:
            w[4] += 0.12
        w /= w.sum()
        chosen_products[i] = rng.choice(prod_ids_all, p=w)

    # Requested amounts, tenures, channels, purposes
    req_amounts = np.zeros(n_apps)
    req_tenures = np.zeros(n_apps, dtype=int)
    purposes = np.empty(n_apps, dtype=object)
    for pid, pinfo in prod_map.items():
        mask = chosen_products == pid
        cnt = int(mask.sum())
        if cnt == 0:
            continue
        allowed_t = [int(t) for t in pinfo["allowed_tenures"].split(",")]
        # Realistic tenure mix
        if allowed_t == [12, 24, 36, 48]:
            t_probs = [0.22, 0.32, 0.28, 0.18]
        else:  # 24, 36, 48, 60
            t_probs = [0.16, 0.30, 0.30, 0.24]
        req_tenures[mask] = rng.choice(allowed_t, size=cnt, p=t_probs)

        # Amount scales modestly with borrower income within product bounds
        inc_factor = np.clip((inc_arr[mask] / 75_000.0) ** 0.45, 0.5, 1.8)
        lo, hi = pinfo["min_amount"], pinfo["max_amount"]
        mid_frac = rng.beta(2.1, 3.2, size=cnt) * inc_factor
        raw_amt = lo + np.clip(mid_frac, 0.0, 1.0) * (hi - lo)
        req_amounts[mask] = np.clip(np.round(raw_amt, -2), lo, hi)
        purposes[mask] = rng.choice(LOAN_PURPOSES[pid], size=cnt)

    channels = rng.choice(
        ["Mobile App", "Web Portal", "Branch", "Partner / Broker"],
        size=n_apps,
        p=[0.38, 0.32, 0.16, 0.14],
    )

    # Point-in-time credit assessment metrics
    credit_scores = np.clip(
        base_credit_scores[cust_indices] + rng.integers(-16, 17, size=n_apps),
        320,
        850,
    )
    credit_tiers = [classify_credit_tier(s) for s in credit_scores]

    # Estimate installment at base rate to calculate post-loan DTI
    base_rates = np.array([prod_map[p]["base_interest_rate"] for p in chosen_products])
    monthly_r = base_rates / 1200.0
    est_pmt = req_amounts * (monthly_r * (1 + monthly_r) ** req_tenures) / ((1 + monthly_r) ** req_tenures - 1)
    monthly_income = inc_arr / 12.0
    dti_ratio = np.clip(np.round(((exist_debt_arr + est_pmt) / monthly_income) * 100.0, 2), 4.0, 88.0)

    # Other bureau attributes correlated with credit score
    util_pct = np.clip(
        np.round(78.0 - (credit_scores - 480) * 0.18 + rng.normal(0, 14.0, size=n_apps), 2),
        2.0,
        99.0,
    )
    open_lines = np.clip(
        np.round(3.5 + (credit_scores - 520) * 0.018 + rng.normal(0, 2.2, size=n_apps)),
        1,
        20,
    ).astype(int)
    inquiries_6m = np.clip(
        rng.poisson(lam=np.clip(2.8 - (credit_scores - 520) * 0.007, 0.25, 4.0)),
        0,
        9,
    )
    prior_delinq_24m = np.clip(
        rng.poisson(lam=np.clip(2.4 - (credit_scores - 480) * 0.009, 0.03, 3.2)),
        0,
        6,
    )

    # Internal risk grade (A-F) and underwriting scorecard PD
    risk_index = (
        -3.1
        + (660.0 - credit_scores) * 0.0155
        + (dti_ratio - 35.0) * 0.042
        + prior_delinq_24m * 0.35
        + (util_pct - 45.0) * 0.010
        + np.where(emp_arr == "Unemployed / Transitional", 0.75, 0.0)
        + np.where(emp_arr == "Gig / Contract", 0.35, 0.0)
        + np.where(chosen_products == "PROD-04", 0.25, 0.0)
        + np.where(chosen_products == "PROD-02", -0.35, 0.0)
    )
    pd_score = np.round(np.clip(sigmoid(risk_index), 0.004, 0.55), 4)

    internal_grade = np.where(
        pd_score < 0.025, "A",
        np.where(
            pd_score < 0.055, "B",
            np.where(
                pd_score < 0.105, "C",
                np.where(
                    pd_score < 0.18, "D",
                    np.where(pd_score < 0.28, "E", "F"),
                ),
            ),
        ),
    )

    # Underwriting approval probability (slight loosening in Q3-Q4 2024!)
    q3q4_2024_mask = np.array([date(2024, 7, 1) <= d <= date(2024, 12, 31) for d in app_dates])
    h1_2025_mask = np.array([d >= date(2025, 1, 1) for d in app_dates])
    macro_approval_shift = np.where(q3q4_2024_mask, 0.32, np.where(h1_2025_mask, -0.14, 0.0))

    approval_logit = (
        1.58
        + (credit_scores - 640.0) * 0.0175
        - np.maximum(0.0, dti_ratio - 38.0) * 0.085
        - prior_delinq_24m * 0.42
        - np.where(emp_arr == "Unemployed / Transitional", 1.15, 0.0)
        - np.where(emp_arr == "Gig / Contract", 0.28, 0.0)
        + np.where(chosen_products == "PROD-02", 0.35, 0.0)
        + np.where(chosen_products == "PROD-03", 0.25, 0.0)
        + macro_approval_shift
    )
    approval_prob = sigmoid(approval_logit)

    # Withdrawals (~5.3% of applications before final underwriting decision)
    withdraw_draw = rng.random(n_apps)
    decision_draw = rng.random(n_apps)

    app_status = np.where(
        withdraw_draw < 0.053,
        "Withdrawn",
        np.where(decision_draw < approval_prob, "Approved", "Rejected"),
    )

    # Calibrate slightly so Approved count yields ~10,000 disbursed loans (around 10,550 approved)
    approved_indices = np.where(app_status == "Approved")[0]
    target_approved = 10_580
    if len(approved_indices) > target_approved:
        # Flip marginal lowest-prob approvals to Rejected
        excess = len(approved_indices) - target_approved
        marginal = approved_indices[np.argsort(approval_prob[approved_indices])[:excess]]
        app_status[marginal] = "Rejected"
    elif len(approved_indices) < target_approved:
        rejected_indices = np.where(app_status == "Rejected")[0]
        shortfall = min(target_approved - len(approved_indices), len(rejected_indices))
        borderline = rejected_indices[np.argsort(-approval_prob[rejected_indices])[:shortfall]]
        app_status[borderline] = "Approved"

    # Assign realistic rejection reasons
    rejection_reasons = np.full(n_apps, None, dtype=object)
    rej_mask = app_status == "Rejected"
    for i in np.where(rej_mask)[0]:
        if credit_scores[i] < 580:
            rejection_reasons[i] = "Low Credit Score"
        elif dti_ratio[i] > 46.0:
            rejection_reasons[i] = "High Debt-to-Income"
        elif emp_arr[i] == "Unemployed / Transitional":
            rejection_reasons[i] = "Unstable Employment"
        elif inc_arr[i] < 30_000:
            rejection_reasons[i] = "Insufficient Income"
        elif prior_delinq_24m[i] >= 2:
            rejection_reasons[i] = "Adverse Credit History"
        else:
            rejection_reasons[i] = rng.choice(
                ["High Debt-to-Income", "Policy Limit Exceeded", "Incomplete Verification"],
                p=[0.45, 0.35, 0.20],
            )

    # Assessment dates & decision dates
    assess_lag = rng.integers(0, 3, size=n_apps)
    decision_lag = assess_lag + rng.integers(0, 4, size=n_apps)
    assessment_dates = [app_dates[i] + timedelta(days=int(assess_lag[i])) for i in range(n_apps)]
    decision_dates = [app_dates[i] + timedelta(days=int(decision_lag[i])) for i in range(n_apps)]

    app_ids = [f"APP-{i:06d}" for i in range(1, n_apps + 1)]
    asm_ids = [f"ASM-{i:06d}" for i in range(1, n_apps + 1)]

    applications_df = pd.DataFrame(
        {
            "application_id": app_ids,
            "customer_id": cust_id_arr,
            "product_id": chosen_products,
            "application_date": app_dates,
            "requested_amount": req_amounts,
            "requested_tenure_months": req_tenures,
            "application_channel": channels,
            "loan_purpose": purposes,
            "application_status": app_status,
            "rejection_reason": rejection_reasons,
            "decision_date": decision_dates,
            "is_synthetic": True,
        }
    )

    assessments_df = pd.DataFrame(
        {
            "assessment_id": asm_ids,
            "application_id": app_ids,
            "customer_id": cust_id_arr,
            "assessment_date": assessment_dates,
            "credit_score": credit_scores,
            "credit_tier": credit_tiers,
            "dti_ratio": dti_ratio,
            "credit_utilization_pct": util_pct,
            "open_credit_lines": open_lines,
            "recent_inquiries_6m": inquiries_6m,
            "prior_delinquencies_24m": prior_delinq_24m,
            "internal_risk_grade": internal_grade,
            "underwriting_pd": pd_score,
            "recommended_decision": np.where(pd_score < 0.19, "Approve", np.where(pd_score < 0.28, "Manual Review", "Decline")),
            "is_synthetic": True,
        }
    )

    return applications_df, assessments_df


def generate_loans_schedules_repayments(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    applications_df: pd.DataFrame,
    assessments_df: pd.DataFrame,
    products_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate ~10,000 disbursed loans, exact amortization schedules, and repayment ledger."""
    approved_apps = applications_df[applications_df["application_status"] == "Approved"].copy()
    approved_apps = approved_apps.merge(
        assessments_df[
            [
                "application_id",
                "assessment_id",
                "credit_score",
                "credit_tier",
                "dti_ratio",
                "prior_delinquencies_24m",
                "underwriting_pd",
            ]
        ],
        on="application_id",
        how="left",
    ).merge(
        customers_df[["customer_id", "employment_category", "income_category", "annual_income", "region"]],
        on="customer_id",
        how="left",
    ).merge(
        products_df,
        on="product_id",
        how="left",
    )

    # Realistic offer pull-through (~94.5% -> cleanly 10,000 disbursed loans)
    pull_through_score = rng.random(len(approved_apps)) - np.where(approved_apps["credit_tier"] == "Subprime", 0.04, 0.0)
    keep_idx = np.argsort(-pull_through_score)[:10_000]
    disbursed = approved_apps.iloc[np.sort(keep_idx)].reset_index(drop=True)

    n_loans = len(disbursed)
    loan_ids = [f"LN-{i:06d}" for i in range(1, n_loans + 1)]

    # Disbursement date: 1-5 days after decision_date, capped at ORIGINATION_END_DATE (2025-06-30)
    disb_lags = rng.integers(1, 6, size=n_loans)
    disb_dates = [
        min(ORIGINATION_END_DATE, d + timedelta(days=int(lag)))
        for d, lag in zip(disbursed["decision_date"], disb_lags)
    ]

    # Principal amount (slight haircut for high-DTI / subprime counter-offers)
    haircut = np.where(
        (disbursed["credit_tier"] == "Subprime") | (disbursed["dti_ratio"] > 45.0),
        rng.uniform(0.82, 0.98, size=n_loans),
        1.0,
    )
    principal_amounts = np.clip(
        np.round(disbursed["requested_amount"].values * haircut, -2),
        disbursed["min_amount"].values,
        disbursed["max_amount"].values,
    )
    tenures = disbursed["requested_tenure_months"].values.astype(int)

    # Risk-based interest rate pricing
    tier_spread = disbursed["credit_tier"].map(
        {"Super-Prime": -2.4, "Prime": -0.4, "Near-Prime": 2.7, "Subprime": 6.4}
    ).values
    tenure_spread = (tenures - 24) / 12.0 * 0.35
    interest_rates = np.clip(
        np.round(
            disbursed["base_interest_rate"].values
            + tier_spread
            + tenure_spread
            + rng.normal(0, 0.45, size=n_loans),
            2,
        ),
        disbursed["min_interest_rate"].values,
        disbursed["max_interest_rate"].values,
    )

    monthly_r = interest_rates / 1200.0
    pmts = np.round(
        principal_amounts * (monthly_r * (1.0 + monthly_r) ** tenures) / ((1.0 + monthly_r) ** tenures - 1.0),
        2,
    )
    orig_fees = np.round(principal_amounts * (disbursed["origination_fee_pct"].values / 100.0), 2)
    maturity_dates = [add_months(d, int(t)) for d, t in zip(disb_dates, tenures)]

    # Compute realistic loan-level distress propensity driven by domain risk factors
    tier_risk = disbursed["credit_tier"].map(
        {"Super-Prime": -1.45, "Prime": -0.45, "Near-Prime": 0.65, "Subprime": 1.62}
    ).values
    prod_risk = disbursed["product_id"].map(
        {
            "PROD-01": 0.32,   # Personal Unsecured (higher risk)
            "PROD-02": -0.68,  # Auto Finance (secured, lower risk)
            "PROD-03": -0.52,  # Home Improvement (lower risk)
            "PROD-04": 0.48,   # SMB Working Capital (elevated risk + high ticket)
            "PROD-05": -0.05,  # Education
            "PROD-06": 0.22,   # Debt Consolidation
        }
    ).values
    emp_risk = disbursed["employment_category"].map(
        {
            "Salaried - Public Sector": -0.48,
            "Salaried - Corporate": -0.22,
            "Self-Employed": 0.18,
            "Small Business Owner": 0.26,
            "Gig / Contract": 0.56,
            "Unemployed / Transitional": 0.92,
        }
    ).values
    # Strong tenure correlation with delinquency (longer tenures carry noticeably higher risk)
    tenure_risk = (tenures - 24) / 12.0 * 0.28
    dti_risk = np.maximum(0.0, disbursed["dti_ratio"].values - 32.0) * 0.045
    inc_risk = disbursed["income_category"].map(
        {
            "Low (<$35K)": 0.38,
            "Lower-Middle ($35K-$60K)": 0.16,
            "Middle ($60K-$100K)": 0.0,
            "Upper-Middle ($100K-$150K)": -0.18,
            "High ($150K+)": -0.35,
        }
    ).values
    # Vintage macro shift: Q3-Q4 2024 cohorts experienced elevated stress; H1 2025 tightened
    vintage_risk = np.array(
        [
            0.46 if date(2024, 7, 1) <= d <= date(2024, 12, 31)
            else (-0.18 if d >= date(2025, 1, 1) else 0.0)
            for d in disb_dates
        ]
    )

    distress_logit = (
        -2.72
        + tier_risk
        + prod_risk
        + emp_risk
        + tenure_risk
        + dti_risk
        + inc_risk
        + vintage_risk
        + rng.normal(0, 0.35, size=n_loans)
    )
    # Probability of reaching 90+ DPD default (scaled by loan seasoning / eligible months)
    base_default_prob = sigmoid(distress_logit)

    # Pre-allocate Python lists for fast schedule & repayment construction
    sched_rows: list[tuple] = []
    repay_rows: list[tuple] = []
    loan_statuses: list[str] = []

    sched_seq = 1
    repay_seq = 1
    loss_sev_arr = disbursed["target_loss_severity"].values
    credit_tier_arr = disbursed["credit_tier"].values

    for i in range(n_loans):
        lid = loan_ids[i]
        d_date = disb_dates[i]
        p_amt = float(principal_amounts[i])
        rate_m = float(monthly_r[i])
        n_m = int(tenures[i])
        pmt = float(pmts[i])

        # Build exact amortization schedule
        bal = p_amt
        loan_sched = []
        for k in range(1, n_m + 1):
            due_dt = add_months(d_date, k)
            interest_due = round(bal * rate_m, 2)
            if k == n_m:
                principal_due = round(bal, 2)
                total_due = round(principal_due + interest_due, 2)
                closing_bal = 0.0
            else:
                principal_due = round(pmt - interest_due, 2)
                if principal_due > bal:
                    principal_due = round(bal, 2)
                total_due = round(principal_due + interest_due, 2)
                closing_bal = round(bal - principal_due, 2)
            sid = f"SCH-{sched_seq:07d}"
            sched_seq += 1
            rec = (sid, lid, k, due_dt, round(bal, 2), principal_due, interest_due, total_due, closing_bal)
            sched_rows.append(rec)
            loan_sched.append(rec)
            bal = closing_bal

        # Identify installments due on or before AS_OF_DATE (2025-12-31)
        due_installments = [r for r in loan_sched if r[3] <= AS_OF_DATE]
        n_due = len(due_installments)

        # Eligible installments for 90+ DPD default (due_date <= 2025-10-02)
        default_cutoff = AS_OF_DATE - timedelta(days=DEFAULT_DPD_THRESHOLD)
        eligible_default_idx = [idx for idx, r in enumerate(due_installments) if r[3] <= default_cutoff]

        # Seasoning adjustment: longer-seasoned loans have more opportunity to default
        seasoning_factor = min(1.0, max(0.30, len(eligible_default_idx) / 11.0))
        p_def = float(np.clip(base_default_prob[i] * seasoning_factor, 0.003, 0.58))
        p_60_89 = float(np.clip(base_default_prob[i] * 0.16, 0.002, 0.10))
        p_30_59 = float(np.clip(base_default_prob[i] * 0.24, 0.004, 0.14))
        p_1_29 = float(np.clip(base_default_prob[i] * 0.32, 0.008, 0.18))
        p_prepay = 0.11 if credit_tier_arr[i] == "Super-Prime" else (0.065 if credit_tier_arr[i] == "Prime" else 0.015)

        u = rng.random()
        outcome = "current"
        if len(eligible_default_idx) >= 1 and u < p_def:
            outcome = "default"
        elif n_due >= 3 and u < (p_def + p_60_89):
            # Needs an installment 60-89 days before AS_OF_DATE
            outcome = "dpd_60_89"
        elif n_due >= 2 and u < (p_def + p_60_89 + p_30_59):
            outcome = "dpd_30_59"
        elif n_due >= 1 and u < (p_def + p_60_89 + p_30_59 + p_1_29):
            outcome = "dpd_1_29"
        elif n_due >= 4 and n_due < n_m and rng.random() < p_prepay:
            outcome = "prepay"

        # Choose default / delinquency onset index
        stop_idx = n_due  # Default: pay all due installments
        if outcome == "default":
            # Realistic hazard curve peaking around MOB 3-9
            m = len(eligible_default_idx)
            mob_weights = np.array([1.4 if 2 <= idx <= 8 else (0.95 if idx < 2 else 0.65) for idx in range(m)], dtype=float)
            mob_weights /= mob_weights.sum()
            stop_idx = int(rng.choice(eligible_default_idx, p=mob_weights))
        elif outcome == "dpd_60_89":
            cands = [idx for idx, r in enumerate(due_installments) if 60 <= (AS_OF_DATE - r[3]).days <= 89]
            stop_idx = cands[0] if cands else n_due
            if not cands:
                outcome = "current"
        elif outcome == "dpd_30_59":
            cands = [idx for idx, r in enumerate(due_installments) if 30 <= (AS_OF_DATE - r[3]).days <= 59]
            stop_idx = cands[0] if cands else n_due
            if not cands:
                outcome = "current"
        elif outcome == "dpd_1_29":
            cands = [idx for idx, r in enumerate(due_installments) if 1 <= (AS_OF_DATE - r[3]).days <= 29]
            stop_idx = cands[0] if cands else n_due
            if not cands:
                outcome = "current"
        elif outcome == "prepay":
            stop_idx = int(rng.integers(3, n_due))

        # Simulate repayments for installments 0 .. stop_idx - 1
        principal_repaid_cum = 0.0
        paid_by_sched: dict[str, float] = {}

        # Primary channel preference per loan
        pref_channel = rng.choice(
            ["Auto-Debit ACH", "Online Portal", "Mobile App", "Bank Transfer"],
            p=[0.52, 0.22, 0.18, 0.08] if outcome in ("current", "prepay") else [0.24, 0.30, 0.28, 0.18],
        )

        for idx in range(stop_idx):
            sid, _, k, due_dt, open_b, p_due, i_due, t_due, close_b = due_installments[idx]
            # Late payment probability higher right before distress or for weaker tiers
            late_p = 0.08 if credit_tier_arr[i] in ("Super-Prime", "Prime") else 0.20
            if outcome != "current" and idx >= max(0, stop_idx - 3):
                late_p = 0.55

            if rng.random() < late_p:
                max_delay = max(1, min(24, (AS_OF_DATE - due_dt).days))
                days_late = int(rng.integers(1, max_delay + 1)) if max_delay >= 1 else 0
            else:
                days_late = 0

            pay_dt = due_dt + timedelta(days=days_late)
            if pay_dt > AS_OF_DATE:
                pay_dt = due_dt
                days_late = 0
            if pay_dt < d_date:
                pay_dt = d_date

            late_fee = 25.0 if days_late > 5 else 0.0
            p_type = "Late" if days_late > 0 else "Scheduled"
            amt_paid = round(p_due + i_due + late_fee, 2)

            rid = f"PAY-{repay_seq:07d}"
            repay_seq += 1
            repay_rows.append(
                (rid, lid, sid, pay_dt, amt_paid, p_due, i_due, late_fee, p_type, pref_channel, days_late, True)
            )
            principal_repaid_cum = round(principal_repaid_cum + p_due, 2)
            paid_by_sched[sid] = round(p_due + i_due, 2)

        # Handle prepayment lump sum at stop_idx
        if outcome == "prepay":
            sid, _, k, due_dt, open_b, p_due, i_due, t_due, close_b = due_installments[stop_idx]
            rem_principal = round(p_amt - principal_repaid_cum, 2)
            pay_dt = min(AS_OF_DATE, due_dt)
            amt_paid = round(rem_principal + i_due, 2)
            rid = f"PAY-{repay_seq:07d}"
            repay_seq += 1
            repay_rows.append(
                (rid, lid, sid, pay_dt, amt_paid, rem_principal, i_due, 0.0, "Prepayment", "Bank Transfer", 0, True)
            )
            principal_repaid_cum = p_amt
            # Mark all due installments as satisfied since loan is paid off
            for r in due_installments[stop_idx:]:
                paid_by_sched[r[0]] = r[7]

        # Handle occasional partial payment on stop_idx for delinquent / defaulted loans
        elif outcome in ("default", "dpd_60_89", "dpd_30_59", "dpd_1_29"):
            if rng.random() < 0.28:
                sid, _, k, due_dt, open_b, p_due, i_due, t_due, close_b = due_installments[stop_idx]
                part_frac = float(rng.uniform(0.25, 0.65))
                part_total = round(t_due * part_frac, 2)
                # Banking waterfall: interest paid first, remainder to principal
                i_paid = round(min(i_due, part_total), 2)
                p_paid = round(max(0.0, part_total - i_paid), 2)
                max_delay = max(0, min(20, (AS_OF_DATE - due_dt).days))
                days_late = int(rng.integers(1, max_delay + 1)) if max_delay >= 1 else 0
                pay_dt = min(AS_OF_DATE, due_dt + timedelta(days=days_late))
                rid = f"PAY-{repay_seq:07d}"
                repay_seq += 1
                repay_rows.append(
                    (rid, lid, sid, pay_dt, round(p_paid + i_paid, 2), p_paid, i_paid, 0.0, "Partial", pref_channel, days_late, True)
                )
                principal_repaid_cum = round(principal_repaid_cum + p_paid, 2)
                paid_by_sched[sid] = round(p_paid + i_paid, 2)

            # Post-default collections recovery (only for loans reaching 90+ DPD with >= 25 days workout time)
            if outcome == "default":
                first_unpaid_due = due_installments[stop_idx][3]
                default_trigger_dt = first_unpaid_due + timedelta(days=DEFAULT_DPD_THRESHOLD)
                days_in_default = (AS_OF_DATE - default_trigger_dt).days
                if days_in_default >= 25:
                    ead = round(p_amt - principal_repaid_cum, 2)
                    # Higher recovery likelihood and rate for secured products
                    base_rec_rate = 1.0 - float(loss_sev_arr[i])
                    rec_prob = 0.72 if base_rec_rate >= 0.45 else 0.42
                    if ead > 100.0 and rng.random() < rec_prob:
                        # Conditional recovery fraction so portfolio-level recovery aligns with 1 - LGD
                        cond_frac = float(np.clip(rng.normal(base_rec_rate / rec_prob, 0.12), 0.08, 0.78))
                        rec_amt = round(min(ead * 0.90, ead * cond_frac), 2)
                        rec_dt = default_trigger_dt + timedelta(days=int(rng.integers(15, days_in_default + 1)))
                        rid = f"PAY-{repay_seq:07d}"
                        repay_seq += 1
                        repay_rows.append(
                            (
                                rid,
                                lid,
                                None,  # Post-default recovery applies to loan principal, not a specific installment
                                rec_dt,
                                rec_amt,
                                rec_amt,
                                0.0,
                                0.0,
                                "Recovery",
                                "Collections Agency",
                                (rec_dt - first_unpaid_due).days,
                                True,
                            )
                        )
                        principal_repaid_cum = round(principal_repaid_cum + rec_amt, 2)

        # Reconcile authoritative loan_status directly from ledger
        outstanding_p = round(max(0.0, p_amt - principal_repaid_cum), 2)
        if outstanding_p <= ROUNDING_TOLERANCE:
            status = "Paid Off"
        else:
            unpaid_dues = [
                r[3] for r in due_installments if paid_by_sched.get(r[0], 0.0) < (r[7] - ROUNDING_TOLERANCE)
            ]
            dpd = (AS_OF_DATE - min(unpaid_dues)).days if unpaid_dues else 0
            status = "Defaulted" if dpd >= DEFAULT_DPD_THRESHOLD else "Active"
        loan_statuses.append(status)

    loans_df = pd.DataFrame(
        {
            "loan_id": loan_ids,
            "application_id": disbursed["application_id"].values,
            "customer_id": disbursed["customer_id"].values,
            "product_id": disbursed["product_id"].values,
            "assessment_id": disbursed["assessment_id"].values,
            "disbursement_date": disb_dates,
            "maturity_date": maturity_dates,
            "principal_amount": principal_amounts,
            "interest_rate": interest_rates,
            "tenure_months": tenures,
            "monthly_installment": pmts,
            "origination_fee": orig_fees,
            "loan_status": loan_statuses,
            "is_synthetic": True,
        }
    )

    schedule_df = pd.DataFrame(
        sched_rows,
        columns=[
            "schedule_id",
            "loan_id",
            "installment_number",
            "due_date",
            "opening_balance",
            "scheduled_principal",
            "scheduled_interest",
            "total_due",
            "closing_balance",
        ],
    )

    repayments_df = pd.DataFrame(
        repay_rows,
        columns=[
            "repayment_id",
            "loan_id",
            "schedule_id",
            "payment_date",
            "amount_paid",
            "principal_paid",
            "interest_paid",
            "late_fee_paid",
            "payment_type",
            "payment_channel",
            "days_late",
            "is_synthetic",
        ],
    )

    return loans_df, schedule_df, repayments_df


def inject_raw_data_defects(
    rng: np.random.Generator,
    customers_df: pd.DataFrame,
    applications_df: pd.DataFrame,
    assessments_df: pd.DataFrame,
    loans_df: pd.DataFrame,
    repayments_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Inject controlled, documented raw quality defects to demonstrate ETL cleaning."""
    manifest: dict[str, dict[str, int]] = {}

    # 1. Customers raw defects
    c_raw = customers_df.copy()
    miss_inc_idx = rng.choice(c_raw.index, size=215, replace=False)
    c_raw.loc[miss_inc_idx, "annual_income"] = np.nan
    c_raw.loc[miss_inc_idx, "income_category"] = np.nan

    miss_emp_idx = rng.choice(c_raw.index, size=140, replace=False)
    c_raw.loc[miss_emp_idx, "employment_category"] = np.nan

    case_reg_idx = rng.choice(c_raw.index, size=165, replace=False)
    c_raw.loc[case_reg_idx[:85], "region"] = c_raw.loc[case_reg_idx[:85], "region"].str.upper() + " "
    c_raw.loc[case_reg_idx[85:], "region"] = " " + c_raw.loc[case_reg_idx[85:], "region"].str.lower()

    case_emp_idx = rng.choice(c_raw.dropna(subset=["employment_category"]).index, size=120, replace=False)
    c_raw.loc[case_emp_idx, "employment_category"] = "  " + c_raw.loc[case_emp_idx, "employment_category"].str.lower()

    # Extreme invalid sentinel outliers (age / income)
    bad_age_idx = rng.choice(c_raw.index, size=14, replace=False)
    c_raw.loc[bad_age_idx[:7], "age"] = -9
    c_raw.loc[bad_age_idx[7:], "age"] = 148

    bad_inc_pool = c_raw.dropna(subset=["annual_income"]).index
    bad_inc_idx = rng.choice(bad_inc_pool, size=12, replace=False)
    c_raw.loc[bad_inc_idx[:6], "annual_income"] = -15000.0
    c_raw.loc[bad_inc_idx[6:], "annual_income"] = 99_999_999.0

    dup_c = c_raw.sample(n=78, random_state=42)
    c_raw = pd.concat([c_raw, dup_c], ignore_index=True)
    manifest["customers"] = {
        "injected_missing_annual_income": 215,
        "injected_missing_employment_category": 140,
        "injected_region_casing_whitespace": 165,
        "injected_employment_casing_whitespace": 120,
        "injected_invalid_age_outliers": 14,
        "injected_invalid_income_outliers": 12,
        "injected_duplicate_rows": 78,
    }

    # 2. Applications raw defects
    a_raw = applications_df.copy()
    miss_ch_idx = rng.choice(a_raw.index, size=130, replace=False)
    a_raw.loc[miss_ch_idx, "application_channel"] = np.nan

    miss_purp_idx = rng.choice(a_raw.index, size=95, replace=False)
    a_raw.loc[miss_purp_idx, "loan_purpose"] = np.nan

    case_st_idx = rng.choice(a_raw.index, size=150, replace=False)
    a_raw.loc[case_st_idx[:75], "application_status"] = a_raw.loc[case_st_idx[:75], "application_status"].str.lower() + " "
    a_raw.loc[case_st_idx[75:], "application_status"] = a_raw.loc[case_st_idx[75:], "application_status"].str.upper()

    dup_a = a_raw.sample(n=96, random_state=43)
    a_raw = pd.concat([a_raw, dup_a], ignore_index=True)
    manifest["loan_applications"] = {
        "injected_missing_channel": 130,
        "injected_missing_purpose": 95,
        "injected_status_casing_whitespace": 150,
        "injected_duplicate_rows": 96,
    }

    # 3. Credit assessments raw defects
    ca_raw = assessments_df.copy()
    miss_util_idx = rng.choice(ca_raw.index, size=115, replace=False)
    ca_raw.loc[miss_util_idx, "credit_utilization_pct"] = np.nan

    bad_score_idx = rng.choice(ca_raw.index, size=16, replace=False)
    ca_raw.loc[bad_score_idx[:8], "credit_score"] = 999
    ca_raw.loc[bad_score_idx[8:], "credit_score"] = 0

    dup_ca = ca_raw.sample(n=64, random_state=44)
    ca_raw = pd.concat([ca_raw, dup_ca], ignore_index=True)
    manifest["credit_assessments"] = {
        "injected_missing_utilization": 115,
        "injected_invalid_credit_scores": 16,
        "injected_duplicate_rows": 64,
    }

    # 4. Loans raw defects (duplicates & whitespace in loan_status)
    l_raw = loans_df.copy()
    ws_l_idx = rng.choice(l_raw.index, size=85, replace=False)
    l_raw.loc[ws_l_idx, "loan_status"] = " " + l_raw.loc[ws_l_idx, "loan_status"] + " "
    dup_l = l_raw.sample(n=45, random_state=45)
    l_raw = pd.concat([l_raw, dup_l], ignore_index=True)
    manifest["loans"] = {
        "injected_status_whitespace": 85,
        "injected_duplicate_rows": 45,
    }

    # 5. Repayments raw defects
    r_raw = repayments_df.copy()
    miss_pch_idx = rng.choice(r_raw.index, size=260, replace=False)
    r_raw.loc[miss_pch_idx, "payment_channel"] = np.nan

    case_pt_idx = rng.choice(r_raw.index, size=190, replace=False)
    r_raw.loc[case_pt_idx, "payment_type"] = r_raw.loc[case_pt_idx, "payment_type"].str.upper()

    dup_r = r_raw.sample(n=185, random_state=46)
    r_raw = pd.concat([r_raw, dup_r], ignore_index=True)
    manifest["repayments"] = {
        "injected_missing_payment_channel": 260,
        "injected_payment_type_casing": 190,
        "injected_duplicate_rows": 185,
    }

    return c_raw, a_raw, ca_raw, l_raw, r_raw, manifest


def run_generation() -> None:
    """Generate complete raw synthetic lending datasets and save to data/raw/."""
    DATA_RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(RANDOM_SEED)

    products_df = pd.DataFrame(LOAN_PRODUCTS)
    products_df["is_synthetic"] = True

    print("[1/5] Generating synthetic customers...")
    customers_df, base_credit_scores = generate_customers(rng)

    print("[2/5] Generating synthetic loan applications & credit assessments...")
    applications_df, assessments_df = generate_applications_and_assessments(
        rng, customers_df, base_credit_scores, products_df
    )

    print("[3/5] Generating loans, amortization schedules & 24-month repayment ledger...")
    loans_df, schedule_df, repayments_df = generate_loans_schedules_repayments(
        rng, customers_df, applications_df, assessments_df, products_df
    )

    print("[4/5] Injecting documented raw data defects for ETL cleaning demonstration...")
    c_raw, a_raw, ca_raw, l_raw, r_raw, defect_manifest = inject_raw_data_defects(
        rng, customers_df, applications_df, assessments_df, loans_df, repayments_df
    )

    print("[5/5] Writing raw CSV tables to data/raw/...")
    products_df.to_csv(DATA_RAW_DIR / "loan_products_raw.csv", index=False)
    c_raw.to_csv(DATA_RAW_DIR / "customers_raw.csv", index=False)
    a_raw.to_csv(DATA_RAW_DIR / "loan_applications_raw.csv", index=False)
    ca_raw.to_csv(DATA_RAW_DIR / "credit_assessments_raw.csv", index=False)
    l_raw.to_csv(DATA_RAW_DIR / "loans_raw.csv", index=False)
    schedule_df.to_csv(DATA_RAW_DIR / "repayment_schedule_raw.csv", index=False)
    r_raw.to_csv(DATA_RAW_DIR / "repayments_raw.csv", index=False)

    metadata = {
        "synthetic_disclosure": SYNTHETIC_DATA_LABEL,
        "random_seed": RANDOM_SEED,
        "origination_start_date": ORIGINATION_START_DATE.isoformat(),
        "origination_end_date": ORIGINATION_END_DATE.isoformat(),
        "as_of_date": AS_OF_DATE.isoformat(),
        "clean_row_counts": {
            "loan_products": len(products_df),
            "customers": len(customers_df),
            "loan_applications": len(applications_df),
            "credit_assessments": len(assessments_df),
            "loans": len(loans_df),
            "repayment_schedule": len(schedule_df),
            "repayments": len(repayments_df),
        },
        "raw_row_counts": {
            "loan_products_raw": len(products_df),
            "customers_raw": len(c_raw),
            "loan_applications_raw": len(a_raw),
            "credit_assessments_raw": len(ca_raw),
            "loans_raw": len(l_raw),
            "repayment_schedule_raw": len(schedule_df),
            "repayments_raw": len(r_raw),
        },
        "loan_status_distribution": loans_df["loan_status"].value_counts().to_dict(),
        "application_status_distribution": applications_df["application_status"].value_counts().to_dict(),
        "defect_manifest": defect_manifest,
    }
    with open(DATA_RAW_DIR / "generation_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print("Synthetic raw data generation complete:")
    print(json.dumps(metadata["clean_row_counts"], indent=2))
    print("Application outcomes:", metadata["application_status_distribution"])
    print("Loan statuses:", metadata["loan_status_distribution"])


if __name__ == "__main__":
    run_generation()
