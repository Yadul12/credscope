"""Reusable Plotly chart styling and Streamlit UI helpers for CredScope."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from src.app_utils.data_loader import load_metric_definitions_markdown

PALETTE = {
    "navy": "#0F2942",
    "blue": "#1D4ED8",
    "teal": "#0F766E",
    "amber": "#D97706",
    "red": "#DC2626",
    "purple": "#7C3AED",
    "sky": "#0284C7",
    "slate": "#475569",
    "green": "#15803D",
}

BUCKET_COLORS = {
    "Paid Off": "#64748B",
    "Current (0 DPD)": "#15803D",
    "1-29 DPD": "#EAB308",
    "30-59 DPD": "#F97316",
    "60-89 DPD": "#EA580C",
    "90+ DPD (Default)": "#DC2626",
}


def style_plotly(fig: go.Figure, height: int = 380, legend_top: bool = True) -> go.Figure:
    """Apply crisp, theme-adaptive layout styling to Plotly charts."""
    fig.update_layout(
        height=height,
        margin=dict(l=16, r=16, t=36, b=16),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=12),
        hoverlabel=dict(font_size=12),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            title_text="",
        )
        if legend_top
        else dict(title_text=""),
    )
    fig.update_xaxes(showgrid=False, zeroline=False)
    fig.update_yaxes(showgrid=True, gridcolor="rgba(148,163,184,0.22)", zeroline=False)
    return fig


def fmt_usd(val: float, compact: bool = True) -> str:
    if compact:
        if abs(val) >= 1_000_000:
            return f"${val / 1_000_000:,.2f}M"
        if abs(val) >= 1_000:
            return f"${val / 1_000:,.1f}K"
    return f"${val:,.2f}"


@st.dialog("Canonical metric definitions & governance", width="large")
def open_metric_definitions_dialog() -> None:
    """Side/modal dialog presenting exact numerator, denominator, and date logic."""
    st.markdown(load_metric_definitions_markdown())


def render_page_toolbar(subtitle: str, active_summary: str) -> None:
    """Consistent subtitle + active filter summary + Metric Definitions button."""
    with st.container(horizontal=True, vertical_alignment="center"):
        with st.container(gap=None):
            st.caption(f"{subtitle} · {active_summary}")
        with st.container(horizontal=True, horizontal_alignment="right", width="content"):
            if st.button(
                "Metric definitions",
                icon=":material/menu_book:",
                type="secondary",
                key="btn_open_metric_defs",
            ):
                open_metric_definitions_dialog()


def check_empty_filter(df, entity: str = "loans") -> bool:
    if len(df) == 0:
        st.warning(
            f"No {entity} match the currently selected sidebar filters. "
            "Use **Reset filters** in the sidebar to restore the full portfolio.",
            icon=":material/filter_alt_off:",
            title="Empty filter slice",
        )
        return True
    return False
