"""End-to-end CredScope build & verification pipeline runner.

Usage:
    python run_all.py
"""

from __future__ import annotations

import subprocess
import sys


STEPS = [
    ("1/7 Generating synthetic lending data...", [sys.executable, "-m", "src.data_generation.generate_data"]),
    ("2/7 Cleaning raw feeds & running data quality audit...", [sys.executable, "-m", "src.etl.clean_data"]),
    ("3/7 Loading PostgreSQL schema, indexes, data & views...", [sys.executable, "-m", "src.db.load_postgres"]),
    ("4/7 Executing all 38 PostgreSQL analytical queries...", [sys.executable, "-m", "src.db.run_sql_queries"]),
    ("5/7 Exporting Power BI star-schema CSV datasets...", [sys.executable, "-m", "src.powerbi.export_powerbi"]),
    ("6/7 Building & verifying 9-sheet Excel workbook...", [sys.executable, "-m", "src.excel.build_excel_workbook"]),
    ("7/7 Generating ER & Architecture diagrams + running pytest...", [sys.executable, "-m", "src.utils.generate_diagrams"]),
]


def main() -> None:
    for label, cmd in STEPS:
        print(f"\n=== {label} ===")
        subprocess.run(cmd, check=True)
    print("\n=== Running automated pytest QA suite ===")
    subprocess.run([sys.executable, "-m", "pytest", "-v"], check=True)
    print("\nCredScope end-to-end build & QA verification succeeded!")


if __name__ == "__main__":
    main()
