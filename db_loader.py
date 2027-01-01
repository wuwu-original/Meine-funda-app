"""PostgreSQL-Datenlayer für Meine-funda-app (100 % StockData DWH).

Verbindungsauflösung (Cloud-ready + lokal):
1. Streamlit Secrets: `st.secrets["DATABASE_URL"]` oder `[postgres]`-Block
2. Umgebungsvariable `DATABASE_URL` (inkl. lokaler `.env` oder `../StockData/.env`)
3. Einzelne `PG_HOST`, `PG_PORT`, `PG_DATABASE`, `PG_USER`, `PG_PASSWORD`, `PG_SSLMODE`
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
# Lokale .env laden; falls nicht vorhanden, optional aus benachbartem StockData-Repo
if (APP_DIR / ".env").exists():
    load_dotenv(APP_DIR / ".env")
elif (APP_DIR.parent / "StockData" / ".env").exists():
    load_dotenv(APP_DIR.parent / "StockData" / ".env")

# ============================================================================
# SPALTEN-MAPPINGS (PostgreSQL lowercase -> App.py Title-Case Konvention)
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

_QUARTER_END_MM_DD = {
    "1": "03-31",
    "2": "06-30",
    "3": "09-30",
    "4": "12-31",
}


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
    # 1) Streamlit Secrets (Cloud / .streamlit/secrets.toml)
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

    # 2) Umgebungsvariable DATABASE_URL
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        return _normalize_pg_url(env_url)

    # 3) Einzelne PG_*-Variablen (.env)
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
    """Erstellt eine gecachte SQLAlchemy-Engine mit automatischem Health-Check."""
    url = _resolve_database_url()
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=1800,
    )


def check_db_connection() -> tuple[bool, str]:
    """Prüft die Verbindung zur PostgreSQL-Datenbank."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            row = conn.execute(
                text("SELECT current_database(), (SELECT MAX(\"ArchiveDate\") FROM dwh.factfundamental)")
            ).fetchone()
        db_name = row[0] if row else "postgres"
        arch = str(row[1])[:10] if row and row[1] is not None else "unbekannt"
        return True, f"Verbunden mit PostgreSQL (`{db_name}`) · Fundamentaldaten-Stand: **{arch}**"
    except Exception as exc:
        return False, f"PostgreSQL-Verbindung fehlgeschlagen: {exc}"


# ============================================================================
# HILFSFUNKTIONEN FÜR ZEITREIHEN & MATRIX-FORMATIERUNG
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
    """Transformiert Zeilen (Periode × Spalten) in App.py-Matrix (Metriken × Perioden, neueste links)."""
    if df_raw is None or df_raw.empty:
        return pd.DataFrame()

    avail_cols = [c for c in col_map if c in df_raw.columns]
    if not avail_cols:
        return pd.DataFrame()

    sub = df_raw[[period_col] + avail_cols].copy()
    sub = sub.dropna(subset=[period_col]).drop_duplicates(subset=[period_col], keep="last")
    sub = sub.sort_values(by=period_col, ascending=False)
    sub = sub.set_index(period_col)
    sub = sub.rename(columns={c: col_map[c] for c in avail_cols})
    # Numerisch konvertieren und transponieren (Index=Metrik, Spalten=Timestamp)
    for c in sub.columns:
        sub[c] = pd.to_numeric(sub[c], errors="coerce")
    mat = sub.T
    mat = mat.dropna(how="all")
    return mat


def _safe_float(val: Any) -> float:
    try:
        if val is None or pd.isna(val):
            return float("nan")
        return float(val)
    except Exception:
        return float("nan")


