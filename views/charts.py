"""Pro Chart-Studio: 10-Jahres-Wochenkurse & Fundamental-Overlays aus PostgreSQL."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from analytics import (
    calc_greenwald_valuation,
    calc_rp2_cf_indicator,
    calc_rp2_ev_ebitda_indicator,
    calc_rp2_ev_sales_indicator,
    calc_rp2_indicator,
    calc_rp2_intrinsic,
    calc_rp2_p_fcf_indicator,
    calc_rp2_pe_indicator,
    calc_rp2_peg_indicator,
    calc_rsi,
    calc_sma,
)
from db_loader import load_price_history
from ui.components import render_hero_banner, render_kpi_grid
from ui.theme import PALETTE


def render_charts(ticker: str, data: dict[str, Any] | None) -> None:
    if not ticker or not data or not data.get("info"):
        st.info("Wähle links in der Sidebar eine Aktie aus, um das Chart-Studio zu öffnen.")
        return

    info = data["info"]
    curr = info.get("currency", "USD")
    n_q = data["guv_q"].shape[1] if data["guv_q"] is not None and not data["guv_q"].empty else 0
    n_y = data["guv_a"].shape[1] if data["guv_a"] is not None and not data["guv_a"].empty else 0
    render_hero_banner(info, n_quarters=n_q, n_years=n_y)

    c1, c2, c3 = st.columns([0.9, 1.5, 1.8])
    with c1:
        years_label = st.selectbox("Zeitraum:", ["1 Jahr", "3 Jahre", "5 Jahre", "10 Jahre", "Max"], index=3)
        years_val = {"1 Jahr": 1, "3 Jahre": 3, "5 Jahre": 5, "10 Jahre": 10, "Max": 25}[years_label]
    with c2:
        overlay_ind = st.multiselect(
            "Overlays (im Kurschart):",
            ["SMA 50", "SMA 200", "RP2 Intrinsic Value", "Liquiditätswert pro Aktie", "Greenwald Valuation"],
            default=["SMA 50", "SMA 200"],
        )
    with c3:
        sub_ind = st.multiselect(
            "Sub-Charts (max. 5):",
            [
                "RP2 Indikator (SinepTrader)",
                "RP2 CF Indikator (SinepTrader)",
                "RP2 PEG Indikator (SinepTrader)",
                "RP2 P E (SinepTrader)",
                "RP2 EV EBITDA (SinepTrader)",
                "RP2 EV Sales (SinepTrader)",
                "RP2 P FCF (SinepTrader)",
                "RSI 14",
            ],
            default=["RP2 Indikator (SinepTrader)"],
            max_selections=5,
        )

    rp2iv_params = {
        "targetMultiplier": 112.5,
        "expectedGrowth": 0.0,
        "normalizedPE": 15.0,
        "w_cash": 1.0,
        "w_recv": 0.75,
        "w_inv": 0.50,
        "w_ppe": 0.01,
        "w_recvh": 0.90,
        "w_invh": 0.75,
        "w_ppeh": 0.50,
        "normalizePS": True,
    }
    greenwald_params = {
        "cash_factor": 1.0,
        "recv_factor": 0.98,
        "inv_factor": 1.0,
        "ppe_factor": 1.2,
        "use_intangibles": True,
        "rnd_years": 2.0,
        "sga_years": 1.0,
        "wacc": 0.10,
        "margin_safety": 0.33,
    }

    needs_params = any(
        k in overlay_ind for k in ("RP2 Intrinsic Value", "Liquiditätswert pro Aktie", "Greenwald Valuation")
    )
    if needs_params:
        with st.expander("⚙️ Bewertungs-Parameter für Overlays anpassen", expanded=False):
            if "RP2 Intrinsic Value" in overlay_ind:
                st.markdown("**RP2 Intrinsic Value**")
                p1, p2, p3 = st.columns(3)
                rp2iv_params["targetMultiplier"] = p1.number_input("Bewertungs-Multiplikator", value=112.5, step=1.0)
                rp2iv_params["expectedGrowth"] = p2.number_input("Erw. Gewinnwachstum (12M)", value=0.0, step=0.01)
                rp2iv_params["normalizedPE"] = p3.number_input("Ziel-KGV", value=15.0, step=1.0)

            if "Liquiditätswert pro Aktie" in overlay_ind:
                st.markdown("**Gewichtung Vermögenswerte (Liquiditätswert)**")
                w1, w2, w3, w4 = st.columns(4)
                rp2iv_params["w_cash"] = w1.number_input("Cash & STI", value=1.00, step=0.05)
                rp2iv_params["w_recv"] = w2.number_input("Forderungen", value=0.75, step=0.05)
                rp2iv_params["w_inv"] = w3.number_input("Vorräte", value=0.50, step=0.05)
                rp2iv_params["w_ppe"] = w4.number_input("Sachanlagen", value=0.01, step=0.05)
                h1, h2, h3 = st.columns(3)
                rp2iv_params["w_recvh"] = h1.number_input("Forderungen (H)", value=0.90, step=0.05)
                rp2iv_params["w_invh"] = h2.number_input("Vorräte (H)", value=0.75, step=0.05)
                rp2iv_params["w_ppeh"] = h3.number_input("Sachanlagen (H)", value=0.50, step=0.05)
                rp2iv_params["normalizePS"] = st.checkbox("Pro Aktie anzeigen (÷ Shares)", value=True)

            if "Greenwald Valuation" in overlay_ind:
                st.markdown("**Greenwald Valuation (AV & EPV)**")
                g1, g2, g3, g4 = st.columns(4)
                greenwald_params["cash_factor"] = g1.number_input("Cash Faktor", value=1.0, min_value=0.9, max_value=1.0, step=0.01)
                greenwald_params["recv_factor"] = g2.number_input("Forderungen Faktor", value=0.98, min_value=0.5, step=0.01)
                greenwald_params["inv_factor"] = g3.number_input("Vorräte Faktor", value=1.0, min_value=0.5, max_value=2.0, step=0.05)
                greenwald_params["ppe_factor"] = g4.number_input("PP&E Faktor", value=1.2, min_value=0.5, max_value=5.0, step=0.1)
                g5, g6, g7 = st.columns(3)
                greenwald_params["use_intangibles"] = g5.checkbox("R&D & SG&A kapitalisieren", value=True)
                greenwald_params["rnd_years"] = g6.number_input("Jahre R&D", value=2.0, min_value=0.0, step=0.5)
                greenwald_params["sga_years"] = g7.number_input("Jahre SG&A", value=1.0, min_value=0.0, step=0.5)
                g8, g9 = st.columns(2)
                greenwald_params["wacc"] = g8.number_input("WACC", value=0.10, step=0.005)
                greenwald_params["margin_safety"] = g9.number_input("Sicherheitsmarge (MoS)", value=0.33, step=0.05)

    with st.spinner(f"Lade Wochenkurse für {ticker} aus PostgreSQL..."):
        df_chart = load_price_history(ticker, stock_id=info.get("stockId"), years=years_val)

    if df_chart.empty:
        st.warning(f"Für `{ticker}` sind aktuell noch keine Wochenkurse in `dwh.factprices` vorhanden.")
        return

    st.caption(
        f"📊 **{len(df_chart)} Wochenkerzen** aus `dwh.factprices` "
        f"({df_chart.index.min().strftime('%Y-%m-%d')} bis {df_chart.index.max().strftime('%Y-%m-%d')})"
    )

    num_sub = len(sub_ind)
    row_heights = [0.58] + [0.42 / num_sub] * num_sub if num_sub > 0 else [1.0]
    subplot_titles = [f"{ticker} · Wochenchart ({curr})"] + list(sub_ind)

    fig = make_subplots(
        rows=num_sub + 1,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.055,
        row_heights=row_heights,
        subplot_titles=subplot_titles,
    )

    fig.add_trace(
        go.Candlestick(
            x=df_chart.index,
            open=df_chart["Open"],
            high=df_chart["High"],
            low=df_chart["Low"],
            close=df_chart["Close"],
            increasing_line_color=PALETTE["emerald"],
            decreasing_line_color=PALETTE["coral"],
            name="Kurs",
        ),
        row=1,
        col=1,
    )

    if "SMA 50" in overlay_ind:
        fig.add_trace(go.Scatter(x=df_chart.index, y=calc_sma(df_chart["Close"], 50), line=dict(color=PALETTE["cyan"], width=1.6), name="SMA 50"), row=1, col=1)
    if "SMA 200" in overlay_ind:
        fig.add_trace(go.Scatter(x=df_chart.index, y=calc_sma(df_chart["Close"], 200), line=dict(color=PALETTE["gold"], width=2.0), name="SMA 200"), row=1, col=1)

    df_iv = None
    if "RP2 Intrinsic Value" in overlay_ind or "Liquiditätswert pro Aktie" in overlay_ind:
        df_iv = calc_rp2_intrinsic(df_chart, data, rp2iv_params)

    if "RP2 Intrinsic Value" in overlay_ind and df_iv is not None and not df_iv.empty:
        fig.add_trace(go.Scatter(x=df_iv.index, y=df_iv["IntrinsicValue"], line=dict(color=PALETTE["purple"], width=2), name="Intrinsischer Wert"), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_iv.index, y=df_iv["CurrentIntrinsic"], line=dict(color=PALETTE["gold"], width=1.8, dash="dot"), name="Intrinsisch (0% Growth)"), row=1, col=1)

    if "Liquiditätswert pro Aktie" in overlay_ind and df_iv is not None and not df_iv.empty:
        fig.add_trace(go.Scatter(x=df_iv.index, y=df_iv["Val_PS"], line=dict(color="#94a3b8", width=1.8), name="Konserv. Liquiditätswert"), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_iv.index, y=df_iv["Val_PSH"], line=dict(color="#cbd5e1", width=1.5, dash="dash"), name="Oberer Liquiditätswert"), row=1, col=1)
        fig.add_trace(go.Scatter(x=df_iv.index, y=df_iv["Val_PSTOT"], line=dict(color=PALETTE["teal"], width=1.5), name="Nach Gesamtverb."), row=1, col=1)

    if "Greenwald Valuation" in overlay_ind:
        df_gw = calc_greenwald_valuation(df_chart, data, greenwald_params)
        if not df_gw.empty:
            fig.add_trace(go.Scatter(x=df_gw.index, y=df_gw["EPV_PS"], line=dict(color=PALETTE["emerald"], width=2), name="EPV (Ertragskraft)"), row=1, col=1)
            fig.add_trace(go.Scatter(x=df_gw.index, y=df_gw["AV_PS"], line=dict(color=PALETTE["amber"], width=2), name="AV (Reproduktion)"), row=1, col=1)
            fig.add_trace(go.Scatter(x=df_gw.index, y=df_gw["Buy_Price"], mode="markers", marker=dict(color=PALETTE["cyan"], size=4), name="Kaufpreis (MoS)"), row=1, col=1)

            av_l = df_gw["AV_PS"].dropna().iloc[-1] if not df_gw["AV_PS"].dropna().empty else np.nan
            epv_l = df_gw["EPV_PS"].dropna().iloc[-1] if not df_gw["EPV_PS"].dropna().empty else np.nan
            fr_l = df_gw["Franchise_Value"].dropna().iloc[-1] if not df_gw["Franchise_Value"].dropna().empty else np.nan
            render_kpi_grid(
                [
                    {"label": "Greenwald AV / Aktie", "value": f"{av_l:.2f} {curr}" if pd.notna(av_l) else "N/A", "sub": "Reproduktionswert", "accent": PALETTE["amber"]},
                    {"label": "Greenwald EPV / Aktie", "value": f"{epv_l:.2f} {curr}" if pd.notna(epv_l) else "N/A", "sub": "Ertragskraftwert", "accent": PALETTE["emerald"]},
                    {
                        "label": "Franchise Value (Moat)",
                        "value": f"{fr_l * 100:.1f}%" if pd.notna(fr_l) else "N/A",
                        "sub": "Burggraben aktiv" if pd.notna(fr_l) and fr_l > 0 else "Kein Burggraben",
                        "accent": PALETTE["emerald"] if pd.notna(fr_l) and fr_l > 0 else PALETTE["coral"],
                    },
                ],
                cols=3,
            )

    cur_row = 2
    for ind in sub_ind:
        if ind == "RSI 14":
            rsi_v = calc_rsi(df_chart["Close"], 14)
            fig.add_trace(go.Scatter(x=df_chart.index, y=rsi_v, line=dict(color=PALETTE["purple"], width=1.8), name="RSI 14"), row=cur_row, col=1)
            fig.add_hline(y=70, line_dash="dot", line_color=PALETTE["coral"], row=cur_row, col=1)
            fig.add_hline(y=30, line_dash="dot", line_color=PALETTE["emerald"], row=cur_row, col=1)
        elif ind in ("RP2 Indikator (SinepTrader)", "RP2 CF Indikator (SinepTrader)", "RP2 PEG Indikator (SinepTrader)"):
            fn = {
                "RP2 Indikator (SinepTrader)": calc_rp2_indicator,
                "RP2 CF Indikator (SinepTrader)": calc_rp2_cf_indicator,
                "RP2 PEG Indikator (SinepTrader)": calc_rp2_peg_indicator,
            }[ind]
            vals = fn(df_chart, data)
            colors = [PALETTE["emerald"] if pd.notna(v) and v >= 0 else PALETTE["coral"] for v in vals]
            fig.add_trace(go.Bar(x=vals.index, y=vals, marker_color=colors, name=ind.split(" (")[0]), row=cur_row, col=1)
            fig.add_hline(y=0, line_dash="dot", line_color="#64748b", row=cur_row, col=1)
        else:
            fn, col_key, label = {
                "RP2 P E (SinepTrader)": (calc_rp2_pe_indicator, "PE", "P/E"),
                "RP2 EV EBITDA (SinepTrader)": (calc_rp2_ev_ebitda_indicator, "EV_EBITDA", "EV/EBITDA"),
                "RP2 EV Sales (SinepTrader)": (calc_rp2_ev_sales_indicator, "EV_Sales", "EV/Sales"),
                "RP2 P FCF (SinepTrader)": (calc_rp2_p_fcf_indicator, "P_FCF", "P/FCF"),
            }[ind]
            df_m = fn(df_chart, data)
            if not df_m.empty:
                fig.add_trace(go.Scatter(x=df_m.index, y=df_m[col_key], line=dict(color=PALETTE["cyan"], width=2), name=label), row=cur_row, col=1)
                fig.add_trace(go.Scatter(x=df_m.index, y=df_m["Average"], line=dict(color="#94a3b8", width=1.4), name="SMA 300"), row=cur_row, col=1)
                fig.add_trace(go.Scatter(x=df_m.index, y=df_m["Buy"], line=dict(color=PALETTE["emerald"], width=1.2, dash="dash"), name="Buy Zone"), row=cur_row, col=1)
                fig.add_trace(go.Scatter(x=df_m.index, y=df_m["Sell"], line=dict(color=PALETTE["coral"], width=1.2, dash="dash"), name="Sell Zone"), row=cur_row, col=1)
        cur_row += 1

    fig.update_layout(
        xaxis_rangeslider_visible=False,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15, 23, 42, 0.55)",
        font=dict(color="#e2e8f0"),
        height=560 + (num_sub * 180),
        margin=dict(l=10, r=10, t=42, b=10),
        showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(gridcolor="rgba(148, 163, 184, 0.10)")
    fig.update_yaxes(gridcolor="rgba(148, 163, 184, 0.10)")
    st.plotly_chart(fig, width="stretch")
