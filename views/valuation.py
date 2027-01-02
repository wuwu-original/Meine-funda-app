"""Bewertungsrechner Hub: DCF, Greenwald (AV/EPV), Benjamin Graham & DDM."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

from analytics import calc_greenwald_valuation, get_col_series, prepare_quarterly_frames
from db_loader import load_macro_benchmarks, load_price_history
from ui.components import render_hero_banner, render_kpi_grid, render_mos_gauge
from ui.theme import PALETTE


def _safe_float(val: Any, fallback: float = 0.0) -> float:
    try:
        if val is None or pd.isna(val):
            return fallback
        return float(val)
    except Exception:
        return fallback


def render_valuation(ticker: str, data: dict[str, Any] | None) -> None:
    st.markdown("<div class='section-kicker'>INTRINSIC VALUE ENGINE · POSTGRESQL DWH &amp; FRED ZINS-BENCHMARKS</div>", unsafe_allow_html=True)
    st.markdown("## 🧮 Bewertungsrechner Hub")

    macro_bm = load_macro_benchmarks()
    if macro_bm:
        rf_10y = macro_bm.get("DGS10")
        ig_yield = macro_bm.get("IG_CORP_YIELD")
        cpi_yoy = macro_bm.get("CPIAUCSL_YOY")
        real_10y = macro_bm.get("REAL_YIELD_10Y")
        parts = []
        if rf_10y is not None:
            parts.append(f"US 10Y (Risikofrei): **{rf_10y:.2f}%**")
        if ig_yield is not None:
            parts.append(f"US IG Corp Yield (Graham Y): **{ig_yield:.2f}%**")
        if real_10y is not None:
            parts.append(f"Realzins 10Y: **{real_10y:.2f}%**")
        if cpi_yoy is not None:
            parts.append(f"US CPI YoY: **{cpi_yoy:.2f}%**")
        if parts:
            st.caption("🌍 Live-FRED-Benchmarks aus PostgreSQL: " + " · ".join(parts))

    default_graham_y = float(macro_bm.get("IG_CORP_YIELD", 4.5))

    defaults = {
        "price": 100.0,
        "shares": 1.0,
        "fcf": 100.0,
        "eps": 5.0,
        "net_debt": 0.0,
        "div_rate": 0.0,
        "currency": "USD",
    }

    if ticker and data and data.get("info"):
        info = data["info"]
        n_q = data["guv_q"].shape[1] if data["guv_q"] is not None and not data["guv_q"].empty else 0
        n_y = data["guv_a"].shape[1] if data["guv_a"] is not None and not data["guv_a"].empty else 0
        render_hero_banner(info, n_quarters=n_q, n_years=n_y)

        defaults["currency"] = info.get("currency", "USD")
        defaults["price"] = _safe_float(info.get("currentPrice"), 100.0)

        shares_val = _safe_float(info.get("sharesOutstanding"), 0.0)
        if shares_val <= 0 and data["guv_q"] is not None and not data["guv_q"].empty:
            guv_t = data["guv_q"].T
            for k in ("Basic Average Shares", "Diluted Average Shares"):
                if k in guv_t.columns and not guv_t[k].dropna().empty:
                    shares_val = _safe_float(guv_t[k].dropna().iloc[0], 0.0)
                    break
        defaults["shares"] = _safe_float(shares_val / 1e6, 1.0) if shares_val > 0 else 1.0

        eps_val = info.get("trailingEPS")
        if eps_val is None or pd.isna(eps_val):
            guv_q, _, _ = prepare_quarterly_frames(data)
            if not guv_q.empty and shares_val > 0:
                ni = get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"]).dropna().tail(4).sum()
                eps_val = ni / shares_val
        defaults["eps"] = _safe_float(eps_val, 5.0)
        defaults["div_rate"] = _safe_float(info.get("dividendRate"), 0.0)

        fcf_val = info.get("freeCashflow")
        if fcf_val is None or pd.isna(fcf_val):
            _, _, cf_q = prepare_quarterly_frames(data)
            if not cf_q.empty:
                fcf_s = get_col_series(cf_q, ["Free Cash Flow"]).dropna()
                if not fcf_s.empty:
                    fcf_val = fcf_s.tail(4).sum()
        defaults["fcf"] = _safe_float(fcf_val / 1e6, 100.0) if fcf_val is not None and pd.notna(fcf_val) else 100.0

        nd_val = info.get("netDebt")
        if nd_val is None or pd.isna(nd_val):
            nd_val = _safe_float(info.get("totalDebt"), 0.0) - _safe_float(info.get("totalCash"), 0.0)
        defaults["net_debt"] = _safe_float(nd_val / 1e6, 0.0)
    else:
        st.info("Wähle links in der Sidebar eine Aktie aus, um alle Modelle automatisch aus PostgreSQL vorauszufüllen.")

    c_unit = defaults["currency"]

    sub_dcf, sub_gw, sub_graham, sub_ddm = st.tabs(
        ["📊 DCF (10 Jahre)", "🏛️ Greenwald (AV / EPV)", "📐 Graham Formel", "💸 Dividend Discount (DDM)"]
    )

    with sub_dcf:
        c1, c2, c3 = st.columns(3)
        with c1:
            dcf_fcf = st.number_input(f"Free Cash Flow TTM (Mio. {c_unit})", value=defaults["fcf"], step=10.0, key=f"dcf_fcf_{ticker}")
            dcf_shares = st.number_input("Ausstehende Aktien (Mio.)", value=defaults["shares"], step=10.0, key=f"dcf_shares_{ticker}")
            dcf_price = st.number_input(f"Aktueller Kurs ({c_unit})", value=defaults["price"], step=1.0, key=f"dcf_price_{ticker}")
        with c2:
            dcf_g1 = st.number_input("Wachstum Jahre 1–5 (%)", value=10.0, step=1.0, key=f"dcf_g1_{ticker}") / 100
            dcf_g2 = st.number_input("Wachstum Jahre 6–10 (%)", value=5.0, step=1.0, key=f"dcf_g2_{ticker}") / 100
            dcf_gt = st.number_input("Terminales Wachstum (%)", value=2.5, step=0.5, key=f"dcf_gt_{ticker}") / 100
        with c3:
            dcf_wacc = st.number_input("WACC / Diskontierungssatz (%)", value=10.0, step=0.5, key=f"dcf_wacc_{ticker}") / 100
            dcf_nd = st.number_input(f"Netto-Schulden (Mio. {c_unit})", value=defaults["net_debt"], step=10.0, key=f"dcf_nd_{ticker}")

        if dcf_shares > 0 and dcf_wacc > dcf_gt:
            cur_cf = dcf_fcf
            pv_sum = 0.0
            for i in range(1, 6):
                cur_cf *= 1 + dcf_g1
                pv_sum += cur_cf / ((1 + dcf_wacc) ** i)
            for i in range(6, 11):
                cur_cf *= 1 + dcf_g2
                pv_sum += cur_cf / ((1 + dcf_wacc) ** i)
            tv = (cur_cf * (1 + dcf_gt)) / (dcf_wacc - dcf_gt)
            ev = pv_sum + tv / ((1 + dcf_wacc) ** 10)
            fair_v = (ev - dcf_nd) / dcf_shares
            mos = ((fair_v - dcf_price) / fair_v) * 100 if fair_v > 0 else -100.0

            render_kpi_grid(
                [
                    {"label": "DCF Fairer Wert", "value": f"{fair_v:,.2f} {c_unit}", "sub": "Barwert inkl. Terminal Value", "accent": PALETTE["emerald"] if fair_v >= dcf_price else PALETTE["coral"]},
                    {"label": "Aktueller Kurs", "value": f"{dcf_price:,.2f} {c_unit}", "sub": "Basis: PostgreSQL", "accent": PALETTE["cyan"]},
                    {"label": "Margin of Safety", "value": f"{mos:+.1f}%", "sub": "Unterbewertet" if mos > 0 else "Überbewertet", "accent": PALETTE["emerald"] if mos > 0 else PALETTE["coral"], "sub_color": PALETTE["emerald"] if mos > 0 else PALETTE["coral"]},
                ],
                cols=3,
            )
            st.plotly_chart(render_mos_gauge(fair_v, dcf_price, c_unit, "DCF"), width="stretch")
        else:
            st.error("Aktienanzahl muss > 0 und WACC größer als das terminale Wachstum sein.")

    with sub_gw:
        if ticker and data and data.get("info"):
            gc1, gc2, gc3 = st.columns(3)
            gw_wacc = gc1.number_input("WACC (%)", value=10.0, step=0.5, key=f"gw_wacc_{ticker}") / 100
            gw_mos = gc2.number_input("Sicherheitsmarge (%)", value=33.0, step=5.0, key=f"gw_mos_{ticker}") / 100
            gw_intang = gc3.checkbox("R&D (2J) + SG&A (1J) addieren", value=True, key=f"gw_int_{ticker}")

            df_p = load_price_history(ticker, stock_id=data["info"].get("stockId"), years=2)
            if df_p.empty:
                df_p = pd.DataFrame({"Close": [defaults["price"]]}, index=pd.DatetimeIndex([pd.Timestamp.today().normalize()]))

            gw_df = calc_greenwald_valuation(
                df_p,
                data,
                {
                    "cash_factor": 1.0, "recv_factor": 0.98, "inv_factor": 1.0, "ppe_factor": 1.2,
                    "use_intangibles": gw_intang, "rnd_years": 2.0, "sga_years": 1.0,
                    "wacc": gw_wacc, "margin_safety": gw_mos,
                },
            )
            if not gw_df.empty and not gw_df["EPV_PS"].dropna().empty:
                av = gw_df["AV_PS"].dropna().iloc[-1] if not gw_df["AV_PS"].dropna().empty else 0.0
                epv = gw_df["EPV_PS"].dropna().iloc[-1]
                buy = gw_df["Buy_Price"].dropna().iloc[-1]
                moat = gw_df["Franchise_Value"].dropna().iloc[-1] if not gw_df["Franchise_Value"].dropna().empty else np.nan
                render_kpi_grid(
                    [
                        {"label": "Asset Value (AV)", "value": f"{av:,.2f} {c_unit}", "sub": "Reproduktionswert / Aktie", "accent": PALETTE["amber"]},
                        {"label": "Earnings Power (EPV)", "value": f"{epv:,.2f} {c_unit}", "sub": "Ertragskraftwert / Aktie", "accent": PALETTE["emerald"]},
                        {"label": "Ziel-Kaufpreis (MoS)", "value": f"{buy:,.2f} {c_unit}", "sub": f"inkl. {gw_mos*100:.0f}% Sicherheit", "accent": PALETTE["cyan"]},
                        {"label": "Franchise Value (Moat)", "value": f"{moat*100:+.1f}%" if pd.notna(moat) else "N/A", "sub": "Starker Burggraben" if pd.notna(moat) and moat > 0 else "Kein Burggraben", "accent": PALETTE["emerald"] if pd.notna(moat) and moat > 0 else PALETTE["coral"]},
                    ],
                    cols=4,
                )
                st.plotly_chart(render_mos_gauge(epv, defaults["price"], c_unit, "Greenwald EPV"), width="stretch")
            else:
                st.warning("Nicht genügend Bilanz-/GuV-Daten in PostgreSQL für Greenwald vorhanden.")
        else:
            st.info("Wähle links eine Aktie aus.")

    with sub_graham:
        g1, g2 = st.columns(2)
        with g1:
            g_eps = st.number_input(f"TTM EPS ({c_unit})", value=defaults["eps"], step=0.5, key=f"gr_eps_{ticker}")
            g_price = st.number_input(f"Aktueller Kurs ({c_unit})", value=defaults["price"], step=1.0, key=f"gr_price_{ticker}")
        with g2:
            g_growth = st.number_input("Erwartetes Wachstum g (%)", value=5.0, step=1.0, key=f"gr_g_{ticker}")
            g_yield = st.number_input("US IG/AAA-Anleiherendite Y (%) [FRED-Default]", value=default_graham_y, step=0.1, key=f"gr_y_{ticker}")

        if g_yield > 0:
            gv = (g_eps * (8.5 + 2 * g_growth) * 4.4) / g_yield
            mos_g = ((gv - g_price) / gv) * 100 if gv > 0 else -100.0
            render_kpi_grid(
                [
                    {"label": "Graham Fair Value", "value": f"{gv:,.2f} {c_unit}", "sub": "V = EPS·(8.5+2g)·4.4 / Y", "accent": PALETTE["emerald"] if gv >= g_price else PALETTE["coral"]},
                    {"label": "Aktueller Kurs", "value": f"{g_price:,.2f} {c_unit}", "sub": "Basis: PostgreSQL", "accent": PALETTE["cyan"]},
                    {"label": "Margin of Safety", "value": f"{mos_g:+.1f}%", "sub": "Unterbewertet" if mos_g > 0 else "Überbewertet", "accent": PALETTE["emerald"] if mos_g > 0 else PALETTE["coral"]},
                ],
                cols=3,
            )
            st.plotly_chart(render_mos_gauge(gv, g_price, c_unit, "Graham"), width="stretch")

    with sub_ddm:
        d1, d2 = st.columns(2)
        with d1:
            ddm_div = st.number_input(f"Dividende pro Aktie ({c_unit})", value=defaults["div_rate"], step=0.1, key=f"ddm_d_{ticker}")
            ddm_price = st.number_input(f"Aktueller Kurs ({c_unit})", value=defaults["price"], step=1.0, key=f"ddm_p_{ticker}")
        with d2:
            ddm_g = st.number_input("Dividendenwachstum (%)", value=3.0, step=0.5, key=f"ddm_g_{ticker}") / 100
            ddm_r = st.number_input("Geforderte Rendite (%)", value=8.0, step=0.5, key=f"ddm_r_{ticker}") / 100

        if ddm_r <= ddm_g:
            st.error("Geforderte Rendite muss größer als das Dividendenwachstum sein.")
        elif ddm_div <= 0:
            st.info("Dieses Unternehmen zahlt aktuell keine Dividende (oder Dividende = 0).")
        else:
            dv = (ddm_div * (1 + ddm_g)) / (ddm_r - ddm_g)
            mos_d = ((dv - ddm_price) / dv) * 100 if dv > 0 else -100.0
            render_kpi_grid(
                [
                    {"label": "DDM Fair Value", "value": f"{dv:,.2f} {c_unit}", "sub": "Gordon Growth Modell", "accent": PALETTE["emerald"] if dv >= ddm_price else PALETTE["coral"]},
                    {"label": "Aktueller Kurs", "value": f"{ddm_price:,.2f} {c_unit}", "sub": "Basis: PostgreSQL", "accent": PALETTE["cyan"]},
                    {"label": "Margin of Safety", "value": f"{mos_d:+.1f}%", "sub": "Unterbewertet" if mos_d > 0 else "Überbewertet", "accent": PALETTE["emerald"] if mos_d > 0 else PALETTE["coral"]},
                ],
                cols=3,
            )
            st.plotly_chart(render_mos_gauge(dv, ddm_price, c_unit, "DDM"), width="stretch")
