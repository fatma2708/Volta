"""VOLTA : suivi de la volatilité de Siemens Energy face au DAX.

Lancement :  streamlit run app/streamlit_app.py
Données   :  app/data/ est produit par analytics/scripts/export_dashboard_data.py à partir des données auditées.

Organisation : ce fichier assemble la page (barre latérale, en-tête, indicateurs, onglets) ;
les calculs sont dans metrics.py, les graphiques dans charts.py, chaque onglet dans sections/.
"""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

import formatting as F
import metrics as M
import settings as S
from components import CSS, banner, kpi_card, sparkline
from sections import benchmark, forecast, history, methodology, tail_risk, unusual

TABS = {"Historique": history, "Est-ce anormal ?": unusual, "Comparaison DAX": benchmark,
        "Risque extrême": tail_risk, "Prévisions": forecast, "Méthodologie et données": methodology}

st.set_page_config(page_title="VOLTA, volatilité de Siemens Energy", page_icon=":material/monitoring:", layout="wide")
st.markdown(CSS, unsafe_allow_html=True)


@st.cache_resource(show_spinner=False)
def load_data() -> tuple[pd.DataFrame, dict]:
    """Charge les données précalculées une seule fois pour tout le serveur.

    cache_resource plutôt que cache_data : les données ne sont jamais modifiées, inutile de les copier à chaque interaction.
    """
    daily = pd.read_parquet(S.DATA_DIR / "daily.parquet")
    snapshot = json.loads((S.DATA_DIR / "snapshot.json").read_text())
    return daily, snapshot


@st.cache_resource(show_spinner=False, max_entries=24)
def context_for(benchmark: str, period: str, window: int) -> M.Context:
    """Contexte des onglets pour un jeu de réglages (24 combinaisons possibles), calculé une seule fois."""
    daily, snap = load_data()
    return M.build_context(daily, snap, benchmark, period, window)


def sidebar(snap: dict) -> tuple[str, str, int]:
    """Barre latérale : choix de l'actif, du benchmark, de la période et de la fenêtre. Renvoie les réglages."""
    with st.sidebar:
        st.markdown('<div class="v-brand"><b>VOLTA</b></div><div class="v-sub">Suivi de la volatilité</div>',
                    unsafe_allow_html=True)
        st.divider()
        st.selectbox("Actif", ["Siemens Energy (ENR.DE)"],
                     help="Seul Siemens Energy a été audité en phase 1. Un autre titre Xetra peut être ajouté avec "
                          "data-research/scripts/data_download.py.")
        st.caption("Xetra, en euros, ISIN DE000ENER6Y0")
        benchmark = st.segmented_control("Benchmark", list(S.BENCHMARKS), default="DAX rendement total") or "DAX rendement total"
        period = st.segmented_control("Période", list(S.PERIODS), default="Tout",
                                      help="« Tout » : depuis la cotation (29 sept. 2020)") or "Tout"
        window = st.segmented_control("Fenêtre de volatilité", list(S.WINDOWS), default="21 j") or "21 j"
        st.divider()
        st.caption(f"Données Yahoo Finance auditées, arrêtées au {F.date(snap['as_of'])} : "
                   f"{F.num(snap['sessions'], 0)} séances depuis le {F.date(snap['first_date'])}.")
        st.caption("Les indicateurs comparent la valeur du jour à la période choisie.")
    return benchmark, period, S.WINDOWS[window]


def header_and_kpis(ctx: M.Context) -> None:
    """Titre, bandeau de verdict et rangée des six indicateurs."""
    st.markdown(f'<div class="v-title"><h1>Siemens Energy : suivi de la volatilité</h1>'
                f'<span class="v-date">dernière séance validée : {F.date(ctx.snap["as_of"])}</span></div>'
                f'<div class="v-fresh">{S.FRESHNESS_NOTE}</div>', unsafe_allow_html=True)
    st.markdown(banner(ctx.verdict, ctx.tone), unsafe_allow_html=True)

    def spark(series: pd.Series, color: str) -> str:
        return sparkline(series.dropna().iloc[-60:].to_numpy(), color)

    var_row = next(b for b in ctx.snap["var_backtest"] if b["model"] == "filtered_hs_ewma" and b["level"] == 0.99)
    var_ok = M.backtest_passed(var_row)
    cards = [
        kpi_card(f"Volatilité réalisée {ctx.window} j", F.pct(ctx.today), f"médiane : {F.pct(ctx.median, 0)}", spark(ctx.vol, S.BLUE)),
        kpi_card("Percentile historique" if S.PERIODS[ctx.period] is None else f"Percentile sur {ctx.period}",
                 F.ordinal(round(ctx.percentile * 100)), M.rank_short(ctx.vol_period), spark(ctx.vol, S.AMBER),
                 tone={"bad": "bad", "warn": "warn"}.get(ctx.tone, "")),
        kpi_card("Z-score", f"{F.signed(ctx.zscore, 1)} σ",
                 f"moyenne : {F.pct(ctx.vol_period.mean(), 0)}", spark(ctx.vol, S.BLUE)),
        kpi_card("Volatilité relative au DAX", f"{F.num(ctx.relative)} ×", f"DAX {ctx.window} j : {F.pct(float(ctx.bench_vol.iloc[-1]))}",
                 spark(ctx.vol / ctx.bench_vol, S.ORANGE)),
        kpi_card("Bêta vs DAX (1 an)", F.num(float(ctx.beta.iloc[-1]), 2), f"R² {F.num(float(ctx.corr.iloc[-1]) ** 2, 2)}",
                 spark(ctx.beta, S.TEAL)),
        kpi_card("VaR 1 jour 99 %", F.pct(float(ctx.daily["var_fhs_99"].iloc[-1])),
                 f"backtest {M.backtest_label(var_row)}",
                 spark(ctx.daily["var_fhs_99"], S.BLUE), secondary_class="pos" if var_ok else "neg"),
    ]
    for column, card in zip(st.columns(6, gap="small"), cards):
        column.markdown(card, unsafe_allow_html=True)
    st.write("")


def main() -> None:
    _, snap = load_data()
    benchmark_name, period, window = sidebar(snap)
    ctx = context_for(benchmark_name, period, window)
    header_and_kpis(ctx)
    # on_change="rerun" : seul l'onglet affiché est calculé et envoyé au navigateur (les autres attendent d'être ouverts).
    tabs = st.tabs(list(TABS), key="onglet", on_change="rerun")
    for tab, section in zip(tabs, TABS.values()):
        if tab.open:
            with tab:
                section.render(ctx)
    st.markdown('<div class="v-foot">Estimations issues de modèles, pas un conseil en investissement. Source : Yahoo Finance '
                '(non officielle), auditée. Code, tests et méthodologie dans le dépôt (data-research/, analytics/, app/).</div>',
                unsafe_allow_html=True)


main()
