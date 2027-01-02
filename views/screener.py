"""Gamifizierter Globaler Screener mit Strategy-Quests & Score-Leaderboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from db_loader import load_screener_data
from ui.components import render_kpi_grid
from ui.theme import PALETTE

RP2_EXCLUDED_SECTORS = {
    "Energy Minerals",
    "Finance",
    "Government",
    "Non-Energy Minerals",
    "Utilities",
}
RP2_EXCLUDED_INDUSTRIES = {"Investment Trusts/Mutual Funds"}

STRATEGY_PRESETS = [
    ("all", "🌍 Alle", "Komplettes Universum sortiert nach Master-Score"),
    ("rp2_new", "🆕 Neue RP2", "Frisch diese Woche ins RP2-Ranking gerutscht"),
    ("s_tier", "💎 S-Tier Elite", "Master-Score ≥ 80 · M.Cap ≥ 0,5 Mrd. · mit Statements"),
    ("quality", "🏰 Compounders", "ROIC ≥ 20% · Op. Marge ≥ 15% · D/E ≤ 1,0"),
    ("cash_value", "💰 Cash & Value", "FCF Yield ≥ 6% · KGV ≤ 18 · NetDebt/EBITDA ≤ 2"),
    ("rule40", "🚀 Rule of 40", "Rule of 40 ≥ 40 · Umsatz YoY ≥ 15%"),
    ("analyst_fav", "🎯 Analysten-Top", "Kursziel-Upside ≥ 20% · ≥ 10 Analysten · Buy/Strong Buy"),
    ("beat_streak", "🏅 Earnings Beats", "100% Beat-Rate (4Q) · positive EPS-Revisionen (30T)"),
]


def _tier_badge(tier: str) -> str:
    return {
        "S": "💎 S",
        "A": "🏆 A",
        "B": "⚡ B",
        "C": "⚠️ C",
        "D": "🔴 D",
    }.get(str(tier), "➖ N/A")


def render_screener() -> None:
    st.markdown("<div class='section-kicker'>GLOBALES UNIVERSUM · POSTGRESQL DWH</div>", unsafe_allow_html=True)
    st.markdown("## 🎯 Screener & Score-Leaderboard")

    with st.spinner("Lade globales Aktien-Universum aus PostgreSQL..."):
        df = load_screener_data()

    if df.empty:
        st.warning("Keine Daten in `dwh.v_app_screener` gefunden.")
        return

    # 1) Market-Pulse KPI-Leiste
    n_total = len(df)
    n_s = int((df["Tier"] == "S").sum())
    n_rp2 = int(df["RP2 (%)"].gt(0).sum())
    n_rp2_new = int(df["Neu RP2"].sum())
    n_insider = int(df["Insider Kauf"].sum())
    arch = df["_archive_date"].dropna().max()
    arch_str = str(arch)[:10] if pd.notna(arch) else "N/A"

    render_kpi_grid(
        [
            {"label": "Aktien-Universum", "value": f"{n_total:,}".replace(",", "."), "sub": f"Datenstand: {arch_str}", "accent": PALETTE["cyan"]},
            {"label": "💎 S-Tier Elite", "value": f"{n_s:,}".replace(",", "."), "sub": "Master-Score ≥ 80", "accent": PALETTE["emerald"]},
            {"label": "🔥 RP2 Aktiv (> 0)", "value": f"{n_rp2:,}".replace(",", "."), "sub": f"davon {n_rp2_new} neu diese Woche", "accent": PALETTE["gold"], "sub_color": PALETTE["emerald"]},
            {"label": "👥 Insider-Käufe (6M)", "value": f"{n_insider:,}".replace(",", "."), "sub": "Netto-Zukäufe in DB", "accent": PALETTE["purple"]},
        ],
        cols=4,
    )

    # 2) Gamifizierte 1-Klick Strategy-Quests
    if "screener_preset" not in st.session_state:
        st.session_state["screener_preset"] = "all"

    st.markdown("<div class='section-kicker'>1-KLICK STRATEGIEN (QUESTS)</div>", unsafe_allow_html=True)
    for row_start in range(0, len(STRATEGY_PRESETS), 4):
        row_presets = STRATEGY_PRESETS[row_start : row_start + 4]
        p_cols = st.columns(len(row_presets))
        for col, (pid, plabel, phelp) in zip(p_cols, row_presets):
            is_active = st.session_state["screener_preset"] == pid
            if col.button(
                plabel,
                key=f"preset_{pid}",
                help=phelp,
                type="primary" if is_active else "secondary",
                width="stretch",
            ):
                st.session_state["screener_preset"] = pid
                st.rerun()

    active_preset = st.session_state["screener_preset"]

    # 3) Kompakte Hauptfilter + aufklappbare Detailfilter (für Tablet & Desktop übersichtlich!)
    f1, f2, f3, f4 = st.columns([1.2, 1.2, 1.2, 1.0])
    with f1:
        sel_tiers = st.multiselect("Tier-Rang:", ["S", "A", "B", "C", "D"], default=[], placeholder="Alle Tiers")
    with f2:
        sel_countries = st.multiselect(
            "Land:", sorted(df["Land"].dropna().unique().tolist()), default=[], placeholder="Alle Länder"
        )
    with f3:
        sel_sectors = st.multiselect(
            "Sektor:", sorted(df["Sektor"].dropna().unique().tolist()), default=[], placeholder="Alle Sektoren"
        )
    with f4:
        search_txt = st.text_input("Suche (Ticker/Name):", value="", placeholder="z.B. NVDA, SAP").strip()

    with st.expander("🎛️ Erweiterte Kennzahlen-Filter & Sortierung", expanded=False):
        ind_src = df[df["Sektor"].isin(sel_sectors)] if sel_sectors else df
        sel_industries = st.multiselect(
            "Industrie:", sorted(ind_src["Industrie"].dropna().unique().tolist()), default=[], placeholder="Alle Industrien"
        )

        t1, t2, t3, t4, t5 = st.columns(5)
        only_rp2_pos = t1.checkbox("Nur RP2 > 0", value=False)
        rp2_excl = t2.checkbox("RP2-Branchenfilter", value=False, help="Schließt Finance, Utilities, Minerals & Trusts aus")
        only_stmt = t3.checkbox("Nur mit Statements", value=False)
        only_prices = t4.checkbox("Nur mit Kursen", value=False)
        only_insider = t5.checkbox("Nur Insider-Käufe", value=False)

        n1, n2, n3, n4, n5, n6 = st.columns(6)
        with n1:
            min_score = st.number_input("Min Score", value=None, min_value=0.0, max_value=100.0, placeholder="0", key="sc_min_score")
            min_mcap = st.number_input("Min M.Cap (Mrd)", value=None, placeholder="Kein Limit", key="sc_min_mcap")
        with n2:
            min_kgv = st.number_input("Min KGV", value=None, placeholder="Kein Limit", key="sc_min_kgv")
            max_kgv = st.number_input("Max KGV", value=None, placeholder="Kein Limit", key="sc_max_kgv")
        with n3:
            min_kbv = st.number_input("Min KBV", value=None, placeholder="Kein Limit", key="sc_min_kbv")
            max_kbv = st.number_input("Max KBV", value=None, placeholder="Kein Limit", key="sc_max_kbv")
        with n4:
            min_rp2 = st.number_input("Min RP2 (%)", value=None, placeholder="Kein Limit", key="sc_min_rp2")
            min_fcf_y = st.number_input("Min FCF Yield (%)", value=None, placeholder="Kein Limit", key="sc_min_fcfy")
        with n5:
            min_roic = st.number_input("Min ROIC (%)", value=None, placeholder="Kein Limit", key="sc_min_roic")
            min_rev_g = st.number_input("Min Umsatz YoY (%)", value=None, placeholder="Kein Limit", key="sc_min_revg")
        with n6:
            max_nd_eb = st.number_input("Max NetDebt/EBITDA", value=None, placeholder="Kein Limit", key="sc_max_ndeb")
            min_div = st.number_input("Min Div. (%)", value=None, placeholder="Kein Limit", key="sc_min_div")

        s1, s2, s3 = st.columns([2, 1.2, 1.2])
        sort_col = s1.selectbox(
            "Sortieren nach:",
            ["Score", "RP2 (%)", "Kursziel (%)", "M.Cap (Mrd)", "ROIC (%)", "FCF Yield (%)", "Rule of 40", "Fwd KGV", "KGV", "Beat-Rate (%)", "1J (%)"],
            index=0,
        )
        sort_asc = s2.radio("Richtung:", ["Absteigend", "Aufsteigend"], horizontal=True) == "Aufsteigend"
        display_limit = s3.selectbox("Max. Zeilen:", [100, 250, 500, 1000, "Alle"], index=1)

    # 4) Filter-Pipeline anwenden
    mask = pd.Series(True, index=df.index)

    if active_preset == "rp2_new":
        mask &= df["Neu RP2"] & df["M.Cap (Mrd)"].ge(0.05).fillna(False)
        mask &= ~df["Sektor"].isin(RP2_EXCLUDED_SECTORS) & ~df["Industrie"].isin(RP2_EXCLUDED_INDUSTRIES)
    elif active_preset == "s_tier":
        mask &= (df["Tier"] == "S") & df["M.Cap (Mrd)"].ge(0.5).fillna(False) & df["Statements"]
    elif active_preset == "quality":
        mask &= df["ROIC (%)"].ge(20).fillna(False) & df["Op. Marge (%)"].ge(15).fillna(False) & df["D/E"].le(1.0).fillna(False) & df["M.Cap (Mrd)"].ge(0.5).fillna(False)
    elif active_preset == "cash_value":
        mask &= df["FCF Yield (%)"].ge(6).fillna(False) & df["KGV"].gt(0).fillna(False) & df["KGV"].le(18).fillna(False) & df["NetDebt/EBITDA"].le(2.0).fillna(False)
    elif active_preset == "rule40":
        mask &= df["Rule of 40"].ge(40).fillna(False) & df["Umsatz YoY (%)"].ge(15).fillna(False) & df["M.Cap (Mrd)"].ge(0.3).fillna(False)
    elif active_preset == "analyst_fav":
        mask &= (
            df["Kursziel (%)"].ge(20).fillna(False)
            & df["Analysten"].ge(10).fillna(False)
            & df["Konsens"].isin(["strong_buy", "buy"])
        )
    elif active_preset == "beat_streak":
        mask &= df["Beat-Rate (%)"].ge(100).fillna(False) & df["Rev. Net 30d"].gt(0).fillna(False)

    if sel_tiers:
        mask &= df["Tier"].isin(sel_tiers)
    if sel_countries:
        mask &= df["Land"].isin(sel_countries)
    if sel_sectors:
        mask &= df["Sektor"].isin(sel_sectors)
    if sel_industries:
        mask &= df["Industrie"].isin(sel_industries)
    if search_txt:
        q = search_txt.lower()
        mask &= df["Ticker"].str.lower().str.contains(q, na=False) | df["Name"].str.lower().str.contains(q, na=False)

    if only_rp2_pos:
        mask &= df["RP2 (%)"].gt(0).fillna(False)
    if rp2_excl:
        mask &= ~df["Sektor"].isin(RP2_EXCLUDED_SECTORS) & ~df["Industrie"].isin(RP2_EXCLUDED_INDUSTRIES)
    if only_stmt:
        mask &= df["Statements"]
    if only_prices:
        mask &= df["Kurse"]
    if only_insider:
        mask &= df["Insider Kauf"]

    for col_name, vmin, vmax in [
        ("Score", min_score, None),
        ("M.Cap (Mrd)", min_mcap, None),
        ("KGV", min_kgv, max_kgv),
        ("KBV", min_kbv, max_kbv),
        ("RP2 (%)", min_rp2, None),
        ("FCF Yield (%)", min_fcf_y, None),
        ("ROIC (%)", min_roic, None),
        ("Umsatz YoY (%)", min_rev_g, None),
        ("NetDebt/EBITDA", None, max_nd_eb),
        ("Div. (%)", min_div, None),
    ]:
        if vmin is not None:
            mask &= df[col_name].ge(vmin).fillna(False)
        if vmax is not None:
            mask &= df[col_name].le(vmax).fillna(False)

    display_cols = [
        "Ticker", "Name", "Tier", "Score", "RP2 (%)", "Kursziel (%)", "Konsens", "Fwd KGV",
        "Beat-Rate (%)", "Short (%)", "Land", "Sektor",
        "M.Cap (Mrd)", "KGV", "FCF Yield (%)", "ROIC (%)", "Rule of 40", "NetDebt/EBITDA", "1J (%)",
    ]
    filtered = (
        df.loc[mask, display_cols]
        .sort_values(by=[sort_col, "M.Cap (Mrd)"], ascending=[sort_asc, False], na_position="last")
        .reset_index(drop=True)
    )

    st.markdown(f"**Treffer: {len(filtered):,} Unternehmen** *(Zeile anklicken zum direkten Öffnen in der Einzel-Analyse)*".replace(",", "."))
    if filtered.empty:
        st.warning("Keine Unternehmen entsprechen den gewählten Filterkriterien.")
        return

    shown = filtered.copy() if display_limit == "Alle" else filtered.head(int(display_limit)).copy()
    shown["Tier"] = shown["Tier"].apply(_tier_badge)

    ev = st.dataframe(
        shown,
        width="stretch",
        hide_index=True,
        height=540,
        on_select="rerun",
        selection_mode="single-row",
        column_config={
            "Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%.0f"),
            "M.Cap (Mrd)": st.column_config.NumberColumn(format="%.2f"),
            "RP2 (%)": st.column_config.NumberColumn(format="%+.1f%%"),
            "Kursziel (%)": st.column_config.NumberColumn(format="%+.1f%%"),
            "Fwd KGV": st.column_config.NumberColumn(format="%.1f"),
            "Beat-Rate (%)": st.column_config.NumberColumn(format="%.0f%%"),
            "Short (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "KGV": st.column_config.NumberColumn(format="%.1f"),
            "EV/EBITDA": st.column_config.NumberColumn(format="%.1fx"),
            "FCF Yield (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "ROIC (%)": st.column_config.NumberColumn(format="%.1f%%"),
            "Umsatz YoY (%)": st.column_config.NumberColumn(format="%+.1f%%"),
            "Rule of 40": st.column_config.NumberColumn(format="%.1f"),
            "NetDebt/EBITDA": st.column_config.NumberColumn(format="%.2fx"),
            "Graham Upside (%)": st.column_config.NumberColumn(format="%+.1f%%"),
            "1J (%)": st.column_config.NumberColumn(format="%+.1f%%"),
        },
    )

    if ev.selection.rows:
        picked = str(shown.iloc[ev.selection.rows[0]]["Ticker"])
        picked_name = str(shown.iloc[ev.selection.rows[0]]["Name"])
        b1, b2, b3 = st.columns(3)
        if b1.button(f"🔍 {picked} · Einzel-Analyse", type="primary", width="stretch"):
            st.session_state["selected_ticker"] = picked
            st.session_state["active_page"] = "🔍 Einzel-Analyse"
            st.rerun()
        if b2.button(f"📊 {picked} · Analysten & Earnings", width="stretch"):
            st.session_state["selected_ticker"] = picked
            st.session_state["active_page"] = "📊 Analysten & Earnings"
            st.rerun()
        if b3.button(f"📈 {picked} · Chart-Studio", width="stretch"):
            st.session_state["selected_ticker"] = picked
            st.session_state["active_page"] = "📈 Chart-Studio"
            st.rerun()
