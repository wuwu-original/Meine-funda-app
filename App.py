"""RP2 Analysis — Modernes Dark-Fintech-Dashboard (100 % PostgreSQL DWH + FRED)."""

from __future__ import annotations

import base64
import os
import warnings

import pandas as pd
import streamlit as st

from db_loader import check_db_connection, load_macro_benchmarks, load_stock_data, load_ticker_catalog
from ui.theme import PALETTE, TIER_META, inject_theme_css
from views.analysts import render_analysts
from views.charts import render_charts
from views.macro import render_macro
from views.overview import render_overview
from views.screener import render_screener
from views.valuation import render_valuation

warnings.filterwarnings("ignore")

st.set_page_config(
    page_title="RP2 Analysis · DWH Terminal",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_theme_css()

# ==========================================
# NAVIGATION & SIDEBAR
# ==========================================
PAGES = [
    "🌍 Makro & FRED",
    "🎯 Screener & Leaderboard",
    "🔍 Einzel-Analyse",
    "📊 Analysten & Earnings",
    "📈 Chart-Studio",
    "🧮 Bewertungsrechner",
]

if "active_page" not in st.session_state:
    st.session_state["active_page"] = "🔍 Einzel-Analyse"
if "selected_ticker" not in st.session_state:
    st.session_state["selected_ticker"] = "AAPL"


def _render_sidebar_logo() -> None:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    logo_path = next(
        (os.path.join(base_dir, f"logo.{ext}") for ext in ("png", "jpg", "jpeg") if os.path.exists(os.path.join(base_dir, f"logo.{ext}"))),
        None,
    )
    if logo_path:
        with open(logo_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        mime = "image/png" if logo_path.endswith("png") else "image/jpeg"
        img = f"<img src='data:{mime};base64,{b64}' style='width:46px;height:46px;object-fit:contain;border-radius:10px;'>"
    else:
        img = "<div style='width:46px;height:46px;border-radius:10px;background:linear-gradient(135deg,#00e676,#38bdf8);display:flex;align-items:center;justify-content:center;font-size:24px;'>📈</div>"

    st.markdown(
        f"""
        <div style="display:flex; align-items:center; gap:12px; padding:4px 0 12px 0;">
            {img}
            <div>
                <div style="font-size:1.25rem; font-weight:900; color:#f8fafc; line-height:1.1;">RP2 Analysis</div>
                <div style="font-size:0.74rem; color:#38bdf8; font-weight:700; letter-spacing:0.06em;">DWH TERMINAL</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


db_ok, db_msg, _ = check_db_connection()

with st.sidebar:
    _render_sidebar_logo()

    if not db_ok:
        st.error(db_msg)
        st.info("Bitte `.env` lokal oder `DATABASE_URL` in `st.secrets` konfigurieren.")
        st.stop()

    st.markdown("<div class='section-kicker'>NAVIGATION</div>", unsafe_allow_html=True)
    current_idx = PAGES.index(st.session_state["active_page"]) if st.session_state["active_page"] in PAGES else 2
    chosen_page = st.radio(
        "Ansicht wählen",
        PAGES,
        index=current_idx,
        label_visibility="collapsed",
    )
    if chosen_page != st.session_state["active_page"]:
        st.session_state["active_page"] = chosen_page
        st.rerun()

    st.markdown("---")
    st.markdown("<div class='section-kicker'>AKTIVE AKTIE</div>", unsafe_allow_html=True)

    catalog = load_ticker_catalog()
    tickers = catalog["ticker"].tolist() if not catalog.empty else []
    labels: dict[str, str] = {}
    if not catalog.empty:
        for r in catalog.itertuples(index=False):
            icon = TIER_META.get(str(r.tier), TIER_META["N/A"])["icon"]
            sc_txt = f" {r.score:.0f}" if pd.notna(r.score) else ""
            labels[r.ticker] = f"{icon}{sc_txt} · {r.ticker} — {r.name}"

    default_idx = tickers.index(st.session_state["selected_ticker"]) if st.session_state["selected_ticker"] in tickers else 0
    picked_box = st.selectbox(
        "Aktie suchen:",
        options=tickers,
        index=default_idx if tickers else None,
        format_func=lambda t: labels.get(t, t),
        placeholder="Symbol oder Name...",
    )
    manual_sym = st.text_input("Direkteingabe:", value="", placeholder="z.B. NVDA, AAPL, MSFT").strip().upper()
    active_ticker = manual_sym if manual_sym else (picked_box or "")
    if active_ticker:
        st.session_state["selected_ticker"] = active_ticker

    # Live Makro-Pulse Mini-Widget (FRED) auf jeder Seite sichtbar
    bm = load_macro_benchmarks()
    if bm:
        dgs10 = bm.get("DGS10")
        vix = bm.get("VIXCLS")
        sp = bm.get("T10Y2Y")
        sp_col = PALETTE["emerald"] if (sp is not None and sp >= 0) else PALETTE["coral"]
        vix_col = PALETTE["emerald"] if (vix is not None and vix < 20) else PALETTE["coral"]
        st.markdown(
            f"""
            <div style="margin-top:12px; padding:10px 12px; border-radius:10px;
                        background:rgba(15,23,42,0.85); border:1px solid rgba(148,163,184,0.16);
                        font-size:0.78rem; color:#cbd5e1;">
                <div style="font-size:0.7rem; font-weight:800; letter-spacing:0.08em; color:#38bdf8; margin-bottom:6px;">
                    🌍 FRED MAKRO-PULSE
                </div>
                <div style="display:flex; justify-content:space-between; margin-bottom:3px;">
                    <span>US 10Y Yield</span><b style="color:#f8fafc;">{f'{dgs10:.2f}%' if dgs10 is not None else 'N/A'}</b>
                </div>
                <div style="display:flex; justify-content:space-between; margin-bottom:3px;">
                    <span>10Y–2Y Spread</span><b style="color:{sp_col};">{f'{sp:+.2f}%' if sp is not None else 'N/A'}</b>
                </div>
                <div style="display:flex; justify-content:space-between;">
                    <span>CBOE VIX</span><b style="color:{vix_col};">{f'{vix:.1f}' if vix is not None else 'N/A'}</b>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("---")
    st.caption(f"🟢 {db_msg}")
    if st.button("🔄 Daten-Cache leeren", width="stretch"):
        st.cache_data.clear()
        st.rerun()

# ==========================================
# HAUPTBEREICH ROUTING
# ==========================================
active_page = st.session_state["active_page"]

if active_page == "🌍 Makro & FRED":
    render_macro()
elif active_page == "🎯 Screener & Leaderboard":
    render_screener()
else:
    stock_data = None
    if active_ticker:
        with st.spinner(f"Lade PostgreSQL-Daten für {active_ticker}..."):
            stock_data = load_stock_data(active_ticker)
            if not stock_data:
                st.error(f"Kein Eintrag für `{active_ticker}` in der PostgreSQL-Datenbank gefunden.")

    if active_page == "🔍 Einzel-Analyse":
        render_overview(active_ticker, stock_data)
    elif active_page == "📊 Analysten & Earnings":
        render_analysts(active_ticker, stock_data)
    elif active_page == "📈 Chart-Studio":
        render_charts(active_ticker, stock_data)
    elif active_page == "🧮 Bewertungsrechner":
        render_valuation(active_ticker, stock_data)
