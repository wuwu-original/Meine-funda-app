"""🌍 Makro & FRED Command Center — Gamifiziertes Markt-Regime, Zinskurven & Inflation."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from db_loader import load_macro_dashboard, load_macro_series
from ui.components import render_kpi_grid
from ui.theme import PALETTE, apply_dark_plotly_layout


def _val(by_id: dict[str, dict[str, Any]], sid: str, field: str = "latest_value") -> float | None:
    row = by_id.get(sid)
    if not row:
        return None
    v = row.get(field)
    return float(v) if v is not None and pd.notna(v) else None


def _compute_market_regime(by_id: dict[str, dict[str, Any]]) -> tuple[float, str, str, str, list[tuple[str, str, str]]]:
    """Berechnet einen gamifizierten Risk-On / Risk-Off Makro-Score (0–100) aus echten FRED-Daten."""
    points = 0.0
    weights = 0.0
    signals: list[tuple[str, str, str]] = []

    # 1) Zinskurve 10Y-2Y (Rezessionssignal)
    spread = _val(by_id, "T10Y2Y")
    if spread is not None:
        weights += 0.22
        if spread >= 0.40:
            points += 90 * 0.22
            signals.append((f"✅ Zinskurve steil ({spread:+.2f}%)", PALETTE["emerald"], "rgba(0,230,118,0.14)"))
        elif spread >= 0.0:
            points += 68 * 0.22
            signals.append((f"🟢 Zinskurve normal ({spread:+.2f}%)", PALETTE["teal"], "rgba(45,212,191,0.14)"))
        elif spread >= -0.40:
            points += 35 * 0.22
            signals.append((f"⚠️ Zinskurve flach/invers ({spread:+.2f}%)", PALETTE["amber"], "rgba(245,158,11,0.14)"))
        else:
            points += 12 * 0.22
            signals.append((f"🔴 Zinskurve stark invers ({spread:+.2f}%)", PALETTE["coral"], "rgba(255,82,82,0.15)"))

    # 2) VIX Volatilität
    vix = _val(by_id, "VIXCLS")
    if vix is not None:
        weights += 0.22
        if vix <= 15:
            points += 95 * 0.22
            signals.append((f"😌 VIX ruhig ({vix:.1f})", PALETTE["emerald"], "rgba(0,230,118,0.14)"))
        elif vix <= 20:
            points += 75 * 0.22
            signals.append((f"⚡ VIX moderat ({vix:.1f})", PALETTE["cyan"], "rgba(56,189,248,0.14)"))
        elif vix <= 28:
            points += 42 * 0.22
            signals.append((f"⚠️ VIX erhöht ({vix:.1f})", PALETTE["amber"], "rgba(245,158,11,0.14)"))
        else:
            points += 10 * 0.22
            signals.append((f"🔴 VIX Stress ({vix:.1f})", PALETTE["coral"], "rgba(255,82,82,0.15)"))

    # 3) High-Yield Credit Spread (Kreditstress)
    hy = _val(by_id, "BAMLH0A0HYM2")
    if hy is not None:
        weights += 0.22
        if hy <= 3.5:
            points += 92 * 0.22
            signals.append((f"🛡️ High-Yield ruhig ({hy:.2f}%)", PALETTE["emerald"], "rgba(0,230,118,0.14)"))
        elif hy <= 4.5:
            points += 70 * 0.22
            signals.append((f"🟢 Credit Spreads stabil ({hy:.2f}%)", PALETTE["cyan"], "rgba(56,189,248,0.14)"))
        elif hy <= 6.0:
            points += 38 * 0.22
            signals.append((f"⚠️ Credit Stress steigt ({hy:.2f}%)", PALETTE["amber"], "rgba(245,158,11,0.14)"))
        else:
            points += 10 * 0.22
            signals.append((f"🔴 Kreditkrise-Warnung ({hy:.2f}%)", PALETTE["coral"], "rgba(255,82,82,0.15)"))

    # 4) Inflation (Core PCE YoY oder CPI YoY)
    pce_yoy = _val(by_id, "PCEPILFE", "yoy_pct")
    cpi_yoy = _val(by_id, "CPIAUCSL", "yoy_pct")
    infl = pce_yoy if pce_yoy is not None else cpi_yoy
    if infl is not None:
        weights += 0.18
        if 1.5 <= infl <= 2.6:
            points += 92 * 0.18
            signals.append((f"🎯 Inflation im Ziel ({infl:.1f}%)", PALETTE["emerald"], "rgba(0,230,118,0.14)"))
        elif infl <= 3.5:
            points += 62 * 0.18
            signals.append((f"⚠️ Inflation klebrig ({infl:.1f}%)", PALETTE["amber"], "rgba(245,158,11,0.14)"))
        else:
            points += 30 * 0.18
            signals.append((f"🔥 Inflation erhöht ({infl:.1f}%)", PALETTE["coral"], "rgba(255,82,82,0.15)"))

    # 5) US Arbeitsmarkt & GDP
    unrate = _val(by_id, "UNRATE")
    gdp_yoy = _val(by_id, "GDPC1", "yoy_pct")
    if unrate is not None:
        weights += 0.16
        if unrate <= 4.2 and (gdp_yoy is None or gdp_yoy >= 1.5):
            points += 88 * 0.16
            signals.append((f"💪 Arbeitsmarkt stark ({unrate:.1f}%)", PALETTE["emerald"], "rgba(0,230,118,0.14)"))
        elif unrate <= 5.0:
            points += 58 * 0.16
            signals.append((f"⚡ Arbeitsmarkt kühlt ab ({unrate:.1f}%)", PALETTE["cyan"], "rgba(56,189,248,0.14)"))
        else:
            points += 20 * 0.16
            signals.append((f"🔴 Arbeitslosigkeit hoch ({unrate:.1f}%)", PALETTE["coral"], "rgba(255,82,82,0.15)"))

    dgs10 = _val(by_id, "DGS10")
    if dgs10 is not None and dgs10 >= 4.75:
        signals.append((f"📈 Hohes Zinsniveau (US 10Y: {dgs10:.2f}%)", PALETTE["amber"], "rgba(245,158,11,0.14)"))

    score = round(points / weights, 1) if weights > 0 else 50.0
    if score >= 72:
        return score, "RISK-ON · EXPANSION", "🟢", PALETTE["emerald"], signals
    if score >= 52:
        return score, "NEUTRAL · SPÄTZYKLUS", "⚡", PALETTE["gold"], signals
    if score >= 35:
        return score, "VORSICHT · GEGENWIND", "⚠️", PALETTE["amber"], signals
    return score, "RISK-OFF · MARKTSTRESS", "🔴", PALETTE["coral"], signals


def _yoy_series(df_s: pd.DataFrame, periods_back_days: int = 365) -> pd.DataFrame:
    """Berechnet gleitende YoY-%-Veränderung für Index-/GDP-Zeitreihen."""
    s = df_s.sort_values("obs_date").set_index("obs_date")["value"]
    if len(s) < 5:
        return pd.DataFrame(columns=["obs_date", "yoy_pct"])
    # Frequenz automatisch erkennen (Monatlich ~12, Quartalsweise ~4)
    med_gap = s.index.to_series().diff().dt.days.median()
    shift_n = 4 if (pd.notna(med_gap) and med_gap >= 70) else 12
    yoy = s.pct_change(periods=shift_n) * 100.0
    return yoy.dropna().reset_index().rename(columns={"value": "yoy_pct"})


def render_macro() -> None:
    st.markdown("<div class='section-kicker'>FEDERAL RESERVE ECONOMIC DATA · POSTGRESQL DWH</div>", unsafe_allow_html=True)
    st.markdown("## 🌍 Makro & FRED Command Center")

    df_dash = load_macro_dashboard()
    if df_dash.empty:
        st.warning("Keine FRED-Makrodaten in `dwh.factmacro` gefunden.")
        return

    by_id = df_dash.set_index("series_id").to_dict(orient="index")
    regime_score, regime_label, regime_icon, regime_col, signals = _compute_market_regime(by_id)

    # 1) Gamifiziertes Market-Regime-Banner
    pills_html = "".join(
        f"<span class='badge-pill' style='color:{fg}; background:{bg}; border:1px solid {fg}44;'>{html.escape(lbl)}</span>"
        for lbl, fg, bg in signals
    )
    latest_dt = df_dash["latest_date"].dropna().max()
    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-top">
                <div>
                    <div class="section-kicker">MAKRO-REGIME RADAR · STAND {latest_dt}</div>
                    <h2 class="hero-title">{regime_icon} {regime_label}</h2>
                    <div class="hero-sub">Echtzeit-Ampel aus Zinskurve, Volatilität (VIX), Credit Spreads, Inflation &amp; US-Arbeitsmarkt</div>
                </div>
                <div class="tier-box" style="background:{regime_col}22; border:1px solid {regime_col}88; color:{regime_col};">
                    <span style="font-size:1.7rem;">{regime_icon}</span>
                    <div>
                        <div class="tier-score-num">{regime_score:.0f}<span style="font-size:0.85rem; opacity:0.7;">/100</span></div>
                        <div class="tier-label-text">MAKRO-SCORE</div>
                    </div>
                </div>
            </div>
            <div class="badge-row">{pills_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 2) Top-Makro-KPIs (2x4 Grid)
    dgs10 = _val(by_id, "DGS10")
    dgs10_1y = _val(by_id, "DGS10", "diff_1y")
    t10yie = _val(by_id, "T10YIE")
    real_10y = (dgs10 - t10yie) if (dgs10 is not None and t10yie is not None) else None
    t10y2y = _val(by_id, "T10Y2Y")
    cpi_yoy = _val(by_id, "CPIAUCSL", "yoy_pct")
    pce_yoy = _val(by_id, "PCEPILFE", "yoy_pct")
    vix = _val(by_id, "VIXCLS")
    hy = _val(by_id, "BAMLH0A0HYM2")
    ig = _val(by_id, "BAMLC0A0CM")
    dff = _val(by_id, "DFF")
    ecb = _val(by_id, "ECBDFR")
    bund = _val(by_id, "IRLTLT01DEM156N")
    eurusd = _val(by_id, "DEXUSEU")
    gdp_yoy = _val(by_id, "GDPC1", "yoy_pct")
    unrate = _val(by_id, "UNRATE")

    render_kpi_grid(
        [
            {
                "label": "US 10Y Treasury · Realzins",
                "value": f"{dgs10:.2f}%" if dgs10 is not None else "N/A",
                "sub": f"1J: {dgs10_1y:+.2f} pp · Real 10Y: {real_10y:.2f}%" if (dgs10_1y is not None and real_10y is not None) else "US Benchmark",
                "accent": PALETTE["cyan"],
            },
            {
                "label": "US 10Y–2Y Zinskurve",
                "value": f"{t10y2y:+.2f}%" if t10y2y is not None else "N/A",
                "sub": "Normal (keine Inversion)" if (t10y2y is not None and t10y2y >= 0) else "Invers (Rezessions-Warnung)",
                "accent": PALETTE["emerald"] if (t10y2y is not None and t10y2y >= 0) else PALETTE["coral"],
                "sub_color": PALETTE["emerald"] if (t10y2y is not None and t10y2y >= 0) else PALETTE["coral"],
            },
            {
                "label": "US Inflation (CPI · Core PCE)",
                "value": f"{cpi_yoy:.2f}%" if cpi_yoy is not None else "N/A",
                "sub": f"Core PCE YoY: {pce_yoy:.2f}% · 10Y Breakeven: {t10yie:.2f}%" if (pce_yoy is not None and t10yie is not None) else "",
                "accent": PALETTE["emerald"] if (cpi_yoy is not None and cpi_yoy <= 2.6) else PALETTE["amber"],
            },
            {
                "label": "VIX · High-Yield Spread",
                "value": f"{vix:.1f}" if vix is not None else "N/A",
                "sub": f"HY OAS: {hy:.2f}% · IG OAS: {ig:.2f}%" if (hy is not None and ig is not None) else "",
                "accent": PALETTE["emerald"] if (vix is not None and vix < 20) else PALETTE["coral"],
            },
        ],
        cols=4,
    )

    render_kpi_grid(
        [
            {
                "label": "Leitzinsen (Fed · EZB)",
                "value": f"{dff:.2f}% / {ecb:.2f}%" if (dff is not None and ecb is not None) else "N/A",
                "sub": f"Zinsdifferenz US–EU: {dff - ecb:+.2f} pp" if (dff is not None and ecb is not None) else "",
                "accent": PALETTE["gold"],
            },
            {
                "label": "DE 10Y Bund · Spread US–DE",
                "value": f"{bund:.2f}%" if bund is not None else "N/A",
                "sub": f"US10Y–Bund10Y: {dgs10 - bund:+.2f} pp" if (dgs10 is not None and bund is not None) else "",
                "accent": PALETTE["cyan"],
            },
            {
                "label": "EUR / USD Wechselkurs",
                "value": f"{eurusd:.4f}" if eurusd is not None else "N/A",
                "sub": f"1J-Änderung: {_val(by_id, 'DEXUSEU', 'diff_1y'):+.4f}" if _val(by_id, "DEXUSEU", "diff_1y") is not None else "",
                "accent": PALETTE["purple"],
            },
            {
                "label": "US Real GDP YoY · Arbeitsmarkt",
                "value": f"{gdp_yoy:+.2f}%" if gdp_yoy is not None else "N/A",
                "sub": f"Arbeitslosenquote: {unrate:.1f}% · Sentiment: {_val(by_id, 'UMCSENT'):.1f}" if (unrate is not None and _val(by_id, "UMCSENT") is not None) else "",
                "accent": PALETTE["teal"],
            },
        ],
        cols=4,
    )

    # 3) Zeitraum-Auswahl & 4 Fokus-Tabs
    yr_choice = st.radio("Historie für Charts:", [2, 5, 10, 20, 40], index=2, format_func=lambda y: f"{y} Jahre", horizontal=True)

    mt1, mt2, mt3, mt4 = st.tabs(
        ["📈 Zinskurve & Zentralbanken", "🔥 Inflation & Konjunktur", "⚡ Kredit-Stress, VIX & FX", "🔬 FRED-Explorer & Tabelle"]
    )

    with mt1:
        # US-Zinskurve heute vs. vor 1 Jahr
        yc_c1, yc_c2 = st.columns([1.0, 1.4])
        with yc_c1:
            st.markdown("#### US-Zinskurve: Heute vs. vor 1 Jahr")
            tenors = [("Fed Funds", "DFF"), ("2 Jahre", "DGS2"), ("10 Jahre", "DGS10"), ("30 Jahre", "DGS30")]
            x_t = [t[0] for t in tenors]
            y_now = [_val(by_id, t[1], "latest_value") for t in tenors]
            y_1y = [_val(by_id, t[1], "value_1y_ago") for t in tenors]

            fig_yc = go.Figure()
            fig_yc.add_trace(go.Scatter(x=x_t, y=y_now, mode="lines+markers+text", name="Aktuell", text=[f"{v:.2f}%" if v else "" for v in y_now], textposition="top center", line=dict(color=PALETTE["emerald"], width=3), marker=dict(size=9)))
            fig_yc.add_trace(go.Scatter(x=x_t, y=y_1y, mode="lines+markers", name="Vor 1 Jahr", line=dict(color=PALETTE["cyan"], width=2, dash="dash"), marker=dict(size=7)))
            apply_dark_plotly_layout(fig_yc, height=340)
            fig_yc.update_layout(yaxis_title="Rendite (%)")
            st.plotly_chart(fig_yc, width="stretch")

        with yc_c2:
            st.markdown("#### US 10Y–2Y Spread (Rezessions-Indikator)")
            df_sp = load_macro_series(("T10Y2Y",), years=yr_choice)
            if not df_sp.empty:
                fig_sp = go.Figure()
                fig_sp.add_trace(
                    go.Scatter(
                        x=df_sp["obs_date"],
                        y=df_sp["value"],
                        fill="tozeroy",
                        fillcolor="rgba(56, 189, 248, 0.14)",
                        line=dict(color=PALETTE["cyan"], width=2),
                        name="10Y–2Y Spread (%)",
                    )
                )
                fig_sp.add_hline(y=0, line_dash="dash", line_color=PALETTE["coral"], annotation_text="Inversion (0%)", annotation_font_color=PALETTE["coral"])
                apply_dark_plotly_layout(fig_sp, height=340, show_legend=False)
                fig_sp.update_layout(yaxis_title="Spread (%)")
                st.plotly_chart(fig_sp, width="stretch")

        st.markdown("#### Zinsentwicklung USA vs. Eurozone")
        df_rates = load_macro_series(("DFF", "DGS10", "ECBDFR", "IRLTLT01DEM156N"), years=yr_choice)
        if not df_rates.empty:
            fig_r = go.Figure()
            r_styles = {
                "DGS10": ("US 10Y Treasury", PALETTE["emerald"], "solid"),
                "DFF": ("US Fed Funds", PALETTE["gold"], "dot"),
                "IRLTLT01DEM156N": ("DE 10Y Bund", PALETTE["cyan"], "solid"),
                "ECBDFR": ("EZB Einlagenzins", PALETTE["purple"], "dot"),
            }
            for sid, (lbl, col, dash) in r_styles.items():
                sub = df_rates[df_rates["series_id"] == sid]
                if not sub.empty:
                    fig_r.add_trace(go.Scatter(x=sub["obs_date"], y=sub["value"], name=lbl, line=dict(color=col, width=2.2, dash=dash)))
            apply_dark_plotly_layout(fig_r, height=360)
            fig_r.update_layout(yaxis_title="Zins (%)")
            st.plotly_chart(fig_r, width="stretch")

    with mt2:
        ic1, ic2 = st.columns(2)
        with ic1:
            st.markdown("#### US Inflation (YoY %) vs. 10Y Breakeven")
            df_inf = load_macro_series(("CPIAUCSL", "PCEPILFE", "T10YIE"), years=yr_choice + 2)
            fig_inf = go.Figure()
            for sid, lbl, col in [("CPIAUCSL", "US CPI YoY %", PALETTE["coral"]), ("PCEPILFE", "US Core PCE YoY %", PALETTE["gold"])]:
                sub = df_inf[df_inf["series_id"] == sid]
                if not sub.empty:
                    yoy = _yoy_series(sub)
                    cutoff = pd.Timestamp.today() - pd.DateOffset(years=yr_choice)
                    yoy = yoy[yoy["obs_date"] >= cutoff]
                    fig_inf.add_trace(go.Scatter(x=yoy["obs_date"], y=yoy["yoy_pct"], name=lbl, line=dict(color=col, width=2.4)))
            sub_be = df_inf[df_inf["series_id"] == "T10YIE"]
            if not sub_be.empty:
                cutoff = pd.Timestamp.today() - pd.DateOffset(years=yr_choice)
                sub_be = sub_be[sub_be["obs_date"] >= cutoff]
                fig_inf.add_trace(go.Scatter(x=sub_be["obs_date"], y=sub_be["value"], name="10Y Breakeven %", line=dict(color=PALETTE["cyan"], width=1.8, dash="dash")))
            fig_inf.add_hline(y=2.0, line_dash="dot", line_color=PALETTE["emerald"], annotation_text="Fed-Ziel 2%", annotation_font_color=PALETTE["emerald"])
            apply_dark_plotly_layout(fig_inf, height=360)
            fig_inf.update_layout(yaxis_title="%")
            st.plotly_chart(fig_inf, width="stretch")

        with ic2:
            st.markdown("#### US Real GDP Wachstum (YoY %) & Arbeitslosenquote")
            df_ec = load_macro_series(("GDPC1", "UNRATE"), years=yr_choice + 2)
            fig_ec = make_subplots(specs=[[{"secondary_y": True}]])
            sub_gdp = df_ec[df_ec["series_id"] == "GDPC1"]
            if not sub_gdp.empty:
                gdp_y = _yoy_series(sub_gdp)
                cutoff = pd.Timestamp.today() - pd.DateOffset(years=yr_choice)
                gdp_y = gdp_y[gdp_y["obs_date"] >= cutoff]
                fig_ec.add_trace(
                    go.Bar(
                        x=gdp_y["obs_date"],
                        y=gdp_y["yoy_pct"],
                        name="Real GDP YoY (%)",
                        marker_color=[PALETTE["emerald"] if v >= 0 else PALETTE["coral"] for v in gdp_y["yoy_pct"]],
                        opacity=0.75,
                    ),
                    secondary_y=False,
                )
            sub_un = df_ec[df_ec["series_id"] == "UNRATE"]
            if not sub_un.empty:
                cutoff = pd.Timestamp.today() - pd.DateOffset(years=yr_choice)
                sub_un = sub_un[sub_un["obs_date"] >= cutoff]
                fig_ec.add_trace(
                    go.Scatter(x=sub_un["obs_date"], y=sub_un["value"], name="Arbeitslosenquote (%)", line=dict(color=PALETTE["gold"], width=2.4)),
                    secondary_y=True,
                )
            apply_dark_plotly_layout(fig_ec, height=360)
            fig_ec.update_yaxes(title_text="GDP YoY (%)", secondary_y=False)
            fig_ec.update_yaxes(title_text="Unemployment (%)", secondary_y=True)
            st.plotly_chart(fig_ec, width="stretch")

    with mt3:
        sc1, sc2 = st.columns(2)
        with sc1:
            st.markdown("#### CBOE VIX & Credit Spreads (HY / IG)")
            df_st = load_macro_series(("VIXCLS", "BAMLH0A0HYM2", "BAMLC0A0CM"), years=yr_choice)
            fig_st = make_subplots(specs=[[{"secondary_y": True}]])
            for sid, lbl, col, sec in [
                ("VIXCLS", "VIX", PALETTE["purple"], False),
                ("BAMLH0A0HYM2", "High Yield OAS (%)", PALETTE["coral"], True),
                ("BAMLC0A0CM", "Inv. Grade OAS (%)", PALETTE["cyan"], True),
            ]:
                sub = df_st[df_st["series_id"] == sid]
                if not sub.empty:
                    fig_st.add_trace(go.Scatter(x=sub["obs_date"], y=sub["value"], name=lbl, line=dict(color=col, width=2)), secondary_y=sec)
            apply_dark_plotly_layout(fig_st, height=360)
            fig_st.update_yaxes(title_text="VIX", secondary_y=False)
            fig_st.update_yaxes(title_text="OAS Spread (%)", secondary_y=True)
            st.plotly_chart(fig_st, width="stretch")

        with sc2:
            st.markdown("#### EUR / USD & US Consumer Sentiment")
            df_fx = load_macro_series(("DEXUSEU", "UMCSENT"), years=yr_choice)
            fig_fx = make_subplots(specs=[[{"secondary_y": True}]])
            sub_fx = df_fx[df_fx["series_id"] == "DEXUSEU"]
            if not sub_fx.empty:
                fig_fx.add_trace(go.Scatter(x=sub_fx["obs_date"], y=sub_fx["value"], name="EUR / USD", line=dict(color=PALETTE["emerald"], width=2.2)), secondary_y=False)
            sub_cs = df_fx[df_fx["series_id"] == "UMCSENT"]
            if not sub_cs.empty:
                fig_fx.add_trace(go.Scatter(x=sub_cs["obs_date"], y=sub_cs["value"], name="Consumer Sentiment", line=dict(color=PALETTE["gold"], width=2)), secondary_y=True)
            apply_dark_plotly_layout(fig_fx, height=360)
            fig_fx.update_yaxes(title_text="USD je 1 EUR", secondary_y=False)
            fig_fx.update_yaxes(title_text="Sentiment Index", secondary_y=True)
            st.plotly_chart(fig_fx, width="stretch")

    with mt4:
        st.markdown("#### Interaktiver FRED-Serien-Vergleich")
        series_opts = {r.series_id: f"{r.series_id} — {r.name} ({r.category})" for r in df_dash.itertuples(index=False)}
        picked_ids = st.multiselect(
            "FRED-Serien wählen:",
            options=list(series_opts.keys()),
            default=["DGS10", "T10YIE"],
            format_func=lambda k: series_opts.get(k, k),
        )
        norm_idx = st.checkbox("Auf Index = 100 normalisieren (für direkten Vergleich unterschiedlicher Einheiten)", value=False)
        if picked_ids:
            df_exp = load_macro_series(tuple(picked_ids), years=yr_choice)
            if not df_exp.empty:
                fig_e = go.Figure()
                cols_pal = [PALETTE["emerald"], PALETTE["cyan"], PALETTE["gold"], PALETTE["purple"], PALETTE["coral"], PALETTE["teal"]]
                for i, sid in enumerate(picked_ids):
                    sub = df_exp[df_exp["series_id"] == sid].sort_values("obs_date")
                    if not sub.empty:
                        y_vals = (sub["value"] / sub["value"].iloc[0] * 100.0) if (norm_idx and sub["value"].iloc[0] != 0) else sub["value"]
                        fig_e.add_trace(go.Scatter(x=sub["obs_date"], y=y_vals, name=series_opts.get(sid, sid), line=dict(color=cols_pal[i % len(cols_pal)], width=2.2)))
                apply_dark_plotly_layout(fig_e, height=360)
                st.plotly_chart(fig_e, width="stretch")

        st.markdown("#### Vollständige FRED-Übersicht (`dwh.v_macro_dashboard`)")
        tbl = df_dash[["series_id", "name", "category", "region", "frequency", "latest_date", "latest_value", "diff_1m", "diff_1y", "yoy_pct"]].rename(
            columns={
                "series_id": "Serie",
                "name": "Bezeichnung",
                "category": "Kategorie",
                "region": "Region",
                "frequency": "Frequenz",
                "latest_date": "Stand",
                "latest_value": "Aktuell",
                "diff_1m": "Δ 1M",
                "diff_1y": "Δ 1J",
                "yoy_pct": "YoY (%)",
            }
        )
        st.dataframe(
            tbl,
            width="stretch",
            hide_index=True,
            column_config={
                "Aktuell": st.column_config.NumberColumn(format="%.2f"),
                "Δ 1M": st.column_config.NumberColumn(format="%+.2f"),
                "Δ 1J": st.column_config.NumberColumn(format="%+.2f"),
                "YoY (%)": st.column_config.NumberColumn(format="%+.2f%%"),
            },
        )