# ============================================================================
# SCREENER & TICKER-UNIVERSUM
# ============================================================================
@st.cache_data(ttl=1800, show_spinner=False)
def load_screener_data() -> pd.DataFrame:
    """Lädt alle ~20.452 Aktien aus dwh.v_app_screener in < 1 Sekunde."""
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
            operating_margin_pct,
            gross_margin_pct,
            net_margin_pct,
            roe_pct,
            roa_pct,
            roic_pct,
            fcf_margin_pct,
            ev_ebitda,
            p_fcf,
            current_ratio,
            debt_to_equity,
            dividends_per_share_fy,
            dividend_yield_pct,
            rp2_score,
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

    df["M.Cap (Mrd)"] = pd.to_numeric(df["market_cap"], errors="coerce") / 1e9
    out = pd.DataFrame(
        {
            "Ticker": df["ticker"],
            "Name": df["name"],
            "Land": df["country"],
            "Sektor": df["sector"],
            "Industrie": df["industry"],
            "Währung": df["currency"],
            "Kurs": pd.to_numeric(df["price"], errors="coerce"),
            "M.Cap (Mrd)": df["M.Cap (Mrd)"],
            "KGV": pd.to_numeric(df["kgv"], errors="coerce"),
            "KBV": pd.to_numeric(df["kbv"], errors="coerce"),
            "Marge (%)": pd.to_numeric(df["operating_margin_pct"], errors="coerce"),
            "ROE (%)": pd.to_numeric(df["roe_pct"], errors="coerce"),
            "ROIC (%)": pd.to_numeric(df["roic_pct"], errors="coerce"),
            "RP2 Power (%)": pd.to_numeric(df["rp2_score"], errors="coerce"),
            "Div. Rendite (%)": pd.to_numeric(df["dividend_yield_pct"], errors="coerce"),
            "Statements": df["has_statements"].astype(bool),
            "Kurse": df["has_prices"].astype(bool),
            "_stock_id": df["stock_id"],
            "_archive_date": df["archive_date"],
        }
    )
    out = out.sort_values(by="M.Cap (Mrd)", ascending=False, na_position="last").reset_index(drop=True)
    return out


@st.cache_data(ttl=1800, show_spinner=False)
def load_ticker_catalog() -> pd.DataFrame:
    """Liefert eine durchsuchbare Liste aller Aktien (mit Priorität auf Aktien mit Statements/Kursen)."""
    engine = get_engine()
    query = text(
        """
        WITH screener AS (
            SELECT DISTINCT ON (ticker)
                stock_id, ticker, name, country, sector, market_cap, has_statements, has_prices
            FROM dwh.v_app_screener
            ORDER BY ticker, market_cap DESC NULLS LAST, stock_id ASC
        ),
        extra_dim AS (
            SELECT DISTINCT ON (d."Name")
                d."ID" AS stock_id,
                d."Name" AS ticker,
                COALESCE(NULLIF(d."Beschreibung", ''), d."Name") AS name,
                COALESCE(NULLIF(d."Country", ''), 'Unbekannt') AS country,
                COALESCE(NULLIF(d."Sector", ''), 'Unbekannt') AS sector,
                d."MarketCapitalization"::double precision AS market_cap,
                EXISTS (SELECT 1 FROM dwh.factstatements fs WHERE fs.symbol = d."Name") AS has_statements,
                EXISTS (SELECT 1 FROM dwh.factprices fp WHERE fp."ID" = d."ID") AS has_prices
            FROM dwh.dimstock d
            WHERE d."Name" IS NOT NULL
              AND NOT EXISTS (SELECT 1 FROM screener s WHERE s.ticker = d."Name")
            ORDER BY d."Name", d."MarketCapitalization" DESC NULLS LAST, d."ID" ASC
        )
        SELECT * FROM screener
        UNION ALL
        SELECT * FROM extra_dim
        ORDER BY has_statements DESC, market_cap DESC NULLS LAST, ticker ASC
        """
    )
    with engine.connect() as conn:
        df = pd.read_sql_query(query, conn)
    return df


