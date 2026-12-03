"""Central configuration and domain constants for CredScope.

All data generated and analyzed in CredScope is 100% SYNTHETIC and simulated
for credit risk and loan portfolio analytics demonstration purposes.
"""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_RAW_DIR = DATA_DIR / "raw"
DATA_PROCESSED_DIR = DATA_DIR / "processed"
DATA_APP_CACHE_DIR = DATA_DIR / "app_cache"
SQL_DIR = PROJECT_ROOT / "sql"
EXCEL_DIR = PROJECT_ROOT / "excel"
EXCEL_WORKBOOK_PATH = EXCEL_DIR / "CredScope_Credit_Risk_Workbook.xlsx"
GITHUB_EXCEL_RAW_URL = (
    "https://github.com/Yadul12/credscope/raw/main/excel/CredScope_Credit_Risk_Workbook.xlsx"
)
POWERBI_DIR = PROJECT_ROOT / "powerbi"
POWERBI_DATA_DIR = POWERBI_DIR / "data"
REPORTS_DIR = PROJECT_ROOT / "reports"
DOCS_DIR = PROJECT_ROOT / "docs"
SCREENSHOTS_DIR = DOCS_DIR / "screenshots"
DIAGRAMS_DIR = DOCS_DIR / "diagrams"
NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"

# Synthetic dataset disclosure
SYNTHETIC_DATA_LABEL = (
    "SYNTHETIC DATASET — All borrowers, applications, loans, repayment histories, "
    "and default outcomes are synthetically generated for analytical demonstration."
)

# Portfolio calendar parameters
RANDOM_SEED = 20251231
ORIGINATION_START_DATE = date(2024, 1, 1)
ORIGINATION_END_DATE = date(2025, 6, 30)  # 18 monthly origination vintages
AS_OF_DATE = date(2025, 12, 31)           # Valuation snapshot date (24-month portfolio history)

# Target dataset scale
TARGET_CUSTOMERS = 10_000
TARGET_APPLICATIONS = 15_000
TARGET_DISBURSED_LOANS = 10_000

# Credit risk thresholds (Basel III / IFRS 9 Stage 3 aligned)
DEFAULT_DPD_THRESHOLD = 90
PAR30_DPD_THRESHOLD = 30
PAR60_DPD_THRESHOLD = 60
PAR90_DPD_THRESHOLD = 90
ROUNDING_TOLERANCE = 0.05  # $0.05 tolerance for fully-paid installment checks

