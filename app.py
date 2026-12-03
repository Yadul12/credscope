"""Vercel & ASGI entrypoint for CredScope – Credit Risk & Loan Portfolio Intelligence.

Mounts the full 8-page Streamlit 1.68 application inside a FastAPI ASGI container
for native Vercel Functions (Fluid Compute + WebSockets) deployment while keeping
``streamlit run streamlit_app.py`` fully supported for local analytics workflows.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, RedirectResponse
import streamlit as st

from src.config import DOCS_DIR, EXCEL_WORKBOOK_PATH, GITHUB_EXCEL_RAW_URL, REPORTS_DIR

STREAMLIT_SCRIPT = Path(__file__).resolve().parent / "streamlit_app.py"

streamlit_app = st.App(STREAMLIT_SCRIPT)
app = FastAPI(
    title="CredScope – Credit Risk & Loan Portfolio Intelligence",
    lifespan=streamlit_app.lifespan(),
)


@app.get("/api/health")
async def health() -> dict[str, str]:
    """Lightweight health check endpoint for uptime probes and deployment verification."""
    return {
        "status": "ok",
        "service": "credscope",
        "as_of_date": "2025-12-31",
        "data_disclosure": "100% synthetic lending dataset for analytical demonstration",
    }


@app.get("/api/downloads/executive-report.md")
async def download_executive_report() -> FileResponse:
    """Stateless download endpoint for the Executive BI Report."""
    path = REPORTS_DIR / "CredScope_Executive_BI_Report.md"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Executive BI report not found.")
    return FileResponse(
        path=path,
        media_type="text/markdown; charset=utf-8",
        filename="CredScope_Executive_BI_Report.md",
    )


@app.get("/api/downloads/metric-definitions.md")
async def download_metric_definitions() -> FileResponse:
    """Stateless download endpoint for the Canonical Metric Definitions."""
    path = DOCS_DIR / "metric_definitions.md"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Metric definitions not found.")
    return FileResponse(
        path=path,
        media_type="text/markdown; charset=utf-8",
        filename="CredScope_Metric_Definitions.md",
    )


@app.get("/api/downloads/excel-workbook.xlsx", response_model=None)
async def download_excel_workbook():
    """Serve local Excel workbook or redirect to GitHub raw deliverable on serverless."""
    if EXCEL_WORKBOOK_PATH.exists():
        return FileResponse(
            path=EXCEL_WORKBOOK_PATH,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename="CredScope_Credit_Risk_Workbook.xlsx",
        )
    return RedirectResponse(url=GITHUB_EXCEL_RAW_URL, status_code=302)


app.mount("/", streamlit_app)
