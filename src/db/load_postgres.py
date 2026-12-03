"""Load CredScope schema, indexes, cleaned CSV data, and analytical views into PostgreSQL."""

from __future__ import annotations

import time
from pathlib import Path

from src.config import DATA_PROCESSED_DIR, SQL_DIR
from src.db.manage_postgres import ensure_portable_postgres_running, get_connection

TABLE_LOAD_ORDER = [
    ("loan_products", "loan_products.csv"),
    ("customers", "customers.csv"),
    ("loan_applications", "loan_applications.csv"),
    ("credit_assessments", "credit_assessments.csv"),
    ("loans", "loans.csv"),
    ("repayment_schedule", "repayment_schedule.csv"),
    ("repayments", "repayments.csv"),
]


def execute_sql_file(conn, sql_path: Path) -> None:
    sql_text = sql_path.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql_text)
    conn.commit()


def load_all() -> dict[str, int]:
    """Create schema, indexes, bulk-load all 7 CSVs via COPY, and create views."""
    t0 = time.perf_counter()
    ensure_portable_postgres_running()

    with get_connection() as conn:
        print("[1/4] Applying schema (sql/01_schema.sql)...")
        execute_sql_file(conn, SQL_DIR / "01_schema.sql")

        print("[2/4] Bulk-loading cleaned CSV tables via PostgreSQL COPY...")
        row_counts: dict[str, int] = {}
        for table_name, filename in TABLE_LOAD_ORDER:
            csv_path = DATA_PROCESSED_DIR / filename
            with conn.cursor() as cur:
                with open(csv_path, "rb") as f:
                    with cur.copy(
                        f"COPY {table_name} FROM STDIN WITH (FORMAT csv, HEADER true, NULL '')"
                    ) as copy:
                        while chunk := f.read(1024 * 1024):
                            copy.write(chunk)
                cur.execute(f"SELECT COUNT(*) FROM {table_name};")
                cnt = int(cur.fetchone()[0])
                row_counts[table_name] = cnt
                print(f"   Loaded {table_name:<22}: {cnt:>8,} rows")
        conn.commit()

        print("[3/4] Creating performance indexes (sql/02_indexes.sql) & running ANALYZE...")
        execute_sql_file(conn, SQL_DIR / "02_indexes.sql")
        with conn.cursor() as cur:
            cur.execute("ANALYZE;")
        conn.commit()

        print("[4/4] Creating analytical views (sql/04_analytical_views.sql)...")
        execute_sql_file(conn, SQL_DIR / "04_analytical_views.sql")

    elapsed = time.perf_counter() - t0
    print(f"PostgreSQL setup & load completed in {elapsed:.2f}s.")
    return row_counts


if __name__ == "__main__":
    load_all()
