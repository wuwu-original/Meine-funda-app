"""Zentrales Dark-Fintech-Designsystem & CSS mit Gamification-Elementen."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

# Farb-Palette (High-Contrast Dark Fintech)
PALETTE = {
    "bg": "#070b14",
    "surface": "#0f172a",
    "surface_alt": "#131e36",
    "border": "rgba(148, 163, 184, 0.16)",
    "text": "#f8fafc",
    "muted": "#94a3b8",
    "emerald": "#00e676",
    "teal": "#2dd4bf",
    "cyan": "#38bdf8",
    "gold": "#fbbf24",
    "amber": "#f59e0b",
    "coral": "#ff5252",
    "purple": "#a855f7",
}

TIER_META: dict[str, dict[str, str]] = {
    "S": {
        "label": "S-TIER · ELITE",
        "icon": "💎",
        "color": "#00e676",
        "bg": "rgba(0, 230, 118, 0.14)",
        "border": "rgba(0, 230, 118, 0.55)",
        "fill": "rgba(0, 230, 118, 0.28)",
    },
    "A": {
        "label": "A-TIER · STARK",
        "icon": "🏆",
        "color": "#fbbf24",
        "bg": "rgba(251, 191, 36, 0.14)",
        "border": "rgba(251, 191, 36, 0.55)",
        "fill": "rgba(251, 191, 36, 0.26)",
    },
    "B": {
        "label": "B-TIER · SOLIDE",
        "icon": "⚡",
        "color": "#38bdf8",
        "bg": "rgba(56, 189, 248, 0.14)",
        "border": "rgba(56, 189, 248, 0.50)",
        "fill": "rgba(56, 189, 248, 0.25)",
    },
    "C": {
        "label": "C-TIER · NEUTRAL",
        "icon": "⚠️",
        "color": "#f59e0b",
        "bg": "rgba(245, 158, 11, 0.14)",
        "border": "rgba(245, 158, 11, 0.50)",
        "fill": "rgba(245, 158, 11, 0.24)",
    },
    "D": {
        "label": "D-TIER · RISKANT",
        "icon": "🔴",
        "color": "#ff5252",
        "bg": "rgba(255, 82, 82, 0.14)",
        "border": "rgba(255, 82, 82, 0.50)",
        "fill": "rgba(255, 82, 82, 0.24)",
    },
    "N/A": {
        "label": "KEIN SCORE",
        "icon": "➖",
        "color": "#94a3b8",
        "bg": "rgba(148, 163, 184, 0.10)",
        "border": "rgba(148, 163, 184, 0.30)",
        "fill": "rgba(148, 163, 184, 0.18)",
    },
}


def score_color(score: float | None) -> str:
    if score is None or score != score:
        return PALETTE["muted"]
    if score >= 80:
        return PALETTE["emerald"]
    if score >= 68:
        return PALETTE["gold"]
    if score >= 54:
        return PALETTE["cyan"]
    if score >= 40:
        return PALETTE["amber"]
    return PALETTE["coral"]


def inject_theme_css() -> None:
    st.markdown(
        """
<style>
/* Haupt-Canvas: tiefes Obsidian mit subtilen Ambient-Glows */
.stApp {
    background-color: #070b14 !important;
    background-image:
        radial-gradient(circle at 12% 8%, rgba(0, 230, 118, 0.08) 0%, transparent 38%),
        radial-gradient(circle at 88% 12%, rgba(56, 189, 248, 0.09) 0%, transparent 40%),
        radial-gradient(circle at 50% 95%, rgba(168, 85, 247, 0.06) 0%, transparent 45%);
    color: #f8fafc !important;
}

[data-testid="stAppViewContainer"] {
    background-color: transparent !important;
}

[data-testid="stHeader"] {
    background-color: rgba(7, 11, 20, 0.72) !important;
    backdrop-filter: blur(10px);
    border-bottom: 1px solid rgba(148, 163, 184, 0.10);
}

/* Sidebar im modernen Fintech-Look */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0b1120 0%, #070b14 100%) !important;
    border-right: 1px solid rgba(148, 163, 184, 0.14);
}

.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1460px;
}

/* Moderne Tab-Leiste */
.stTabs [data-baseweb="tab-list"] {
    gap: 8px;
    background-color: rgba(15, 23, 42, 0.65);
    padding: 6px;
    border-radius: 12px;
    border: 1px solid rgba(148, 163, 184, 0.14);
}
.stTabs [data-baseweb="tab"] {
    border-radius: 8px !important;
    padding: 8px 16px !important;
    font-weight: 600 !important;
    color: #94a3b8 !important;
}
.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, rgba(0, 230, 118, 0.18), rgba(56, 189, 248, 0.18)) !important;
    color: #f8fafc !important;
    border: 1px solid rgba(0, 230, 118, 0.35) !important;
}

