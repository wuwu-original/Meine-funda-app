import base64
import os
import warnings

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from db_loader import (
    check_db_connection,
    load_price_history,
    load_screener_data,
    load_stock_data,
    load_ticker_catalog,
)

warnings.filterwarnings("ignore")

st.set_page_config(page_title="RP2 Analysis", page_icon="📈", layout="wide")

RP2_EXCLUDED_SECTORS = {
    "Energy Minerals",
    "Finance",
    "Government",
    "Non-Energy Minerals",
    "Utilities",
}
RP2_EXCLUDED_INDUSTRIES = {
    "Investment Trusts/Mutual Funds",
}

# ==========================================
# CUSTOM CSS & HINTERGRUND-ANIMATION
# ==========================================
custom_css = """
<style>
/* Der animierte Netzwerk-Hintergrund */
.stApp {
    background-color: #0b0f19 !important;
    background-image:
        url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='400' height='400'%3E%3Cg fill='%2326a69a' fill-opacity='0.4'%3E%3Ccircle cx='50' cy='50' r='2'/%3E%3Ccircle cx='200' cy='150' r='3'/%3E%3Ccircle cx='350' cy='50' r='1.5'/%3E%3Ccircle cx='100' cy='300' r='2.5'/%3E%3Ccircle cx='300' cy='350' r='2'/%3E%3Ccircle cx='400' cy='200' r='2'/%3E%3Ccircle cx='150' cy='400' r='1.5'/%3E%3Ccircle cx='0' cy='250' r='2'/%3E%3C/g%3E%3Cg stroke='%2326a69a' stroke-opacity='0.2' stroke-width='1'%3E%3Cline x1='50' y1='50' x2='200' y2='150'/%3E%3Cline x1='200' y1='150' x2='350' y2='50'/%3E%3Cline x1='50' y1='50' x2='100' y2='300'/%3E%3Cline x1='200' y1='150' x2='100' y2='300'/%3E%3Cline x1='200' y1='150' x2='300' y2='350'/%3E%3Cline x1='100' y1='300' x2='300' y2='350'/%3E%3Cline x1='350' y1='50' x2='300' y2='350'/%3E%3Cline x1='350' y1='50' x2='400' y2='200'/%3E%3Cline x1='300' y1='350' x2='400' y2='200'/%3E%3Cline x1='200' y1='150' x2='400' y2='200'/%3E%3Cline x1='100' y1='300' x2='150' y2='400'/%3E%3Cline x1='300' y1='350' x2='150' y2='400'/%3E%3Cline x1='50' y1='50' x2='0' y2='250'/%3E%3Cline x1='100' y1='300' x2='0' y2='250'/%3E%3Cline x1='200' y1='150' x2='0' y2='250'/%3E%3C/g%3E%3C/svg%3E"),
        url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='300' height='300'%3E%3Cg fill='%2342a5f5' fill-opacity='0.3'%3E%3Ccircle cx='30' cy='80' r='1.5'/%3E%3Ccircle cx='180' cy='40' r='2'/%3E%3Ccircle cx='250' cy='200' r='1'/%3E%3Ccircle cx='80' cy='250' r='2'/%3E%3Ccircle cx='300' cy='150' r='1.5'/%3E%3Ccircle cx='150' cy='300' r='1'/%3E%3C/g%3E%3Cg stroke='%2342a5f5' stroke-opacity='0.15' stroke-width='0.5'%3E%3Cline x1='30' y1='80' x2='180' y2='40'/%3E%3Cline x1='180' y1='40' x2='250' y2='200'/%3E%3Cline x1='250' y1='200' x2='80' y2='250'/%3E%3Cline x1='80' y1='250' x2='30' y2='80'/%3E%3Cline x1='180' y1='40' x2='300' y2='150'/%3E%3Cline x1='250' y1='200' x2='300' y2='150'/%3E%3Cline x1='80' y1='250' x2='150' y2='300'/%3E%3Cline x1='250' y1='200' x2='150' y2='300'/%3E%3C/g%3E%3C/svg%3E");
    background-size: 800px 800px, 500px 500px;
    background-position: 0 0, 0 0;
    animation: moveNets 120s linear infinite;
}

@keyframes moveNets {
    0% { background-position: 0 0, 0 0; }
    100% { background-position: 800px 800px, -500px 500px; }
}

[data-testid="stAppViewContainer"] {
    background-color: transparent !important;
}

.block-container {
    background-color: rgba(14, 17, 23, 0.15) !important;
    border-radius: 12px;
    padding: 2rem !important;
    box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.4);
    backdrop-filter: blur(1px);
    margin-top: 1.5rem;
}

[data-testid="stHeader"] {
    background-color: rgba(14, 17, 23, 0.3) !important;
    backdrop-filter: blur(5px);
}
</style>
"""
st.markdown(custom_css, unsafe_allow_html=True)

# ==========================================
# APP HEADER & LOGO
# ==========================================
base_dir = os.path.dirname(os.path.abspath(__file__))

logo_path = None
for ext in ["jpg", "jpeg", "png"]:
    temp_path = os.path.join(base_dir, f"logo.{ext}")
    if os.path.exists(temp_path):
        logo_path = temp_path
        break

if logo_path:
    with open(logo_path, "rb") as image_file:
        encoded_string = base64.b64encode(image_file.read()).decode()

    mime_type = "image/png" if logo_path.endswith("png") else "image/jpeg"
    logo_html = (
        f"<img src='data:{mime_type};base64,{encoded_string}' "
        "style='width: 90px; height: 90px; object-fit: contain; border-radius: 12px; "
        "box-shadow: 0 4px 8px rgba(0,0,0,0.1);'>"
    )
else:
    logo_html = (
        "<div style='background: linear-gradient(135deg, #26a69a 0%, #00796b 100%); "
        "width: 90px; height: 90px; display: flex; align-items: center; justify-content: center; "
        "border-radius: 12px; color: white; font-size: 40px;'>📈</div>"
    )

st.markdown(
    f"""
    <div style='display: flex; justify-content: center; align-items: center; gap: 20px; margin-bottom: 12px;'>
        {logo_html}
        <div>
            <h1 style='margin: 0; font-size: 32px;'>RP2 Analysis</h1>
            <p style='margin: 0; color: gray; font-size: 14px;'>Professional Fundamental &amp; Valuation Suite · PostgreSQL DWH</p>
        </div>
    </div>
""",
    unsafe_allow_html=True,
)

# DB-Verbindungsstatus & Cache-Refresh
db_ok, db_msg = check_db_connection()
status_col1, status_col2 = st.columns([5, 1])
with status_col1:
    if db_ok:
        st.caption(f"🟢 {db_msg}")
    else:
        st.error(db_msg)
        st.info(
            "Konfiguriere lokal eine `.env`-Datei (Vorlage: `.env.example`) oder in der "
            "Streamlit Cloud `DATABASE_URL` unter **App Settings → Secrets**."
        )
        st.stop()
with status_col2:
    if st.button("🔄 Daten neu laden", width="stretch"):
        st.cache_data.clear()
        st.rerun()


# ==========================================
# HILFSFUNKTIONEN FÜR STATEMENTS & INDIKATOREN
# ==========================================
def _get_col_series(df: pd.DataFrame, keys: list[str]) -> pd.Series:
    """Liefert die erste verfügbare Spalte (oder kombiniert Fallbacks per combine_first)."""
    result: pd.Series | None = None
    for k in keys:
        if k in df.columns:
            s = pd.to_numeric(df[k], errors="coerce")
            result = s if result is None else result.combine_first(s)
    if result is None:
        return pd.Series(np.nan, index=df.index, dtype="float64")
    return result


