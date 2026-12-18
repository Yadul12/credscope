"""
CredScope Static GitHub Pages Builder.

Exports pre-computed, canonical credit risk & loan portfolio analytics from
CredScope's verified Parquet cache / Python metrics engine into compact JSON
snapshots and copies the static HTML/CSS/JS workbench into `docs/`.

IMPORTANT: Preserves existing markdown docs, diagrams, and screenshots in `docs/`.
"""

from __future__ import annotations

import json
import math
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (  # noqa: E402
    AS_OF_DATE,
    CREDIT_TIER_ORDER,
    DATA_APP_CACHE_DIR,
    DATA_PROCESSED_DIR,
    DELINQUENCY_BUCKET_ORDER,
    DIAGRAMS_DIR,
    DOCS_DIR,
    EMPLOYMENT_CATEGORY_ORDER,
    REPORTS_DIR,
    ROUNDING_TOLERANCE,
    SCREENSHOTS_DIR,
    SYNTHETIC_DATA_LABEL,
)
from src.metrics.definitions import (  # noqa: E402
    build_loan_portfolio_snapshot,
    compute_portfolio_kpis,
    load_processed_tables,
)

STATIC_SRC_DIR = PROJECT_ROOT / "static_site"


def _sanitize(obj: Any) -> Any:
    """Recursively convert NumPy/Pandas scalars and NaN/Inf to strict JSON types."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {str(k): _sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        val = float(obj)
        if math.isnan(val) or math.isinf(val):
            return None
        return round(val, 4)
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if pd.isna(obj):
        return None
    return obj


def _write_json(path: Path, payload: Any) -> None:
    clean = _sanitize(payload)
    path.write_text(json.dumps(clean, ensure_ascii=False, allow_nan=False, separators=(",", ":")), encoding="utf-8")


def _load_canonical_frames() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Load verified Parquet cache when present, else compute from processed CSVs."""
    snap_p = DATA_APP_CACHE_DIR / "snapshot.parquet"
    apps_p = DATA_APP_CACHE_DIR / "applications.parquet"
    mo_p = DATA_APP_CACHE_DIR / "monthly_repayments.parquet"
    rep_p = DATA_APP_CACHE_DIR / "repayments_slim.parquet"

    if snap_p.exists() and apps_p.exists() and mo_p.exists() and rep_p.exists():
        snap = pd.read_parquet(snap_p)
        apps = pd.read_parquet(apps_p)
        monthly_rep = pd.read_parquet(mo_p)
        repayments = pd.read_parquet(rep_p)
        for col in ("disbursement_date", "maturity_date", "last_payment_date"):
            if col in snap.columns:
                snap[col] = pd.to_datetime(snap[col])
        apps["application_date"] = pd.to_datetime(apps["application_date"])
        apps["decision_date"] = pd.to_datetime(apps["decision_date"])
        repayments["payment_date"] = pd.to_datetime(repayments["payment_date"])

        # Canonical baseline KPIs from snapshot
        open_mask = snap["derived_status"] != "Paid Off"
        total_disb = float(snap["principal_amount"].sum())
        open_p = float(snap.loc[open_mask, "outstanding_principal"].sum())
        sched_due = float(snap["scheduled_total_due"].sum())
        eff_coll = float(snap["effective_collected_due"].sum())
        ead_total = float(snap.loc[snap["is_default"], "ead_amount"].sum())
        total_rec = float(snap["recovery_amount_paid"].sum())
        par30_bal = float(snap.loc[snap["is_par30"], "outstanding_principal"].sum())
        par60_bal = float(snap.loc[snap["is_par60"], "outstanding_principal"].sum())
        par90_bal = float(snap.loc[snap["is_par90"], "outstanding_principal"].sum())
        n_apps = int(len(apps))
        n_approved = int((apps["application_status"] == "Approved").sum())
        n_loans = int(len(snap))
        kpis = {
            "total_applications": n_apps,
            "approved_applications": n_approved,
            "rejected_applications": int((apps["application_status"] == "Rejected").sum()),
            "withdrawn_applications": int((apps["application_status"] == "Withdrawn").sum()),
            "loan_approval_rate": round(n_approved / n_apps, 6),
            "disbursement_pull_through_rate": round(n_loans / n_approved, 6),
            "total_loans": n_loans,
            "active_loans": int((snap["derived_status"] == "Active").sum()),
            "paid_off_loans": int((snap["derived_status"] == "Paid Off").sum()),
            "defaulted_loans": int(snap["is_default"].sum()),
            "total_disbursed": round(total_disb, 2),
            "outstanding_principal": round(open_p, 2),
            "total_repayments": round(float(snap["total_amount_paid"].sum()), 2),
            "total_principal_paid": round(float(snap["total_principal_paid"].sum()), 2),
            "total_interest_paid": round(float(snap["total_interest_paid"].sum()), 2),
            "total_late_fees": round(float(snap["total_late_fees_paid"].sum()), 2),
            "total_recoveries": round(total_rec, 2),
            "scheduled_due_total": round(sched_due, 2),
            "regular_collected_due": round(eff_coll, 2),
            "collection_efficiency": round(eff_coll / sched_due, 6) if sched_due > 0 else 0.0,
            "default_rate_count": round(float(snap["is_default"].mean()), 6),
            "par30_balance": round(par30_bal, 2),
            "par60_balance": round(par60_bal, 2),
            "par90_balance": round(par90_bal, 2),
            "par30_rate": round(par30_bal / open_p, 6) if open_p > 0 else 0.0,
            "par60_rate": round(par60_bal / open_p, 6) if open_p > 0 else 0.0,
            "par90_rate": round(par90_bal / open_p, 6) if open_p > 0 else 0.0,
            "ead_total": round(ead_total, 2),
            "recovery_rate": round(total_rec / ead_total, 6) if ead_total > 0 else 0.0,
            "weighted_avg_interest_rate": round(float((snap["principal_amount"] * snap["interest_rate"]).sum()) / total_disb, 4),
        }
        return snap, apps, monthly_rep, repayments, kpis

    # Fallback: build from processed CSVs
    tables = load_processed_tables(DATA_PROCESSED_DIR)
    snap = build_loan_portfolio_snapshot(tables, AS_OF_DATE)
    as_of_ts = pd.Timestamp(AS_OF_DATE)
    sched = tables["repayment_schedule"]
    repay = tables["repayments"]
    reg_rep = repay[(repay["payment_date"] <= as_of_ts) & (repay["payment_type"] != "Recovery")]
    prepay_loans = set(repay[(repay["payment_date"] <= as_of_ts) & (repay["payment_type"] == "Prepayment")]["loan_id"])
    sched_due = sched[sched["due_date"] <= as_of_ts].copy()
    paid_by_sid = (
        reg_rep.dropna(subset=["schedule_id"])
        .groupby("schedule_id", as_index=False)
        .apply(lambda g: (g["principal_paid"] + g["interest_paid"]).sum(), include_groups=False)
        .rename(columns={None: "paid"})
    )
    sched_due_m = sched_due.merge(paid_by_sid, on="schedule_id", how="left")
    sched_due_m["paid"] = sched_due_m["paid"].fillna(0.0)
    sched_due_m["eff_coll"] = np.where(
        sched_due_m["loan_id"].isin(prepay_loans),
        sched_due_m["total_due"],
        np.minimum(sched_due_m["total_due"], sched_due_m["paid"]),
    )
    snap["effective_collected_due"] = snap["loan_id"].map(sched_due_m.groupby("loan_id")["eff_coll"].sum()).fillna(0.0).round(2)
    first_missed = (
        sched_due_m[sched_due_m["paid"] < (sched_due_m["total_due"] - ROUNDING_TOLERANCE)]
        .groupby("loan_id", as_index=False)["installment_number"]
        .min()
        .rename(columns={"installment_number": "first_missed_mob"})
    )
    snap = snap.merge(first_missed, on="loan_id", how="left")

    apps = (
        tables["loan_applications"]
        .merge(tables["loan_products"][["product_id", "product_name", "product_category"]], on="product_id", how="left")
        .merge(tables["customers"][["customer_id", "region", "income_category", "employment_category"]], on="customer_id", how="left")
        .merge(
            tables["credit_assessments"][["application_id", "credit_score", "credit_tier", "dti_ratio", "internal_risk_grade", "underwriting_pd"]],
            on="application_id",
            how="left",
        )
        .merge(tables["loans"][["application_id", "loan_id", "principal_amount", "disbursement_date"]], on="application_id", how="left")
    )
    apps["application_month"] = apps["application_date"].dt.to_period("M").astype(str)
    apps["is_disbursed"] = apps["loan_id"].notna()
    apps = apps.rename(columns={"principal_amount": "disbursed_amount"})

    s_m = (
        sched_due.assign(calendar_month=lambda d: d["due_date"].dt.to_period("M").astype(str))
        .groupby("calendar_month", as_index=False)
        .agg(installments_due=("schedule_id", "count"), total_scheduled_due=("total_due", "sum"))
    )
    r_asof = repay[repay["payment_date"] <= as_of_ts].copy()
    r_m = (
        r_asof.assign(calendar_month=lambda d: d["payment_date"].dt.to_period("M").astype(str))
        .groupby("calendar_month", as_index=False)
        .agg(
            total_transactions=("repayment_id", "count"),
            total_cash_collected=("amount_paid", "sum"),
            principal_collected=("principal_paid", "sum"),
            interest_collected=("interest_paid", "sum"),
            late_fees_collected=("late_fee_paid", "sum"),
            regular_installment_collected=(
                "amount_paid",
                lambda s: (r_asof.loc[s.index, "principal_paid"] + r_asof.loc[s.index, "interest_paid"])[
                    r_asof.loc[s.index, "payment_type"].isin(["Scheduled", "Late", "Partial"])
                ].sum(),
            ),
            prepayments_collected=("amount_paid", lambda s: s[r_asof.loc[s.index, "payment_type"] == "Prepayment"].sum()),
            recoveries_collected=("amount_paid", lambda s: s[r_asof.loc[s.index, "payment_type"] == "Recovery"].sum()),
            avg_days_late=("days_late", "mean"),
        )
    )
    monthly_rep = s_m.merge(r_m, on="calendar_month", how="left").fillna(0.0).sort_values("calendar_month")
    monthly_rep["cash_collection_ratio_pct"] = (
        monthly_rep["regular_installment_collected"] / monthly_rep["total_scheduled_due"].replace(0, np.nan) * 100
    ).fillna(0.0).round(2)

    kpis = compute_portfolio_kpis(snap, apps, sched, repay, AS_OF_DATE)
    return snap, apps, monthly_rep, r_asof, kpis