# ============================================================================
# EINZELAKTIE: STAMMDATEN, STATEMENTS, INSIDER & KURSHISTORIE
# ============================================================================
@st.cache_data(ttl=1800, show_spinner=False)
def load_stock_data(ticker_symbol: str) -> dict[str, Any] | None:
    """Lädt sämtliche Fundamentaldaten, Statements & Insider-Daten einer Aktie aus PostgreSQL."""
    if not ticker_symbol:
        return None

    sym = ticker_symbol.strip().upper()
    engine = get_engine()

    with engine.connect() as conn:
        # 1) Stammdaten + neuester Fundamental-Snapshot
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

        # Ergänzende Spalten aus dwh.factfundamental (Goodwill, TotalDebtMRQ, Cash&EquivalentsMRQ, EBITDATTM)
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

        # Letzter Kurs aus dwh.factprices (Fallback falls Price in factfundamental fehlt)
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

        # 2) Quartals-Statements aus dwh.factstatements (bis zu 70+ Quartale!)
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

        # 3) Jahres-Statements aus staging.incomestatementyearly & staging.cashflowyearly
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

        # 4) Major Holders (aktuellster Stand)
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

        # 5) Insider Purchases Zusammenfassung (aktuellster Stand)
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

        # 6) Insider Transactions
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

    # --- Statements aufbereiten ---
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

            # Jahresbilanz: jeweils spätestes verfügbares Quartal pro Kalenderjahr
            q_df["year"] = q_df["period_dt"].dt.year
            b_annual_src = (
                q_df.sort_values("period_dt")
                .groupby("year", as_index=False)
                .last()
            )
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

    # --- Major Holders formatieren ---
    insider_df = pd.DataFrame()
    if not df_holders_raw.empty:
        h = df_holders_raw.iloc[0]
        rows_h = [
            ("Anteil Insider", _safe_float(h.get("anteil_insider"))),
            ("Anteil Institutionen", _safe_float(h.get("anteil_instituions"))),
            ("Anteil Institutionen am Float", _safe_float(h.get("anteil_institutionsfloat"))),
            ("Anzahl Institutionen", _safe_float(h.get("anzahl_institutions"))),
        ]
        insider_df = pd.DataFrame(rows_h, columns=["Kennzahl", "Wert"]).set_index("Kennzahl")

    # --- Insider Transactions formatieren ---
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

    # --- Basis-Info Dictionary (kompatibel zu App.py) ---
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

    total_debt_val = _safe_float(extra_fund["total_debt_mrq"]) if extra_fund else float("nan")
    cash_val = _safe_float(extra_fund["cash_mrq"]) if extra_fund else float("nan")
    goodwill_val = _safe_float(extra_fund["goodwill"]) if extra_fund else float("nan")
    ebitda_val = _safe_float(extra_fund["ebitda_ttm"]) if extra_fund else float("nan")

    # ROC Greenblatt & ROIC aus Postgres (FactFundamental oder Statements)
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
                    nwc = ca - cl
                    fixed_assets = ta - ca
                    if (nwc + fixed_assets) > 0:
                        calc_roc = ebit_ttm / (nwc + fixed_assets)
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
        "trailingPE": _safe_float(base.get("kgv")),
        "priceToBook": _safe_float(base.get("kbv")),
        "returnOnEquity": _safe_float(base.get("roe_pct")) / 100.0 if not np.isnan(_safe_float(base.get("roe_pct"))) else float("nan"),
        "returnOnInvestedCapital": calc_roic,
        "operatingMargins": _safe_float(base.get("operating_margin_pct")) / 100.0 if not np.isnan(_safe_float(base.get("operating_margin_pct"))) else float("nan"),
        "dividendRate": 0.0 if np.isnan(div_rate) else div_rate,
        "dividendYield": 0.0 if np.isnan(div_yield_pct) else div_yield_pct / 100.0,
        "sharesOutstanding": shares_val,
        "trailingEPS": eps_ttm,
        "freeCashflow": fcf_ttm,
        "totalDebt": total_debt_val,
        "totalCash": cash_val,
        "netDebt": _safe_float(base.get("net_debt_mrq")),
        "goodwill": goodwill_val,
        "ebitda": ebitda_val,
        "rp2Score": _safe_float(base.get("rp2_score")),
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
    """Lädt wöchentliche OHLCV-Kursdaten direkt aus dwh.factprices."""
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
    df = df.dropna(subset=["Close"])
    return df