def _prepare_quarterly_frames(data: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Transponiert Quartals-Matrizen auf chronologische Zeitreihen (DatetimeIndex aufsteigend)."""
    def _prep(df: pd.DataFrame | None) -> pd.DataFrame:
        if df is None or df.empty:
            return pd.DataFrame()
        t = df.T.copy()
        t.index = pd.to_datetime(t.index)
        try:
            t.index = t.index.tz_localize(None)
        except Exception:
            pass
        return t.sort_index()

    return _prep(data.get("guv_q")), _prep(data.get("bilanz_q")), _prep(data.get("cashflow_q"))


def _get_aligned_shares(
    guv_q: pd.DataFrame,
    bilanz_q: pd.DataFrame,
    info: dict,
    target_index: pd.DatetimeIndex,
) -> pd.Series:
    """Kombiniert Shares aus GuV & Bilanz und füllt fehlende Quartale sauber auf."""
    s_guv = _get_col_series(guv_q, ["Basic Average Shares", "Diluted Average Shares"]) if not guv_q.empty else pd.Series(dtype="float64")
    s_bs = _get_col_series(bilanz_q, ["Ordinary Shares Number", "Share Issued"]) if not bilanz_q.empty else pd.Series(dtype="float64")

    combined = s_guv.reindex(target_index).combine_first(s_bs.reindex(target_index))
    combined = combined.ffill().bfill()
    if combined.isna().all():
        fallback = info.get("sharesOutstanding", np.nan)
        combined = pd.Series(fallback, index=target_index, dtype="float64")
    return combined


def _align_to_chart(fund: pd.DataFrame, df_chart: pd.DataFrame) -> pd.DataFrame:
    try:
        chart_idx = df_chart.index.tz_localize(None)
    except Exception:
        chart_idx = df_chart.index
    fund_copy = fund.copy()
    try:
        fund_copy.index = fund_copy.index.tz_localize(None)
    except Exception:
        pass
    merged = fund_copy.reindex(chart_idx.union(fund_copy.index)).sort_index().ffill()
    merged = merged.reindex(chart_idx)
    merged.index = df_chart.index
    return merged


def calc_sma(series: pd.Series, period: int) -> pd.Series:
    return series.rolling(window=period).mean()


def calc_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    return 100 - (100 / (1 + rs))


def calc_latest_rp2(data: dict) -> float:
    """Nutzt den RP2-Score aus Postgres (v_app_screener) mit Fallback auf Statement-Berechnung."""
    info = data.get("info") or {}
    db_rp2 = info.get("rp2Score")
    if db_rp2 is not None and pd.notna(db_rp2):
        return float(db_rp2)

    try:
        guv_q, bilanz_q, _ = _prepare_quarterly_frames(data)
        if guv_q.empty or bilanz_q.empty:
            return np.nan
        price = info.get("currentPrice", np.nan)
        if pd.isna(price) or price <= 0:
            return np.nan

        common_idx = guv_q.index.union(bilanz_q.index).sort_values()
        net_income_q = _get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"]).dropna()
        ebit_q = _get_col_series(guv_q, ["EBIT", "Operating Income"]).dropna()
        shares = _get_aligned_shares(guv_q, bilanz_q, info, common_idx).dropna().iloc[-1]

        net_income_ttm = (
            net_income_q.iloc[-4:].sum()
            if len(net_income_q) >= 4
            else net_income_q.sum() * (4 / max(len(net_income_q), 1))
        )
        ebit_ttm = (
            ebit_q.iloc[-4:].sum()
            if len(ebit_q) >= 4
            else ebit_q.sum() * (4 / max(len(ebit_q), 1))
        )

        eps_ttm = net_income_ttm / shares
        equity = _get_col_series(
            bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]
        ).dropna().iloc[-1]
        bvps = equity / shares

        total_assets = _get_col_series(bilanz_q, ["Total Assets"]).dropna().iloc[-1]
        current_liabilities_s = _get_col_series(bilanz_q, ["Current Liabilities"]).dropna()
        current_liabilities = current_liabilities_s.iloc[-1] if not current_liabilities_s.empty else 0.0
        invested_capital = total_assets - current_liabilities
        roic = ebit_ttm / invested_capital if invested_capital > 0 else 0.0

        inner_sqrt = 22.5 * eps_ttm * bvps
        sqrt_val = np.sqrt(max(inner_sqrt, 0.0)) if inner_sqrt >= 0 else 0.0
        return float((sqrt_val * (roic / price) * 100.0) - 20.0)
    except Exception:
        return np.nan


def calc_rp2_indicator(df_chart: pd.DataFrame, data: dict) -> pd.Series:
    guv_q, bilanz_q, _ = _prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.Series(np.nan, index=df_chart.index)

    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)

    net_income_q = _get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"])
    ebit_q = _get_col_series(guv_q, ["EBIT", "Operating Income"])
    shares = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)

    net_income_ttm = net_income_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    ebit_ttm = ebit_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()

    equity = _get_col_series(
        bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]
    ).reindex(common_idx).ffill()
    total_assets = _get_col_series(bilanz_q, ["Total Assets"]).reindex(common_idx).ffill()
    current_liab = _get_col_series(bilanz_q, ["Current Liabilities"]).reindex(common_idx).ffill().fillna(0.0)

    fund["EPS_TTM"] = net_income_ttm / shares
    fund["BVPS"] = equity / shares
    fund["Invested_Capital"] = total_assets - current_liab
    fund["ROIC"] = np.where(fund["Invested_Capital"] > 0, ebit_ttm / fund["Invested_Capital"], np.nan)

    fund_merged = _align_to_chart(fund, df_chart)
    inner_sqrt = 22.5 * fund_merged["EPS_TTM"] * fund_merged["BVPS"]
    sqrt_val = np.where(inner_sqrt >= 0, np.sqrt(np.maximum(inner_sqrt, 0.0)), np.nan)
    rp2 = (sqrt_val * (fund_merged["ROIC"] / df_chart["Close"]) * 100.0) - 20.0
    return pd.Series(rp2, index=df_chart.index)


def calc_rp2_cf_indicator(df_chart: pd.DataFrame, data: dict) -> pd.Series:
    guv_q, bilanz_q, cf_q = _prepare_quarterly_frames(data)
    if cf_q.empty or bilanz_q.empty or guv_q.empty:
        return pd.Series(np.nan, index=df_chart.index)

    info = data["info"]
    common_idx = cf_q.index.union(bilanz_q.index).union(guv_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)

    ocf_q = _get_col_series(
        cf_q, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]
    )
    ebit_q = _get_col_series(guv_q, ["EBIT", "Operating Income"])
    shares = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)

    ocf_ttm = ocf_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    ebit_ttm = ebit_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()

    equity = _get_col_series(
        bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]
    ).reindex(common_idx).ffill()
    total_assets = _get_col_series(bilanz_q, ["Total Assets"]).reindex(common_idx).ffill()
    current_liab = _get_col_series(bilanz_q, ["Current Liabilities"]).reindex(common_idx).ffill().fillna(0.0)

    fund["CFPS_TTM"] = ocf_ttm / shares
    fund["BVPS"] = equity / shares
    fund["Invested_Capital"] = total_assets - current_liab
    fund["ROIC"] = np.where(fund["Invested_Capital"] > 0, ebit_ttm / fund["Invested_Capital"], np.nan)

    fund_merged = _align_to_chart(fund, df_chart)
    inner_sqrt = 22.5 * fund_merged["CFPS_TTM"] * fund_merged["BVPS"]
    sqrt_val = np.where(inner_sqrt >= 0, np.sqrt(np.maximum(inner_sqrt, 0.0)), np.nan)
    rp2_cf = (sqrt_val * (fund_merged["ROIC"] / df_chart["Close"]) * 100.0) - 20.0
    return pd.Series(rp2_cf, index=df_chart.index)


def calc_rp2_peg_indicator(df_chart: pd.DataFrame, data: dict) -> pd.Series:
    guv_q, bilanz_q, _ = _prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.Series(np.nan, index=df_chart.index)

    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)

    net_income_q = _get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"])
    ebit_q = _get_col_series(guv_q, ["EBIT", "Operating Income"])
    shares = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)

    net_income_ttm = net_income_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    ebit_ttm = ebit_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    eps_ttm = net_income_ttm / shares
    eps_ttm_prev = eps_ttm.shift(4)
    eps_growth = ((eps_ttm - eps_ttm_prev) / eps_ttm_prev.abs()) * 100.0
    eps_growth = eps_growth.replace([np.inf, -np.inf], np.nan)

    equity = _get_col_series(
        bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]
    ).reindex(common_idx).ffill()
    total_assets = _get_col_series(bilanz_q, ["Total Assets"]).reindex(common_idx).ffill()
    current_liab = _get_col_series(bilanz_q, ["Current Liabilities"]).reindex(common_idx).ffill().fillna(0.0)

    fund["EPS_Adj"] = eps_ttm * eps_growth
    fund["BVPS"] = equity / shares
    fund["Invested_Capital"] = total_assets - current_liab
    fund["ROIC"] = np.where(fund["Invested_Capital"] > 0, (ebit_ttm / fund["Invested_Capital"]) * 100.0, np.nan)

    fund_merged = _align_to_chart(fund, df_chart)
    inner_sqrt = 2.0 * fund_merged["EPS_Adj"] * fund_merged["BVPS"]
    sqrt_val = np.where(inner_sqrt >= 0, np.sqrt(np.maximum(inner_sqrt, 0.0)), np.nan)
    rp2_peg = ((sqrt_val / df_chart["Close"]) * (fund_merged["ROIC"] / 15.0) - 1.0) * 10.0 - 10.0
    return pd.Series(rp2_peg, index=df_chart.index)


def calc_rp2_pe_indicator(df_chart: pd.DataFrame, data: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = _prepare_quarterly_frames(data)
    if guv_q.empty:
        return pd.DataFrame()

    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values() if not bilanz_q.empty else guv_q.index
    net_income_q = _get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"])
    shares = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    eps_ttm = net_income_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill() / shares

    fund_merged = _align_to_chart(pd.DataFrame({"EPS": eps_ttm}), df_chart)
    pe_vals = np.where(fund_merged["EPS"] > 0, df_chart["Close"] / fund_merged["EPS"], np.nan)
    pe_series = pd.Series(pe_vals, index=df_chart.index)

    return pd.DataFrame(
        {
            "PE": pe_series,
            "Average": pe_series.rolling(window=300, min_periods=1).mean(),
            "Buy": pe_series.expanding(min_periods=10).quantile(0.1),
            "Sell": pe_series.expanding(min_periods=10).quantile(0.9),
        }
    )


def calc_rp2_ev_ebitda_indicator(df_chart: pd.DataFrame, data: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = _prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.DataFrame()

    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values()

    ebitda_q = _get_col_series(guv_q, ["EBITDA", "Normalized EBITDA", "EBIT", "Operating Income"])
    ebitda_ttm = ebitda_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    debt = _get_col_series(bilanz_q, ["Total Debt"]).reindex(common_idx).ffill().fillna(0.0)
    cash = _get_col_series(
        bilanz_q, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]
    ).reindex(common_idx).ffill().fillna(0.0)

    fm = _align_to_chart(
        pd.DataFrame({"EBITDA": ebitda_ttm, "Shares": shares, "Debt": debt, "Cash": cash}), df_chart
    )
    ev = (df_chart["Close"] * fm["Shares"]) + fm["Debt"] - fm["Cash"]
    vals = np.where(fm["EBITDA"] > 0, ev / fm["EBITDA"], np.nan)
    s = pd.Series(vals, index=df_chart.index)

    return pd.DataFrame(
        {
            "EV_EBITDA": s,
            "Average": s.rolling(window=300, min_periods=1).mean(),
            "Buy": s.expanding(min_periods=10).quantile(0.1),
            "Sell": s.expanding(min_periods=10).quantile(0.9),
        }
    )


def calc_rp2_ev_sales_indicator(df_chart: pd.DataFrame, data: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = _prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.DataFrame()

    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values()

    rev_q = _get_col_series(guv_q, ["Total Revenue", "Operating Revenue"])
    rev_ttm = rev_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    debt = _get_col_series(bilanz_q, ["Total Debt"]).reindex(common_idx).ffill().fillna(0.0)
    cash = _get_col_series(
        bilanz_q, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]
    ).reindex(common_idx).ffill().fillna(0.0)

    fm = _align_to_chart(
        pd.DataFrame({"Revenue": rev_ttm, "Shares": shares, "Debt": debt, "Cash": cash}), df_chart
    )
    ev = (df_chart["Close"] * fm["Shares"]) + fm["Debt"] - fm["Cash"]
    vals = np.where(fm["Revenue"] > 0, ev / fm["Revenue"], np.nan)
    s = pd.Series(vals, index=df_chart.index)

    return pd.DataFrame(
        {
            "EV_Sales": s,
            "Average": s.rolling(window=300, min_periods=1).mean(),
            "Buy": s.expanding(min_periods=10).quantile(0.1),
            "Sell": s.expanding(min_periods=10).quantile(0.9),
        }
    )


def calc_rp2_p_fcf_indicator(df_chart: pd.DataFrame, data: dict) -> pd.DataFrame:
    guv_q, bilanz_q, cf_q = _prepare_quarterly_frames(data)
    if cf_q.empty:
        return pd.DataFrame()

    info = data["info"]
    common_idx = cf_q.index.union(guv_q.index).union(bilanz_q.index).sort_values()

    fcf_q = _get_col_series(cf_q, ["Free Cash Flow"])
    if fcf_q.isna().all():
        ocf = _get_col_series(cf_q, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        capex = _get_col_series(cf_q, ["Capital Expenditure"]).abs()
        fcf_q = ocf - capex

    fcf_ttm = fcf_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)

    fm = _align_to_chart(pd.DataFrame({"FCF": fcf_ttm, "Shares": shares}), df_chart)
    fcf_ps = fm["FCF"] / fm["Shares"]
    vals = np.where(fcf_ps > 0, df_chart["Close"] / fcf_ps, np.nan)
    s = pd.Series(vals, index=df_chart.index)

    return pd.DataFrame(
        {
            "P_FCF": s,
            "Average": s.rolling(window=300, min_periods=1).mean(),
            "Buy": s.expanding(min_periods=10).quantile(0.1),
            "Sell": s.expanding(min_periods=10).quantile(0.9),
        }
    )


def calc_rp2_intrinsic(df_chart: pd.DataFrame, data: dict, params: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = _prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.DataFrame()

    info = data["info"]
    common_idx = bilanz_q.index.union(guv_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)

    net_income_q = _get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"])
    shares_q = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    net_income_ttm = net_income_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    eps = net_income_ttm / shares_q

    equity = _get_col_series(
        bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]
    ).reindex(common_idx).ffill()
    bvps = equity / shares_q

    tangible_bv = _get_col_series(bilanz_q, ["Tangible Book Value", "Net Tangible Assets"]).reindex(common_idx).ffill()
    tbvps = tangible_bv / shares_q
    final_bvps = tbvps.where(tbvps.notna(), bvps)

    ebit_q = _get_col_series(guv_q, ["EBIT", "Operating Income"])
    ebit_ttm = ebit_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    total_assets = _get_col_series(bilanz_q, ["Total Assets"]).reindex(common_idx).ffill()
    current_liabilities = _get_col_series(bilanz_q, ["Current Liabilities"]).reindex(common_idx).ffill().fillna(0.0)
    invested_capital = total_assets - current_liabilities
    roic = np.where(invested_capital > 0, ebit_ttm / invested_capital, np.nan)

    cash_sti = _get_col_series(
        bilanz_q, ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]
    ).reindex(common_idx).ffill().fillna(0.0)
    recv_net = _get_col_series(bilanz_q, ["Net Receivables", "Accounts Receivable"]).reindex(common_idx).ffill().fillna(0.0)
    inv_val = _get_col_series(bilanz_q, ["Inventory"]).reindex(common_idx).ffill().fillna(0.0)
    ppe_net = _get_col_series(bilanz_q, ["Net PPE", "Properties"]).reindex(common_idx).ffill().fillna(0.0)
    short_term_debt = _get_col_series(
        bilanz_q, ["Current Debt", "Current Debt And Capital Lease Obligation"]
    ).reindex(common_idx).ffill().fillna(0.0)
    total_debt = _get_col_series(bilanz_q, ["Total Debt"]).reindex(common_idx).ffill().fillna(0.0)

    weighted_sum = (
        (params["w_cash"] * cash_sti)
        + (params["w_recv"] * recv_net)
        + (params["w_inv"] * inv_val)
        + (params["w_ppe"] * ppe_net)
        - short_term_debt
    )
    weighted_sumh = (
        (params["w_cash"] * cash_sti)
        + (params["w_recvh"] * recv_net)
        + (params["w_invh"] * inv_val)
        + (params["w_ppeh"] * ppe_net)
        - short_term_debt
    )
    weighted_sumtot = (
        (params["w_cash"] * cash_sti)
        + (params["w_recv"] * recv_net)
        + (params["w_inv"] * inv_val)
        + (params["w_ppe"] * ppe_net)
        - total_debt
    )

    fund["EPS"] = eps
    fund["Final_BVPS"] = final_bvps
    fund["ROIC"] = roic
    fund["Shares"] = shares_q
    fund["Sum"] = weighted_sum
    fund["Sum_H"] = weighted_sumh
    fund["Sum_Tot"] = weighted_sumtot

    fund_merged = _align_to_chart(fund, df_chart)

    valid_eps = fund_merged["EPS"].where(fund_merged["EPS"] > 0, np.nan)
    valid_bvps = fund_merged["Final_BVPS"].where(fund_merged["Final_BVPS"] > 0, np.nan)
    valid_roic = fund_merged["ROIC"].where(fund_merged["ROIC"] > 0, np.nan)

    current_pe = df_chart["Close"] / valid_eps
    inner_val = params["targetMultiplier"] * valid_eps * valid_bvps * valid_roic
    current_intrinsic = np.where(inner_val >= 0, np.sqrt(np.maximum(inner_val, 0.0)), np.nan)
    intrinsic_value = current_intrinsic * (1.0 + params["expectedGrowth"]) * (params["normalizedPE"] / current_pe)

    shares_arr = fund_merged["Shares"]
    if params["normalizePS"]:
        val_ps = np.where(shares_arr > 0, fund_merged["Sum"] / shares_arr, fund_merged["Sum"])
        val_psh = np.where(shares_arr > 0, fund_merged["Sum_H"] / shares_arr, fund_merged["Sum_H"])
        val_pstot = np.where(shares_arr > 0, fund_merged["Sum_Tot"] / shares_arr, fund_merged["Sum_Tot"])
    else:
        val_ps = fund_merged["Sum"]
        val_psh = fund_merged["Sum_H"]
        val_pstot = fund_merged["Sum_Tot"]

    return pd.DataFrame(
        {
            "IntrinsicValue": intrinsic_value,
            "CurrentIntrinsic": current_intrinsic,
            "Val_PS": val_ps,
            "Val_PSH": val_psh,
            "Val_PSTOT": val_pstot,
        },
        index=df_chart.index,
    )


def calc_greenwald_valuation(df_chart: pd.DataFrame, data: dict, params: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = _prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.DataFrame()

    info = data["info"]
    common_idx = bilanz_q.index.union(guv_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)

    cash = _get_col_series(
        bilanz_q, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]
    ).reindex(common_idx).ffill().fillna(0.0)
    receivables = _get_col_series(bilanz_q, ["Net Receivables", "Accounts Receivable"]).reindex(common_idx).ffill().fillna(0.0)
    inventory = _get_col_series(bilanz_q, ["Inventory"]).reindex(common_idx).ffill().fillna(0.0)
    ppe_net = _get_col_series(bilanz_q, ["Net PPE", "Properties"]).reindex(common_idx).ffill().fillna(0.0)
    total_liabilities = _get_col_series(
        bilanz_q, ["Total Liabilities Net Minority Interest", "Total Liabilities"]
    ).reindex(common_idx).ffill().fillna(0.0)

    shares_aligned = _get_aligned_shares(guv_q, bilanz_q, info, common_idx)

    rnd_q = _get_col_series(guv_q, ["Research And Development"]).fillna(0.0)
    sga_q = _get_col_series(guv_q, ["Selling General And Administration", "Operating Expense"]).fillna(0.0)
    ebit_q = _get_col_series(guv_q, ["EBIT", "Operating Income"]).fillna(0.0)
    tax_q = _get_col_series(guv_q, ["Tax Provision"]).fillna(0.0)
    pretax_q = _get_col_series(guv_q, ["Pretax Income"]).fillna(0.0)

    rnd_ttm = rnd_q.rolling(window=4, min_periods=1).sum().abs().reindex(common_idx).ffill()
    sga_ttm = sga_q.rolling(window=4, min_periods=1).sum().abs().reindex(common_idx).ffill()
    ebit_ttm = ebit_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()
    tax_ttm = tax_q.rolling(window=4, min_periods=1).sum().abs().reindex(common_idx).ffill()
    pretax_ttm = pretax_q.rolling(window=4, min_periods=1).sum().reindex(common_idx).ffill()

    adj_cash = cash * params.get("cash_factor", 1.0)
    adj_recv = receivables * params.get("recv_factor", 0.98)
    adj_inv = inventory * params.get("inv_factor", 1.0)
    adj_ppe = ppe_net * params.get("ppe_factor", 1.2)

    add_rnd = (
        (rnd_ttm * params.get("rnd_years", 2.0))
        if params.get("use_intangibles", True)
        else pd.Series(0.0, index=common_idx)
    )
    add_sga = (
        (sga_ttm * params.get("sga_years", 1.0))
        if params.get("use_intangibles", True)
        else pd.Series(0.0, index=common_idx)
    )

    total_reproduction_assets = adj_cash + adj_recv + adj_inv + adj_ppe + add_rnd + add_sga
    av_total = total_reproduction_assets - total_liabilities
    av_per_share = np.where(shares_aligned > 0, av_total / shares_aligned, np.nan)

    eff_tax_rate = np.where(pretax_ttm != 0, tax_ttm / pretax_ttm, 0.25)
    final_tax_rate = np.clip(eff_tax_rate, 0.0, 0.40)

    nopat = ebit_ttm * (1.0 - final_tax_rate)
    epv_total = nopat / params.get("wacc", 0.10)
    epv_per_share = np.where(shares_aligned > 0, epv_total / shares_aligned, np.nan)

    fund["AV_PS"] = av_per_share
    fund["EPV_PS"] = epv_per_share

    fund_merged = _align_to_chart(fund, df_chart)
    buy_price = fund_merged["EPV_PS"] * (1.0 - params.get("margin_safety", 0.33))
    franchise_value = np.where(
        fund_merged["AV_PS"] > 0,
        (fund_merged["EPV_PS"] / fund_merged["AV_PS"]) - 1.0,
        np.nan,
    )

    return pd.DataFrame(
        {
            "AV_PS": fund_merged["AV_PS"],
            "EPV_PS": fund_merged["EPV_PS"],
            "Buy_Price": buy_price,
            "Franchise_Value": franchise_value,
        },
        index=df_chart.index,
    )


def format_large_number(x):
    try:
        val = float(x)
        if pd.isna(val):
            return "N/A"
        if abs(val) >= 1e9:
            return f"{val / 1e9:.2f} B"
        if abs(val) >= 1e6:
            return f"{val / 1e6:.2f} M"
        if abs(val) >= 1e3:
            return f"{val / 1e3:.2f} K"
        return f"{val:.2f}"
    except Exception:
        return x


def calculate_historical_stats(guv: pd.DataFrame, bilanz: pd.DataFrame) -> pd.DataFrame:
    if guv is None or bilanz is None or guv.empty or bilanz.empty:
        return pd.DataFrame()

    common_cols = guv.columns.intersection(bilanz.columns)
    if len(common_cols) == 0:
        return pd.DataFrame()

    g = guv[common_cols]
    b = bilanz[common_cols]

    stats = pd.DataFrame(
        index=[
            "Brutto-Marge (%)",
            "Operative Marge (%)",
            "Netto-Marge (%)",
            "ROE (%)",
            "ROA (%)",
            "Debt to Equity",
            "Current Ratio",
        ],
        columns=common_cols,
    )

    def get_row(df, keys):
        for k in keys:
            if k in df.index:
                return pd.to_numeric(df.loc[k], errors="coerce")
        return pd.Series(np.nan, index=df.columns)

    revenue = get_row(g, ["Total Revenue", "Operating Revenue"])
    gross_profit = get_row(g, ["Gross Profit"])
    op_income = get_row(g, ["Operating Income", "EBIT"])
    net_income = get_row(g, ["Net Income", "Net Income Common Stockholders"])

    equity = get_row(b, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"])
    assets = get_row(b, ["Total Assets"])
    current_assets = get_row(b, ["Current Assets"])
    current_liabilities = get_row(b, ["Current Liabilities"])
    total_debt = get_row(b, ["Total Debt", "Long Term Debt"])

    stats.loc["Brutto-Marge (%)"] = (gross_profit / revenue) * 100
    stats.loc["Operative Marge (%)"] = (op_income / revenue) * 100
    stats.loc["Netto-Marge (%)"] = (net_income / revenue) * 100
    stats.loc["ROE (%)"] = (net_income / equity) * 100
    stats.loc["ROA (%)"] = (net_income / assets) * 100
    stats.loc["Debt to Equity"] = total_debt / equity
    stats.loc["Current Ratio"] = current_assets / current_liabilities

    stats.replace([np.inf, -np.inf], np.nan, inplace=True)
    stats.columns = [str(col).split(" ")[0] for col in stats.columns]
    return stats.astype(float).round(2)


def render_statement(title: str, df_annual: pd.DataFrame, df_quarterly: pd.DataFrame, key_prefix: str):
    has_q = df_quarterly is not None and not df_quarterly.empty
    has_a = df_annual is not None and not df_annual.empty
    if not has_q and not has_a:
        st.warning(f"Keine Daten für {title} in PostgreSQL vorhanden.")
        return

    col1, col2, col3 = st.columns([1.2, 1.2, 1.2])
    with col1:
        options = []
        if has_q:
            options.append("Quartalsweise")
        if has_a:
            options.append("Jährlich")
        period = st.radio(f"Zeitraum für {title}:", options, horizontal=True, key=f"radio_{key_prefix}")
    with col2:
        detail = st.radio("Detailgrad:", ["Kompakt", "Alle Zeilen"], horizontal=True, key=f"detail_{key_prefix}")
    with col3:
        max_periods = st.selectbox(
            "Anzahl Perioden:",
            [8, 16, 28, 40, "Alle"],
            index=1,
            key=f"periods_{key_prefix}",
        )

    df = df_quarterly.copy() if period == "Quartalsweise" else df_annual.copy()
    df = df.dropna(how="all")
    if max_periods != "Alle":
        df = df.iloc[:, : int(max_periods)]
    df.columns = [str(col).split(" ")[0] for col in df.columns]

    main_metrics = [
        "Total Revenue",
        "Gross Profit",
        "Operating Income",
        "EBIT",
        "Net Income",
        "Net Income Common Stockholders",
        "Total Assets",
        "Current Assets",
        "Total Liabilities Net Minority Interest",
        "Current Liabilities",
        "Stockholders Equity",
        "Total Equity Gross Minority Interest",
        "Total Debt",
        "Net Debt",
        "Operating Cash Flow",
        "Investing Cash Flow",
        "Financing Cash Flow",
        "Free Cash Flow",
        "End Cash Position",
    ]

    display_df = df.copy()
    if detail == "Kompakt":
        filtered_idx = [
            idx for idx in display_df.index if any(m.lower() == str(idx).lower() for m in main_metrics)
        ]
        if filtered_idx:
            display_df = display_df.loc[filtered_idx]

    st.write("**Interaktive Grafik**")
    chart_placeholder = st.empty()

    st.write("**Datenmatrix (Klicke links auf die Zeile für den Chart):**")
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
                    sign = "+" if growth > 0 else ""
                    val_str = f"{val_str} ({sign}{growth:.1f}%)"
            formatted_col.append(val_str)
        view_df[col] = formatted_col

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
        if pd.notna(max_val):
            if max_val >= 1e9:
                chart_data = chart_data / 1e9
                suffix = " (in Mrd. / B)"
            elif max_val >= 1e6:
                chart_data = chart_data / 1e6
                suffix = " (in Mio. / M)"
            elif max_val >= 1e3:
                chart_data = chart_data / 1e3
                suffix = " (in Tsd. / K)"
            else:
                suffix = ""
            if suffix:
                chart_data.columns = [f"{col}{suffix}" for col in chart_data.columns]

        with chart_placeholder:
            fig = go.Figure()
            for col in chart_data.columns:
                fig.add_trace(go.Bar(x=chart_data.index, y=chart_data[col], name=col))
            fig.update_layout(
                barmode="group",
                margin=dict(l=10, r=10, t=10, b=10),
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig, width="stretch")


# ==========================================
# GLOBALE TICKER-AUSWAHL (AUS POSTGRESQL)
# ==========================================
st.markdown("### 🌐 Globale Ticker-Suche")

if "selected_ticker" not in st.session_state:
    st.session_state["selected_ticker"] = "AAPL"

catalog_df = load_ticker_catalog()
catalog_tickers = catalog_df["ticker"].tolist() if not catalog_df.empty else []
catalog_labels = {}
if not catalog_df.empty:
    for row in catalog_df.itertuples(index=False):
        badges = []
        if row.has_statements:
            badges.append("Statements")
        if row.has_prices:
            badges.append("Kurse")
        badge_str = f" [{' · '.join(badges)}]" if badges else ""
        catalog_labels[row.ticker] = f"{row.ticker} — {row.name} ({row.country}){badge_str}"

search_col1, search_col2 = st.columns([3, 1.2])
with search_col1:
    default_idx = 0
    if st.session_state["selected_ticker"] in catalog_tickers:
        default_idx = catalog_tickers.index(st.session_state["selected_ticker"])
    selected_from_box = st.selectbox(
        "Aktie aus PostgreSQL wählen (Suche nach Symbol oder Name):",
        options=catalog_tickers,
        index=default_idx if catalog_tickers else None,
        format_func=lambda t: catalog_labels.get(t, t),
        placeholder="Ticker oder Firmenname tippen...",
    )
with search_col2:
    manual_ticker = st.text_input(
        "Oder Ticker direkt eingeben:",
        value="",
        placeholder="z.B. AAPL, MSFT, SAP",
    ).strip().upper()

global_ticker = manual_ticker if manual_ticker else (selected_from_box or "")
if global_ticker:
    st.session_state["selected_ticker"] = global_ticker

global_data = None
if global_ticker:
    with st.spinner(f"Lade PostgreSQL-Daten für {global_ticker}..."):
        global_data = load_stock_data(global_ticker)
        if not global_data:
            st.error(f"Kein Eintrag für `{global_ticker}` in der PostgreSQL-Datenbank gefunden.")

tab1, tab2, tab3, tab4 = st.tabs(
    [
        "🔍 Einzel-Analyse",
        "🎯 Screener",
        "📈 Kursverlauf & Indikatoren",
        "🧮 Bewertungsrechner Hub",
    ]
)

# ==========================================
# TAB 1: EINZEL-ANALYSE
# ==========================================
with tab1:
    st.header("Aktie analysieren")

    if global_ticker and global_data and global_data["info"]:
        data = global_data
        info = data["info"]
        curr = info.get("currency", "USD")
        n_q = data["guv_q"].shape[1] if data["guv_q"] is not None and not data["guv_q"].empty else 0
        n_y = data["guv_a"].shape[1] if data["guv_a"] is not None and not data["guv_a"].empty else 0

        st.success(
            f"**{info.get('shortName', global_ticker)}** (`{info.get('exchangeSymbol', global_ticker)}`) · "
            f"{info.get('country', 'N/A')} · {info.get('sector', 'N/A')} / {info.get('industry', 'N/A')} · "
            f"Historie in Postgres: **{n_q} Quartale / {n_y} Jahre**"
        )

        mcap = info.get("marketCap", np.nan)
        mcap_b = mcap / 1e9 if pd.notna(mcap) and mcap > 0 else np.nan
        kgv = info.get("trailingPE", np.nan)
        kbv = info.get("priceToBook", np.nan)
        roic = data["calc_roic"] * 100 if pd.notna(data["calc_roic"]) else np.nan
        roc = data["calc_roc"] * 100 if pd.notna(data["calc_roc"]) else np.nan
        latest_rp2_score = calc_latest_rp2(data)

        col1, col2, col3 = st.columns(3)
        col1.metric("KGV (TTM)", f"{kgv:.1f}" if pd.notna(kgv) else "N/A")
        col2.metric("KBV (MRQ)", f"{kbv:.1f}" if pd.notna(kbv) else "N/A")
        col3.metric(f"M.Cap ({curr})", f"{mcap_b:.1f} B" if pd.notna(mcap_b) else "N/A")

        col4, col5, col6 = st.columns(3)
        col4.metric("ROIC (TTM)", f"{roic:.1f}%" if pd.notna(roic) else "N/A")
        col5.metric("ROC Greenblatt (ca.)", f"{roc:.1f}%" if pd.notna(roc) else "N/A")
        col6.metric("RP2 Power Score", f"{latest_rp2_score:.1f}%" if pd.notna(latest_rp2_score) else "N/A")

        st.markdown("---")

        sub1, sub2, sub3, sub4, sub5, sub6 = st.tabs(
            ["GuV", "Bilanz", "Cashflow", "Statistiken", "Insider Anteile", "Insider Trades"]
        )

        with sub1:
            render_statement("GuV (Income Statement)", data["guv_a"], data["guv_q"], "guv")
        with sub2:
            render_statement("Bilanz (Balance Sheet)", data["bilanz_a"], data["bilanz_q"], "bilanz")
        with sub3:
            render_statement("Cashflow", data["cashflow_a"], data["cashflow_q"], "cf")
        with sub4:
            st.write("**Historische Verhältnisse**")
            period_stats = st.radio(
                "Zeitraum für Statistiken:", ["Quartalsweise", "Jährlich"], horizontal=True, key="radio_stats"
            )
            hist_stats = (
                calculate_historical_stats(data["guv_q"], data["bilanz_q"])
                if period_stats == "Quartalsweise"
                else calculate_historical_stats(data["guv_a"], data["bilanz_a"])
            )

            if hist_stats is not None and not hist_stats.empty:
                max_stat_cols = st.selectbox("Anzahl Perioden:", [8, 16, 28, "Alle"], index=1, key="stat_periods")
                if max_stat_cols != "Alle":
                    hist_stats = hist_stats.iloc[:, : int(max_stat_cols)]

                chart_placeholder_stats = st.empty()
                st.write("**Datenmatrix (Klicke links auf die Zeile für Trend-Analyse):**")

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
                                    diff = val - prev_val
                                    sign = "+" if diff > 0 else ""
                                    val_str = f"{val_str} ({sign}{diff:.1f} pp)"
                                else:
                                    growth = ((val - prev_val) / abs(prev_val)) * 100
                                    sign = "+" if growth > 0 else ""
                                    val_str = f"{val_str} ({sign}{growth:.1f}%)"
                        formatted_col.append(val_str)
                    view_stats[col] = formatted_col

                selection_event_stats = st.dataframe(
                    view_stats,
                    width="stretch",
                    on_select="rerun",
                    selection_mode="multi-row",
                    key=f"df_select_stats_{period_stats}_{max_stat_cols}",
                )

                selected_rows_stats = selection_event_stats.selection.rows
                selected_metrics_stats = (
                    hist_stats.iloc[selected_rows_stats].index.tolist()
                    if selected_rows_stats
                    else (hist_stats.index.tolist()[:1] if not hist_stats.empty else [])
                )

                if selected_metrics_stats:
                    chart_data_stats = hist_stats.loc[selected_metrics_stats].T.sort_index()
                    with chart_placeholder_stats:
                        st.line_chart(chart_data_stats)
            else:
                st.warning("Nicht genügend historische Statement-Daten vorhanden.")

        with sub5:
            st.markdown("#### Eigentümerstruktur (Major Holders)")
            if data["insider"] is not None and not data["insider"].empty:
                df_insider = data["insider"].copy()
                formatted_vals = []
                for idx, val in df_insider["Wert"].items():
                    if pd.isna(val):
                        formatted_vals.append("N/A")
                    elif "Anzahl" in str(idx):
                        formatted_vals.append(f"{int(round(val)):,}".replace(",", "."))
                    else:
                        formatted_vals.append(f"{val * 100:.2f}%")
                df_insider["Wert"] = formatted_vals
                st.dataframe(df_insider, width="stretch")
            else:
                st.info("Keine Major-Holders-Daten in PostgreSQL verfügbar.")

            if data.get("insider_purchases") is not None and not data["insider_purchases"].empty:
                st.markdown("#### Insider-Aktivitäten (6M Zusammenfassung)")
                df_ip = data["insider_purchases"].rename(
                    columns={
                        "iptype": "Typ",
                        "purchases": "Käufe",
                        "sales": "Verkäufe",
                        "netsharespurchasedsold": "Netto",
                        "totalinsidersharesheld": "Insider-Aktien gesamt",
                        "percnetsharespurchasedsold": "Netto (%)",
                        "percbuyshares": "Käufe (%)",
                        "percsellshares": "Verkäufe (%)",
                        "archive_date": "Stand",
                    }
                )
                st.dataframe(df_ip, width="stretch", hide_index=True)

        with sub6:
            if data["insider_trans"] is not None and not data["insider_trans"].empty:
                st.dataframe(data["insider_trans"], width="stretch", hide_index=True)
            else:
                st.info("Keine Insider-Transaktionen in PostgreSQL gefunden.")
    elif not global_ticker:
        st.info("Bitte wähle oben eine Aktie aus, um die Analyse zu starten.")


# ==========================================
# TAB 2: GLOBALER SCREENER (ALLE ~20.452 POSTGRES-AKTIEN)
# ==========================================
with tab2:
    st.header("Globaler Screener (PostgreSQL DWH)")
    with st.spinner("Lade globales Aktien-Universum aus PostgreSQL..."):
        screener_df = load_screener_data()

    if not screener_df.empty:
        total_n = len(screener_df)
        latest_arch = screener_df["_archive_date"].dropna().max()
        arch_str = str(latest_arch)[:10] if pd.notna(latest_arch) else "N/A"
        st.caption(
            f"Universum: **{total_n:,}** globale Aktien aus `dwh.v_app_screener` (Stand: {arch_str})".replace(",", ".")
        )

        # Kategorische Filter (leer = alle)
        cat1, cat2, cat3 = st.columns(3)
        with cat1:
            alle_laender = sorted(screener_df["Land"].dropna().unique().tolist())
            gewaehlte_laender = st.multiselect(
                "Land (leer = alle):", alle_laender, default=[], placeholder="Alle Länder"
            )
        with cat2:
            alle_sektoren = sorted(screener_df["Sektor"].dropna().unique().tolist())
            gewaehlte_sektoren = st.multiselect(
                "Sektor (leer = alle):", alle_sektoren, default=[], placeholder="Alle Sektoren"
            )
        with cat3:
            sub_ind_src = (
                screener_df[screener_df["Sektor"].isin(gewaehlte_sektoren)]
                if gewaehlte_sektoren
                else screener_df
            )
            alle_industrien = sorted(sub_ind_src["Industrie"].dropna().unique().tolist())
            gewaehlte_industrien = st.multiselect(
                "Industrie (leer = alle):", alle_industrien, default=[], placeholder="Alle Industrien"
            )

        # Schnellfilter
        q1, q2, q3, q4 = st.columns(4)
        with q1:
            only_rp2_pos = st.checkbox("Nur RP2 > 0", value=False)
        with q2:
            apply_rp2_exclusions = st.checkbox(
                "RP2-Branchenfilter (ohne Finance/Utilities/Minerals)", value=False
            )
        with q3:
            only_with_statements = st.checkbox("Nur mit Statements in DB", value=False)
        with q4:
            only_with_prices = st.checkbox("Nur mit Kursdaten in DB", value=False)

        st.markdown("### 🎛️ Numerische Filterkriterien")
        st.caption("Lasse ein Feld leer, wenn das Kriterium nicht gefiltert werden soll.")

        col_f1, col_f2, col_f3, col_f4, col_f5, col_f6 = st.columns(6)
        with col_f1:
            st.markdown("**M.Cap (Mrd)**")
            min_mcap = st.number_input("Min M.Cap", value=None, placeholder="Kein Limit", key="mcap_min")
            max_mcap = st.number_input("Max M.Cap", value=None, placeholder="Kein Limit", key="mcap_max")
        with col_f2:
            st.markdown("**KGV**")
            min_kgv = st.number_input("Min KGV", value=None, placeholder="Kein Limit", key="kgv_min")
            max_kgv = st.number_input("Max KGV", value=None, placeholder="Kein Limit", key="kgv_max")
        with col_f3:
            st.markdown("**KBV**")
            min_kbv = st.number_input("Min KBV", value=None, placeholder="Kein Limit", key="kbv_min")
            max_kbv = st.number_input("Max KBV", value=None, placeholder="Kein Limit", key="kbv_max")
        with col_f4:
            st.markdown("**RP2 Power (%)**")
            min_rp2 = st.number_input("Min RP2", value=None, placeholder="Kein Limit", key="rp2_min")
            max_rp2 = st.number_input("Max RP2", value=None, placeholder="Kein Limit", key="rp2_max")
        with col_f5:
            st.markdown("**ROIC (%)**")
            min_roic = st.number_input("Min ROIC", value=None, placeholder="Kein Limit", key="roic_min")
            max_roic = st.number_input("Max ROIC", value=None, placeholder="Kein Limit", key="roic_max")
        with col_f6:
            st.markdown("**ROE (%)**")
            min_roe = st.number_input("Min ROE", value=None, placeholder="Kein Limit", key="roe_min")
            max_roe = st.number_input("Max ROE", value=None, placeholder="Kein Limit", key="roe_max")

        sort_c1, sort_c2, sort_c3 = st.columns([2, 1.2, 1.2])
        with sort_c1:
            sort_col = st.selectbox(
                "Sortieren nach:",
                ["RP2 Power (%)", "M.Cap (Mrd)", "ROIC (%)", "ROE (%)", "KGV", "KBV", "Div. Rendite (%)"],
                index=0,
            )
        with sort_c2:
            sort_asc = st.radio("Richtung:", ["Absteigend", "Aufsteigend"], horizontal=True) == "Aufsteigend"
        with sort_c3:
            display_limit = st.selectbox("Max. Zeilen:", [100, 250, 500, 1000, "Alle"], index=1)

        mask = pd.Series(True, index=screener_df.index)
        if gewaehlte_laender:
            mask &= screener_df["Land"].isin(gewaehlte_laender)
        if gewaehlte_sektoren:
            mask &= screener_df["Sektor"].isin(gewaehlte_sektoren)
        if gewaehlte_industrien:
            mask &= screener_df["Industrie"].isin(gewaehlte_industrien)
        if only_rp2_pos:
            mask &= screener_df["RP2 Power (%)"].gt(0).fillna(False)
        if apply_rp2_exclusions:
            mask &= ~screener_df["Sektor"].isin(RP2_EXCLUDED_SECTORS)
            mask &= ~screener_df["Industrie"].isin(RP2_EXCLUDED_INDUSTRIES)
        if only_with_statements:
            mask &= screener_df["Statements"]
        if only_with_prices:
            mask &= screener_df["Kurse"]

        for col_name, vmin, vmax in [
            ("M.Cap (Mrd)", min_mcap, max_mcap),
            ("KGV", min_kgv, max_kgv),
            ("KBV", min_kbv, max_kbv),
            ("RP2 Power (%)", min_rp2, max_rp2),
            ("ROIC (%)", min_roic, max_roic),
            ("ROE (%)", min_roe, max_roe),
        ]:
            if vmin is not None:
                mask &= screener_df[col_name].ge(vmin).fillna(False)
            if vmax is not None:
                mask &= screener_df[col_name].le(vmax).fillna(False)

        display_cols = [
            "Ticker",
            "Name",
            "Land",
            "Sektor",
            "Industrie",
            "Währung",
            "Kurs",
            "M.Cap (Mrd)",
            "KGV",
            "KBV",
            "Marge (%)",
            "ROE (%)",
            "ROIC (%)",
            "RP2 Power (%)",
            "Div. Rendite (%)",
            "Statements",
            "Kurse",
        ]
        gefiltert = (
            screener_df.loc[mask, display_cols]
            .sort_values(by=sort_col, ascending=sort_asc, na_position="last")
            .reset_index(drop=True)
        )

        st.write(f"**Treffer: {len(gefiltert):,} Unternehmen**".replace(",", "."))
        if len(gefiltert) > 0:
            shown_df = gefiltert if display_limit == "Alle" else gefiltert.head(int(display_limit))
            if display_limit != "Alle" and len(gefiltert) > int(display_limit):
                st.caption(f"Zeige Top {display_limit} von {len(gefiltert):,} Treffern.".replace(",", "."))

            screener_event = st.dataframe(
                shown_df,
                width="stretch",
                hide_index=True,
                on_select="rerun",
                selection_mode="single-row",
                column_config={
                    "Kurs": st.column_config.NumberColumn(format="%.2f"),
                    "M.Cap (Mrd)": st.column_config.NumberColumn(format="%.2f"),
                    "KGV": st.column_config.NumberColumn(format="%.1f"),
                    "KBV": st.column_config.NumberColumn(format="%.1f"),
                    "Marge (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    "ROE (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    "ROIC (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    "RP2 Power (%)": st.column_config.NumberColumn(format="%.1f%%"),
                    "Div. Rendite (%)": st.column_config.NumberColumn(format="%.2f%%"),
                },
            )

            if screener_event.selection.rows:
                picked_ticker = str(shown_df.iloc[screener_event.selection.rows[0]]["Ticker"])
                if st.button(f"🔍 {picked_ticker} in Einzel-Analyse & Charts übernehmen"):
                    st.session_state["selected_ticker"] = picked_ticker
                    st.rerun()
        else:
            st.warning("Keine Unternehmen entsprechen deinen Filterkriterien.")
    else:
        st.warning("Keine Daten in `dwh.v_app_screener` gefunden.")


# ==========================================
# TAB 3: KURSVERLAUF & INDIKATOREN (100 % POSTGRES)
# ==========================================
with tab3:
    st.header("Historischer Kursverlauf & Indikatoren")

    col_c1, col_c2, col_c3, col_c4 = st.columns([1, 0.9, 1.5, 1.6])
    with col_c1:
        st.markdown(f"**Aktueller Ticker:** `{global_ticker if global_ticker else 'Keiner'}`")
    with col_c2:
        years_label = st.selectbox("Zeitraum:", ["1 Jahr", "3 Jahre", "5 Jahre", "10 Jahre", "Max"], index=3)
        years_map = {"1 Jahr": 1, "3 Jahre": 3, "5 Jahre": 5, "10 Jahre": 10, "Max": 25}
        years_val = years_map[years_label]
    with col_c3:
        overlay_ind = st.multiselect(
            "Overlays (im Chart):",
            ["SMA 50", "SMA 200", "RP2 Intrinsic Value", "Liquiditätswert pro Aktie", "Greenwald Valuation"],
        )
    with col_c4:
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

    needs_params = (
        "RP2 Intrinsic Value" in overlay_ind
        or "Liquiditätswert pro Aktie" in overlay_ind
        or "Greenwald Valuation" in overlay_ind
    )

    if needs_params:
        st.markdown("### ⚙️ Parameter-Einstellungen")
        with st.container():
            if "RP2 Intrinsic Value" in overlay_ind:
                st.markdown("**RP2 Intrinsic Value:**")
                col_p1, col_p2, col_p3 = st.columns(3)
                rp2iv_params["targetMultiplier"] = col_p1.number_input("Bewertungs-Multiplikator", value=112.5, step=1.0)
                rp2iv_params["expectedGrowth"] = col_p2.number_input("Erw. Gewinnwachstum (nächste 12M)", value=0.0, step=0.01)
                rp2iv_params["normalizedPE"] = col_p3.number_input("Ziel KGV", value=15.0, step=1.0)
                st.write("")

            if "Liquiditätswert pro Aktie" in overlay_ind:
                st.markdown("**Gewichtung der Vermögenswerte (Liquiditätswert):**")
                col_w1, col_w2, col_w3, col_w4 = st.columns(4)
                rp2iv_params["w_cash"] = col_w1.number_input("Cash & STI", value=1.00, step=0.05)
                rp2iv_params["w_recv"] = col_w2.number_input("Forderungen (netto)", value=0.75, step=0.05)
                rp2iv_params["w_inv"] = col_w3.number_input("Vorräte", value=0.50, step=0.05)
                rp2iv_params["w_ppe"] = col_w4.number_input("Sachanlagen", value=0.01, step=0.05)

                st.markdown("**Alternative obere Gewichte:**")
                col_w1h, col_w2h, col_w3h = st.columns(3)
                rp2iv_params["w_recvh"] = col_w1h.number_input("Forderungen (H)", value=0.90, step=0.05)
                rp2iv_params["w_invh"] = col_w2h.number_input("Vorräte (H)", value=0.75, step=0.05)
                rp2iv_params["w_ppeh"] = col_w3h.number_input("Sachanlagen (H)", value=0.50, step=0.05)

                rp2iv_params["normalizePS"] = st.checkbox("Pro Aktie anzeigen (÷ Shares)", value=True)
                st.write("")

            if "Greenwald Valuation" in overlay_ind:
                st.markdown("**Greenwald Valuation: Deep Dive Analysis:**")
                st.caption("1. Materielle Assets anpassen")
                g1, g2, g3, g4 = st.columns(4)
                greenwald_params["cash_factor"] = g1.number_input("Cash Faktor", value=1.0, min_value=0.9, max_value=1.0, step=0.01)
                greenwald_params["recv_factor"] = g2.number_input("Forderungen Faktor", value=0.98, min_value=0.5, step=0.01)
                greenwald_params["inv_factor"] = g3.number_input("Vorräte Faktor", value=1.0, min_value=0.5, max_value=2.0, step=0.05)
                greenwald_params["ppe_factor"] = g4.number_input("PP&E Faktor", value=1.2, min_value=0.5, max_value=5.0, step=0.1)

                st.caption("2. Immaterielle Reproduktionskosten")
                g5, g6, g7 = st.columns(3)
                greenwald_params["use_intangibles"] = g5.checkbox("R&D und SG&A addieren?", value=True)
                greenwald_params["rnd_years"] = g6.number_input("Jahre an R&D addieren", value=2.0, min_value=0.0, step=0.5)
                greenwald_params["sga_years"] = g7.number_input("Jahre an SG&A addieren", value=1.0, min_value=0.0, step=0.5)

                st.caption("3. Bewertung & WACC")
                g8, g9 = st.columns(2)
                greenwald_params["wacc"] = g8.number_input("WACC (Kapitalkosten)", value=0.10, step=0.005)
                greenwald_params["margin_safety"] = g9.number_input("Sicherheitsmarge (MoS)", value=0.33, step=0.05)

    st.markdown("---")

    if global_ticker and global_data:
        stock_id = global_data["info"].get("stockId")
        curr = global_data["info"].get("currency", "USD")
        with st.spinner(f"Lade Wochenkurse für {global_ticker} aus PostgreSQL..."):
            df_chart = load_price_history(global_ticker, stock_id=stock_id, years=years_val)

        if not df_chart.empty:
            st.caption(
                f"📊 **{len(df_chart)} Wochenkerzen** aus `dwh.factprices` "
                f"({df_chart.index.min().strftime('%Y-%m-%d')} bis {df_chart.index.max().strftime('%Y-%m-%d')})"
            )

            num_subcharts = len(sub_ind)
            row_heights = [0.6] + [0.4 / num_subcharts] * num_subcharts if num_subcharts > 0 else [1.0]
            subplot_titles = [f"{global_ticker} ({curr})"] + list(sub_ind)

            fig = make_subplots(
                rows=num_subcharts + 1,
                cols=1,
                shared_xaxes=True,
                vertical_spacing=0.05,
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
                    name="Kurs",
                ),
                row=1,
                col=1,
            )

            if "SMA 50" in overlay_ind:
                fig.add_trace(
                    go.Scatter(x=df_chart.index, y=calc_sma(df_chart["Close"], 50), line=dict(color="blue", width=1.5), name="SMA 50"),
                    row=1,
                    col=1,
                )
            if "SMA 200" in overlay_ind:
                fig.add_trace(
                    go.Scatter(x=df_chart.index, y=calc_sma(df_chart["Close"], 200), line=dict(color="orange", width=2), name="SMA 200"),
                    row=1,
                    col=1,
                )

            df_iv = None
            if "RP2 Intrinsic Value" in overlay_ind or "Liquiditätswert pro Aktie" in overlay_ind:
                df_iv = calc_rp2_intrinsic(df_chart, global_data, rp2iv_params)

            if "RP2 Intrinsic Value" in overlay_ind and df_iv is not None and not df_iv.empty:
                fig.add_trace(
                    go.Scatter(x=df_iv.index, y=df_iv["IntrinsicValue"], line=dict(color="#42a5f5", width=2), name="Intrinsischer Wert"),
                    row=1,
                    col=1,
                )
                fig.add_trace(
                    go.Scatter(x=df_iv.index, y=df_iv["CurrentIntrinsic"], line=dict(color="gold", width=2), name="Intrinsisch (ohne Wachstum)"),
                    row=1,
                    col=1,
                )

            if "Liquiditätswert pro Aktie" in overlay_ind and df_iv is not None and not df_iv.empty:
                fig.add_trace(
                    go.Scatter(x=df_iv.index, y=df_iv["Val_PS"], line=dict(color="gray", width=2), name="Konservative Vermögenssumme"),
                    row=1,
                    col=1,
                )
                fig.add_trace(
                    go.Scatter(x=df_iv.index, y=df_iv["Val_PSH"], line=dict(color="darkgray", width=2), name="Obere Vermögenssumme"),
                    row=1,
                    col=1,
                )
                fig.add_trace(
                    go.Scatter(x=df_iv.index, y=df_iv["Val_PSTOT"], line=dict(color="lightblue", width=2), name="Summe mit allen Verb."),
                    row=1,
                    col=1,
                )

            if "Greenwald Valuation" in overlay_ind:
                df_gw = calc_greenwald_valuation(df_chart, global_data, greenwald_params)
                if not df_gw.empty:
                    fig.add_trace(
                        go.Scatter(x=df_gw.index, y=df_gw["EPV_PS"], line=dict(color="#26a69a", width=2), name="EPV (Ertragskraft)"),
                        row=1,
                        col=1,
                    )
                    fig.add_trace(
                        go.Scatter(x=df_gw.index, y=df_gw["AV_PS"], line=dict(color="orange", width=2), name="AV (Reproduktion)"),
                        row=1,
                        col=1,
                    )
                    fig.add_trace(
                        go.Scatter(x=df_gw.index, y=df_gw["Buy_Price"], mode="markers", marker=dict(color="#42a5f5", size=4), name="Kaufpreis (MoS)"),
                        row=1,
                        col=1,
                    )

                    latest_av = df_gw["AV_PS"].dropna().iloc[-1] if not df_gw["AV_PS"].dropna().empty else np.nan
                    latest_epv = df_gw["EPV_PS"].dropna().iloc[-1] if not df_gw["EPV_PS"].dropna().empty else np.nan
                    latest_franchise = (
                        df_gw["Franchise_Value"].dropna().iloc[-1] if not df_gw["Franchise_Value"].dropna().empty else np.nan
                    )

                    st.markdown("**Greenwald Live-Bewertung (Aktuellstes Quartal):**")
                    mc1, mc2, mc3 = st.columns(3)
                    mc1.metric(f"AV (Reproduktion) / Aktie", f"{latest_av:.2f} {curr}" if pd.notna(latest_av) else "N/A")
                    mc2.metric(f"EPV (Ertragskraft) / Aktie", f"{latest_epv:.2f} {curr}" if pd.notna(latest_epv) else "N/A")
                    if pd.notna(latest_franchise):
                        mc3.metric(
                            "Franchise Value (Moat)",
                            f"{latest_franchise * 100:.1f}%",
                            delta="Moat Vorhanden" if latest_franchise > 0 else "Kein Moat",
                            delta_color="normal" if latest_franchise > 0 else "inverse",
                        )
                    else:
                        mc3.metric("Franchise Value (Moat)", "N/A")

            current_row = 2
            for ind in sub_ind:
                if ind == "RSI 14":
                    rsi_vals = calc_rsi(df_chart["Close"], 14)
                    fig.add_trace(go.Scatter(x=df_chart.index, y=rsi_vals, line=dict(color="#ab47bc", width=1.5), name="RSI 14"), row=current_row, col=1)
                    fig.add_hline(y=70, line_dash="dot", line_color="red", row=current_row, col=1)
                    fig.add_hline(y=30, line_dash="dot", line_color="green", row=current_row, col=1)

                elif ind == "RP2 Indikator (SinepTrader)":
                    rp2_vals = calc_rp2_indicator(df_chart, global_data)
                    colors = ["#26a69a" if pd.notna(v) and v >= 0 else "#ef5350" for v in rp2_vals]
                    fig.add_trace(go.Bar(x=rp2_vals.index, y=rp2_vals, marker_color=colors, name="RP2"), row=current_row, col=1)
                    fig.add_hline(y=0, line_dash="dot", line_color="gray", row=current_row, col=1)

                elif ind == "RP2 CF Indikator (SinepTrader)":
                    rp2_cf_vals = calc_rp2_cf_indicator(df_chart, global_data)
                    colors = ["#26a69a" if pd.notna(v) and v >= 0 else "#ef5350" for v in rp2_cf_vals]
                    fig.add_trace(go.Bar(x=rp2_cf_vals.index, y=rp2_cf_vals, marker_color=colors, name="RP2 CF"), row=current_row, col=1)
                    fig.add_hline(y=0, line_dash="dot", line_color="gray", row=current_row, col=1)

                elif ind == "RP2 PEG Indikator (SinepTrader)":
                    rp2_peg_vals = calc_rp2_peg_indicator(df_chart, global_data)
                    colors = ["#26a69a" if pd.notna(v) and v >= 0 else "#ef5350" for v in rp2_peg_vals]
                    fig.add_trace(go.Bar(x=rp2_peg_vals.index, y=rp2_peg_vals, marker_color=colors, name="RP2 PEG"), row=current_row, col=1)
                    fig.add_hline(y=0, line_dash="dot", line_color="gray", row=current_row, col=1)

                elif ind == "RP2 P E (SinepTrader)":
                    df_pe = calc_rp2_pe_indicator(df_chart, global_data)
                    if not df_pe.empty:
                        fig.add_trace(go.Scatter(x=df_pe.index, y=df_pe["PE"], line=dict(color="#42a5f5", width=2), name="P/E"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_pe.index, y=df_pe["Average"], line=dict(color="gray", width=1.5), name="SMA 300"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_pe.index, y=df_pe["Buy"], line=dict(color="#26a69a", width=1, dash="dash"), name="Buy Zone"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_pe.index, y=df_pe["Sell"], line=dict(color="#ef5350", width=1, dash="dash"), name="Sell Zone"), row=current_row, col=1)

                elif ind == "RP2 EV EBITDA (SinepTrader)":
                    df_ev = calc_rp2_ev_ebitda_indicator(df_chart, global_data)
                    if not df_ev.empty:
                        fig.add_trace(go.Scatter(x=df_ev.index, y=df_ev["EV_EBITDA"], line=dict(color="#42a5f5", width=2), name="EV/EBITDA"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_ev.index, y=df_ev["Average"], line=dict(color="gray", width=1.5), name="SMA 300"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_ev.index, y=df_ev["Buy"], line=dict(color="#26a69a", width=1, dash="dash"), name="Buy Zone"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_ev.index, y=df_ev["Sell"], line=dict(color="#ef5350", width=1, dash="dash"), name="Sell Zone"), row=current_row, col=1)

                elif ind == "RP2 EV Sales (SinepTrader)":
                    df_sales = calc_rp2_ev_sales_indicator(df_chart, global_data)
                    if not df_sales.empty:
                        fig.add_trace(go.Scatter(x=df_sales.index, y=df_sales["EV_Sales"], line=dict(color="#42a5f5", width=2), name="EV/Sales"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_sales.index, y=df_sales["Average"], line=dict(color="gray", width=1.5), name="SMA 300"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_sales.index, y=df_sales["Buy"], line=dict(color="#26a69a", width=1, dash="dash"), name="Buy Zone"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_sales.index, y=df_sales["Sell"], line=dict(color="#ef5350", width=1, dash="dash"), name="Sell Zone"), row=current_row, col=1)

                elif ind == "RP2 P FCF (SinepTrader)":
                    df_p_fcf = calc_rp2_p_fcf_indicator(df_chart, global_data)
                    if not df_p_fcf.empty:
                        fig.add_trace(go.Scatter(x=df_p_fcf.index, y=df_p_fcf["P_FCF"], line=dict(color="#42a5f5", width=2), name="P/FCF"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_p_fcf.index, y=df_p_fcf["Average"], line=dict(color="gray", width=1.5), name="SMA 300"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_p_fcf.index, y=df_p_fcf["Buy"], line=dict(color="#26a69a", width=1, dash="dash"), name="Buy Zone"), row=current_row, col=1)
                        fig.add_trace(go.Scatter(x=df_p_fcf.index, y=df_p_fcf["Sell"], line=dict(color="#ef5350", width=1, dash="dash"), name="Sell Zone"), row=current_row, col=1)

                current_row += 1

            fig.update_layout(
                xaxis_rangeslider_visible=False,
                margin=dict(l=10, r=10, t=35, b=10),
                height=520 + (num_subcharts * 170),
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(14,17,23,0.4)",
                showlegend=True,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig, width="stretch")
        else:
            st.warning(
                f"Für `{global_ticker}` sind aktuell noch keine Wochenkurse in `dwh.factprices` vorhanden "
                "(z. B. außerhalb des `v_dimstock`-Universums oder Backfill noch ausstehend)."
            )
    else:
        st.info("Bitte wähle oben eine Aktie aus, um den Kursverlauf zu laden.")


# ==========================================
# TAB 4: BEWERTUNGSRECHNER HUB (100 % POSTGRES)
# ==========================================
with tab4:
    st.header("🧮 Bewertungsrechner Hub")
    st.write("Berechne den fairen Wert (Intrinsic Value) eines Unternehmens mit verschiedenen finanzmathematischen Modellen.")

    defaults = {
        "price": 100.0,
        "shares": 1.0,
        "fcf": 100.0,
        "eps": 5.0,
        "net_debt": 0.0,
        "div_rate": 0.0,
        "currency": "USD",
    }

    def safe_float(val, fallback=0.0):
        try:
            if val is None or pd.isna(val):
                return fallback
            return float(val)
        except Exception:
            return fallback

    if global_ticker and global_data and global_data["info"]:
        info = global_data["info"]
        defaults["currency"] = info.get("currency", "USD")
        defaults["price"] = safe_float(info.get("currentPrice"), 100.0)

        shares_val = safe_float(info.get("sharesOutstanding"), 0.0)
        if shares_val <= 0 and global_data["guv_q"] is not None and not global_data["guv_q"].empty:
            guv_q_t = global_data["guv_q"].T
            for k in ("Basic Average Shares", "Diluted Average Shares"):
                if k in guv_q_t.columns and not guv_q_t[k].dropna().empty:
                    shares_val = safe_float(guv_q_t[k].dropna().iloc[0], 0.0)
                    break
        defaults["shares"] = safe_float(shares_val / 1e6, 1.0) if shares_val > 0 else 1.0

        eps_val = info.get("trailingEPS")
        if eps_val is None or pd.isna(eps_val):
            guv_q, _, _ = _prepare_quarterly_frames(global_data)
            if not guv_q.empty and shares_val > 0:
                ni = _get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"]).dropna().tail(4).sum()
                eps_val = ni / shares_val
        defaults["eps"] = safe_float(eps_val, 5.0)

        defaults["div_rate"] = safe_float(info.get("dividendRate"), 0.0)

        fcf_val = info.get("freeCashflow")
        if fcf_val is None or pd.isna(fcf_val):
            _, _, cf_q = _prepare_quarterly_frames(global_data)
            if not cf_q.empty:
                fcf_s = _get_col_series(cf_q, ["Free Cash Flow"]).dropna()
                if not fcf_s.empty:
                    fcf_val = fcf_s.tail(4).sum()
        defaults["fcf"] = safe_float(fcf_val / 1e6, 100.0) if fcf_val is not None and pd.notna(fcf_val) else 100.0

        net_debt_val = info.get("netDebt")
        if net_debt_val is None or pd.isna(net_debt_val):
            td = safe_float(info.get("totalDebt"), 0.0)
            ca = safe_float(info.get("totalCash"), 0.0)
            net_debt_val = td - ca
        defaults["net_debt"] = safe_float(net_debt_val / 1e6, 0.0)

        c_unit = defaults["currency"]
        st.success(
            f"Basisdaten für **{info.get('shortName', global_ticker)}** aus PostgreSQL geladen "
            f"(Kurs: {defaults['price']:.2f} {c_unit}, EPS: {defaults['eps']:.2f} {c_unit}, FCF: {defaults['fcf']:.1f} Mio. {c_unit})."
        )
    elif not global_ticker:
        st.info("Tipp: Wähle oben eine Aktie aus, um alle Modelle automatisch aus PostgreSQL vorauszufüllen.")

    c_unit = defaults["currency"]
    st.markdown("---")

    sub_dcf, sub_greenwald, sub_graham, sub_ddm = st.tabs(
        [
            "📊 DCF (Discounted Cash Flow)",
            "🏛️ Greenwald Valuation",
            "🏛️ Graham Formel",
            "💸 Dividend Discount Model",
        ]
    )

    with sub_dcf:
        st.markdown("### Discounted Cash Flow Modell (10 Jahre)")
        st.write("Berechnet den Barwert aller zukünftigen Cashflows. Ideal für Unternehmen mit stabilen, vorhersehbaren Zahlungsströmen.")

        col_d1, col_d2, col_d3 = st.columns(3)
        with col_d1:
            dcf_fcf = st.number_input(f"Aktueller Free Cash Flow (in Mio. {c_unit})", value=defaults["fcf"], step=10.0, key=f"dcf_fcf_{global_ticker}")
            dcf_shares = st.number_input("Ausstehende Aktien (in Mio.)", value=defaults["shares"], step=10.0, key=f"dcf_shares_{global_ticker}")
            dcf_price = st.number_input(f"Aktueller Aktienkurs ({c_unit})", value=defaults["price"], step=1.0, key=f"dcf_price_{global_ticker}")
        with col_d2:
            dcf_g1 = st.number_input("Wachstum Jahre 1-5 (%)", value=10.0, step=1.0, key=f"dcf_g1_{global_ticker}") / 100
            dcf_g2 = st.number_input("Wachstum Jahre 6-10 (%)", value=5.0, step=1.0, key=f"dcf_g2_{global_ticker}") / 100
            dcf_gt = st.number_input("Terminales Wachstum ab J10 (%)", value=2.5, step=0.5, key=f"dcf_gt_{global_ticker}") / 100
        with col_d3:
            dcf_wacc = st.number_input("Diskontierungssatz / WACC (%)", value=10.0, step=0.5, key=f"dcf_wacc_{global_ticker}") / 100
            dcf_net_debt = st.number_input(
                f"Netto-Schulden (in Mio. {c_unit})",
                value=defaults["net_debt"],
                step=10.0,
                help="Schulden minus Cash. Negative Zahl bedeutet Netto-Cash.",
                key=f"dcf_net_debt_{global_ticker}",
            )

        if st.button("DCF Berechnen", key=f"btn_dcf_{global_ticker}"):
            if dcf_shares <= 0 or dcf_wacc <= dcf_gt:
                st.error("Fehler: Aktienanzahl muss > 0 sein und WACC muss größer als das terminale Wachstum sein.")
            else:
                cf_projections = []
                current_cf = dcf_fcf
                for i in range(1, 6):
                    current_cf *= 1 + dcf_g1
                    cf_projections.append(current_cf / ((1 + dcf_wacc) ** i))
                for i in range(6, 11):
                    current_cf *= 1 + dcf_g2
                    cf_projections.append(current_cf / ((1 + dcf_wacc) ** i))

                terminal_value = (current_cf * (1 + dcf_gt)) / (dcf_wacc - dcf_gt)
                pv_terminal_value = terminal_value / ((1 + dcf_wacc) ** 10)
                enterprise_value = sum(cf_projections) + pv_terminal_value
                equity_value = enterprise_value - dcf_net_debt
                intrinsic_value_per_share = equity_value / dcf_shares
                margin_of_safety = (
                    ((intrinsic_value_per_share - dcf_price) / intrinsic_value_per_share) * 100
                    if intrinsic_value_per_share > 0
                    else -100.0
                )

                st.markdown("#### Ergebnis DCF")
                res1, res2, res3 = st.columns(3)
                res1.metric("Fairer Wert (pro Aktie)", f"{intrinsic_value_per_share:.2f} {c_unit}")
                res2.metric("Aktueller Kurs", f"{dcf_price:.2f} {c_unit}")
                res3.metric(
                    "Margin of Safety",
                    f"{margin_of_safety:.1f}%",
                    delta="Unterbewertet" if margin_of_safety > 0 else "Überbewertet",
                    delta_color="normal" if margin_of_safety > 0 else "inverse",
                )

    with sub_greenwald:
        st.markdown("### Greenwald Valuation Framework")
        st.markdown(
            """
        **Earnings Power Value (EPV) vs. Asset Value (AV)** von Bruce Greenwald (Columbia University).
        Dieses Modell analysiert die wirkliche Ertragskraft ohne unzuverlässige langfristige Wachstumsprognosen.
        """
        )

        if global_ticker and global_data and global_data["info"]:
            try:
                stock_id = global_data["info"].get("stockId")
                df_gw_prices = load_price_history(global_ticker, stock_id=stock_id, years=2)
                if df_gw_prices.empty:
                    df_gw_prices = pd.DataFrame(
                        {"Close": [defaults["price"]]},
                        index=pd.DatetimeIndex([pd.Timestamp.today().normalize()]),
                    )

                default_gw_params = {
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

                df_gw_live = calc_greenwald_valuation(df_gw_prices, global_data, default_gw_params)

                if not df_gw_live.empty and not df_gw_live["EPV_PS"].dropna().empty:
                    latest_av = df_gw_live["AV_PS"].dropna().iloc[-1] if not df_gw_live["AV_PS"].dropna().empty else 0.0
                    latest_epv = df_gw_live["EPV_PS"].dropna().iloc[-1]
                    latest_buy = df_gw_live["Buy_Price"].dropna().iloc[-1] if not df_gw_live["Buy_Price"].dropna().empty else 0.0
                    latest_moat = (
                        df_gw_live["Franchise_Value"].dropna().iloc[-1]
                        if not df_gw_live["Franchise_Value"].dropna().empty
                        else np.nan
                    )
                    cur_price = defaults["price"]

                    st.markdown("#### Aktuelle Greenwald Kennzahlen")
                    gw_col1, gw_col2, gw_col3, gw_col4 = st.columns(4)
                    gw_col1.metric("Asset Value (AV) / Aktie", f"{latest_av:.2f} {c_unit}")
                    gw_col2.metric("Earnings Power Value (EPV)", f"{latest_epv:.2f} {c_unit}")
                    gw_col3.metric("Kaufpreis inkl. MoS", f"{latest_buy:.2f} {c_unit}")
                    if pd.notna(latest_moat):
                        gw_col4.metric(
                            "Franchise Value (Moat)",
                            f"{latest_moat * 100:.1f}%",
                            delta="Wettbewerbsvorteil (Moat)" if latest_moat > 0 else "Kein Moat",
                            delta_color="normal" if latest_moat > 0 else "inverse",
                        )
                    else:
                        gw_col4.metric("Franchise Value (Moat)", "N/A")

                    st.markdown("---")
                    st.markdown("#### Interpretation & Strategie")
                    if latest_epv > latest_av:
                        st.success(
                            f"**Starker Wettbewerbsvorteil (Burggraben):** Der EPV ({latest_epv:.2f} {c_unit}) liegt über dem "
                            f"Asset Value ({latest_av:.2f} {c_unit}). Das Unternehmen verdient mehr als seine reine Substanz vermuten lässt."
                        )
                    else:
                        st.warning(
                            f"**Kein signifikanter Burggraben:** Der EPV ({latest_epv:.2f} {c_unit}) liegt unter oder nahe am "
                            f"Asset Value ({latest_av:.2f} {c_unit}). Es findet keine nennenswerte Überrendite statt."
                        )

                    if cur_price <= latest_buy:
                        st.info(
                            f"**Kaufgelegenheit nach Margin of Safety:** Der Kurs ({cur_price:.2f} {c_unit}) handelt unter dem "
                            f"Zielkaufpreis von {latest_buy:.2f} {c_unit}."
                        )
                    else:
                        st.write(
                            f"Der aktuelle Kurs ({cur_price:.2f} {c_unit}) liegt über dem konservativen Einstiegspreis ({latest_buy:.2f} {c_unit})."
                        )
                else:
                    st.warning("Nicht genügend Bilanz-/GuV-Daten in PostgreSQL für die Greenwald-Analyse vorhanden.")
            except Exception as e:
                st.error(f"Fehler bei Greenwald Berechnung: {e}")
        else:
            st.info("Bitte wähle oben eine Aktie aus, um die Greenwald-Bewertung zu berechnen.")

    with sub_graham:
        st.markdown("### Benjamin Graham Formel")
        st.write("Die modifizierte Formel von Benjamin Graham: `V = (EPS * (8.5 + 2g) * 4.4) / Y`")

        col_g1, col_g2 = st.columns(2)
        with col_g1:
            graham_eps = st.number_input(f"Gewinn pro Aktie (TTM EPS, {c_unit})", value=defaults["eps"], step=0.5, key=f"graham_eps_{global_ticker}")
            graham_price = st.number_input(f"Aktueller Aktienkurs ({c_unit})", value=defaults["price"], step=1.0, key=f"graham_price_{global_ticker}")
        with col_g2:
            graham_g = st.number_input("Erwartetes Wachstum (%)", value=5.0, step=1.0, key=f"graham_g_{global_ticker}")
            graham_y = st.number_input(
                "Aktuelle Rendite AAA-Unternehmensanleihen (%)",
                value=4.5,
                step=0.1,
                help="Aktueller Zins (Y) im Nenner.",
                key=f"graham_y_{global_ticker}",
            )

        if st.button("Graham Wert Berechnen", key=f"btn_graham_{global_ticker}"):
            if graham_y <= 0:
                st.error("Die Anleiherendite muss größer als 0 sein.")
            else:
                graham_value = (graham_eps * (8.5 + 2 * graham_g) * 4.4) / graham_y
                mos_graham = (
                    ((graham_value - graham_price) / graham_value) * 100 if graham_value > 0 else -100.0
                )

                st.markdown("#### Ergebnis Graham Formel")
                rg1, rg2, rg3 = st.columns(3)
                rg1.metric("Graham Intrinsic Value", f"{graham_value:.2f} {c_unit}")
                rg2.metric("Aktueller Kurs", f"{graham_price:.2f} {c_unit}")
                rg3.metric(
                    "Margin of Safety",
                    f"{mos_graham:.1f}%",
                    delta="Unterbewertet" if mos_graham > 0 else "Überbewertet",
                    delta_color="normal" if mos_graham > 0 else "inverse",
                )

    with sub_ddm:
        st.markdown("### Dividend Discount Model (Gordon Growth)")
        st.write("Bewertet eine Aktie basierend auf dem Barwert ihrer zukünftigen, stetig wachsenden Dividenden. Nur für Dividendenaktien geeignet.")

        col_ddm1, col_ddm2 = st.columns(2)
        with col_ddm1:
            ddm_div = st.number_input(f"Aktuelle Dividende pro Aktie ({c_unit})", value=defaults["div_rate"], step=0.1, key=f"ddm_div_{global_ticker}")
            ddm_price = st.number_input(f"Aktueller Aktienkurs ({c_unit})", value=defaults["price"], step=1.0, key=f"ddm_price_{global_ticker}")
        with col_ddm2:
            ddm_g = st.number_input("Erwartetes Dividenden-Wachstum (%)", value=3.0, step=0.5, key=f"ddm_g_{global_ticker}") / 100
            ddm_r = st.number_input("Geforderte Rendite (Cost of Equity %)", value=8.0, step=0.5, key=f"ddm_r_{global_ticker}") / 100

        if st.button("DDM Berechnen", key=f"btn_ddm_{global_ticker}"):
            if ddm_r <= ddm_g:
                st.error("Die geforderte Rendite muss größer als das erwartete Wachstum sein, sonst ist das Modell mathematisch ungültig.")
            elif ddm_div <= 0:
                st.warning("Dieses Modell funktioniert nur für Unternehmen, die eine Dividende zahlen.")
            else:
                next_year_div = ddm_div * (1 + ddm_g)
                ddm_value = next_year_div / (ddm_r - ddm_g)
                mos_ddm = ((ddm_value - ddm_price) / ddm_value) * 100 if ddm_value > 0 else -100.0

                st.markdown("#### Ergebnis DDM")
                rd1, rd2, rd3 = st.columns(3)
                rd1.metric("Fairer Wert (DDM)", f"{ddm_value:.2f} {c_unit}")
                rd2.metric("Aktueller Kurs", f"{ddm_price:.2f} {c_unit}")
                rd3.metric(
                    "Margin of Safety",
                    f"{mos_ddm:.1f}%",
                    delta="Unterbewertet" if mos_ddm > 0 else "Überbewertet",
                    delta_color="normal" if mos_ddm > 0 else "inverse",
                )