# PostgreSQL connection configuration (override via environment variables)
PG_HOST = os.getenv("CREDSCOPE_PG_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("CREDSCOPE_PG_PORT", "55432"))
PG_DATABASE = os.getenv("CREDSCOPE_PG_DB", "credscope")
PG_USER = os.getenv("CREDSCOPE_PG_USER", "postgres")
PG_PASSWORD = os.getenv("CREDSCOPE_PG_PASSWORD", "credscope_dev")

# Ordered categorical definitions
CREDIT_TIER_ORDER = ["Subprime", "Near-Prime", "Prime", "Super-Prime"]
INCOME_CATEGORY_ORDER = [
    "Low (<$35K)",
    "Lower-Middle ($35K-$60K)",
    "Middle ($60K-$100K)",
    "Upper-Middle ($100K-$150K)",
    "High ($150K+)",
]
EMPLOYMENT_CATEGORY_ORDER = [
    "Salaried - Public Sector",
    "Salaried - Corporate",
    "Self-Employed",
    "Small Business Owner",
    "Gig / Contract",
    "Unemployed / Transitional",
]
DELINQUENCY_BUCKET_ORDER = [
    "Paid Off",
    "Current (0 DPD)",
    "1-29 DPD",
    "30-59 DPD",
    "60-89 DPD",
    "90+ DPD (Default)",
]
TENURE_OPTIONS = [12, 24, 36, 48, 60]
REGION_OPTIONS = ["Northeast", "Midwest", "South", "West"]

# Loan product catalog
LOAN_PRODUCTS = [
    {
        "product_id": "PROD-01",
        "product_code": "PERS",
        "product_name": "Personal Unsecured",
        "product_category": "Consumer Unsecured",
        "is_secured": False,
        "min_amount": 2000.0,
        "max_amount": 35000.0,
        "base_interest_rate": 14.50,
        "min_interest_rate": 10.50,
        "max_interest_rate": 24.50,
        "allowed_tenures": "12,24,36,48",
        "origination_fee_pct": 2.50,
        "target_loss_severity": 0.78,
    },
    {
        "product_id": "PROD-02",
        "product_code": "AUTO",
        "product_name": "Auto Finance",
        "product_category": "Consumer Secured",
        "is_secured": True,
        "min_amount": 8000.0,
        "max_amount": 60000.0,
        "base_interest_rate": 8.50,
        "min_interest_rate": 5.90,
        "max_interest_rate": 14.50,
        "allowed_tenures": "24,36,48,60",
        "origination_fee_pct": 1.00,
        "target_loss_severity": 0.42,
    },
    {
        "product_id": "PROD-03",
        "product_code": "HOME",
        "product_name": "Home Improvement",
        "product_category": "Property Linked",
        "is_secured": True,
        "min_amount": 5000.0,
        "max_amount": 50000.0,
        "base_interest_rate": 10.20,
        "min_interest_rate": 7.20,
        "max_interest_rate": 16.50,
        "allowed_tenures": "24,36,48,60",
        "origination_fee_pct": 1.50,
        "target_loss_severity": 0.50,
    },
    {
        "product_id": "PROD-04",
        "product_code": "SMBW",
        "product_name": "SMB Working Capital",
        "product_category": "Small Business",
        "is_secured": False,
        "min_amount": 10000.0,
        "max_amount": 100000.0,
        "base_interest_rate": 15.80,
        "min_interest_rate": 11.50,
        "max_interest_rate": 25.00,
        "allowed_tenures": "12,24,36,48",
        "origination_fee_pct": 3.00,
        "target_loss_severity": 0.72,
    },
    {
        "product_id": "PROD-05",
        "product_code": "EDUC",
        "product_name": "Education Loan",
        "product_category": "Consumer Unsecured",
        "is_secured": False,
        "min_amount": 3000.0,
        "max_amount": 40000.0,
        "base_interest_rate": 9.80,
        "min_interest_rate": 6.80,
        "max_interest_rate": 15.50,
        "allowed_tenures": "24,36,48,60",
        "origination_fee_pct": 1.00,
        "target_loss_severity": 0.68,
    },
    {
        "product_id": "PROD-06",
        "product_code": "DCON",
        "product_name": "Debt Consolidation",
        "product_category": "Consumer Unsecured",
        "is_secured": False,
        "min_amount": 5000.0,
        "max_amount": 45000.0,
        "base_interest_rate": 12.80,
        "min_interest_rate": 8.90,
        "max_interest_rate": 21.50,
        "allowed_tenures": "24,36,48,60",
        "origination_fee_pct": 2.00,
        "target_loss_severity": 0.75,
    },
]


def classify_credit_tier(score: float) -> str:
    """Map FICO-like credit score (300-850) to standard credit tier."""
    if score < 580:
        return "Subprime"
    if score < 660:
        return "Near-Prime"
    if score < 740:
        return "Prime"
    return "Super-Prime"


def classify_income_category(annual_income: float) -> str:
    """Map annual gross income (USD) into standardized income bracket."""
    if annual_income < 35_000:
        return "Low (<$35K)"
    if annual_income < 60_000:
        return "Lower-Middle ($35K-$60K)"
    if annual_income < 100_000:
        return "Middle ($60K-$100K)"
    if annual_income < 150_000:
        return "Upper-Middle ($100K-$150K)"
    return "High ($150K+)"


def classify_delinquency_bucket(dpd: int, loan_status: str) -> str:
    """Map Days Past Due (DPD) and loan status to mutually exclusive bucket."""
    if loan_status == "Paid Off":
        return "Paid Off"
    if dpd <= 0:
        return "Current (0 DPD)"
    if dpd < 30:
        return "1-29 DPD"
    if dpd < 60:
        return "30-59 DPD"
    if dpd < 90:
        return "60-89 DPD"
    return "90+ DPD (Default)"
