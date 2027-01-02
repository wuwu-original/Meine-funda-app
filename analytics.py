"""Finanzmathematische Indikatoren & Statement-Analysen (100 % PostgreSQL-Daten)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def get_col_series(df: pd.DataFrame, keys: list[str]) -> pd.Series:
    result: pd.Series | None = None
    for k in keys:
        if k in df.columns:
            s = pd.to_numeric(df[k], errors="coerce")
            result = s if result is None else result.combine_first(s)
    if result is None:
        return pd.Series(np.nan, index=df.index, dtype="float64")
    return result


def prepare_quarterly_frames(data: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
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


def get_aligned_shares(
    guv_q: pd.DataFrame,
    bilanz_q: pd.DataFrame,
    info: dict,
    target_index: pd.DatetimeIndex,
) -> pd.Series:
    s_guv = (
        get_col_series(guv_q, ["Basic Average Shares", "Diluted Average Shares"])
        if not guv_q.empty
        else pd.Series(dtype="float64")
    )
    s_bs = (
        get_col_series(bilanz_q, ["Ordinary Shares Number", "Share Issued"])
        if not bilanz_q.empty
        else pd.Series(dtype="float64")
    )
    combined = s_guv.reindex(target_index).combine_first(s_bs.reindex(target_index)).ffill().bfill()
    if combined.isna().all():
        combined = pd.Series(info.get("sharesOutstanding", np.nan), index=target_index, dtype="float64")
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
    merged = fund_copy.reindex(chart_idx.union(fund_copy.index)).sort_index().ffill().reindex(chart_idx)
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
    info = data.get("info") or {}
    db_rp2 = info.get("rp2Score")
    if db_rp2 is not None and pd.notna(db_rp2):
        return float(db_rp2)
    try:
        guv_q, bilanz_q, _ = prepare_quarterly_frames(data)
        if guv_q.empty or bilanz_q.empty:
            return np.nan
        price = info.get("currentPrice", np.nan)
        if pd.isna(price) or price <= 0:
            return np.nan
        common_idx = guv_q.index.union(bilanz_q.index).sort_values()
        net_income_q = get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"]).dropna()
        ebit_q = get_col_series(guv_q, ["EBIT", "Operating Income"]).dropna()
        shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx).dropna().iloc[-1]
        ni_ttm = net_income_q.iloc[-4:].sum() if len(net_income_q) >= 4 else net_income_q.sum() * (4 / max(len(net_income_q), 1))
        ebit_ttm = ebit_q.iloc[-4:].sum() if len(ebit_q) >= 4 else ebit_q.sum() * (4 / max(len(ebit_q), 1))
        eps_ttm = ni_ttm / shares
        equity = get_col_series(bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]).dropna().iloc[-1]
        bvps = equity / shares
        total_assets = get_col_series(bilanz_q, ["Total Assets"]).dropna().iloc[-1]
        cl_s = get_col_series(bilanz_q, ["Current Liabilities"]).dropna()
        cl = cl_s.iloc[-1] if not cl_s.empty else 0.0
        ic = total_assets - cl
        roic = ebit_ttm / ic if ic > 0 else 0.0
        inner_sqrt = 22.5 * eps_ttm * bvps
        sqrt_val = np.sqrt(max(inner_sqrt, 0.0)) if inner_sqrt >= 0 else 0.0
        return float((sqrt_val * (roic / price) * 100.0) - 20.0)
    except Exception:
        return np.nan


def calc_rp2_indicator(df_chart: pd.DataFrame, data: dict) -> pd.Series:
    guv_q, bilanz_q, _ = prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.Series(np.nan, index=df_chart.index)
    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)
    ni_ttm = get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    ebit_ttm = get_col_series(guv_q, ["EBIT", "Operating Income"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    equity = get_col_series(bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]).reindex(common_idx).ffill()
    ta = get_col_series(bilanz_q, ["Total Assets"]).reindex(common_idx).ffill()
    cl = get_col_series(bilanz_q, ["Current Liabilities"]).reindex(common_idx).ffill().fillna(0.0)
    fund["EPS_TTM"] = ni_ttm / shares
    fund["BVPS"] = equity / shares
    ic = ta - cl
    fund["ROIC"] = np.where(ic > 0, ebit_ttm / ic, np.nan)
    fm = _align_to_chart(fund, df_chart)
    inner = 22.5 * fm["EPS_TTM"] * fm["BVPS"]
    sqrt_v = np.where(inner >= 0, np.sqrt(np.maximum(inner, 0.0)), np.nan)
    return pd.Series((sqrt_v * (fm["ROIC"] / df_chart["Close"]) * 100.0) - 20.0, index=df_chart.index)


def calc_rp2_cf_indicator(df_chart: pd.DataFrame, data: dict) -> pd.Series:
    guv_q, bilanz_q, cf_q = prepare_quarterly_frames(data)
    if cf_q.empty or bilanz_q.empty or guv_q.empty:
        return pd.Series(np.nan, index=df_chart.index)
    info = data["info"]
    common_idx = cf_q.index.union(bilanz_q.index).union(guv_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)
    ocf_ttm = get_col_series(cf_q, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    ebit_ttm = get_col_series(guv_q, ["EBIT", "Operating Income"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    equity = get_col_series(bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]).reindex(common_idx).ffill()
    ta = get_col_series(bilanz_q, ["Total Assets"]).reindex(common_idx).ffill()
    cl = get_col_series(bilanz_q, ["Current Liabilities"]).reindex(common_idx).ffill().fillna(0.0)
    fund["CFPS_TTM"] = ocf_ttm / shares
    fund["BVPS"] = equity / shares
    ic = ta - cl
    fund["ROIC"] = np.where(ic > 0, ebit_ttm / ic, np.nan)
    fm = _align_to_chart(fund, df_chart)
    inner = 22.5 * fm["CFPS_TTM"] * fm["BVPS"]
    sqrt_v = np.where(inner >= 0, np.sqrt(np.maximum(inner, 0.0)), np.nan)
    return pd.Series((sqrt_v * (fm["ROIC"] / df_chart["Close"]) * 100.0) - 20.0, index=df_chart.index)


def calc_rp2_peg_indicator(df_chart: pd.DataFrame, data: dict) -> pd.Series:
    guv_q, bilanz_q, _ = prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.Series(np.nan, index=df_chart.index)
    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)
    ni_ttm = get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    ebit_ttm = get_col_series(guv_q, ["EBIT", "Operating Income"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    eps_ttm = ni_ttm / shares
    eps_prev = eps_ttm.shift(4)
    eps_g = (((eps_ttm - eps_prev) / eps_prev.abs()) * 100.0).replace([np.inf, -np.inf], np.nan)
    equity = get_col_series(bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]).reindex(common_idx).ffill()
    ta = get_col_series(bilanz_q, ["Total Assets"]).reindex(common_idx).ffill()
    cl = get_col_series(bilanz_q, ["Current Liabilities"]).reindex(common_idx).ffill().fillna(0.0)
    ic = ta - cl
    fund["EPS_Adj"] = eps_ttm * eps_g
    fund["BVPS"] = equity / shares
    fund["ROIC"] = np.where(ic > 0, (ebit_ttm / ic) * 100.0, np.nan)
    fm = _align_to_chart(fund, df_chart)
    inner = 2.0 * fm["EPS_Adj"] * fm["BVPS"]
    sqrt_v = np.where(inner >= 0, np.sqrt(np.maximum(inner, 0.0)), np.nan)
    return pd.Series(((sqrt_v / df_chart["Close"]) * (fm["ROIC"] / 15.0) - 1.0) * 10.0 - 10.0, index=df_chart.index)


def _multiple_bands(s: pd.Series, col_name: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            col_name: s,
            "Average": s.rolling(window=300, min_periods=1).mean(),
            "Buy": s.expanding(min_periods=10).quantile(0.1),
            "Sell": s.expanding(min_periods=10).quantile(0.9),
        }
    )


def calc_rp2_pe_indicator(df_chart: pd.DataFrame, data: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = prepare_quarterly_frames(data)
    if guv_q.empty:
        return pd.DataFrame()
    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values() if not bilanz_q.empty else guv_q.index
    ni_ttm = get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    fm = _align_to_chart(pd.DataFrame({"EPS": ni_ttm / shares}), df_chart)
    s = pd.Series(np.where(fm["EPS"] > 0, df_chart["Close"] / fm["EPS"], np.nan), index=df_chart.index)
    return _multiple_bands(s, "PE")


def calc_rp2_ev_ebitda_indicator(df_chart: pd.DataFrame, data: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.DataFrame()
    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values()
    ebitda_ttm = get_col_series(guv_q, ["EBITDA", "Normalized EBITDA", "EBIT", "Operating Income"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    debt = get_col_series(bilanz_q, ["Total Debt"]).reindex(common_idx).ffill().fillna(0.0)
    cash = get_col_series(bilanz_q, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]).reindex(common_idx).ffill().fillna(0.0)
    fm = _align_to_chart(pd.DataFrame({"EBITDA": ebitda_ttm, "Shares": shares, "Debt": debt, "Cash": cash}), df_chart)
    ev = (df_chart["Close"] * fm["Shares"]) + fm["Debt"] - fm["Cash"]
    s = pd.Series(np.where(fm["EBITDA"] > 0, ev / fm["EBITDA"], np.nan), index=df_chart.index)
    return _multiple_bands(s, "EV_EBITDA")


def calc_rp2_ev_sales_indicator(df_chart: pd.DataFrame, data: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.DataFrame()
    info = data["info"]
    common_idx = guv_q.index.union(bilanz_q.index).sort_values()
    rev_ttm = get_col_series(guv_q, ["Total Revenue", "Operating Revenue"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    debt = get_col_series(bilanz_q, ["Total Debt"]).reindex(common_idx).ffill().fillna(0.0)
    cash = get_col_series(bilanz_q, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]).reindex(common_idx).ffill().fillna(0.0)
    fm = _align_to_chart(pd.DataFrame({"Revenue": rev_ttm, "Shares": shares, "Debt": debt, "Cash": cash}), df_chart)
    ev = (df_chart["Close"] * fm["Shares"]) + fm["Debt"] - fm["Cash"]
    s = pd.Series(np.where(fm["Revenue"] > 0, ev / fm["Revenue"], np.nan), index=df_chart.index)
    return _multiple_bands(s, "EV_Sales")


def calc_rp2_p_fcf_indicator(df_chart: pd.DataFrame, data: dict) -> pd.DataFrame:
    guv_q, bilanz_q, cf_q = prepare_quarterly_frames(data)
    if cf_q.empty:
        return pd.DataFrame()
    info = data["info"]
    common_idx = cf_q.index.union(guv_q.index).union(bilanz_q.index).sort_values()
    fcf_q = get_col_series(cf_q, ["Free Cash Flow"])
    if fcf_q.isna().all():
        ocf = get_col_series(cf_q, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        capex = get_col_series(cf_q, ["Capital Expenditure"]).abs()
        fcf_q = ocf - capex
    fcf_ttm = fcf_q.rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    fm = _align_to_chart(pd.DataFrame({"FCF": fcf_ttm, "Shares": shares}), df_chart)
    fcf_ps = fm["FCF"] / fm["Shares"]
    s = pd.Series(np.where(fcf_ps > 0, df_chart["Close"] / fcf_ps, np.nan), index=df_chart.index)
    return _multiple_bands(s, "P_FCF")


def calc_rp2_intrinsic(df_chart: pd.DataFrame, data: dict, params: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.DataFrame()
    info = data["info"]
    common_idx = bilanz_q.index.union(guv_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)

    ni_ttm = get_col_series(guv_q, ["Net Income", "Net Income Common Stockholders"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    shares_q = get_aligned_shares(guv_q, bilanz_q, info, common_idx)
    equity = get_col_series(bilanz_q, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"]).reindex(common_idx).ffill()
    bvps = equity / shares_q
    tbvps = get_col_series(bilanz_q, ["Tangible Book Value", "Net Tangible Assets"]).reindex(common_idx).ffill() / shares_q
    final_bvps = tbvps.where(tbvps.notna(), bvps)

    ebit_ttm = get_col_series(guv_q, ["EBIT", "Operating Income"]).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    ta = get_col_series(bilanz_q, ["Total Assets"]).reindex(common_idx).ffill()
    cl = get_col_series(bilanz_q, ["Current Liabilities"]).reindex(common_idx).ffill().fillna(0.0)
    ic = ta - cl

    cash_sti = get_col_series(bilanz_q, ["Cash Cash Equivalents And Short Term Investments", "Cash And Cash Equivalents"]).reindex(common_idx).ffill().fillna(0.0)
    recv_net = get_col_series(bilanz_q, ["Net Receivables", "Accounts Receivable"]).reindex(common_idx).ffill().fillna(0.0)
    inv_val = get_col_series(bilanz_q, ["Inventory"]).reindex(common_idx).ffill().fillna(0.0)
    ppe_net = get_col_series(bilanz_q, ["Net PPE", "Properties"]).reindex(common_idx).ffill().fillna(0.0)
    st_debt = get_col_series(bilanz_q, ["Current Debt", "Current Debt And Capital Lease Obligation"]).reindex(common_idx).ffill().fillna(0.0)
    tot_debt = get_col_series(bilanz_q, ["Total Debt"]).reindex(common_idx).ffill().fillna(0.0)

    fund["EPS"] = ni_ttm / shares_q
    fund["Final_BVPS"] = final_bvps
    fund["ROIC"] = np.where(ic > 0, ebit_ttm / ic, np.nan)
    fund["Shares"] = shares_q
    fund["Sum"] = (params["w_cash"] * cash_sti) + (params["w_recv"] * recv_net) + (params["w_inv"] * inv_val) + (params["w_ppe"] * ppe_net) - st_debt
    fund["Sum_H"] = (params["w_cash"] * cash_sti) + (params["w_recvh"] * recv_net) + (params["w_invh"] * inv_val) + (params["w_ppeh"] * ppe_net) - st_debt
    fund["Sum_Tot"] = (params["w_cash"] * cash_sti) + (params["w_recv"] * recv_net) + (params["w_inv"] * inv_val) + (params["w_ppe"] * ppe_net) - tot_debt

    fm = _align_to_chart(fund, df_chart)
    valid_eps = fm["EPS"].where(fm["EPS"] > 0, np.nan)
    valid_bvps = fm["Final_BVPS"].where(fm["Final_BVPS"] > 0, np.nan)
    valid_roic = fm["ROIC"].where(fm["ROIC"] > 0, np.nan)
    cur_pe = df_chart["Close"] / valid_eps
    inner = params["targetMultiplier"] * valid_eps * valid_bvps * valid_roic
    cur_iv = np.where(inner >= 0, np.sqrt(np.maximum(inner, 0.0)), np.nan)
    iv = cur_iv * (1.0 + params["expectedGrowth"]) * (params["normalizedPE"] / cur_pe)

    sh = fm["Shares"]
    if params["normalizePS"]:
        val_ps = np.where(sh > 0, fm["Sum"] / sh, fm["Sum"])
        val_psh = np.where(sh > 0, fm["Sum_H"] / sh, fm["Sum_H"])
        val_pstot = np.where(sh > 0, fm["Sum_Tot"] / sh, fm["Sum_Tot"])
    else:
        val_ps, val_psh, val_pstot = fm["Sum"], fm["Sum_H"], fm["Sum_Tot"]

    return pd.DataFrame(
        {"IntrinsicValue": iv, "CurrentIntrinsic": cur_iv, "Val_PS": val_ps, "Val_PSH": val_psh, "Val_PSTOT": val_pstot},
        index=df_chart.index,
    )


def calc_greenwald_valuation(df_chart: pd.DataFrame, data: dict, params: dict) -> pd.DataFrame:
    guv_q, bilanz_q, _ = prepare_quarterly_frames(data)
    if guv_q.empty or bilanz_q.empty:
        return pd.DataFrame()
    info = data["info"]
    common_idx = bilanz_q.index.union(guv_q.index).sort_values()
    fund = pd.DataFrame(index=common_idx)

    cash = get_col_series(bilanz_q, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"]).reindex(common_idx).ffill().fillna(0.0)
    recv = get_col_series(bilanz_q, ["Net Receivables", "Accounts Receivable"]).reindex(common_idx).ffill().fillna(0.0)
    inv = get_col_series(bilanz_q, ["Inventory"]).reindex(common_idx).ffill().fillna(0.0)
    ppe = get_col_series(bilanz_q, ["Net PPE", "Properties"]).reindex(common_idx).ffill().fillna(0.0)
    tot_liab = get_col_series(bilanz_q, ["Total Liabilities Net Minority Interest", "Total Liabilities"]).reindex(common_idx).ffill().fillna(0.0)
    shares = get_aligned_shares(guv_q, bilanz_q, info, common_idx)

    rnd_ttm = get_col_series(guv_q, ["Research And Development"]).fillna(0.0).rolling(4, min_periods=1).sum().abs().reindex(common_idx).ffill()
    sga_ttm = get_col_series(guv_q, ["Selling General And Administration", "Operating Expense"]).fillna(0.0).rolling(4, min_periods=1).sum().abs().reindex(common_idx).ffill()
    ebit_ttm = get_col_series(guv_q, ["EBIT", "Operating Income"]).fillna(0.0).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()
    tax_ttm = get_col_series(guv_q, ["Tax Provision"]).fillna(0.0).rolling(4, min_periods=1).sum().abs().reindex(common_idx).ffill()
    pretax_ttm = get_col_series(guv_q, ["Pretax Income"]).fillna(0.0).rolling(4, min_periods=1).sum().reindex(common_idx).ffill()

    add_rnd = (rnd_ttm * params.get("rnd_years", 2.0)) if params.get("use_intangibles", True) else pd.Series(0.0, index=common_idx)
    add_sga = (sga_ttm * params.get("sga_years", 1.0)) if params.get("use_intangibles", True) else pd.Series(0.0, index=common_idx)

    repro_assets = (
        cash * params.get("cash_factor", 1.0)
        + recv * params.get("recv_factor", 0.98)
        + inv * params.get("inv_factor", 1.0)
        + ppe * params.get("ppe_factor", 1.2)
        + add_rnd
        + add_sga
    )
    av_total = repro_assets - tot_liab
    eff_tax = np.clip(np.where(pretax_ttm != 0, tax_ttm / pretax_ttm, 0.25), 0.0, 0.40)
    epv_total = (ebit_ttm * (1.0 - eff_tax)) / params.get("wacc", 0.10)

    fund["AV_PS"] = np.where(shares > 0, av_total / shares, np.nan)
    fund["EPV_PS"] = np.where(shares > 0, epv_total / shares, np.nan)

    fm = _align_to_chart(fund, df_chart)
    buy_price = fm["EPV_PS"] * (1.0 - params.get("margin_safety", 0.33))
    franchise = np.where(fm["AV_PS"] > 0, (fm["EPV_PS"] / fm["AV_PS"]) - 1.0, np.nan)
    return pd.DataFrame(
        {"AV_PS": fm["AV_PS"], "EPV_PS": fm["EPV_PS"], "Buy_Price": buy_price, "Franchise_Value": franchise},
        index=df_chart.index,
    )


def calculate_historical_stats(guv: pd.DataFrame, bilanz: pd.DataFrame) -> pd.DataFrame:
    if guv is None or bilanz is None or guv.empty or bilanz.empty:
        return pd.DataFrame()
    common_cols = guv.columns.intersection(bilanz.columns)
    if len(common_cols) == 0:
        return pd.DataFrame()
    g, b = guv[common_cols], bilanz[common_cols]

    def get_row(df, keys):
        for k in keys:
            if k in df.index:
                return pd.to_numeric(df.loc[k], errors="coerce")
        return pd.Series(np.nan, index=df.columns)

    rev = get_row(g, ["Total Revenue", "Operating Revenue"])
    gp = get_row(g, ["Gross Profit"])
    op = get_row(g, ["Operating Income", "EBIT"])
    ni = get_row(g, ["Net Income", "Net Income Common Stockholders"])
    eq = get_row(b, ["Stockholders Equity", "Total Equity Gross Minority Interest", "Common Stock Equity"])
    ta = get_row(b, ["Total Assets"])
    ca = get_row(b, ["Current Assets"])
    cl = get_row(b, ["Current Liabilities"])
    debt = get_row(b, ["Total Debt", "Long Term Debt"])

    stats = pd.DataFrame(
        {
            "Brutto-Marge (%)": (gp / rev) * 100,
            "Operative Marge (%)": (op / rev) * 100,
            "Netto-Marge (%)": (ni / rev) * 100,
            "ROE (%)": (ni / eq) * 100,
            "ROA (%)": (ni / ta) * 100,
            "Debt to Equity": debt / eq,
            "Current Ratio": ca / cl,
        }
    ).T
    stats.replace([np.inf, -np.inf], np.nan, inplace=True)
    stats.columns = [str(col).split(" ")[0] for col in stats.columns]
    return stats.astype(float).round(2)
