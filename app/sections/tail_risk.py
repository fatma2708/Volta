"""Onglet « Risque extrême » : perte possible demain (VaR) et fiabilité du modèle (backtest)."""
from __future__ import annotations

import streamlit as st

import charts
import formatting as F
import metrics as M
from components import Cell, chart, note, pill, table
from metrics import Context
from settings import VAR_MODEL_NAMES


def _verdict_text(b: dict) -> str:
    """Verdict détaillé du modèle de VaR affiché (simulation historique filtrée), à un niveau donné."""
    head = f"<b>VaR {F.pct(b['level'], 0)} : backtest {M.backtest_label(b)}.</b> "
    body = (f"{int(b['exceptions'])} dépassements sur {int(b['n'])} séances ({F.num(b['expected'], 1)} attendus, "
            f"taux observé {F.pct(b['rate'])} pour {F.pct(1 - b['level'], 0)} attendus) ; "
            f"p Kupiec {F.num(b['p_pof'], 2)}, p couverture conditionnelle {F.num(b['p_cc'], 2)}.")
    return head + body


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
        bt = ctx.snap["var_backtest"]
        main = {b["level"]: b for b in bt if b["model"] == "filtered_hs_ewma"}
        st.markdown(note(_verdict_text(main[0.99]) + "<br>" + _verdict_text(main[0.95])), unsafe_allow_html=True)
        st.caption("Kupiec teste le nombre de dépassements, Christoffersen qu'ils ne se regroupent pas ; le test de couverture "
                   "conditionnelle combine les deux. Un modèle n'est pas rejeté si Kupiec et la couverture conditionnelle "
                   "ont tous deux p > 0,05. Ne pas être rejeté ne prouve pas qu'il est bien calibré : les tests ne "
                   "détectent simplement pas de défaut significatif au seuil de 5 %.")
        rows = [[Cell(VAR_MODEL_NAMES[b["model"]]), Cell(F.pct(b["level"], 0)),
                 Cell(f"{int(b['exceptions'])} / {F.num(b['expected'], 1)}"),
                 Cell(F.num(b["p_pof"], 3)), Cell(F.num(b["p_cc"], 3)), Cell(pill(M.backtest_passed(b)), html=True)]
                for b in bt]
        st.markdown(table([("Modèle", False), ("Niveau", True), ("Dépassements / attendus", True), ("p Kupiec", True),
                           ("p couverture conditionnelle", True), ("Verdict", False)], rows), unsafe_allow_html=True)
    with right, st.container(border=True):
        st.markdown("### Mesures de risque actuelles")
        rows = [[Cell("VaR 99 %, simulation filtrée"), Cell(F.pct(float(d["var_fhs_99"].iloc[-1])))],
                [Cell("VaR 99 %, historique 250 j"), Cell(F.pct(float(d["var_hist_99"].iloc[-1])))],
                [Cell("Expected Shortfall 99 %, historique"), Cell(F.pct(float(d["es_hist_99"].iloc[-1])))],
                [Cell("VaR 95 %, simulation filtrée"), Cell(F.pct(float(d["var_fhs_95"].iloc[-1])))],
                [Cell("Baisse maximale depuis la cotation"), Cell(F.pct(float(d["drawdown_price"].min())), "neg")]]
        st.markdown(table([("Mesure", False), ("Valeur", True)], rows), unsafe_allow_html=True)
        at95 = [b for b in ctx.snap["var_backtest"] if b["level"] == 0.95]
        lo, hi = min(b["rate"] for b in at95), max(b["rate"] for b in at95)
        rejected = all(not M.backtest_passed(b) for b in at95)
        st.markdown(note(("Retenir le chiffre à 99 %. À 95 %, tous les modèles sont rejetés sur 2025-2026 : ils ont été "
                          if rejected else "À 95 %, les modèles ont été ")
                         + f"dépassés sur {F.pct(lo)} à {F.pct(hi)} des séances, pour 5 % attendus.", top_margin=True),
                    unsafe_allow_html=True)
