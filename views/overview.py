"""Einzel-Analyse Dashboard mit 5-Säulen-Snowflake, Gamification & Statements."""

from __future__ import annotations

from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics import calc_latest_rp2, calculate_historical_stats
from ui.components import (
    format_large_number,
    render_52w_range_bar,
    render_hero_banner,
    render_kpi_grid,
    render_pillar_bars,
    render_snowflake_radar,
)
from ui.theme import PALETTE, apply_dark_plotly_layout


def _fmt(val: Any, fmt_str: str, suffix: str = "") -> str:
    try:
        if val is None or pd.isna(val):
            return "N/A"
        return f"{float(val):{fmt_str}}{suffix}"
    except Exception:
        return "N/A"


def _render_statement(title: str, df_annual: pd.DataFrame, df_quarterly: pd.DataFrame, key_prefix: str) -> None:
    has_q = df_quarterly is not None and not df_quarterly.empty
    has_a = df_annual is not None and not df_annual.empty
    if not has_q and not has_a:
        st.info(f"Keine Daten für {title} in PostgreSQL vorhanden.")
        return

    c1, c2, c3 = st.columns([1.2, 1.2, 1.0])
    with c1:
        options = ([("Quartalsweise")] if has_q else []) + ([("Jährlich")] if has_a else [])
        period = st.radio(f"Zeitraum ({title}):", options, horizontal=True, key=f"radio_{key_prefix}")
    with c2:
        detail = st.radio("Detailgrad:", ["Kompakt", "Alle Zeilen"], horizontal=True, key=f"detail_{key_prefix}")
    with c3:
        max_periods = st.selectbox("Perioden:", [8, 16, 28, 40, "Alle"], index=1, key=f"periods_{key_prefix}")

    df = (df_quarterly if period == "Quartalsweise" else df_annual).copy().dropna(how="all")
    if max_periods != "Alle":
        df = df.iloc[:, : int(max_periods)]
    df.columns = [str(col).split(" ")[0] for col in df.columns]

    main_metrics = [
        "Total Revenue", "Gross Profit", "Operating Income", "EBIT", "Net Income", "Net Income Common Stockholders",
        "Total Assets", "Current Assets", "Total Liabilities Net Minority Interest", "Current Liabilities",
        "Stockholders Equity", "Total Equity Gross Minority Interest", "Total Debt", "Net Debt",
        "Operating Cash Flow", "Investing Cash Flow", "Financing Cash Flow", "Free Cash Flow", "End Cash Position",
    ]
    display_df = df.copy()
    if detail == "Kompakt":
        filtered_idx = [idx for idx in display_df.index if any(m.lower() == str(idx).lower() for m in main_metrics)]
        if filtered_idx:
            display_df = display_df.loc[filtered_idx]

    chart_placeholder = st.empty()

    view_df = display_df.copy()
    cols = list(view_df.columns)
    for i, col in enumerate(cols):
        formatted_col = []
        for idx in view_df.index:
            val = view_df.loc[idx, col]
            val_str = format_large_number(val)
            if i + 1 < len(cols):
                prev_val = view_df.loc[idx, cols[i + 1]]
                if pd.notna(val) and pd.notna(prev_val) and prev_val != 0:
                    growth = ((val - prev_val) / abs(prev_val)) * 100
                    val_str = f"{val_str} ({growth:+.1f}%)"
            formatted_col.append(val_str)
        view_df[col] = formatted_col

    st.caption("Klicke links auf eine oder mehrere Zeilen, um sie im Balkendiagramm zu vergleichen:")
    selection_event = st.dataframe(
        view_df,
        width="stretch",
        on_select="rerun",
        selection_mode="multi-row",
        key=f"df_select_{key_prefix}_{detail}_{period}_{max_periods}",
    )

    selected_rows = selection_event.selection.rows
    if selected_rows:
        selected_metrics = display_df.iloc[selected_rows].index.tolist()
    else:
        available_metrics = display_df.index.tolist()
        selected_metrics = [available_metrics[0]] if available_metrics else []

    if selected_metrics:
        chart_data = display_df.loc[selected_metrics].T.sort_index()
        max_val = chart_data.abs().max().max()
        suffix = ""
        if pd.notna(max_val):
            if max_val >= 1e9:
                chart_data = chart_data / 1e9
                suffix = " (Mrd.)"
            elif max_val >= 1e6:
                chart_data = chart_data / 1e6
                suffix = " (Mio.)"
            elif max_val >= 1e3:
                chart_data = chart_data / 1e3
                suffix = " (Tsd.)"
        if suffix:
            chart_data.columns = [f"{col}{suffix}" for col in chart_data.columns]

        colors = [PALETTE["emerald"], PALETTE["cyan"], PALETTE["gold"], PALETTE["purple"], PALETTE["coral"]]
        with chart_placeholder:
            fig = go.Figure()
            for idx_c, col in enumerate(chart_data.columns):
                fig.add_trace(
                    go.Bar(
                        x=chart_data.index,
                        y=chart_data[col],
                        name=col,
                        marker_color=colors[idx_c % len(colors)],
                    )
                )
            apply_dark_plotly_layout(fig, height=320, show_legend=True)
            fig.update_layout(barmode="group")
            st.plotly_chart(fig, width="stretch")


