"""Onglet « Méthodologie et données » : sources, audit, méthodes, limites, téléchargement."""
from __future__ import annotations

import streamlit as st

import formatting as F
from components import note
from metrics import Context


def render(ctx: Context) -> None:
    """Provenance et audit des données, méthodes, limites et export CSV."""
    left, right = st.columns(2, gap="medium")
    with left, st.container(border=True):
        st.markdown("### Données")
        st.markdown(note(
            "<b>Source.</b> API chart de Yahoo Finance (non officielle), récupérée le 27 nov. 2026 : Siemens Energy (ENR.DE, Xetra), "
            "DAX rendement total (^GDAXI) et DAX prix (^GDAXIP).<br>"
            f"<b>Audit.</b> {ctx.snap['sessions']:,} séances valides".replace(",", " ") + ", aucune séance Xetra manquante, aucune "
            "incohérence OHLC, dividendes (0,10 € en 2022, 0,70 € en 2026) conformes à la règle d'ajustement CRSP. Recoupement avec "
            "Stooq sur 33 séances (écart < 1 point de base sur 121 prix sur 132).<br>"
            "<b>Exclu.</b> La séance du 26 nov. 2026, incomplète au moment de la récupération. Le jour de cotation (28 sept. 2020) "
            "manque à la source.<br>"
            "<b>Ni remplissage ni suppression.</b> Aucun prix n'est recopié d'un jour sur l'autre ; les journées extrêmes sont "
            "conservées et expliquées."), unsafe_allow_html=True)
        st.download_button("Télécharger les données quotidiennes (CSV)", ctx.daily.to_csv(sep=";", decimal=",").encode("utf-8-sig"),
                           "volta_siemens_energy_quotidien.csv", "text/csv")
    with right, st.container(border=True):
        st.markdown("### Méthodes")
        st.markdown(note(
            "<b>Volatilité.</b> Écart-type des rendements logarithmiques sur prix ajustés des dividendes, annualisé par √252. "
            "Yang-Zhang ajoute les écarts d'ouverture et l'amplitude intrajournalière. Percentiles et z-scores calculés sur la "
            "période choisie.<br>"
            "<b>Benchmark.</b> Rendements alignés sur les séances communes avant le calcul du bêta et de la corrélation.<br>"
            "<b>VaR.</b> Simulation historique filtrée : 250 derniers rendements standardisés par la volatilité EWMA (λ = 0,94), "
            "remis à l'échelle de la volatilité EWMA du jour.<br>"
            "<b>Prévisions.</b> EWMA et GJR-GARCH(1,1) à erreurs de Student, retenus après un test walk-forward (réestimation "
            "toutes les 21 séances, sans regard vers le futur) contre HAR, Ridge et LightGBM.<br>"
            "<b>Limites.</b> Source non officielle ; 6 ans d'historique ; les sauts rendent incertaines les prévisions à plusieurs "
            "semaines. Estimations, pas un conseil en investissement.<br>"
            "Audit complet, tests et code : dossiers <code>data-research/</code> et <code>analytics/</code> du dépôt."),
            unsafe_allow_html=True)
    st.caption(f"Données au {F.date(ctx.snap['as_of'])}.")
