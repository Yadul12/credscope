"""QA Test Suite 3: PostgreSQL 38 Analytical Queries & Advanced SQL Coverage."""

from __future__ import annotations

import json
import re

from src.config import REPORTS_DIR, SQL_DIR
from src.db.run_sql_queries import parse_analytical_queries


def test_minimum_35_documented_sql_queries():
    queries = parse_analytical_queries(SQL_DIR / "05_analytical_queries.sql")
    assert len(queries) >= 35, f"Expected >= 35 SQL queries, found {len(queries)}"
    for q in queries:
        assert q.get("query_id")
        assert q.get("title")
        assert q.get("business_question")
        assert q.get("explanation")
        assert q.get("expected_interpretation")
        assert len(q.get("sql", "")) > 40


def test_advanced_sql_techniques_present():
    sql_text = (SQL_DIR / "05_analytical_queries.sql").read_text(encoding="utf-8").upper()
    required_constructs = [
        r"\bWITH\b",
        r"\bOVER\s*\(",
        r"\bROW_NUMBER\s*\(",
        r"\bRANK\s*\(",
        r"\bDENSE_RANK\s*\(",
        r"\bLAG\s*\(",
        r"\bLEAD\s*\(",
        r"\bCASE\b",
        r"\bFILTER\s*\(\s*WHERE\b",
        r"ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW",
        r"\bEXISTS\s*\(",
        r"\bNTILE\s*\(",
    ]
    for pattern in required_constructs:
        assert re.search(pattern, sql_text), f"Missing required advanced SQL construct: {pattern}"


def test_all_executed_sql_results_non_empty():
    res_path = REPORTS_DIR / "sql_query_results.json"
    assert res_path.exists()
    payload = json.loads(res_path.read_text(encoding="utf-8"))
    assert payload["total_queries_executed"] >= 35
    for r in payload["results"]:
        assert r["row_count"] > 0, f"Query {r['query_id']} returned 0 rows."
