"""Onglet « Risque extrême » : perte possible demain (VaR) et fiabilité du modèle (backtest)."""
from __future__ import annotations

import streamlit as st

import charts
import formatting as F
import metrics as M
from components import Cell, chart, note, pill, table
from metrics import Context
from settings import VAR_MODEL_NAMES


def render(ctx: Context) -> None:
    """VaR du jour, rendements face à la VaR, backtests hors échantillon et mesures de risque."""
    d = ctx.daily
    with st.container(border=True):
        st.markdown(f"### Une perte « 1 jour sur 100 » est estimée à {F.pct(float(d['var_fhs_99'].iloc[-1]))} pour la prochaine séance")
        st.caption("Rendements quotidiens et VaR 99 % connue la veille (simulation historique filtrée par l'EWMA). "
                   "Points rouges : pertes au-delà de la VaR.")
        chart(("var", ctx.period), lambda: charts.returns_vs_var(ctx.daily_period, "var_fhs_99"))

    left, right = st.columns([3, 2], gap="medium")
    with left, st.container(border=True):
        st.markdown("### Backtest sur des données jamais vues de 2025 à aujourd'hui")
        st.caption("Kupiec vérifie le nombre de dépassements, Christoffersen qu'ils ne se regroupent pas. "
                   "Un modèle est validé si le test de Kupiec et le test conjoint ont tous deux p > 0,05.")
        rows = [[Cell(VAR_MODEL_NAMES[b["model"]]), Cell(F.pct(b["level"], 0)),
                 Cell(f"{int(b['exceptions'])} / {F.num(b['expected'], 1)}"),
                 Cell(F.num(b["p_pof"], 3)), Cell(F.num(b["p_ind"], 3)), Cell(pill(M.backtest_passed(b)), html=True)]
                for b in ctx.snap["var_backtest"]]
        st.markdown(table([("Modèle", False), ("Niveau", True), ("Dépassements / attendus", True), ("p Kupiec", True),
                           ("p indépendance", True), ("Verdict", False)], rows), unsafe_allow_html=True)
    with right, st.container(border=True):
        st.markdown("### Mesures de risque actuelles")
        rows = [[Cell("VaR 99 %, simulation filtrée"), Cell(F.pct(float(d["var_fhs_99"].iloc[-1])))],
                [Cell("VaR 99 %, historique 250 j"), Cell(F.pct(float(d["var_hist_99"].iloc[-1])))],
                [Cell("Expected Shortfall 99 %, historique"), Cell(F.pct(float(d["es_hist_99"].iloc[-1])))],
                [Cell("VaR 95 %, simulation filtrée"), Cell(F.pct(float(d["var_fhs_95"].iloc[-1])))],
                [Cell("Baisse maximale depuis la cotation"), Cell(F.pct(float(d["drawdown_price"].min())), "neg")]]
        st.markdown(table([("Mesure", False), ("Valeur", True)], rows), unsafe_allow_html=True)
        st.markdown(note("Retenir le chiffre à 99 %. À 95 %, tous les modèles ont été dépassés trop souvent sur 2025-2026 "
                         "(environ 7 à 8 % des séances au lieu de 5 %).", top_margin=True), unsafe_allow_html=True)
