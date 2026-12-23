"""Small Streamlit UI helpers: CSS loading, hero banner, KPI cards, notes."""
from __future__ import annotations

import html

import streamlit as st

from .config import APP_SUBTITLE, APP_TITLE, BASE_DIR


def load_css() -> None:
    css = (BASE_DIR / "assets" / "style.css").read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def hero() -> None:
    st.markdown(f"<div class='hero'><h1>{APP_TITLE}</h1><p class='sub'>{html.escape(APP_SUBTITLE)}</p></div>",
                unsafe_allow_html=True)


def section(title: str, desc: str = "") -> None:
    st.header(title)
    if desc:
        st.markdown(f"<p class='section-desc'>{html.escape(desc)}</p>", unsafe_allow_html=True)


def kpis(items: list[tuple[str, object, str]]) -> None:
    cards = "".join(
        f"<div class='kpi'><div class='v'>{html.escape(str(v))}</div><div class='l'>{html.escape(l)}</div>"
        + (f"<div class='h'>{html.escape(h)}</div>" if h else "") + "</div>"
        for l, v, h in items)
    st.markdown(f"<div class='kpi-grid'>{cards}</div>", unsafe_allow_html=True)


def note(text: str) -> None:
    st.markdown(f"<div class='note'>{html.escape(text)}</div>", unsafe_allow_html=True)


def empty_state(text: str) -> None:
    st.markdown(f"<div class='empty'>{html.escape(text)}</div>", unsafe_allow_html=True)


def insight_card(category: str, text: str) -> None:
    st.markdown(f"<div class='insight'><b>{html.escape(category)}</b><br>{html.escape(text)}</div>", unsafe_allow_html=True)


def plot(fig, key: str, empty: str = "This chart needs data that is not available for the current selection.") -> None:
    if fig is None:
        empty_state(empty)
        return
    try:
        st.plotly_chart(fig, width="stretch", key=key)
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, key=key)


def table(df, **kw) -> None:
    try:
        st.dataframe(df, width="stretch", hide_index=True, **kw)
    except Exception:
        st.dataframe(df, use_container_width=True, hide_index=True, **kw)

def placeholder_kpis() -> None:
    """Display KPI cards before datasets are uploaded."""
    kpis([
        ("Titles", "—", "Upload CSV files to calculate"),
        ("Movies", "—", "Waiting for data"),
        ("TV Shows", "—", "Waiting for data"),
        ("Platforms", "0 / 3", "Netflix, Disney+ and Prime Video"),
        ("Unique Genres", "—", "Waiting for data"),
        ("Countries", "—", "Waiting for data"),
        ("Release Years", "—", "Waiting for data"),
        ("Missing Cells", "—", "Waiting for data"),
        ("Possible Duplicates", "—", "Waiting for data"),
    ])