def render_overview(ticker: str, data: dict[str, Any] | None) -> None:
    if not ticker or not data or not data.get("info"):
        st.info("Wähle links in der Sidebar eine Aktie aus, um das Dashboard zu laden.")
        return

    info = data["info"]
    curr = info.get("currency", "USD")
    n_q = data["guv_q"].shape[1] if data["guv_q"] is not None and not data["guv_q"].empty else 0
    n_y = data["guv_a"].shape[1] if data["guv_a"] is not None and not data["guv_a"].empty else 0

    # 1) Hero-Banner mit Preis, Performance, Tier-Score & Achievement-Badges
    render_hero_banner(info, n_quarters=n_q, n_years=n_y)

    # 2) Gamification-Core: 5-Säulen-Snowflake Radar + Neon-Fortschrittsbalken
    s_col1, s_col2 = st.columns([1.05, 1.35], gap="large")
    with s_col1:
        st.markdown("<div class='section-kicker'>5-SÄULEN-PROFIL</div>", unsafe_allow_html=True)
        fig_radar = render_snowflake_radar(info.get("scores", {}), tier=info.get("scoreTier", "N/A"))
        st.plotly_chart(fig_radar, width="stretch")
    with s_col2:
        st.markdown("<div class='section-kicker'>SCORE-AUFSCHLÜSSELUNG (0–100)</div>", unsafe_allow_html=True)
        render_pillar_bars(info.get("scores", {}))
        render_52w_range_bar(
            info.get("currentPrice"),
            info.get("weekLow"),
            info.get("weekHigh"),
            info.get("pos52wPct"),
            info.get("distAthPct"),
            currency=curr,
        )

    # 3) Kontrastreiche KPI-Karten (3 klare Kategorien)
    rp2 = calc_latest_rp2(data)
    rp2_delta = info.get("rp2Delta")
    rp2_sub = (
        f"Vorwoche: {rp2_delta:+.1f} pp"
        if rp2_delta is not None and pd.notna(rp2_delta)
        else ("Attraktiv (> 0)" if pd.notna(rp2) and rp2 > 0 else "Unter Schwelle")
    )
    mcap = info.get("marketCap")
    mcap_str = format_large_number(mcap) + f" {curr}" if pd.notna(mcap) and mcap > 0 else "N/A"
    graham_up = info.get("grahamUpsidePct")

    st.markdown("<div class='section-kicker'>BEWERTUNG &amp; RP2</div>", unsafe_allow_html=True)
    render_kpi_grid(
        [
            {
                "label": "RP2 Power Score",
                "value": _fmt(rp2, "+.1f", "%"),
                "sub": rp2_sub,
                "accent": PALETTE["emerald"] if pd.notna(rp2) and rp2 > 0 else PALETTE["coral"],
                "sub_color": PALETTE["emerald"] if pd.notna(rp2_delta) and rp2_delta > 0 else PALETTE["muted"],
            },
            {
                "label": "KGV (TTM) · PEG",
                "value": _fmt(info.get("trailingPE"), ".1f"),
                "sub": f"PEG: {_fmt(info.get('pegRatio'), '.2f')} · Earnings Yield: {_fmt(info.get('earningsYieldPct'), '.1f', '%')}",
                "accent": PALETTE["cyan"],
            },
            {
                "label": "EV / EBITDA · KBV",
                "value": _fmt(info.get("evEbitda"), ".1f", "x"),
                "sub": f"KBV: {_fmt(info.get('priceToBook'), '.2f')} · KUV: {_fmt(info.get('priceToSales'), '.2f')}",
                "accent": PALETTE["cyan"],
            },
            {
                "label": "FCF Yield · Graham",
                "value": _fmt(info.get("fcfYieldPct"), ".2f", "%"),
                "sub": f"Graham Upside: {_fmt(graham_up, '+.1f', '%')}",
                "accent": PALETTE["emerald"] if pd.notna(graham_up) and graham_up > 0 else PALETTE["amber"],
                "sub_color": PALETTE["emerald"] if pd.notna(graham_up) and graham_up > 0 else PALETTE["muted"],
            },
        ],
        cols=4,
    )

    st.markdown("<div class='section-kicker'>QUALITÄT, WACHSTUM &amp; BILANZ</div>", unsafe_allow_html=True)
    roic_pct = info.get("roicPct")
    rev_g = info.get("revenueGrowthYoY")
    eps_g = info.get("epsGrowthYoY")
    nd_eb = info.get("netDebtToEbitda")
    render_kpi_grid(
        [
            {
                "label": "ROIC (TTM) · ROE",
                "value": _fmt(roic_pct, ".1f", "%"),
                "sub": f"ROE: {_fmt(info.get('roePct'), '.1f', '%')} · ROC: {_fmt(data.get('calc_roc') * 100 if pd.notna(data.get('calc_roc')) else None, '.1f', '%')}",
                "accent": PALETTE["gold"] if pd.notna(roic_pct) and roic_pct >= 15 else PALETTE["cyan"],
            },
            {
                "label": "Margen (Op. / FCF)",
                "value": _fmt(info.get("operatingMarginPct"), ".1f", "%"),
                "sub": f"FCF-Marge: {_fmt(info.get('fcfMarginPct'), '.1f', '%')} · Brutto: {_fmt(info.get('grossMarginPct'), '.1f', '%')}",
                "accent": PALETTE["teal"],
            },
            {
                "label": "Wachstum YoY · Rule of 40",
                "value": _fmt(rev_g, "+.1f", "%"),
                "sub": f"EPS YoY: {_fmt(eps_g, '+.1f', '%')} · Rule of 40: {_fmt(info.get('ruleOf40'), '.1f')}",
                "accent": PALETTE["purple"] if pd.notna(rev_g) and rev_g >= 10 else PALETTE["cyan"],
                "sub_color": PALETTE["emerald"] if pd.notna(eps_g) and eps_g > 0 else PALETTE["muted"],
            },
            {
                "label": "Bilanz & Risiko",
                "value": _fmt(nd_eb, ".2f", "x") if pd.notna(nd_eb) else _fmt(info.get("debtToEquity"), ".2f"),
                "sub": f"NetDebt/EBITDA · D/E: {_fmt(info.get('debtToEquity'), '.2f')} · Beta: {_fmt(info.get('yearBeta'), '.2f')} · M.Cap: {mcap_str}",
                "accent": PALETTE["emerald"] if pd.notna(nd_eb) and nd_eb <= 1.5 else PALETTE["amber"],
            },
        ],
        cols=4,
    )

    st.markdown("---")

    # 4) Detail-Tabs: Statements, Historische Kennzahlen & Insider
    sub1, sub2, sub3, sub4, sub5, sub6 = st.tabs(
        ["📄 GuV", "🏦 Bilanz", "💧 Cashflow", "📊 Kennzahlen-Trend", "👥 Insider Anteile", "🔄 Insider Trades"]
    )

    with sub1:
        _render_statement("GuV (Income Statement)", data["guv_a"], data["guv_q"], "guv")
    with sub2:
        _render_statement("Bilanz (Balance Sheet)", data["bilanz_a"], data["bilanz_q"], "bilanz")
    with sub3:
        _render_statement("Cashflow", data["cashflow_a"], data["cashflow_q"], "cf")
    with sub4:
        c_s1, c_s2 = st.columns([1.2, 1.0])
        with c_s1:
            period_stats = st.radio("Zeitraum:", ["Quartalsweise", "Jährlich"], horizontal=True, key="radio_stats")
        with c_s2:
            max_stat_cols = st.selectbox("Perioden:", [8, 16, 28, "Alle"], index=1, key="stat_periods")

        hist_stats = (
            calculate_historical_stats(data["guv_q"], data["bilanz_q"])
            if period_stats == "Quartalsweise"
            else calculate_historical_stats(data["guv_a"], data["bilanz_a"])
        )
        if hist_stats is not None and not hist_stats.empty:
            if max_stat_cols != "Alle":
                hist_stats = hist_stats.iloc[:, : int(max_stat_cols)]

            chart_ph = st.empty()
            view_stats = hist_stats.copy()
            cols = list(view_stats.columns)
            for i, col in enumerate(cols):
                formatted_col = []
                for idx in view_stats.index:
                    val = view_stats.loc[idx, col]
                    val_str = f"{val:.2f}" if pd.notna(val) else "N/A"
                    if i + 1 < len(cols):
                        prev_val = view_stats.loc[idx, cols[i + 1]]
                        if pd.notna(val) and pd.notna(prev_val) and prev_val != 0:
                            if "(%)" in str(idx):
                                val_str = f"{val_str} ({val - prev_val:+.1f} pp)"
                            else:
                                val_str = f"{val_str} ({((val - prev_val) / abs(prev_val)) * 100:+.1f}%)"
                    formatted_col.append(val_str)
                view_stats[col] = formatted_col

            sel_ev = st.dataframe(
                view_stats,
                width="stretch",
                on_select="rerun",
                selection_mode="multi-row",
                key=f"df_select_stats_{period_stats}_{max_stat_cols}",
            )
            sel_rows = sel_ev.selection.rows
            sel_metrics = (
                hist_stats.iloc[sel_rows].index.tolist()
                if sel_rows
                else hist_stats.index.tolist()[:2]
            )
            if sel_metrics:
                cd = hist_stats.loc[sel_metrics].T.sort_index()
                fig_l = go.Figure()
                line_colors = [PALETTE["emerald"], PALETTE["cyan"], PALETTE["gold"], PALETTE["purple"], PALETTE["coral"]]
                for idx_c, col in enumerate(cd.columns):
                    fig_l.add_trace(
                        go.Scatter(
                            x=cd.index,
                            y=cd[col],
                            mode="lines+markers",
                            name=col,
                            line=dict(width=2.5, color=line_colors[idx_c % len(line_colors)]),
                        )
                    )
                apply_dark_plotly_layout(fig_l, height=300, show_legend=True)
                with chart_ph:
                    st.plotly_chart(fig_l, width="stretch")
        else:
            st.info("Nicht genügend historische Statement-Daten vorhanden.")

    with sub5:
        h_c1, h_c2 = st.columns([1, 1.4])
        with h_c1:
            st.markdown("#### Eigentümerstruktur")
            if data["insider"] is not None and not data["insider"].empty:
                df_in = data["insider"].copy()
                fmt_vals = []
                for idx, val in df_in["Wert"].items():
                    if pd.isna(val):
                        fmt_vals.append("N/A")
                    elif "Anzahl" in str(idx):
                        fmt_vals.append(f"{int(round(val)):,}".replace(",", "."))
                    else:
                        fmt_vals.append(f"{val * 100:.2f}%")
                df_in["Wert"] = fmt_vals
                st.dataframe(df_in, width="stretch")
            else:
                st.info("Keine Major-Holders-Daten in PostgreSQL.")
        with h_c2:
            st.markdown("#### Insider-Aktivitäten (6M)")
            if data.get("insider_purchases") is not None and not data["insider_purchases"].empty:
                df_ip = data["insider_purchases"].rename(
                    columns={
                        "iptype": "Typ",
                        "purchases": "Käufe",
                        "sales": "Verkäufe",
                        "netsharespurchasedsold": "Netto",
                        "totalinsidersharesheld": "Bestand gesamt",
                        "percnetsharespurchasedsold": "Netto (%)",
                        "percbuyshares": "Käufe (%)",
                        "percsellshares": "Verkäufe (%)",
                        "archive_date": "Stand",
                    }
                )
                st.dataframe(df_ip, width="stretch", hide_index=True)
            else:
                st.info("Keine 6M-Insider-Übersicht vorhanden.")

    with sub6:
        if data["insider_trans"] is not None and not data["insider_trans"].empty:
            st.dataframe(data["insider_trans"], width="stretch", hide_index=True)
        else:
            st.info("Keine Insider-Transaktionen in PostgreSQL gefunden.")
