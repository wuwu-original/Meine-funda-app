"""Wiederverwendbare Gamification- & Fintech-UI-Komponenten."""

from __future__ import annotations

import html
from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from ui.theme import PALETTE, TIER_META, apply_dark_plotly_layout, score_color


def _is_valid(val: Any) -> bool:
    try:
        return val is not None and not pd.isna(val)
    except Exception:
        return False


def format_large_number(x: Any) -> str:
    try:
        val = float(x)
        if pd.isna(val):
            return "N/A"
        if abs(val) >= 1e12:
            return f"{val / 1e12:.2f} T"
        if abs(val) >= 1e9:
            return f"{val / 1e9:.2f} B"
        if abs(val) >= 1e6:
            return f"{val / 1e6:.2f} M"
        if abs(val) >= 1e3:
            return f"{val / 1e3:.2f} K"
        return f"{val:.2f}"
    except Exception:
        return str(x)


def compute_achievements(info: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Leitet Gamification-Badges aus echten PostgreSQL-Kennzahlen ab.

    Rückgabe: Liste von (Label, Textfarbe, Hintergrundfarbe).
    """
    badges: list[tuple[str, str, str]] = []

    rp2 = info.get("rp2Score")
    if info.get("rp2NewSignal"):
        badges.append(("🆕 Neues RP2-Signal", "#00e676", "rgba(0, 230, 118, 0.18)"))
    elif _is_valid(rp2) and rp2 > 0:
        badges.append((f"🔥 RP2 Aktiv ({rp2:+.1f}%)", "#00e676", "rgba(0, 230, 118, 0.14)"))

    roic_pct = info.get("roicPct")
    if _is_valid(roic_pct) and roic_pct >= 20:
        badges.append(("🏰 High-ROIC Moat", "#fbbf24", "rgba(251, 191, 36, 0.15)"))

    fcf_m = info.get("fcfMarginPct")
    if _is_valid(fcf_m) and fcf_m >= 15:
        badges.append(("💰 Cash Cow", "#2dd4bf", "rgba(45, 212, 191, 0.15)"))

    nd_eb = info.get("netDebtToEbitda")
    de = info.get("debtToEquity")
    if (_is_valid(nd_eb) and nd_eb <= 0) or (_is_valid(de) and 0 <= de <= 0.35):
        badges.append(("🛡️ Fortress Bilanz", "#38bdf8", "rgba(56, 189, 248, 0.15)"))

    rev_g = info.get("revenueGrowthYoY")
    eps_g = info.get("epsGrowthYoY")
    if (_is_valid(rev_g) and rev_g >= 15) and (_is_valid(eps_g) and eps_g >= 15):
        badges.append(("🚀 Hyper-Growth", "#c084fc", "rgba(192, 132, 252, 0.16)"))

    r40 = info.get("ruleOf40")
    if _is_valid(r40) and r40 >= 40:
        badges.append((f"⚡ Rule of 40 ({r40:.0f})", "#38bdf8", "rgba(56, 189, 248, 0.15)"))

    kgv = info.get("trailingPE")
    kbv = info.get("priceToBook")
    if _is_valid(kgv) and 0 < kgv <= 15 and _is_valid(kbv) and 0 < kbv <= 2.5:
        badges.append(("💎 Deep Value", "#00e676", "rgba(0, 230, 118, 0.14)"))

    if info.get("insiderBuying"):
        badges.append(("👥 Insider-Käufe (6M)", "#fbbf24", "rgba(251, 191, 36, 0.15)"))

    div_y = info.get("dividendYieldPct")
    if _is_valid(div_y) and div_y >= 3.0:
        badges.append((f"💵 Dividende {div_y:.1f}%", "#2dd4bf", "rgba(45, 212, 191, 0.15)"))

    tgt_up = info.get("targetUpsidePct")
    opinions = info.get("analystOpinions")
    if _is_valid(tgt_up) and tgt_up >= 20 and (_is_valid(opinions) and opinions >= 5):
        badges.append((f"🎯 Kursziel {tgt_up:+.0f}%", "#00e676", "rgba(0, 230, 118, 0.15)"))

    beat_r = info.get("earningsBeatRatePct")
    eq_cnt = info.get("earningsQuartersCnt")
    if _is_valid(beat_r) and beat_r >= 100 and (_is_valid(eq_cnt) and eq_cnt >= 3):
        badges.append((f"🏅 {int(eq_cnt)}/{int(eq_cnt)} Earnings Beats", "#fbbf24", "rgba(251, 191, 36, 0.16)"))

    rev_net = info.get("epsRevNet30d")
    if _is_valid(rev_net) and rev_net >= 5:
        badges.append((f"📈 Upgrades (+{int(rev_net)} 30T)", "#38bdf8", "rgba(56, 189, 248, 0.15)"))

    short_p = info.get("shortPctFloat")
    if _is_valid(short_p) and short_p >= 10.0:
        badges.append((f"🩳 Short {short_p:.1f}%", "#ff5252", "rgba(255, 82, 82, 0.16)"))

    return badges[:8]


def render_hero_banner(info: dict[str, Any], n_quarters: int = 0, n_years: int = 0) -> None:
    """Modernes Aktien-Hero-Panel mit Preis, Performance, Tier-Rank & Achievement-Badges."""
    name = html.escape(str(info.get("shortName", info.get("symbol", ""))))
    exch_sym = html.escape(str(info.get("exchangeSymbol", info.get("symbol", ""))))
    country = html.escape(str(info.get("country", "Unbekannt")))
    sector = html.escape(str(info.get("sector", "Unbekannt")))
    industry = html.escape(str(info.get("industry", "Unbekannt")))
    curr = html.escape(str(info.get("currency", "USD")))

    price = info.get("currentPrice")
    price_str = f"{price:,.2f} {curr}" if _is_valid(price) else "N/A"

    perf_chips: list[str] = []
    for label, key in [("1M", "monthlyPerfPct"), ("YTD", "ytdPerfPct"), ("1J", "yearlyPerfPct")]:
        v = info.get(key)
        if _is_valid(v):
            c = PALETTE["emerald"] if v >= 0 else PALETTE["coral"]
            bg = "rgba(0,230,118,0.12)" if v >= 0 else "rgba(255,82,82,0.12)"
            perf_chips.append(
                f"<span style='background:{bg}; color:{c}; padding:2px 8px; border-radius:6px; "
                f"font-size:0.78rem; font-weight:700; margin-right:6px;'>{label}: {v:+.1f}%</span>"
            )
    perf_html = "".join(perf_chips)

    tier = str(info.get("scoreTier", "N/A"))
    tmeta = TIER_META.get(tier, TIER_META["N/A"])
    mscore = info.get("masterScore")
    score_str = f"{mscore:.0f}" if _is_valid(mscore) else "–"

    badges = compute_achievements(info)
    badges_html = ""
    if badges:
        pills = "".join(
            f"<span class='badge-pill' style='color:{fg}; background:{bg}; border:1px solid {fg}44;'>"
            f"{html.escape(lbl)}</span>"
            for lbl, fg, bg in badges
        )
        badges_html = f"<div class='badge-row'>{pills}</div>"

    hist_tag = f" · {n_quarters}Q / {n_years}J Statements" if (n_quarters or n_years) else ""

    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-top">
                <div>
                    <div class="section-kicker">{exch_sym} · {country}{hist_tag}</div>
                    <h2 class="hero-title">{name}</h2>
                    <div class="hero-sub">{sector} &rsaquo; {industry}</div>
                </div>
                <div style="display:flex; align-items:center; gap:20px; flex-wrap:wrap;">
                    <div style="text-align:right;">
                        <div class="hero-price">{price_str}</div>
                        <div style="margin-top:6px;">{perf_html}</div>
                    </div>
                    <div class="tier-box" style="background:{tmeta['bg']}; border:1px solid {tmeta['border']}; color:{tmeta['color']};">
                        <span style="font-size:1.7rem;">{tmeta['icon']}</span>
                        <div>
                            <div class="tier-score-num">{score_str}<span style="font-size:0.85rem; opacity:0.7;">/100</span></div>
                            <div class="tier-label-text">{tmeta['label']}</div>
                        </div>
                    </div>
                </div>
            </div>
            {badges_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_grid(cards: list[dict[str, Any]], cols: int = 4) -> None:
    """Rendert kontrastreiche Dark-Fintech-KPI-Karten in einem responsiven Grid."""
    for start in range(0, len(cards), cols):
        row_cards = cards[start : start + cols]
        st_cols = st.columns(len(row_cards))
        for col, card in zip(st_cols, row_cards):
            accent = card.get("accent", PALETTE["cyan"])
            sub_color = card.get("sub_color", PALETTE["muted"])
            label = html.escape(str(card.get("label", "")))
            value = html.escape(str(card.get("value", "N/A")))
            sub = html.escape(str(card.get("sub", "")))
            col.markdown(
                f"""
                <div class="kpi-card" style="--accent:{accent}; --sub-color:{sub_color};">
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value">{value}</div>
                    <div class="kpi-sub">{sub if sub else '&nbsp;'}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_snowflake_radar(scores: dict[str, float | None], tier: str = "B") -> go.Figure:
    """Simply-Wall-St-inspiriertes 5-Säulen-Snowflake-Radar."""
    labels = ["Value", "Quality", "Growth", "Health", "Momentum"]
    vals = [
        float(scores.get(k)) if _is_valid(scores.get(k)) else 0.0
        for k in ("value", "quality", "growth", "health", "momentum")
    ]
    # Polygon schließen
    theta = labels + [labels[0]]
    r = vals + [vals[0]]

    tmeta = TIER_META.get(tier, TIER_META["B"])
    fig = go.Figure()
    fig.add_trace(
        go.Scatterpolar(
            r=r,
            theta=theta,
            fill="toself",
            fillcolor=tmeta["fill"],
            line=dict(color=tmeta["color"], width=3),
            marker=dict(size=7, color=tmeta["color"]),
            hovertemplate="<b>%{theta}</b>: %{r:.1f} / 100<extra></extra>",
        )
    )
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(15, 23, 42, 0.55)",
            radialaxis=dict(
                visible=True,
                range=[0, 100],
                tickvals=[25, 50, 75, 100],
                tickfont=dict(size=10, color="#64748b"),
                gridcolor="rgba(148, 163, 184, 0.18)",
                linecolor="rgba(148, 163, 184, 0.15)",
            ),
            angularaxis=dict(
                tickfont=dict(size=12, color="#f1f5f9", family="sans-serif"),
                gridcolor="rgba(148, 163, 184, 0.18)",
                linecolor="rgba(148, 163, 184, 0.20)",
            ),
        ),
        showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=38, r=38, t=22, b=22),
        height=310,
    )
    return fig


