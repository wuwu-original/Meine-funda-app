"""PostgreSQL-Datenlayer für Meine-funda-app (100 % StockData DWH).

Verbindungsauflösung (Cloud-ready + lokal):
1. Streamlit Secrets: `st.secrets["DATABASE_URL"]` oder `[postgres]`-Block
2. Umgebungsvariable `DATABASE_URL` (inkl. lokaler `.env` oder `../StockData/.env`)
3. Einzelne `PG_HOST`, `PG_PORT`, `PG_DATABASE`, `PG_USER`, `PG_PASSWORD`, `PG_SSLMODE`

Vorbereitet für zukünftige Module (FRED-Makrodaten, Analyst Estimates, Earnings History).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus

import numpy as np
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

APP_DIR = Path(__file__).resolve().parent
if (APP_DIR / ".env").exists():
    load_dotenv(APP_DIR / ".env")
elif (APP_DIR.parent / "StockData" / ".env").exists():
    load_dotenv(APP_DIR.parent / "StockData" / ".env")

# ============================================================================
# SPALTEN-MAPPINGS (PostgreSQL lowercase -> App Title-Case Konvention)
# ============================================================================
INCOME_COL_MAP: dict[str, str] = {
    "totalrevenue": "Total Revenue",
    "operatingrevenue": "Operating Revenue",
    "costofrevenue": "Cost Of Revenue",
    "grossprofit": "Gross Profit",
    "operatingexpense": "Operating Expense",
    "researchanddevelopment": "Research And Development",
    "sellinggeneralandadministration": "Selling General And Administration",
    "operatingincome": "Operating Income",
    "totaloperatingincomeasreported": "Total Operating Income As Reported",
    "ebit": "EBIT",
    "ebitda": "EBITDA",
    "normalizedebitda": "Normalized EBITDA",
    "pretaxincome": "Pretax Income",
    "taxprovision": "Tax Provision",
    "taxrateforcalcs": "Tax Rate For Calcs",
    "netincome": "Net Income",
    "netincomecommonstockholders": "Net Income Common Stockholders",
    "netincomecontinuousoperations": "Net Income Continuous Operations",
    "normalizedincome": "Normalized Income",
    "basiceps": "Basic EPS",
    "dilutedeps": "Diluted EPS",
    "basicaverageshares": "Basic Average Shares",
    "dilutedaverageshares": "Diluted Average Shares",
    "reconcileddepreciation": "Reconciled Depreciation",
    "totalexpenses": "Total Expenses",
    "otherincomeexpense": "Other Income Expense",
}

BALANCE_COL_MAP: dict[str, str] = {
    "totalassets": "Total Assets",
    "currentassets": "Current Assets",
    "totalnoncurrentassets": "Total Non Current Assets",
    "cashandcashequivalents": "Cash And Cash Equivalents",
    "cashcashequivalentsandshortterminvestments": "Cash Cash Equivalents And Short Term Investments",
    "othershortterminvestments": "Other Short Term Investments",
    "accountsreceivable": "Accounts Receivable",
    "receivables": "Net Receivables",
    "inventory": "Inventory",
    "othercurrentassets": "Other Current Assets",
    "netppe": "Net PPE",
    "grossppe": "Gross PPE",
    "properties": "Properties",
    "investmentsandadvances": "Investments And Advances",
    "totalliabilitiesnetminorityinterest": "Total Liabilities Net Minority Interest",
    "currentliabilities": "Current Liabilities",
    "totalnoncurrentliabilitiesnetminorityinterest": "Total Non Current Liabilities Net Minority Interest",
    "accountspayable": "Accounts Payable",
    "payablesandaccruedexpenses": "Payables And Accrued Expenses",
    "currentdebt": "Current Debt",
    "currentdebtandcapitalleaseobligation": "Current Debt And Capital Lease Obligation",
    "longtermdebt": "Long Term Debt",
    "longtermdebtandcapitalleaseobligation": "Long Term Debt And Capital Lease Obligation",
    "totaldebt": "Total Debt",
    "netdebt": "Net Debt",
    "stockholdersequity": "Stockholders Equity",
    "commonstockequity": "Common Stock Equity",
    "totalequitygrossminorityinterest": "Total Equity Gross Minority Interest",
    "retainedearnings": "Retained Earnings",
    "tangiblebookvalue": "Tangible Book Value",
    "nettangibleassets": "Net Tangible Assets",
    "investedcapital": "Invested Capital",
    "workingcapital": "Working Capital",
    "ordinarysharesnumber": "Ordinary Shares Number",
    "shareissued": "Share Issued",
}

CASHFLOW_COL_MAP: dict[str, str] = {
    "operatingcashflow": "Operating Cash Flow",
    "cashflowfromcontinuingoperatingactivities": "Cash Flow From Continuing Operating Activities",
    "investingcashflow": "Investing Cash Flow",
    "cashflowfromcontinuinginvestingactivities": "Cash Flow From Continuing Investing Activities",
    "financingcashflow": "Financing Cash Flow",
    "cashflowfromcontinuingfinancingactivities": "Cash Flow From Continuing Financing Activities",
    "capitalexpenditure": "Capital Expenditure",
    "freecashflow": "Free Cash Flow",
    "cashdividendspaid": "Cash Dividends Paid",
    "commonstockdividendpaid": "Common Stock Dividend Paid",
    "repurchaseofcapitalstock": "Repurchase Of Capital Stock",
    "issuanceofdebt": "Issuance Of Debt",
    "repaymentofdebt": "Repayment Of Debt",
    "depreciationandamortization": "Depreciation And Amortization",
    "stockbasedcompensation": "Stock Based Compensation",
    "changeinworkingcapital": "Change In Working Capital",
    "beginningcashposition": "Beginning Cash Position",
    "endcashposition": "End Cash Position",
    "changesincash": "Changes In Cash",
}

_QUARTER_END_MM_DD = {"1": "03-31", "2": "06-30", "3": "09-30", "4": "12-31"}


# ============================================================================
# DATENBANK-VERBINDUNG (.env lokal + st.secrets für Cloud)
# ============================================================================
def _normalize_pg_url(url: str) -> str:
    url = url.strip()
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://") :]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def _build_url_from_parts(
    host: str,
    port: int | str,
    database: str,
    user: str,
    password: str,
    sslmode: str | None = None,
) -> str:
    user_enc = quote_plus(str(user))
    pwd_enc = quote_plus(str(password))
    base = f"postgresql+psycopg2://{user_enc}:{pwd_enc}@{host}:{port}/{database}"
    if sslmode:
        base += f"?sslmode={quote_plus(sslmode)}"
    return base


def _resolve_database_url() -> str:
    try:
        if "DATABASE_URL" in st.secrets and st.secrets["DATABASE_URL"]:
            return _normalize_pg_url(str(st.secrets["DATABASE_URL"]))
        if "postgres" in st.secrets:
            pg = st.secrets["postgres"]
            if "url" in pg and pg["url"]:
                return _normalize_pg_url(str(pg["url"]))
            return _build_url_from_parts(
                host=pg.get("host", "localhost"),
                port=pg.get("port", 5432),
                database=pg.get("database", "postgres"),
                user=pg.get("user", "postgres"),
                password=pg["password"],
                sslmode=pg.get("sslmode"),
            )
    except Exception:
        pass

    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        return _normalize_pg_url(env_url)

    password = os.getenv("PG_PASSWORD", "")
    if not password or password == "CHANGE_ME":
        raise RuntimeError(
            "Keine PostgreSQL-Verbindung konfiguriert. Bitte `DATABASE_URL` oder `PG_*` "
            "in `.env` (lokal) bzw. `st.secrets` (Cloud) setzen."
        )

    return _build_url_from_parts(
        host=os.getenv("PG_HOST", "localhost"),
        port=os.getenv("PG_PORT", "5432"),
        database=os.getenv("PG_DATABASE", "postgres"),
        user=os.getenv("PG_USER", "postgres"),
        password=password,
        sslmode=os.getenv("PG_SSLMODE") or None,
    )


@st.cache_resource
def get_engine() -> Engine:
    url = _resolve_database_url()
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=1800,
    )


@st.cache_data(ttl=600, show_spinner=False)
def check_db_connection() -> tuple[bool, str, dict[str, Any]]:
    """Prüft die DB-Verbindung und liefert kompakte Health-Metadaten."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT
                        current_database(),
                        (SELECT MAX("ArchiveDate") FROM dwh.factfundamental),
                        (SELECT MAX("Date") FROM dwh.factprices)
                    """
                )
            ).fetchone()
        db_name = row[0] if row else "postgres"
        arch = str(row[1])[:10] if row and row[1] is not None else "unbekannt"
        price_dt = str(row[2])[:10] if row and row[2] is not None else "unbekannt"
        meta = {"database": db_name, "archive_date": arch, "price_date": price_dt}
        return True, f"PostgreSQL (`{db_name}`) · Fundamentaldaten: **{arch}** · Kurse: **{price_dt}**", meta
    except Exception as exc:
        return False, f"PostgreSQL-Verbindung fehlgeschlagen: {exc}", {}


# ============================================================================
# HILFSFUNKTIONEN
# ============================================================================
def _quarter_to_timestamp(q_str: str) -> pd.Timestamp | None:
    if not q_str:
        return None
    s = str(q_str).strip().upper()
    if s == "TTM" or len(s) != 6 or s[4] != "Q":
        return None
    year_part, q_num = s[:4], s[5]
    mm_dd = _QUARTER_END_MM_DD.get(q_num)
    if not mm_dd or not year_part.isdigit():
        return None
    try:
        return pd.Timestamp(f"{year_part}-{mm_dd}")
    except Exception:
        return None


def _pivot_statement_frame(
    df_raw: pd.DataFrame,
    period_col: str,
    col_map: dict[str, str],
) -> pd.DataFrame:
    if df_raw is None or df_raw.empty:
        return pd.DataFrame()
    avail_cols = [c for c in col_map if c in df_raw.columns]
    if not avail_cols:
        return pd.DataFrame()
    sub = df_raw[[period_col] + avail_cols].copy()
    sub = sub.dropna(subset=[period_col]).drop_duplicates(subset=[period_col], keep="last")
    sub = sub.sort_values(by=period_col, ascending=False).set_index(period_col)
    sub = sub.rename(columns={c: col_map[c] for c in avail_cols})
    for c in sub.columns:
        sub[c] = pd.to_numeric(sub[c], errors="coerce")
    return sub.T.dropna(how="all")


def _safe_float(val: Any) -> float:
    try:
        if val is None or pd.isna(val):
            return float("nan")
        return float(val)
    except Exception:
        return float("nan")


# ============================================================================
# SCREENER & TICKER-KATALOG (MIT 5-SÄULEN-SCORING & NEUEN KENNZAHLEN)
# ============================================================================
@st.cache_data(ttl=1800, show_spinner=False)
def load_screener_data() -> pd.DataFrame:
    """Lädt das komplette globale Universum inkl. 5-Säulen-Scoring & neuen KPIs."""
    engine = get_engine()
    query = text(
        """
        SELECT DISTINCT ON (ticker)
            stock_id,
            ticker,
            exchange_symbol,
            exchange,
            name,
            country,
            sector,
            industry,
            currency,
            market_cap,
            price,
            kgv,
            kbv,
            p_s_ratio,
            ev_ebitda,
            p_fcf,
            fcf_yield_pct,
            earnings_yield_pct,
            peg_ratio,
            operating_margin_pct,
            gross_margin_pct,
            net_margin_pct,
            fcf_margin_pct,
            roe_pct,
            roa_pct,
            roic_pct,
            revenue_growth_yoy_pct,
            eps_growth_yoy_pct,
            fcf_growth_yoy_pct,
            rule_of_40,
            current_ratio,
            debt_to_equity,
            net_debt_to_ebitda,
            dividend_yield_pct,
            graham_upside_pct,
            rp2_score,
            rp2_delta,
            rp2_new_signal,
            ytd_perf_pct,
            yearly_perf_pct,
            monthly_perf_pct,
            pos_52w_pct,
            dist_ath_pct,
            year_beta,
            insider_buying,
            forward_pe,
            short_pct_float,
            short_ratio,
            recommendation_key,
            recommendation_mean,
            analyst_opinions,
            target_mean_price,
            target_upside_pct,
            overall_risk,
            earnings_quarters_cnt,
            earnings_beat_rate_pct,
            last_eps_surprise_pct,
            eps_rev_net_30d,
            fwd_eps_growth_pct,
            has_analyst_data,
            score_value,
            score_quality,
            score_growth,
            score_health,
            score_momentum,
            master_score,
            score_tier,
            score_pillars_count,
            archive_date,
            has_statements,
            has_prices
        FROM dwh.v_app_screener
        ORDER BY ticker, market_cap DESC NULLS LAST, stock_id ASC
        """
    )
    with engine.connect() as conn:
        df = pd.read_sql_query(query, conn)

    if df.empty:
        return df

    out = pd.DataFrame(
        {
            "Ticker": df["ticker"],
            "Name": df["name"],
            "Tier": df["score_tier"].fillna("N/A"),
            "Score": pd.to_numeric(df["master_score"], errors="coerce"),
            "Land": df["country"],
            "Sektor": df["sector"],
            "Industrie": df["industry"],
            "Währung": df["currency"],
            "Kurs": pd.to_numeric(df["price"], errors="coerce"),
            "M.Cap (Mrd)": pd.to_numeric(df["market_cap"], errors="coerce") / 1e9,
            "RP2 (%)": pd.to_numeric(df["rp2_score"], errors="coerce"),
            "RP2 Δ": pd.to_numeric(df["rp2_delta"], errors="coerce"),
            "Neu RP2": df["rp2_new_signal"].fillna(False).astype(bool),
            "KGV": pd.to_numeric(df["kgv"], errors="coerce"),
            "KBV": pd.to_numeric(df["kbv"], errors="coerce"),
            "EV/EBITDA": pd.to_numeric(df["ev_ebitda"], errors="coerce"),
            "PEG": pd.to_numeric(df["peg_ratio"], errors="coerce"),
            "FCF Yield (%)": pd.to_numeric(df["fcf_yield_pct"], errors="coerce"),
            "ROIC (%)": pd.to_numeric(df["roic_pct"], errors="coerce"),
            "ROE (%)": pd.to_numeric(df["roe_pct"], errors="coerce"),
            "Op. Marge (%)": pd.to_numeric(df["operating_margin_pct"], errors="coerce"),
            "FCF Marge (%)": pd.to_numeric(df["fcf_margin_pct"], errors="coerce"),
            "Umsatz YoY (%)": pd.to_numeric(df["revenue_growth_yoy_pct"], errors="coerce"),
            "EPS YoY (%)": pd.to_numeric(df["eps_growth_yoy_pct"], errors="coerce"),
            "Rule of 40": pd.to_numeric(df["rule_of_40"], errors="coerce"),
            "NetDebt/EBITDA": pd.to_numeric(df["net_debt_to_ebitda"], errors="coerce"),
            "D/E": pd.to_numeric(df["debt_to_equity"], errors="coerce"),
            "Div. (%)": pd.to_numeric(df["dividend_yield_pct"], errors="coerce"),
            "Graham Upside (%)": pd.to_numeric(df["graham_upside_pct"], errors="coerce"),
            "YTD (%)": pd.to_numeric(df["ytd_perf_pct"], errors="coerce"),
            "1J (%)": pd.to_numeric(df["yearly_perf_pct"], errors="coerce"),
            "52W Pos (%)": pd.to_numeric(df["pos_52w_pct"], errors="coerce"),
            "Value": pd.to_numeric(df["score_value"], errors="coerce"),
            "Quality": pd.to_numeric(df["score_quality"], errors="coerce"),
            "Growth": pd.to_numeric(df["score_growth"], errors="coerce"),
            "Health": pd.to_numeric(df["score_health"], errors="coerce"),
            "Momentum": pd.to_numeric(df["score_momentum"], errors="coerce"),
            "Insider Kauf": df["insider_buying"].fillna(False).astype(bool),
            "Fwd KGV": pd.to_numeric(df["forward_pe"], errors="coerce"),
            "Kursziel (%)": pd.to_numeric(df["target_upside_pct"], errors="coerce"),
            "Konsens": df["recommendation_key"].fillna("–"),
            "Analysten": pd.to_numeric(df["analyst_opinions"], errors="coerce"),
            "Short (%)": pd.to_numeric(df["short_pct_float"], errors="coerce"),
            "Beat-Rate (%)": pd.to_numeric(df["earnings_beat_rate_pct"], errors="coerce"),
            "Rev. Net 30d": pd.to_numeric(df["eps_rev_net_30d"], errors="coerce"),
            "Analystendaten": df["has_analyst_data"].fillna(False).astype(bool),
            "Statements": df["has_statements"].fillna(False).astype(bool),
            "Kurse": df["has_prices"].fillna(False).astype(bool),
            "_stock_id": df["stock_id"],
            "_archive_date": df["archive_date"],
        }
    )
    out = out.sort_values(by=["Score", "M.Cap (Mrd)"], ascending=[False, False], na_position="last").reset_index(drop=True)
    return out


@st.cache_data(ttl=1800, show_spinner=False)
def load_ticker_catalog() -> pd.DataFrame:
    """Kompakte Suchliste für das globale Ticker-Dropdown (priorisiert nach Statements & M.Cap)."""
    scr = load_screener_data()
    if scr.empty:
        return pd.DataFrame(columns=["ticker", "name", "country", "tier", "score", "has_statements", "has_prices"])
    cat = pd.DataFrame(
        {
            "ticker": scr["Ticker"],
            "name": scr["Name"],
            "country": scr["Land"],
            "tier": scr["Tier"],
            "score": scr["Score"],
            "mcap": scr["M.Cap (Mrd)"],
            "has_statements": scr["Statements"],
            "has_prices": scr["Kurse"],
        }
    )
    return cat.sort_values(
        by=["has_statements", "mcap", "ticker"], ascending=[False, False, True], na_position="last"
    ).reset_index(drop=True)


# ============================================================================
# EINZELAKTIE: STAMMDATEN, 5-SÄULEN-SCORING, STATEMENTS & INSIDER
# ============================================================================
@st.cache_data(ttl=1800, show_spinner=False)
def load_stock_data(ticker_symbol: str) -> dict[str, Any] | None:
    if not ticker_symbol:
        return None

    sym = ticker_symbol.strip().upper()
    engine = get_engine()

    with engine.connect() as conn:
        meta_row = conn.execute(
            text(
                """
                SELECT *
                FROM dwh.v_app_screener
                WHERE UPPER(ticker) = :sym
                ORDER BY market_cap DESC NULLS LAST, stock_id ASC
                LIMIT 1
                """
            ),
            {"sym": sym},
        ).mappings().first()

        dim_row = None
        if meta_row is None:
            dim_row = conn.execute(
                text(
                    """
                    SELECT
                        d."ID" AS stock_id,
                        d."Name" AS ticker,
                        COALESCE(NULLIF(d."Beschreibung", ''), d."Name") AS name,
                        COALESCE(NULLIF(d."Country", ''), 'Unbekannt') AS country,
                        COALESCE(NULLIF(d."Sector", ''), 'Unbekannt') AS sector,
                        COALESCE(NULLIF(d."Industry", ''), 'Unbekannt') AS industry,
                        COALESCE(NULLIF(d."Currency", ''), 'USD') AS currency,
                        d."MarketCapitalization"::double precision AS market_cap
                    FROM dwh.dimstock d
                    WHERE UPPER(d."Name") = :sym
                    ORDER BY d."MarketCapitalization" DESC NULLS LAST, d."ID" ASC
                    LIMIT 1
                    """
                ),
                {"sym": sym},
            ).mappings().first()

        if meta_row is None and dim_row is None:
            return None

        base = dict(meta_row) if meta_row is not None else dict(dim_row)
        canonical_sym = str(base["ticker"])
        stock_id = int(base["stock_id"])

        extra_fund = conn.execute(
            text(
                """
                SELECT
                    "Goodwill" AS goodwill,
                    "TotalDebtMRQ" AS total_debt_mrq,
                    "Cash&EquivalentsMRQ" AS cash_mrq,
                    "EBITDATTM" AS ebitda_ttm,
                    "TotalAssetsMRQ" AS total_assets_mrq,
                    "TotalLiabilitiesMRQ" AS total_liabilities_mrq
                FROM dwh.factfundamental
                WHERE "ID" = :sid
                ORDER BY "ArchiveDate" DESC
                LIMIT 1
                """
            ),
            {"sid": stock_id},
        ).mappings().first()

        latest_price_row = conn.execute(
            text(
                """
                SELECT "Close", "Date"
                FROM dwh.factprices
                WHERE "ID" = :sid AND "Close" IS NOT NULL
                ORDER BY "Date" DESC
                LIMIT 1
                """
            ),
            {"sid": stock_id},
        ).fetchone()

        stmt_cols = sorted(set(INCOME_COL_MAP) | set(BALANCE_COL_MAP) | set(CASHFLOW_COL_MAP))
        cols_sql = ", ".join(stmt_cols)
        df_stmt_raw = pd.read_sql_query(
            text(
                f"""
                SELECT symbol, quarter, {cols_sql}
                FROM dwh.factstatements
                WHERE UPPER(symbol) = :sym
                ORDER BY quarter ASC
                """
            ),
            conn,
            params={"sym": sym},
        )

        inc_y_cols = ", ".join(INCOME_COL_MAP.keys())
        df_inc_y_raw = pd.read_sql_query(
            text(
                f"""
                SELECT year, {inc_y_cols}
                FROM staging.incomestatementyearly
                WHERE UPPER(symbol) = :sym
                ORDER BY year ASC
                """
            ),
            conn,
            params={"sym": sym},
        )

        cf_y_cols = ", ".join(CASHFLOW_COL_MAP.keys())
        df_cf_y_raw = pd.read_sql_query(
            text(
                f"""
                SELECT year, {cf_y_cols}
                FROM staging.cashflowyearly
                WHERE UPPER(symbol) = :sym
                ORDER BY year ASC
                """
            ),
            conn,
            params={"sym": sym},
        )

        df_holders_raw = pd.read_sql_query(
            text(
                """
                SELECT anteil_insider, anteil_instituions, anteil_institutionsfloat, anzahl_institutions, archive_date
                FROM dwh.factmajorholders
                WHERE UPPER(symbol) = :sym
                ORDER BY archive_date DESC
                LIMIT 1
                """
            ),
            conn,
            params={"sym": sym},
        )

        df_purchases_raw = pd.read_sql_query(
            text(
                """
                SELECT iptype, purchases, sales, netsharespurchasedsold,
                       totalinsidersharesheld, percnetsharespurchasedsold,
                       percbuyshares, percsellshares, archive_date
                FROM dwh.factinsiderpurchases
                WHERE UPPER(symbol) = :sym
                  AND archive_date = (
                      SELECT MAX(archive_date)
                      FROM dwh.factinsiderpurchases
                      WHERE UPPER(symbol) = :sym
                  )
                ORDER BY iptype
                """
            ),
            conn,
            params={"sym": sym},
        )

        df_trans_raw = pd.read_sql_query(
            text(
                """
                SELECT startdate, insider, position, transaction, shares, value, ownership, text
                FROM dwh.factinsidertransactions
                WHERE UPPER(symbol) = :sym
                ORDER BY startdate DESC NULLS LAST, value DESC NULLS LAST
                LIMIT 200
                """
            ),
            conn,
            params={"sym": sym},
        )

    # Statements
    ttm_row: dict[str, Any] = {}
    guv_q = pd.DataFrame()
    bilanz_q = pd.DataFrame()
    cf_q = pd.DataFrame()
    bilanz_a = pd.DataFrame()

    if not df_stmt_raw.empty:
        ttm_mask = df_stmt_raw["quarter"].astype(str).str.upper() == "TTM"
        if ttm_mask.any():
            ttm_row = df_stmt_raw[ttm_mask].iloc[-1].to_dict()

        q_df = df_stmt_raw[~ttm_mask].copy()
        q_df["period_dt"] = q_df["quarter"].apply(_quarter_to_timestamp)
        q_df = q_df.dropna(subset=["period_dt"])

        if not q_df.empty:
            guv_q = _pivot_statement_frame(q_df, "period_dt", INCOME_COL_MAP)
            bilanz_q = _pivot_statement_frame(q_df, "period_dt", BALANCE_COL_MAP)
            cf_q = _pivot_statement_frame(q_df, "period_dt", CASHFLOW_COL_MAP)

            q_df["year"] = q_df["period_dt"].dt.year
            b_annual_src = q_df.sort_values("period_dt").groupby("year", as_index=False).last()
            b_annual_src["year_dt"] = pd.to_datetime(b_annual_src["year"].astype(str) + "-12-31")
            bilanz_a = _pivot_statement_frame(b_annual_src, "year_dt", BALANCE_COL_MAP)

    guv_a = pd.DataFrame()
    if not df_inc_y_raw.empty:
        df_inc_y_raw["year_dt"] = pd.to_datetime(df_inc_y_raw["year"].astype(int).astype(str) + "-12-31")
        guv_a = _pivot_statement_frame(df_inc_y_raw, "year_dt", INCOME_COL_MAP)

    cf_a = pd.DataFrame()
    if not df_cf_y_raw.empty:
        df_cf_y_raw["year_dt"] = pd.to_datetime(df_cf_y_raw["year"].astype(int).astype(str) + "-12-31")
        cf_a = _pivot_statement_frame(df_cf_y_raw, "year_dt", CASHFLOW_COL_MAP)

    insider_df = pd.DataFrame()
    if not df_holders_raw.empty:
        h = df_holders_raw.iloc[0]
        insider_df = pd.DataFrame(
            [
                ("Anteil Insider", _safe_float(h.get("anteil_insider"))),
                ("Anteil Institutionen", _safe_float(h.get("anteil_instituions"))),
                ("Anteil Institutionen am Float", _safe_float(h.get("anteil_institutionsfloat"))),
                ("Anzahl Institutionen", _safe_float(h.get("anzahl_institutions"))),
            ],
            columns=["Kennzahl", "Wert"],
        ).set_index("Kennzahl")

    insider_trans_df = pd.DataFrame()
    if not df_trans_raw.empty:
        insider_trans_df = df_trans_raw.rename(
            columns={
                "startdate": "Datum",
                "insider": "Insider",
                "position": "Position",
                "transaction": "Transaktion",
                "shares": "Aktien",
                "value": "Wert",
                "ownership": "Eigentum",
                "text": "Details",
            }
        )

    price_val = _safe_float(base.get("price"))
    if np.isnan(price_val) and latest_price_row is not None:
        price_val = _safe_float(latest_price_row[0])

    shares_val = _safe_float(base.get("total_shares_outstanding"))
    if (np.isnan(shares_val) or shares_val <= 0) and not bilanz_q.empty:
        for k in ("Ordinary Shares Number", "Share Issued"):
            if k in bilanz_q.index and not bilanz_q.loc[k].dropna().empty:
                shares_val = _safe_float(bilanz_q.loc[k].dropna().iloc[0])
                break
    if (np.isnan(shares_val) or shares_val <= 0) and not guv_q.empty:
        for k in ("Basic Average Shares", "Diluted Average Shares"):
            if k in guv_q.index and not guv_q.loc[k].dropna().empty:
                shares_val = _safe_float(guv_q.loc[k].dropna().iloc[0])
                break

    fcf_ttm = _safe_float(ttm_row.get("freecashflow")) if ttm_row else float("nan")
    if np.isnan(fcf_ttm) and not cf_q.empty and "Free Cash Flow" in cf_q.index:
        s_fcf = cf_q.loc["Free Cash Flow"].dropna().iloc[:4]
        if not s_fcf.empty:
            fcf_ttm = float(s_fcf.sum())

    ebit_ttm = _safe_float(ttm_row.get("ebit")) if ttm_row else float("nan")
    if np.isnan(ebit_ttm) and ttm_row:
        ebit_ttm = _safe_float(ttm_row.get("operatingincome"))
    if np.isnan(ebit_ttm) and not guv_q.empty:
        for k in ("EBIT", "Operating Income"):
            if k in guv_q.index and not guv_q.loc[k].dropna().empty:
                ebit_ttm = float(guv_q.loc[k].dropna().iloc[:4].sum())
                break

    roic_pct_db = _safe_float(base.get("roic_pct"))
    calc_roic = roic_pct_db / 100.0 if not np.isnan(roic_pct_db) else float("nan")
    calc_roc = float("nan")
    if not bilanz_q.empty and not np.isnan(ebit_ttm):
        try:
            ta = _safe_float(bilanz_q.loc["Total Assets"].dropna().iloc[0]) if "Total Assets" in bilanz_q.index else float("nan")
            ca = _safe_float(bilanz_q.loc["Current Assets"].dropna().iloc[0]) if "Current Assets" in bilanz_q.index else float("nan")
            cl = _safe_float(bilanz_q.loc["Current Liabilities"].dropna().iloc[0]) if "Current Liabilities" in bilanz_q.index else 0.0
            if np.isnan(cl):
                cl = 0.0
            if not np.isnan(ta) and (ta - cl) > 0:
                if np.isnan(calc_roic):
                    calc_roic = ebit_ttm / (ta - cl)
                if not np.isnan(ca):
                    denom = (ca - cl) + (ta - ca)
                    if denom > 0:
                        calc_roc = ebit_ttm / denom
                else:
                    calc_roc = ebit_ttm / (ta - cl)
        except Exception:
            pass

    eps_ttm = _safe_float(base.get("basic_eps_ttm"))
    if np.isnan(eps_ttm):
        eps_ttm = _safe_float(base.get("diluted_eps_ttm"))

    div_rate = _safe_float(base.get("dividends_per_share_fy"))
    div_yield_pct = _safe_float(base.get("dividend_yield_pct"))

    info: dict[str, Any] = {
        "stockId": stock_id,
        "symbol": canonical_sym,
        "exchangeSymbol": base.get("exchange_symbol") or canonical_sym,
        "shortName": base.get("name") or canonical_sym,
        "country": base.get("country") or "Unbekannt",
        "sector": base.get("sector") or "Unbekannt",
        "industry": base.get("industry") or "Unbekannt",
        "currency": base.get("currency") or "USD",
        "marketCap": _safe_float(base.get("market_cap")),
        "currentPrice": price_val,
        "regularMarketPrice": price_val,
        "previousClose": price_val,
        "allTimeHigh": _safe_float(base.get("all_time_high")),
        "weekHigh": _safe_float(base.get("week_high")),
        "weekLow": _safe_float(base.get("week_low")),
        "pos52wPct": _safe_float(base.get("pos_52w_pct")),
        "distAthPct": _safe_float(base.get("dist_ath_pct")),
        "monthlyPerfPct": _safe_float(base.get("monthly_perf_pct")),
        "ytdPerfPct": _safe_float(base.get("ytd_perf_pct")),
        "yearlyPerfPct": _safe_float(base.get("yearly_perf_pct")),
        "yearBeta": _safe_float(base.get("year_beta")),
        "trailingPE": _safe_float(base.get("kgv")),
        "priceToBook": _safe_float(base.get("kbv")),
        "priceToSales": _safe_float(base.get("p_s_ratio")),
        "evEbitda": _safe_float(base.get("ev_ebitda")),
        "pFcf": _safe_float(base.get("p_fcf")),
        "pegRatio": _safe_float(base.get("peg_ratio")),
        "fcfYieldPct": _safe_float(base.get("fcf_yield_pct")),
        "earningsYieldPct": _safe_float(base.get("earnings_yield_pct")),
        "roicPct": roic_pct_db,
        "roePct": _safe_float(base.get("roe_pct")),
        "roaPct": _safe_float(base.get("roa_pct")),
        "grossMarginPct": _safe_float(base.get("gross_margin_pct")),
        "operatingMarginPct": _safe_float(base.get("operating_margin_pct")),
        "netMarginPct": _safe_float(base.get("net_margin_pct")),
        "fcfMarginPct": _safe_float(base.get("fcf_margin_pct")),
        "revenueGrowthYoY": _safe_float(base.get("revenue_growth_yoy_pct")),
        "epsGrowthYoY": _safe_float(base.get("eps_growth_yoy_pct")),
        "fcfGrowthYoY": _safe_float(base.get("fcf_growth_yoy_pct")),
        "ruleOf40": _safe_float(base.get("rule_of_40")),
        "currentRatio": _safe_float(base.get("current_ratio")),
        "quickRatio": _safe_float(base.get("quick_ratio")),
        "debtToEquity": _safe_float(base.get("debt_to_equity")),
        "netDebtToEbitda": _safe_float(base.get("net_debt_to_ebitda")),
        "grahamNumber": _safe_float(base.get("graham_number")),
        "grahamUpsidePct": _safe_float(base.get("graham_upside_pct")),
        "dividendRate": 0.0 if np.isnan(div_rate) else div_rate,
        "dividendYieldPct": 0.0 if np.isnan(div_yield_pct) else div_yield_pct,
        "sharesOutstanding": shares_val,
        "trailingEPS": eps_ttm,
        "freeCashflow": fcf_ttm,
        "totalDebt": _safe_float(extra_fund["total_debt_mrq"]) if extra_fund else float("nan"),
        "totalCash": _safe_float(extra_fund["cash_mrq"]) if extra_fund else float("nan"),
        "netDebt": _safe_float(base.get("net_debt_mrq")),
        "goodwill": _safe_float(extra_fund["goodwill"]) if extra_fund else float("nan"),
        "ebitda": _safe_float(extra_fund["ebitda_ttm"]) if extra_fund else _safe_float(base.get("ebitda_ttm")),
        "rp2Score": _safe_float(base.get("rp2_score")),
        "rp2Delta": _safe_float(base.get("rp2_delta")),
        "rp2NewSignal": bool(base.get("rp2_new_signal", False)),
        "insiderBuying": bool(base.get("insider_buying", False)),
        "forwardPE": _safe_float(base.get("forward_pe")),
        "shortPctFloat": _safe_float(base.get("short_pct_float")),
        "shortRatio": _safe_float(base.get("short_ratio")),
        "recommendationKey": base.get("recommendation_key"),
        "recommendationMean": _safe_float(base.get("recommendation_mean")),
        "analystOpinions": _safe_float(base.get("analyst_opinions")),
        "targetMeanPrice": _safe_float(base.get("target_mean_price")),
        "targetMedianPrice": _safe_float(base.get("target_median_price")),
        "targetHighPrice": _safe_float(base.get("target_high_price")),
        "targetLowPrice": _safe_float(base.get("target_low_price")),
        "targetUpsidePct": _safe_float(base.get("target_upside_pct")),
        "overallRisk": _safe_float(base.get("overall_risk")),
        "earningsQuartersCnt": _safe_float(base.get("earnings_quarters_cnt")),
        "earningsBeatRatePct": _safe_float(base.get("earnings_beat_rate_pct")),
        "lastEpsSurprisePct": _safe_float(base.get("last_eps_surprise_pct")),
        "epsRevNet30d": _safe_float(base.get("eps_rev_net_30d")),
        "fwdEpsGrowthPct": _safe_float(base.get("fwd_eps_growth_pct")),
        "hasAnalystData": bool(base.get("has_analyst_data", False)),
        "employees": _safe_float(base.get("employees")),
        # 5-Säulen-Scoring
        "scores": {
            "value": _safe_float(base.get("score_value")),
            "quality": _safe_float(base.get("score_quality")),
            "growth": _safe_float(base.get("score_growth")),
            "health": _safe_float(base.get("score_health")),
            "momentum": _safe_float(base.get("score_momentum")),
        },
        "masterScore": _safe_float(base.get("master_score")),
        "scoreTier": str(base.get("score_tier") or "N/A"),
        "archiveDate": base.get("archive_date"),
        "latestPriceDate": latest_price_row[1] if latest_price_row is not None else None,
    }

    return {
        "info": info,
        "guv_q": guv_q,
        "guv_a": guv_a,
        "bilanz_q": bilanz_q,
        "bilanz_a": bilanz_a,
        "cashflow_q": cf_q,
        "cashflow_a": cf_a,
        "ttm": ttm_row,
        "insider": insider_df,
        "insider_purchases": df_purchases_raw,
        "insider_trans": insider_trans_df,
        "calc_roc": calc_roc,
        "calc_roic": calc_roic,
    }


@st.cache_data(ttl=1800, show_spinner=False)
def load_price_history(ticker_symbol: str, stock_id: int | None = None, years: int = 10) -> pd.DataFrame:
    if not ticker_symbol and stock_id is None:
        return pd.DataFrame()

    engine = get_engine()
    with engine.connect() as conn:
        sid = stock_id
        if sid is None:
            row = conn.execute(
                text(
                    """
                    SELECT "ID"
                    FROM dwh.dimstock
                    WHERE UPPER("Name") = :sym
                    ORDER BY "MarketCapitalization" DESC NULLS LAST, "ID" ASC
                    LIMIT 1
                    """
                ),
                {"sym": ticker_symbol.strip().upper()},
            ).fetchone()
            if row is None:
                return pd.DataFrame()
            sid = int(row[0])

        df = pd.read_sql_query(
            text(
                """
                SELECT
                    "Date" AS date,
                    "Open" AS "Open",
                    "High" AS "High",
                    "Low" AS "Low",
                    "Close" AS "Close",
                    "Adj Close" AS "Adj Close",
                    "Volume" AS "Volume"
                FROM dwh.factprices
                WHERE "ID" = :sid
                  AND "Date" >= (CURRENT_DATE - (:years * INTERVAL '1 year'))
                ORDER BY "Date" ASC
                """
            ),
            conn,
            params={"sid": sid, "years": int(years)},
        )

    if df.empty:
        return pd.DataFrame()

    df["date"] = pd.to_datetime(df["date"])
    df = df.drop_duplicates(subset=["date"], keep="last").set_index("date").sort_index()
    for col in ("Open", "High", "Low", "Close", "Adj Close", "Volume"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.dropna(subset=["Close"])


# ============================================================================
# FRED MAKRO- & ZINSDATEN LOADER
# ============================================================================
@st.cache_data(ttl=1800, show_spinner=False)
def load_macro_dashboard() -> pd.DataFrame:
    """Lädt alle 17 FRED-Makroserien inkl. aktuellem Wert, 1M/1J-Diff & YoY-%."""
    engine = get_engine()
    with engine.connect() as conn:
        df = pd.read_sql_query(text("SELECT * FROM dwh.v_macro_dashboard"), conn)
    return df


@st.cache_data(ttl=1800, show_spinner=False)
def load_macro_series(series_ids: tuple[str, ...], years: int = 10) -> pd.DataFrame:
    """Lädt historische Zeitreihen für eine oder mehrere FRED-Serien aus dwh.factmacro."""
    if not series_ids:
        return pd.DataFrame()
    engine = get_engine()
    with engine.connect() as conn:
        df = pd.read_sql_query(
            text(
                """
                SELECT f.series_id, m.name, m.category, m.units, f.obs_date, f.value
                FROM dwh.factmacro f
                JOIN dwh.dimmacro m ON m.series_id = f.series_id
                WHERE f.series_id = ANY(:ids)
                  AND f.value IS NOT NULL
                  AND f.obs_date >= (CURRENT_DATE - (:years * INTERVAL '1 year'))
                ORDER BY f.obs_date ASC
                """
            ),
            conn,
            params={"ids": list(series_ids), "years": int(years)},
        )
    if df.empty:
        return df
    df["obs_date"] = pd.to_datetime(df["obs_date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna(subset=["value"])


@st.cache_data(ttl=1800, show_spinner=False)
def load_macro_benchmarks() -> dict[str, float]:
    """Liefert kompakte Live-Benchmarks (US 10Y, IG-Spread, CPI YoY, VIX) für Bewertungsmodelle."""
    df = load_macro_dashboard()
    if df.empty:
        return {}
    by_id = df.set_index("series_id").to_dict(orient="index")
    out: dict[str, float] = {}
    for sid in ("DGS10", "DGS2", "DGS30", "DFF", "ECBDFR", "IRLTLT01DEM156N", "T10Y2Y", "T10YIE", "VIXCLS", "BAMLC0A0CM", "BAMLH0A0HYM2", "UNRATE", "DEXUSEU"):
        if sid in by_id and pd.notna(by_id[sid].get("latest_value")):
            out[sid] = float(by_id[sid]["latest_value"])
    for sid in ("CPIAUCSL", "PCEPILFE", "GDPC1"):
        if sid in by_id and pd.notna(by_id[sid].get("yoy_pct")):
            out[f"{sid}_YOY"] = float(by_id[sid]["yoy_pct"])
    if "DGS10" in out and "BAMLC0A0CM" in out:
        out["IG_CORP_YIELD"] = round(out["DGS10"] + out["BAMLC0A0CM"], 2)
    if "DGS10" in out and "T10YIE" in out:
        out["REAL_YIELD_10Y"] = round(out["DGS10"] - out["T10YIE"], 2)
    return out


# ============================================================================
# ANALYSTEN, EARNINGS, RECOMMENDATIONS & STOCK METRICS LOADER
# ============================================================================
@st.cache_data(ttl=1800, show_spinner=False)
def load_analyst_bundle(ticker_symbol: str) -> dict[str, Any]:
    """Lädt sämtliche Analysten-, Earnings-, Empfehlungs- & Short-Interest-Daten einer Aktie."""
    if not ticker_symbol:
        return {}
    sym = ticker_symbol.strip().upper()
    engine = get_engine()

    with engine.connect() as conn:
        metrics_row = conn.execute(
            text(
                """
                SELECT *
                FROM dwh.factstockmetrics
                WHERE UPPER(symbol) = :sym
                ORDER BY archive_date DESC
                LIMIT 1
                """
            ),
            {"sym": sym},
        ).mappings().first()

        df_estimates = pd.read_sql_query(
            text(
                """
                SELECT period, eps_avg, eps_low, eps_high, eps_year_ago, eps_analysts, eps_growth,
                       rev_avg, rev_low, rev_high, rev_year_ago, rev_analysts, rev_growth,
                       eps_trend_current, eps_trend_7d, eps_trend_30d, eps_trend_60d, eps_trend_90d,
                       rev_up_7d, rev_up_30d, rev_down_7d, rev_down_30d, archive_date
                FROM dwh.factanalystestimates
                WHERE UPPER(symbol) = :sym
                  AND archive_date = (
                      SELECT MAX(archive_date)
                      FROM dwh.factanalystestimates
                      WHERE UPPER(symbol) = :sym
                  )
                ORDER BY CASE period
                    WHEN '0q' THEN 1 WHEN '+1q' THEN 2 WHEN '0y' THEN 3 WHEN '+1y' THEN 4 ELSE 5
                END
                """
            ),
            conn,
            params={"sym": sym},
        )

        df_earnings = pd.read_sql_query(
            text(
                """
                SELECT quarter_date, quarter, eps_actual, eps_estimate, eps_difference, surprise_percent, archive_date
                FROM dwh.factearningshistory
                WHERE UPPER(symbol) = :sym
                ORDER BY quarter_date ASC
                """
            ),
            conn,
            params={"sym": sym},
        )

        df_recs = pd.read_sql_query(
            text(
                """
                SELECT period, strong_buy, buy, hold, sell, strong_sell, archive_date
                FROM dwh.factrecommendations
                WHERE UPPER(symbol) = :sym
                  AND archive_date = (
                      SELECT MAX(archive_date)
                      FROM dwh.factrecommendations
                      WHERE UPPER(symbol) = :sym
                  )
                ORDER BY CASE period
                    WHEN '-3m' THEN 1 WHEN '-2m' THEN 2 WHEN '-1m' THEN 3 WHEN '0m' THEN 4 ELSE 5
                END
                """
            ),
            conn,
            params={"sym": sym},
        )

    return {
        "metrics": dict(metrics_row) if metrics_row is not None else {},
        "estimates": df_estimates,
        "earnings": df_earnings,
        "recommendations": df_recs,
    }
