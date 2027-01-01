# Meine-funda-app (RP2 Analysis)

Streamlit-App für fundamentale Aktienanalyse, globales Screening und Bewertungsmodelle – vollständig angebunden an die **PostgreSQL-Datenbank der StockData-Pipeline** (ohne Live-`yfinance`-Abfragen).

## Features
- **Einzel-Analyse:** KPIs (`KGV`, `KBV`, `M.Cap`, `ROIC`, `ROC`, `RP2 Power Score`), bis zu 17+ Jahre Quartals- & Jahresabschlüsse (`GuV`, `Bilanz`, `Cashflow`), historische Kennzahlen-Trends sowie Insider-Anteile & Insider-Transaktionen aus PostgreSQL.
- **Globaler Screener:** Über **20.000 globale Aktien** aus `dwh.v_app_screener` mit Filtern nach Land, Sektor, Industrie, M.Cap, KGV, KBV, ROIC, ROE, Dividendenrendite und RP2-Score.
- **Kursverlauf & Indikatoren:** Wöchentliche Kursdaten aus `dwh.factprices` inkl. Overlays (`SMA 50/200`, `RP2 Intrinsic Value`, `Liquiditätswert`, `Greenwald Valuation`) und bis zu 5 Sub-Charts (`RP2`, `RP2 CF`, `RP2 PEG`, `P/E`, `EV/EBITDA`, `EV/Sales`, `P/FCF`, `RSI 14`).
- **Bewertungsrechner Hub:** DCF (10 Jahre), Greenwald Valuation (AV vs. EPV), Benjamin Graham Formel und Dividend Discount Model (DDM) – automatisch vorausgefüllt aus PostgreSQL.

## Lokaler Start

1. Abhängigkeiten installieren:
   ```bash
   pip install -r requirements.txt
   ```
2. Zugangsdaten konfigurieren (Vorlage: `.env.example` → `.env` kopieren; falls das `StockData`-Repo im selben Elternordner liegt, wird dessen `.env` automatisch erkannt).
3. App starten:
   ```bash
   streamlit run App.py
   ```

## Deployment (Streamlit Community Cloud)
In den App-Einstellungen unter **Secrets** die Cloud-PostgreSQL-Verbindung (z. B. Neon / Supabase) hinterlegen (siehe `.streamlit/secrets.toml.example`):
```toml
DATABASE_URL = "postgresql+psycopg2://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"
```