def render_pillar_bars(scores: dict[str, float | None]) -> None:
    """Gamifizierte Neon-Fortschrittsbalken für alle 5 Säulen."""
    specs = [
        ("value", "💎 Value", "RP2, KGV, EV/EBITDA, FCF-Yield"),
        ("quality", "🏰 Quality", "ROIC, ROE, Op. Marge, FCF-Marge"),
        ("growth", "🚀 Growth", "Umsatz-, EPS- & FCF-Wachstum YoY"),
        ("health", "🛡️ Health", "Debt/Equity, Net Debt/EBITDA, Current Ratio"),
        ("momentum", "📈 Momentum", "52W-Position, 1J- & YTD-Trend"),
    ]
    blocks = []
    for key, title, desc in specs:
        raw = scores.get(key)
        valid = _is_valid(raw)
        val = float(raw) if valid else 0.0
        col = score_color(val if valid else None)
        val_txt = f"{val:.0f} / 100" if valid else "N/A"
        width_pct = max(3.0, min(100.0, val)) if valid else 0.0
        blocks.append(
            f"""
            <div class="pillar-row">
                <div class="pillar-head">
                    <div><span class="pillar-name">{title}</span><span class="pillar-desc">{desc}</span></div>
                    <div class="pillar-val" style="color:{col};">{val_txt}</div>
                </div>
                <div class="pillar-track">
                    <div class="pillar-fill" style="width:{width_pct:.1f}%; background:linear-gradient(90deg, {col}88, {col}); box-shadow:0 0 10px {col}66;"></div>
                </div>
            </div>
            """
        )
    st.markdown("".join(blocks), unsafe_allow_html=True)


