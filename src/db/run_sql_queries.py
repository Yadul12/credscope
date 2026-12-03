"""Parse and execute all 38 analytical SQL queries against PostgreSQL.

Saves structured verified results to reports/sql_query_results.json and
generates a formatted catalog at reports/sql_query_catalog.md.
"""

from __future__ import annotations

import json
import re
import time
from decimal import Decimal
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from src.config import REPORTS_DIR, SQL_DIR, SYNTHETIC_DATA_LABEL
from src.db.manage_postgres import ensure_portable_postgres_running, get_connection


def parse_analytical_queries(sql_path: Path = SQL_DIR / "05_analytical_queries.sql") -> list[dict]:
    """Parse structured metadata blocks and SQL statements from 05_analytical_queries.sql."""
    text = sql_path.read_text(encoding="utf-8")
    blocks = re.split(r"(?=-- >>> QUERY_ID:)", text)
    queries = []
    for block in blocks:
        if "-- >>> QUERY_ID:" not in block:
            continue
        meta = {}
        sql_lines = []
        for line in block.splitlines():
            m = re.match(r"^-- >>> ([A-Z_]+):\s*(.*)$", line.strip())
            if m:
                meta[m.group(1).lower()] = m.group(2).strip()
            else:
                sql_lines.append(line)
        sql_body = "\n".join(sql_lines).strip()
        if sql_body:
            meta["sql"] = sql_body
            queries.append(meta)
    return queries


def _json_safe(val):
    if isinstance(val, Decimal):
        return float(val)
    if isinstance(val, (date, datetime)):
        return val.isoformat()
    if pd.isna(val):
        return None
    return val


def run_all_queries() -> list[dict]:
    """Execute every parsed SQL query against PostgreSQL and write JSON + Markdown outputs."""
    ensure_portable_postgres_running()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    queries = parse_analytical_queries()
    results = []

    with get_connection() as conn:
        for q in queries:
            t0 = time.perf_counter()
            with conn.cursor() as cur:
                cur.execute(q["sql"])
                cols = [desc.name for desc in cur.description]
                rows = cur.fetchall()
            elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

            records = [
                {col: _json_safe(val) for col, val in zip(cols, row)}
                for row in rows
            ]
            entry = {
                "query_id": q["query_id"],
                "title": q["title"],
                "business_question": q["business_question"],
                "explanation": q["explanation"],
                "expected_interpretation": q["expected_interpretation"],
                "row_count": len(records),
                "execution_ms": elapsed_ms,
                "columns": cols,
                "rows": records,
            }
            results.append(entry)
            print(f"  {q['query_id']} | {len(records):>3} rows | {elapsed_ms:>6.1f} ms | {q['title']}")

    # Write JSON artifact
    out_json = REPORTS_DIR / "sql_query_results.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(
            {
                "synthetic_disclosure": SYNTHETIC_DATA_LABEL,
                "total_queries_executed": len(results),
                "results": results,
            },
            f,
            indent=2,
        )

    # Write Markdown catalog with top-row sample previews
    md_lines = [
        "# CredScope — Executed PostgreSQL Analytical Query Catalog (38 Queries)",
        "",
        f"> **Notice:** {SYNTHETIC_DATA_LABEL}",
        "",
        f"All **{len(results)} queries** in [`sql/05_analytical_queries.sql`](../sql/05_analytical_queries.sql) were executed live against PostgreSQL 16 with zero errors.",
        "",
    ]
    for r in results:
        md_lines.append(f"## {r['query_id']}: {r['title']}")
        md_lines.append(f"- **Business Question:** {r['business_question']}")
        md_lines.append(f"- **SQL Approach:** {r['explanation']}")
        md_lines.append(f"- **Expected Interpretation:** {r['expected_interpretation']}")
        md_lines.append(f"- **Execution:** `{r['row_count']}` rows in `{r['execution_ms']} ms`")
        md_lines.append("")
        if r["rows"]:
            preview_df = pd.DataFrame(r["rows"][:8])
            md_lines.append(preview_df.to_markdown(index=False))
            if r["row_count"] > 8:
                md_lines.append(f"\n*Showing first 8 of {r['row_count']} rows.*")
        md_lines.append("")

    out_md = REPORTS_DIR / "sql_query_catalog.md"
    out_md.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"\nAll {len(results)} PostgreSQL queries succeeded. Saved {out_json.name} and {out_md.name}.")
    return results


if __name__ == "__main__":
    run_all_queries()
