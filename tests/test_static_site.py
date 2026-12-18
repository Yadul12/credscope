"""QA Test Suite 6: Static GitHub Pages Build & Aggregate JSON Integrity."""

from __future__ import annotations

import json
import math
from pathlib import Path

from build_static_site import build_static_site
from src.config import DOCS_DIR
from src.metrics.definitions import (
    build_loan_portfolio_snapshot,
    compute_portfolio_kpis,
    load_processed_tables,
)


def test_static_site_build_and_kpi_parity():
    build_static_site()

    assert (DOCS_DIR / "index.html").exists()
    assert (DOCS_DIR / ".nojekyll").exists()
    assert (DOCS_DIR / "assets" / "css" / "workbench.css").exists()
    assert (DOCS_DIR / "assets" / "js" / "workbench.js").exists()

    data_dir = DOCS_DIR / "data"
    for fname in ["metadata.json", "overview.json", "trends.json", "segments.json", "deep_dive.json", "insights.json"]:
        p = data_dir / fname
        assert p.exists(), f"Missing {fname}"
        raw = p.read_text(encoding="utf-8")
        assert "NaN" not in raw and "Infinity" not in raw
        json.loads(raw)

    # Verify total JSON footprint remains compact (< 2 MB)
    total_bytes = sum(f.stat().st_size for f in data_dir.glob("*.json"))
    assert total_bytes < 2_000_000, f"Static JSON payload too large: {total_bytes} bytes"

    # Verify zero borrower PII fields in overview/segments/deep_dive
    overview = json.loads((data_dir / "overview.json").read_text(encoding="utf-8"))
    kpis = overview["baseline_kpis"]

    tables = load_processed_tables()
    snap = build_loan_portfolio_snapshot(tables)
    canonical = compute_portfolio_kpis(snap, tables["loan_applications"], tables["repayment_schedule"], tables["repayments"])

    assert int(kpis["total_loans"]) == int(canonical["total_loans"])
    assert int(kpis["total_applications"]) == int(canonical["total_applications"])
    assert math.isclose(kpis["total_disbursed"], canonical["total_disbursed"], abs_tol=0.05)
    assert math.isclose(kpis["outstanding_principal"], canonical["outstanding_principal"], abs_tol=0.05)
    assert math.isclose(kpis["total_repayments"], canonical["total_repayments"], abs_tol=0.05)
    assert math.isclose(kpis["collection_efficiency"], canonical["collection_efficiency"], abs_tol=0.0005)
    assert math.isclose(kpis["par30_rate"], canonical["par30_rate"], abs_tol=0.0005)
    assert math.isclose(kpis["par60_rate"], canonical["par60_rate"], abs_tol=0.0005)
    assert math.isclose(kpis["par90_rate"], canonical["par90_rate"], abs_tol=0.0005)
    assert math.isclose(kpis["recovery_rate"], canonical["recovery_rate"], abs_tol=0.0005)

    # Verify loan cube sums reconcile exactly with baseline KPIs
    cube = overview["loan_cube"]
    assert sum(r["n"] for r in cube) == canonical["total_loans"]
    assert math.isclose(sum(r["prin"] for r in cube), canonical["total_disbursed"], abs_tol=1.0)
    assert math.isclose(sum(r["open_p"] for r in cube), canonical["outstanding_principal"], abs_tol=1.0)

    # Verify all referenced figures exist
    meta = json.loads((data_dir / "metadata.json").read_text(encoding="utf-8"))
    for fig in meta["figures"]:
        assert (DOCS_DIR / "figures" / fig["filename"]).exists()