def render_52w_range_bar(
    price: float | None,
    low_52w: float | None,
    high_52w: float | None,
    pos_pct: float | None,
    dist_ath: float | None,
    currency: str = "USD",
) -> None:
    """Visualisiert die aktuelle Position in der 52-Wochen-Spanne & Abstand zum ATH."""
    if not (_is_valid(price) and _is_valid(low_52w) and _is_valid(high_52w) and high_52w > low_52w):
        return
    pct = float(pos_pct) if _is_valid(pos_pct) else max(0.0, min(100.0, ((price - low_52w) / (high_52w - low_52w)) * 100.0))
    ath_txt = f" · Abstand zum Allzeithoch: <b>{dist_ath:+.1f}%</b>" if _is_valid(dist_ath) else ""
    st.markdown(
        f"""
        <div class="range-box">
            <div style="display:flex; justify-content:space-between; font-size:0.8rem; color:#94a3b8;">
                <span><b>52W-Spanne</b> (Position: <b style="color:#f8fafc;">{pct:.0f}%</b>){ath_txt}</span>
                <span>Aktuell: <b style="color:#f8fafc;">{price:,.2f} {html.escape(currency)}</b></span>
            </div>
            <div class="range-track">
                <div class="range-dot" style="left:{pct:.1f}%;"></div>
            </div>
            <div style="display:flex; justify-content:space-between; font-size:0.78rem; color:#94a3b8; font-weight:700;">
                <span>Tief: {low_52w:,.2f} {html.escape(currency)}</span>
                <span>Hoch: {high_52w:,.2f} {html.escape(currency)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_mos_gauge(fair_value: float, current_price: float, currency: str, title: str) -> go.Figure:
    """Kontrastreiches Bewertungs-Balkendiagramm (Fairer Wert vs. Aktueller Kurs)."""
    mos = ((fair_value - current_price) / fair_value) * 100.0 if fair_value > 0 else -100.0
    fv_color = PALETTE["emerald"] if fair_value >= current_price else PALETTE["coral"]
    fig = go.Figure(
        go.Bar(
            x=["Aktueller Kurs", f"Fairer Wert ({title})"],
            y=[current_price, max(fair_value, 0.0)],
            marker_color=[PALETTE["cyan"], fv_color],
            text=[f"{current_price:,.2f} {currency}", f"{fair_value:,.2f} {currency}"],
            textposition="outside",
            textfont=dict(size=13, color="#f8fafc"),
        )
    )
    apply_dark_plotly_layout(fig, height=280, show_legend=False)
    fig.update_layout(
        title=dict(
            text=f"{title}: Margin of Safety {mos:+.1f}%",
            font=dict(size=14, color=fv_color),
        ),
        yaxis_title=currency,
    )
    return fig
