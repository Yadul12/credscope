"""QA Test Suite 5: Streamlit 8-Page Application Headless AppTest Verification."""

from __future__ import annotations

from pathlib import Path
from streamlit.testing.v1 import AppTest

ENTRYPOINT = str((Path(__file__).resolve().parent.parent / "streamlit_app.py"))

ALL_PAGES = [
    "app_pages/01_executive_overview.py",
    "app_pages/02_loan_applications.py",
    "app_pages/03_loan_disbursements.py",
    "app_pages/04_repayment_performance.py",
    "app_pages/05_delinquency_default.py",
    "app_pages/06_customer_segmentation.py",
    "app_pages/07_vintage_analysis.py",
    "app_pages/08_business_insights.py",
]


def test_streamlit_all_8_pages_render_without_exceptions():
    at = AppTest.from_file(ENTRYPOINT, default_timeout=45).run()
    assert not at.exception, f"Default page raised exception: {at.exception}"
    assert len(at.metric) >= 8

    for page_path in ALL_PAGES[1:]:
        at.switch_page(page_path).run(timeout=45)
        assert not at.exception, f"Page {page_path} raised exception: {at.exception}"


def test_streamlit_sidebar_filter_updates_kpis():
    at = AppTest.from_file(ENTRYPOINT, default_timeout=45).run()
    assert not at.exception
    initial_disb = at.metric[0].value

    # Filter to SMB Working Capital only
    at.multiselect(key="flt_products").select("SMB Working Capital").run(timeout=45)
    assert not at.exception
    filtered_disb = at.metric[0].value
    assert filtered_disb != initial_disb
    assert "$55.47M" in filtered_disb
