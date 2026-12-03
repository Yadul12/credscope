"""Vercel & ASGI entrypoint for CredScope – Credit Risk & Loan Portfolio Intelligence.

Mounts the full 8-page Streamlit 1.68 application inside a FastAPI ASGI container
for native Vercel Functions (Fluid Compute + WebSockets) deployment while keeping
``streamlit run streamlit_app.py`` fully supported for local analytics workflows.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
import streamlit as st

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


app.mount("/", streamlit_app)
