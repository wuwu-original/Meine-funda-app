"""📊 Analysten, Earnings & Sentiment (dwh.factstockmetrics, estimates, earnings, recommendations)."""

from __future__ import annotations

import html
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from db_loader import load_analyst_bundle
from ui.components import format_large_number, render_hero_banner, render_kpi_grid
from ui.theme import PALETTE, apply_dark_plotly_layout


def _v(d: dict[str, Any], key: str) -> float | None:
    val = d.get(key)
    try:
        return float(val) if val is not None and not pd.isna(val) else None
    except Exception:
        return None


def _render_price_target_bar(
    current: float | None,
    low: float | None,
    mean: float | None,
    median: float | None,
    high: float | None,
    currency: str,
) -> None:
    if not (current and low and high and high > low):
        return
    lo_bound = min(low, current) * 0.96
    hi_bound = max(high, current) * 1.04
    span = max(hi_bound - lo_bound, 1e-6)

    def pct(x: float) -> float:
        return max(2.0, min(98.0, ((x - lo_bound) / span) * 100.0))

    p_low, p_cur, p_high = pct(low), pct(current), pct(high)
    p_mean = pct(mean) if mean else None
    mean_dot = (
        f"<div title='Ø Kursziel: {mean:,.2f}' style='position:absolute; left:{p_mean:.1f}%; top:-5px; "
        f"width:18px; height:18px; border-radius:50%; background:{PALETTE['emerald']}; "
        f"border:3px solid #070b14; box-shadow:0 0 12px {PALETTE['emerald']}; transform:translateX(-50%);'></div>"
        if p_mean is not None
        else ""
    )
    mean_txt = f"Ø Ziel: <b style='color:{PALETTE['emerald']};'>{mean:,.2f} {html.escape(currency)}</b>" if mean else ""
    med_txt = f" · Median: <b>{median:,.2f}</b>" if median else ""

    st.markdown(
        f"""
        <div class="range-box" style="padding:16px 18px;">
            <div style="display:flex; justify-content:space-between; flex-wrap:wrap; font-size:0.84rem; color:#94a3b8;">
                <span><b>Analysten-Kurszielspanne</b> · {mean_txt}{med_txt}</span>
                <span>Aktueller Kurs: <b style="color:#38bdf8;">{current:,.2f} {html.escape(currency)}</b></span>
            </div>
            <div style="position:relative; height:10px; background:rgba(148,163,184,0.18); border-radius:999px; margin:16px 0 10px 0;">
                <div style="position:absolute; left:{p_low:.1f}%; width:{max(2.0, p_high - p_low):.1f}%; height:100%;
                            background:linear-gradient(90deg, #ff5252 0%, #fbbf24 50%, #00e676 100%); border-radius:999px; opacity:0.85;"></div>
                <div title="Aktuell: {current:,.2f}" style="position:absolute; left:{p_cur:.1f}%; top:-5px;
                            width:18px; height:18px; border-radius:50%; background:#38bdf8;
                            border:3px solid #070b14; box-shadow:0 0 10px #38bdf8; transform:translateX(-50%);"></div>
                {mean_dot}
            </div>
            <div style="display:flex; justify-content:space-between; font-size:0.78rem; color:#94a3b8; font-weight:700;">
                <span>Tief: {low:,.2f} {html.escape(currency)}</span>
                <span>🔵 Aktuell &nbsp;|&nbsp; 🟢 Ø Kursziel</span>
                <span>Hoch: {high:,.2f} {html.escape(currency)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_analysts(ticker: str, data: dict[str, Any] | None) -> None:
    st.markdown("<div class='section-kicker'>WALL STREET KONSENS · EARNINGS · SHORT INTEREST</div>", unsafe_allow_html=True)
    st.markdown("## 📊 Analysten, Earnings & Sentiment")

    if not ticker or not data or not data.get("info"):
        st.info("Wähle links in der Sidebar eine Aktie aus.")
        return

    info = data["info"]
    curr = info.get("currency", "USD")
    n_q = data["guv_q"].shape[1] if data["guv_q"] is not None and not data["guv_q"].empty else 0
    n_y = data["guv_a"].shape[1] if data["guv_a"] is not None and not data["guv_a"].empty else 0
    render_hero_banner(info, n_quarters=n_q, n_years=n_y)

    bundle = load_analyst_bundle(ticker)
    metrics = bundle.get("metrics") or {}
    df_est = bundle.get("estimates") if bundle.get("estimates") is not None else pd.DataFrame()
    df_eh = bundle.get("earnings") if bundle.get("earnings") is not None else pd.DataFrame()
    df_rec = bundle.get("recommendations") if bundle.get("recommendations") is not None else pd.DataFrame()

    if not metrics and df_est.empty and df_eh.empty and df_rec.empty:
        st.warning(
            f"Für `{ticker}` liegen aktuell noch keine erweiterten Analysten-/Earnings-Daten in PostgreSQL vor "
            "(verfügbar für ~4.170 Unternehmen aus dem erweiterten YFinance-Lauf)."
        )
        return

    # 1) Top KPIs: Kursziel, Konsens, Forward PE, Short Interest
    cur_price = _v(metrics, "current_price") or _v(info, "currentPrice")
    tgt_mean = _v(metrics, "target_mean_price")
    tgt_med = _v(metrics, "target_median_price")
    tgt_low = _v(metrics, "target_low_price")
    tgt_high = _v(metrics, "target_high_price")
    upside = ((tgt_mean - cur_price) / cur_price) * 100.0 if (tgt_mean and cur_price and cur_price > 0) else None
    rec_key = str(metrics.get("recommendation_key") or "N/A").replace("_", " ").upper()
    rec_mean = _v(metrics, "recommendation_mean")
    opinions = _v(metrics, "analyst_opinions")
    fwd_pe = _v(metrics, "forward_pe")
    short_pct = (_v(metrics, "short_percent_of_float") * 100.0) if _v(metrics, "short_percent_of_float") is not None else None
    short_ratio = _v(metrics, "short_ratio")

    beat_rate = None
    beats_txt = "Keine Historie"
    if not df_eh.empty and "eps_difference" in df_eh.columns:
        valid_eh = df_eh.dropna(subset=["eps_actual", "eps_estimate"])
        if not valid_eh.empty:
            n_beats = int((valid_eh["eps_difference"] > 0).sum())
            n_tot = len(valid_eh)
            beat_rate = (n_beats / n_tot) * 100.0
            beats_txt = f"{n_beats} von {n_tot} Quartalen geschlagen"

    render_kpi_grid(
        [
            {
                "label": "Ø Kursziel · Potenzial",
                "value": f"{tgt_mean:,.2f} {curr}" if tgt_mean else "N/A",
                "sub": f"Upside: {upside:+.1f}% ({int(opinions)} Analysten)" if (upside is not None and opinions) else "Keine Kursziele",
                "accent": PALETTE["emerald"] if (upside is not None and upside > 10) else (PALETTE["coral"] if (upside is not None and upside < 0) else PALETTE["cyan"]),
                "sub_color": PALETTE["emerald"] if (upside is not None and upside > 0) else PALETTE["coral"],
            },
            {
                "label": "Analysten-Konsens",
                "value": rec_key,
                "sub": f"Rating-Schnitt: {rec_mean:.2f} (1=Strong Buy · 5=Sell)" if rec_mean else "Kein Rating",
                "accent": PALETTE["emerald"] if rec_key in ("STRONG BUY", "BUY") else PALETTE["gold"],
            },
            {
                "label": "Earnings Beat-Rate",
                "value": f"{beat_rate:.0f}%" if beat_rate is not None else "N/A",
                "sub": beats_txt,
                "accent": PALETTE["emerald"] if (beat_rate is not None and beat_rate >= 75) else PALETTE["amber"],
            },
            {
                "label": "Forward KGV · Short Interest",
                "value": f"{fwd_pe:.1f}x" if fwd_pe else "N/A",
                "sub": f"Short Float: {short_pct:.2f}% · Days to Cover: {short_ratio:.1f}" if (short_pct is not None and short_ratio is not None) else "Kein Short Interest",
                "accent": PALETTE["coral"] if (short_pct is not None and short_pct >= 10) else PALETTE["cyan"],
            },
        ],
        cols=4,
    )

    _render_price_target_bar(cur_price, tgt_low, tgt_mean, tgt_med, tgt_high, curr)

    # 2) Charts Row 1: Earnings Surprise + Empfehlungen-Verlauf
    c1, c2 = st.columns([1.25, 1.0])
    with c1:
        st.markdown("<div class='section-kicker'>EARNINGS BEAT / MISS HISTORIE</div>", unsafe_allow_html=True)
        if not df_eh.empty:
            fig_eh = go.Figure()
            fig_eh.add_trace(
                go.Bar(x=df_eh["quarter"], y=df_eh["eps_estimate"], name="EPS Schätzung", marker_color=PALETTE["cyan"], opacity=0.75)
            )
            fig_eh.add_trace(
                go.Bar(
                    x=df_eh["quarter"],
                    y=df_eh["eps_actual"],
                    name="EPS Ist",
                    marker_color=[PALETTE["emerald"] if (pd.notna(d) and d >= 0) else PALETTE["coral"] for d in df_eh["eps_difference"]],
                    text=[f"{s*100:+.1f}%" if pd.notna(s) else "" for s in df_eh["surprise_percent"]],
                    textposition="outside",
                )
            )
            apply_dark_plotly_layout(fig_eh, height=340)
            fig_eh.update_layout(barmode="group", yaxis_title=f"EPS ({curr})")
            st.plotly_chart(fig_eh, width="stretch")
        else:
            st.info("Keine Earnings-Historie in PostgreSQL vorhanden.")

    with c2:
        st.markdown("<div class='section-kicker'>ANALYSTEN-EMPFEHLUNGEN (TREND)</div>", unsafe_allow_html=True)
        if not df_rec.empty:
            fig_rec = go.Figure()
            rec_series = [
                ("strong_buy", "Strong Buy", "#00e676"),
                ("buy", "Buy", "#2dd4bf"),
                ("hold", "Hold", "#fbbf24"),
                ("sell", "Sell", "#fb923c"),
                ("strong_sell", "Strong Sell", "#ff5252"),
            ]
            for col_k, lbl, color in rec_series:
                if col_k in df_rec.columns:
                    fig_rec.add_trace(go.Bar(x=df_rec["period"], y=df_rec[col_k], name=lbl, marker_color=color))
            apply_dark_plotly_layout(fig_rec, height=340)
            fig_rec.update_layout(barmode="stack", yaxis_title="Anzahl Analysten")
            st.plotly_chart(fig_rec, width="stretch")
        else:
            st.info("Keine Empfehlungs-Historie in PostgreSQL vorhanden.")

    # 3) EPS-Schätzungen, EPS-Trend (90d -> heute) & Revisionen
    if not df_est.empty:
        st.markdown("---")
        st.markdown("<div class='section-kicker'>KONSENS-SCHÄTZUNGEN &amp; REVISIONEN</div>", unsafe_allow_html=True)

        ec1, ec2 = st.columns([1.15, 1.0])
        with ec1:
            st.markdown("#### EPS-Schätzungs-Trend (90T → Aktuell)")
            fig_tr = go.Figure()
            trend_x = ["vor 90T", "vor 60T", "vor 30T", "vor 7T", "Aktuell"]
            trend_cols = ["eps_trend_90d", "eps_trend_60d", "eps_trend_30d", "eps_trend_7d", "eps_trend_current"]
            p_colors = [PALETTE["cyan"], PALETTE["teal"], PALETTE["emerald"], PALETTE["gold"]]
            for i, r in enumerate(df_est.itertuples(index=False)):
                vals = [getattr(r, c, None) for c in trend_cols]
                if any(pd.notna(v) for v in vals):
                    fig_tr.add_trace(
                        go.Scatter(x=trend_x, y=vals, mode="lines+markers", name=f"Periode {r.period}", line=dict(color=p_colors[i % len(p_colors)], width=2.4))
                    )
            apply_dark_plotly_layout(fig_tr, height=300)
            fig_tr.update_layout(yaxis_title=f"EPS ({curr})")
            st.plotly_chart(fig_tr, width="stretch")

        with ec2:
            st.markdown("#### Analysten-Revisionen (letzte 30 Tage)")
            fig_rev = go.Figure()
            fig_rev.add_trace(go.Bar(x=df_est["period"], y=df_est["rev_up_30d"], name="Upgrades (30T)", marker_color=PALETTE["emerald"]))
            fig_rev.add_trace(go.Bar(x=df_est["period"], y=df_est["rev_down_30d"], name="Downgrades (30T)", marker_color=PALETTE["coral"]))
            apply_dark_plotly_layout(fig_rev, height=300)
            fig_rev.update_layout(barmode="group", yaxis_title="Anzahl Revisionen")
            st.plotly_chart(fig_rev, width="stretch")

        # Kompakte Konsens-Tabelle
        est_tbl = pd.DataFrame(
            {
                "Periode": df_est["period"],
                "EPS Ø": df_est["eps_avg"],
                "EPS Tief–Hoch": [
                    f"{lo:.2f} – {hi:.2f}" if (pd.notna(lo) and pd.notna(hi)) else "N/A"
                    for lo, hi in zip(df_est["eps_low"], df_est["eps_high"])
                ],
                "EPS Wachstum": df_est["eps_growth"] * 100.0,
                "Umsatz Ø": [format_large_number(v) for v in df_est["rev_avg"]],
                "Umsatz Wachstum": df_est["rev_growth"] * 100.0,
                "Analysten": df_est["eps_analysts"],
                "Up / Down (30T)": [
                    f"+{int(u or 0)} / -{int(d or 0)}"
                    for u, d in zip(df_est["rev_up_30d"].fillna(0), df_est["rev_down_30d"].fillna(0))
                ],
            }
        )
        st.dataframe(
            est_tbl,
            width="stretch",
            hide_index=True,
            column_config={
                "EPS Ø": st.column_config.NumberColumn(format="%.2f"),
                "EPS Wachstum": st.column_config.NumberColumn(format="%+.1f%%"),
                "Umsatz Wachstum": st.column_config.NumberColumn(format="%+.1f%%"),
                "Analysten": st.column_config.NumberColumn(format="%.0f"),
            },
        )

    # 4) Short Interest Details & Corporate Governance Risk
    if metrics:
        st.markdown("---")
        sg1, sg2 = st.columns([1.0, 1.2])
        with sg1:
            st.markdown("<div class='section-kicker'>SHORT INTEREST &amp; MOMENTUM</div>", unsafe_allow_html=True)
            sh_now = _v(metrics, "shares_short")
            sh_prev = _v(metrics, "shares_short_prior_month")
            sh_chg = ((sh_now - sh_prev) / sh_prev) * 100.0 if (sh_now and sh_prev and sh_prev > 0) else None
            payout = _v(metrics, "payout_ratio")
            render_kpi_grid(
                [
                    {
                        "label": "Short % of Float",
                        "value": f"{short_pct:.2f}%" if short_pct is not None else "N/A",
                        "sub": f"Days to Cover: {short_ratio:.2f}" if short_ratio is not None else "",
                        "accent": PALETTE["coral"] if (short_pct is not None and short_pct >= 10) else PALETTE["cyan"],
                    },
                    {
                        "label": "Short-Aktien (Δ 1M)",
                        "value": format_large_number(sh_now) if sh_now else "N/A",
                        "sub": f"Vormonat: {sh_chg:+.1f}%" if sh_chg is not None else f"Payout Ratio: {payout*100:.1f}%" if payout is not None else "",
                        "accent": PALETTE["amber"] if (sh_chg is not None and sh_chg > 10) else PALETTE["teal"],
                    },
                ],
                cols=2,
            )

        with sg2:
            st.markdown("<div class='section-kicker'>GOVERNANCE RISK SCORES (1 = NIEDRIG · 10 = HOCH)</div>", unsafe_allow_html=True)
            risk_items = [
                ("Gesamtrisiko", _v(metrics, "overall_risk")),
                ("Audit", _v(metrics, "audit_risk")),
                ("Board", _v(metrics, "board_risk")),
                ("Vergütung", _v(metrics, "compensation_risk")),
                ("Aktionärsrechte", _v(metrics, "shareholder_rights_risk")),
            ]
            valid_risks = [(k, v) for k, v in risk_items if v is not None]
            if valid_risks:
                fig_rk = go.Figure(
                    go.Bar(
                        x=[k for k, _ in valid_risks],
                        y=[v for _, v in valid_risks],
                        marker_color=[
                            PALETTE["emerald"] if v <= 3 else (PALETTE["gold"] if v <= 6 else PALETTE["coral"])
                            for _, v in valid_risks
                        ],
                        text=[f"{int(v)}/10" for _, v in valid_risks],
                        textposition="outside",
                    )
                )
                apply_dark_plotly_layout(fig_rk, height=230, show_legend=False)
                fig_rk.update_layout(yaxis=dict(range=[0, 11.5], title="Risiko (1–10)"))
                st.plotly_chart(fig_rk, width="stretch")
            else:
                st.info("Keine Governance-Risk-Daten verfügbar.")