def _build_loan_and_app_cubes(snap: pd.DataFrame, apps: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    """Build compact pre-aggregated cubes for exact client-side filtering."""
    bucket_idx_map = {b: i for i, b in enumerate(DELINQUENCY_BUCKET_ORDER)}
    work = snap.copy()
    work["b_idx"] = work["delinquency_bucket"].map(bucket_idx_map).fillna(1).astype(int)
    work["wair_num"] = work["principal_amount"] * work["interest_rate"]
    work["open_p"] = np.where(work["derived_status"] != "Paid Off", work["outstanding_principal"], 0.0)
    work["p30_bal"] = np.where(work["is_par30"], work["outstanding_principal"], 0.0)
    work["p60_bal"] = np.where(work["is_par60"], work["outstanding_principal"], 0.0)
    work["p90_bal"] = np.where(work["is_par90"], work["outstanding_principal"], 0.0)

    loan_cube = []
    for (m, p, t, r), grp in work.groupby(["origination_month", "product_name", "credit_tier", "region"], sort=True):
        bc = [0] * 6
        bb = [0.0] * 6
        for b_i, b_grp in grp.groupby("b_idx"):
            idx = int(b_i)
            bc[idx] = int(len(b_grp))
            bb[idx] = round(float(b_grp["open_p"].sum()), 2)
        loan_cube.append(
            {
                "m": str(m),
                "p": str(p),
                "t": str(t),
                "r": str(r),
                "n": int(len(grp)),
                "act": int((grp["derived_status"] == "Active").sum()),
                "po": int((grp["derived_status"] == "Paid Off").sum()),
                "def": int(grp["is_default"].sum()),
                "prin": round(float(grp["principal_amount"].sum()), 2),
                "open_p": round(float(grp["open_p"].sum()), 2),
                "paid": round(float(grp["total_amount_paid"].sum()), 2),
                "prin_p": round(float(grp["total_principal_paid"].sum()), 2),
                "int_p": round(float(grp["total_interest_paid"].sum()), 2),
                "fee_p": round(float(grp["total_late_fees_paid"].sum()), 2),
                "rec": round(float(grp["recovery_amount_paid"].sum()), 2),
                "sdue": round(float(grp["scheduled_total_due"].sum()), 2),
                "ecoll": round(float(grp["effective_collected_due"].sum()), 2),
                "inst": int(grp["installments_due_count"].sum()),
                "ontime": int(grp["on_time_installments"].sum()),
                "missed": int(grp["missed_installments_count"].sum()),
                "ead": round(float(grp["ead_amount"].sum()), 2),
                "p30": round(float(grp["p30_bal"].sum()), 2),
                "p60": round(float(grp["p60_bal"].sum()), 2),
                "p90": round(float(grp["p90_bal"].sum()), 2),
                "wair_n": round(float(grp["wair_num"].sum()), 2),
                "bc": bc,
                "bb": bb,
            }
        )

    aw = apps.copy()
    aw["credit_tier"] = aw["credit_tier"].fillna("Unknown")
    aw["region"] = aw["region"].fillna("Unknown")
    app_cube = []
    for (m, p, t, r), grp in aw.groupby(["application_month", "product_name", "credit_tier", "region"], sort=True):
        app_cube.append(
            {
                "m": str(m),
                "p": str(p),
                "t": str(t),
                "r": str(r),
                "apps": int(len(grp)),
                "app": int((grp["application_status"] == "Approved").sum()),
                "rej": int((grp["application_status"] == "Rejected").sum()),
                "wdr": int((grp["application_status"] == "Withdrawn").sum()),
                "disb": int(grp["is_disbursed"].sum()),
                "req": round(float(grp["requested_amount"].sum()), 2),
                "damt": round(float(grp["disbursed_amount"].fillna(0.0).sum()), 2),
            }
        )

    return loan_cube, app_cube


def _parse_findings(md_text: str) -> list[dict]:
    """Parse structured findings from CredScope_Executive_BI_Report.md."""
    findings = []
    blocks = re.split(r"\n### (Finding \d+ — .+)\n", md_text)
    for i in range(1, len(blocks), 2):
        title = blocks[i].strip()
        body = blocks[i + 1]
        def _extract(label: str) -> str:
            m = re.search(rf"-\s*\*\*{re.escape(label)}:\*\*\s*(.+)", body)
            return m.group(1).strip() if m else ""
        findings.append(
            {
                "title": title,
                "trend": _extract("Observed Trend"),
                "figures": _extract("Supporting Figures"),
                "sql_ref": _extract("Relevant SQL Query"),
                "interpretation": _extract("Financial Interpretation"),
                "action": _extract("Recommended Action"),
                "kpi": _extract("Suggested Monitoring KPI"),
            }
        )
    return findings


def build_static_site() -> None:
    snap, apps, monthly_rep, repayments, kpis = _load_canonical_frames()

    # Preserve existing markdown/diagrams/screenshots in docs/; only manage generated web dirs
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    assets_dst = DOCS_DIR / "assets"
    data_dst = DOCS_DIR / "data"
    figures_dst = DOCS_DIR / "figures"
    for d in (assets_dst, data_dst, figures_dst):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)

    # Copy HTML/CSS/JS templates
    shutil.copy2(STATIC_SRC_DIR / "index.html", DOCS_DIR / "index.html")
    shutil.copytree(STATIC_SRC_DIR / "assets", assets_dst, dirs_exist_ok=True)
    (DOCS_DIR / ".nojekyll").write_text("", encoding="utf-8")

    # Copy diagrams & screenshots into docs/figures/
    copied_figures = []
    for src_dir, kind in ((DIAGRAMS_DIR, "Architecture & Schema"), (SCREENSHOTS_DIR, "Reference Visual")):
        if src_dir.exists():
            for p in sorted(src_dir.glob("*.png")):
                shutil.copy2(p, figures_dst / p.name)
                copied_figures.append({"filename": p.name, "label": f"{kind}: {p.stem.replace('_', ' ').title()}"})

    # 1. Overview cubes + baseline KPIs
    loan_cube, app_cube = _build_loan_and_app_cubes(snap, apps)
    _write_json(data_dst / "overview.json", {"baseline_kpis": kpis, "loan_cube": loan_cube, "app_cube": app_cube})

    # 2. Trends
    _write_json(
        data_dst / "trends.json",
        {"monthly_repayments": monthly_rep.sort_values("calendar_month").to_dict(orient="records")},
    )

    # 3. Segments
    rej_df = (
        apps[apps["application_status"] == "Rejected"]
        .groupby("rejection_reason", as_index=False)
        .agg(count=("application_id", "count"))
        .sort_values("count", ascending=False)
    )
    ch_df = (
        apps.groupby("application_channel", as_index=False)
        .agg(
            apps=("application_id", "count"),
            approved=("application_status", lambda s: int((s == "Approved").sum())),
        )
    )
    ch_df["approval_rate_pct"] = (ch_df["approved"] / ch_df["apps"] * 100).round(2)

    pch_df = (
        repayments.groupby("payment_channel", as_index=False)
        .agg(
            txns=("repayment_id", "count"),
            total_paid=("amount_paid", "sum"),
            avg_days_late=("days_late", "mean"),
        )
        .sort_values("total_paid", ascending=False)
    )

    # 50-pt score bands
    sb_bins = [0, 549, 579, 619, 659, 699, 739, 779, 900]
    sb_labels = ["<550", "550-579", "580-619", "620-659", "660-699", "700-739", "740-779", "780+"]
    sb_w = snap.copy()
    sb_w["score_band"] = pd.cut(sb_w["credit_score"], bins=sb_bins, labels=sb_labels, right=True).astype(str)
    sb_df = (
        sb_w.groupby("score_band", as_index=False)
        .agg(
            loans=("loan_id", "count"),
            default_rate_pct=("is_default", lambda s: round(float(s.mean() * 100), 2)),
            avg_apr_pct=("interest_rate", lambda s: round(float(s.mean()), 2)),
        )
    )
    sb_df["order"] = sb_df["score_band"].map({l: i for i, l in enumerate(sb_labels)})
    sb_df = sb_df.sort_values("order").drop(columns=["order"])

    # Employment categories
    emp_rows = []
    for emp in EMPLOYMENT_CATEGORY_ORDER:
        sub = snap[snap["employment_category"] == emp]
        if len(sub) == 0:
            continue
        open_p = float(sub.loc[sub["derived_status"] != "Paid Off", "outstanding_principal"].sum())
        p30 = float(sub.loc[sub["is_par30"], "outstanding_principal"].sum())
        emp_rows.append(
            {
                "employment_category": emp,
                "loans": int(len(sub)),
                "default_rate_pct": round(float(sub["is_default"].mean() * 100), 2),
                "par30_pct": round(p30 / open_p * 100, 2) if open_p > 0 else 0.0,
            }
        )

    _write_json(
        data_dst / "segments.json",
        {
            "rejection_reasons": rej_df.to_dict(orient="records"),
            "application_channels": ch_df.to_dict(orient="records"),
            "payment_channels": pch_df.to_dict(orient="records"),
            "score_bands": sb_df.to_dict(orient="records"),
            "employment_categories": emp_rows,
        },
    )

    # 4. Deep Dive: Tenure, Recovery, DTI Stress, Watchlist Summary, Vintage, Hazard, Calibration
    ten_agg = (
        snap.groupby("tenure_months", as_index=False)
        .agg(
            loans=("loan_id", "count"),
            default_rate_pct=("is_default", lambda s: round(float(s.mean() * 100), 2)),
            dpd30_rate_pct=("is_par30", lambda s: round(float(s.mean() * 100), 2)),
        )
        .sort_values("tenure_months")
    )
    ten_prod = (
        snap.groupby(["product_name", "tenure_months"], as_index=False)
        .agg(default_rate_pct=("is_default", lambda s: round(float(s.mean() * 100), 2)))
        .sort_values(["product_name", "tenure_months"])
    )

    rec_df = (
        snap.groupby(["product_name", "is_secured"], as_index=False)
        .agg(ead=("ead_amount", "sum"), rec=("recovery_amount_paid", "sum"))
    )
    rec_df["recovery_rate_pct"] = np.where(rec_df["ead"] > 0, (rec_df["rec"] / rec_df["ead"] * 100).round(2), 0.0)
    rec_df = rec_df.sort_values("recovery_rate_pct", ascending=False)

    dti_w = snap.copy()
    dti_w["dti_band"] = pd.cut(
        dti_w["dti_ratio"],
        bins=[0, 24.999, 34.999, 44.999, 1000],
        labels=["<25%", "25-34.9%", "35-44.9%", "45%+"],
    ).astype(str)
    dti_df = (
        dti_w.groupby(["credit_tier", "dti_band"], as_index=False)
        .agg(
            loans=("loan_id", "count"),
            default_rate_pct=("is_default", lambda s: round(float(s.mean() * 100), 2)),
        )
    )

    wl_sub = snap[snap["delinquency_bucket"] == "60-89 DPD"]
    total_60_89 = float(wl_sub["outstanding_principal"].sum())
    wl_summary = (
        wl_sub.groupby(["product_name", "credit_tier"], as_index=False)
        .agg(
            loans_60_89_dpd=("loan_id", "count"),
            open_principal=("outstanding_principal", "sum"),
            avg_dti=("dti_ratio", "mean"),
            avg_dpd=("dpd", "mean"),
        )
        .sort_values("open_principal", ascending=False)
    )
    wl_summary["share_of_60_89_pool_pct"] = (wl_summary["open_principal"] / total_60_89 * 100).round(2) if total_60_89 > 0 else 0.0

    # Vintage curves & heatmap
    v = snap[["loan_id", "origination_month", "months_on_book", "is_default", "first_missed_mob"]].copy()
    v["origination_quarter"] = pd.to_datetime(v["origination_month"] + "-01").dt.to_period("Q").astype(str)
    v["default_trigger_mob"] = np.where(
        v["is_default"] & v["first_missed_mob"].notna(),
        np.minimum(v["months_on_book"], v["first_missed_mob"] + 2),
        np.nan,
    )
    q_rows = []
    for qtr, grp in v.groupby("origination_quarter"):
        max_m = int(grp["months_on_book"].min())
        for m in range(1, max_m + 1):
            q_rows.append(
                {
                    "origination_quarter": qtr,
                    "mob": m,
                    "cum_default_rate_pct": round(float(((grp["is_default"]) & (grp["default_trigger_mob"] <= m)).mean() * 100), 2),
                }
            )
    m_rows = []
    for mo, grp in v.groupby("origination_month"):
        max_m = int(grp["months_on_book"].max())
        row = {"Origination Cohort": mo, "Loans": int(len(grp)), "Max MOB": max_m}
        for ck in (3, 6, 9, 12, 15, 18):
            row[f"MOB {ck:02d}"] = (
                round(float(((grp["is_default"]) & (grp["default_trigger_mob"] <= ck)).mean() * 100), 2)
                if max_m >= ck
                else None
            )
        m_rows.append(row)
    m_rows.sort(key=lambda r: r["Origination Cohort"])

    # Time-to-default hazard
    def_only = snap[snap["is_default"] & snap["first_missed_mob"].notna()].copy()
    def_only["mob_onset"] = def_only["first_missed_mob"].astype(int).clip(upper=18)
    haz = def_only.groupby("mob_onset", as_index=False).agg(default_onsets=("loan_id", "count")).sort_values("mob_onset")
    haz["cum_share_pct"] = (haz["default_onsets"].cumsum() / len(def_only) * 100).round(2)
    haz = haz.rename(columns={"mob_onset": "mob"})

    # Risk grade calibration
    grade_df = (
        snap.groupby("internal_risk_grade", as_index=False)
        .agg(
            loans=("loan_id", "count"),
            realized_default_pct=("is_default", lambda s: round(float(s.mean() * 100), 2)),
            avg_predicted_pd_pct=("underwriting_pd", lambda s: round(float(s.mean() * 100), 2)),
        )
        .sort_values("internal_risk_grade")
    )

    _write_json(
        data_dst / "deep_dive.json",
        {
            "tenure_analysis": {"aggregate": ten_agg.to_dict(orient="records"), "by_product": ten_prod.to_dict(orient="records")},
            "recovery_by_product": rec_df.to_dict(orient="records"),
            "dti_stress_matrix": dti_df.to_dict(orient="records"),
            "pre_default_watchlist_summary": wl_summary.to_dict(orient="records"),
            "vintage_quarterly_curves": q_rows,
            "vintage_monthly_matrix": m_rows,
            "time_to_default_hazard": haz.to_dict(orient="records"),
            "risk_grade_calibration": grade_df.to_dict(orient="records"),
        },
    )

    # 5. Insights, SQL Catalog & Reports
    exec_md = (REPORTS_DIR / "CredScope_Executive_BI_Report.md").read_text(encoding="utf-8")
    defs_md = (DOCS_DIR / "metric_definitions.md").read_text(encoding="utf-8")
    dq_audit = json.loads((REPORTS_DIR / "data_quality_audit.json").read_text(encoding="utf-8"))
    sql_payload = json.loads((REPORTS_DIR / "sql_query_results.json").read_text(encoding="utf-8"))
    sql_catalog = [
        {
            "query_id": r["query_id"],
            "title": r["title"],
            "business_question": r["business_question"],
            "explanation": r["explanation"],
            "expected_interpretation": r["expected_interpretation"],
            "row_count": r["row_count"],
            "execution_ms": r["execution_ms"],
            "columns": r.get("columns", []),
            "sample_rows": r.get("rows", [])[:12],
        }
        for r in sql_payload.get("results", [])
    ]

    _write_json(
        data_dst / "insights.json",
        {
            "findings": _parse_findings(exec_md),
            "sql_catalog": sql_catalog,
            "data_quality_audit": dq_audit,
            "executive_report_md": exec_md,
            "metric_definitions_md": defs_md,
        },
    )

    # 6. Metadata
    months = sorted(snap["origination_month"].unique().tolist())
    products = sorted(snap["product_name"].unique().tolist())
    regions = sorted(snap["region"].unique().tolist())
    tiers = [t for t in CREDIT_TIER_ORDER if t in set(snap["credit_tier"])]
    built_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    _write_json(
        data_dst / "metadata.json",
        {
            "project": "CredScope",
            "as_of_date": str(AS_OF_DATE),
            "built_at_utc": built_at,
            "synthetic_disclosure": SYNTHETIC_DATA_LABEL,
            "filters": {"months": months, "products": products, "credit_tiers": tiers, "regions": regions},
            "figures": copied_figures,
            "metric_definitions": {
                "applications": {"name": "Loan Applications & Approval Rate", "formula": "Approved / Total Submitted Applications", "notes": "Includes Approved, Rejected, and Withdrawn statuses; Pull-Through = Disbursed / Approved."},
                "total_disbursed": {"name": "Total Loan Disbursement", "formula": "SUM(loans.principal_amount)", "notes": "Contractual principal across all funded loans originated 2024-01 through 2025-06."},
                "outstanding_principal": {"name": "Outstanding Principal (Open Book)", "formula": "SUM(MAX(0, principal_amount - principal_paid)) for open loans", "notes": "Gross contractual unpaid principal prior to charge-off write-downs as of 2025-12-31."},
                "total_repayments": {"name": "Total Repayments Collected", "formula": "SUM(repayments.amount_paid <= 2025-12-31)", "notes": "Includes principal, interest, late fees, prepayments, and post-default recoveries."},
                "collection_efficiency": {"name": "Collection Efficiency", "formula": "Cohort-Matched Regular Cash Collected / Scheduled Total Due", "notes": "Excludes late fees and post-default recoveries; caps loan prepayments at scheduled due."},
                "default_rate": {"name": "Default Rate (90+ DPD)", "formula": "COUNT(DPD >= 90) / COUNT(Disbursed Loans)", "notes": "Aligned with Basel III / IFRS 9 Stage 3 90-days-past-due definition."},
                "par": {"name": "PAR 30 / PAR 60 / PAR 90", "formula": "SUM(outstanding_principal WHERE DPD >= X) / Total Open Principal", "notes": "Cumulative Portfolio at Risk ratios over open book; PAR 30 >= PAR 60 >= PAR 90 invariant."},
                "recovery_rate": {"name": "Post-Default Recovery Rate", "formula": "SUM(Recovery Payments) / SUM(Exposure at Default)", "notes": "Measures cents recovered per dollar of principal at default (EAD = unpaid principal + recoveries)."},
            },
        },
    )

    # 7. Self-validation
    required = [
        DOCS_DIR / "index.html",
        DOCS_DIR / ".nojekyll",
        assets_dst / "css" / "workbench.css",
        assets_dst / "js" / "workbench.js",
        data_dst / "metadata.json",
        data_dst / "overview.json",
        data_dst / "trends.json",
        data_dst / "segments.json",
        data_dst / "deep_dive.json",
        data_dst / "insights.json",
    ]
    for p in required:
        assert p.exists() and p.stat().st_size > 0 or p.name == ".nojekyll", f"Missing or empty output: {p}"
    for fig in copied_figures:
        assert (figures_dst / fig["filename"]).exists(), f"Missing figure: {fig['filename']}"

    total_json_kb = sum(f.stat().st_size for f in data_dst.glob("*.json")) / 1024.0
    print(f"Built CredScope static workbench in {DOCS_DIR} (JSON payload: {total_json_kb:.1f} KB, figures: {len(copied_figures)})")


if __name__ == "__main__":
    build_static_site()