/* Hero-Banner für die gewählte Aktie */
.hero-card {
    background: linear-gradient(135deg, rgba(15, 23, 42, 0.94) 0%, rgba(19, 30, 54, 0.88) 100%);
    border: 1px solid rgba(148, 163, 184, 0.18);
    border-radius: 16px;
    padding: 20px 24px;
    margin-bottom: 18px;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
}
.hero-top {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
}
.hero-title {
    font-size: 1.7rem;
    font-weight: 800;
    color: #f8fafc;
    margin: 0;
    letter-spacing: -0.02em;
}
.hero-sub {
    color: #94a3b8;
    font-size: 0.9rem;
    margin-top: 4px;
}
.hero-price {
    font-size: 1.9rem;
    font-weight: 800;
    color: #f8fafc;
    letter-spacing: -0.02em;
    line-height: 1.1;
}

/* Gamified Tier-Badge & Score-Box */
.tier-box {
    display: inline-flex;
    align-items: center;
    gap: 12px;
    padding: 10px 16px;
    border-radius: 14px;
    font-weight: 800;
}
.tier-score-num {
    font-size: 1.75rem;
    line-height: 1;
    font-weight: 900;
}
.tier-label-text {
    font-size: 0.72rem;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    opacity: 0.95;
}

/* Achievement / Signal Badges */
.badge-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 14px;
}
.badge-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 11px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 700;
    letter-spacing: 0.01em;
}

/* High-Contrast KPI Cards */
.kpi-card {
    background: linear-gradient(180deg, rgba(15, 23, 42, 0.92) 0%, rgba(11, 17, 32, 0.92) 100%);
    border: 1px solid rgba(148, 163, 184, 0.15);
    border-top: 3px solid var(--accent, #38bdf8);
    border-radius: 14px;
    padding: 14px 16px;
    margin-bottom: 12px;
    transition: transform 0.15s ease, border-color 0.15s ease;
    box-shadow: 0 6px 18px rgba(0, 0, 0, 0.25);
}
.kpi-card:hover {
    transform: translateY(-2px);
    border-color: var(--accent, #38bdf8);
}
.kpi-label {
    font-size: 0.74rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #94a3b8;
    margin-bottom: 6px;
}
.kpi-value {
    font-size: 1.55rem;
    font-weight: 800;
    color: #f8fafc;
    line-height: 1.15;
}
.kpi-sub {
    font-size: 0.78rem;
    font-weight: 600;
    margin-top: 6px;
    color: var(--sub-color, #94a3b8);
}

/* 5-Säulen Progress-Bars */
.pillar-row {
    margin-bottom: 12px;
}
.pillar-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    margin-bottom: 5px;
    font-size: 0.86rem;
}
.pillar-name {
    font-weight: 700;
    color: #e2e8f0;
}
.pillar-desc {
    color: #64748b;
    font-size: 0.75rem;
    margin-left: 6px;
}
.pillar-val {
    font-weight: 800;
    font-size: 0.92rem;
}
.pillar-track {
    width: 100%;
    height: 10px;
    background: rgba(148, 163, 184, 0.14);
    border-radius: 999px;
    overflow: hidden;
}
.pillar-fill {
    height: 100%;
    border-radius: 999px;
    transition: width 0.35s ease;
}

/* 52W Range Bar */
.range-box {
    background: rgba(15, 23, 42, 0.85);
    border: 1px solid rgba(148, 163, 184, 0.15);
    border-radius: 12px;
    padding: 12px 16px;
    margin-bottom: 12px;
}
.range-track {
    position: relative;
    height: 8px;
    background: linear-gradient(90deg, #ff5252 0%, #fbbf24 50%, #00e676 100%);
    border-radius: 999px;
    margin: 10px 0 6px 0;
}
.range-dot {
    position: absolute;
    top: -5px;
    width: 18px;
    height: 18px;
    border-radius: 50%;
    background: #f8fafc;
    border: 3px solid #070b14;
    box-shadow: 0 0 10px rgba(248, 250, 252, 0.8);
    transform: translateX(-50%);
}

/* Section Divider */
.section-kicker {
    font-size: 0.75rem;
    font-weight: 800;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #38bdf8;
    margin-bottom: 2px;
}
</style>
""",
        unsafe_allow_html=True,
    )


def apply_dark_plotly_layout(fig: go.Figure, height: int | None = None, show_legend: bool = True) -> go.Figure:
    layout_kwargs: dict = dict(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15, 23, 42, 0.55)",
        font=dict(color="#e2e8f0", family="sans-serif"),
        margin=dict(l=12, r=12, t=34, b=12),
        showlegend=show_legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        xaxis=dict(gridcolor="rgba(148, 163, 184, 0.10)", zerolinecolor="rgba(148, 163, 184, 0.16)"),
        yaxis=dict(gridcolor="rgba(148, 163, 184, 0.10)", zerolinecolor="rgba(148, 163, 184, 0.16)"),
    )
    if height is not None:
        layout_kwargs["height"] = height
    fig.update_layout(**layout_kwargs)
    return fig
