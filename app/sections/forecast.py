"""Onglet « Prévisions » : ce que prévoient les modèles, avec quelle incertitude, et lequel croire."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

import charts
import formatting as F
from components import Cell, chart, note, table
from metrics import Context
from settings import MODEL_NAMES


def _p_value(p: float) -> str:
    return "< 0,01" if p < 0.01 else F.num(p, 2)


def _reading(qlike: pd.DataFrame, dm: dict) -> str:
    """Lecture du tableau, rédigée à partir des p-values : quels écarts face à HAR sont significatifs, et dans quel sens."""
    simple = ["ewma", "garch_t", "gjr_garch_t"]
    tied = all(dm[(m, h)] > 0.05 for m in simple for h in (5, 21))
    worse = [f"{MODEL_NAMES[m]} à {h} séances" for m in ("ridge", "lightgbm") for h in (5, 21)
             if dm[(m, h)] < 0.05 and qlike.loc[m, h] > qlike.loc["har", h]]
    text = ("EWMA, GARCH, GJR-GARCH et HAR sont statistiquement à égalité aux deux horizons. " if tied
            else "Les modèles classiques ne sont pas tous à égalité avec HAR. ")
    if worse:
        text += f"Font significativement moins bien que HAR : {', '.join(worse)}. "
    return text + "Le dashboard affiche donc EWMA et GJR-GARCH-t, les plus simples parmi les meilleurs."


def render(ctx: Context) -> None:
    """Trajectoire prévue, tableau par horizon et comparaison hors échantillon des modèles."""
    fc = ctx.snap["forecast"]
    gjr = fc["gjr"]
    log_error = fc["test_rmse_logvol"]["21"]           # erreur typique (RMSE du log de la vol.) mesurée sur 2025-2026
    as_of = pd.Timestamp(ctx.snap["as_of"])
    with st.container(border=True):
        now21 = float(ctx.daily["vol_cc_21"].iloc[-1])
        move = ("un reflux" if gjr["long_run_vol"] < 0.95 * now21
                else "une remontée" if gjr["long_run_vol"] > 1.05 * now21 else "une stabilité")
        st.markdown(f"### Les modèles anticipent {move} de la volatilité 21 séances, de {F.pct(now21, 0)} vers environ "
                    f"{F.pct(gjr['long_run_vol'], 0)}")
        st.caption("Volatilité réalisée 21 séances (6 derniers mois), trajectoire GJR-GARCH-t sur 63 séances avec sa marge "
                   "d'erreur typique, et EWMA (constante par construction).")
        chart(("forecast",), lambda: charts.forecast(ctx.daily["vol_cc_21"].iloc[-126:], fc["ewma_vol"], gjr["path"],
                                                      as_of, log_error))

    left, right = st.columns([2, 3], gap="medium")
    with left, st.container(border=True):
        st.markdown("### Volatilité moyenne prévue")
        rows = [[Cell(label), Cell(F.pct(fc["ewma_vol"])), Cell(F.pct(gjr[key]))]
                for label, key in (("5 prochaines séances", "h5"), ("21 prochaines séances", "h21"), ("63 prochaines séances", "h63"))]
        st.markdown(table([("Horizon", False), ("EWMA", True), ("GJR-GARCH-t", True)], rows), unsafe_allow_html=True)
        st.markdown(note(
            f"Erreur typique sur données jamais vues : ×/÷ {F.num(np.exp(log_error), 2)} à 21 séances. "
            f"Persistance GJR : {F.num(gjr['persistence'], 2)} (demi-vie {F.num(gjr['half_life_days'], 1)} jours) : les chocs "
            f"s'estompent vite, car ce titre est dominé par des sauts plutôt que par une volatilité lente. "
            f"Lire ces prévisions comme une fourchette, pas comme un point.", top_margin=True), unsafe_allow_html=True)
    with right, st.container(border=True):
        st.markdown("### Quel modèle croire ? Test hors échantillon de 2025 à aujourd'hui")
        st.caption("Perte QLIKE (plus bas = mieux) et p-value de Diebold-Mariano contre HAR. p > 0,05 : pas de différence significative.")
        dm = {(d["model"], d["h"]): d["p_value"] for d in ctx.snap["dm_vs_har"]}
        qlike = pd.DataFrame(ctx.snap["model_comparison"]).pivot(index="model", columns="h", values="qlike").sort_values(21)
        rows = [[Cell(MODEL_NAMES[m]),
                 Cell(F.num(qlike.loc[m, 5], 3)), Cell("réf." if m == "har" else _p_value(dm[(m, 5)]), "muted"),
                 Cell(F.num(qlike.loc[m, 21], 3)), Cell("réf." if m == "har" else _p_value(dm[(m, 21)]), "muted")]
                for m in qlike.index]
        st.markdown(table([("Modèle", False), ("QLIKE 5 j", True), ("p DM", True), ("QLIKE 21 j", True), ("p DM", True)], rows),
                    unsafe_allow_html=True)
        st.markdown(note(_reading(qlike, dm), top_margin=True), unsafe_allow_html=True)
